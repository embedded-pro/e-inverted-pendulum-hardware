#!/usr/bin/env python3
"""Phase 1 design calculations: compute component values from datasheet equations.

Writes scripts/schgen/values.json (consumed by the schematic generator) and docs/design-calcs.md.
Every result carries its source. Resistor and capacitor picks are restricted to parts present in
bom/passives.json so each value maps to a stocked JLCPCB part.

Usage: python3 scripts/design_calcs.py
"""

import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PASSIVES = json.loads((ROOT / "bom" / "passives.json").read_text(encoding="utf-8"))


def ohms(text):
    scale = {"k": 1e3, "M": 1e6}
    return float(text[:-1]) * scale[text[-1]] if text[-1] in scale else float(text)


EN_DIVIDER = ("240k", "36k")
RESISTORS = sorted((ohms(k.split("_")[1]), k.split("_")[1]) for k in PASSIVES if k.startswith("R_") and k.endswith("0603"))


rows, values = [], {}


def record(block, item, value, source):
    rows.append((block, item, value, source))


def buck():
    vfb, vin_min, vin_max, vout, fsw = 0.8, 8.5, 13.5, 5.0, 1.2e6
    # D-102: both divider resistors JLCPCB basic parts (no loading fee); R_FBB 10-15 k round TI's recommended 10 k
    basic = [(ohms(k.split("_")[1]), k.split("_")[1]) for k, e in PASSIVES.items()
             if k.startswith("R_") and k.endswith("0603") and e["library"] == "basic" and ohms(k.split("_")[1]) > 0]
    rfbt, rfbt_name, rfbb, rfbb_name = min(((t, tn, b, bn) for t, tn in basic for b, bn in basic if 10e3 <= b <= 15e3),
                                           key=lambda pair: abs(vfb * (1 + pair[0] / pair[2]) - vout))
    vout_real = vfb * (1 + rfbt / rfbb)
    record("TPS62933F", "f_sw", "1.2 MHz (RT pin to GND)", "TPS62933 Table 7-1 / s9.3.5 (RT < 1 kOhm -> 1.2 MHz)")
    record("TPS62933F", "R_FBB / R_FBT", f"{rfbb_name} / {rfbt_name} -> V_OUT {vout_real:.3f} V "
           f"({0.784 * (1 + rfbt / rfbb):.2f}-{0.816 * (1 + rfbt / rfbb):.2f} V over V_FB tolerance); FB divider "
           f"{vfb / rfbb * 1e6:.0f} uA", "Eq. 1, R_FBB = 10 k recommended (s9.3.4); V_FB 784-816 mV (s8.5); the pair of "
           "JLCPCB basic parts with R_FBB 10-15 k closest to 5.0 V (D-102)")
    inductance = 4.7e-6
    ripple = {v: (v - vout) / (fsw * inductance) * vout / v for v in (9.0, 12.6)}
    record("TPS62933F", "L", f"4.7 uH Sunlord SWPA4030S4R7MT (I_sat 3.2 A, I_rms 2 A); ripple {ripple[9.0]:.2f} A at 9 V, "
           f"{ripple[12.6]:.2f} A at 12.6 V", "Eq. 16 range 2.1-6.2 uH; ripple >= 10 % of 3 A for slope "
           "compensation (s10.2.2.7); peak at 0.3 A load ~0.6 A << I_sat; below I_HS_LIMIT 5.8 A only in a hard short")
    record("TPS62933F", "C_OUT", "3 x 22 uF 25 V 0805 X5R (~39 uF effective at 5 V, 13 uF each, simulation/common.py "
           "ASSUMPTION) + 100 nF; the third for the RGB off-step (D-068; 648 mA with 18 LEDs, D-081)",
           "Table 10-2: 20 uF typ effective at 1.2 MHz / 5 V; WS2812B-2020-V6 VDD max 5.3 V")
    record("TPS62933F", "C_IN", "2 x 10 uF 50 V 1206 X5R (CL31A106KBHNNNE) + 100 nF 50 V at the VIN pin; 50 V above the "
           "SMBJ15A's 24.4 V clamp (D-068)", "s10.2.2.9, s11 layout; SMBJ15A V_C (C19077569)")
    record("TPS62933F", "C_BST", "100 nF 16 V X7R", "s10.2.2.5")
    tss = 47e-9 * 0.8 / 5.5e-6
    record("TPS62933F", "C_SS", f"47 nF -> t_SS = {tss * 1e3:.1f} ms (>= 6.8 nF minimum)", "Eq. 6, I_SS 5.5 uA")
    ven_rise, ven_fall, ip, ih = 1.21, 1.17, 0.7e-6, 1.4e-6
    start_target, stop_target = 9.2, 8.5
    r1_ideal = (start_target * ven_fall / ven_rise - stop_target) / (ip * (1 - ven_fall / ven_rise) + ih)
    r2_ideal = r1_ideal * ven_fall / (stop_target - ven_fall + r1_ideal * (ip + ih))
    best = None
    for r1, n1 in RESISTORS:
        for r2, n2 in RESISTORS:
            if not (100e3 <= r1 <= 1e6 and 10e3 <= r2 <= 200e3):
                continue
            start = (ven_rise * (r1 + r2) - r1 * r2 * ip) / r2
            stop = (ven_fall * (r1 + r2) - r1 * r2 * (ip + ih)) / r2
            score = abs(start - start_target) + abs(stop - stop_target)
            if start - stop >= 0.5 and (best is None or score < best[0]):
                best = (score, n1, n2, start, stop, r1, r2)
    _, n1, n2, start, stop, r1, r2 = best
    # The Phase 1 pair stays (the board's thresholds): the catalogue later gained 200k / 30k, which the search above
    # now ranks 0.01 V closer; not worth a change of the start and stop points (review 2026-11-29 #9, D-068).
    n1, n2 = EN_DIVIDER
    r1, r2 = ohms(n1), ohms(n2)
    start = (ven_rise * (r1 + r2) - r1 * r2 * ip) / r2
    stop = (ven_fall * (r1 + r2) - r1 * r2 * (ip + ih)) / r2
    ven_max = (vin_max * r2 + r1 * r2 * (ip + ih)) / (r1 + r2)
    record("TPS62933F", "EN UVLO divider", f"R1 {n1} / R2 {n2}: start {start:.2f} V, stop {stop:.2f} V, "
           f"V_EN at {vin_max} V = {ven_max:.2f} V (< 5.5 V)",
           f"Eq. 3-5 (ideal R1 {r1_ideal / 1e3:.0f}k, R2 {r2_ideal / 1e3:.1f}k); stop at ~2.8 V/cell protects the "
           "LiPo, hysteresis >= 0.5 V (s9.3.6)")
    values["buck"] = {"rfbt": rfbt_name, "rfbb": rfbb_name, "en_r1": n1, "en_r2": n2}


