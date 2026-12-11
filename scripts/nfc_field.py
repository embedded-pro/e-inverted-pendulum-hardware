#!/usr/bin/env python3
"""The board's round NFC coil with the copper and the parts round it, by a filament solver (D-079, docs/nfc.md).

scripts/nfc_round_coil.py takes the coil alone and uniform current. This script solves the coil as it is on the
board, at 13.56 MHz, alone and with the copper and parts near it, and ST's ANT14 the same way. It reads the board and
writes nothing to it.

Solver: the kit's peec.py (rf-layout §13): partial inductances of straight filaments, loop analysis. No case runs
before the known-answer tests pass (tests).

Model:
- Round coil: AE801's arcs and lines on F.Cu and B.Cu from the board, arcs as chords STEP long, each track split
  across its width into strips (current crowds at the edges at 13.56 MHz). The two plated holes join the layers. The
  port is at the two SMD pads.
- ANT14: scripts/pcb/mb1163_nfc.json, walked by scripts/nfc_coil.py, its runs in pieces twice STEP long. Its strips
  end square at the corners (peec.py, Network.track).
- Copper heights and thicknesses: scripts/pcb/common.py STACKUP. Copper 5.8e7 S/m.
- A copper sheet: a grid of bars one cell wide, on the shape drawn in by half a cell. The layers are not tied.
- A part: a copper plate of its F.Fab outline at half its height (PARTS).
- The battery: a copper plate of its outline under the board (BATTERY_GAP).

Cases: R0 the round coil alone; R1 with the board's filled pours as they are; R2 with pours on all four layers as far as
NFC_POUR_GAP allows; R3 with SW101; R4 with the buck (U201, L201); R5 with the battery; R6 = R2 + R3 + R4 + R5;
A0 ANT14 alone, on ST's board and on our stack-up; A1 ANT14 with ST's ground pours on MB1163.

Not in the solver, and estimated beside it: the capacitance between the stacked spirals (parallel plates, a third of it
at the terminals: the voltage between the layers rises along the winding) and what steel and ferrite add (an upper
bound from a body's volume and its demagnetising factor: A. Aharoni, J. Appl. Phys. 83(6), 1998).

What-ifs, beside the cases: SW101's plate lower, higher and with steel's surface resistance (STEEL); the battery's
foil against the board; a closed track round the coil, which the board does not have (LOOP).

Run: /opt/kicad-python/bin/python3 scripts/nfc_field.py [--tests] [--no-convergence] [--picture]
     -> simulation/results/nfc_field.json; pictures in the gitignored simulation/work/nfc_field/.
It writes no result when a test fails, when a second setting moves L by more than CONVERGED, or without the
convergence runs.
"""

import argparse
import json
import math
import pathlib
import sys
import time

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "pcb"))
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "rf-layout" / "scripts"))
import common  # noqa: E402
import nfc_coil as ANT14  # noqa: E402
import nfc_round_coil as ROUND  # noqa: E402
import peec  # noqa: E402 (the kit's filament solver, rf-layout §13)
from common import BATTERY, ORIGIN, STACKUP  # noqa: E402 (battery: D-101)

RESULT = ROOT / "simulation" / "results" / "nfc_field.json"
WORK = ROOT / "simulation" / "work" / "nfc_field"
BOARD = common.BOARD
FREQUENCY = ANT14.F_CARRIER
OMEGA = 2 * math.pi * FREQUENCY
EPS0 = 8.8541878128e-12
SHARES = {1: (1,), 3: (1, 2, 1), 5: (1, 2, 4, 2, 1), 7: (1, 2, 4, 8, 4, 2, 1)}
BASE = {"step": 1.5, "strips": 5, "cell": 1.5, "part_cell": 0.5, "window": 40.0, "gauss": 1}
FINER = {"step": 0.75, "strips": 7, "cell": 1.0, "part_cell": 0.35, "window": 55.0, "gauss": 2}
COIL_KNOBS, SHEET_KNOBS = ("step", "strips", "gauss"), ("cell", "window")
KNOBS = {"R0": COIL_KNOBS, "A0": COIL_KNOBS, "A0 ours": COIL_KNOBS, "R1": SHEET_KNOBS, "R2": SHEET_KNOBS,
         "R5": SHEET_KNOBS, "A1": SHEET_KNOBS + COIL_KNOBS, "R3": ("part_cell",), "R4": ("part_cell",),
         "R6": tuple(BASE)}
CONVERGED = 0.01
MATCH = ROUND.MATCH
PLATING = 0.02  # ASSUMPTION: copper in a plated hole, mm; it sets 1 mOhm of the coil's resistance
BATTERY_GAP = 1.0  # ASSUMPTION: the battery's foil below B.Cu, mm (the cradle's floor is not drawn yet)
ST_ER = 4.5  # ASSUMPTION: MB1163's FR-4; ST gives no value
STEEL = (100.0, 6.0e6)  # ASSUMPTION: SW101's shell as low-carbon steel: relative permeability, conductivity S/m
LOOP = (1.0, 0.2)  # the what-if closed track: mm outside the coil's copper, mm wide
PARTS = {  # body height above the board, mm
    "SW101": (5.0, "ASSUMPTION: SS-12D10L5's shell, from the part family (docs/mechanical.md)"),
    "U201": (0.6, "TPS62933F, SOT-583 (DRL): 0.6 mm max"),
    "L201": (3.0, "SWPA4030S: 3.0 mm max"),
}
MAGNETIC = ("SW101", "L201")
LIMITS = {"rings": 0.01, "shorted ring": 0.01, "plane": 0.03, "rectangle": 0.01, "round coil": 0.05, "ANT14": 0.05}


