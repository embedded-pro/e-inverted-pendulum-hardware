#!/usr/bin/env python3
"""r2's power copper: the power entry's L1 pours, the L3 VBAT corridor and GND, the via arrays, the buck's switch node
and hot loop, and the joins the router must not do (D-069).

    python3 scripts/pcb/r2_power.py --apply

power_pours.py (D-056) did this for the first board from hand-drawn polygons; r2's power entry and buck sit elsewhere
(r2_place.py), so the polygons come from r2's pads, with power_pours' pour, via-array and plane-via code:
  - L1 pours, one per net of the power path (docs/power-map.md: 4.2 A, pours, no neck below 2.2 mm): BAT_P (J101 pin 1
    to F101), BAT_F (F101 to Q101's drains), PP_S (Q101's two sources, around gate pin 2), VBAT at Q101 and the TVS,
    VBAT at the buck input (U201 VIN and its input caps). Each is the hull of its pads, 0.5 mm round (PP_S widened away
    from the FET so it passes the gate pin), less the pours made before it (0.3 mm).
  - L3_VBAT on In2.Cu: a corridor from the power entry and the buck input down and across to TI's VBAT pours at the
    bridges, 11.4 mm wide (4.2 A on 0.5 oz inner copper, IPC-2221 at 10 degC, as D-056); L3_GND under the rest.
  - VBAT via arrays from the L1 pours to L3 (power_pours.array): 5 x 0.3 mm at Q101, 2 x 0.3 mm at the buck input.
    Then one via per VBAT pad off the bus where the corridor is under it (power_pours.plane_via).
  - The buck's switch node (U201 SW to L201 and C204, BUCK_SW, F.Cu at its class width) and its input loop (U201's GND
    pin to its input caps' GND pads, F.Cu, no via); then BUCK_SW_QUIET over it on L3 / L4 (power_pours.quiet_area).
  - The joins the autorouter must not do, by maze.Router: the VBAT branches that carry little current to the nearest
    VBAT copper at 0.3 mm (the VBAT divider's top R104 at the ADC pin, the EN divider R201, the soft start C101, the
    VBAT test pad), as D-056 did for TP102 (a documented exception to the 4.2 A class width); the phase-to-VBAT clamps
    D505-D508 to their phase copper and to VBAT at 0.8 mm (PWR_2A).
Checks: each L1 pour deflated by 1.1 mm stays one piece; the corridor deflated by 5.6 mm joins the entry to the drive;
each power-path net is one island. The zones are filled. One shot: a no-op once L3_VBAT is on the board.

    python3 scripts/pcb/r2_power.py --joins

joins every pad of the deliberate nets (JOIN_NETS: VBAT, the phases, the sense nodes and the DRV8711's sense inputs)
that is off its net's main copper, by maze.Router, to the main copper: the clamps at 0.8 mm, VBAT's caps at 0.6 mm,
the sense inputs at their class's 0.15 mm, test pads and motor caps at 0.3 mm. Repeatable: a no-op once none is loose.

Then the pins that stand inside an L1 power pour (SOFT_JOINS: the FETs' gates, the buck's enable and bootstrap, D-073):
no route leaves such a pad while the pour is an obstacle. Their link is laid at SOFT_WIDTH with the L1 power pours
giving way (they are refilled round it), on F.Cu first, then with a via. A link stays only when no L1 pour's copper
path between its pads gets narrower (pour_widths) and no copied pour loses area; otherwise it is taken out again.
Last, the ground pads that only a cut-off piece of a ground fill holds (gnd_fills.cut_off; KiCad's connectivity holds a
zone as one item, so pass 1's "one via per ground island" never saw them): each is linked the same way to the nearest
ground via or through-hole pad, at the widest of GROUND_WIDTHS that fits its pad and routes. NO_THIN pads are left
open: the buck's power ground (U201 pin 4) closes the converter's hot loop, where a thin link would not do.
--board PATH: a scratch copy of r2's folder's board (--joins and --buck).

    python3 scripts/pcb/r2_power.py --buck --board PATH

A proposal, on a scratch copy only until the owner signs the placement (D-073, docs/relayout.md): the buck's input
loop as TI draws it. The hull of L1_VBAT_BUCK covers U201, so no route left pins 1, 2 and 4, and C203 stood 2 mm
east of the pins with its ground on a via. Here C203 sits across pins 3 and 4 (BUCK_PARTS), C201 behind it; pin 3 runs
straight into C203 pad 1 and pin 4 into pad 2 (BUCK_TRACKS); two GND vias beside C203 pad 2 and three VBAT vias to
the L3 corridor (BUCK_VIAS); L1_VBAT_BUCK shrinks to BUCK_POUR; BUCK_EN leaves pin 2 westward to R201. The copper it
replaces is BUCK_GONE. Coordinates are the board's, in mm, for r2's placement as D-072 left it; the stage stops when
an item of BUCK_GONE is not there. One shot: a no-op once C203 is at its new spot.
"""