def ldo():
    """D-104: AMS1117-3.3 (C6186, basic part) in place of the TLV75533P."""
    s4 = json.loads((ROOT / "simulation" / "results" / "s4_rails.json").read_text(encoding="utf-8"))["ldo_equations"]
    record("AMS1117-3.3", "output", "3.201-3.399 V over 0-0.8 A, 4.75-12 V in and temperature (+/-3 %): inside U301 "
           "1.71-3.6 V, U701 (MPU-6500) 1.71-3.45 V, U803 2.7-5.5 V, U702 1.65-3.6 V",
           "AMS1117 datasheet p.3; DS11929; MPU-6500 Table 3; M24SR64-Y p.1; ZD25WQ80C p.1; S4 (simulation/rails.py)")
    record("AMS1117-3.3", "headroom", f"+5V >= {s4['v5_min_V']:.3f} V (V_FB min) - dropout 1.3 V - 3.399 V = "
           f"{s4['dropout_headroom_static_V'] * 1e3:.0f} mV; {s4['dropout_headroom_led_step_V'] * 1e3:.0f} mV left on the "
           "RGB off-to-white step (bench item)",
           "dropout <= 1.3 V at 0.8 A, lower at lower current (p.1, p.3); TPS62933 Eq. 21 for the 5V0 dip (S4)")
    record("AMS1117-3.3", "C_IN / C_OUT", "1 uF 50 V X5R / 10 uF 16 V solid tantalum, case A (TAJA106K016RNJ, C7171, "
           "basic)", "p.4: a solid-tantalum output cap for stability (22 uF covers ADJ bypass; the fixed part has none)")
    record("AMS1117-3.3", "minimum load", "R205 330 Ohm: 10 mA at 3.3 V (33 mW)", "p.3 minimum load 5 / 10 mA, Note 5")
    record("AMS1117-3.3", "dissipation", f"{s4['dissipation_W']:.2f} W ((5.08 - 3.201) V x 125 mA + 5.08 V x 11 mA I_Q) "
           f"-> +{s4['dissipation_rise_C_at_80CW']:.0f} C at 80 C/W", "p.3 I_Q; Table 1 p.5 (100 mm2 tab copper, "
           "2500 mm2 on the back); load from docs/architecture.md")