def heights():
    """Each copper layer's centre below F.Cu's centre (mm, negative down) and its thickness."""
    names = [row[0] for row in STACKUP]
    rows = STACKUP[names.index("F.Cu"):names.index("B.Cu") + 1]
    depth, z, thick = 0.0, {}, {}
    for name, kind, mm, *_ in rows:
        if kind == "copper":
            z[name], thick[name] = rows[0][2] / 2 - depth - mm / 2, mm
        depth += mm
    return z, thick


def our_er():
    """The stack-up's dielectrics between F.Cu and B.Cu as one: total distance and effective permittivity."""
    names = [row[0] for row in STACKUP]
    rows = STACKUP[names.index("F.Cu") + 1:names.index("B.Cu")]
    prepreg = next(row[4] for row in rows if row[1] == "prepreg")
    pairs = [(row[2], row[4] if row[1] != "copper" else prepreg) for row in rows]
    distance = sum(d for d, _ in pairs)
    return distance, distance / sum(d / er for d, er in pairs)


def arc_points(start, mid, end, step):
    """An arc through three points as a polygon of chords up to `step` long that holds the arc's area."""
    (ax, ay), (bx, by), (cx, cy) = start, mid, end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax ** 2 + ay ** 2) * (by - cy) + (bx ** 2 + by ** 2) * (cy - ay) + (cx ** 2 + cy ** 2) * (ay - by)) / d
    uy = ((ax ** 2 + ay ** 2) * (cx - bx) + (bx ** 2 + by ** 2) * (ax - cx) + (cx ** 2 + cy ** 2) * (bx - ax)) / d
    radius = math.dist((ux, uy), start)
    first, middle, last = (math.atan2(p[1] - uy, p[0] - ux) for p in (start, mid, end))
    sweep = (last - first) % (2 * math.pi)
    if (middle - first) % (2 * math.pi) > sweep:
        sweep -= 2 * math.pi
    count = max(2, math.ceil(radius * abs(sweep) / step))
    angle = sweep / count
    out = radius * math.sqrt(abs(angle) / math.sin(abs(angle)))
    inner = [(ux + out * math.cos(first + angle * k), uy + out * math.sin(first + angle * k)) for k in range(1, count)]
    return [start] + inner + [end]


def line_points(start, end, step):
    count = max(1, math.ceil(math.dist(start, end) / step))
    return [(start[0] + (end[0] - start[0]) * k / count, start[1] + (end[1] - start[1]) * k / count)
            for k in range(count + 1)]


def barrel(drill, length):
    """A plated hole as a tube: resistance, ohm, and inductance, H."""
    resistance = length * 1e-3 / (peec.SIGMA_CU * math.pi * drill * 1e-3 * PLATING * 1e-3)
    return resistance, peec.MU0 / (2 * math.pi) * length * 1e-3 * (math.log(4 * length / drill) - 1)


def mm(point):
    import pcbnew
    return (pcbnew.ToMM(point.x), pcbnew.ToMM(point.y))


def key(layer, point):
    return ("coil", layer, round(point[0], 4), round(point[1], 4))


def round_coil(net, board, step, strips):
    """AE801 from the board. Returns each layer's copper as a shape, for the picture and the capacitance."""
    import pcbnew
    z, thick = heights()
    footprint = board.FindFootprintByReference("AE801")
    copper = {"F.Cu": [], "B.Cu": []}
    for item in footprint.GraphicalItems():
        layer = item.GetLayerName()
        if layer not in copper or item.GetClass() != "PCB_SHAPE":
            continue
        width = pcbnew.ToMM(item.GetWidth())
        if item.GetShape() == pcbnew.SHAPE_T_ARC:
            points = arc_points(mm(item.GetStart()), mm(item.GetArcMid()), mm(item.GetEnd()), step)
            fine = arc_points(mm(item.GetStart()), mm(item.GetArcMid()), mm(item.GetEnd()), 0.1)
        else:
            points = fine = line_points(mm(item.GetStart()), mm(item.GetEnd()), step)
        net.track(points, z[layer], width, thick[layer], [net.node(key(layer, p)) for p in points], SHARES[strips])
        copper[layer].append(LineString(fine).buffer(width / 2, cap_style=2))
    terminals = {}
    for pad in footprint.Pads():
        at = mm(pad.GetPosition())
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            terminals[pad.GetNumber()] = net.node(key("F.Cu", at))
        else:
            net.branch(net.node(key("F.Cu", at)), net.node(key("B.Cu", at)),
                       *barrel(pcbnew.ToMM(pad.GetDrillSize().x), z["F.Cu"] - z["B.Cu"]))
    net.port(terminals["1"], terminals["2"])
    return {layer: unary_union(shapes) for layer, shapes in copper.items()}


def ant14(net, data, distance, step, strips):
    """ANT14 in MB1163's frame, F.Cu at 0 and B.Cu `distance` below, its runs in pieces up to `step` long.
    Returns each layer's copper as a shape."""
    path, _ = ANT14.walk(data)
    z = {"F.Cu": 0.0, "B.Cu": -distance}
    copper = {"F.Cu": [], "B.Cu": []}
    hole = data["coil"]["layer_changes"][0]["drill"]
    count, node = 0, net.node(("ant14", 0))
    first, k = node, 0
    while k < len(path):
        layer, width = path[k][2], path[k][3]
        corners = [path[k][0]]
        while k < len(path) and path[k][2] == layer and path[k][3] == width:
            corners.append(path[k][1])
            k += 1
        points = [corners[0]]
        for a, b in zip(corners[:-1], corners[1:]):
            points += line_points(a, b, step)[1:]
        nodes = [node] + [net.node(("ant14", count + n + 1)) for n in range(len(points) - 1)]
        count += len(points) - 1
        net.track(points, z[layer], width, ANT14.COPPER_T, nodes, SHARES[strips])
        copper[layer].append(LineString(points).buffer(width / 2, cap_style=2, join_style=2))
        node = nodes[-1]
        if k < len(path) and path[k][2] != layer:
            count += 1
            other = net.node(("ant14", count))
            net.branch(node, other, *barrel(hole, distance))
            node = other
    net.port(first, node)
    return {layer: unary_union(shapes) for layer, shapes in copper.items()}