import argparse
import pathlib
import subprocess
import sys

import pcbnew
from shapely.geometry import LineString, Point, Polygon, box as rect
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import gnd_fills  # noqa: E402
import maze as M  # noqa: E402
import power_pours as PP  # noqa: E402
import r2_seed  # noqa: E402
import route_simple as RS  # noqa: E402

B.pcbnew = pcbnew
mm = pcbnew.FromMM
TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
# name: (net, pads, widen) -- widen: extra mm on the side away from the part's centre (PP_S passes the gate pin)
L1_POURS = {
    "L1_BAT_P": ("BAT_P", ("J101.1", "F101.1"), 0.0),
    "L1_BAT_F": ("BAT_F", ("F101.2", "Q101.7", "Q101.8"), 0.0),
    "L1_PP_S": ("PP_S", ("Q101.1", "Q101.3"), 2.6),
    "L1_VBAT_ENTRY": ("VBAT", ("Q101.5", "Q101.6", "D102.1"), 0.0),
    "L1_VBAT_BUCK": ("VBAT", ("U201.3", "C201.1", "C202.1", "C203.1"), 0.0),
}
ROUND = 0.5
APART = 0.3
CORRIDOR_HALF = 5.7
TI_VBAT = "BOOST-DRV8711 B.Cu VBAT 11"
ARRAYS = {"L1_VBAT_ENTRY": 1.5, "L1_VBAT_BUCK": 0.6}
THIN = (("R104.1", 0.3), ("R201.1", 0.3), ("C101.2", 0.3), ("TP101.1", 0.3), ("TP102.1", 0.3), ("D101.1", 0.3),
        ("C102.2", 0.3), ("C506.1", 0.6))
CLAMPS = ("D505", "D506", "D507", "D508")
CLAMP_WIDTH = 0.8
SW_WIDTH = 0.3
LOOP_WIDTH = 0.6
# The deliberate nets the router leaves out (r2_route.py) whose pads --joins ties to the net's main copper: VBAT's
# branches, the phases and the sense nodes with the parts beside the copies (clamps, test pads, motor caps, sense
# filters; r2_place.py may move them off the copies' copper).
JOIN_NETS = ("VBAT", "MOT_L_P", "MOT_L_N", "MOT_R_P", "MOT_R_N", "SENSE_A", "SENSE_B", "DRV_AISENP", "DRV_AISENN",
             "DRV_BISENP", "DRV_BISENN")
SENSE_WIDTH = 0.15
VBAT_BRANCH = 0.6
BRANCH = 0.3
SOFT_JOINS = ("PP_G", "BUCK_EN", "BUCK_BST")
SOFT_WIDTH = 0.2
GROUND_WIDTHS = (0.3, 0.2, 0.15)
GROUND_REACH = 8
NO_THIN = ("U201.4",)
WIDTH_STEP = 0.02
VENDOR_ZONES = ("BOOST-DRV8711", "MB1355", "MB1163")
INNER_GAP = 0.2
BUCK_PARTS = (("C203", 75.0, 78.195, 0.0), ("C201", 75.9, 80.07, 0.0))
BUCK_GONE = (((74.35, 77.65),), ((76.85, 77.40),), ((77.97, 75.45), (77.28, 76.15)), ((76.90, 74.97), (76.90, 74.12)),
             ((77.35, 74.88), (78.25, 74.88)), ((78.25, 74.88), (78.60, 75.22)), ((78.60, 75.22), (78.60, 76.22)),
             ((78.60, 76.22), (78.20, 76.62)), ((78.20, 76.62), (78.20, 77.62)), ((78.20, 77.62), (77.40, 78.42)))