def lse():
    record("LSE", "none", "no 32.768 kHz crystal (D-082): the RF wake-up clock is HSE / 1024 = 31.25 kHz; the firmware "
           "never enters Stop modes, so the HSE stays on", "AN5289 Rev 18 p. 47; ST knowledge article 'Configuring "
           "STM32WB for Bluetooth LE without an LSE crystal'; DS11929 Rev 18 Table 56 (HSE 350 uA at device level)")
    record("HSE", "crystal", "NX2016SA-32MHZ-EXS00A-CS06654, no external caps (HSETUNE), MB1355 X1 land",
           "DS11929 Table 5 note 1 reference part; Table 52 C_L 6-8 pF, ESR <= 100 Ohm; same part as MB1355")


def vbat_divider():
    r1, r2 = 100e3, 27e3
    ratio = r2 / (r1 + r2)
    thevenin = r1 * r2 / (r1 + r2)
    worst = r1 / (r1 + r2) * 0.02
    record("VBAT sense", "divider", f"100k / 27k: ratio {ratio:.4f}, 12.6 V -> {12.6 * ratio:.3f} V, "
           f"13.5 V -> {13.5 * ratio:.2f} V", "headroom below VDDA 3.3 V")
    record("VBAT sense", "source impedance", f"{thevenin / 1e3:.1f} kOhm (< 50 kOhm R_AIN max), "
           "100 nF bucket >> 20 x 5 pF C_ADC, tau 2.1 ms", "DS11929 Table 73; analog-circuit-design s6")
    record("VBAT sense", "ratio error", f"+/-{worst * 100:.2f} % worst case with 1 % parts "
           f"(+/-{12.6 * worst / 3 * 1000:.0f} mV per cell); calibrate per board + VREFINT", "sensitivity of R2/(R1+R2)")


