#!/usr/bin/env python3
"""The board's vias at JLCPCB's smallest, 0.25 / 0.15 mm, except on the power-current nets (D-097).

    python3 scripts/pcb/vias.py --check    [--board PATH]     reads only
    python3 scripts/pcb/vias.py --defaults [--project PATH]   repeatable

--check:    the vias by size and net class, and which would still shrink to 0.25 / 0.15 mm: every via larger than
            that, unless its net's class carries a power current (PWR_4.2A, PWR_2A or SENSE, docs/power-map.md). A
            via's net is the schematic's net of the pads its copper reaches (tracks, vias and pads; pours are not
            counted); a via whose copper reaches no pad keeps its saved name. A via whose larger disc alone makes a
            contact (a track end or pad that would not reach it through its own net's copper within JOIN_REACH) is
            listed as kept (D-098). The one-shot shrink of D-097 is in git history (D-105).
--defaults: every net class's via and the board's via list at 0.25 / 0.15 mm in the .kicad_pro, so that a via placed in
            KiCad is the smallest by default. The kit's netclasses.py apply and pcb_rules.py apply --netclasses put
            the classes' vias back to 0.6 / 0.3 mm: run --defaults after either.

Sizes: JLCPCB's 4-layer minimum via, 0.15 mm drill and 0.25 mm diameter, annular ring 0.05 mm (pcb-design-rules
skill, profiles/jlcpcb.json); the board has used it since D-048, so the small-via price applies already. Current: about
1 A per 0.3 mm drill via (power-pcb-layout s3.5); the barrel scales with the drill, so a 0.15 mm via carries about
0.5 A (ASSUMPTION: scaled, not measured). That is why the power nets keep theirs.
"""

import argparse
import collections
import json
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pcbnew
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

MM, mm = pcbnew.FromMM, pcbnew.ToMM
COPPER = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
DIAMETER, DRILL = 0.25, 0.15           # mm, JLCPCB's 4-layer minimum (D-048, D-097)
KEEP_CLASSES = ("PWR_4.2A", "PWR_2A", "SENSE")
EPS = 1e-4                             # mm
JOIN_REACH = 3.0                       # mm, the copper round a via searched for the path to a contact it loses


def schematic_nets(board_path):
    """(reference, pin) -> net name, from the schematic beside the board (the board's when there is none)."""
    sch = board_path.with_suffix(".kicad_sch")
    if not sch.exists():
        sch = common.SCHEMATIC
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "net.xml"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", str(out), str(sch)],
                       check=True, capture_output=True)
        root = ET.parse(out).getroot()
    return {(n.get("ref"), n.get("pin")): net.get("name") for net in root.iter("net") for n in net.iter("node")}


def polygon(poly_set):
    o = poly_set.Outline(0)
    return Polygon([(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())])


def track_line(t):
    pts = [(mm(t.GetStart().x), mm(t.GetStart().y))]
    if isinstance(t, pcbnew.PCB_ARC):
        pts.append((mm(t.GetMid().x), mm(t.GetMid().y)))
    pts.append((mm(t.GetEnd().x), mm(t.GetEnd().y)))
    return LineString(pts)


def copper_items(board):
    """[(layer, shape, item, key)]: pads, vias and tracks on the copper layers, in mm."""
    items = []
    for f in board.GetFootprints():
        for p in f.Pads():
            for layer in COPPER:
                if p.IsOnLayer(layer):
                    try:
                        g = polygon(p.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE))
                    except Exception:   # a pad with no copper on this layer
                        continue
                    if not g.is_empty:
                        items.append((layer, g, p, ("pad", f.GetReference(), p.GetNumber(), p.GetPosition().x,
                                                    p.GetPosition().y)))
    for t in board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            c = Point(mm(t.GetPosition().x), mm(t.GetPosition().y))
            g = c.buffer(mm(t.GetWidth(pcbnew.F_Cu)) / 2, 32)
            for layer in COPPER:
                if t.IsOnLayer(layer):
                    items.append((layer, g, t, ("via", t.m_Uuid.AsString())))
        else:
            line = track_line(t)
            w = mm(t.GetWidth()) / 2
            g = line.buffer(w, 16) if line.length > 0 else Point(line.coords[0]).buffer(w, 16)
            items.append((t.GetLayer(), g, t, ("track", t.m_Uuid.AsString())))
    return items


