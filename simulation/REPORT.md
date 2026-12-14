# Simulation report

Reproduce everything: `python3 simulation/run_all.py` (Python with numpy ≥ 2; `fetch_models.py`'s TI models are
no longer used since D-104). Per-step results are in `results/*.json` and plots in `plots/`.
Values are read from `hardware/e-inverted-pendulum/*.kicad_sch` (`simulation/common.py` through the kit's
`kicad_values.py`, D-105; this layout carries the design since D-067); the Phase 1 values are kept as explicit
comparison variants so the before/after numbers stay reproducible.
Last full run: 2026-12-11 (D-104: four HL3407A in the power path, the AMS1117-3.3 LDO, the BSS138 LED shifter): every
script passes except `bridge.py`, whose phase-pin checks fail without the SS34 clamps. That is D-080's open item (S2,
finding 6).

## Phase 2 summary

| Step | Question | Result | Change made |
|---|---|---|---|
| S1 | Power entry: inrush, hot plug, reverse battery, regeneration | **2 failures found and fixed** | R102 10k→100k, C101 220n→47n, new C102 1 µF gate-source |
| S2 | H-bridge switching, phase-node limits, FET losses | **2 abs-max violations found and fixed; open again since D-080** | SS34 clamps to GND D501–D504; SS34 to VBAT D505–D508 (2026-11-29, D-068); firmware IDRIVE 00. The owner dropped the clamps on 2026-12-07 (D-080): bench item |
| S3 | Motor bus ripple, battery sag, UVLO margins | pass | firmware undervoltage disarm |
| S4 | 5V0 / 3V3 rails | pass by datasheet equations (no runnable buck model; the AMS1117 has none, D-104) | — (bench items: buck load step, 3V3 ripple at 25 kHz, LDO stability) |
| S5 | VBAT ADC accuracy, encoder edges | pass with conditions | firmware per-board calibration; 10k pull-ups fitted (D-068): OC encoders ≤ ~68 lines |

Device models: `models/devices.lib` (ours, from datasheets; cross-checked: CSD88537ND R_DS(on) 12.5 mΩ at
10 V vs 12.5 typ; HL3407A 40.1 mΩ at −10 V vs 40 typ, 52.9 mΩ at −4.5 V vs 53 typ, D-104; the AO4805's model stays
for the record). Assumptions are listed in `common.py` (battery 60/150 mΩ, MLCC DC-bias derating, motor R/L, logic load
4.74 W with the 18 RGB LEDs at full white, D-035, D-081, D-104).

## S0: motor, voltage cap and current trip (`sizing.py`)

Re-run 2026-11-13 for the hardware the owner supplied (D-026, D-027): **MG310 1:20** gearmotors (7.4 V rated, Hall A/B
encoder) on a **WHEELTEC 102 mm U-bracket**, **65 mm wheels**, battery on the back (D-025). The earlier JGA25-370
gear sweep behind D-013/D-014 is superseded; it is in git history (commit 802eb5e).

**Scope.**
- **Model.** The firmware's planar pendulum model (`pendulum-dynamics.md`), plus:
  - rotor inertia reflected through the gearbox;
  - a voltage-driven brushed DC motor with coulomb gearbox friction;
  - **the firmware's average-voltage cap** (the MG310 is a 7.4 V motor on a 3S bus);
  - DRV8711 current clipping at I_trip;
  - a discrete 500 Hz LQR with a one-sample delay (REQ-RT-001, REQ-RT-004), designed for the capped range.
- **Ideal:** inductance (τ_e ≪ τ), backlash, wheel slip, sensor noise.
- **Sweep, 54 cases:** voltage cap 7.4 / 8.4 / 9.9 V × trip 1.0 / 1.5 / 2.0 A × gear efficiency 0.5 / 0.65 × VBAT
  12.6 / 11.1 / 9.9 V.

**Inputs and their sources.**
- The MG310 listing gives 1:20, 7.4 V, 0.4 kgf·cm at 400 rpm, 1.5 kgf·cm stall and ≤ 500 mA rated. Its stall current
  reads "≤ 2 mA"; the listed torques give 1.9 A at efficiency 0.6, so **2.0 A is an ASSUMPTION**.