def raster(shape, cell):
    """mask[iy, ix]: the lattice points (ix, iy) * cell inside the shape drawn in by half a cell."""
    inner = shape.buffer(-cell / 2)
    if inner.is_empty:
        return None
    _, _, right, bottom = inner.bounds
    xs, ys = np.arange(int(right / cell) + 2), np.arange(int(bottom / cell) + 2)
    grid_x, grid_y = np.meshgrid(xs * cell, ys * cell)
    return shapely.contains_xy(inner, grid_x, grid_y)


def polygon_of(poly_set):
    """A KiCad polygon set as a shapely shape, holes kept."""
    parts = []
    for i in range(poly_set.OutlineCount()):
        chain = poly_set.Outline(i)
        shell = [mm(chain.CPoint(k)) for k in range(chain.PointCount())]
        holes = [[mm(poly_set.Hole(i, h).CPoint(k)) for k in range(poly_set.Hole(i, h).PointCount())]
                 for h in range(poly_set.HoleCount(i))]
        parts.append(Polygon(shell, holes).buffer(0))
    return unary_union(parts)


def surroundings(board):
    """What stands round the coil on the board, in mm: the outline, the pour gap, today's fills, the parts' bodies."""
    centre = mm(board.FindFootprintByReference("AE801").GetPosition())
    found = {"centre": centre, "outline": common.outline(board), "fills": {}, "parts": {}}
    for zone in board.Zones():
        if zone.GetZoneName() == "NFC_POUR_GAP":
            found["gap"] = polygon_of(zone.Outline())
        if zone.GetIsRuleArea() or not zone.IsFilled():
            continue
        for layer in zone.GetLayerSet().Seq():
            name = board.GetLayerName(layer)
            found["fills"].setdefault(name, []).append(polygon_of(zone.GetFilledPolysList(layer)))
    found["fills"] = {name: unary_union(shapes) for name, shapes in found["fills"].items()}
    for ref in PARTS:
        footprint = board.FindFootprintByReference(ref)
        body = [item for item in footprint.GraphicalItems()
                if item.GetClass() == "PCB_SHAPE" and item.GetLayerName() == "F.Fab"]
        xs = [v for item in body for v in (mm(item.GetStart())[0], mm(item.GetEnd())[0])]
        ys = [v for item in body for v in (mm(item.GetStart())[1], mm(item.GetEnd())[1])]
        found["parts"][ref] = box(min(xs), min(ys), max(xs), max(ys))
    found["battery"] = box(ORIGIN[0] + BATTERY["x0"], ORIGIN[1] - BATTERY["z1"],
                           ORIGIN[0] + BATTERY["x1"], ORIGIN[1] - BATTERY["z0"])
    return found


CASES = {
    "R0": ("round coil alone", ()),
    "R1": ("with the board's filled pours as they are today", ("fills",)),
    "R2": ("with pours on all four layers as far as NFC_POUR_GAP allows", ("pours",)),
    "R3": ("with SW101", ("SW101",)),
    "R4": ("with the buck (U201, L201)", ("U201", "L201")),
    "R5": ("with the battery", ("battery",)),
    "R6": ("with the pours, SW101, the buck and the battery", ("pours", "SW101", "U201", "L201", "battery")),
}


def round_case(board, around, parts, setting, height=0.5, steel=False, battery_gap=BATTERY_GAP):
    """One case of the round coil. `height`: where a part's plate stands, as a share of its body height. `steel`:
    SW101's plate with steel's surface resistance at 13.56 MHz, sqrt(pi f mu / sigma), in place of copper's."""
    net = peec.Network()
    z, thick = heights()
    coil = round_coil(net, board, setting["step"], setting["strips"])
    cx, cy = around["centre"]
    window = box(cx - setting["window"], cy - setting["window"], cx + setting["window"], cy + setting["window"])
    drawn = {"coil": coil, "sheets": {}, "plates": {}}
    for part in parts:
        if part in ("fills", "pours"):
            for layer in z:
                shape = (around["fills"].get(layer) if part == "fills"
                         else around["outline"].difference(around["gap"]))
                if shape is None:
                    continue
                shape = shape.intersection(window)
                mask = raster(shape, setting["cell"])
                if mask is not None and net.sheet(mask, setting["cell"], z[layer], thick[layer], layer):
                    drawn["sheets"][layer] = shape
        elif part == "battery":
            shape = around["battery"].intersection(window)
            mask = raster(shape, setting["cell"])
            if mask is not None:
                net.sheet(mask, setting["cell"], z["B.Cu"] - battery_gap, ANT14.COPPER_T, "battery")
                drawn["plates"]["battery"] = shape
        elif part == "loop":
            radius = ROUND.OUTER_D / 2 + LOOP[0] + LOOP[1] / 2
            points = [(cx + radius * math.cos(k * math.pi / 60), cy + radius * math.sin(k * math.pi / 60))
                      for k in range(121)]
            nodes = [net.node(("loop", k % 120)) for k in range(121)]
            net.track(points, z["F.Cu"], LOOP[1], thick["F.Cu"], nodes)
        else:
            sigma = peec.SIGMA_CU
            if steel and part == "SW101":
                surface = math.sqrt(math.pi * FREQUENCY * peec.MU0 * STEEL[0] / STEEL[1])
                sigma = 1.0 / (surface * ANT14.COPPER_T * 1e-3)
            shape = around["parts"][part].buffer(setting["part_cell"] / 2, join_style=2)
            net.sheet(raster(shape, setting["part_cell"]), setting["part_cell"],
                      thick["F.Cu"] / 2 + PARTS[part][0] * height, ANT14.COPPER_T, part, sigma=sigma)
            drawn["plates"][part] = around["parts"][part]
    return net, drawn


