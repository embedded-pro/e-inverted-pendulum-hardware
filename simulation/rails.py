#!/usr/bin/env python3
"""S4: 5V0 buck (TPS62933F) and 3V3 LDO (AMS1117-3.3, D-104), both by datasheet equations.

Model limits:
  - Buck: TI's only unencrypted buck model (TPS62933P, SLUM818) does not run in ngspice-42 (time step collapses at
    ~10 us even with Gear, rshunt and STEADY_STATE). The buck is covered by the datasheet design equations (SLUSEA4 /
    ZHCSO99D s10.2.2): ripple (Eq. 19-20) and the output dip on a load step (Eq. 21, "eight or more clock cycles" for
    the loop to catch up). Its loop transient response is a bench item.
  - LDO: the AMS1117 has no vendor SPICE model (Advanced Monolithic Systems publishes none), so S4 checks its
    datasheet limits: output 3.201-3.399 V over load, line and temperature (p.3); dropout <= 1.3 V at 0.8 A, lower at
    lower current (p.1, p.3); line regulation <= 10 mV, load regulation <= 25 mV (p.3); ripple rejection >= 60 dB at
    120 Hz only (p.3). Its rejection at 25 kHz and 1.2 MHz is not given: the 1.2 MHz ripple is bounded at 0 dB (the
    whole buck ripple reaches 3V3); the 25 kHz motor-bus ripple and the 2 kHz LED PWM steps are bench items.
The 5V0 input carries:
  - the buck switching ripple from the equations below;
  - the 25 kHz motor-bus ripple from S3, attenuated to an ASSUMED 50 mV p-p at 5V0;
  - the dip when the 18-LED RGB chain steps from off to full white (+648 mA, D-035, D-081), by Eq. 21 with
    K = ripple / 3 A (the device's rating, TI's definition; the smaller K gives the larger dip).
"""

import sys

import common
import kicad_values
from kicad_values import get

A = common.ASSUMPTIONS
FSW = 1.2e6
I_OUT_MAX = 3.0  # TPS62933F rating (SLUSEA4 s1), TI's K = ripple / I_OUT_MAX (s10.2.2.8)
LED_STEP_A = 18 * 3 * 0.012  # D-081: 18 LEDs x 3 colours x 12 mA (WS2812B-2020-V6 p.1)
V_FB = (0.784, 0.8, 0.816)  # TPS62933 s8.5
# AMS1117-3.3 (C6186), Advanced Monolithic Systems datasheet
LDO_VOUT = (3.201, 3.399)  # p.3, 0 <= I_OUT <= 0.8 A, 4.75 V <= V_IN <= 12 V, full temperature range
LDO_DROPOUT_MAX = 1.3  # p.3 at 0.8 A (Note 4); p.1: "decreasing at lower load currents"
LDO_LINE_REG, LDO_LOAD_REG = 0.010, 0.025  # p.3, full range
LDO_IQ_MAX = 0.011  # p.3
V3_LOAD = 0.115 + 0.010  # docs/architecture.md (3V3 load) + R205's minimum load (p.3 Note 5)
SUPPLY_LIMITS = {"U301 STM32WB55 VDD / VDDA": (1.71, 3.6),  # DS11929 Table 'General operating conditions'
                 "U701 MPU-6500 VDD / VDDIO": (1.71, 3.45),  # PS-MPU-6500A Table 3 (p.11)
                 "U803 M24SR64-Y VCC": (2.7, 5.5),  # DocID023790 p.1
                 "U702 ZD25WQ80C VCC": (1.65, 3.6)}  # ZD25WQ80C datasheet p.1
VDDRF_RIPPLE_MV = 5.0  # AN5165 VDDRF window 5-15 mV p-p (HW-PWR-005); the tightest end


def buck_out_caps():
    """The 22 uF output caps on the buck sheet (C2xx), fitted: 3 since D-068."""
    return sum(1 for ref, v in kicad_values.values().items()
               if ref.startswith("C2") and v["raw"].startswith("22uF") and not v["dnp"])


def buck_equations(vin):
    vout = 0.8 * (1 + get("R203") / get("R204"))
    inductance = get("L201")
    c_out = buck_out_caps() * A["mlcc_22u_25v_at_5v"]["value"]
    ripple_i = (vin - vout) / (FSW * inductance) * vout / vin
    ripple_v = ripple_i / (8 * FSW * c_out) + ripple_i * 0.0015
    r1, r2 = get("R201"), get("R202")
    start = (1.21 * (r1 + r2) - r1 * r2 * 0.7e-6) / r2
    stop = (1.17 * (r1 + r2) - r1 * r2 * 2.1e-6) / r2
    return {"vin_V": vin, "vout_V": vout, "inductor_ripple_pp_A": ripple_i, "output_ripple_pp_mV": ripple_v * 1e3,
            "soft_start_ms": get("C205") * 0.8 / 5.5e-6 * 1e3, "uvlo_start_V": start, "uvlo_stop_V": stop,
            "ccm_above_load_A": ripple_i / 2}


