#!/usr/bin/env python3
"""r2's floor plan of 2026-12-07 (D-078, D-079): whole blocks moved as they are; nothing else placed, nothing routed.

    python3 scripts/pcb/r2_blocks.py --apply [--board PATH]
    python3 scripts/pcb/r2_blocks.py --report [--board PATH]    the figures the documents quote; reads only

The owner asked for it: the motor-driver stage under the MCU, the power column on the right, a round NFC coil in the
right ear. Run the plugin's pcb-placement/sync.py first: it swaps AE801's footprint for the round coil's.
A block (BLOCKS) is a list of parts, an anchor, the anchor's spot after the move and the way the anchor faces after it.
The parts turn about the anchor (0 or 180 degrees) and shift as one piece, with the block's rule areas. The stage also
takes the copper inside its courtyards' box on its nets (shift_block.select); the other blocks have none of their own:
  - stage:  TI's BOOST-DRV8711 copy with its tracks and vias, and our parts beside it, STAGE_DX to the left. Its
            courtyards then stand 0.51 mm from J601's; J601 stays. D507 and TP517 (ours) would touch J601: they are
            not in the block.
  - switch: SW101 at the mirror of its spot, its through-hole tails above the battery as before.
  - entry:  J101, the fuse, the P-FET and their parts, turned about J101, which stands 0.9 mm under its spot's mirror.
  - buck:   the TPS62933F, the LDO and their parts, turned, under the coil's no-pour gap; BUCK_SW_QUIET goes with it.
  - coil:   AE801 to the right ear (nfc_round_coil.CENTRE), turned so its feed ends on ST's two antenna tracks.
The rule areas NFC_COIL (no track, via or pour: the coil's circle plus AROUND, and the feed from FEED_FROM past ST's
track ends) and NFC_POUR_GAP (no via or pour: ST's coil-to-pour distance round the coil) are drawn afresh. So is the
coil's drawing on User.Drawings. silk.py lays the labels out last (D-052): a clean label stays where it is.
A free part that a block now covers is parked beside the board, PARK from the edge it was nearer to. Covered means:
it breaks place_block's assembly gap to a moved part, their courtyards touch, a pad comes within COPPER of moved copper
of another net, or a pad reaches into NFC_POUR_GAP. The owner places the parked parts.
Checks (the board is not written when one fails): shift_block.problems for every block (assembly gap, courtyards, the
outline, copper clearance); no locked part parked; a through-hole pin over the battery only on a relief part; no moved
pad inside NFC_POUR_GAP; the coil's copper EDGE from the outline and its two pads on track ends of their nets; every
block as rigid as before; ST's pours filled as before. One shot: a second run finds every anchor on its spot.
"""

import argparse
import pathlib
import subprocess
import sys

import pcbnew
from shapely.geometry import Point, Polygon, box as rect
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import board as B  # noqa: E402
import nfc_round_coil as COIL  # noqa: E402
import place_block as P  # noqa: E402
import placement  # noqa: E402
import r2_copper as RC  # noqa: E402
import r2_ears as E  # noqa: E402
import rf_block as RF  # noqa: E402
import shift_block as SB  # noqa: E402
import silk  # noqa: E402

mm = pcbnew.FromMM
STAGE_DX = -23.25
TI = ("U501", "Q501", "Q502", "Q503", "Q504", "R509", "R512", "NT501", "NT502", "NT503", "NT504", "C507", "C508", "C509",
      "C510", "C511", "C512", "C513", "C514")
OURS = ("C501", "C502", "C503", "C504", "C505", "C506", "D501", "D502", "D503", "D504", "D505", "D506", "D508", "R515",
        "R517", "R518", "TP501", "TP502", "TP505", "TP506")
LEFT_OUT = ("D507", "TP517")
ENTRY = ("J101", "F101", "Q101", "D101", "D102", "C101", "C102", "R101", "R102", "R103", "TP102", "TP103")
BUCK = ("U201", "L201", "U202", "TP201", "C201", "C202", "C203", "C204", "C205", "C206", "C207", "C208", "C209", "C210",
        "C211", "R201", "R202", "R203", "R204")
