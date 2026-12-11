#!/usr/bin/env python3
"""U301's SMPS input loop (VDDSMPS pin 44 -> C318 100 nF -> ground -> VSSSMPS pin 42) against ST's MB1355, where the
same capacitor is C24, on top. r2's four cases: C318 on the back (D-090, the record); C318 back on ST's land with ST's
track, its ground through C309's via and pin 42's our via (D-093, the record); D-096, where C309, C314, L301 and L302
are on ST's lands too and C318's ground via and pin 42's return are ST's own, 0.3 / 0.2 mm (the loop is ST's, on our
stack-up; the record); and the board since D-097, the same with those two vias at 0.25 / 0.15 mm (r2_vias.py --shrink).
AN5165 Rev 11 §5.3.2 asks for ESL <= 2.0 nH.

Model: the loop's inductance as the sum of its pieces' partial inductances, the same way for both boards.
  - a via:    L = 5.08 h [ln(4h/d) + 1] nH, h (barrel length the current runs) and d (drill) in inches
              (Johnson & Graham, High-Speed Digital Design, the via-inductance formula);
  - a track:  L = 0.2 nH/mm * len * ln(8h/w + w/(4h)), h the height over the ground plane (L2), w the width
              (microstrip over a plane, w/h <= 1; Wheeler's narrow-strip form);
  - the capacitor: ESL_0402, the same on both boards (ASSUMPTION, it cancels in the comparison).
The sum ignores the mutual inductance between pieces that carry opposite currents. It lowers every loop; r2's back
case more, as its two vias run side by side 0.8 mm apart. Read the result as a comparison, not as an absolute value.
Each loop closes through pin 42 (VSSSMPS): on ST's board and on r2 since D-096 its 0.2 mm track to ST's GND via 0.73 mm
away (r2_planes.py --top; 0.25 / 0.15 mm on r2 since D-097), in D-090 / D-093 its 0.15 mm stub to our GND via 0.6 mm away (r2_planes.py --decoupling);
between the two vias the current runs on L2 (not counted).

Geometry. ST's: from scripts/pcb/mb1355_rf.json (MB1355.PcbDoc), its stack-up L1->L2 18 mil. r2's: the copper that
scripts/pcb/r2_planes.py --decoupling (D-092, back), --c318 (D-093, top) and --top (D-096) lay, on JLC04161H-7628 (docs/layout.md:
L1 0.035 / 0.2104 / L2 0.0152 / 1.065 / L3 0.0152 / 0.2104 / L4 0.035 mm).
Run: python3 simulation/smps_loop.py -> simulation/results/smps_loop.json
"""

import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MM_PER_IN = 25.4
ESL_0402 = 0.4          # nH, ASSUMPTION: a 0402 MLCC is 0.3-0.5 nH; the same part on both boards
LIMIT = 2.0             # nH, AN5165 Rev 11 §5.3.2

# JLC04161H-7628, layer centres from the top (mm)
L1, L2, L3, L4 = 0.0175, 0.2454 + 0.0076, 1.3256 + 0.0076, 1.5512 + 0.0175


def via(h_mm, drill_mm):
    h, d = h_mm / MM_PER_IN, drill_mm / MM_PER_IN
    return 5.08 * h * (math.log(4 * h / d) + 1)


def track(length_mm, width_mm, height_mm):
    return 0.2 * length_mm * math.log(8 * height_mm / width_mm + width_mm / (4 * height_mm))


def st_data():
    data = json.loads((ROOT / "scripts/pcb/mb1355_rf.json").read_text())
    tracks = [t for t in data["tracks"] if t["net"] == "NetC23_1" and t["width"] == 0.25]
    return data, sum(math.dist(t["start"], t["end"]) for t in tracks)


