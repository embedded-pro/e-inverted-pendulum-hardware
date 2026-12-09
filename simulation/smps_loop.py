#!/usr/bin/env python3
"""U301's SMPS input loop (VDDSMPS pin 44 -> C318 100 nF -> ground -> VSSSMPS pin 42): r2 with C318 on the back (D-090)
against ST's MB1355, where the same capacitor (ST's C24) sits on top. AN5165 Rev 11 §5.3.2 asks for ESL <= 2.0 nH.

Model: the loop's inductance as the sum of its pieces' partial inductances, the same way for both boards.
  - a via:    L = 5.08 h [ln(4h/d) + 1] nH, h (barrel length the current runs) and d (drill) in inches
              (Johnson & Graham, High-Speed Digital Design, the via-inductance formula);
  - a track:  L = 0.2 nH/mm * len * ln(8h/w + w/(4h)), h the height over the ground plane (L2), w the width
              (microstrip over a plane, w/h <= 1; Wheeler's narrow-strip form);
  - the capacitor: ESL_0402, the same on both boards (ASSUMPTION, it cancels in the comparison).
The sum ignores the mutual inductance between pieces that carry opposite currents. It lowers both loops; r2's more,
as its two vias run side by side 0.8 mm apart. Read the result as a comparison, not as an absolute value.

Geometry. ST's: from scripts/pcb/mb1355_rf.json (MB1355.PcbDoc), its stack-up L1->L2 18 mil. r2's: the copper that
scripts/pcb/r2_planes.py --decoupling (D-092) lays, on JLC04161H-7628 (docs/layout.md: L1 0.035 / 0.2104 / L2 0.0152 /
1.065 / L3 0.0152 / 0.2104 / L4 0.035 mm).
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


def st_loop():
    """ST's C24 (our C318): pin 44 -> 0.25 mm track -> C24 pad 1; C24 pad 2 -> GND via 0.3 / 0.2 -> L2."""
    data = json.loads((ROOT / "scripts/pcb/mb1355_rf.json").read_text())
    h12 = 18 * 0.0254                                   # L1 -> L2, 18 mil (MB1355 stack-up)
    pin = tuple(data["mcu"]["pads"]["44"])
    cap = next(p for p in data["parts"] if p["st"] == "C24")
    pads = {n: (x, y) for n, x, y in cap["pads"]}
    tracks = [t for t in data["tracks"] if t["net"] == "NetC23_1" and t["width"] == 0.25]
    length = sum(math.dist(t["start"], t["end"]) for t in tracks)
    gnd = min((v for v in data["vias"] if v["net"] == "GND"), key=lambda v: math.dist(v["at"], pads["2"]))
    pieces = {
        "pin 44 -> C24, 0.25 mm track on L1": track(length, 0.25, h12),
        "C24 (ESL, ASSUMPTION)": ESL_0402,
        f"C24 pad 2 -> GND via, {math.dist(gnd['at'], pads['2']):.2f} mm on L1": track(math.dist(gnd["at"], pads["2"]),
                                                                                         0.3, h12),
        f"GND via {gnd['size']} / {gnd['drill']} L1 -> L2": via(h12, gnd["drill"]),
    }
    return pieces, {"track_mm": round(length, 3), "pin": pin}


def r2_loop():
    """r2's C318 on the back (r2_planes.py --decoupling): pin 44 -> F.Cu stub -> via 0.45 / 0.2 -> B.Cu stub -> C318
    pad 1; C318 pad 2 -> B.Cu stub -> GND via 0.45 / 0.2 -> L2; L2 -> pin 42's via 0.25 / 0.15 -> F.Cu stub -> pin 42."""
    pin44, pin42 = (-21.5, 96.83), (-21.5, 97.63)            # U301 pads (board, design frame)
    joint, c318_1, c318_2 = (-22.649, 96.826), (-22.95, 97.2), (-22.95, 96.0)
    gnd_via, pin42_via = (-22.65, 96.001), (-22.099, 97.626)
    pieces = {
        "pin 44 -> via, 0.15 mm stub on L1": track(math.dist(pin44, joint), 0.15, L2 - L1),
        "via 0.45 / 0.2, L1 -> L4": via(L4 - L1, 0.2),
        "via -> C318 pad 1, 0.25 mm stub on L4": track(math.dist(joint, c318_1), 0.25, L4 - L2),
        "C318 (ESL, ASSUMPTION)": ESL_0402,
        "C318 pad 2 -> GND via, 0.25 mm stub on L4": track(math.dist(c318_2, gnd_via), 0.25, L4 - L2),
        "GND via 0.45 / 0.2, L4 -> L2": via(L4 - L2, 0.2),
        "pin 42's via 0.25 / 0.15, L2 -> L1": via(L2 - L1, 0.15),
        "pin 42's 0.15 mm stub on L1": track(math.dist(pin42, pin42_via), 0.15, L2 - L1),
    }
    return pieces


def main():
    st, st_geo = st_loop()
    ours = r2_loop()
    out = {"model": "sum of partial inductances (no mutual), nH", "limit_nH": LIMIT, "esl_0402_nH": ESL_0402,
           "st_mb1355": {k: round(v, 3) for k, v in st.items()}, "st_total_nH": round(sum(st.values()), 2),
           "st_geometry": st_geo,
           "r2_back": {k: round(v, 3) for k, v in ours.items()}, "r2_total_nH": round(sum(ours.values()), 2)}
    out["r2_over_st"] = round(out["r2_total_nH"] / out["st_total_nH"], 2)
    for name, pieces, total in (("ST MB1355, C24 on top", st, out["st_total_nH"]),
                                ("r2, C318 on the back", ours, out["r2_total_nH"])):
        print(name)
        for k, v in pieces.items():
            print(f"  {v:5.2f} nH  {k}")
        print(f"  {total:5.2f} nH  total (AN5165: <= {LIMIT} nH)")
    print(f"r2 / ST: {out['r2_over_st']}")
    path = ROOT / "simulation/results/smps_loop.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"written {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
