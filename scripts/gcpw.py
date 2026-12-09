#!/usr/bin/env python3
"""Grounded coplanar waveguide (GCPW) impedance of the RF line, on MB1355's stack-up and on ours (D-037, D-094).

The RF corner is copied from ST's NUCLEO-WB55 (MB1355 rev D-01): a 0.6 mm L1 line with 0.2 mm gaps to the L1
ground, and L2 cut out under it, so the line references L3. This script computes that line on MB1355's stack-up
and on JLC04161H-7628, and what it would be with L2 kept (why ST cuts it). It also keeps the 50 ohm width table
for a line referenced to L2, and r2's line since D-094: 0.3 mm with 0.2 mm gaps over L2.

Model: conformal mapping for coplanar waveguide with a lower ground plane (Wadell, Transmission
Line Design Handbook, 1991, s3.4; Simons, Coplanar Waveguide Circuits, 2001, s2.4), with the
conductor-thickness correction of Gupta et al. (Microstrip Lines and Slotlines, 2nd ed., s7.3):
the strip widens and the gap narrows by delta = (1.25 t / pi) (1 + ln(4 pi w / t)), and the air
part of the field grows with t / gap. Solder mask is ignored (it lowers Z0 by about 1-2 ohm).

Self-check: ST's MLPF-WB55-01E3 output line (DS12804 Fig. 13: 450 um strip, 106.4 um gaps, on
the Fig. 14 stack-up of 1507 um FR-4 and 48 um copper) must come out near 50 ohm.

Run: python3 scripts/gcpw.py  -> table on stdout and simulation/results/gcpw.json
"""

import json
import math
import pathlib

from scipy.optimize import brentq
from scipy.special import ellipk

ROOT = pathlib.Path(__file__).resolve().parent.parent

JLC04161H_7628 = {
    "name": "JLC04161H-7628 L1 over L2",
    "h_mm": 0.2104, "t_mm": 0.035, "er": 4.4,
    "source": "JLCPCB stack-up JLC04161H-7628: 7628 prepreg 0.2104 mm, Dk 4.4; 1 oz outer copper (D-008)",
}
MB1355_L1_L3 = {
    "name": "MB1355 L1 over L3 (L2 cut out)",
    "h_mm": 0.457 + 0.0305 + 0.508, "t_mm": 0.0406, "er": (4.2 * 0.457 + 4.4 * 0.508) / (0.457 + 0.508),
    "source": "MB1355.PcbDoc layer stack: L1 1.6 mil / 18 mil FR-4 Dk 4.2 / L2 1.2 mil / 20 mil Dk 4.4 / L3",
}
JLC04161H_7628_L1_L3 = {
    "name": "JLC04161H-7628 L1 over L3 (L2 cut out)",
    "h_mm": 0.2104 + 0.0152 + 1.065, "t_mm": 0.035, "er": (4.4 * 0.2104 + 4.6 * 1.065) / (0.2104 + 1.065),
    "source": "JLCPCB JLC04161H-7628: 7628 prepreg 0.2104 mm Dk 4.4, L2 0.0152 mm, core 1.065 mm Dk 4.6",
}
MB1355_LINE = {"width_mm": 0.6, "gap_mm": 0.2, "source": "scripts/pcb/mb1355_rf.json (MB1355 D-01 RF tracks, L1 pour gap)"}
R2_LINE = {
    "width_mm": 0.3, "gap_mm": 0.2,
    "source": "scripts/pcb/r2_planes.py --rf (D-094): RF_W, RF_GAP; the gap is ST's 0.2 mm pour clearance",
}
ST_MLPF_REFERENCE = {
    "name": "DS12804 Fig. 14 reference (2-layer)",
    "h_mm": 1.507, "t_mm": 0.048, "er": 4.4,
    "source": "DS12804 Rev 2 Fig. 13 and Fig. 14; FR-4 Dk 4.4 ASSUMPTION",
}


def k_ratio(k):
    return ellipk(k * k) / ellipk(1.0 - k * k)


def gcpw(w_mm, s_mm, h_mm, t_mm, er):
    if t_mm > 0.0:
        delta = 1.25 * t_mm / math.pi * (1.0 + math.log(4.0 * math.pi * w_mm / t_mm))
        w_e, s_e = w_mm + delta, s_mm - delta / 2.0
    else:
        w_e, s_e = w_mm, s_mm
    k1 = w_e / (w_e + 2.0 * s_e)
    k3 = math.tanh(math.pi * w_e / (4.0 * h_mm)) / math.tanh(math.pi * (w_e + 2.0 * s_e) / (4.0 * h_mm))
    r1, r3 = k_ratio(k1), k_ratio(k3)
    e_eff = (r1 + er * r3) / (r1 + r3)
    if t_mm > 0.0:
        e_eff -= (e_eff - 1.0) * (0.7 * t_mm / s_mm) / (r1 + r3 + 0.7 * t_mm / s_mm)
    z0 = 60.0 * math.pi / math.sqrt(e_eff) / (r1 + r3)
    return z0, e_eff


def width_for(z_target, s_mm, stack):
    return brentq(lambda w: gcpw(w, s_mm, stack["h_mm"], stack["t_mm"], stack["er"])[0] - z_target, 0.05, 3.0)


def microstrip_w(z_target, stack):
    h, er = stack["h_mm"], stack["er"]
    a = z_target / 60.0 * math.sqrt((er + 1) / 2) + (er - 1) / (er + 1) * (0.23 + 0.11 / er)
    return h * 8.0 * math.exp(a) / (math.exp(2 * a) - 2.0)