BLOCKS = [
    ("stage", TI + OURS, "U501", "position", (placement.DRIVE_TARGET[0] + STAGE_DX, placement.DRIVE_TARGET[1]), -90.0, ()),
    ("switch", ("SW101",), "SW101", "pads", (36.5, 83.7), 270.0, ()),
    ("entry", ENTRY, "J101", "pads", (37.1, 58.0), 270.0, ()),
    ("buck", BUCK, "U201", "pads", (24.95, 84.25), 270.0, ("BUCK_SW_QUIET",)),
    ("coil", ("AE801",), "AE801", "position", COIL.CENTRE, 0.0, ()),
]
CARRIES = "stage"
COIL_AREA, GAP_AREA, BATTERY_AREA = "NFC_COIL", "NFC_POUR_GAP", "BATTERY_BACK"
OLD_NAME = "MB1163 NFC COIL ANT14 (D-039)"
NAME = "NFC COIL, ROUND (D-079)"
LINE = 0.15
NAME_UP = 4.0
AROUND = 0.5
FEED_FROM = 1.5
EDGE = 2.0
COPPER = 0.2
ON_END = 0.001
PARK = 15.0
PARK_GAP = 1.0
PARK_Z = (20.0, 100.0)
THROUGH = 0.4
TOL = 1e-3
CU = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
KEEP = []


def spot(fp, kind):
    return fp.GetPosition() if kind == "position" else SB.pads_centre(fp)


def target_of(point, kind):
    return SB.exact(*point) if kind == "position" else B.to_board(*point)


def turn_of(fp, face):
    return round((face - fp.GetOrientationDegrees()) % 360.0, 3) % 360.0


def pending(board):
    """The blocks whose anchor is not on its spot, facing its way."""
    todo = []
    for name, refs, anchor, kind, target, face, areas in BLOCKS:
        fp = board.FindFootprintByReference(anchor)
        if fp is None:
            sys.exit(f"{anchor} is not on the board")
        off = spot(fp, kind) - target_of(target, kind)
        if off.x or off.y or turn_of(fp, face):
            todo.append(name)
    return todo


def pad_spots(parts):
    return [pad.GetPosition() for fp in parts for pad in fp.Pads()]


def shape(parts):
    """Every pad's distance to the block's first pad: equal before and after when the block moved as one piece."""
    points = pad_spots(parts)
    return [(p - points[0]).EuclideanNorm() for p in points]


def move(board, name, parts, copper, anchor, kind, target, face, areas):
    fp = next(p for p in parts if p.GetReference() == anchor)
    turn, before = turn_of(fp, face), shape(parts)
    zones = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() in areas]
    if len(zones) != len(areas):
        sys.exit(f"{name}: a rule area of {areas} is missing")
    if turn and (turn != 180.0 and len(parts) > 1):
        sys.exit(f"{name}: a block turns 0 or 180 degrees, not {turn}")
    if turn == 180.0:
        centre = spot(fp, kind)
        for item in parts + copper + zones:
            item.Rotate(centre, pcbnew.EDA_ANGLE(180.0, pcbnew.DEGREES_T))
    elif turn:
        fp.SetOrientationDegrees(face)
    delta = target_of(target, kind) - spot(fp, kind)
    for item in parts + copper + zones:
        item.Move(delta)
    for zone in zones:
        zone.SetNeedRefill(True)
        zone.UnHatchBorder()
        zone.HatchBorder()
    worst = max(abs(a - b) for a, b in zip(before, shape(parts)))
    tracks = sum(1 for item in copper if item.GetClass() != "PCB_VIA")
    print(f"{name}: {len(parts)} parts, {tracks} tracks, {len(copper) - tracks} vias and {len(zones)} rule area(s) "
          f"turned {turn:.0f} degrees and moved; {anchor} at {RF.board_to_mech(fp.GetPosition())}")
    return [] if worst <= 2 else [f"{name}: the block's shape changed by {pcbnew.ToMM(int(worst)):.6f} mm"]


def area(board, name, polygon, deny):
    for zone in [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == name]:
        board.Delete(zone)
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(name)
    layers = pcbnew.LSET()
    for layer in CU:
        layers.AddLayer(layer)
    zone.SetLayerSet(layers)
    chain = zone.Outline()
    chain.NewOutline()
    for x, y in list(polygon.exterior.coords)[:-1]:
        chain.Append(mm(x), mm(y))
    zone.SetDoNotAllowTracks("tracks" in deny)
    zone.SetDoNotAllowVias("vias" in deny)
    zone.SetDoNotAllowZoneFills("pour" in deny)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    board.Add(zone)
    KEEP.append(zone)


