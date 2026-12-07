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


def nearest(value):
    return min(RESISTORS, key=lambda r: abs(math.log(r[0] / value)) if r[0] > 0 else 1e9)


rows, values = [], {}


def record(block, item, value, source):
    rows.append((block, item, value, source))


def buck():
    vfb, vin_min, vin_max, vout, fsw = 0.8, 8.5, 13.5, 5.0, 1.2e6
    rfbb = 10e3
    rfbt_ideal = (vout - vfb) / vfb * rfbb
    rfbt, rfbt_name = nearest(rfbt_ideal)
    vout_real = vfb * (1 + rfbt / rfbb)
    record("TPS62933F", "f_sw", "1.2 MHz (RT pin to GND)", "TPS62933 Table 7-1 / s9.3.5 (RT < 1 kOhm -> 1.2 MHz)")
    record("TPS62933F", "R_FBB / R_FBT", f"10k / {rfbt_name} -> V_OUT {vout_real:.3f} V "
           f"({0.784 * (1 + rfbt / rfbb):.2f}-{0.816 * (1 + rfbt / rfbb):.2f} V over V_FB tolerance)",
           "Eq. 1, R_FBB = 10 k recommended (s9.3.4); V_FB 784-816 mV (s8.5)")
    inductance = 4.7e-6
    ripple = {v: (v - vout) / (fsw * inductance) * vout / v for v in (9.0, 12.6)}
    record("TPS62933F", "L", f"4.7 uH Sunlord SWPA4030S4R7MT (I_sat 3.2 A, I_rms 2 A); ripple {ripple[9.0]:.2f} A at 9 V, "
           f"{ripple[12.6]:.2f} A at 12.6 V", "Eq. 16 range 2.1-6.2 uH; ripple >= 10 % of 3 A for slope "
           "compensation (s10.2.2.7); peak at 0.3 A load ~0.6 A << I_sat; below I_HS_LIMIT 5.8 A only in a hard short")
    record("TPS62933F", "C_OUT", "3 x 22 uF 25 V 0805 X5R (~39 uF effective at 5 V, 13 uF each, simulation/common.py "
           "ASSUMPTION) + 100 nF; the third for the 432 mA RGB off-step (D-068)",
           "Table 10-2: 20 uF typ effective at 1.2 MHz / 5 V; WS2812B-2020-V6 VDD max 5.3 V")
    record("TPS62933F", "C_IN", "2 x 10 uF 50 V 1206 X5R (CL31A106KBHNNNE) + 100 nF 50 V at the VIN pin; 50 V above the "
           "SMBJ15A's 24.4 V clamp (D-068)", "s10.2.2.9, s11 layout; SMBJ15A V_C (C83846)")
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
    values["buck"] = {"rfbt": rfbt_name, "rfbb": "10k", "en_r1": n1, "en_r2": n2}


def ldo():
    record("TLV75533P", "C_IN / C_OUT", "1 uF 50 V X5R / 2.2 uF 16 V X5R (CL10A225KO8NNNC; >= 0.47 uF effective)",
           "SBVS320A s6.3, s8.1.1")
    drop = (5.0 - 3.3) * 0.115
    record("TLV75533P", "dissipation", f"{drop:.2f} W at 115 mA -> +{drop * 231.1:.0f} C (R_thJA 231 C/W)",
           "s6.4; load from docs/architecture.md")


def lse():
    cl, stray, c0, esr, f = 6.0, 2.5, 1.5, 80e3, 32768.0
    each = 2 * (cl - stray)
    gm_crit = 4 * esr * (2 * math.pi * f) ** 2 * ((c0 + cl) * 1e-12) ** 2
    record("LSE", "crystal", "NX2012SA-32.768KHZ-STD-MUB-3 (C_L 6 pF, ESR <= 80 kOhm) on MB1355's X2 land (D-037)",
           "NDK NX2012SA spec (C889705); ST's C_L 7 pF EXS00A-MU00389 is not stocked at JLCPCB")
    record("LSE", "load caps", f"2 x 6.8 pF C0G (computed {each:.1f} pF for C_L 6 pF, stray {stray} pF)",
           "AN2867 C_L formula (mcu-circuit-design s4); MB1355 uses 2 x 10 pF with its C_L 7 pF part")
    record("LSE", "drive", f"LSEDRV = 10 (firmware): g_m,crit {gm_crit * 1e6:.2f} uA/V vs 1.70 uA/V -> margin "
           f"{1.70e-6 / gm_crit:.1f}", "DS11929 Table 54; C0 1.5 pF is an ASSUMPTION (not in the NDK spec)")
    values["lse_cap"] = {"key": "6.8p_0402_50V_C0G", "source": "LSE load: AN2867, C_L 6 pF (D-037)"}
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
        record("Power path", f"V_GS at {vbat} V", f"-{vgs:.1f} V (AO4805 R_DS(on) <= 26 mOhm at -4.5 V; limit +/-20 V; "
               "BZT52C15 clamps transients)", "100k gate-source / 100k to GND through the switch (S1)")
    plateau = 2.3
    i_gate = (12.6 - plateau) / r_switch - plateau / r_pullup
    slew = i_gate / c_miller
    c_load = 220e-6 + 6 * 10e-6
    record("Power path", "soft start", f"47 nF + 1k gate-to-VBAT (Miller): I_G ~{i_gate * 1e3:.2f} mA -> ~{slew / 1e3:.1f} V/ms, "
           f"inrush ~{c_load * slew:.2f} A for ~{12.6 / slew * 1e3:.0f} ms",
           "S1: 0.69 A peak with the 3.34 W logic load (D-035), 7.2 ms 10-90 % rise (was 44.6 A on hot plug with the "
           "Phase 1 values)")
    record("Power path", "hot plug, switch off", f"1 uF gate-source cap: V_GS step = -12.6 x 47n/(47n+1u) = "
           f"{-12.6 * c_miller / (c_miller + c_gs):.2f} V (< |V_th,min| 1.0 V), FET stays off",
           "S1: VBAT stays at 0.002 V (was 10.5 V with the Phase 1 values)")
    record("Power path", "turn-off", f"tau = 100k x (1 uF + 47 nF) = {r_pullup * (c_gs + c_miller) * 1e3:.0f} ms; "
           "don't switch off while the motors are driven", "S1 regen cases: FET energy <= 7 mJ")
    record("Power path", "TVS", "SMBJ15A after the FETs: V_RWM 15 V > 13.5 V, V_C 24.4 V < 30 V (AO4805), 32 V (TPS62933)",
           "Littelfuse SMBJ p.2; must not sit before the reverse-polarity FETs")