def ant14_case(data, distance, pours, setting):
    net = peec.Network()
    coil = ant14(net, data, distance, 2 * setting["step"], setting["strips"])
    drawn = {"coil": coil, "sheets": {}, "plates": {}}
    if pours:
        for layer, z in (("F.Cu", 0.0), ("B.Cu", -distance)):
            shape = unary_union([Polygon(p).buffer(0) for p in data["pour"][layer]])
            x0, y0, x1, y1 = data["coil"]["bbox"]
            reach = setting["window"] - (x1 - x0) / 2
            shape = shape.intersection(box(x0 - reach, y0 - reach, x1 + reach, y1 + reach))
            if net.sheet(raster(shape, setting["cell"]), setting["cell"], z, ANT14.COPPER_T, layer):
                drawn["sheets"][layer] = shape
    return net, drawn


def solved(net, gauss=1):
    """A one-port network's figures at 13.56 MHz. `gauss` multiplies the solver's quadrature points."""
    start = time.time()
    kept = peec.GAUSS
    peec.GAUSS = tuple((low, points * gauss) for low, points in kept)
    try:
        z = net.solve(FREQUENCY)[0, 0]
    finally:
        peec.GAUSS = kept
    inductance = z.imag / OMEGA
    return {"L_uH": inductance * 1e6, "R_ohm": z.real, "Q": z.imag / z.real,
            "f0_MHz": ANT14.f0(inductance, ANT14.C_TUN[1]) / 1e6,
            "f0_range_MHz": [ANT14.f0(inductance, c) / 1e6 for c in (ANT14.C_TUN[2], ANT14.C_TUN[0])],
            "bars": net.size["bars"], "loops": net.size["loops"], "seconds": round(time.time() - start, 1)}


def ring(net, name, radius, z, width, sides, port=True, sigma=peec.SIGMA_CU):
    """A ring as a polygon of the circle's area; closed on itself when it has no port."""
    step = 2 * math.pi / sides
    out = radius * math.sqrt(step / math.sin(step))
    points = [(50 + out * math.cos(k * step), 50 + out * math.sin(k * step)) for k in range(sides + 1)]
    nodes = [net.node((name, k)) for k in range(sides)] + [net.node((name, sides if port else 0))]
    net.track(points, z, width, ANT14.COPPER_T, nodes, sigma=sigma)
    if port:
        net.port(nodes[0], nodes[-1])


def ring_self(radius, width):
    return peec.MU0 * radius * 1e-3 * (math.log(8 * radius / (0.2235 * (width + ANT14.COPPER_T))) - 2)


def rectangle_self(side_a, side_b, width):
    """A rectangle of thin conductors: its sides' own inductances less the opposite sides' mutual ones, as straight
    filaments at the track's geometric mean distance (E. B. Rosa, Bull. Bureau of Standards 4(2), 1908)."""
    gmd = 0.2235 * (width + ANT14.COPPER_T)
    return peec.MU0 / math.pi * 1e-3 * (
        side_a * math.log(2 * side_a / gmd) + side_b * math.log(2 * side_b / gmd) - side_a * math.asinh(side_a / side_b)
        - side_b * math.asinh(side_b / side_a) + 2 * math.hypot(side_a, side_b) - 2 * (side_a + side_b))