BUCK_TRACKS = (("U201.3", 0.3, ((74.4, 76.79), (74.4, 78.0))),
               ("U201.4", 0.3, ((74.9, 76.79), (74.9, 77.3), (75.5, 77.9))),
               ("U201.4", 0.4, ((75.855, 78.195), (76.65, 77.4))),
               ("U201.4", 0.4, ((75.775, 78.195), (76.345, 78.195), (76.8, 78.65))),
               ("U201.4", 0.5, ((76.8, 78.65), (77.3, 79.15), (77.3, 79.8))),
               ("U201.2", 0.15, ((73.9, 76.79), (73.9, 77.17), (73.65, 77.42), (72.75, 77.42), (72.3, 77.87), (72.3, 79.3))))
BUCK_VIAS = (("U201.4", (76.65, 77.4)), ("U201.4", (76.8, 78.65)), ("U201.3", (72.95, 78.3)), ("U201.3", (73.3, 79.2)),
             ("U201.3", (70.78, 78.4)))
BUCK_VIA = (0.6, 0.3)
BUCK_POUR = ((72.6, 77.8), (74.85, 77.8), (74.85, 78.75), (75.1, 79.0), (75.1, 81.05), (73.75, 81.05), (72.6, 79.9))
KEEP = []


def use(board):
    global TARGET, PROJECT
    TARGET = pathlib.Path(board).resolve()
    PROJECT = TARGET.with_suffix(".kicad_pro")


def pad(board, name):
    ref, number = name.split(".")
    return next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number)


def pad_box(p):
    b = p.GetBoundingBox()
    return rect(pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))


def l1_shape(board, pads, widen):
    shapes = [pad_box(pad(board, name)) for name in pads]
    hull = unary_union(shapes).convex_hull.buffer(ROUND, join_style=2)
    if widen:
        fp = board.FindFootprintByReference(pads[0].split(".")[0])
        cx = pcbnew.ToMM(fp.GetPosition().x)
        x0, y0, x1, y1 = hull.bounds
        side = 1 if (x0 + x1) / 2 > cx else -1
        grown = rect(x1, y0, x1 + widen, y1) if side > 0 else rect(x0 - widen, y0, x0, y1)
        hull = unary_union([hull, grown]).convex_hull
    return hull


def zone(board, name, layer, net, shape, priority, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetZoneName(name)
    z.SetAssignedPriority(priority)
    outline = z.Outline()
    outline.NewOutline()
    for x, y in list(shape.exterior.coords)[:-1]:
        outline.Append(mm(round(x, 4)), mm(round(y, 4)))
    z.SetLocalClearance(mm(PP.CLEARANCE))
    z.SetMinThickness(mm(PP.MIN_WIDTH))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(PP.THERMAL_GAP))
    z.SetThermalReliefSpokeWidth(mm(PP.THERMAL_SPOKE))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    KEEP.append(z)
    return z


def corridor_shape(board, l1):
    """The entry and buck pours' area, a band down and across to TI's VBAT pours, and those pours' area."""
    entry = unary_union([l1["L1_VBAT_ENTRY"], l1["L1_VBAT_BUCK"], l1["L1_BAT_F"], l1["L1_PP_S"]])
    x0, y0, x1, y1 = entry.bounds
    cx = (x0 + x1) / 2
    ti = PP.zone_named(board, TI_VBAT).Outline().BBox()
    tx0, ty0, tx1, ty1 = (pcbnew.ToMM(v) for v in (ti.GetLeft(), ti.GetTop(), ti.GetRight(), ti.GetBottom()))
    head = rect(cx - CORRIDOR_HALF, y0 - 1.0, cx + CORRIDOR_HALF, y1 + 1.0).union(entry.buffer(1.0))
    ty = (ty0 + ty1) / 2
    band = LineString([(cx, y1), (cx, ty), (tx0 + CORRIDOR_HALF, ty)]).buffer(CORRIDOR_HALF, cap_style=2, join_style=2)
    whole = unary_union([head, band, rect(tx0, ty0, tx1, ty1)])
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    edge = rect(*(pcbnew.ToMM(v) for v in (outline.BBox().GetLeft(), outline.BBox().GetTop(), outline.BBox().GetRight(),
                                           outline.BBox().GetBottom()))).buffer(-0.6, join_style=2)
    return whole.intersection(edge).simplify(0.01), (cx, (y0 + y1) / 2), ((tx0 + tx1) / 2, ty)


