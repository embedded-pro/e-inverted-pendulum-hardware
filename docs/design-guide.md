# e-inverted-pendulum: design guide (the reviewer's rubric)

The rules the `board-reviewer` agent checks, per area, with their sources. Each section cites the skill that holds the
generic rules (`.claude/skills/`) and adds this board's checks.

- **Precedence.** `docs/requirements.md` is the contract and wins over this guide. `docs/decisions.md` is the intent.
  A decision that departs from a rule and gives the reason is an **accepted deviation**, not a defect.
- **Values** live in their source; this guide links to it. Part values: the schematic and `docs/design-calcs.md`.
  Rails, currents, net classes: `docs/power-map.md`. Results: `simulation/REPORT.md` (S0–S5). Board-wide layout rules
  and the three vendor copies: AGENTS.md *Domain*.
- **Sources.** Keys in brackets: §17. *(derived)*: arithmetic on sourced inputs. **ASSUMPTION** and *rule of thumb*:
  §16.

**Design parameters** and where their values are:

- $V_{bat}$, battery range: D-003. $V_{abs}$, highest input to survive: HW-PWR-001.
- $V_C$, input TVS clamp at its rated pulse current: `docs/design-calcs.md`.
- $V_{bus,min}$, lowest bus voltage every load accepts: HW-PWR-002.
- $I_{trip}$, $I_{cont}$, per-motor peak limit and continuous rating: D-027. $I_{bus,pk}$, peak battery current:
  `docs/power-map.md`.
- $f_{PWM}$, bridge PWM: HW-DRV-007. $f_{sw}$, logic buck: D-018. $f_{enc}$, maximum encoder channel frequency: S0.

## 1. System overview & requirements traceability

Blocks, rails and interfaces: `docs/architecture.md`.

### 1.1 Traceability

- Every `HW-*` row traces to a firmware `REQ-*`, file and line, skill section or D-row (`trace.py`).
- R rows: closed by the review. S rows: a passing REPORT step. B rows: open until bring-up.
- `scripts/check_pinmap.py` passes: pins bonded, alternate functions present, one signal per pin, unique EXTI line
  numbers (line *n* serves pin *n* of every port [RM0434]).
- Each firmware constraint from the hardware is in `docs/firmware-interface.md`.

### 1.2 Phase gates

Gates, commands and criteria: `docs/plan.md`. Sections per gate: Phase 0 (requirements, sizing, mechanics) §1,
§6.1, §11; Phase 1 (schematic) §2–§10, §14.1; Phase 2 (simulation) §2, §3, §6, §7; Phase 3 (layout) §5, §6, §8, §9,
§11–§14; Phase 4 (fab, bring-up) §14.2, §14.3.

## 2. Battery input: switch, reverse polarity, inrush, surge

Generic rules: [power-circuit-design §2–§5].

### 2.1 Order of parts

- Connector → fuse → reverse-polarity FETs → switch FETs → TVS + bulk → loads. Dividers after the switch.

### 2.2 Reverse polarity and the power switch

- Back-to-back P-FETs conduct both ways when on, so regenerated energy returns to the pack (D-011, D-104).
- $V_{GS}$ reaches the $R_{DS(on)}$ point at $V_{bat,min}$ and stays inside its absolute maximum at $V_{abs}$; Zener
  clamp (`docs/design-calcs.md`).
- The button switches gate current only (D-100). Off-state drain ≤ HW-PWR-007.

### 2.3 Soft start and hot plug

- Inrush inside the FET pulse rating, SOA and fuse $I^2t$. Hot plug, switch on and off: the FET stays off (D-021, S1).
- Turn-off under motor load: FET energy sized (S1); the firmware stops the motors first (`docs/firmware-interface.md`).

### 2.4 Surge clamp

- $V_{RWM} ≥ V_{abs}$. Every bus part survives $V_C$ (HW-PWR-004), read from the part's table [LF-SMBJ].
- TVS energy during regeneration with the input path open (§6.7).

### 2.5 Fusing

