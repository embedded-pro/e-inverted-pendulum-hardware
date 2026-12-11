#!/usr/bin/env python3
"""Draw r2's top edge as two arched ears (D-076): the antenna tab and the NFC corner become a toy's ears.

    python3 scripts/pcb/r2_ears.py --apply [--board PATH]

The owner asked for it (2026-12-07). Only the outline above ST's ground line (DIP) and four keep-outs change; no part
and no copper moves. The left ear stands on ST's antenna tab (the board's left edge to the tab's foot, FOOT); the right
ear is its mirror about the centre line, on the NFC corner. Each ear is an arch of three tangent arcs: SIDE_R at the
sides, the crown's radius from the span and RISE. A FILLET_R arc joins each ear to the dip. Arcs only, no splines.
RISE is the least that keeps ST's board edge beside the antenna inside the ear with SIDE_R = 10 mm.
Checks (the board is not written when one fails):
  - one closed outline, WIDTH wide;
  - the FR-4 of ST's tab within NEAR of the antenna's copper all stays (the frozen first board has ST's outline);
  - the antenna's copper keeps ST's ANTENNA_EDGE to the edge; the NFC coil is no nearer to the edge than before;
  - every pad and track that is inside the outline today stays EDGE inside it.
  - no pour's fill changes by more than FILL_TOL.
The keep-outs ANTENNA_TAB and PLACE_KEEPOUT_RF_4 grow to 1 mm over the left ear's top and to 0.5 mm past the fillet:
the left ear carries no copper and no part. The right ear carries the round NFC coil since D-079: its two rule areas
(NFC_COIL, NFC_POUR_GAP) are r2_blocks.py's, not this script's. The fillet moves the edge away from ST's ground at
the tab's foot, so a no-pour rule area (EAR_FOOT) follows ST's edge there at the board's copper-to-edge clearance:
ST's ground keeps the edge it has. The pours are filled again. Repeatable: it takes up the outline above DIP and
EAR_FOOT and draws them afresh. --board runs it on a scratch copy of r2's folder.
Since D-101 (r2_height.py moved everything above the strip 12 mm down) it refuses r2: it is D-076's record.
"""

import argparse
import math
import pathlib
import subprocess
import sys

import pcbnew
from shapely.geometry import LineString, Polygon, box as rect
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_copper as RC  # noqa: E402

mm = pcbnew.FromMM
LEFT, RIGHT = 57.5, 142.5
CENTRE = (LEFT + RIGHT) / 2
WIDTH = RIGHT - LEFT
DIP = 39.976
FOOT = 88.1093
RISE = 11.7
SIDE_R = 10.0
FILLET_R = 2.0
LINE = 0.1
OVER = 1.0
PAST = 0.5
OLD_TOP = 31.5
OLD_RIGHT = 88.609
ANTENNA, COIL = "AE401", "AE801"
ANTENNA_EDGE = 1.1
NEAR = 10.0
EDGE = 0.2
FOOT_AREA = "EAR_FOOT"
BACK = 0.6
FILL_TOL = 0.005
STEPS = 256
TOL = 1e-3
LEFT_AREAS = ("ANTENNA_TAB", "PLACE_KEEPOUT_RF_4")
KEEP = []


def ear():
    """The left ear from the board's left edge to the dip: [(kind, points)], kind 'arc' (start, mid, end) or 'line'."""
    half = (FOOT - LEFT) / 2
    middle = LEFT + half
    crown_r = (half ** 2 + RISE ** 2 - 2 * half * SIDE_R) / (2 * (RISE - SIDE_R))
    crown = (middle, DIP + crown_r - RISE)
    sides = [(middle - half + SIDE_R, DIP), (middle + half - SIDE_R, DIP)]
    joints = [toward(crown, side, crown_r) for side in sides]
    fillet = (sides[1][0] + math.sqrt((SIDE_R + FILLET_R) ** 2 - FILLET_R ** 2), DIP - FILLET_R)
    touch = toward(sides[1], fillet, SIDE_R)
    foot = (fillet[0], DIP)
    return [arc(sides[0], (LEFT, DIP), joints[0]), arc(crown, joints[0], joints[1]), arc(sides[1], joints[1], touch),
            arc(fillet, touch, foot)], foot, crown[1] - crown_r