def to_poly(shape):
    poly = pcbnew.SHAPE_POLY_SET()
    poly.NewOutline()
    for x, y in list(shape.exterior.coords)[:-1]:
        poly.Append(mm(x), mm(y))
    return poly


def join(board, router, islands, start, width, layers=(0, 1), allow_vias=True, main=None):
    """Route start (a pad) to the nearest copper of its net not on its island (on the main island when given, so a
    branch never ends on another loose pad)."""
    terms = [t for t in RS.terminals(board)[start.GetNetCode()]
             if islands.find(RS.uid(t.item)) != islands.find(RS.uid(start))
             and (main is None or islands.find(RS.uid(t.item)) == main)]
    here = RS.Terminal(start, start.GetPosition())
    why = "no other copper of the net"
    for margins in ((6.0, 14.0), (12.0, 24.0)):
        for t in sorted(terms, key=lambda t: (t.at - start.GetPosition()).EuclideanNorm())[:12]:
            result, why = router.route(here, t, mm(width), allow_vias=allow_vias, via_cost=3.0, layers=layers,
                                       margins=margins)
            if result and inner_clash(board, result[1]):
                why = inner_clash(board, result[1])
                for item in result[0] + result[1]:
                    board.Remove(item)
                KEEP.extend(result[0] + result[1])
                continue
            if result:
                islands.union(RS.uid(start), RS.uid(t.item))
                return f"joined to {t.name()} at {width} mm, {len(result[1])} via(s)"
    return f"not joined ({why})"


def inner_clash(board, vias):
    """A new via against L3's tracks. The joins route on L1 / L4, so maze does not look at L3, where D-072 put
    signals: a via laid here can land on one."""
    for via in vias:
        ring = pcbnew.SHAPE_CIRCLE(via.GetPosition(), via.GetWidth(pcbnew.In2_Cu) // 2)
        for track in board.GetTracks():
            if track.GetClass() == "PCB_VIA" or track.GetNetCode() == via.GetNetCode() or not track.IsOnLayer(pcbnew.In2_Cu):
                continue
            if track.GetEffectiveShape(pcbnew.In2_Cu).Collide(ring, mm(INNER_GAP)):
                return f"its via would touch {RS.short(track.GetNetname())} on L3"
    return None


def main_island(board, islands, net):
    """The island holding most of the net's copper (the bus)."""
    code = PP.net_of(board, net).GetNetCode()
    counts = {}
    for t in RS.terminals(board)[code]:
        root = islands.find(RS.uid(t.item))
        counts[root] = counts.get(root, 0) + 1
    return max(counts, key=counts.get) if counts else None


def rebuild(board):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    world = RS.World(board)
    islands = RS.Islands(board)
    return world, islands, M.Router(board, world, islands)


def checks(board, ends):
    problems = []
    for name in L1_POURS:
        fill = PP.zone_named(board, name).GetFilledPolysList(pcbnew.F_Cu)
        if fill.OutlineCount() != 1:
            problems.append(f"{name}: {fill.OutlineCount()} pieces")
        elif PP.deflated_pieces(fill, PP.NECK).OutlineCount() != 1:
            problems.append(f"{name}: a neck below 2.2 mm")
    body = pcbnew.SHAPE_POLY_SET(PP.zone_named(board, PP.L3_VBAT).Outline())
    shrunk = PP.deflated_pieces(body, PP.CORRIDOR_NECK)
    where = [next((i for i in range(shrunk.OutlineCount()) if shrunk.Outline(i).PointInside(pcbnew.VECTOR2I(mm(x), mm(y)))),
                  None) for x, y in ends]
    if None in where or where[0] != where[1]:
        problems.append("L3_VBAT: the corridor deflated by 5.6 mm does not join the entry to the drive")
    board.BuildConnectivity()
    islands = RS.Islands(board)
    for name in ("BAT_P", "BAT_F", "PP_S", "VBAT"):
        code = PP.net_of(board, name).GetNetCode()
        roots = {islands.find(RS.uid(p)) for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() == code}
        if len(roots) != 1:
            problems.append(f"{name}: {len(roots)} islands")
    return problems


def from_poly(poly_set):
    pieces = []
    for i in range(poly_set.OutlineCount()):
        shell = [(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)) for p in (poly_set.Outline(i).CPoint(k)
                                                               for k in range(poly_set.Outline(i).PointCount()))]
        holes = [[(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)) for p in (poly_set.Hole(i, j).CPoint(k)
                                                               for k in range(poly_set.Hole(i, j).PointCount()))]
                 for j in range(poly_set.HoleCount(i))]
        pieces.append(Polygon(shell, holes).buffer(0))
    return unary_union(pieces)