def tests(board, data):
    """The known-answer tests: (name, value, reference, error, limit, note)."""
    rows = []
    net = peec.Network()
    ring(net, "a", 12.9, 0.0, 0.05, 96)
    ring(net, "b", 12.1, -1.551, 0.05, 96)
    z = net.solve(FREQUENCY)
    value, reference = z[0, 1].imag / OMEGA, ROUND.mutual(12.9e-3, 12.1e-3, 1.551e-3)
    rows.append(("rings", value, reference, value / reference - 1, LIMITS["rings"],
                 "mutual inductance of two coaxial rings, 12.9 and 12.1 mm, 1.551 mm apart, against Maxwell"))
    value, reference = z[0, 0].imag / OMEGA, ring_self(12.9, 0.05)
    rows.append(("rings", value, reference, value / reference - 1, LIMITS["rings"],
                 "self-inductance of the 12.9 mm ring against mu0 a (ln(8 a / GMD) - 2)"))

    radius = {"inner": 10.5, "outer": 14.0}
    net = peec.Network()
    ring(net, "inner", radius["inner"], 0.0, 0.4, 96)
    ring(net, "outer", radius["outer"], 0.0, 0.4, 96, port=False)
    value = net.solve(FREQUENCY)[0, 0]
    l1, l2 = ring_self(radius["inner"], 0.4), ring_self(radius["outer"], 0.4)
    m = ROUND.mutual(radius["inner"] * 1e-3, radius["outer"] * 1e-3, 0.0)
    r2 = 2 * math.pi * radius["outer"] * 1e-3 / (peec.SIGMA_CU * 0.4e-3 * ANT14.COPPER_T * 1e-3)
    reference = (1j * OMEGA * l1 + (OMEGA * m) ** 2 / (r2 + 1j * OMEGA * l2)).imag / OMEGA
    rows.append(("shorted ring", value.imag / OMEGA, reference, value.imag / OMEGA / reference - 1,
                 LIMITS["shorted ring"], "a 10.5 mm ring inside a floating closed 14 mm ring, against "
                 "Im(j w L1 + w2 M2 / (R2 + j w L2)) / w"))
    net = peec.Network()
    ring(net, "inner", radius["inner"], 0.0, 0.4, 96)
    ring(net, "outer", radius["outer"], 0.0, 0.4, 96)
    z = net.solve(FREQUENCY)
    reference = (z[0, 0] - z[0, 1] * z[1, 0] / z[1, 1]).imag / OMEGA
    rows.append(("shorted ring", value.imag / OMEGA, reference, value.imag / OMEGA / reference - 1,
                 LIMITS["shorted ring"], "the same, against Z11 - Z12 Z21 / Z22 of the run with the outer ring cut"))

    net = peec.Network()
    ring(net, "ring", 6.0, 0.0, 0.4, 64)
    alone = net.solve(FREQUENCY)[0, 0].imag / OMEGA
    net = peec.Network()
    ring(net, "ring", 6.0, 0.0, 0.4, 64)
    cell, half, lift = 1.0, 24, 4.0
    mask = np.zeros((50 + half + 1, 50 + half + 1), dtype=bool)
    mask[50 - half:, 50 - half:] = True
    net.sheet(mask, cell, -lift, ANT14.COPPER_T, "plane")
    value = net.solve(FREQUENCY)[0, 0].imag / OMEGA
    change, reference = value - alone, -ROUND.mutual(6e-3, 6e-3, 2 * lift * 1e-3)
    rows.append(("plane", change, reference, change / reference - 1, LIMITS["plane"],
                 f"what a floating {2 * half} mm square copper plane {lift:.0f} mm under a 6 mm ring takes off its "
                 "inductance, against the ring's image (a perfect, endless plane)"))

    side_a, side_b, width = 31.0, 30.0, 0.6
    net = peec.Network()
    nodes = [net.node(("rectangle", k)) for k in range(5)]
    net.track([(0.0, 0.0), (side_a, 0.0), (side_a, side_b), (0.0, side_b), (0.0, 0.0)], 0.0, width, ANT14.COPPER_T,
              nodes)
    net.port(nodes[0], nodes[-1])
    value, reference = net.solve(FREQUENCY)[0, 0].imag / OMEGA, rectangle_self(side_a, side_b, width)
    rows.append(("rectangle", value, reference, value / reference - 1, LIMITS["rectangle"],
                 f"a {side_a:.0f} x {side_b:.0f} mm rectangle of {width} mm track (ANT14's outline and width, square "
                 "corners), against its sides as straight filaments (Rosa 1908)"))

    net = peec.Network()
    round_coil(net, board, BASE["step"], 1)
    value = net.solve(FREQUENCY)[0, 0].imag / OMEGA
    lines = ROUND.geometry()[1]
    reference = ROUND.rings(2, ANT14.copper_distance()) + ROUND.feed(lines)[0]
    rows.append(("round coil", value, reference, value / reference - 1, LIMITS["round coil"],
                 "the round coil alone, uniform current, against the ring model of scripts/nfc_round_coil.py"))
    net = peec.Network()
    ant14(net, data, ANT14.copper_distance(), 2 * BASE["step"], 1)
    value = net.solve(FREQUENCY)[0, 0].imag / OMEGA
    reference = ANT14.greenhouse(ANT14.walk(data)[0], ANT14.copper_distance())
    rows.append(("ANT14", value, reference, value / reference - 1, LIMITS["ANT14"],
                 "ANT14 alone on our stack-up, uniform current, against Greenhouse (scripts/nfc_coil.py)"))
    return rows


def aharoni(a, b, c):
    """Demagnetising factor of a 2a x 2b x 2c prism along c (Aharoni 1998, eq. 1)."""
    r = math.sqrt(a * a + b * b + c * c)
    ab, bc, ac = math.hypot(a, b), math.hypot(b, c), math.hypot(a, c)
    total = ((b * b - c * c) / (2 * b * c) * math.log((r - a) / (r + a))
             + (a * a - c * c) / (2 * a * c) * math.log((r - b) / (r + b))
             + b / (2 * c) * math.log((ab + a) / (ab - a)) + a / (2 * c) * math.log((ab + b) / (ab - b))
             + c / (2 * a) * math.log((bc - b) / (bc + b)) + c / (2 * b) * math.log((ac - a) / (ac + a))
             + 2 * math.atan(a * b / (c * r)) + (a ** 3 + b ** 3 - 2 * c ** 3) / (3 * a * b * c)
             + (a * a + b * b - 2 * c * c) / (3 * a * b * c) * r + c / (a * b) * (ac + bc)
             - (ab ** 3 + bc ** 3 + ac ** 3) / (3 * a * b * c))
    return total / math.pi