- Derating, time-current curve, breaking capacity ≥ $V_{bat,max}/(R_{int}+R_{leads})$, voltage ≥ $V_{abs}$.
  $R_{int}$ is an **ASSUMPTION** (`simulation/common.py`).

### 2.6 Under-voltage and battery monitoring

- No BMS (D-003): hardware UVLO by the buck EN divider (D-019, [SLUSEA4] §9.3.6); firmware disarm above it.
- Sag at the oldest, coldest pack ≥ $V_{bus,min}$ (HW-PWR-002, S3).
- VBAT divider [analog-circuit-design §6, §9]: below the ADC reference; source impedance < $R_{AIN,max}$ (DS11929
  Table 73); charge bucket ≥ 20 × the sampling capacitance [SBAS788A]; settling; error budget; per-board calibration for
  HW-PWR-006 (S5).

## 3. Logic rails: buck + LDO

Generic rules: [power-circuit-design §6]; layout: [power-pcb-layout §3.1, §3.3] and the regulator datasheet.

- Buck VIN recommended maximum ≥ $V_{abs}$; absolute maximum ≥ $V_C$.
- Forced PWM near the radio (D-018). Clocks below 83.5 MHz have harmonics in 2400–2483.5 MHz *(derived)*
  [rf-layout §6]: layout sets the spur level.
- 3V3 ripple at VDDRF inside [AN5165] (HW-PWR-005, S4).
- Effective capacitance at DC bias ≥ the datasheet minimum.
- No runnable buck or LDO model: datasheet equations; the load step and LDO stability are bench items (D-023, S4).
- 5 V rises before 3V3: nothing on 5 V back-powers MCU pins [AN4899] (§7.3).
- Power budget per rail from datasheet maxima (`docs/architecture.md`). Off-board branches are current-limited.

## 4. MCU support

Generic rules: [mcu-circuit-design §2–§6, §11].

### 4.1 Supplies and decoupling

- Decoupling and SMPS parts per DS11929 (Fig. 16, Table 6) and ST's copy (D-037, D-083, D-096). VDDSMPS capacitor ESL
  < 2.0 nH [AN5165]. VDDA filtered [AN4488].
- Each capacitor at its pin with its own via [power-pcb-layout §3.9]. Radio-supply capacitors share no ground via
  [SWRA640].

### 4.2 Clocks

- HSE only (D-082): $C_L$ with the stray convention stated; margin $g_m/g_{m,crit}$ > 5; drive level [AN2867].
- ±50 ppm RF clock, ±500 ppm sleep clock (HW-RF-002) [rf-layout §6]. Crystal from ST's list, $C_L$ centred on the trim
  (DS11929 Table 52, D-017). HSETUNE median of a sample in OTP, counter better than 0.1 ppm [AN5042].
- Crystal at the pins, no vias on the clock traces, away from the SMPS and RF, no GPIO near [AN5165].

### 4.3 Reset, boot and debug

- NRST: 100 nF only. BOOT0: 10 kΩ pull-down [AN4488].
- STDC14 per [UM2448] (D-009), the maker's land pattern (D-068). Pin-sharing costs: `docs/firmware-interface.md`.

### 4.4 Pins and the safe state

- Unused pins in analog mode. Off-board pins: series R or RC, a clamp, injection inside [AN4899] (§7).
- Outputs float until the firmware sets them. Each actuator control has a safe level from a pull:

  | Signal | Safe level at reset and brown-out | Source |
  |---|---|---|
  | Bridge inputs | low: outputs off | DRV8711 internal pull-downs [SLVSC40]; HW-DRV-005 |
  | Driver SLEEPn | asleep: external pull-down | HW-DRV-005 |
  | Each SPI chip select | deselected | §10.2 |
  | LED data | low | D-035, D-104 |
  | Driver nFAULT | reaches TIM1_BKIN in hardware | HW-DRV-003, D-108 |

- WS2812-class LEDs: data $V_{IH}$ scales with the LED supply, so 3.3 V data needs a level shifter (D-035, D-104).
  Check T0H against the shifter's rising-edge delay (≈ R × C). Supply sized for all LEDs at full white.