def coil_areas(board, coil):
    """NFC_COIL and NFC_POUR_GAP round the coil; returns the gap's circle (board mm)."""
    centre = E.xy(coil.GetPosition())
    radius = COIL.OUTER_D / 2
    feed_from = min(B.ORIGIN[0] + x for x, _ in COIL.FEED_ENDS.values()) + FEED_FROM
    corridor = E.copper_of(coil).buffer(AROUND, 16).intersection(rect(feed_from, centre[1], centre[0], centre[1] + 3 * radius))
    keep = Point(centre).buffer(radius + AROUND, 64).union(corridor).simplify(0.002)
    gap = Point(centre).buffer(radius + placement.NFC_POUR_GAP, 64)
    if not isinstance(keep, Polygon):
        sys.exit("the coil's keep-out is not one area")
    area(board, COIL_AREA, keep, {"tracks", "vias", "pour"})
    area(board, GAP_AREA, gap, {"vias", "pour"})
    return gap


def drawing(board, coil):
    """User.Drawings: the old coil's box and name go, the round coil's circle and name come."""
    x0, z0, x1, z1 = placement.NFC_COIL_BOX
    corners = [B.to_board(x, z) for x in (x0, x1) for z in (z0, z1)]
    old = [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Dwgs_User and (
        d.GetText() == OLD_NAME if d.GetClass() == "PCB_TEXT" else
        all(any((p - c).EuclideanNorm() <= mm(TOL) for c in corners) for p in (d.GetStart(), d.GetEnd())))]
    if len(old) != 5:
        sys.exit(f"{len(old)} drawings of the old coil's box, not 5")
    for item in old:
        board.Delete(item)
    circle = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE)
    circle.SetCenter(coil.GetPosition())
    circle.SetEnd(coil.GetPosition() + pcbnew.VECTOR2I(mm(COIL.OUTER_D / 2), 0))
    circle.SetLayer(pcbnew.Dwgs_User)
    circle.SetWidth(mm(LINE))
    board.Add(circle)
    KEEP.extend([circle, B.add_label(board, NAME, coil.GetPosition() - pcbnew.VECTOR2I(0, mm(NAME_UP)), pcbnew.Dwgs_User)])


def in_gap(fp, gap):
    """True when a copper pad of `fp` reaches into the coil's no-pour gap."""
    return any(E.copper_of_pad(pad).intersects(gap) for pad in fp.Pads() if pad.GetLayerSet().CuStack())


def near_copper(fp, copper):
    """True when a pad of `fp` comes within COPPER of one of the moved tracks or vias of another net."""
    for pad in fp.Pads():
        for item in copper:
            if item.GetNetCode() == pad.GetNetCode() or (item.GetPosition() - pad.GetPosition()).EuclideanNorm() > mm(8):
                continue
            for layer in CU:
                if pad.IsOnLayer(layer) and item.IsOnLayer(layer) and \
                        pad.GetEffectiveShape(layer).Collide(item.GetEffectiveShape(layer), mm(COPPER)):
                    return True
    return False


def covered(fp, part):
    """True when `fp` breaks the assembly gap to `part` or their courtyards touch: shift_block.problems' two tests."""
    return P.gap_problem(fp, part) or P.gap_problem(part, fp) or any(
        layer == other and court.Collide(theirs, 0) for layer, court in SB.courtyards(fp) for other, theirs in SB.courtyards(part))


def loose(board, moved, copper, gap, inside):
    """(part, reason) for every other part on the board that a moved block, its copper or the coil's gap now covers."""
    moved_ids = {fp.m_Uuid.AsString() for fp in moved}
    found = []
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        if fp.m_Uuid.AsString() in moved_ids or not inside.contains(Point(E.xy(fp.GetPosition()))):
            continue
        reason = None
        if fp.GetReference() in LEFT_OUT:
            reason = "ours, in the way of J601"
        elif any(covered(fp, part) for part in moved):
            reason = "under a moved block"
        elif near_copper(fp, copper):
            reason = "on the moved copper"
        elif in_gap(fp, gap):
            reason = "in the coil's no-pour gap"
        if reason:
            found.append((fp, reason))
    return found


