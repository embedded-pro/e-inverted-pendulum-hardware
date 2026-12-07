#!/usr/bin/env python3
"""r2's round NFC coil (D-079): geometry, inductance, resonance and the footprint NFC_Coil_Round_26.6mm.

The owner asked for a round coil in the right ear (2026-12-07), so the coil is ours and no longer ST's ANT14. The tag
cluster stays ST's copy (D-039): the coil must give about ANT14's inductance, so ST's capacitors still tune it.

Geometry: OUTER_D across, TURNS turns on F.Cu spiralling in, a plated layer change, TURNS turns on B.Cu spiralling out
the same way round, so the two fields add. Each spiral is a chain of half circles whose centres alternate between the
coil's centre and a point PITCH / 2 beside it (arcs only: the fab gets no splines). The B.Cu spiral is the F.Cu one
mirrored about the seam; its outer end stops STEP short, beside the F.Cu end, and comes up through a second plated
hole. A pair of F.Cu tracks, the feed, joins the two ends to the spots where ST's antenna tracks end (FEED_ENDS).

Inductance: each turn is a ring of its mean radius. L = sum of the rings' self-inductances, mu0 a (ln(8 a / R) - 2)
with R the geometric mean distance of the track's rectangle, 0.2235 (w + t), plus twice every pair's mutual inductance,
mu0 sqrt(a b) ((2 / k - k) K - (2 / k) E), k^2 = 4 a b / ((a + b)^2 + d^2) (Maxwell; F. W. Grover, Inductance
Calculations, 1946, ch. 11 and 16). K and E come from the arithmetic-geometric mean. The feed adds the loop inductance
of a parallel pair, mu0 / pi * length * ln(spacing / R).

Method check: one layer by the ring model against the current-sheet formula for a circular spiral (S. S. Mohan et
al., IEEE JSSC 34(10), 1999: c1 1.00, c2 2.46, c3 0.00, c4 0.20). They must agree within CHECK.

Resonance: C_TUN of the M24SR64-Y, ST's C6 / C8 and 1 pF of pads, as scripts/nfc_coil.py takes them for ANT14. The
coil passes when its f0 is within MATCH of ANT14's on our stack-up (simulation/results/nfc_coil.json).

Run: python3 scripts/nfc_round_coil.py -> simulation/results/nfc_round_coil.json and the footprint (a new file in the
shared library; no existing footprint changes).
"""

import json
import math
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "schgen"))
import nfc_coil as ANT14  # noqa: E402
from make_footprints import PRETTY, footprint, uid  # noqa: E402
from sexpr import Str, Sym, dump  # noqa: E402

NAME = "NFC_Coil_Round_26.6mm"
RESULT = ROOT / "simulation" / "results" / "nfc_round_coil.json"
CENTRE = (27.195, 106.0)
FEED_ENDS = {"1": (12.8, 91.1), "2": (12.8, 92.4)}
OUTER_D = 26.6
TRACK = 0.4
GAP = 0.4
TURNS = 4
PITCH = TRACK + GAP
R0 = OUTER_D / 2 - TRACK / 2
STEP = 1.5
STUB = 0.5
OUT = 1.0
HOLE = (0.6, 0.3)
PAD = 0.4
COURTYARD = 0.25
CLEAR = 0.2
CHECK = 0.05
MATCH = 0.02
MU0 = ANT14.MU0
GMD = 0.2235 * (TRACK + ANT14.COPPER_T)


def unit():
    """The seam's direction, from the centre toward the feed's ends, and the direction a quarter turn on."""
    middle = [(FEED_ENDS["1"][i] + FEED_ENDS["2"][i]) / 2 - CENTRE[i] for i in (0, 1)]
    length = math.hypot(*middle)
    u = (middle[0] / length, middle[1] / length)
    return u, (-u[1], u[0])


def at(along, across=0.0):
    """A point in the coil's frame (mm from the centre, x right, z up): `along` the seam, `across` a quarter turn on."""
    u, v = unit()
    return (along * u[0] + across * v[0], along * u[1] + across * v[1])