def buck_step_dip(vin, vout, ripple_i, c_out, step):
    """TPS62933 Eq. 21 solved for the output change on a load step (s10.2.2.8)."""
    duty, k = vout / vin, ripple_i / I_OUT_MAX
    return step / (FSW * c_out * k) * ((1 - duty) * (1 + k) + k * k / 12 * (2 - duty))


def main():
    buck = {f"vin_{v}V": buck_equations(v) for v in (12.6, 9.3)}
    ripple = max(b["output_ripple_pp_mV"] for b in buck.values())
    c_out = buck_out_caps() * A["mlcc_22u_25v_at_5v"]["value"]
    for b in buck.values():
        b["led_step_dip_mV"] = buck_step_dip(b["vin_V"], b["vout_V"], b["inductor_ripple_pp_A"], c_out, LED_STEP_A) * 1e3
    dip = max(b["led_step_dip_mV"] for b in buck.values()) / 1e3
    ratio = 1 + get("R203") / get("R204")
    v5_min = V_FB[0] * ratio
    v5_max = V_FB[2] * ratio
    headroom_static = v5_min - LDO_DROPOUT_MAX - LDO_VOUT[1]
    headroom_step = headroom_static - dip
    p_ldo = (v5_max - LDO_VOUT[0]) * V3_LOAD + v5_max * LDO_IQ_MAX
    ldo = {
        "v3_range_V": list(LDO_VOUT),
        "v5_min_V": v5_min, "v5_max_V": v5_max,
        "dropout_headroom_static_V": headroom_static,
        "dropout_headroom_led_step_V": headroom_step,
        "largest_5v0_dip_tolerated_mV": headroom_static * 1e3,
        "v3_ripple_1p2MHz_bound_pp_mV": ripple,
        "v3_ripple_25kHz_bound_pp_mV": 50.0,
        "dissipation_W": p_ldo,
        "dissipation_rise_C_at_80CW": p_ldo * 80,
        "v3_in_regulation_ms_after_5v0_starts": (LDO_VOUT[1] + LDO_DROPOUT_MAX) / buck["vin_12.6V"]["vout_V"]
        * buck["vin_12.6V"]["soft_start_ms"],
    }
    checks = {
        "v5_setpoint_within_2pct": abs(buck["vin_12.6V"]["vout_V"] - 5.0) < 0.1,
        "v5_switching_ripple_below_10mVpp": ripple < 10,
        "buck_uvlo_hysteresis_ge_0V5": buck["vin_12.6V"]["uvlo_start_V"] - buck["vin_12.6V"]["uvlo_stop_V"] >= 0.5,
        "v3_range_inside_every_3v3_part": all(lo <= LDO_VOUT[0] and LDO_VOUT[1] <= hi for lo, hi in SUPPLY_LIMITS.values()),
        "ldo_in_regulation_at_v5_min": headroom_static >= 0,
        "ldo_in_regulation_through_led_step": headroom_step >= 0,
        "v3_switching_ripple_below_5mVpp_at_0dB": ripple < VDDRF_RIPPLE_MV,
        "ldo_junction_rise_below_60C": p_ldo * 80 < 60,
    }
    common.save("s4_rails", {"buck_equations": buck, "ldo_equations": ldo, "checks": checks,
                              "bench_items": ["3V3 ripple at 25 kHz (motor bus) and at the LED PWM rate: AMS1117 "
                                              "rejection given only at 120 Hz, >= 60 dB (HW-PWR-005, 5 mV p-p)",
                                              "5V0 dip on the RGB off-to-white step (Eq. 21 estimate) and 3V3 staying "
                                              "in regulation through it",
                                              "AMS1117 stability with the tantalum C210 and the ceramic decoupling "
                                              "on +3V3 (datasheet p.4 covers tantalum only)"],
                              "assumptions": {"5v0_line_ripple": "25 kHz, 50 mV p-p (ASSUMPTION)",
                                              "led_step": f"+{LED_STEP_A * 1e3:.0f} mA, TPS62933 Eq. 21 with K = ripple / {I_OUT_MAX:.0f} A",
                                              "c_out": A["mlcc_22u_25v_at_5v"],
                                              "v3_supply_limits": {k: list(v) for k, v in SUPPLY_LIMITS.items()}}})
    for k, v in buck.items():
        print(k, {a: round(b, 4) for a, b in v.items()})
    print("ldo", {a: (round(b, 4) if isinstance(b, float) else b) for a, b in ldo.items()})
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    return checks


if __name__ == "__main__":
    sys.exit(0 if all(main().values()) else 1)
