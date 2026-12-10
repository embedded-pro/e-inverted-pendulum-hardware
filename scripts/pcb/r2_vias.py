#!/usr/bin/env python3
"""r2's vias at JLCPCB's smallest, 0.25 / 0.15 mm, except on the power-current nets (D-097).

    python3 scripts/pcb/r2_vias.py --check    [--board PATH]     reads only
    python3 scripts/pcb/r2_vias.py --shrink   [--board PATH]     one shot
    python3 scripts/pcb/r2_vias.py --defaults [--project PATH]   repeatable

--check:    the vias by size and net class, and what --shrink would change.
--shrink:   every via larger than 0.25 / 0.15 mm becomes 0.25 / 0.15 mm, unless its net's class carries a power current:
            PWR_4.2A, PWR_2A or SENSE (docs/power-map.md) keep their vias. A via's net is the schematic's net of the pads
            its copper reaches (tracks, vias and pads; pours are not counted). A via whose copper reaches no pad keeps
            its saved name. So a via saved under another net's name is judged by what it connects to, and no net name
            changes here. A track end or a pad that touches the via now and would not touch it at 0.25 mm must still
            reach it through its own net's copper within JOIN_REACH (the short segment that ends on the via's centre,
            the track from a pad to the via), copper that overlaps being joined as KiCad joins it, and each end of a
            lost track that lies in the via's present disc must lie in other copper of its net (so no end starts to
            dangle). A via that would lose a contact the larger disc alone made stays as it is (D-098: one on
            dc7aa90, a B.Cu stub of SPI1_MISO that lies whole inside its via). The board's pad groups (pads joined by tracks, vias and pads; pours not
            counted) are compared before and after: --shrink writes nothing when one changes. The teardrops drawn for
            a shrunk via go: draw them again in KiCad. Zones are refilled, every track and via keeps its saved net
            (r2_moves.save), and the board is saved.
--defaults: every net class's via and the board's via list at 0.25 / 0.15 mm in r2's .kicad_pro, so that a via placed in
            KiCad is the smallest by default. The plugin's netclasses.py apply and pcb_rules.py apply --netclasses put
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

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import r2_moves as RM  # noqa: E402
import r2_seed  # noqa: E402

MM, mm = pcbnew.FromMM, pcbnew.ToMM
COPPER = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
DIAMETER, DRILL = 0.25, 0.15           # mm, JLCPCB's 4-layer minimum (D-048, D-097)
KEEP_CLASSES = ("PWR_4.2A", "PWR_2A", "SENSE")
EPS = 1e-4                             # mm
JOIN_REACH = 3.0                       # mm, the copper round a via searched for the path to a contact it loses


def schematic_nets(board_path):
    """(reference, pin) -> net name, from the schematic beside the board (r2's when there is none)."""
    sch = board_path.with_suffix(".kicad_sch")
    if not sch.exists():
        sch = r2_seed.TARGET.with_suffix(".kicad_sch")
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


def pad_groups(board):
    """The board's pads in groups joined by copper (tracks, vias, pads; not pours): a set of frozensets."""
    items = copper_items(board)
    find = clusters(items)
    groups = collections.defaultdict(set)
    for i, (_, _, _, key) in enumerate(items):
        if key[0] == "pad":
            groups[find(i)].add(key[:3])
    return {frozenset(g) for g in groups.values()}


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
        sys.exit(f"r2_vias: {mixed} via(s) on copper that joins two schematic nets: a short; fix it first")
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
    print(f"shrink to {DIAMETER} / {DRILL} mm: {len(shrink)}; by class "
          f"{dict(collections.Counter(c for _, c, *_ in shrink))}; "
          f"{sum(1 for *_, rejoin in shrink if rejoin)} of them touch a track end or pad that reaches them "
          f"through their own copper as well")
    print(f"kept for current ({', '.join(KEEP_CLASSES)}): {len(keep_power)}; by class "
          f"{dict(collections.Counter(c for _, c in keep_power))}")
    print(f"kept, a track end or pad would lose it: {len(keep_touch)}")
    for v, what in keep_touch:
        print(f"   {v.GetNetname()} {size(v)} at {where(v)}: {what}")


def teardrops_of(board, vias):
    """The teardrop zones drawn for these vias: a via teardrop of the via's net over the via's copper."""
    discs = [(v, Point(mm(v.GetPosition().x), mm(v.GetPosition().y)).buffer(mm(v.GetWidth(pcbnew.F_Cu)) / 2, 32))
             for v in vias]
    gone = []
    for z in board.Zones():
        if not z.IsTeardropArea():
            continue
        g = polygon(z.Outline())
        layer = z.GetFirstLayer()
        if any(v.IsOnLayer(layer) and v.GetNetCode() == z.GetNetCode() and g.intersects(d) for v, d in discs):
            gone.append(z)
    return gone


def shrink_vias(path):
    board = pcbnew.LoadBoard(str(path))
    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    shrink, keep_power, keep_touch, renamed = plan(board, path)
    if not shrink:
        sys.exit("--shrink: nothing to shrink (done already)")
    report(board, shrink, keep_power, keep_touch, renamed)
    vias = [v for v, *_ in shrink]
    groups = pad_groups(board)
    drops = teardrops_of(board, vias)
    for z in drops:
        board.Remove(z)
    for v in vias:
        v.SetWidth(MM(DIAMETER))
        v.SetDrill(MM(DRILL))
    if pad_groups(board) != groups:
        sys.exit("--shrink: a pad group would change; nothing written")
    print(f"{len(vias)} vias at {DIAMETER} / {DRILL} mm; {len(drops)} teardrops drawn for them removed")
    RM.save(board, path, nets)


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
    step.add_argument("--shrink", action="store_true")
    step.add_argument("--defaults", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a copy of r2's board")
    parser.add_argument("--project", type=pathlib.Path, default=r2_seed.PROJECT, help="a copy of r2's .kicad_pro")
    args = parser.parse_args()
    if args.defaults:
        defaults(args.project.resolve())
    elif args.shrink:
        shrink_vias(args.board.resolve())
    else:
        board = pcbnew.LoadBoard(str(args.board.resolve()))
        report(board, *plan(board, args.board.resolve()))


if __name__ == "__main__":
    main()