def park(found, inside):
    """Rows beside the board, PARK from the edge each part was nearer to, top down, in the order of their heights."""
    x0, _, x1, _ = inside.bounds
    middle = (x0 + x1) / 2
    for side, group in ((-1, [fp for fp, _ in found if E.xy(fp.GetPosition())[0] < middle]),
                        (1, [fp for fp, _ in found if E.xy(fp.GetPosition())[0] >= middle])):
        column = (x0 - PARK) if side < 0 else (x1 + PARK)
        cursor, widest = B.ORIGIN[1] - PARK_Z[1], 0.0
        for fp in sorted(group, key=lambda f: f.GetPosition().y):
            box = pcbnew.BOX2I()
            for _, court in SB.courtyards(fp):
                box.Merge(court.BBox())
            if not box.GetWidth():
                box = fp.GetBoundingBox(False)
            width, height = pcbnew.ToMM(box.GetWidth()), pcbnew.ToMM(box.GetHeight())
            if cursor + height > B.ORIGIN[1] - PARK_Z[0]:
                column += side * (widest + PARK_GAP)
                cursor, widest = B.ORIGIN[1] - PARK_Z[1], 0.0
            left = column - width if side < 0 else column
            fp.Move(pcbnew.VECTOR2I(mm(left) - box.GetLeft(), mm(cursor) - box.GetTop()))
            cursor += height + PARK_GAP
            widest = max(widest, width)


def battery_problems(board, moved):
    zone = next((z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == BATTERY_AREA), None)
    if zone is None:
        return [f"the rule area {BATTERY_AREA} is missing"]
    return [f"{fp.GetReference()} pin {pad.GetNumber()} is over the battery" for fp in moved for pad in fp.Pads()
            if fp.GetReference() not in placement.BATTERY_RELIEF and pad.GetDrillSize().x > mm(THROUGH)
            and zone.Outline().Contains(pad.GetPosition())]


def coil_problems(board, coil, inside):
    copper = E.copper_of(coil)
    to_edge = inside.exterior.distance(copper)
    print(f"coil copper to the board edge {to_edge:.3f} mm; to the antenna's copper "
          f"{E.copper_of(board.FindFootprintByReference(E.ANTENNA)).distance(copper):.1f} mm")
    found = [] if to_edge >= EDGE - TOL else [f"the coil's copper is {to_edge:.3f} mm from the edge, under {EDGE}"]
    ends = [(t.GetNetCode(), p) for t in board.GetTracks() if t.GetClass() != "PCB_VIA" for p in (t.GetStart(), t.GetEnd())]
    for pad in coil.Pads():
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        off = min(pcbnew.ToMM(int((p - pad.GetPosition()).EuclideanNorm())) for net, p in ends if net == pad.GetNetCode())
        if off > ON_END:
            found.append(f"the coil's pad {pad.GetNumber()} ({RC.short(pad.GetNetname())}) is {off:.4f} mm from its net's track end")
    return found


def bodies(parts):
    return unary_union([E.shape_of(P.body(fp)) for fp in parts])


def courts(parts):
    return unary_union([E.shape_of(court) for fp in parts for _, court in SB.courtyards(fp)])


def gaps(a, b):
    return f"{bodies(a).distance(bodies(b)):.2f} mm (courtyards {courts(a).distance(courts(b)):.2f} mm)"


def span(shape):
    x0, y0, x1, y1 = shape.bounds
    return (f"x {x0 - B.ORIGIN[0]:+.2f} to {x1 - B.ORIGIN[0]:+.2f}, z {B.ORIGIN[1] - y1:.2f} to {B.ORIGIN[1] - y0:.2f}", (x1 - x0) * (y1 - y0))


def report(path):
    """The figures docs/decisions.md (D-078, D-079), docs/nfc.md and docs/mechanical.md quote, read from the board."""
    board = pcbnew.LoadBoard(str(path))
    part = board.FindFootprintByReference
    block = {name: [part(ref) for ref in refs] for name, refs, *_ in BLOCKS}
    print("blocks on their spots: " + ("yes" if not pending(board) else "no: " + ", ".join(pending(board))))
    for name, parts in block.items():
        text, area = span(courts(parts))
        print(f"{name}: {len(parts)} parts, courtyards {text} ({area:.0f} mm2 box)")
    coil = E.copper_of(part("AE801"))
    ring = Point(E.xy(part("AE801").GetPosition())).buffer(COIL.OUTER_D / 2, 256)
    print(f"stage: U501 {pcbnew.ToMM(part('U501').GetPosition().x - part('U301').GetPosition().x):+.3f} mm from U301's axis; "
          f"bodies to J601 {gaps(block['stage'], [part('J601')])}, to J602 {gaps(block['stage'], [part('J602')])}")
    print(f"power column: buck to entry {gaps(block['buck'], block['entry'])}, buck to switch "
          f"{gaps(block['buck'], block['switch'])}; U202 to U301 "
          f"{pcbnew.ToMM(int((part('U202').GetPosition() - part('U301').GetPosition()).EuclideanNorm())):.1f} mm (centres)")
    print("copper to the coil's outer turn: " + ", ".join(f"{ref} {E.copper_of(part(ref)).distance(ring):.2f} mm"
                                                        for ref in ("SW101", "U201", "L201", "AE401")))
    for ref in sorted(placement.BATTERY_RELIEF) + ["SW101"]:
        pads = unary_union([E.copper_of_pad(pad) for pad in part(ref).Pads() if pad.GetLayerSet().CuStack()])
        print(f"{ref}: pads {span(pads)[0]}")
    print("through-hole pins over the battery: " + (", ".join(battery_problems(board, board.GetFootprints())) or "relief parts only"))
    inside = E.outline(board)
    out = sorted(fp.GetReference() for fp in board.GetFootprints() if fp.GetPath().AsString()
                 and not inside.contains(Point(E.xy(fp.GetPosition()))))
    print(f"parked beside the board ({len(out)}): " + ", ".join(out))
    print(f"coil copper to the board edge {inside.exterior.distance(coil):.3f} mm")