def toward(a, b, distance):
    length = math.dist(a, b)
    return (a[0] + (b[0] - a[0]) * distance / length, a[1] + (b[1] - a[1]) * distance / length)


def arc(centre, start, end):
    radius = math.dist(centre, start)
    bisector = (start[0] + end[0] - 2 * centre[0], start[1] + end[1] - 2 * centre[1])
    mid = toward(centre, (centre[0] + bisector[0], centre[1] + bisector[1]), radius)
    return (start, mid, end)


def mirror(points):
    return tuple((2 * CENTRE - x, y) for x, y in reversed(points))


def top_edge():
    """Every arc (start, mid, end) and line (start, end) of the new top, left to right, and the ears' top y."""
    arcs, foot, apex = ear()
    return arcs + [(foot, (2 * CENTRE - foot[0], DIP))] + [mirror(a) for a in reversed(arcs)], apex


def edge_shapes(board):
    return [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]


def xy(v):
    return (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))


def sampled(shape):
    if shape.GetShape() != pcbnew.SHAPE_T_ARC:
        return [xy(shape.GetStart()), xy(shape.GetEnd())]
    centre, start = xy(shape.GetCenter()), xy(shape.GetStart())
    radius, first = math.dist(centre, start), math.atan2(start[1] - centre[1], start[0] - centre[0])
    sweep = math.radians(shape.GetArcAngle().AsDegrees())
    return [(centre[0] + radius * math.cos(first + sweep * i / STEPS), centre[1] + radius * math.sin(first + sweep * i / STEPS))
            for i in range(STEPS + 1)]


def outline(board):
    """The board's outline as one shapely polygon; None when Edge.Cuts is not one closed loop."""
    paths = [sampled(s) for s in edge_shapes(board)]
    ring = paths.pop(0)
    while paths:
        following = next((p for p in paths if min(math.dist(p[0], ring[-1]), math.dist(p[-1], ring[-1])) < TOL), None)
        if following is None:
            return None
        paths.remove(following)
        ring += following[1:] if math.dist(following[0], ring[-1]) < TOL else following[-2::-1]
    loop = Polygon(ring)
    return loop if math.dist(ring[0], ring[-1]) < TOL and loop.is_valid else None


def shape_of(poly_set):
    parts = []
    for i in range(poly_set.OutlineCount()):
        chain = poly_set.Outline(i)
        parts.append(Polygon([xy(chain.CPoint(k)) for k in range(chain.PointCount())]))
    return unary_union(parts)


def copper_of(footprint):
    """A footprint's copper on every copper layer: its pads and its copper drawings."""
    parts = []
    for pad in footprint.Pads():
        for layer in pad.GetLayerSet().CuStack():
            poly = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(poly, layer, 0, 1000, pcbnew.ERROR_INSIDE)
            parts.append(shape_of(poly))
    for item in footprint.GraphicalItems():
        if pcbnew.IsCopperLayer(item.GetLayer()):
            poly = pcbnew.SHAPE_POLY_SET()
            item.TransformShapeToPolygon(poly, item.GetLayer(), 0, 1000, pcbnew.ERROR_INSIDE)
            parts.append(shape_of(poly))
    return unary_union(parts)


def board_copper(board):
    """(name, shapely shape) of every pad, track and via."""
    items = [(f"{fp.GetReference()} pad {pad.GetNumber()}", copper_of_pad(pad)) for fp in board.GetFootprints()
             for pad in fp.Pads() if pad.GetLayerSet().CuStack()]
    for track in board.GetTracks():
        start, end = xy(track.GetStart()), xy(track.GetEnd())
        width = pcbnew.ToMM(track.GetWidth(track.GetLayer()) if track.GetClass() == "PCB_VIA" else track.GetWidth())
        items.append((f"{track.GetClass()} {RC.short(track.GetNetname())} at {start}", LineString([start, end]).buffer(width / 2)
                      if start != end else LineString([start, (start[0], start[1] + 1e-6)]).buffer(width / 2)))
    return items