- Derived constants:
  - no-load 545 rpm at the output (straight torque-speed line through the two listed points);
  - R = 7.4 V / 2.0 A = 3.70 Ω;
  - Ke = Kt = 6.09 mV·s/rad (I₀ 0.12 A ASSUMPTION);
  - gear efficiency 0.66 at stall and 0.71 at the rated point. 0.5 is used as the low corner.
- Rotor inertia 1.0e-6 kg·m², inductance 1 mH and 13 encoder pulses per motor revolution are **ASSUMPTIONS**; measure them at
  bring-up.
- Body parameters come from `mechanical/mass_budget.csv` (bracket, motors, battery on the back; pivot on the axle).

**Hand cross-checks.**
- Body: m = 0.384 kg, ℓ = 23.6 mm, J = 3.11e-04 kg·m² (the board's outline with the two arched ears, 12 mm shorter since
  D-101, the parts and the battery 12 mm lower; before D-101: 0.387 kg, 28.6 mm, 4.36e-04 kg·m², 83 ms; with the earlier
  layout's outline: 0.386 kg, 28.5 mm, 4.32e-04 kg·m²).
  τ = √((J + mℓ²)/(m·g·ℓ)) = √((3.11e-04 + 0.384·0.0236²) / (0.384·9.81·0.0236)) =
  77 ms. The script prints 77 ms.
- Cruise voltage at 1.0 m/s = Ke·G·v/r + R·I₀ = 0.00609·20·1.0/0.0325 + 3.70·0.12 = 4.19 V. The script prints 4.19 V.
- TORQUE at 2.0 A = 256·20·0.05·2.0/2.75 = 186 (ISGAIN 20). The script prints 186.

### Findings

1. **The trip must be 2.0 A.** At the 7.4 V and 8.4 V caps, 1.0 A and 1.5 A trips recover only 14.4–19.8° worst
   case, short of the 2 × 10° target; at 9.9 V, 1.5 A just passes (22.0°). **2.0 A recovers 26.8–28.2°** (21.8–23.0°
   before D-101 lowered the CoM).
2. **A 7.4 V cap is enough.** The cap barely changes recovery (28.2° at 7.4 V, 26.9° at 8.4 V, 26.8° at 9.9 V), and
   cruising at 1.0 m/s needs 4.2 V (57 % of the cap) and at 1.5 m/s 6.1 V. **The firmware limits the average motor
   voltage to 7.4 V** (duty ≤ 0.59 at 12.6 V): the motor stays at its rating, and stall current at the cap equals
   the trip.
3. **DRV8711 setting for Rsense = 50 mΩ:** I_trip 2.0 A → ISGAIN 20, TORQUE 186 (2.00 A). Rsense dissipates 0.2 W
   at the trip, within the 3 W 2512 part (TI's CRA2512 from BOOST-DRV8711, D-040).
4. **The 2.0 A trip equals the JST PH contact rating (2 A).** Peaks are short (recovery bursts). The motor's 0.5 A
   continuous rating is enforced by the firmware I²t model (D-014's approach, kept).
5. **PWM ripple** at 25 kHz, D 0.5, 12.6 V with L = 1 mH: 126 mA p-p, 6 % of the trip (REQ-DRIVE-007).
6. **Encoder:** 13 pulses per motor revolution × 20 = 260 per wheel revolution, **1040 counts** with ×4 decoding. At the
   7.4 V cap the channel rate is about 2.4 kHz, far below the input filter corner (S5).
7. **Fall time constant τ = 77 ms**, about 38 updates per τ at 500 Hz (83 ms before D-101).
8. **Static lean ≈ 21.5° toward the front** (18° before D-101). The bracket puts the axle 18.8 mm behind the plate,
   so the plate, the parts and even the back-mounted battery (7 mm ahead of the axle) sit in front of it. With the
   battery on the front the lean would be 32°. The pitch setpoint and the fall limit are measured from this lean.
9. **No index channel.** The MG310 encoder is A/B only, so REQ-ODOM-005 (index-based reset) can't be met with
   this motor (D-028).

### Firmware constraints from S0

- `Drv8711DriverConfiguration`: Rsense 0.05 Ω, I_trip 2.0 A → ISGAIN 20, TORQUE 186; continuous rating 0.5 A by I²t.
- Average motor voltage capped at 7.4 V (duty ≤ 7.4 / VBAT).
- Gear ratio 20; wheel radius 0.0325 m; 1040 counts per wheel revolution (13 PPR ASSUMED; count at bring-up).
- Pitch setpoint about 21.5° toward the front (`docs/firmware-interface.md`, Model); fall limit measured from it.
- Add reflected inertia to the plant model; J about the CoM (`docs/firmware-interface.md`, Model).

### Model limits

Not simulated: gearbox backlash, wheel slip, sensor noise and estimator lag, motor inductance, battery sag (S1/S3
cover that). The motor constants come from a seller listing with a typo in the stall current. **Measure the
purchased motor** (stall current at 7.4 V, no-load speed and current, L, spin-down inertia, encoder PPR) and rerun.

## S1: power entry (`power_entry.py`)

**Scope.** Battery = EMF + R_int (60 / 150 mΩ) + 150 nH leads → fuse (35 mΩ) → back-to-back switch, two HL3407A in
parallel per side (Q101 / Q105, Q104 / Q106, D-104; the AO4805 pair until then) with its gate network → VBAT bulk (220 µF
electrolytic with ESR/ESL, MLCCs derated for DC bias) → SMBJ15A; the buck is a 4.74 W constant-power load above its
9.1 V UVLO (18 RGB LEDs at full white, D-081, D-104); motors are R + L + back-EMF behind body diodes.

### Findings

1. **Hot plug with the switch ON gave a 44.6 A inrush spike** (Phase 1 values), above the AO4805's 40 A
   pulsed rating. The Miller soft-start only works when the gate starts at the source potential; on hot
   plug the FET1 body diode lifts the source to 12.6 V while C101 holds the gate at the still-empty VBAT.
2. **Hot plug with the switch OFF turned the FET on anyway**: VBAT jumped to 10.5 V (43 A peak), briefly
   powering the logic. Same coupling path.
3. **Fix (now in the schematic):** R102 10k → 100k, C101 220 nF → 47 nF, new C102 1 µF gate-source. On hot
   plug the capacitive divider holds V_GS at −0.545 V (hand: −12.6 × 47n/1047n = −0.57 V), below |V_th,min|.

Since D-104 both columns run with the four HL3407A (the Phase 1 column keeps the Phase 1 gate values: R102 10k,
C101 220 nF, no C102); the findings above quote the AO4805 runs.

| Case | Phase 1 values | Current schematic |
|---|---|---|
| Switch-on inrush (new / aged pack) | 1.58 / 1.55 A | **0.86 / 0.86 A** |
| Switch-on 10–90 % rise | 2.2 ms | 6.8 ms (hand: 0.08 mA / 47 nF ≈ 1.7 V/ms → ~7 ms) |
| Switch closed → VBAT at 90 % (12.6 V new / 12.6 V aged / 9.8 V aged) | 2.6 / 2.6 / 2.8 ms | 22.9 / 22.9 / 27.8 ms: SW101's press time (D-100) |
| Hot plug, switch on: peak current | **47.7 A** | **0.86 A** |
| Hot plug, switch off: VBAT peak | **10.7 V** | **0.002 V** |
| On-state V_GS at 12.6 V | −11.4 V | −5.5 V (R_DS(on) ≈ 23 mΩ per side, two in parallel) |
| Reverse battery (switch on / off): load current, V_GS | 0, ≤ 0.52 V | 0, ≈ 0 V |
| Switch-off with both MG310s stalled at full voltage (3.4 A each, no trip: pessimistic) | VBAT 12.80 V | VBAT 12.80 V; 14.0 mJ in the load-side pair (7 mJ per FET) |
| Switch-off while pushed at 20 V back-EMF (above no-load speed) | VBAT 17.79 V | VBAT 17.79 V (TVS onset); 33.9 mJ in the pair (17 mJ per FET) |

Hand cross-check for the pushed case: 2 × (20 − 12.6 − 1.6) / 3.7 ≈ 3.1 A into the battery; simulated peak 2.6 A.
Regeneration needs the wheels above the motors' no-load speed (MG310: 545 rpm × 12.6 / 7.4 = 928 rpm, ≈ 3.2 m/s on
65 mm wheels), far outside the 1.5 m/s design limit, and even then the TVS keeps VBAT < 24 V. The FET energy
(17 mJ per FET) is spread over the ~100 ms soft turn-off, about 0.17 W per FET on average, inside the HL3407A's 1.2 W
(C28646269 p.1). The HL3407A datasheet gives no transient thermal curve, so that is a bench check (thermocouple on
Q104 / Q106 during a pushed switch-off).
Re-run 2026-11-13 with the MG310 (D-027), 2026-11-14 with the 3.34 W logic load of the RGB LEDs (D-035), and
2026-12-07 with 4.61 W for 18 LEDs (D-081), and 2026-12-11 with the four HL3407A and 4.74 W (D-104): the larger buck
load during the ramp raises the switch-on peak from 0.54 to 0.69 to 0.81 to 0.86 A, still far below the 4 A fuse.
With two HL3407A only (D-104's first pick, 2 × 46 mΩ in series) S1 passed as well; S3 did not (below).

**Constraint:** turn-off is now slow (τ = 100k × 1.05 µF ≈ 105 ms); don't switch off while the motors are driven.

**Since D-100** the ideal switch S1 stands for SW101 (the push button), Q102 (the MCU's hold) and the NFC path, which all pull SW_ON to GND. The `switch_on_low` case (9.8 V, the worst-case start of HW-PWR-001, aged pack) gives the press time: VBAT at 90 % 27.8 ms after the press (34.4 ms with the AO4805); with the buck's soft start (the AMS1117 tracks it, D-104), the reset and 5 ms of firmware (**ASSUMPTION**) the MCU sets PWR_HOLD ≈ 40 ms after the press (`docs/design-calcs.md`).

## S2: H-bridge switching (`bridge.py`)

**Scope.** One full bridge at transistor level (4 × CSD88537ND VDMOS), slow decay at 25 kHz centre-aligned,
850 ns dead time, DRV8711 gate drive as 10 V through R = 10 V / mean(IDRIVE source, sink); hot-loop
inductance 5 / 15 nH; MG310 (3.7 Ω, 1 mH, D-027) stalled at duty 0.5 and at the 7.4 V cap (duty 0.59), and running
at duty 0.59 with 5 V back-EMF.
Hand cross-checks: ripple at D 0.5 = V·T/(4L) = 126 mA (sim 124 mA); stall current at D 0.5 ≈ 1.70 A
(sim 1.52 A, dead time and FET resistance included).

### Findings

1. **The DRV8711 phase-pin absolute minimum (−0.6 V, SLVSC40 Abs Max) was violated for ~3 µs every PWM
   period**: during each dead time the motor current freewheels through the low-side body diode, holding
   the phase node at −0.73 V.
2. **Fix (now in the schematic):** SS34 Schottky (D501–D504, JLC basic C8678) from GND to each phase node.
   The freewheel plateau becomes **−0.36 V**; what remains is a 3 ns ringing spike to −0.67 V with a 5 nH
   hot loop (12 ns to −1.07 V at 15 nH) → **layout target: hot loop ≤ 5 nH** (Phase 3).
3. **Gate drive strength:** IDRIVE 00 (50/100 mA, the default) keeps switch-node overshoot ≤ 0.2 V; IDRIVE 11
   (200/400 mA) rings to +2.7…+5.5 V and puts 21.8 V on the low-side FET. **Firmware: keep IDRIVE at 00.**
4. **Losses are negligible:** Tj ≈ 44 °C at 40 °C ambient at the 2 A MG310 stall; no shoot-through in any
   case. The 60 V FETs are heavily oversized, which is fine. The SS34 clamps hold the plateau at −0.39 V at 1.8 A.
5. **Regeneration (2026-11-29, review #1, D-068): the phase-pin maximum (VM + 0.6 V, SLVSC40H §6.1) was exceeded.**
   With duty 0.2 against the full-speed back-EMF (6.96 V = 7.4 V − I_nl·R, S0), the current flows into the phase
   (−1.04 A) and the high-side body diode holds it **0.73 V above VM for ~3 µs every period**, at both loop corners.
   **Fix (now in the schematic):** SS34 D505–D508 from each phase node to VBAT: **0.36 V above VM**, never above
   VM + 0.6 V. A full-speed reversal (duty 0.59 against −6.96 V; no chopping here, so 3.64 A, above the 2.0 A trip
   that limits it on the board) keeps the phase below VM and shows ns spikes to −1.06 V (5 nH) / −2.12 V (15 nH) on the
   low side: a bench check with the trip active.

6. **Without the clamps (2026-12-07, D-080): the violations of findings 1 and 5 are back.** The owner dropped D501–D508,
   as on TI's board; `bridge.py` reads them from the schematic and runs the clamped circuit as the comparison.

   | Case (IDRIVE 00) | No clamps | SS34 to GND and VBAT (D-068) | SLVSC40H §6.1 |
   |---|---|---|---|
   | Dead-time plateau, stall D 0.5 / 0.59 | −0.74 / −0.75 V, 3.0 µs per period | −0.38 / −0.39 V | ≥ −0.6 V |
   | Edge spike, stall D 0.5, 5 / 15 nH | −1.07 / −1.63 V | −0.74 / −1.32 V | ≥ −0.6 V |
   | Regeneration, duty 0.2 against 6.96 V | VM + 0.73 V for 3.0 µs per period | VM + 0.36 V | ≤ VM + 0.6 V |
   | Full-speed reversal, 5 / 15 nH | −1.29 / −2.35 V | −1.08 / −2.12 V | ≥ −0.6 V |
   | FET Tj, stall D 0.59 | 45 °C | 44 °C | < 100 °C |

   Three checks fail (`phase_node_plateau_above_minus_0V6_recommended`, `phase_node_spike_below_20ns_at_5nH_recommended`,
   `phase_node_peak_below_VM_plus_0V6_regen_reversal`); shoot-through, V_DS, Tj and ripple still pass. **Open item:**
   scope the phase pins on the bench (stall, regeneration, reversal, a TIM1 break into Z/Z fast decay) before the
   design freezes; the fallback is D-022 / D-068's SS34 pair per phase.

## S3: motor bus (`bus.py`)

**Scope.** Both bridges reduced to their bus current (I_motor × square(duty), in phase on one timer),
battery 60 / 150 mΩ, fuse 35 mΩ + the switch, two HL3407A in parallel per side (~23 mΩ per side at −6.3 V, D-104),
the VBAT capacitor set, 4.74 W logic load (D-081, D-104).

| Case | Result | Limit |
|---|---|---|
| Electrolytic C507 ripple, both motors at the 2.0 A trip, D 0.5 (recovery burst) | 0.894 A rms | 0.57 A (600 mA × 0.95 at 25 kHz): **exceeded during bursts only** |
| C507 ripple at the continuous current (0.5 A each, D 0.5) | **0.223 A rms** | 0.57 A |
| VBAT ripple p-p (2.0 A / 0.5 A) | 333 / 83 mV | — |
| Sag, aged pack at 9.9 V OCV, 4.0 A step | 8.85 V (hand 8.89 V) | logic UVLO stop 8.47 V + 0.3 V |
| Sag, aged pack at 9.0 V OCV, 4.0 A step | 8.08 V (hand 7.98 V) | below 8.47 V: logic cuts off (intended); DRV8711 above its 8.0 V minimum in the simulation, 20 mV below it by hand: the firmware disarms at 9.5 V first |

**D-104, two FETs or four.** With one HL3407A per side (2 × 46 mΩ in series) the 4 A step sagged the aged pack to
8.64 V at 9.9 V OCV (0.17 V above the logic cut-off, under the 0.3 V margin) and to 7.89 V at 9.0 V OCV (below the
DRV8711's 8.0 V), and each FET took ~1.5 W at the 4.2 A peak (P_D 1.2 W). Two in parallel per side bring back the
AO4805's margins (8.88 / 8.10 V with it): the owner chose four (2026-12-11).

**Constraints for firmware:** enforce the continuous current with the I²t model (the bulk capacitor is sized
for it, not for sustained 2 A at D 0.5: electrolytic ripple heating is a thermal, time-averaged limit); raise an undervoltage fault and disarm below ~9.5 V under load so
the hardware cut-off at 8.47 V is never reached while balancing.

## S4: logic rails (`rails.py`)

**Model limits, stated first.** TI's only unencrypted buck model (TPS62933P, SLUM818) does not run in
ngspice-42: the time step collapses after ~10 µs whatever the integration method, shunt resistance or
STEADY_STATE setting. The board's TPS62933F has no unencrypted model at all. So the **buck is covered by the
datasheet design equations** (SLUSEA4 / ZHCSO99D s10.2.2), and its load-step and loop behaviour is a **bench item**.
**Since D-104 the LDO is an AMS1117-3.3**, which has no vendor model; S4 checks it against its datasheet limits instead
of TI's TLV75533P model (the run before D-104 is in git history). The 5V0 dip on the RGB chain's off-to-white step
(+648 mA for 18 LEDs, D-081) now comes from TPS62933 Eq. 21 (the cap carries the load for the "eight or more clock
cycles" the loop needs), with K = ripple / 3 A: 56 mV. The earlier 1.01 V was a 150 mV buzzer-step assumption scaled
linearly, which the AMS1117's 1.3 V dropout could not take; Eq. 21 is a design estimate, so the step stays a bench item.

| Item | Result | Target |
|---|---|---|
| 5V0 set point (R203/R204) | 4.985 V, 68k / 13k (52.3k / 10k gave 4.984 V before D-102; 4.88–5.08 V over V_FB tolerance) | ±2 % |
| Inductor ripple at 12.6 / 9.3 V | 0.53 / 0.41 A p-p (CCM above 0.27 A) | ≥ 10 % of 3 A (slope compensation) |
| 5V0 switching ripple (3 × 22 µF derated to 13 µF each, C211 since D-068) | 2.2 mV p-p | < 10 mV |
| 5V0 dip on the RGB off-to-white step (Eq. 21, 12.6 / 9.3 V) | 56 / 54 mV | — |
| Soft start (C205 47 nF) | 6.8 ms | ≥ 1 ms |
| UVLO start / stop (R201/R202) | 9.11 / 8.47 V | hysteresis ≥ 0.5 V |
| 3V3 range (AMS1117-3.3 p.3: load, line, temperature) | 3.201–3.399 V | inside every 3V3 part: U701 MPU-6500 ≤ 3.45 V the tightest (Table 3) |
| LDO headroom at +5V min (4.885 V) − dropout 1.3 V − 3.399 V | 186 mV; 130 mV through the LED step | ≥ 0 |
| 3V3 ripple, 1.2 MHz, bounded at 0 dB rejection | ≤ 2.2 mV p-p | < 5 mV (AN5165 VDDRF window 5–15 mV, HW-PWR-005) |
| 3V3 ripple, 25 kHz (50 mV p-p assumed on 5V0) | not given: the AMS1117's rejection is specified at 120 Hz only (≥ 60 dB) | < 5 mV: **bench** |
| AMS1117 dissipation, 125 mA + 11 mA I_Q at 5.08 V in | 0.29 W → +23 °C (80 °C/W, Table 1) | < +60 °C |
| 3V3 start-up | tracks 5V0 − dropout; in regulation 6.4 ms into the 6.8 ms soft start | — |

**Bench items:** 5V0 response to the RGB-chain step (off to full white) and to motor-bus transients (Eq. 21's 56 mV
against the 186 mV the AMS1117 tolerates); the LED chain's PWM repeats that step at about 2 kHz, so it is ripple on 3V3
as well (review 2026-12-07 #10); **3V3 ripple at 25 kHz and at the LED PWM rate** (HW-PWR-005: < 5 mV at VDDRF; the
AMS1117 gives no rejection figure above 120 Hz); **AMS1117 stability** with the 10 µF tantalum C210 and the ceramic
decoupling on +3V3 (its datasheet covers tantalum only); 5V0 ripple with the real inductor and layout; radio
sensitivity with the STM32WB SMPS on and off (rf-layout s5). If 3V3 ripple misses 5 mV, the fallback is the
TLV75533P (C404027, extended part, SOT-23-5): a schematic and footprint change.

## S5: VBAT ADC and encoder edges (`analog.py`)

| Item | Result | Target |
|---|---|---|
| ADC charge-sharing error, VBAT sampled at 100 Hz / 1 kHz | −0.19 / −0.46 LSB | < 0.5 LSB |
| VBAT error, 3σ per cell, raw (1 % resistors, VDDA ±3 % from the AMS1117, D-104; TUE 5 LSB) | 184 mV | 50 mV |
| … ratiometric with VREFINT | 75 mV | 50 mV |
| … with per-board calibration (one point at room temperature) | **38 mV** | 50 mV |
| Encoder push-pull at S0's rate × 2 (4.7 kHz, HW-SNS-004): worst edge skew | 216 ns = 0.4 % of a quarter period | < 25 % |
| Encoder open collector with the 10k pull-ups (fitted, D-068) at 4.7 kHz | 5.05 µs = 9.6 % | < 25 % |
| … at 500 / 1000 lines (the superseded JGA25-370 encoders, information only) | 107 % / no crossing | — |

Hand cross-checks: charge sharing 2.68 V × 9.7 pF / 100 nF = 0.26 mV ≈ 0.32 LSB per isolated sample; open-collector
rise τ = 10k × 1.1 nF ≈ 11 µs → 1.5–1.87 V crossing at 3.9–5.1 µs (sim 3.98–5.23 µs).

**Constraints:** sample VBAT at ≤ 100 Hz; calibrate the VBAT channel per board at bring-up (store in flash);
with the 10k pull-ups an open-collector encoder works up to ~68 lines at full speed (the MG310 has 13); a finer
open-collector encoder needs a 2.2k or 1k pull-up (D-016 default is push-pull).

## S6: U301's SMPS input loop (`smps_loop.py`)

The owner moved U301's SMPS parts to the back (D-090); C318 (100 nF on VDDSMPS) came back to ST's land on top
(D-093); then the whole cluster came back to ST's lands with ST's copper and ground vias (D-096), and those two vias went
from ST's 0.3 / 0.2 mm to 0.25 / 0.15 mm at the same centres (D-097). The loop runs pin 44 →
C318 → ground → L2 → pin 42 (VSSSMPS). The script sums each loop's partial inductances the same way for every case,
each closed through pin 42's own via:

| Loop | Sum | Pieces |
|---|---|---|
| ST's MB1355, C24 on top | 3.17 nH | 3.0 mm of 0.25 mm track 1.63, ESL 0.40, ground via 0.29 + stub 0.13, pin 42's via 0.29 + track 0.42 nH |
| **ST's lands, ST's vias at 0.25 / 0.15 (D-097, the board)** | **2.34 nH** | ST's track 1.24 (L1-to-L2 0.24 mm, ST's 0.46), ESL 0.40, ST's ground via 0.13 + 0.26 mm to it 0.10, pin 42's ST via 0.13 + track 0.33 nH |
| ST's lands and vias at ST's 0.3 / 0.2 (D-096, the record) | 2.32 nH | as above, each via 0.12 nH |
| C318 on ST's land, our vias (D-093, the record) | 2.35 nH | ST's track 1.24 (L1-to-L2 0.24 mm, ST's 0.46), ESL 0.40, ground via 0.12 + 0.48 mm to it 0.15, pin 42's via 0.13 + stub 0.31 nH |
| C318 on the back (D-090, the record) | 4.51 nH | the two vias 1.38 + 1.12, stubs 1.17, ESL 0.40, pin 42's via 0.13 + stub 0.31 nH |

AN5165 Rev 11 §5.3.2 asks for ≤ 2.0 nH. The sum ignores mutual inductance and puts ST's own layout above the limit, so
it overestimates. The finding is the ratio: **our loop is 0.74 × ST's** (D-096's 0.73 ×, D-093's 0.74 ×); the back position was 1.42 × (D-090 quoted
1.83 × against ST's loop without its pin-42 return). The capacitor's ESL (0.4 nH) is an **ASSUMPTION**, the same on
every case.

## Changes made to the schematic in Phase 2

| Ref | Phase 1 | Now | Why |
|---|---|---|---|
| R102 | 10 k | 100 k | Miller current 0.08 mA → 1.7 V/ms soft start (S1) |
| C101 | 220 nF | 47 nF | same; smaller coupling on hot plug (S1) |
| C102 (new) | — | 1 µF X5R 50 V, gate–source | holds V_GS at −0.55 V on hot plug: FET stays off, no 44 A spike (S1) |
| D501–D504 (new; removed 2026-12-07, D-080) | — | SS34 (C8678), GND → each phase node | freewheel at −0.36 V instead of −0.73 V; DRV8711 phase pins ≥ −0.6 V (S2) |
| D505–D508 (new, 2026-11-29; removed 2026-12-07, D-080) | — | SS34 (C8678), each phase node → VBAT | regenerating: 0.36 V above VM instead of 0.73 V; phase pins ≤ VM + 0.6 V (S2, D-068) |
| C201, C202, C502, C505 (2026-11-29) | 10 µF 25 V 0805 | 10 µF 50 V 1206 X5R | 50 V above the 24.4 V clamp; the −50 % DC-bias ASSUMPTION is now at 25 % of the rating (D-068) |
| C211 (new, 2026-11-29) | — | 22 µF 25 V 0805 on +5V | third buck output cap for the RGB off-step (S4 ripple 2.9 → 2.2 mV; D-068) |
| R603 / R605 / R607 / R609 (2026-11-29) | 2.2k DNP | 10k fitted | defined encoder inputs with the cable unplugged (S5, D-068) |
| Q101 → Q101 / Q104 / Q105 / Q106 (2026-12-11) | AO4805 (dual, SOIC-8, hand-soldered since D-103) | 4 × HL3407A (SOT-23), two in parallel per side | JLCPCB preferred part, no loading fee; four keep S3's sag margins (D-104) |
| U202, C210, R205 (2026-12-11) | TLV75533P + 2.2 µF X5R | AMS1117-3.3 (SOT-223) + 10 µF tantalum + 330 Ω minimum load | JLCPCB basic parts; datasheet stability and minimum load (S4, D-104) |
| U804, C801 → Q801, R812 (2026-12-11) | SN74AHCT1G125 + 100 nF | BSS138 + 2.2k pull-up to +5V | JLCPCB preferred part; R803 10k keeps the data low in reset (D-104) |

References shifted on sheet 1: the ADC charge bucket is now C103. All checks (ERC, netlist, library, stock)
were rerun after the change.

## Constraints for firmware (collected)

- DRV8711: IDRIVEP/IDRIVEN = 00 (S2); TBLANK ≥ 1.2 µs; trip 2.0 A (ISGAIN 20, TORQUE 186) with an I²t model for the 0.5 A continuous rating (S0, S3).
- Average motor voltage capped at 7.4 V; gear 20; wheel r 0.0325 m; 1040 counts per wheel revolution; no index (S0).
- Undervoltage fault and disarm below ~9.5 V under load; never rely on the 8.47 V hardware cut-off (S3).
- VBAT sampled at ≤ 100 Hz, ratio 0.2126, per-board calibration stored in flash (S5).
- Power switch: turn-off takes ~100 ms; stop the motors before switching off (S1).
- RGB LEDs (D-104): drive PB9 as the TIM17 output (idle low) before the first frame; T0H ≥ 250 ns, since the BSS138
  shifter's pull-up delays each rising edge by ≤ 30 ns (`docs/design-calcs.md`).

## Limits of the models

- Battery, lead inductance, MLCC derating, motor R/L and rotor inertia are assumptions (`common.py`, S0); measure them.
- Bridge gate drive is a resistive approximation of the DRV8711's current-source drive; hot-loop inductance is
  a corner (5 / 15 nH), not extracted from a layout. Re-run S2 with extracted parasitics after Phase 3.
- No DRV8711 current chopping in S2 (stall at the 7.4 V cap reaches the 2.0 A trip, not above it); chopping is a bench check.
- Buck dynamics not simulated (see S4); its LED-step dip is TI's Eq. 21 estimate. The AMS1117 has no model: S4 checks
  its datasheet limits, and its rejection above 120 Hz and its stability with the board's ceramics are bench items.
- Encoder cable is lumped (1 m); no EMI or ESD simulation.