def stage(path):
    board = pcbnew.LoadBoard(str(path))
    todo = pending(board)
    if not todo:
        print("every block is on its spot: nothing to do")
        sys.exit(3)
    coil = board.FindFootprintByReference("AE801")
    if str(coil.GetFPID().GetLibItemName()) != COIL.NAME:
        sys.exit(f"AE801 is not {COIL.NAME}: run the plugin's pcb-placement/sync.py on the board first")
    count, fill, inside = len(board.GetFootprints()), E.filled(board), E.outline(board)
    chosen = {name: SB.select(board, refs) for name, refs, *_ in BLOCKS if name in todo}
    chosen = {name: (parts, copper if name == CARRIES else []) for name, (parts, copper) in chosen.items()}
    failures, moved, moved_copper = [], [], []
    for name, _, anchor, kind, target, face, areas in BLOCKS:
        if name in todo:
            parts, copper = chosen[name]
            failures += move(board, name, parts, copper, anchor, kind, target, face, areas)
            moved += parts
            moved_copper += copper
    gap = coil_areas(board, coil)
    drawing(board, coil)
    found = loose(board, moved, moved_copper, gap, inside)
    for reason in sorted({why for _, why in found}):
        print(f"parked, {reason}: " + ", ".join(fp.GetReference() for fp, why in found if why == reason))
    failures += [f"{fp.GetReference()} is locked and would be parked ({why})" for fp, why in found if fp.IsLocked()]
    park(found, inside)
    on_fab = []
    silk.report(*silk.layout(board, False, fab_changed=on_fab), check=False)
    print("references laid out on the fab layer: " + (", ".join(on_fab) or "none"))
    for name, (parts, copper) in chosen.items():
        if name != "coil":
            failures += [f"{name}: {problem}" for problem in SB.problems(board, parts, copper)]
    failures += battery_problems(board, moved)
    failures += [f"{fp.GetReference()} has a pad inside {GAP_AREA}" for fp in moved
                 if fp.GetReference() != coil.GetReference() and in_gap(fp, gap)]
    failures += coil_problems(board, coil, inside)
    if len(board.GetFootprints()) != count:
        failures.append(f"{len(board.GetFootprints())} footprints, {count} before")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    change = {name: after - fill[name] for name, after in E.filled(board).items()}
    worst = max(change, key=lambda name: abs(change[name]))
    print(f"{len(change)} pours filled; largest change of a fill {change[worst]:+.4f} mm2 ({worst})")
    failures += [f"the fill of {name} changes by {delta:+.4f} mm2" for name, delta in change.items() if abs(delta) > E.FILL_TOL]
    if failures:
        sys.exit("not written:\n  " + "\n  ".join(sorted(set(failures))[:40]))
    print(f"{len(moved)} parts moved in {len(todo)} blocks, {len(found)} parked, {count} footprints on the board")
    pcbnew.SaveBoard(str(path), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="move the blocks to their spots (one shot)")
    parser.add_argument("--report", action="store_true", help="print the figures the documents quote")
    parser.add_argument("--board", type=pathlib.Path, default=RC.TARGET, help="a scratch copy of r2's board")
    parser.add_argument("--pcbnew-stage", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pcbnew_stage:
        stage(args.board)
        return
    if args.report:
        report(args.board)
        return
    if not args.apply:
        parser.error("give --apply or --report")
    project_file = args.board.with_suffix(".kicad_pro")
    project = project_file.read_bytes()
    result = subprocess.run([sys.executable, __file__, "--pcbnew-stage", "--board", str(args.board)])
    project_file.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(args.board)], check=True, capture_output=True)
    project_file.write_bytes(project)


if __name__ == "__main__":
    main()