def field(net, points):
    """|H| per ampere at the port, 1/m, at points (x, y, z in mm), from the bars' currents (Biot-Savart)."""
    bars = len(net.bars)
    current = net.currents[:bars, 0] / net.currents[-1, 0]
    nodes, weights = np.polynomial.legendre.leggauss(3)
    total = np.zeros((len(points), 3), dtype=complex)
    for x, w in zip(nodes, weights):
        at = net.p0 + (net.p1 - net.p0) * (1 + x) / 2
        dx = points[:, None, 0] - at[None, :, 0]
        dy = points[:, None, 1] - at[None, :, 1]
        dz = points[:, None, 2] - net.z[None, :]
        r3 = (dx * dx + dy * dy + dz * dz) ** 1.5
        scale = w / 2 * net.span[None, :] * current[None, :] / r3
        ux, uy = net.u[None, :, 0], net.u[None, :, 1]
        total[:, 0] += np.sum(scale * uy * dz, axis=1)
        total[:, 1] += np.sum(scale * -ux * dz, axis=1)
        total[:, 2] += np.sum(scale * (ux * dy - uy * dx), axis=1)
    return np.sqrt(np.sum(np.abs(total) ** 2, axis=1)) / (4 * math.pi) * 1e3


def magnetic_bound(board, around):
    """What a body of endless permeability and no conductivity could add: mu0 V / N (H / I)2, N its smallest
    demagnetising factor. The bound takes the coil's largest field in the body, the estimate its rms field."""
    net = peec.Network()
    round_coil(net, board, BASE["step"], 1)
    inductance = net.solve(FREQUENCY)[0, 0].imag / OMEGA
    rows = {}
    for ref in MAGNETIC:
        x0, y0, x1, y1 = around["parts"][ref].bounds
        height = PARTS[ref][0]
        low = heights()[1]["F.Cu"] / 2
        grid = np.array([(x, y, z) for x in np.linspace(x0, x1, 5) for y in np.linspace(y0, y1, 5)
                         for z in np.linspace(low, low + height, 3)])
        values = field(net, grid)
        strongest, rms = float(values.max()), float(np.sqrt(np.mean(values ** 2)))
        half = sorted(((x1 - x0) / 2, (y1 - y0) / 2, height / 2))
        factor = aharoni(half[0], half[1], half[2])
        volume = (x1 - x0) * (y1 - y0) * height * 1e-9
        added = peec.MU0 * volume / factor * strongest ** 2
        rows[ref] = {"body_mm": [round(x1 - x0, 2), round(y1 - y0, 2), height], "H_per_A_per_m": round(strongest, 1),
                     "H_rms_per_A_per_m": round(rms, 1), "demagnetising_factor": round(factor, 4),
                     "dL_max_nH": round(added * 1e9, 2), "dL_max_pct": round(added / inductance * 100, 3),
                     "dL_rms_field_nH": round(added * (rms / strongest) ** 2 * 1e9, 2),
                     "height_source": PARTS[ref][1]}
    return rows


def capacitance(copper, distance, er):
    """Parallel plates between the two layers' copper, and the third of it that the terminals see, F."""
    area = copper["F.Cu"].intersection(copper["B.Cu"]).area
    plates = EPS0 * er * area * 1e-6 / (distance * 1e-3)
    return area, plates, plates / 3


def with_capacitance(inductance_uh, extra):
    total = ANT14.C_TUN[1] + ANT14.C_EXT + ANT14.C_PAR + extra
    return 1.0 / (2 * math.pi * math.sqrt(inductance_uh * 1e-6 * total)) / 1e6