def copper_of_pad(pad):
    poly = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(poly, pad.GetLayerSet().CuStack()[0], 0, 1000, pcbnew.ERROR_INSIDE)
    return shape_of(poly)


def redraw(board, shapes):
    for item in [s for s in edge_shapes(board) if max(xy(s.GetStart())[1], xy(s.GetEnd())[1]) < DIP + TOL]:
        board.Delete(item)
    for side in edge_shapes(board):
        ends = [xy(side.GetStart()), xy(side.GetEnd())]
        if side.GetShape() == pcbnew.SHAPE_T_SEGMENT and abs(ends[0][0] - ends[1][0]) < TOL and min(e[1] for e in ends) < DIP:
            top = pcbnew.VECTOR2I(mm(ends[0][0]), mm(DIP))
            side.SetStart(top) if ends[0][1] < ends[1][1] else side.SetEnd(top)
    for points in shapes:
        shape = pcbnew.PCB_SHAPE(board)
        shape.SetLayer(pcbnew.Edge_Cuts)
        shape.SetWidth(mm(LINE))
        corners = [pcbnew.VECTOR2I(mm(x), mm(y)) for x, y in points]
        if len(corners) == 3:
            shape.SetShape(pcbnew.SHAPE_T_ARC)
            shape.SetArcGeometry(*corners)
        else:
            shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
            shape.SetStart(corners[0])
            shape.SetEnd(corners[1])
        board.Add(shape)
        KEEP.append(shape)


def grow(board, apex, foot):
    """The left ear's two keep-outs up to OVER above the ear and to PAST the fillet's foot."""
    top, right = mm(apex - OVER), mm(foot + PAST)
    for zone in board.Zones():
        name = zone.GetZoneName()
        if not zone.GetIsRuleArea() or name not in LEFT_AREAS:
            continue
        chain = zone.Outline().Outline(0)
        for k in range(chain.PointCount()):
            p = chain.CPoint(k)
            x = right if p.x > mm(OLD_RIGHT) - mm(TOL) else p.x
            y = top if p.y < mm(OLD_TOP) + mm(TOL) else p.y
            chain.SetPoint(k, pcbnew.VECTOR2I(x, y))
        zone.SetNeedRefill(True)
        zone.UnHatchBorder()
        zone.HatchBorder()


def keep_ground_edge(board, st, foot):
    """A no-pour rule area along ST's board edge at the tab's foot, as wide as the copper-to-edge clearance."""
    for zone in [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == FOOT_AREA]:
        board.Delete(zone)
    gap = pcbnew.ToMM(board.GetDesignSettings().m_CopperEdgeClearance)
    band = st.exterior.buffer(gap, 64).intersection(rect(FOOT - BACK, DIP - gap - 0.05, foot + PAST, DIP + gap + 0.05))
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(FOOT_AREA)
    layers = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        layers.AddLayer(layer)
    zone.SetLayerSet(layers)
    chain = zone.Outline()
    chain.NewOutline()
    for x, y in list(band.exterior.coords)[:-1]:
        chain.Append(mm(x), mm(y))
    for deny in (zone.SetDoNotAllowTracks, zone.SetDoNotAllowVias, zone.SetDoNotAllowPads, zone.SetDoNotAllowFootprints):
        deny(False)
    zone.SetDoNotAllowZoneFills(True)
    board.Add(zone)
    KEEP.append(zone)


def filled(board):
    return {z.GetZoneName(): z.CalculateFilledArea() / 1e12 for z in board.Zones() if not z.GetIsRuleArea()}