## 5. 2.4 GHz RF

The RF corner is a copy of ST's MB1355 (D-037, `docs/rf.md`): check it against ST's files and the decided exceptions
in AGENTS.md *Domain*. Generic rules: [rf-layout §2–§5, §12].

### 5.1 Match and filter

- MLPF fitted the right way round; RF-pin-to-IPD trace copied (DS12804 Fig. 13); ≥ 2 ground vias per shunt part
  [AN5165]; C0G parts.

### 5.2 The 50 Ω line

- Width for this stack-up (`scripts/gcpw.py`), confirmed with the fab's calculator [JLC-IMP] (D-094).
- No vias, stubs or test points on the line; only ground under it on L2; via fence at 1.0–1.3 mm [AN928.2][AN5165].

### 5.3 Antenna

- ST's printed antenna on our tab (D-076): measure S11. Keep-out on all layers (`docs/rf.md`).
- No metal within about 5 mm: an **ASSUMPTION** (4–5 mm published for chip and module antennas [AN91445][AN6305]).
- Bumpers keep the antenna edge from first contact (HW-MEC-004). Non-metallic hardware near the antenna and NFC coil.
- Pi network tuned in the final assembly [AN1088]; SWR ≤ 2 across 2400–2483.5 MHz [NWP-017].

### 5.4 Coexistence with switchers and motors

- SMPS loop at the pins, orthogonal to the RF line [AN5165] (`simulation/smps_loop.py`).
- Switchers and motor leads far from the antenna (D-078). No signal on U301 pins 18–34 (D-087). No GPIO under the RF
  line, antenna or crystal [AN928.2].
- Brushed-motor suppression footprints at the motor connector (*rule of thumb*).
- Not certified (D-007). For certification: a pre-compliance scan, as the 2nd and 3rd harmonics fall in restricted
  bands [CFR-15.205].

## 6. H-bridge gate drive & current sense

The power stage is a copy of TI's BOOST-DRV8711 (D-040, `docs/drive.md`); decided exceptions in AGENTS.md *Domain*.
Generic rules: [power-circuit-design §7–§11].

### 6.1 Topology and decay

- Slow decay; ripple $ΔI_{pp} = V_{bus} D (1 − D) / (L f_{PWM})$ against $τ_e = L/R$ (HW-DRV-007, S0, S2).
- The firmware caps the average duty for the 7.4 V motor; the hardware sees the full bus on every edge (D-027).
- Trip and motor sized from the plant model, not the motor label (S0, D-027, D-101).

### 6.2 FET selection

- $V_{DS}$ ≥ $V_C$ + overshoot (S2: < 20 % of VM); $R_{DS(on)}$ at the gate voltage; $Q_g f_{PWM}$ inside the
  charge-pump budget [SLVSC40].

### 6.3 Dead time and freewheeling