def clusters(items):
    """Union-find over copper items: two items are joined when they touch on a layer, or are one item on two layers.
    Returns find(index) -> the index of the item's group."""
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    by_layer = collections.defaultdict(list)
    for i, it in enumerate(items):
        by_layer[it[0]].append(i)
    for idx in by_layer.values():
        tree = STRtree([items[i][1] for i in idx])
        for i in idx:
            for j in tree.query(items[i][1], predicate="intersects"):
                a, b = find(i), find(idx[j])
                if a != b:
                    parent[a] = b
    same = collections.defaultdict(list)
    for i, it in enumerate(items):
        same[it[3]].append(i)
    for group in same.values():
        for i in group[1:]:
            a, b = find(group[0]), find(i)
            if a != b:
                parent[a] = b
    return find


def real_nets(board, board_path):
    """via uuid -> the net its copper connects to (see the module's doc), and the count judged by a name not its own."""
    sch = schematic_nets(board_path)
    items = copper_items(board)
    find = clusters(items)
    pads = collections.defaultdict(set)
    for i, (_, _, it, key) in enumerate(items):
        if key[0] == "pad":
            net = sch.get((key[1], key[2]))
            if net:
                pads[find(i)].add(net)
    out, renamed, mixed = {}, 0, 0
    for i, (_, _, it, key) in enumerate(items):
        if key[0] != "via" or key[1] in out:
            continue
        nets = pads.get(find(i), set())
        if len(nets) > 1:
            mixed += 1
        net = next(iter(nets)) if len(nets) == 1 else it.GetNetname()
        renamed += net != it.GetNetname()
        out[key[1]] = net
    if mixed:
        sys.exit(f"vias: {mixed} via(s) on copper that joins two schematic nets: a short; fix it first")
    return out, renamed


def net_class(board, name):
    nets = board.GetNetsByName()
    return nets[name].GetNetClassName() if nets.has_key(name) else "?"


def size(v):
    return round(mm(v.GetWidth(pcbnew.F_Cu)), 3), round(mm(v.GetDrillValue()), 3)


def touching(board, items, v, radius):
    """The tracks and pads that touch via v when its radius is `radius` (mm): a track end inside the via, the via's
    centre on the track, or a pad's copper over the via."""
    c = Point(mm(v.GetPosition().x), mm(v.GetPosition().y))
    disc = c.buffer(radius, 32)
    found = set()
    for layer, g, it, key in items:
        if key[0] == "via" or not v.IsOnLayer(layer):
            continue
        if key[0] == "track":
            line = track_line(it)
            ends = (Point(line.coords[0]), Point(line.coords[-1]))
            if any(e.distance(c) <= radius + EPS for e in ends) or line.distance(c) <= mm(it.GetWidth()) / 2 + EPS:
                found.add(key)
        elif g.intersects(disc):
            found.add(key)
    return found


def ends_held(items, v, lost, radius):
    """Each end of a lost track that lies in the via's present disc lies in other copper of its net on its layer: it
    would not dangle (KiCad's track_dangling looks at a track's ends, not at its copper)."""
    c = Point(mm(v.GetPosition().x), mm(v.GetPosition().y))
    me = ("via", v.m_Uuid.AsString())
    for key in lost:
        if key[0] != "track":
            continue
        layer, _, t, _ = next(e for e in items if e[3] == key)
        line = track_line(t)
        for end in (Point(line.coords[0]), Point(line.coords[-1])):
            if end.distance(c) > radius + EPS:
                continue
            if not any(other[3] not in (key, me) and other[0] == layer and other[2].GetNetCode() == v.GetNetCode()
                       and other[1].distance(end) <= EPS for other in items):
                return False
    return True