def st_loop():
    """ST's C24 (our C318): pin 44 -> 0.25 mm track -> C24 pad 1; C24 pad 2 -> GND via 0.3 / 0.2 -> L2; L2 -> pin 42's
    GND via 0.3 / 0.2 -> 0.2 mm track -> pin 42."""
    data, length = st_data()
    h12 = 18 * 0.0254                                   # L1 -> L2, 18 mil (MB1355 stack-up)
    pin = tuple(data["mcu"]["pads"]["44"])
    pin42 = tuple(data["mcu"]["pads"]["42"])
    ret = next(t for t in data["tracks"] if t["net"] == "GND" and t["layer"] == "F.Cu" and pin42 in
               (tuple(t["start"]), tuple(t["end"])) and any(v["at"] in (t["start"], t["end"]) for v in data["vias"]))
    ret_via = next(v for v in data["vias"] if v["at"] in (ret["start"], ret["end"]))
    cap = next(p for p in data["parts"] if p["st"] == "C24")
    pads = {n: (x, y) for n, x, y in cap["pads"]}
    gnd = min((v for v in data["vias"] if v["net"] == "GND"), key=lambda v: math.dist(v["at"], pads["2"]))
    pieces = {
        "pin 44 -> C24, 0.25 mm track on L1": track(length, 0.25, h12),
        "C24 (ESL, ASSUMPTION)": ESL_0402,
        f"C24 pad 2 -> GND via, {math.dist(gnd['at'], pads['2']):.2f} mm on L1": track(math.dist(gnd["at"], pads["2"]),
                                                                                         0.3, h12),
        f"GND via {gnd['size']} / {gnd['drill']} L1 -> L2": via(h12, gnd["drill"]),
        f"pin 42's GND via {ret_via['size']} / {ret_via['drill']}, L2 -> L1": via(h12, ret_via["drill"]),
        f"pin 42's {ret['width']} mm track on L1": track(math.dist(ret["start"], ret["end"]), ret["width"], h12),
    }
    return pieces, {"track_mm": round(length, 3), "pin": pin}


PIN44, PIN42 = (-21.499, 84.826), (-21.499, 85.626)       # U301's pads on r2 (design frame since D-101, mm)
PIN42_VIA = (-22.099, 85.626)                             # pin 42's GND via 0.25 / 0.15 (r2_planes.py --decoupling)
C318_2 = (-23.605, 84.175)                                # C318's ground pad (ST's C24 land)
ST_C24_VIA, ST_PIN42_VIA = (-23.849, 84.265), (-22.233, 85.626)   # ST's GND vias on r2 (r2_planes.py --top)
ST_VIA_D096, ST_VIA_D097 = (0.3, 0.2), (0.25, 0.15)      # their diameter / drill, mm: ST's (D-096); r2_vias.py (D-097)


def pin42_return():
    return {
        "pin 42's via 0.25 / 0.15, L2 -> L1": via(L2 - L1, 0.15),
        "pin 42's 0.15 mm stub on L1": track(math.dist(PIN42, PIN42_VIA), 0.15, L2 - L1),
    }


def r2_top(via_size):
    """r2 since D-096 (r2_planes.py --top): pin 44 -> ST's 0.25 mm track on L1 -> C318 pad 1; C318 pad 2 -> ST's GND
    via beside it -> L2; L2 -> ST's GND via -> ST's 0.2 mm track -> pin 42. via_size: the two vias' (diameter, drill)."""
    _, length = st_data()                                  # ST's track, copied as it is
    d, drill = via_size
    return {
        "pin 44 -> C318, ST's 0.25 mm track on L1": track(length, 0.25, L2 - L1),
        "C318 (ESL, ASSUMPTION)": ESL_0402,
        f"C318 pad 2 -> ST's GND via, {math.dist(C318_2, ST_C24_VIA):.2f} mm on L1": track(
            math.dist(C318_2, ST_C24_VIA), 0.3, L2 - L1),
        f"ST's GND via {d} / {drill}, L1 -> L2": via(L2 - L1, drill),
        f"pin 42's ST GND via {d} / {drill}, L2 -> L1": via(L2 - L1, drill),
        "pin 42's ST 0.2 mm track on L1": track(math.dist(PIN42, ST_PIN42_VIA), 0.2, L2 - L1),
    }