def drive():
    record("DRV8711", "VM", "10 nF 100 V + 1 uF 100 V + 220 uF 35 V bulk (TI's C2 / C8 / C1 values, D-040); per bridge "
           "10 uF 50 V 1206 X5R + 100 nF 50 V at the half-bridges (50 V above the 24.4 V clamp, D-068)",
           "SLVSC40 Critical Components p.4; BOOST-DRV8711 SLVC575B BOM (D-040); power-pcb-layout s3.1 hot loop")
    record("DRV8711", "VCP / CP1-CP2", "1 uF 50 V X7R VCP-to-VM / 100 nF 100 V X7R (TI's C4 / C3 values, D-040; "
           ">= VM + 12 V = 25.5 V)", "SLVSC40 p.3-4; BOOST-DRV8711 SLVC575B BOM (D-040)")
    record("DRV8711", "V5 / VINT / BEMF", "100 nF / 1 uF / 1 nF C0G to GND", "SLVSC40 p.3-4")
    record("DRV8711", "pull-ups", "nFAULT, nSTALL 10k; SDATO (open-drain, shared MISO) 2.2k -> tau ~66 ns with 30 pF",
           "SLVSC40 p.3; SPI <= 4 MHz (p.8)")
    record("DRV8711", "SLEEPn", "10k pull-down: no internal pull, keeps the driver asleep while the MCU is in reset",
           "SLVSC40 p.3; AINx/BINx/RESET/SCS have internal pull-downs")
    record("DRV8711", "low-side clamps", "SS34 Schottky from GND to each phase node: freewheel at -0.36 V instead of the "
           "-0.73 V body diode", "S2; DRV8711 phase pins abs max -0.6 V (SLVSC40 Abs Max)")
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
    record("Status LED", "series R", "green 470 Ohm on PB0 (V_F 2.45 V at 2 mA -> ~1.8 mA)", "KT-0603G IF-VF curve p.5")
    leds, i_channel = 12, 12e-3
    i_chain = leds * 3 * i_channel
    record("RGB LEDs", "chain", f"{leds} x WS2812B-2020-V6 on +5V, 12 mA per colour, 36 mA per LED at full white -> "
           f"{i_chain * 1e3:.0f} mA for the chain; 100 nF per LED, 10 uF at the chain input",
           "WS2812B-2020-V6 p.1 (12 mA per channel), p.3 (36 mA colour mix), p.6 (C_n 100 nF); 10 uF ASSUMPTION")
    record("RGB LEDs", "data level", "LED V_IH = 0.55 VDD = 2.75 V at 5 V; MCU V_OH >= VDD - 0.4 = 2.9 V (0.15 V margin "
           "direct), so SN74AHCT1G125 on +5V: V_IH 2.0 V (0.9 V margin), 5 V output",
           "WS2812B-2020-V6 p.3; SCLS378L p.3; DS11929 Output voltage characteristics (VOH, 8 mA)")
    record("RGB LEDs", "data line", "10k pull-down at the buffer input (data low while PA7 floats in reset); "
           "33 Ohm source termination at the buffer output", "SCLS378L note 3 (inputs must not float); "
           "mcu-circuit-design s9")
    i_5v = i_chain + 0.115 + 0.020
    record("+5V budget", "load", f"RGB chain {i_chain * 1e3:.0f} mA + 3V3 LDO 115 mA + encoders 20 mA = "
           f"{i_5v * 1e3:.0f} mA; L201 peak {i_5v + 0.53 / 2:.2f} A at 12.6 V << I_sat 3.2 A, TPS62933F 3 A",
           "docs/architecture.md; L201 ripple row above")
    record("BOOT0", "entry", "10k pull-down, no button: test pad TP302 to +3V3 at reset, or nSWBOOT0 / nBOOT0 option "
           "bytes over SWD", "mcu-circuit-design s3; RM0434 option bytes")


def main():
    buck()
    ldo()
    lse()
    vbat_divider()
    power_path()
    drive()
    interfaces()
    values["vdda_ferrite"] = {"lcsc": "C80165"}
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