def joined(items, v, lost, radius):
    """Every lost contact still reaches via v (at radius mm) through its net's copper within JOIN_REACH: copper that
    overlaps is joined, as KiCad joins a via or a pad to what its copper touches."""
    c = Point(mm(v.GetPosition().x), mm(v.GetPosition().y))
    box = c.buffer(JOIN_REACH)
    me = ("via", v.m_Uuid.AsString())
    near = [(layer, c.buffer(radius, 32) if key == me else g, it, key) for layer, g, it, key in items
            if it.GetNetCode() == v.GetNetCode() and g.intersects(box)]
    find = clusters(near)
    root = {key: find(i) for i, (_, _, _, key) in enumerate(near)}
    return all(root.get(key) == root[me] for key in lost)


def plan(board, board_path):
    real, renamed = real_nets(board, board_path)
    items = copper_items(board)
    shrink, keep_power, keep_touch = [], [], []
    for v in board.GetTracks():
        if not isinstance(v, pcbnew.PCB_VIA):
            continue
        d, h = size(v)
        if d <= DIAMETER + EPS and h <= DRILL + EPS:
            continue
        cls = net_class(board, real[v.m_Uuid.AsString()])
        if cls in KEEP_CLASSES:
            keep_power.append((v, cls))
            continue
        before = touching(board, items, v, mm(v.GetWidth(pcbnew.F_Cu)) / 2)
        after = touching(board, items, v, DIAMETER / 2)
        lost = before - after
        if lost and not (joined(items, v, lost, DIAMETER / 2) and
                         ends_held(items, v, lost, mm(v.GetWidth(pcbnew.F_Cu)) / 2)):
            keep_touch.append((v, sorted(k[0] for k in lost)))
            continue
        shrink.append((v, cls, bool(lost)))
    return shrink, keep_power, keep_touch, renamed


def where(v):
    return f"({mm(v.GetPosition().x) - 100:.2f}, {150 - mm(v.GetPosition().y):.2f})"


def report(board, shrink, keep_power, keep_touch, renamed):
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    print(f"{len(vias)} vias; by size (diameter / drill mm): {sorted(collections.Counter(map(size, vias)).items())}")
    print(f"{renamed} via(s) judged by the net their copper reaches, not the name saved on them")
    print(f"would shrink to {DIAMETER} / {DRILL} mm: {len(shrink)}; by class "
          f"{dict(collections.Counter(c for _, c, *_ in shrink))}; "
          f"{sum(1 for *_, rejoin in shrink if rejoin)} of them touch a track end or pad that reaches them "
          f"through their own copper as well")
    print(f"kept for current ({', '.join(KEEP_CLASSES)}): {len(keep_power)}; by class "
          f"{dict(collections.Counter(c for _, c in keep_power))}")
    print(f"kept, a track end or pad would lose it: {len(keep_touch)}")
    for v, what in keep_touch:
        print(f"   {v.GetNetname()} {size(v)} at {where(v)}: {what}")


def defaults(project):
    data = json.loads(project.read_text())
    classes = data["net_settings"]["classes"]
    changed = 0
    for c in classes:
        if (c.get("via_diameter"), c.get("via_drill")) != (DIAMETER, DRILL):
            c["via_diameter"], c["via_drill"] = DIAMETER, DRILL
            changed += 1
    ds = data["board"]["design_settings"]
    if ds.get("via_dimensions") != [{"diameter": DIAMETER, "drill": DRILL}]:
        ds["via_dimensions"] = [{"diameter": DIAMETER, "drill": DRILL}]
        changed += 1
    if not changed:
        print(f"--defaults: every class and the via list are at {DIAMETER} / {DRILL} mm already")
        return
    project.write_text(json.dumps(data, indent=2) + "\n")
    print(f"--defaults: {project.name}: {len(classes)} classes and the via list at {DIAMETER} / {DRILL} mm "
          f"({changed} entries changed)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    step = parser.add_mutually_exclusive_group(required=True)
    step.add_argument("--check", action="store_true")
    step.add_argument("--defaults", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=common.BOARD, help="the board, or a copy of it")
    parser.add_argument("--project", type=pathlib.Path, default=common.PROJECT, help="the .kicad_pro, or a copy of it")
    args = parser.parse_args()
    if args.defaults:
        defaults(args.project.resolve())
    else:
        board = pcbnew.LoadBoard(str(args.board.resolve()))
        report(board, *plan(board, args.board.resolve()))


if __name__ == "__main__":
    main()