def seam(j):
    return (-1) ** j * (R0 - (j // 2) * PITCH)


def geometry():
    """The coil's copper in its own frame: arcs (start, mid, end, layer), lines (start, end, layer), holes, pads."""
    arcs, lines = [], []
    last = 2 * TURNS
    short = STEP / R0
    for layer, side in (("F.Cu", 1), ("B.Cu", -1)):
        for k in range(last):
            centre, radius = (seam(k) + seam(k + 1)) / 2, abs(seam(k) - seam(k + 1)) / 2
            start, mid = at(seam(k)), at(centre, side * (-1) ** k * radius)
            if layer == "B.Cu" and k == 0:
                start = at(R0 * math.cos(short), -R0 * math.sin(short))
                half = (short + math.pi) / 2
                mid = at(R0 * math.cos(half), -R0 * math.sin(half))
            arcs.append((start, mid, at(seam(k + 1)), layer))
        lines.append((at(seam(last)), at(seam(last) - STUB), layer))
    rise = at((R0 + OUT) * math.cos(short), -(R0 + OUT) * math.sin(short))
    lines.append((arcs[last][0], rise, "B.Cu"))
    pads = {number: (x - CENTRE[0], z - CENTRE[1]) for number, (x, z) in FEED_ENDS.items()}
    lines += [(at(R0), pads["1"], "F.Cu"), (rise, pads["2"], "F.Cu")]
    return arcs, lines, [at(seam(last) - STUB), rise], pads


def elliptic(m):
    """K(m) and E(m) by the arithmetic-geometric mean (Abramowitz and Stegun 17.6)."""
    a, b, total, power = 1.0, math.sqrt(1.0 - m), m / 2.0, 1.0
    while abs(a - b) > 1e-15:
        a, b, c = (a + b) / 2.0, math.sqrt(a * b), (a - b) / 2.0
        total += power * c * c
        power *= 2.0
    k = math.pi / (2.0 * a)
    return k, k * (1.0 - total)


def mutual(a, b, d):
    k2 = 4 * a * b / ((a + b) ** 2 + d ** 2)
    k = math.sqrt(k2)
    big_k, big_e = elliptic(k2)
    return MU0 * math.sqrt(a * b) * ((2 / k - k) * big_k - (2 / k) * big_e)


def radii():
    """Each turn's mean radius, m: a turn is one half circle about the centre and one about the point beside it."""
    return [(R0 - PITCH / 4 - i * PITCH) * 1e-3 for i in range(TURNS)]


def rings(layers, distance):
    """Inductance of `layers` stacked spirals (1 or 2), `distance` mm apart, as rings."""
    loops = [(a, n * distance * 1e-3) for n in range(layers) for a in radii()]
    total = sum(MU0 * a * (math.log(8 * a / (GMD * 1e-3)) - 2) for a, _ in loops)
    for i, (a, za) in enumerate(loops):
        for b, zb in loops[i + 1:]:
            total += 2 * mutual(a, b, abs(za - zb))
    return total


def current_sheet():
    """Mohan's current-sheet formula for one layer, a circular spiral."""
    outer, inner = 2 * (radii()[0] + TRACK * 5e-4), 2 * (radii()[-1] - TRACK * 5e-4)
    fill = (outer - inner) / (outer + inner)
    return MU0 * TURNS ** 2 * (outer + inner) / 4 * (math.log(2.46 / fill) + 0.2 * fill ** 2)


def feed(lines):
    """Loop inductance of the feed pair and its mean length and spacing, mm."""
    (a0, a1, _), (b0, b1, _) = lines[-2:]
    length = (math.dist(a0, a1) + math.dist(b0, b1)) / 2
    spacing = (math.dist(a0, b0) + math.dist(a1, b1)) / 2
    return MU0 / math.pi * length * 1e-3 * math.log(spacing / GMD), length, spacing


def spacing_problems(arcs, lines, holes):
    """The copper's narrowest gaps against CLEAR, as text."""
    found = []
    ring, track = HOLE[0] / 2, TRACK / 2
    inner_gap = math.dist(holes[0], at(seam(2 * TURNS - 2))) - ring - track
    outer_gap = math.hypot(*holes[1]) - ring - (R0 + track)
    rise_gap = distance_to_line(holes[1], lines[-2][0], lines[-2][1]) - ring - track
    pads = math.dist(lines[-2][1], lines[-1][1]) - PAD
    for name, gap in (("turn to turn", GAP), ("inner hole to the next turn", inner_gap), ("outer hole to the outer turn", outer_gap),
                      ("outer hole to the other feed track", rise_gap), ("pad to pad", pads)):
        if gap < CLEAR - 1e-6:
            found.append(f"{name}: {gap:.3f} mm, under {CLEAR}")
    return found


def distance_to_line(point, a, b):
    length = math.dist(a, b)
    return abs((b[0] - a[0]) * (a[1] - point[1]) - (a[0] - point[0]) * (b[1] - a[1])) / length


def xy(point):
    """The coil's frame (z up) to the footprint's (y down)."""
    return round(point[0], 4) + 0.0, round(-point[1], 4) + 0.0


def stroke(width):
    return [Sym("stroke"), [Sym("width"), width], [Sym("type"), Sym("solid")]]


def write_footprint(arcs, lines, holes, pads):
    items = []
    for i, (start, mid, end, layer) in enumerate(arcs):
        items.append([Sym("fp_arc"), [Sym("start"), *xy(start)], [Sym("mid"), *xy(mid)], [Sym("end"), *xy(end)],
                      stroke(TRACK), [Sym("layer"), Str(layer)], [Sym("uuid"), uid(NAME, "arc", i)]])
    for i, (start, end, layer) in enumerate(lines):
        items.append([Sym("fp_line"), [Sym("start"), *xy(start)], [Sym("end"), *xy(end)], stroke(TRACK),
                      [Sym("layer"), Str(layer)], [Sym("uuid"), uid(NAME, "line", i)]])
    radius = OUTER_D / 2
    for layer, r, width in (("F.Fab", radius, 0.1), ("F.CrtYd", radius + COURTYARD, 0.05)):
        items.append([Sym("fp_circle"), [Sym("center"), 0, 0], [Sym("end"), r, 0], stroke(width), [Sym("fill"), False],
                      [Sym("layer"), Str(layer)], [Sym("uuid"), uid(NAME, "circle", layer)]])
    nodes = [[Sym("pad"), Str(number), Sym("smd"), Sym("circle"), [Sym("at"), *xy(point)], [Sym("size"), PAD, PAD],
              [Sym("layers"), Str("F.Cu")], [Sym("uuid"), uid(NAME, "pad", number)]] for number, point in pads.items()]
    for i, point in enumerate(holes):
        nodes.append([Sym("pad"), Str("2"), Sym("thru_hole"), Sym("circle"), [Sym("at"), *xy(point)],
                      [Sym("size"), HOLE[0], HOLE[0]], [Sym("drill"), HOLE[1]], [Sym("layers"), Str("*.Cu")],
                      [Sym("remove_unused_layers"), Sym("yes")], [Sym("keep_end_layers"), Sym("yes")],
                      [Sym("uuid"), uid(NAME, "hole", i)]])
    box = (-radius, -radius, radius, radius)
    node = footprint(NAME, f"13.56 MHz printed coil of the M24SR64-Y on r2 (D-079): round, {OUTER_D} mm, {TURNS} turns on "
                     f"F.Cu and {TURNS} on B.Cu, {TRACK} / {GAP} mm, two plated layer changes, with its feed to the tag "
                     "cluster. scripts/nfc_round_coil.py, docs/nfc.md", "smd", box, box, nodes, items, silk=False)
    node[:] = [i for i in node if not (isinstance(i, list) and i and i[0] == Sym("fp_rect"))]
    attr = next(i for i in node if isinstance(i, list) and i and i[0] == Sym("attr"))
    attr[1:] = [Sym("smd"), Sym("exclude_from_pos_files"), Sym("exclude_from_bom")]
    node.insert(node.index(attr) + 1, [Sym("net_tie_pad_groups"), Str("1,2")])
    with tempfile.TemporaryDirectory() as folder:
        scratch = pathlib.Path(folder) / "coil.pretty"
        scratch.mkdir()
        (scratch / f"{NAME}.kicad_mod").write_text(dump(node) + "\n", encoding="utf-8")
        subprocess.run(["kicad-cli", "fp", "upgrade", "--force", str(scratch)], check=True, capture_output=True)
        shutil.copyfile(scratch / f"{NAME}.kicad_mod", PRETTY / f"{NAME}.kicad_mod")


def main():
    arcs, lines, holes, pads = geometry()
    distance = ANT14.copper_distance()
    one, sheet = rings(1, distance), current_sheet()
    agreement = one / sheet - 1
    lead, length, spacing = feed(lines)
    inductance = rings(2, distance) + lead
    st = json.loads((ROOT / "simulation" / "results" / "nfc_coil.json").read_text(encoding="utf-8"))
    ant14 = next(row for name, row in st["boards"].items() if name.startswith("ours"))
    f_typ = ANT14.f0(inductance, ANT14.C_TUN[1])
    f_range = [ANT14.f0(inductance, c) for c in (ANT14.C_TUN[2], ANT14.C_TUN[0])]
    shift = f_typ / (ant14["f0_MHz"] * 1e6) - 1
    trim = 1.0 / ((2 * math.pi * ANT14.F_CARRIER) ** 2 * inductance) - (ANT14.C_TUN[1] + ANT14.C_EXT + ANT14.C_PAR)
    box = json.loads((ROOT / "scripts" / "pcb" / "mb1163_nfc.json").read_text(encoding="utf-8"))["coil"]["bbox"]
    area, st_area = math.pi * (OUTER_D / 2) ** 2, (box[2] - box[0]) * (box[3] - box[1])
    turns_area = 2 * sum(math.pi * (a * 1e3) ** 2 for a in radii())
    problems = spacing_problems(arcs, lines, holes)
    print(f"round coil: {OUTER_D} mm, {TURNS} + {TURNS} turns, {TRACK} / {GAP} mm, mean radii "
          f"{radii()[0] * 1e3:.2f} to {radii()[-1] * 1e3:.2f} mm, layers {distance:.3f} mm apart")
    print(f"method check, one layer: rings {one * 1e6:.3f} uH, current sheet {sheet * 1e6:.3f} uH ({agreement * 100:+.1f} %)")
    print(f"feed: {length:.1f} mm, {spacing:.2f} mm apart, {lead * 1e9:.1f} nH")
    print(f"L {inductance * 1e6:.3f} uH (ANT14 {ant14['L_uH']:.3f}); f0 {f_typ / 1e6:.2f} MHz "
          f"({f_range[0] / 1e6:.2f}-{f_range[1] / 1e6:.2f} over C_TUN 27.5-22.5 pF; ANT14 {ant14['f0_MHz']:.2f}, {shift * 100:+.1f} %)")
    print(f"to put f0 on 13.56 MHz: +{trim * 1e12:.1f} pF across the coil (C823), or {2 * trim * 1e12:.1f} pF on each of "
          f"C821 / C822 (not fitted): fit only after a measurement")
    print(f"outline area {area:.0f} mm2 against ANT14's {st_area:.0f} mm2 ({area / st_area * 100:.0f} %); turns x area "
          f"{turns_area:.0f} mm2")
    for problem in problems:
        print("geometry:", problem)
    result = {"footprint": NAME, "outer_diameter_mm": OUTER_D, "turns": [TURNS, TURNS], "track_mm": TRACK, "gap_mm": GAP,
              "centre_mm": list(CENTRE), "feed_ends_mm": {k: list(v) for k, v in FEED_ENDS.items()},
              "copper_distance_mm": round(distance, 4), "L_uH": round(inductance * 1e6, 4),
              "L_feed_nH": round(lead * 1e9, 2), "f0_MHz": round(f_typ / 1e6, 3),
              "f0_range_MHz": [round(f / 1e6, 3) for f in f_range], "f0_vs_ant14_pct": round(shift * 100, 2),
              "trim_to_13p56_pF": {"across_coil_C823": round(trim * 1e12, 2), "each_of_C821_C822": round(2 * trim * 1e12, 2)},
              "outline_area_mm2": round(area, 1), "ant14_outline_area_mm2": round(st_area, 1),
              "turns_area_mm2": round(turns_area, 1),
              "method_check": {"L_rings_uH": round(one * 1e6, 4), "L_current_sheet_uH": round(sheet * 1e6, 4),
                               "agreement_pct": round(agreement * 100, 2)},
              "sources": {"ant14": "simulation/results/nfc_coil.json (scripts/nfc_coil.py)",
                          "capacitors": "scripts/nfc_coil.py: C_TUN, C6 / C8, 1 pF of pads (ASSUMPTION)",
                          "rings": "Maxwell's coaxial circles and the ring's self-inductance by geometric mean "
                                   "distance; F. W. Grover, Inductance Calculations, 1946",
                          "current_sheet": "S. S. Mohan et al., IEEE JSSC 34(10), 1999, circular: 1.00, 2.46, 0.00, 0.20"}}
    ok = abs(agreement) <= CHECK and abs(shift) <= MATCH and not problems
    if ok:
        RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        write_footprint(arcs, lines, holes, pads)
    print("PASS" if ok else "FAIL", f"methods {agreement * 100:+.1f} % (limit {CHECK * 100:.0f} %), f0 against ANT14 "
          f"{shift * 100:+.1f} % (limit {MATCH * 100:.0f} %), {len(problems)} gap(s) under {CLEAR} mm")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