def power_path():
    r_pullup, r_switch, c_miller, c_gs = 100e3, 100e3, 47e-9, 1e-6
    for vbat in (9.0, 13.5):
        vgs = vbat * r_pullup / (r_pullup + r_switch)
        record("Power path", f"V_GS at {vbat} V", f"-{vgs:.1f} V (HL3407A R_DS(on) <= 68 mOhm at -4.5 V, two in "
               "parallel per side: <= 34 mOhm per side; limit +/-20 V; BZT52C15 clamps transients)",
               "100k gate-source / 100k to GND through SW101 or Q102 (S1 models them as one switch; D-100); HL3407A "
               "(C28646269) p.2; D-104")
    rds, hot = 0.068, 1.25  # HL3407A R_DS(on) max at -4.5 V (p.2); x1.25 at 125 C (Fig. 4)
    for amps, label in ((1.2, "continuous"), (4.2, "peak")):
        p_fet = (amps / 2) ** 2 * rds * hot
        record("Power path", f"FET heat, {label}", f"{amps} A shared by two: {p_fet:.2f} W per FET -> +{p_fet * 105:.0f} C "
               "(R_thJA 105 C/W)", "HL3407A p.1 (P_D 1.2 W, R_thJA 105 C/W), p.2, Fig. 4; currents D-027 (S0, S3)")
    s1 = json.loads((ROOT / "simulation" / "results" / "s1_power_entry.json").read_text(encoding="utf-8"))["current"]["results"]
    plateau = 2.2  # HL3407A Fig. 2 near 1 A
    i_gate = (12.6 - plateau) / r_switch - plateau / r_pullup
    slew = i_gate / c_miller
    c_load = 220e-6 + 6 * 10e-6
    record("Power path", "soft start", f"47 nF + 1k gate-to-VBAT (Miller): I_G ~{i_gate * 1e3:.2f} mA -> ~{slew / 1e3:.1f} V/ms, "
           f"inrush ~{c_load * slew:.2f} A for ~{12.6 / slew * 1e3:.0f} ms",
           f"S1: {s1['switch_on_new']['i_peak_A']:.2f} A peak with the 4.74 W logic load (18 RGB LEDs at full white, "
           f"D-081, D-104), {s1['switch_on_new']['rise_10_90_ms']:.1f} ms 10-90 % rise (was 44.6 A on hot plug with the "
           "Phase 1 values)")
    record("Power path", "hot plug, switch off", f"1 uF gate-source cap: V_GS step = -12.6 x 47n/(47n+1u) = "
           f"{-12.6 * c_miller / (c_miller + c_gs):.2f} V (< |V_th,min| 1.0 V), FET stays off",
           f"S1: VBAT stays at {s1['hot_plug_switch_off']['vbat_peak_V']:.3f} V (was 10.5 V with the Phase 1 values)")
    record("Power path", "turn-off", f"tau = 100k x (1 uF + 47 nF) = {r_pullup * (c_gs + c_miller) * 1e3:.0f} ms; "
           "don't switch off while the motors are driven", "S1 regen cases: "
           f"{max(s1[k]['fet2_energy_after_off_mJ'] for k in ('regen_stall_dump', 'regen_pushed_20V_emf')) / 2:.0f} mJ "
           "per load-side FET after the switch opens")
    record("Power path", "TVS", "SMBJ15A after the FETs: V_RWM 15 V > 13.5 V, V_C 24.4 V < 30 V (HL3407A), 32 V (TPS62933)",
           "SMBJ15A (C19077569) electrical table, as Littelfuse's SMBJ p.2 (D-103); must not sit before the reverse-polarity FETs")