def path_width(shape, a, b):
    """The width of the widest copper path from a to b in shape: twice the largest erosion that leaves them joined."""
    depth = 0.0
    while True:
        eroded = shape.buffer(-(depth + WIDTH_STEP))
        pieces = getattr(eroded, "geoms", [eroded])
        reach = depth + 2 * WIDTH_STEP
        if not any(not g.is_empty and g.buffer(reach).intersects(a) and g.buffer(reach).intersects(b) for g in pieces):
            return 2 * depth
        depth += WIDTH_STEP


def pour_widths(board):
    """Per L1 pour, the copper path's width from its first pad to each other pad (filled zones)."""
    widths = {}
    for name, (_, pads, _) in L1_POURS.items():
        boxes = [pad_box(pad(board, p)) for p in pads]
        shape = unary_union([from_poly(PP.zone_named(board, name).GetFilledPolysList(pcbnew.F_Cu))] + boxes)
        for other, box in zip(pads[1:], boxes[1:]):
            widths[f"{name} {pads[0]}-{other}"] = path_width(shape, boxes[0], box)
    return widths


def vendor_areas(board):
    return {(z.GetZoneName(), layer): z.GetFilledPolysList(layer).Area()
            for z in board.Zones() if not z.GetIsRuleArea() and z.GetZoneName().startswith(VENDOR_ZONES)
            for layer in z.GetLayerSet().CuStack()}


def worse(board, before):
    """What a new link spoils: an L1 pour's path that got narrower, or a copied pour that lost copper."""
    widths, areas = before
    now = pour_widths(board)
    for key, was in widths.items():
        if now[key] < was - WIDTH_STEP / 2:
            return f"{key} would narrow from {was:.2f} to {now[key]:.2f} mm"
    for key, area in vendor_areas(board).items():
        if area < areas[key] - mm(0.1) * mm(0.1):
            return f"{key[0]} would lose copper"
    return None


def net_targets(main):
    def pick(board, islands, start):
        return [t for t in RS.terminals(board)[start.GetNetCode()]
                if islands.find(RS.uid(t.item)) != islands.find(RS.uid(start))
                and islands.find(RS.uid(t.item)) == islands.find(main)]
    return pick


def plane_targets(board, islands, start):
    return [t for t in RS.terminals(board)[start.GetNetCode()]
            if t.kind == "via" or (t.kind == "pad" and t.item.HasHole())]


def soft_join(board, start, pick, width=SOFT_WIDTH, reach=6):
    """Link a pad that an L1 power pour or a cut-off fill piece holds to its net's copper, the L1 power pours giving
    way (D-073). pick(board, islands, start): the terminals it may end on."""
    soft = frozenset(PP.net_of(board, net).GetNetCode() for net, _, _ in L1_POURS.values())
    before = pour_widths(board), vendor_areas(board)
    here = RS.Terminal(start, start.GetPosition())
    why = "no other copper of the net"
    for layers in ((0,), (0, 1)):
        world, islands, router = rebuild(board)
        terms = sorted(pick(board, islands, start), key=lambda t: (t.at - start.GetPosition()).EuclideanNorm())[:reach]
        for t in terms:
            result, why = router.route(here, t, mm(width), allow_vias=len(layers) > 1, via_cost=3.0, layers=layers,
                                       margins=(4.0, 8.0), soft_pours=soft)
            if not result:
                continue
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            why = inner_clash(board, result[1]) or worse(board, before)
            if why is None:
                return f"joined to {t.name()} at {width} mm, the pours round it, {len(result[1])} via(s)"
            for item in result[0] + result[1]:
                board.Remove(item)
            KEEP.extend(result[0] + result[1])
            world, islands, router = rebuild(board)
    return f"not joined ({why})"