def r2_c318():
    """D-093 (r2_planes.py --c318; the record): pin 44 -> ST's 0.25 mm track on L1 -> C318 pad 1; C318 pad 2 -> the
    GND via 0.45 / 0.2 its ring touched (C309's, on the back then; ST's own via had no room beside it) -> L2; L2 ->
    pin 42's via."""
    _, length = st_data()
    gnd_via = (-24.05, 84.001)
    pieces = {
        "pin 44 -> C318, ST's 0.25 mm track on L1": track(length, 0.25, L2 - L1),
        "C318 (ESL, ASSUMPTION)": ESL_0402,
        f"C318 pad 2 -> GND via, {math.dist(C318_2, gnd_via):.2f} mm on L1": track(math.dist(C318_2, gnd_via), 0.45,
                                                                                  L2 - L1),
        "GND via 0.45 / 0.2, L1 -> L2": via(L2 - L1, 0.2),
    }
    pieces.update(pin42_return())
    return pieces


def r2_back():
    """r2's C318 on the back (r2_planes.py --decoupling, D-090; the record): pin 44 -> F.Cu stub -> via 0.45 / 0.2 ->
    B.Cu stub -> C318 pad 1; C318 pad 2 -> B.Cu stub -> GND via 0.45 / 0.2 -> L2; L2 -> pin 42's via."""
    joint, c318_1, c318_2 = (-22.649, 84.826), (-22.95, 85.200), (-22.95, 84.000)
    gnd_via = (-22.65, 84.001)
    pieces = {
        "pin 44 -> via, 0.15 mm stub on L1": track(math.dist(PIN44, joint), 0.15, L2 - L1),
        "via 0.45 / 0.2, L1 -> L4": via(L4 - L1, 0.2),
        "via -> C318 pad 1, 0.25 mm stub on L4": track(math.dist(joint, c318_1), 0.25, L4 - L2),
        "C318 (ESL, ASSUMPTION)": ESL_0402,
        "C318 pad 2 -> GND via, 0.25 mm stub on L4": track(math.dist(c318_2, gnd_via), 0.25, L4 - L2),
        "GND via 0.45 / 0.2, L4 -> L2": via(L4 - L2, 0.2),
    }
    pieces.update(pin42_return())
    return pieces


def main():
    st, st_geo = st_loop()
    out = {"model": "sum of partial inductances (no mutual), nH", "limit_nH": LIMIT, "esl_0402_nH": ESL_0402,
           "st_mb1355": {k: round(v, 3) for k, v in st.items()}, "st_total_nH": round(sum(st.values()), 2),
           "st_geometry": st_geo}
    cases = [("ST MB1355, C24 on top", "st", st)]
    for key, name, pieces in (("r2_top", "r2, the SMPS parts on ST's lands, ST's vias at 0.25 / 0.15 (D-097, the board)",
                               r2_top(ST_VIA_D097)),
                              ("r2_d096", "r2, the SMPS parts on ST's lands with ST's 0.3 / 0.2 vias (D-096, the record)",
                               r2_top(ST_VIA_D096)),
                              ("r2_c318", "r2, C318 on ST's land, our vias (D-093, the record)", r2_c318()),
                              ("r2_back", "r2, C318 on the back (D-090, the record)", r2_back())):
        out[key] = {k: round(v, 3) for k, v in pieces.items()}
        out[f"{key}_total_nH"] = round(sum(pieces.values()), 2)
        out[f"{key}_over_st"] = round(out[f"{key}_total_nH"] / out["st_total_nH"], 2)
        cases.append((name, key, pieces))
    for name, key, pieces in cases:
        print(name)
        for k, v in pieces.items():
            print(f"  {v:5.2f} nH  {k}")
        print(f"  {out[key + '_total_nH']:5.2f} nH  total (AN5165: <= {LIMIT} nH)"
              + (f", {out[key + '_over_st']} x ST" if key != "st" else ""))
    path = ROOT / "simulation/results/smps_loop.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"written {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