def power_button():
    """D-100: SW101 push button + MCU hold (Q102) + NFC power-on (Q103 cascode on the M24SR64-Y GPO)."""
    body_diode = 0.7  # ASSUMPTION: Q101 / Q105's body diodes feed PP_S until the FETs turn on
    r_gate, r_sense = (5.1e3, 5.1e3), (27e3, 10e3)
    for vbat in (9.0, 12.6):
        v = vbat - body_diode
        i = v / sum(r_gate) + v / sum(r_sense)
        record("Power button", f"SW101 current at {vbat} V", f"{i * 1e3:.2f} mA through the contacts at the press "
               f"(PP_S = {v:.1f} V before the FETs turn on): >= 1 mA minimum (silver), <= 50 mA, <= 32 V",
               "C&K KMR2 (KMR231NGLFS, C221679) electrical table: LFS = silver, NG = no ground pin; R108 / R109 5.1k + R110 / R111 27k / 10k")
    vf_max, vth_max, vth_min = 0.715, 1.45, 0.65  # 1N4148WS VF at 1 mA; AO3400A V_GS(th)
    v_btn = (9.0 - body_diode) / 2 - vf_max
    v_mcu = 3.3 - 0.4 - vf_max
    record("Power button", "hold gate (Q102)", f"from SW101: BTN_G = PP_S / 2 -> HOLD_G >= {v_btn:.2f} V at 9.0 V, "
           f"<= {12.6 / 2:.1f} V at 12.6 V (V_GS max 12 V); from PWR_HOLD (PC11): >= {v_mcu:.2f} V; both > V_th max "
           f"{vth_max} V; R107 100k holds Q102 off while PC11 floats in reset",
           "AO3400A (C20917) V_GS(th) 0.65-1.45 V, V_GS +/-12 V; 1N4148WS (C2128) VF1 0.715 V at 1 mA; DS11929 V_OH >= "
           "VDD - 0.4 V")
    lo = 10e3 * 0.99 / (27e3 * 1.01 + 10e3 * 0.99)
    hi = 10e3 * 1.01 / (27e3 * 0.99 + 10e3 * 1.01)
    vih, vih_design, ft_off = 0.7 * 3.3, 0.49 * 3.3 + 0.26, 3.6
    record("Power button", "BTN_SENSE (PC14)", f"27k / 10k: {lo:.4f}-{hi:.4f} with 1 % parts -> {9.0 * lo:.2f} V at 9.0 V, "
           f"{12.6 * hi:.2f} V at 12.6 V; V_IH {vih:.2f} V (tested) reached above {vih / lo:.2f} V, {vih_design:.2f} V (by "
           f"design) above {vih_design / lo:.2f} V; with VDD off the pin stays < {ft_off} V up to {ft_off / hi:.1f} V of "
           "battery; no internal pull on PC14; input only (backup-domain pin)",
           "DS11929 Rev 18 Table 72 (V_IH notes 1 / 2, V_IN < VDD + 3.6 V note 5, pulls off above VDD + 0.3 V note 7), "
           "Table 16 note 1 (PC13-PC15 not current sources)")
    tau = 27e3 * 10e3 / 37e3 * 100e-9
    record("Power button", "debounce", f"(27k || 10k) x 100 nF = {tau * 1e3:.2f} ms RC; contact bounce <= 3 ms -> the "
           "firmware debounces >= 5 ms", "KMR2 bounce time <= 3 ms")
    ratio = 4.7 / 14.7
    ratio_hi = 4.7 * 1.01 / (10 * 0.99 + 4.7 * 1.01)
    gpo_max = 12.6 * ratio_hi - vth_min
    record("NFC power-on", "cascode bias (Q103)", f"10M / 4.7M from PP_S: V_G = {ratio:.3f} x PP_S = {9.0 * ratio:.2f} V at "
           f"9.0 V, {12.6 * ratio:.2f} V at 12.6 V (> V_th max {vth_max} V); NFC_GPO <= V_G - V_th min = {gpo_max:.2f} V "
           "while off: < 3.6 V (PA2, VDD off) and < 6.5 V (GPO abs max)",
           "AO3400A (C20917); DS11929 Table 72 note 5; M24SR64-Y DocID023790 Rev 20 Table 73")
    for vbat in (9.0, 12.6):
        i_gpo = (vbat - vf_max - 0.4) / 200e3
        vgs = (vbat - vf_max - 0.4) / 2
        record("NFC power-on", f"GPO sink at {vbat} V", f"~{i_gpo * 1e6:.0f} uA (R101 + R102 through D103 and Q103); Q101 V_GS "
               f"~-{vgs:.2f} V until PWR_HOLD takes over (HL3407A V_th 1.0-2.4 V)",
               "M24SR64-Y Table 77: V_OL 0.4 V at 1 mA, given for VCC 2.7-5.5 V only; GPO without VCC (RF field only, "
               "Table 2, s2.7) is UNVERIFIED: bench test (D-100)")
    record("NFC power-on", "D103 / D820", "D103 stops NFC_GPO (pulled up while on) reaching SW_ON through Q103's body diode; "
           f"D820 stops the dead +3V3 holding NFC_GPO low while off; on: NFC_GPO high >= {3.3 - vf_max:.2f} V > V_IH "
           f"{vih:.2f} V", "1N4148WS (C2128) VF1; DS11929 Table 72")
    leak = {"Q104 + Q106 (HL3407A) I_DSS": 2.0, "Q102 (AO3400A) I_DSS": 1.0, "R112 + R113": 12.6 / 14.7, "M24SR GPO I_LO": 2.0,
            "PA2 (FT, VDD off)": 0.2, "D820 I_R": 0.025}
    total = sum(leak.values())
    record("Power button", "off-state drain", f"<= {total:.1f} uA at 25 C, max values ("
           + ", ".join(f"{k} {v:.2f}" for k, v in leak.items()) + " uA); HW-PWR-007 limit 10 uA",
           "HL3407A (C28646269) I_DSS 1 uA at 24 V (p.2); AO3400A I_DSS 1 uA at 30 V (5 uA at 55 C); M24SR64-Y Table 77 I_LO; "
           "DS11929 Table 72 (FT_xx above VDD + 1 V); 1N4148WS I_R2 25 nA at 20 V")
    leak_sw_on = {25: (1.0 + 2.2) * 1e-6, 55: (5.0 + 2.2) * 1e-6}  # Q102 I_DSS + the cascode path's sinks
    record("Power button", "leakage on the FETs' gates", f"SW_ON's leakage through R101 100k: -{leak_sw_on[25] * 100e3:.2f} V "
           f"at 25 C, -{leak_sw_on[55] * 100e3:.2f} V at 55 C (Q102 5 uA) < |V_th,min| 1.0 V: the four FETs stay off",
           "AO3400A I_DSS (C20917); HL3407A V_th 1.0-2.4 V (C28646269 p.2)")
    s1 = json.loads((ROOT / "simulation" / "results" / "s1_power_entry.json").read_text(encoding="utf-8"))
    t_on = max(s1["current"]["results"][k]["t_vbat_90_ms"] for k in ("switch_on_new", "switch_on_aged", "switch_on_low"))
    tss = 47e-9 * 0.8 / 5.5e-6 * 1e3
    t_total = t_on + tss + 0.4 + 5.0
    tau_off = 100e3 * (1e-6 + 47e-9)
    vgs = [abs(s1["current"]["results"][k]["vgs_min_V"]) for k in ("switch_on_low", "switch_on_new")]
    t_hold = [tau_off * math.log(v / 2.4) * 1e3 for v in vgs]
    record("Power button", "press time", f"VBAT at 90 % {t_on:.1f} ms after the press (worst of 12.6 V new / aged, 9.8 V aged) "
           f"+ t_SS {tss:.1f} ms (the AMS1117 tracks it, in regulation within it) + reset 0.4 ms + firmware 5 ms = "
           f"{t_total:.0f} ms: hold SW101 >= 100 ms; if the MCU never holds, the FETs' |V_GS| falls below 2.4 V "
           f"{t_hold[0]:.0f}-{t_hold[1]:.0f} ms after the release "
           f"(tau {tau_off * 1e3:.0f} ms from -{vgs[0]:.2f} / -{vgs[1]:.2f} V)",
           "S1 (simulation/power_entry.py, switch_on_*); TPS62933 Eq. 6; S4 (AMS1117 in regulation 6.4 ms into t_SS); "
           "HL3407A V_th max 2.4 V; DS11929 Table 35 "
           "t_RSTTEMPO 400 us; firmware 5 ms ASSUMPTION")