def cut_off_pads(board):
    """The ground pads that only a cut-off piece of a ground fill holds."""
    gnd = board.FindNet("GND").GetNetCode()
    names = tuple(sorted({z.GetZoneName() for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetCode() == gnd}))
    pads = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() == gnd and not p.HasHole()]
    found = {}
    for _, layer, piece in gnd_fills.cut_off(board, names):
        for p in pads:
            if p.IsOnLayer(layer) and piece.Collide(p.GetEffectiveShape(layer), 0):
                found[f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}"] = p
    return found


def ground_joins(board, report):
    done, tried = 0, set()
    while True:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        loose = {name: p for name, p in cut_off_pads(board).items() if name not in tried}
        if not loose:
            return done
        name = min(loose)
        tried.add(name)
        p = loose[name]
        if name in NO_THIN:
            report.append(f"{name} (GND, off the plane): left open (a power ground: no thin link)")
            continue
        side = pcbnew.ToMM(min(p.GetSize().x, p.GetSize().y))
        for width in [w for w in GROUND_WIDTHS if w <= side + 1e-6] or GROUND_WIDTHS[-1:]:
            result = soft_join(board, p, plane_targets, width, GROUND_REACH)
            if result.startswith("joined"):
                break
        report.append(f"{name} (GND, off the plane): {result}")
        done += result.startswith("joined")


def soft_joins(board, report):
    done = 0
    for net in SOFT_JOINS:
        code = PP.net_of(board, net).GetNetCode()
        while True:
            world, islands, router = rebuild(board)
            main = main_island(board, islands, net)
            loose = [p for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()) for p in fp.Pads()
                     if p.GetNetCode() == code and islands.find(RS.uid(p)) != main]
            tried = {line.split(" ")[0] for line in report}
            loose = [p for p in loose if f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" not in tried]
            if not loose:
                break
            p = loose[0]
            anchor = next(t.item for t in RS.terminals(board)[code] if islands.find(RS.uid(t.item)) == main)
            result = soft_join(board, p, net_targets(RS.uid(anchor)))
            report.append(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()} ({net}): {result}")
            done += result.startswith("joined")
    return done


def join_width(ref, net):
    """The clamps carry the phase current (PWR_2A); VBAT's caps a branch; the DRV8711's sense inputs their SENSE class
    width; test pads and the motor caps a branch."""
    if ref in CLAMPS:
        return CLAMP_WIDTH
    if net.startswith("DRV_") and "ISEN" in net:
        return SENSE_WIDTH
    if net == "VBAT":
        return VBAT_BRANCH
    return BRANCH


def joins_stage():
    """Join every pad of JOIN_NETS that is off its net's main copper; repeatable (a no-op once none is)."""
    board = pcbnew.LoadBoard(str(TARGET))
    world, islands, router = rebuild(board)
    report, done = [], 0
    for net in JOIN_NETS:
        code = PP.net_of(board, net).GetNetCode()
        main = main_island(board, islands, net)
        loose = [p for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()) for p in fp.Pads()
                 if p.GetNetCode() == code and islands.find(RS.uid(p)) != main]
        for p in loose:
            if islands.find(RS.uid(p)) == main:
                continue
            ref = p.GetParentFootprint().GetReference()
            width = join_width(ref, net)
            result = join(board, router, islands, p, width, main=main)
            report.append(f"{ref}.{p.GetNumber()} ({net}): {result}")
            if result.startswith("joined"):
                done += 1
                world, islands, router = rebuild(board)
                main = main_island(board, islands, net)
    done += soft_joins(board, report)
    done += ground_joins(board, report)
    for line in report:
        print(line)
    if not done:
        print("no pad of the deliberate nets left to join" if not report else "nothing joined")
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(TARGET), board)