def picture(name, drawn, around=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colours = {"F.Cu": "#c83232", "In1.Cu": "#3c8c3c", "In2.Cu": "#c8a000", "B.Cu": "#3250c8"}
    fig, ax = plt.subplots(figsize=(9, 9), dpi=110)

    def fill(shape, **style):
        for part in getattr(shape, "geoms", [shape]):
            if part.geom_type == "Polygon" and not part.is_empty:
                ax.fill(*part.exterior.xy, **style)
                for hole in part.interiors:
                    ax.fill(*hole.xy, color="white")
    if around:
        ax.plot(*around["outline"].exterior.xy, color="black", lw=1.2)
        ax.plot(*around["gap"].exterior.xy, color="grey", lw=0.8, ls="--")
    for layer, shape in drawn["sheets"].items():
        fill(shape, color=colours[layer], alpha=0.18, lw=0)
    for label, shape in drawn["plates"].items():
        fill(shape, color="#606060", alpha=0.45, lw=0)
        ax.annotate(label, (shape.centroid.x, shape.centroid.y), ha="center", va="center", fontsize=8)
    for layer in ("B.Cu", "F.Cu"):
        fill(drawn["coil"][layer], color=colours[layer], alpha=0.8, lw=0)
    ax.set_aspect("equal")
    ax.invert_yaxis()
    ax.set_title(f"{name}: red F.Cu, green In1.Cu, yellow In2.Cu, blue B.Cu, grey plates; dashed NFC_POUR_GAP")
    WORK.mkdir(parents=True, exist_ok=True)
    fig.savefig(WORK / f"model_{name}.png", bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tests", action="store_true", help="run the known-answer tests only")
    parser.add_argument("--no-convergence", action="store_true", help="skip the second settings")
    parser.add_argument("--picture", action="store_true", help="draw each case's model")
    args = parser.parse_args()
    import pcbnew
    board = pcbnew.LoadBoard(str(BOARD))
    data = json.loads((ROOT / "scripts" / "pcb" / "mb1163_nfc.json").read_text(encoding="utf-8"))

    rows = tests(board, data)
    passed = True
    for name, value, reference, error, limit, note in rows:
        ok = abs(error) <= limit
        passed &= ok
        print(f"{'PASS' if ok else 'FAIL'} {name}: {value * 1e9:.3f} nH against {reference * 1e9:.3f} nH "
              f"({error * 100:+.2f} %, limit {limit * 100:.0f} %): {note}")
    if not passed:
        print("FAIL: a known-answer test failed; no case runs")
        return 1
    if args.tests:
        return 0

    around = surroundings(board)
    st_distance = ANT14.BOARDS[next(name for name in ANT14.BOARDS if name.startswith("MB1163"))]
    builders = {name: (lambda setting, parts=parts: round_case(board, around, parts, setting))
                for name, (_, parts) in CASES.items()}
    builders["A0 ours"] = lambda setting: ant14_case(data, ANT14.copper_distance(), False, setting)
    builders["A0"] = lambda setting: ant14_case(data, st_distance, False, setting)
    builders["A1"] = lambda setting: ant14_case(data, st_distance, True, setting)
    notes = {name: note for name, (note, _) in CASES.items()}
    notes.update({"A0 ours": "ANT14 alone on our stack-up", "A0": "ANT14 alone on ST's 2-layer board",
                  "A1": "ANT14 with ST's ground pours on MB1163"})
    cases, shapes = {}, {}
    for name, build in builders.items():
        net, shapes[name] = build(BASE)
        cases[name] = dict(solved(net), note=notes[name])
        if args.picture:
            picture(name.replace(" ", "_"), shapes[name], around if name.startswith("R") else None)
        row = cases[name]
        print(f"{name}: L {row['L_uH']:.4f} uH, R {row['R_ohm']:.3f} ohm, Q {row['Q']:.0f}, f0 {row['f0_MHz']:.3f} MHz "
              f"({row['bars']} bars, {row['loops']} loops, {row['seconds']} s): {notes[name]}")
    for name in cases:
        base = cases["A0" if name.startswith("A") else "R0"]
        cases[name]["dL_pct"] = round((cases[name]["L_uH"] / base["L_uH"] - 1) * 100, 3)

    convergence = {}
    if not args.no_convergence:
        for name, build in builders.items():
            convergence[name] = {}
            for knob in KNOBS[name]:
                net, _ = build(dict(BASE, **{knob: FINER[knob]}))
                row = solved(net, FINER["gauss"] if knob == "gauss" else 1)
                change = row["L_uH"] / cases[name]["L_uH"] - 1
                loss = row["R_ohm"] / cases[name]["R_ohm"] - 1
                convergence[name][knob] = {"from": BASE[knob], "to": FINER[knob], "L_uH": round(row["L_uH"], 5),
                                           "change_pct": round(change * 100, 3), "R_ohm": round(row["R_ohm"], 3),
                                           "R_change_pct": round(loss * 100, 2), "bars": row["bars"],
                                           "seconds": row["seconds"]}
                print(f"convergence {name}, {knob} {BASE[knob]} -> {FINER[knob]}: L {row['L_uH']:.4f} uH "
                      f"({change * 100:+.3f} %), R {row['R_ohm']:.3f} ohm ({loss * 100:+.2f} %), {row['bars']} bars, "
                      f"{row['seconds']} s")
    worst = max((abs(v["change_pct"]) for rows_ in convergence.values() for v in rows_.values()), default=0.0)

    what_ifs = {
        "SW101's plate on the board": (("SW101",), {"height": 0.02}),
        "SW101's plate at the top of its body": (("SW101",), {"height": 1.0}),
        "SW101's plate with steel's surface resistance": (("SW101",), {"steel": True}),
        "the battery's foil 0.1 mm under B.Cu": (("battery",), {"battery_gap": 0.1}),
        f"a closed {LOOP[1]} mm track round the coil, {LOOP[0]} mm outside its copper (not on the board)": (("loop",), {}),
    }
    sensitivity = {}
    for label, (parts, options) in what_ifs.items():
        row = solved(round_case(board, around, parts, BASE, **options)[0])
        sensitivity[label] = {"L_uH": round(row["L_uH"], 5), "R_ohm": round(row["R_ohm"], 3), "Q": round(row["Q"], 1),
                              "dL_pct": round((row["L_uH"] / cases["R0"]["L_uH"] - 1) * 100, 3),
                              "dR_ohm": round(row["R_ohm"] - cases["R0"]["R_ohm"], 4)}
        print(f"what if, {label}: L {row['L_uH']:.4f} uH ({sensitivity[label]['dL_pct']:+.3f} %), "
              f"R {row['R_ohm']:.3f} ohm ({sensitivity[label]['dR_ohm']:+.4f})")

    distance, er = our_er()
    area, plates, seen = capacitance(shapes["R0"]["coil"], distance, er)
    st_area, st_plates, st_seen = capacitance(shapes["A0"]["coil"], 1.6 - 2 * ANT14.COPPER_T, ST_ER)
    stacked = {"round": {"overlap_mm2": round(area, 1), "plates_pF": round(plates * 1e12, 2),
                         "at_terminals_pF": round(seen * 1e12, 2), "er": round(er, 3),
                         "distance_mm": round(distance, 4)},
               "ANT14 on MB1163": {"overlap_mm2": round(st_area, 1), "plates_pF": round(st_plates * 1e12, 2),
                                   "at_terminals_pF": round(st_seen * 1e12, 2), "er": ST_ER,
                                   "distance_mm": round(1.6 - 2 * ANT14.COPPER_T, 4)}}
    for name, row in cases.items():
        extra = st_seen if name.startswith("A") else seen
        row["f0_with_stacked_C_MHz"] = round(with_capacitance(row["L_uH"], extra), 3)
    bound = magnetic_bound(board, around)

    ours, st = cases["R6"], cases["A1"]
    shift = ours["f0_MHz"] / st["f0_MHz"] - 1
    shift_c = ours["f0_with_stacked_C_MHz"] / st["f0_with_stacked_C_MHz"] - 1
    total = ANT14.C_TUN[1] + ANT14.C_EXT + ANT14.C_PAR
    to_st = total * ((ours["f0_MHz"] / st["f0_MHz"]) ** 2 - 1)
    to_carrier = 1.0 / (OMEGA ** 2 * ours["L_uH"] * 1e-6) - total
    magnetic = 1 / math.sqrt(1 + sum(r["dL_max_nH"] for r in bound.values()) * 1e-3 / ours["L_uH"])
    span = [shift, shift_c, (1 + shift) * magnetic - 1, (1 + shift_c) * magnetic - 1]
    verdict = {"f0_R6_MHz": round(ours["f0_MHz"], 3), "f0_A1_MHz": round(st["f0_MHz"], 3),
               "f0_R6_vs_A1_pct": round(shift * 100, 2), "with_stacked_C_pct": round(shift_c * 100, 2),
               "with_magnetic_bound_pct": [round(span[2] * 100, 2), round(span[3] * 100, 2)],
               "limit_pct": MATCH * 100, "no_action": all(abs(v) <= MATCH for v in span),
               "to_match_A1_pF_across_coil": round(to_st * 1e12, 2),
               "to_13p56_MHz_pF_across_coil": round(to_carrier * 1e12, 2),
               "L_plus_magnetic_bound_uH": round(ours["L_uH"] + sum(r["dL_max_nH"] for r in bound.values()) * 1e-3, 4)}
    print(f"stacked spirals: round {area:.0f} mm2, {plates * 1e12:.2f} pF, {seen * 1e12:.2f} pF at the terminals; "
          f"ANT14 {st_area:.0f} mm2, {st_plates * 1e12:.2f} pF, {st_seen * 1e12:.2f} pF")
    for ref, row in bound.items():
        print(f"magnetic bound, {ref}: H {row['H_per_A_per_m']} 1/m per A (rms {row['H_rms_per_A_per_m']}), "
              f"N {row['demagnetising_factor']}, at most +{row['dL_max_nH']} nH ({row['dL_max_pct']} %); with the rms "
              f"field +{row['dL_rms_field_nH']} nH")
    print(f"R6 against A1: f0 {shift * 100:+.2f} % ({shift_c * 100:+.2f} % with the stacked spirals' capacitance; "
          f"{span[2] * 100:+.2f} % / {span[3] * 100:+.2f} % with the magnetic bound too), limit {MATCH * 100:.0f} %; "
          f"convergence: worst change {worst:.3f} %")

    for row in cases.values():
        for field_name in ("L_uH", "R_ohm", "Q", "f0_MHz"):
            row[field_name] = round(row[field_name], 5 if field_name == "L_uH" else 3)
        row["f0_range_MHz"] = [round(v, 3) for v in row["f0_range_MHz"]]
    result = {
        "solver": "the kit's peec.py (.claude/skills/rf-layout/scripts): partial inductances of straight filaments, loop analysis, numpy; FastHenry was "
                  "not built (docs/nfc.md)",
        "frequency_MHz": FREQUENCY / 1e6, "settings": BASE, "finer_settings": FINER,
        "tests": [{"test": name, "value_nH": round(value * 1e9, 4), "reference_nH": round(reference * 1e9, 4),
                   "error_pct": round(error * 100, 3), "limit_pct": limit * 100, "what": note}
                  for name, value, reference, error, limit, note in rows],
        "cases": cases, "convergence": convergence, "convergence_worst_pct": worst, "what_ifs": sensitivity,
        "stacked_spirals_capacitance": stacked, "magnetic_bound": bound, "verdict": verdict,
        "capacitors_pF": {"c_tun": [c * 1e12 for c in ANT14.C_TUN], "c_ext": ANT14.C_EXT * 1e12,
                          "c_parasitic": ANT14.C_PAR * 1e12},
        "assumptions": {"plating_mm": PLATING, "battery_gap_mm": BATTERY_GAP, "mb1163_er": ST_ER,
                        "steel": {"relative_permeability": STEEL[0], "conductivity_S_per_m": STEEL[1]},
                        "part_heights_mm": {ref: {"height": h, "source": why} for ref, (h, why) in PARTS.items()},
                        "c_parasitic_pF": "1 pF of pads and traces, as scripts/nfc_coil.py takes it",
                        "stacked_C": "parallel plates, no fringing: a lower bound",
                        "A1": "MB1163 alone, no Nucleo board under it"},
        "sources": {"tape": "A. E. Ruehli, IBM J. Res. Develop. 16(5), 1972; C. Hoer and C. Love, J. Res. NBS 69C(2), "
                            "1965",
                    "rings": "scripts/nfc_round_coil.py (Maxwell; Grover 1946)",
                    "rectangle": "E. B. Rosa, Bull. Bureau of Standards 4(2), 1908 (straight filaments)",
                    "greenhouse": "scripts/nfc_coil.py (Greenhouse 1974)",
                    "demagnetising": "A. Aharoni, J. Appl. Phys. 83(6), 1998, eq. 1",
                    "stack-up": "scripts/pcb/common.py STACKUP (JLC04161H-7628)",
                    "board": "hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb",
                    "ant14": "scripts/pcb/mb1163_nfc.json (MB1163 rev C-01)"},
    }
    if args.no_convergence:
        print("no convergence runs: nothing written")
        return 0
    ok = worst <= CONVERGED * 100
    if ok:
        RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("PASS" if ok else "FAIL", f"tests passed; convergence {worst:.3f} % (limit {CONVERGED * 100:.0f} %); "
          f"{'no action' if verdict['no_action'] else 'f0 is outside the limit: see the verdict'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