def drive():
    record("DRV8711", "VM", "10 nF 50 V + 1 uF 50 V + 220 uF 35 V bulk (TI's C2 / C8 / C1 values, D-040; TI's 100 V "
           "parts as JLCPCB basic 50 V parts, VM <= 24.4 V at the clamp, D-102); per bridge "
           "10 uF 50 V 1206 X5R + 100 nF 50 V at the half-bridges (50 V above the 24.4 V clamp, D-068)",
           "SLVSC40 Critical Components p.4; BOOST-DRV8711 SLVC575B BOM (D-040); power-pcb-layout s3.1 hot loop")
    record("DRV8711", "VCP / CP1-CP2", "1 uF 50 V X7R VCP-to-VM / 100 nF 50 V X7R (TI's C4 / C3 values, D-040; TI's "
           "100 V C3 as a basic 50 V part, D-102; >= VM + 12 V = 25.5 V at 13.5 V, 36.4 V at the 24.4 V clamp)",
           "SLVSC40 p.3-4; BOOST-DRV8711 SLVC575B BOM (D-040)")
    record("DRV8711", "V5 / VINT / BEMF", "100 nF 50 V X7R / 1 uF 50 V X5R / 1 nF 50 V X7R to GND (TI's values; "
           "TI's 25 V / 16 V parts as JLCPCB basic parts, D-102)", "SLVSC40 p.3-4; BOOST-DRV8711 SLVC575B BOM")
    record("DRV8711", "pull-ups", "nFAULT, nSTALL 10k; SDATO (open-drain, shared MISO) 2.2k -> tau ~66 ns with 30 pF",
           "SLVSC40 p.3; SPI <= 4 MHz (p.8)")
    record("DRV8711", "SLEEPn", "10k pull-down: no internal pull, keeps the driver asleep while the MCU is in reset",
           "SLVSC40 p.3; AINx/BINx/RESET/SCS have internal pull-downs")
    record("DRV8711", "phase clamps", "none (D-080), as on TI's board: the FETs' body diodes hold the phase at -0.74 V "
           "(dead time) and VM + 0.73 V (regenerating) for ~3 us per period, past the -0.6 V / VM + 0.6 V abs max: an "
           "open item for the bench", "S2 (2026-12-07); SLVSC40H s6.1; BOOST-DRV8711 SLVC575B (no clamps)")
    record("DRV8711", "Rsense", "50 mOhm 2512 3 W 50 ppm/C (CRA2512, BOOST-DRV8711 R1 / R2, D-040); 2.0 A trip -> 0.2 W; ISGAIN 20, TORQUE 186",
           "D-027; S0 (simulation/REPORT.md); Eq. 1 p.11")
    record("DRV8711", "ISENSE filter", "Kelvin taps by TI's net ties NT501-NT504 (no series resistors, D-040); 1 nF C0G "
           "across xISENP / xISENN, not fitted (C501 / C504; with it the RC is set by the trace and pin resistance)",
           "SLVSC40 p.16 Fig. 6 (symmetric, <= 500 Ohm, matched 1 %); BOOST-DRV8711 SLVC575B (D-040)")
    record("DRV8711", "firmware", "IDRIVE 00 (50/100 mA, default); TBLANK >= 1.2 us (sense amp settling); "
           "SCLK <= 4 MHz; SCS active-high GPIO",
           "SLVSC40 p.7-8")