def main():
    results = {"model": __doc__.split("\n\n")[1].replace("\n", " "), "stack": JLC04161H_7628}
    z_ref, _ = gcpw(0.450, 0.1064, **{k: ST_MLPF_REFERENCE[k] for k in ("h_mm", "t_mm", "er")})
    z_in, _ = gcpw(0.200, 0.104, **{k: ST_MLPF_REFERENCE[k] for k in ("h_mm", "t_mm", "er")})
    z_in_ours, e_in_ours = gcpw(0.200, 0.104, **{k: JLC04161H_7628[k] for k in ("h_mm", "t_mm", "er")})
    results["self_check"] = {
        "st_out_450_106": z_ref, "st_in_200_104": z_in,
        "st_in_200_104_on_jlc": z_in_ours, "pass": abs(z_ref - 50.0) <= 3.0,
    }
    print(f"self-check, DS12804 Fig. 13 on its own stack-up: OUT 450/106.4 um -> {z_ref:.1f} ohm, "
          f"IN 200/104 um -> {z_in:.1f} ohm")
    print(f"IN 200/104 um copied onto {JLC04161H_7628['name']}: {z_in_ours:.1f} ohm (e_eff {e_in_ours:.2f})")

    rows = []
    print(f"\n50 ohm on {JLC04161H_7628['name']} (h {JLC04161H_7628['h_mm']} mm, er {JLC04161H_7628['er']}, "
          f"t {JLC04161H_7628['t_mm']} mm)")
    print(f"{'gap mm':>7} {'width mm':>9} {'e_eff':>6} {'lambda_g mm':>11}")
    for gap in (0.127, 0.15, 0.175, 0.2):
        w = width_for(50.0, gap, JLC04161H_7628)
        _, e_eff = gcpw(w, gap, JLC04161H_7628["h_mm"], JLC04161H_7628["t_mm"], JLC04161H_7628["er"])
        lam = 299.792458 / 2.45 / math.sqrt(e_eff)
        rows.append({"gap_mm": gap, "width_mm": w, "e_eff": e_eff, "lambda_g_mm": lam})
        print(f"{gap:7.3f} {w:9.3f} {e_eff:6.2f} {lam:11.1f}")
    results["table"] = rows
    chosen = {"gap_mm": R2_LINE["gap_mm"], "width_mm": R2_LINE["width_mm"], "source": R2_LINE["source"]}
    z_chosen, e_chosen = gcpw(chosen["width_mm"], chosen["gap_mm"], JLC04161H_7628["h_mm"],
                              JLC04161H_7628["t_mm"], JLC04161H_7628["er"])
    z_lo, _ = gcpw(chosen["width_mm"] + 0.03, chosen["gap_mm"] - 0.03, JLC04161H_7628["h_mm"] * 0.9,
                   JLC04161H_7628["t_mm"], JLC04161H_7628["er"] * 1.05)
    z_hi, _ = gcpw(chosen["width_mm"] - 0.03, chosen["gap_mm"] + 0.03, JLC04161H_7628["h_mm"] * 1.1,
                   JLC04161H_7628["t_mm"], JLC04161H_7628["er"] * 0.95)
    chosen.update({"z0": z_chosen, "e_eff": e_chosen,
                   "corners": "width +/-0.03 mm, gap -/+0.03 mm, h -/+10 %, er +/-5 % (ASSUMPTION fab tolerances)",
                   "z0_low_corner": z_lo, "z0_high_corner": z_hi,
                   "microstrip_limit_width_mm": microstrip_w(50.0, JLC04161H_7628)})
    results["r2_line"] = chosen
    gamma = max(abs(z - 50.0) / (z + 50.0) for z in (z_lo, z_hi))
    chosen["worst_return_loss_db"] = -20.0 * math.log10(gamma)
    print(f"\nr2's line since D-094, over L2: {chosen['width_mm']} / {chosen['gap_mm']} mm -> {z_chosen:.1f} ohm "
          f"(corners {z_lo:.1f}-{z_hi:.1f}, worst return loss {chosen['worst_return_loss_db']:.1f} dB)")

    w, s_gap = MB1355_LINE["width_mm"], MB1355_LINE["gap_mm"]
    line = {"geometry": MB1355_LINE}
    for key, stack in (("mb1355", MB1355_L1_L3), ("ours", JLC04161H_7628_L1_L3)):
        z, e = gcpw(w, s_gap, stack["h_mm"], stack["t_mm"], stack["er"])
        z_lo, _ = gcpw(w + 0.03, s_gap - 0.03, stack["h_mm"] * 0.9, stack["t_mm"], stack["er"] * 1.05)
        z_hi, _ = gcpw(w - 0.03, s_gap + 0.03, stack["h_mm"] * 1.1, stack["t_mm"], stack["er"] * 0.95)
        line[key] = {"stack": stack, "z0": z, "e_eff": e, "z0_low_corner": z_lo, "z0_high_corner": z_hi}
        print(f"MB1355 line {w} / {s_gap} mm on {stack['name']}: {z:.1f} ohm (corners {z_lo:.1f}-{z_hi:.1f})")
    z_kept, _ = gcpw(w, s_gap, JLC04161H_7628["h_mm"], JLC04161H_7628["t_mm"], JLC04161H_7628["er"])
    line["ours_if_l2_kept"] = z_kept
    line["difference_ohm"] = line["ours"]["z0"] - line["mb1355"]["z0"]
    print(f"same line over an uncut L2 on JLC04161H-7628: {z_kept:.1f} ohm (why the L2 cut-out is copied)")
    print(f"ours - MB1355: {line['difference_ohm']:+.1f} ohm")
    results["mb1355_line"] = line

    out = ROOT / "simulation" / "results" / "gcpw.json"
    out.write_text(json.dumps(results, indent=2, default=float) + "\n", encoding="utf-8")
    return 0 if results["self_check"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