def at(point, x, y, slack=0.02):
    return abs(pcbnew.ToMM(point.x) - x) < slack and abs(pcbnew.ToMM(point.y) - y) < slack


def buck_gone(board):
    """The items of BUCK_GONE on the board: a via by its spot, an F.Cu track by its two ends."""
    tracks, found = list(board.GetTracks()), []
    for ends in BUCK_GONE:
        via = len(ends) == 1
        match = [t for t in tracks if (t.GetClass() == "PCB_VIA") == via and (via or t.GetLayer() == pcbnew.F_Cu)
                 and any(at(t.GetStart(), *a) and at(t.GetEnd(), *b) for a, b in ((ends[0], ends[-1]), (ends[-1], ends[0])))]
        if len(match) != 1:
            sys.exit(f"--buck: {'via' if via else 'track'} {ends} is not on the board ({len(match)} found); nothing changed")
        found.append(match[0])
    return found


def buck_stage():
    board = pcbnew.LoadBoard(str(TARGET))
    first = board.FindFootprintByReference(BUCK_PARTS[0][0])
    if at(first.GetPosition(), *BUCK_PARTS[0][1:3]):
        print("the buck's input loop is on the board: nothing to do")
        sys.exit(3)
    gone = buck_gone(board)
    KEEP.extend(gone)
    for item in gone:
        board.Remove(item)
    for ref, x, y, angle in BUCK_PARTS:
        fp = board.FindFootprintByReference(ref)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientationDegrees(angle)
    for name, width, points in BUCK_TRACKS:
        for a, b in zip(points, points[1:]):
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
            track.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
            track.SetWidth(mm(width))
            track.SetLayer(pcbnew.F_Cu)
            track.SetNet(pad(board, name).GetNet())
            board.Add(track)
    for name, (x, y) in BUCK_VIAS:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        via.SetWidth(pcbnew.F_Cu, mm(BUCK_VIA[0]))
        via.SetDrill(mm(BUCK_VIA[1]))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(pad(board, name).GetNet())
        board.Add(via)
    pour = PP.zone_named(board, "L1_VBAT_BUCK").Outline()
    pour.RemoveAllContours()
    pour.NewOutline()
    for x, y in BUCK_POUR:
        pour.Append(mm(x), mm(y))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    islands = RS.Islands(board)
    for name in ("U201.2", "U201.3", "U201.4", "C201.1", "C202.1", "C203.1", "C201.2", "C203.2"):
        p = pad(board, name)
        net = RS.short(p.GetNetname())
        joined = islands.find(RS.uid(p)) == main_island(board, islands, net)
        print(f"{name} ({net}): {'on its net' if joined else 'NOT joined'}")
    pcbnew.SaveBoard(str(TARGET), board)