def checks(board, first, before, apex):
    """Failures as text; the measured figures are printed."""
    after, st = outline(board), outline(first)
    if after is None:
        return ["Edge.Cuts is not one closed outline"]
    x0, y0, x1, y1 = after.bounds
    failures = [] if abs(x1 - x0 - WIDTH) < TOL and abs(y0 - apex) < 0.01 else [f"outline is {x1 - x0:.3f} x {y1 - y0:.3f} mm"]
    antenna, coil = copper_of(board.FindFootprintByReference(ANTENNA)), copper_of(board.FindFootprintByReference(COIL))
    lost, gained = st.difference(after), after.difference(st)
    near = lost.intersection(antenna.buffer(NEAR)).area
    print(f"outline {x1 - x0:.3f} x {y1 - y0:.3f} mm, {after.area:.0f} mm2 (ST's outline: {st.area:.0f} mm2; "
          f"+{gained.area:.1f}, -{lost.area:.1f}); ears' tops at y {y0:.3f}")
    print(f"antenna copper to the edge {after.exterior.distance(antenna):.3f} mm (ST: {st.exterior.distance(antenna):.3f}); "
          f"FR-4 of ST's board that goes is {lost.distance(antenna):.2f} mm or more from it")
    ears = after.exterior.intersection(rect(LEFT - 1, y0 - 1, RIGHT + 1, DIP + TOL))
    print(f"NFC coil copper to the edge {after.exterior.distance(coil):.3f} mm (before: {before.exterior.distance(coil):.3f}); "
          f"to the ears and the dip {ears.distance(coil):.3f} mm")
    if near > 1e-6:
        failures.append(f"{near:.3f} mm2 of ST's board within {NEAR} mm of the antenna would go")
    if after.exterior.distance(antenna) < ANTENNA_EDGE:
        failures.append(f"antenna copper under {ANTENNA_EDGE} mm from the edge")
    if after.exterior.distance(coil) < before.exterior.distance(coil) - TOL:
        failures.append("NFC coil copper nearer to the edge than before")
    room, old_room = after.buffer(-EDGE), before.buffer(-EDGE)
    failures += [f"{name} is under {EDGE} mm from the new edge" for name, shape in board_copper(board)
                 if old_room.contains(shape) and not room.contains(shape)]
    return failures


def stage(path):
    board, first = pcbnew.LoadBoard(str(path)), pcbnew.LoadBoard(str(RC.FIRST))
    before, fill = outline(board), filled(board)
    if before is not None and before.bounds[1] > DIP - RISE + 1:
        sys.exit("r2_ears: r2_height.py (D-101) moved r2's top edge down; this script draws D-076's ears at their first "
                 "spot and is its record now")
    shapes, apex = top_edge()
    foot = shapes[3][2][0]
    redraw(board, shapes)
    grow(board, apex, foot)
    keep_ground_edge(board, outline(first), foot)
    failures = checks(board, first, before, apex)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    change = {name: area - fill[name] for name, area in filled(board).items()}
    worst = max(change, key=lambda name: abs(change[name]))
    print(f"{len(change)} pours filled; largest change of a fill {change[worst]:+.4f} mm2 ({worst})")
    failures += [f"the fill of {name} changes by {delta:+.4f} mm2" for name, delta in change.items() if abs(delta) > FILL_TOL]
    if failures:
        sys.exit("not written:\n  " + "\n  ".join(failures[:20]))
    print(f"drew {sum(len(s) == 3 for s in shapes)} arcs and {sum(len(s) == 2 for s in shapes)} line; "
          f"{len(edge_shapes(board))} outline items")
    pcbnew.SaveBoard(str(path), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="redraw the top edge of r2 (repeatable)")
    parser.add_argument("--board", type=pathlib.Path, default=RC.TARGET, help="a scratch copy of r2's board")
    parser.add_argument("--pcbnew-stage", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pcbnew_stage:
        stage(args.board)
        return
    if not args.apply:
        parser.error("nothing to do without --apply")
    project_file = args.board.with_suffix(".kicad_pro")
    project = project_file.read_bytes()
    result = subprocess.run([sys.executable, __file__, "--pcbnew-stage", "--board", str(args.board)])
    project_file.write_bytes(project)
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(args.board)], check=True, capture_output=True)
    project_file.write_bytes(project)


if __name__ == "__main__":
    main()