def interfaces():
    fc = 1 / (2 * math.pi * 100 * 1e-9)
    record("Encoders", "input RC", f"100 Ohm + 1 nF -> f_c {fc / 1e6:.2f} MHz (>> 2.4 kHz channel rate: 13 PPR x 182 rev/s), "
           "rise 220 ns", "S0 encoder rate (simulation/results/sizing_summary.json); analog-circuit-design s5")
    record("Encoders", "pull-ups", "10k to encoder VCC, fitted: a defined input with the cable unplugged; open-collector "
           "encoders: tau 11 us << 104 us quarter period at 2.4 kHz (D-068)", "tau = R x (1 nF + cable); SCBA004")
    record("Encoders", "buffer", "SN74LVC3G17 at 3V3: V_T+ <= 1.87 V, inputs 5.5 V tolerant with I_off",
           "SCES470D p.3-4")
    r_max = 300e-9 / (0.8473 * 100e-12)
    r_min = (3.3 - 0.4) / 3e-3
    record("Qwiic I2C", "pull-ups", f"2.2k (window {r_min:.0f}-{r_max:.0f} Ohm, Fast mode, C_b 100 pF)", "SLVA689A")
    record("Qwiic I2C", "3V3 out", "F801 SMD0805P010TF 100 mA hold PTC + C824 1 uF at J801: a shorted module can't pull "
           "+3V3 down (D-068)", "same part as F601 (D-016)")
    record("SPI1 bus", "SCK", "R301 33 Ohm at PB3: one source termination for the DRV8711, the flash and the IMU "
           "(D-074)", "mcu-circuit-design s9 (0-33 Ohm); firmware-interface.md (IMU reads up to 20 MHz)")
    record("Status LED", "series R", "red KT-0603R, 1k on PB0: (3.3 - 1.8) V / 1k = ~1.5 mA (D-102: the basic 0603 "
           "LED; the net keeps the firmware's name LED_GREEN)", "KT-0603R (C2286) V_F 1.8-2.4 V at 20 mA; V_F 1.8 V at "
           "1.5 mA ASSUMPTION")
    leds, i_channel = 18, 12e-3  # D-081: two 3 x 3 eyes
    i_chain = leds * 3 * i_channel
    record("RGB LEDs", "chain", f"{leds} x WS2812B-2020-V6 on +5V, 12 mA per colour, 36 mA per LED at full white -> "
           f"{i_chain * 1e3:.0f} mA for the chain; 100 nF per LED, 10 uF at the chain input",
           "WS2812B-2020-V6 p.1 (12 mA per channel), p.3 (36 mA colour mix), p.6 (C_n 100 nF); 10 uF ASSUMPTION")
    v5_max, vdd_min = 0.816 * (1 + 68 / 13), 3.201
    tau = 2.2e3 * 35e-12
    late = tau * math.log((v5_max - (3.3 - 1.6)) / (v5_max - 0.55 * v5_max))
    record("RGB LEDs", "data level", f"LED V_IH = 0.55 VDD = {0.55 * v5_max:.2f} V at {v5_max:.2f} V vs PB9's V_OH "
           f">= VDD - 0.4 = {vdd_min - 0.4:.2f} V at {vdd_min} V: no margin driven directly, so Q801 BSS138 (gate +3V3, source PB9) with R812 2.2k to "
           "+5V gives 5 V highs; lows <= 0.4 V + 2.3 mA x <= 10 Ohm ~ 0.43 V < V_IL 0.7 V (D-104)",
           "WS2812B-2020-V6 p.3; DS11929 Output voltage characteristics (VOH / VOL, 8 mA); BSS138 (C7420339) p.2 "
           "(V_th 0.8-1.6 V, <= 3 Ohm at 4.5 V; 10 Ohm at V_GS 2.9 V ASSUMPTION); AMS1117 p.3")
    record("RGB LEDs", "data edges", f"rise: Q801 lets go at 3.3 V - V_th, R812 pulls on with tau = 2.2k x 35 pF = "
           f"{tau * 1e9:.0f} ns: V_IH reached <= {late * 1e9:.0f} ns late, so T0H / T1H shrink by that much: the "
           "firmware sets T0H >= 250 ns (window 220-380 ns); fall: Q801 conducts, fast",
           "WS2812B-2020-V6 p.3 (C_I 15 pF), p.5 (T0H); BSS138 p.2 (C_oss 15 pF); 5 pF of track ASSUMPTION")
    record("RGB LEDs", "data line", "R803 10k pull-down on PB9: Q801 conducts and the data stays low while PB9 floats "
           "in reset; R802 33 Ohm series damping at Q801's drain", "D-104; mcu-circuit-design s9")
    i_ldo = 0.115 + 0.010 + 0.011
    i_5v = i_chain + i_ldo + 0.020 + 5.0 / 2.2e3
    record("+5V budget", "load", f"RGB chain {i_chain * 1e3:.0f} mA + 3V3 LDO input {i_ldo * 1e3:.0f} mA (115 load + "
           f"10 R205 + 11 I_Q) + encoders 20 mA + R812 2.3 mA = {i_5v * 1e3:.0f} mA; L201 peak "
           f"{i_5v + 0.53 / 2:.2f} A at 12.6 V << I_sat 3.2 A, TPS62933F 3 A; logic load 5 V x {i_5v:.3f} A / 0.85 = "
           f"{5 * i_5v / 0.85:.2f} W", "docs/architecture.md; L201 ripple row above; AMS1117 p.3 (I_Q); D-104")
    record("BOOT0", "entry", "10k pull-down, no button: test pad TP302 to +3V3 at reset, or nSWBOOT0 / nBOOT0 option "
           "bytes over SWD", "mcu-circuit-design s3; RM0434 option bytes")


def main():
    buck()
    ldo()
    lse()
    vbat_divider()
    power_path()
    power_button()
    drive()
    interfaces()
    values["vdda_ferrite"] = {"lcsc": "C1002", "mpn": "GZ1608D601TF"}  # D-102: basic part
    values["stdc14_footprint"] = "e-inverted-pendulum:Samtec_FTSH-107-01-L-DV-K_2x07_P1.27mm_Vertical_SMD"  # D-068
    (ROOT / "scripts" / "schgen" / "values.json").write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
    lines = ["# Design calculations (Phase 1)", "",
             "Generated by `python3 scripts/design_calcs.py`. Values feed `scripts/schgen/values.json` and the schematic "
             "generator; do not edit by hand.", "", "| Block | Item | Value | Source |", "|---|---|---|---|"]
    lines += [f"| {b} | {i} | {v} | {s} |" for b, i, v, s in rows]
    (ROOT / "docs" / "design-calcs.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for b, i, v, _ in rows:
        print(f"{b:12} {i:22} {v}")


if __name__ == "__main__":
    main()