def stage():
    board = pcbnew.LoadBoard(str(TARGET))
    if any(z.GetZoneName() == PP.L3_VBAT for z in board.Zones()):
        print("r2's power copper is on the board: nothing to do")
        sys.exit(3)
    l1, made = {}, []
    for name, (net, pads, widen) in L1_POURS.items():
        shape = l1_shape(board, pads, widen)
        for other in made:
            shape = shape.difference(other.buffer(APART))
        shape = max(shape.geoms, key=lambda g: g.area) if hasattr(shape, "geoms") else shape
        l1[name] = shape
        made.append(shape)
        zone(board, name, pcbnew.F_Cu, PP.net_of(board, net), shape, 2, solid=True)
    corridor, entry_end, drive_end = corridor_shape(board, l1)
    zone(board, PP.L3_VBAT, pcbnew.In2_Cu, PP.net_of(board, "VBAT"), corridor, 1)
    PP.pour(board, PP.L3_GND, pcbnew.In2_Cu, PP.net_of(board, "GND"), None, 0, pcbnew.ZONE_CONNECTION_THT_THERMAL)
    report = []
    world, islands, router = rebuild(board)
    # buck: switch node and input loop on F.Cu first, before vias crowd them
    sw = [p for p in (pad(board, "U201.5"), pad(board, "L201.1"), pad(board, "C204.2"))]
    for p in sw[1:]:
        report.append(f"BUCK_SW {p.GetParentFootprint().GetReference()}.{p.GetNumber()}: "
                      + join(board, router, islands, p, SW_WIDTH, layers=(0,), allow_vias=False))
    gnd_pin = next(p for p in board.FindFootprintByReference("U201").Pads() if RS.short(p.GetNetname()) == "GND")
    for name in ("C203.2", "C201.2", "C202.2"):
        p = pad(board, name)
        result, why = router.route(RS.Terminal(p, p.GetPosition()), RS.Terminal(gnd_pin, gnd_pin.GetPosition()),
                                   mm(LOOP_WIDTH), allow_vias=False, layers=(0,), margins=(4.0, 8.0))
        report.append(f"input loop {name} -> U201.{gnd_pin.GetNumber()}: " + ("F.Cu" if result else f"not joined ({why})"))
    quiet = PP.quiet_area(board)
    KEEP.append(quiet)
    world, islands, router = rebuild(board)
    plane = to_poly(corridor)
    plane.Deflate(mm(0.6), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    for name, target in ARRAYS.items():
        vias, total = PP.array(board, world, router, name, target, plane)
        report.append(f"{name}: {len(vias)} vias, drills {total:.2f} mm (target {target:.2f})")
    world, islands, router = rebuild(board)
    main = islands.find(RS.uid(PP.zone_named(board, PP.L3_VBAT)))
    code = PP.net_of(board, "VBAT").GetNetCode()
    thin = {name for name, _ in THIN} | {f"{ref}.1" for ref in CLAMPS}
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        for p in fp.Pads():
            name = f"{fp.GetReference()}.{p.GetNumber()}"
            if p.GetNetCode() != code or p.HasHole() or name in thin or islands.find(RS.uid(p)) == main:
                continue
            via, size = PP.plane_via(board, world, router, p, plane)
            if via:
                islands.union(RS.uid(p), main)
                islands.union(RS.uid(via), main)
                report.append(f"{name}: via {size[1]:.2f} / {size[0]:.2f} to L3")
    world, islands, router = rebuild(board)
    for name, width in THIN:
        p = pad(board, name)
        net = RS.short(p.GetNetname())
        report.append(f"{name} ({net} branch): " + join(board, router, islands, p, width,
                                                          main=main_island(board, islands, net)))
        world, islands, router = rebuild(board)
    for ref in CLAMPS:
        for p in board.FindFootprintByReference(ref).Pads():
            net = RS.short(p.GetNetname())
            report.append(f"{ref}.{p.GetNumber()} ({net}): "
                          + join(board, router, islands, p, CLAMP_WIDTH, main=main_island(board, islands, net)))
            world, islands, router = rebuild(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    for line in report:
        print(line)
    problems = checks(board, (entry_end, drive_end))
    for line in problems:
        print("CHECK:", line)
    pcbnew.SaveBoard(str(TARGET), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="add r2's power copper (one shot)")
    parser.add_argument("--joins", action="store_true", help="join the deliberate nets' loose pads (repeatable)")
    parser.add_argument("--buck", action="store_true", help="scratch only: the buck's input loop as TI draws it (D-073)")
    parser.add_argument("--pcbnew-stage", choices=("apply", "joins", "buck"), help=argparse.SUPPRESS)
    parser.add_argument("--board", type=pathlib.Path, help="with --joins or --buck: a scratch copy of r2's folder's board")
    args = parser.parse_args()
    if args.board:
        if args.apply:
            parser.error("--board goes with --joins or --buck")
        use(args.board)
    if args.pcbnew_stage:
        {"apply": stage, "joins": joins_stage, "buck": buck_stage}[args.pcbnew_stage]()
        return
    if args.apply + args.joins + args.buck != 1:
        parser.error("give one of --apply, --joins, --buck")
    if args.buck and not args.board:
        parser.error("--buck is a proposal: give it a scratch copy with --board (D-073)")
    project = PROJECT.read_bytes()
    command = [sys.executable, __file__, "--pcbnew-stage", "apply" if args.apply else "joins" if args.joins else "buck"]
    result = subprocess.run(command + (["--board", str(TARGET)] if args.board else []))
    PROJECT.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