- No shoot-through at the set dead time across corners (S2).
- Phase pins inside [SLVSC40] Abs Max during dead time, below GND and above VM
  (`docs/review/schematic-review-2026-11-29.md` #1). No clamps (D-080): S2 fails; bench item.
- Hot-loop inductance ≤ 5 nH (S2); rerun S2 with extracted parasitics after layout.

### 6.4 Gate drive: charge pump, bootstrap, gate resistors

- Charge-pump capacitors rated ≥ VM + 12 V ([SLVSC40] p.3–4).
- Gentle edges, switching time ≈ $Q_{gd}/I_G$ [SLUP169]: IDRIVE in `docs/firmware-interface.md`.
- Gate loops routed as pairs with their returns [power-pcb-layout §3.2].

### 6.5 Current sense

- TORQUE = 256 × ISGAIN × R × $I_{trip}$ / 2.75 V ([SLVSC40] Eq. 1; D-027, `docs/design-calcs.md`); the trip spans
  from below the rated current to stall (HW-DRV-006).
- Shunt power and pulse rating; sense voltage in the amplifier's range.
- Kelvin taps from the inner pad edges [power-pcb-layout §3.6], net ties in the schematic. Sense filter symmetric,
  ≤ 500 Ω ([SLVSC40] Fig. 6). TBLANK ≥ sense settling (`docs/design-calcs.md`).
- The trip is a peak limit; the firmware I²t model holds the continuous rating (D-027).

### 6.6 Hot loop and bus capacitors

- Hot loop minimal over solid L2, HF capacitor nearest [power-pcb-layout §3.1].
- Bulk ripple current [SLTA055] against the electrolytic's rating; an excess only as a time-limited load that the I²t
  model enforces (S3). MLCC DC-bias derating at the bus voltage.

### 6.7 Regeneration and bus pumping

- Switched off, fuse open or connector bouncing while the wheels turn: peak VM below the lowest bus absolute maximum,
  TVS energy inside its rating (HW-PWR-004, S1).

### 6.8 Protection and safe state

- Driver protections set over SPI; nFAULT to TIM1_BKIN (§4.4).
- Motor connector carries $I_{trip}$ continuously (HW-DRV-009, D-028).
- No ESD part on the motor outputs: a waiver (`docs/checklists/phase1.md`).
- FET $T_J$ < 100 °C (HW-DRV-008, S2).

## 7. Encoders & external-cable inputs

Generic rules: [interface-layout §2], [mcu-circuit-design §6–§7].

### 7.1 Protection at the connector

- ESD part at the connector, pass-through, no via before the TVS, a ground via at its ground pin [SLVA680]. Not fitted
  on the first build; the footprints stay (D-103).

### 7.2 Filtering and thresholds

- RC corner ≥ 2 × $f_{enc}$ (HW-SNS-004); quadrature phase error < 25 % of a quarter period at maximum speed (S5).
- Schmitt thresholds at the buffer's supply [SCES470D]. Unused buffer inputs tied [SCBA004] (D-028).

### 7.3 Back-powering

- Buffer on 3V3 with 5 V-tolerant inputs and $I_{off}$ (D-012): no current into MCU pins while 3V3 = 0 (S5) [AN4899].

### 7.4 Supply on the cable

- Current-limited, decoupled at the connector. Budget per encoder: an **ASSUMPTION** (`docs/architecture.md`).

### 7.5 Cables, connectors and timers

- Pinout confirmed against the purchased cable (D-028). Motor copper away from encoder traces on every layer
  (`docs/power-map.md`).
- ×4 count rate inside the timer's input filter and kernel clock [RM0434]. No index (D-073).

## 8. IMU placement & mechanical coupling

- At $r$ above the axle the accelerometer reads gravity plus $r\ddot{θ}$ and $r\dot{θ}^2$; the firmware compensates
  (D-043, D-101). Position and axis map published (HW-SNS-002, `docs/firmware-interface.md`).
- On the plate's stiffest region, not on a tab, a slot edge or near a screw. No large insertion component within 6 mm
  of the gyro; no active trace under the package on adjacent layers [PS-MPU-6000A].
- Gyro drive 27–33 kHz [PS-MPU-6000A], near the 25 kHz PWM: bridge and motor copper away.
- Shock rating 10,000 g; accelerometer range ±2 to ±16 g [PS-MPU-6500A]. DLPF and sample rate set against vibration.
- Away from heat (LDO, buck, FETs, shunts, LEDs); gyro bias tracked against temperature (`docs/firmware-interface.md`).
- Chip select inactive through reset, I²C disabled, unique EXTI line, shared-bus bound: `docs/firmware-interface.md`.
- ≥ 15 mm from switch nodes (*rule of thumb*).

## 9. NFC coil design & tuning

The NFC corner is a copy of ST's MB1163 with our round coil (D-039, D-079, `docs/nfc.md`). Generic rules: [rf-layout].

- $f_0 = 1 / (2π\sqrt{L (C_{TUN} + C_{par})})$; $C_{TUN}$ from the tag's datasheet (DocID023790).
- Design slightly high; a DNP C0G trim capacitor sets 13.56 MHz after measurement [AN2866].
- Inductance by two methods [Greenhouse][Mohan] that agree within a few percent (`docs/nfc.md`).
- Keep-out on all layers inside and 1 mm round the coil; metal ≥ 5 mm away (both **ASSUMPTION**); ferrite where metal
  cannot be avoided [AN11276].
- At an edge a phone reaches; ≥ 5 mm from the 2.4 GHz keep-out. Tag at the coil terminals; feed traces short, paired.
- Verify $f_0$ with a loop probe and VNA, then the read range on the robot (HW-IF-004).

## 10. Memory & expansion buses

Generic rules: [mcu-circuit-design §9].

### 10.1 I²C

- Pull-ups between $R_{min} = (V_{CC} − 0.4\,V)/3\,mA$ and $R_{max} = t_r / (0.8473 \cdot C_b)$ [SLVA689A], with module
  pull-ups in parallel and the off-board $C_b$ (**ASSUMPTION**s, `docs/nfc.md`).
- Address table: `docs/firmware-interface.md`. No device on 0x00–0x07 or 0x78–0x7F [UM10204]. EEPROM write control
  at a defined level.
- Qwiic pinout 1 GND, 2 3.3 V, 3 SDA, 4 SCL [QWIIC]; ESD; current-limited power. A hot-plugged module dips the rail
  (*rule of thumb*).

### 10.2 SPI sharing

- Every chip select inactive through power-up: pull-up if active-low, pull-down if active-high [ZD25WQ80C].
- Every device tri-states MISO when deselected; an open-drain output has a pull-up sized for the clock
  (`docs/design-calcs.md`).
- Per-device mode and clock, the IMU's transfer bound, flash /WP and /HOLD: `docs/firmware-interface.md` (D-074).

## 11. PCB as chassis: mechanics

Frame, outline, heights, mass: `docs/mechanical.md`.

- Load paths (motors, wheels, battery, falls) go into areas with no parts and no copper a clamped steel face can short
  (D-026).
- Mechanical keep-outs are DRC rule areas, not notes (D-025, `docs/layout.md`).
- Fastener holes NPTH unless a ground bond is intended. Outer copper keep-out ≥ the washer: 7 mm for M3, 5 mm for M2
  [ISO-7089]. Hole-to-copper 0.5 mm (**ASSUMPTION**).
- Metal chassis isolated, or bonded at one point at the connector/TVS ground [interface-layout §2]. Solder mask is not
  insulation under a clamp (*rule of thumb*).
- One assembled side (D-096): THT pins on the back clear the bracket and the battery.
- Large MLCCs away from screw holes, connectors and the bracket edge, long axis along the bend line [MLCC-FLEX].
- Heavy parts near supports; SMD connectors held down; moving cables tied (*rule of thumb*). Connectors reachable with
  battery, bracket and wheels fitted.
- Mass and CoM (`mechanical/mass_budget.csv`): rerun S0 when heavy parts move; the static lean goes to the firmware.
- Board thickness is an RF parameter (D-008).

## 12. Thermal design

- $T_J = T_A + P \cdot R_{θJA}$ for each hot part (TVS and power-path FETs during events, LEDs included), $R_{θJA}$ from
  copper-area curves, $R_{DS(on)}$ at temperature; exposed pads per the datasheet [power-pcb-layout §3.7].
- Electrolytic life halves for every 10 °C rise [ELCAP-LIFE].
- No hot part under the battery. Crystal, IMU and electrolytics away from hot parts.
- Bring-up: thermal soak; switch-off with the wheels pushed (`docs/plan.md` Phase 4).

## 13. Layout & stack-up

Stack-up, planes, vias, teardrops, silkscreen, vendor copies: AGENTS.md *Domain* and its D-rows. Copper widths and net
classes: `docs/power-map.md`.

### 13.1 Stack-up

- L1–L2 ≤ 0.8 mm for RF [AN928.2] (D-008). Inner copper weight on the order [power-pcb-layout §3.5].

### 13.2 Priority order

1. Anchors and rule areas: the owner's, never moved (AGENTS.md *Layout*).
2. Antenna and RF path (§5).
3. Hot loops (bridges, buck, SMPS): switch nodes minimal, nothing under them on any layer [power-pcb-layout §3.1].
4. Kelvin pairs and gate loops (§6); crystal (§4.2).
5. High-current copper by [IPC-2221]; ≥ I / 1 A vias per layer change; no necks [power-pcb-layout §3.5].
6. Connector ESD; encoder traces away from motor copper (§7). IMU quiet zone, NFC keep-out (§8, §9).
7. Other signals; GND stitching [power-pcb-layout §4]; test points [production-test §2].

### 13.3 Rules

- Clearance per [IPC-2221] Table 6-1; the fab design value governs (`docs/power-map.md`).
- No signal over a gap in its reference plane [power-pcb-layout §3.4].
- Quality bar [power-pcb-layout §5]; gates: `scripts/gates.py`, `pcb_rules.py check`. Each copper layer inspected on
  its own render [power-pcb-layout §6.4].

## 14. KiCad & JLCPCB practicalities

### 14.1 Parts

- LCSC number and MPN per line (`library_check.py`); basic before extended (`jlc_cost.py`); stock for the build
  quantity before each order and freeze (`jlc_stock.py`).
- Footprint matches the LCSC package (AGENTS.md *Parts & pins*): suffix, exposed pad, pin 1, polarity, FET pinout
  variant, connector pin 1 against cable pin 1, the maker's land pattern.
- Hand-soldered parts: `Assembly` = `hand` (D-102, D-103, D-104). DNP parts out of the CPL.

### 14.2 Assembly outputs

- CPL relative to the drill/aux origin; rotations checked in JLC's preview. Every SMD part on one side (D-096).

### 14.3 Fab

- The named stack-up, without impedance control (D-008, D-135).
- Rules from the fab profile (D-036) against JLCPCB's current capability page [JLC-CAP], with its date.
- No via below 0.45 / 0.30 mm: smaller vias cost extra (D-134, `docs/cost.md`). Know the tightest rule and why (`docs/power-map.md`).

### 14.4 KiCad

- ERC: `PWR_FLAG` on external rails; net ties on Kelvin nets; no-connect flags only where intended.
- DRC with schematic parity after a zone refill [power-pcb-layout §6.2].
- Custom rules conditioned on a net or class [pcb-design-rules §4]; library footprints checked against the fab
  [pcb-design-rules §6].
- Schematic source: `scripts/schgen/` (AGENTS.md *Exceptions*). Placement source: the `.kicad_pcb` (D-032).

## 15. Go/no-go checklist

The reviewer marks each line ✅ / ❌ / ⚠️ / CANNOT-VERIFY / NOT-YET.

- [ ] Every rule in §2–§14 for the current gate (§1.2) met, or an accepted deviation cited.
- [ ] Every `HW-*` row has evidence; `check_pinmap.py` passes; firmware constraints written (§1.1).
- [ ] The previous gate signed off; this gate's criteria in `docs/plan.md` met.
- [ ] No part above its absolute maximum at any operating point, $V_C$ and regeneration included (§2.4, §6.3, §6.7).
- [ ] Safe state through reset and brown-out (§4.4).
- [ ] The three vendor copies intact but for their decided exceptions (§5, §6, §9).
- [ ] ERC, DRC with parity, `scripts/gates.py` and `pcb_rules.py check` pass, or each violation explained (§13, §14).
- [ ] Footprints match the LCSC packages; stock green for the build quantity (§14.1).

## 16. Open items: assumptions & rules of thumb

Replace each with a measurement or a cited document, then remove it.

1. **ASSUMPTION** Battery internal resistance (`simulation/common.py`; §2.5): measure the pack.
2. **ASSUMPTION** About 5 mm metal-free near field for a PCB IFA (§5.3): VNA on the robot.
3. *Rule of thumb* Brushed-motor suppression footprints (§5.4): radio test, motors running.
4. **ASSUMPTION** Encoder supply current (`docs/architecture.md`; §7.4): datasheet or measurement.
5. Gyro drive band and 6 mm rule from the MPU-6000/6050 specification (§8): find them in PS-MPU-6500A.
6. *Rule of thumb* IMU ≥ 15 mm from switch nodes (§8): no source; a placement target.
7. **ASSUMPTION** NFC keep-out 1 mm and ≥ 5 mm to metal (§9): read range and $f_0$ on the robot.
8. AN2866 and AN11276 not read here (§9): read both; cite sections.
9. **ASSUMPTION** I²C bus capacitance (`docs/nfc.md`; §10.1): rise time with a module fitted.
10. *Rule of thumb* A Qwiic hot plug dips 3.3 V (§10.1): measure, or add a series limit.
11. **ASSUMPTION** 0.5 mm NPTH hole-to-copper (§11): fastener and washer drawings.
12. *Rule of thumb* Solder mask is not insulation under a clamp (§11): keep the copper keep-out.
13. MLCC flex-crack guidance cited generically (§11): cite a Murata or KEMET document.
14. *Rule of thumb* Staking, hold-downs, strain relief (§11): drop and vibration test.
15. Electrolytic life rule cited generically (§12): cite the fitted part's equation.
16. AN5165 and AN2867 rules from skill summaries (`docs/rf.md` open items; §4, §5): read both before the
    layout freeze.
17. JLCPCB capabilities change (§14.3): re-read [JLC-CAP] before ordering.

## 17. References

- **Standards:** [IPC-2221] printed board design (current formula, Table 6-1); [ISO-7089] plain washers; [UM10204] NXP
  I²C-bus specification; [CFR-15.205] 47 CFR §15.205.
- **Datasheets:** DS11929 ST STM32WB55xx; DS12804 ST MLPF-WB55-01E3; DocID023790 ST M24SR64-Y; [RM0434] ST STM32WB55xx
  reference manual; [SLVSC40] TI DRV8711; [SLUSEA4] TI TPS62933; [SCES470D] TI SN74LVC3G17; [LF-SMBJ] Littelfuse SMBJ;
  [PS-MPU-6500A] TDK PS-MPU-6500A-01; [PS-MPU-6000A] TDK PS-MPU-6000A-00, Assembly section; [ZD25WQ80C] flash
  (power-up timing).
- **ST notes:** [AN4488] STM32F4 hardware; [AN4899] GPIO configuration; [AN2867] oscillators; [AN5042] HSE calibration;
  [AN5165] STM32WB RF hardware; [AN6305] STM32WBA5MMG PCB design; [UM2448] STLINK-V3SET (STDC14); [AN2866] ST25
  13.56 MHz antennas.
- **Other notes:** [AN11276] NXP NTAG antennas; [AN928.2] Silicon Labs EFR32 Series 2 layout; [AN1088] Silicon Labs
  inverted-F antenna; [AN91445] Infineon antenna and RF layout; [SWRA640] TI CC13xx/CC26xx PCB design; [NWP-017] Nordic
  antenna tuning; [SLVA680] TI ESD layout; [SLVA689A] TI I²C pull-ups; [SLUP169] TI MOSFET gate drive; [SLTA055] TI
  capacitor selection; [SCBA004] TI floating CMOS inputs; [SBAS788A] TI ADS7039-Q1 (charge bucket); [MLCC-FLEX] Murata
  and KEMET MLCC mounting; [ELCAP-LIFE] electrolytic life equation; [QWIIC] SparkFun Qwiic.
- **Papers:** [Greenhouse] *IEEE Trans. PHP* 10(2), 1974; [Mohan] *IEEE JSSC* 34(10), 1999.
- **Fab:** [JLC-CAP] jlcpcb.com/capabilities/pcb-capabilities; [JLC-IMP] jlcpcb.com/impedance.
- **Skills** (`.claude/skills/`), cited as [skill §n]: `power-circuit-design`, `mcu-circuit-design`,
  `analog-circuit-design`, `power-pcb-layout`, `rf-layout`, `interface-layout`, `pcb-design-rules`, `production-test`.
