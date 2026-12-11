# Hardware plan: e-inverted-pendulum chassis PCB (schematic → simulation → layout)

## Context

`embedded-pro/e-inverted-pendulum-hardware` is empty (no commits). The firmware
(`embedded-pro/e-inverted-pendulum`) already runs on a NUCLEO-WB55RG and defines what the board must do. One firmware fact replaces the stepper assumption: **one DRV8711, with its indexer bypassed, drives two brushed DC gearmotors**, one per H-bridge, from TIM1 CH1–CH4 PWM at 25 kHz with slow decay. Each wheel has a quadrature encoder. The IMU is an MPU9250 on SPI2 with a 1 kHz data-ready line. BLE runs on the STM32WB's radio.

Goal: one 4-layer PCB that is also the robot's structural body. It carries the motors, battery, electronics and antenna, is built and assembled at JLCPCB, and is designed with the `hardware-design` skills (`mcu-circuit-design`, `power-pcb-layout`, `circuit-simulation`, `rf-layout`, `analog-circuit-design`, `interface-layout`).

### Decisions locked with the user
| Topic | Decision | Why |
|---|---|---|
| MCU | **STM32WB55RGV6** (VFQFPN68, LCSC C401505, 225 in stock), replacing the CG | Same die and pins as the Nucleo, so the firmware pin map is reused 1:1. The CG (QFN48) has no PB10–15 or PC0–6: no SPI2, and all 27 GPIOs would be used. |
| Motors | 2 × 25 mm 12 V gearmotor (JGA25-370 class) with **ABZ encoder** (A, B, index Z) | Motor on a 2-pin XH; encoder on a 5-pin PH (VCC, GND, A, B, Z). Firmware encoder pins kept exactly. |
| Storage | **SPI NOR flash W25Q16JVSSIQ** (2 MB, C131025) on SPI1 next to the DRV8711; the ZD25WQ80CSIGT (1 MB, C45350866) since D-103 | Parameter store (REQ-TUNE-007), BLE bonds, telemetry log. SPI1 carries only occasional DRV8711 traffic, so it doesn't disturb the 1 kHz IMU traffic on SPI2. On r2 the IMU joins SPI1 (D-074). |
| Battery | 3S LiPo pack, 9.0–12.6 V, XT30, external balance charger | DRV8711 needs VM ≥ 8 V |
| IMU | **MPU-6500** (C50278) | Same accel/gyro die and registers as the MPU9250. Only WHO_AM_I changes (0x70). |
| Chassis | Single vertical plate, about 100 × 160 mm (final size from sizing) | Motors on L-brackets at the bottom edge, battery strapped to the back face, antenna on the top edge |
| Radio | RF corner copied from ST's NUCLEO-WB55 (MB1355 D-01): MLPF-WB55-01E3, 3.6 nH / 1.2 pF match, printed meander antenna, no SMA (D-038); no certification (D-037) | Lowest risk: ST's proven layout; VNA check in the final assembly |
| Fab | JLCPCB 4-layer 1.6 mm (JLC04161H-7628), 1 oz outer / 0.5 oz inner, top-side PCBA | Solid L2 GND under RF and motor hot loops |
| Debug | STDC14 (Samtec FTSH-107-01-L-DV-K, C5307809): SWD + NRST + USART1 VCP | No USB: TIM1_CH4 is only on PA11 = USB_DM |

## Architecture

```
3S LiPo ─XT30─ fuse ─ back-to-back PMOS (AO4805) ─┬─ TVS SMBJ15A ─ bulk 220µF+MLCC ── VM ── DRV8711 + 4×CSD88537ND ─┬─ Motor L (bridge A) + enc L
  (rev-pol + on/off + soft-start, slide switch)   │                                     Rsense 2×50 mΩ ───────────────┴─ Motor R (bridge B) + enc R
                                                  ├─ VBAT divider ─ ADC
                                                  └─ TPS62933 buck → 5V0 ─ TLV75533 LDO → 3V3 ─ STM32WB55RG (SMPS on, 10µH+10nH)
                                                                       │                         ├ SPI1 ─ DRV8711 + SPI flash      ├ RF1 ─ MLPF ─ match ─ antenna (MB1355)
                                                                       └ encoder VCC (0Ω opt)    ├ SPI2 ─ MPU-6500 *  ├ HSE 32 MHz (r2: no LSE, D-082)
                                                                         ABZ ×2 ─ ESD ─ LVC3G17 ─┤ (5 V-tolerant Schmitt buffers powered from 3V3)
                                                                                                 └ STDC14, status LED, 18 RGB LEDs (D-035, D-081), Qwiic (I2C3)
```
\* On r2 the IMU is on SPI1 with the DRV8711 and the flash (D-074).

Back-to-back PMOS is used rather than an ideal diode: regenerated motor energy must be able to flow back into the battery while the board is on. When the board is off, the TVS and bulk capacitors absorb it.

### Pin map: the Nucleo map kept 1:1, plus additions (source of truth: `cubemx/*.ioc`)
| Function | Pins | Notes |
|---|---|---|
| Bridge A1/A2/B1/B2 | PA8/PA9/PA10/PA11, TIM1 CH1–4 | unchanged |
| DRV nFAULT | PA6 (TIM1_BKIN) + PC4 (EXTI4), same net | open-drain, 10 kΩ to 3V3 |
| DRV SPI1 / CS (active-high) / SLEEPn / RESET | PB3/PB4/PB5, PA4, PB8, PB9 | SDATO pull-up if open-drain (check SLVSC40). SCS has an internal pull-down, so the DRV8711 is deselected at reset. |
| **New:** flash on SPI1, CS (active-low) | PB3/PB4/PB5, PA15 | 10 kΩ pull-up on /CS; /WP and /HOLD pulled up. Mode 0 matches the DRV8711; firmware sets the prescaler per device. |
| IMU SPI2 / CS / DRDY | PB13/PB14/PB15, PB12, PC6 | On r2 the IMU is on SPI1 (PB3/PB4/PB5) and PB13–PB15 are free (D-074). |
| Enc L A/B/Z | PC0 (LPTIM1_IN1) / PC2 (LPTIM1_IN2) / PC5 | Exactly as `WheelEncodersStm.hpp:23-25` |
| Enc R A/B/Z | PA0 (TIM2_CH1) / PA1 (TIM2_CH2) / PC3 | Exactly as `WheelEncodersStm.hpp:27-29`; `invertPhaseA` handles the mirrored mounting |
| Index as EXTI | PC5 = EXTI5, PC3 = EXTI3 | Wired so the firmware can latch the index later (REQ-ODOM-005); unique against EXTI0/4/6 |
| Console USART1 → STDC14 VCP | PB6 TX / PB7 RX | SWO not available: PB3 = SPI1_SCK |
| **New:** VBAT_SENSE | PC1 (ADC1_IN2) | |
| **New:** RGB LED chain (D-035; replaced the buzzer, red LED and user button) | PA7 (TIM17_CH1 + DMA); green LED stays on PB0 | |
| **New:** Qwiic I2C3 | PB10/PB11 | |
| **New:** DRV nSTALL (optional) | PB2 | |
| BOOT0 | PH3: 10 kΩ pull-down + pad | |

Before the schematic is frozen, confirm in CubeMX that PB11, PD0, PB2 and PA15 are bonded on VFQFPN68, and that PA15 is free once JTAG is off (SWD only).

## BOM: key parts (JLCPCB stock checked 2026-11-04)
| Function | Part | LCSC | Stock |
|---|---|---|---|
| MCU | STM32WB55RGV6 (the REV6, C1558409, since D-102) | C401505 | 225 |
| RF IPD | MLPF-WB55-01E3 | C2651048 | 3.3k |
| HSE 32 MHz (ST-recommended, no load caps, HSETUNE) | NX2016SA-32M-EXS00A-CS06465 | C1986260 | 49.7k |
| ~~LSE 32.768 kHz~~ | none on r2 (D-082); rev A: NX2012SA-32.768KHZ-STD-MUB-3 (C_L 6 pF) on MB1355's X2 land (D-037) | C889705 | — |
| SMPS L / series L / caps | LQM21FN100M80L (10 µH) / LQG15HS10NJ02D (10 nH) / CL05A475MP5NRNC | C162582 / C77103 / C23733 | ok |
| Motor driver | DRV8711DCPR | C60013 | 128 |
| Bridge FETs (×4 duals, one half-bridge each) | CSD88537ND, 60 V | C117439 | 14.8k |
| Sense resistors ×2 | WSL2512R0500FEA (50 mΩ, firmware default) | C413486 | 44.8k |
| IMU | MPU-6500 | C50278 | 3.6k; **0 on 2026-12-07** (`bom/stock_check.json`, review 2026-12-07 #8) |
| Buck 5 V | TPS62933DRLR (3.8–30 V) | C3200405 | 22k |
| LDO 3V3 | AMS1117-3.3 (D-104, basic; TLV75533PDBVR C404027 before) | C6186 | basic (2026-12-11) |
| Power-path FET | 4 × HL3407A (P, 30 V, SOT-23, two per side; D-104, preferred; AO4805 C3040596 before) | C28646269 | ok (2026-12-11) |
| TVS VBAT / Vgs clamp | SMBJ15A / BZT52C15 | C19077569 / C19077412 (JLCPCB preferred, D-103; C83846 / C2104 before) | 18k / 137k |
| Bulk cap | 220 µF 25–35 V polymer/electrolytic (EEEFK1V221P) | C178562 | 6.6k |
| Battery connector | XT30UPB-F | C108769 | 36k |
| Motor connectors ×2 | JST S2B-XH-A (side entry, 3 A) | C157931 | 70k |
| Encoder connectors ×2 | JST S5B-PH-K-S (side entry) | C157923 | 59k |
| Encoder buffers ×2 (A/B/Z each) | SN74LVC3G17DCTR (Schmitt, 5 V-tolerant inputs, I_off) | C18213 | 8.9k |
| Encoder ESD | TPD4E05U06QDQARQ1 (SLVSCO7A; alternate TPD4E05U06DQAR C138714, same pinout and footprint); not fitted on the first build (D-103) | C81353 | 2.4k (2026-11-14) |
| SPI flash | ZD25WQ80CSIGT, 1 MB, SOP-8 208 mil, the W25Q16JV's pins and commands (D-103; W25Q16JVSSIQ C131025 before) | C45350866 | 2.0k (2026-12-11) |
| Debug | FTSH-107-01-L-DV-K (STDC14) | C5307809 | 616 |
| RGB LED / LED buffer / switch / Qwiic | WS2812B-2020-V6 / SN74AHCT1G125DBVR (a BSS138, C7420339, since D-104) / SS-12D10L5 / SM04B-SRSS-TB | C52917434 / C7484 / C319012 / C160404 | ok (2026-11-14) |

Stock risk (2026-11-04): the MCU (225) and DRV8711 (128) are thin; on 2026-11-16 the MCU is down to 158 and the DRV8711 at 6006 (all 75 BOM lines in stock for 5 boards, about $44 per board at 1-off prices, `bom/stock_check.json`). Order them with the first PCBA run, or reserve them through JLC parts pre-order. `scripts/jlc_stock.py` re-checks every BOM line against the JLC API before each order.

## Hardware repo layout (`e-inverted-pendulum-hardware`, the e-psu-hardware shape since D-033)
```
README.md, CLAUDE.md, PROJECT_CONTEXT.md, .mcp.json
.claude/settings.json            # hardware-skills marketplace; agents/pendulum-board-reviewer.md
docs/ requirements.md decisions.md plan.md design-calcs.md power-map.md pinmap.md mechanical.md rf.md nfc.md layout.md
      robot-hardware-design-guide.md schematic.pdf images/
hardware/e-inverted-pendulum/    # KiCad 10 project: root + 8 sheets, .kicad_pcb, .kicad_dru, project .kicad_sym / .pretty
scripts/schgen/                  # schematic generator (design/*.py), check.py, check_equivalence.py, render.sh
scripts/pcb/                     # board sync from the schematic (add-only, D-032), renders
scripts/ export_review.py export_jlcpcb.py export_release.py visual_diff.py, check_*.py, export_bom.py, jlc_stock.py
pin-data/ bom/ simulation/ mechanical/
review_exports/ manufacturing/ release/ diff/   # generated, gitignored
.github/workflows/               # hardware.yml, kicad-bot.yml, kicad-diff.yml, release.yml
```
Tooling: KiCad 10 (`kicad-cli`, 10.0.8), ngspice (42 from Ubuntu; 47 if available), Python with numpy/scipy/matplotlib/spicelib.

## Phase 0: requirements, sizing, mechanics (gate: user review)
1. Bootstrap the repo as above. Commit this plan as `docs/plan.md` and the decision table as `docs/decisions.md`.
2. `docs/requirements.md`: one row per firmware REQ that constrains the hardware, plus the open items this board closes: VBAT ADC (safety-supervisor.md undervoltage), Rsense/Itrip "board facts" (motion-actuation.md:111-116), and the IMU axis map.
3. **S0 sizing (Python, `simulation/sizing.py`)**:
   - Inputs: the pendulum model from `documentation/theory/pendulum-dynamics.md`, with m, ℓ and J from a CAD mass budget; JGA25-370 Kt, R, L and gear options; VBAT 9.0–12.6 V.
   - Outputs:
     - gear ratio;
     - torque margin ≥ 2× for recovery from 10° at 9 V;
     - Itrip ≤ the motor's continuous rating and ≤ 3 A (the XH connector's rating);
     - Rsense, ISGAIN and TORQUE values;
     - PWM ripple at 25 kHz versus τ_e (REQ-DRIVE-007);
     - encoder CPR and maximum edge rate (ABZ lines × 4 × gear × peak motor speed), checked against the LPTIM1 encoder-mode input limit for its kernel clock and against TIM2.
4. Mechanics (`docs/mechanical.md`):
   - plate outline and bracket hole pattern (NPTH, copper keep-out);
   - battery strap slots;
   - wheel clearance;
   - bumpers on both faces near the top, so a fall never lands on the antenna edge;
   - CoM/inertia exported to the firmware.
5. CubeMX `.ioc` with the pin map above, clocks (HSE 32 MHz, LSE, SMPS 4 MHz) and conflict check.

## Phase 1: schematic (KiCad hierarchical, one sheet per block)
Rules come from `mcu-circuit-design` §2–§12 and `analog-circuit-design`; the datasheets win.

1. **Power entry**:
   - XT30, then an SMD fuse (about 7.5 A), then AO4805 back-to-back with:
     - gates pulled to source by 100 kΩ;
     - the slide switch pulling the gates down through 10 kΩ;
     - BZT52C15 V_GS clamp;
     - gate RC for soft-start.
   - SMBJ15A clamp: VRWM 15 V is above 12.6 V; V_C 24.4 V is below the 30 V buck, 60 V DRV and 60 V FET ratings.
   - Bulk: 220 µF + 4 × 10 µF/25 V. Check the MLCC DC-bias derating.
   - VBAT divider 100 k/27 k (2.68 V at 12.6 V) after the switch, with a 100 nF C0G/X7R charge-bucket capacitor at the ADC pin.
2. **Logic power**:
   - TPS62933 to 5V0. Use the FPWM variant if it is stocked; set fsw ≥ 1.2 MHz; follow the datasheet's layout and component guidance.
   - TLV75533 to 3V3.
   - Power budget about 120 mA on 3V3; LDO loss about 0.25 W.
3. **MCU**, decoupling per DS11929 Fig. 16:
   - VDD: n × 100 nF + 4.7 µF.
   - VDDA: 10 nF + 1 µF, with VREF+ tied per the package.
   - VDDRF: 100 nF + 100 pF.
   - VDDSMPS/VFBSMPS: 4.7 µF each.
   - SMPS inductor: 10 µH + 10 nH in series.
   - VBAT and VDDUSB tied to VDD with 100 nF.
   - NRST: 100 nF.
   - AT0/AT1 per the datasheet.
   - HSE with no external capacitors.
   - LSE with load capacitors from the C_L formula (stated stray convention).
4. **RF**:
   - Since D-037 (2026-11-15): copy ST's NUCLEO-WB55 RF corner (MB1355 rev D-01) as a whole: schematic, parts, land
     patterns and copper (`scripts/rf_reference.py`, `scripts/pcb/rf_block.py`, `docs/rf.md`).
   - Earlier plan, superseded: MLPF section from AN5165, own 50 Ω GCPW to a DNP U.FL, pi network, published IFA.
5. **Motor drive**, per the DRV8711 datasheet (SLVSC40) and the BOOST-DRV8711 reference:
   - VM decoupling;
   - VCP 1 µF to VM; CP1–CP2 100 nF (VM-rated); VINT 1 µF; V5 bypass;
   - TI's BOOST-DRV8711 power stage copied (D-040, `docs/drive.md`), without gate resistors;
   - 4 × CSD88537ND;
   - 2 × 50 mΩ Rsense with Kelvin ISENP/ISENN;
   - nFAULT and nSTALL pull-ups to 3V3;
   - DNP RC snubber footprints on each output.
6. **ABZ encoders and motor connectors**:
   - XH 2-pin for motor power and PH 5-pin (VCC, GND, A, B, Z) for each encoder. Confirm the pinout against the purchased encoder's cable.
   - Encoder VCC defaults to 5V0 (typical for optical/magnetic ABZ), with a 0 Ω option for 3V3. Add a local 100 nF + 10 µF and a PTC or series R so a shorted cable can't drop the rail.
   - Signal path per channel, from the connector inwards:
     1. TPD4E05U06 ESD at the connector, pass-through routing (`interface-layout` §2);
     2. DNP pull-up to encoder VCC, fitted if the outputs are open-collector;
     3. 100 Ω series + 1 nF (fc well above the S0 maximum edge rate);
     4. SN74LVC3G17 powered from 3V3, then the MCU pin.
   - Why the buffer: during power-up, 5V0 comes up before 3V3, and FT pins take ≤ 3.6 V while VDD = 0 (AN4899). The LVC3G17's I_off and 5 V-tolerant inputs remove that back-powering path and add Schmitt hysteresis on long motor cables.
6b. **SPI flash**:
   - ZD25WQ80CSIGT (D-103; W25Q16JVSSIQ before) on SPI1 with /CS on PA15 (10 kΩ pull-up) and /WP and /HOLD pulled up to 3V3; 100 nF at VCC.
   - 33 Ω series on SCK at the MCU, because SPI1 now has three loads (DRV8711, flash, test pad).
   - Place it near the MCU, away from the DRV8711 power stage.
7. **IMU**: MPU-6500 per its datasheet (REGOUT cap, VDDIO, decoupling) and SPI2 (SPI1 on r2, D-074), with the data-ready line on PC6.
8. **UI and expansion**:
   - STDC14 pinout per ST UM2448;
   - status LED, BOOT0 pad (D-035 later replaced the user button, buzzer and red LED with a 12-LED RGB chain);
   - Qwiic port with ESD and 2.2 kΩ pull-ups (SLVA689A calculation).

Gate:
- ERC clean;
- the `mcu-circuit-design` §12 and `analog-circuit-design` §10 checklists completed in `docs/`;
- `jlc_stock.py` all green for 5 boards;
- user review.

## Phase 2: simulation (`circuit-simulation` skill: values read from `*.kicad_sch`, `PROPOSED` override dict, one command → `results/`, `plots/`, `REPORT.md`)

| ID | Circuit / question | Pass criterion |
|---|---|---|
| S1 | Power entry: battery (12.6 V, 30 mΩ, cable L) → fuse → AO4805 → bulk. Hot-plug inrush, switch-on, **reverse battery**, **switch-off while regenerating** | Inrush within FET SOA and fuse I²t; reverse leakage < 1 mA and \|V_GS\| < 20 V; VM peak < 24 V with TVS energy within rating |
| S2 | H-bridge + motor: CSD88537ND vendor models; DRV8711 as IDRIVE current sources + 850 ns dead time; motor R/L/back-EMF; 25 kHz centre-aligned slow decay; Itrip chop (TOFF/TBLANK); full-speed reversal | No shoot-through; switch-node overshoot < 20 % of VM; current ripple per S0; FET T_j < 100 °C; bulk-cap ripple current within rating |
| S3 | Bus coupling: VM ripple and 12.6 → 9 V sag into the buck input; input-filter vs negative input impedance (Middlebrook) if a filter is added | No buck UVLO or LDO dropout; filter peak below the buck's input impedance |
| S4 | Logic rails: 5V0 load step, line step from S2; LDO PSRR at fsw; 3V3 ripple; start-up vs BOR | 3V3 ripple at VDDRF inside AN5165 limits (5–15 mVpp); monotonic ramp |
| S5 | Analog: VBAT divider + bucket + ADC sample model, settling to ½ LSB; Monte Carlo (resistor tolerance + VDDA/VREFINT). Encoder channel: cable RC + ESD capacitance + 100 Ω/1 nF + LVC3G17 thresholds, at the max edge rate, with and without OC pull-ups. Power-up with 5V0 ahead of 3V3. | Settles within the sampling time; under-voltage threshold within ±50 mV/cell at 3σ; A/B quadrature phase error < 25 % of a quarter period at max speed; no current into MCU pins while 3V3 = 0 |

- Vendor models: TI PSpice for the CSD88537ND, TPS62933 and TLV755, an AOS model for the AO4805, a Littelfuse model for the SMBJ.
- Encrypted models: use an averaged or behavioural model instead and say so in the report (skill §4).
- RF has no SPICE step. After the VNA measurement, scikit-rf computes the pi-network values.
- Gate: every check passes as drawn, or the `PROPOSED` changes are moved into the schematic. REPORT.md includes the firmware constraints, e.g. the Itrip/TORQUE values and the minimum VBAT for arming.

## Phase 3: PCB layout (`power-pcb-layout` working agreement: the user places the anchors, I follow)

**Stack-up.**

| Layer | Use |
|---|---|
| L1 | Parts, RF GCPW, short power pours |
| L2 | Solid GND, never cut |
| L3 | VM/VBAT pours, 5V0/3V3 pours, slow signals |
| L4 | Signals + GND fill |

- 50 Ω GCPW width and gap from the JLC impedance calculator for the 0.21 mm 7628 prepreg.
- Inner copper weight stated on the fab order.

**Floorplan of the vertical plate, top to bottom.**
1. Antenna on the top edge with a keep-out on all layers, plus the MLPF and RF path.
2. MCU, crystals, STDC14, status LED, RGB LEDs.
3. Battery zone on the back face, ≥ 25 mm below the antenna keep-out, with logic power on the front.
4. IMU on the vertical centreline, about 30 mm above the axle and ≥ 15 mm from switch nodes. Its axes are aligned to the body frame; the mapping is written in `docs/pinmap.md` for the firmware.
5. Bottom band: DRV8711, FETs, Rsense and bulk caps in the centre; XT30 and switch; XH motor and PH encoder connectors, with the encoder buffers and ESD next to them, plus bracket holes at the left and right corners. Encoder traces stay off the bridge switch-node copper on every layer.

**Anchors the user places.** XT30, switch, XH/PH connectors, bracket and strap holes, antenna, MCU, IMU, STDC14, RGB LEDs, bumpers.

**Rules.**
- Power map table and net classes (`docs/power-map.md`), derived per skill §2.
- Hot loops: bulk/HF cap → HS → LS → Rsense → cap GND, smallest possible over L2.
- Gate traces paired with their return.
- Kelvin taps from the inner pad edges of Rsense.
- DRV8711 PowerPAD via array.
- RF per the `rf-layout` checklist §12:
  - no vias or stubs on the RF line;
  - via fence at 1–1.3 mm;
  - ≥ 2 ground vias per shunt part;
  - SMPS inductor at the pins, oriented away from RF;
  - HSE away from the SMPS.
- ESD at connectors per `interface-layout` §2.

**Delivery.** Phased, with per-layer renders after each phase: support placement → power copper → critical routes → remaining routes → fills and DRC.

**Gate.**
- DRC clean with schematic parity;
- quality-bar metrics: the `pcb-design-rules` gate (`pcb_rules.py check --fab jlcpcb`, without `--allow-unrouted`);
- `power-pcb-layout` §7, `rf-layout` §12 and `interface-layout` §2 checklists (`docs/checklists/phase3.md`);
- JLC DFM: JLCPCB's rules (D-036). Vias: 335 of 654 have a 0.3 mm or larger hole; the rest are 0.15 / 0.25 (the
  owner's fan-out and GND lattice, D-048 / D-049) and 0.2 / 0.3–0.45 (ST's RF-corner copy, D-037). JLCPCB builds them
  but charges extra below a 0.30 mm hole (`pcb-design-rules` skill, fab table): since ST's copy already needs 0.2 mm
  holes, the small-via option is part of this board's price. Get the quote with 0.15 mm and with 0.2 mm as the
  smallest hole before ordering.

**r2 (D-066, D-067, D-068, D-069).** A second board, `hardware/e-inverted-pendulum-r2/` (rev B), started afresh with
the hardware-design plugin from the owner's anchors, with the 2026-11-29 review's fixes. The first board (rev A, above)
is frozen as committed.

**r2 placement gate: signed off by the owner (2026-11-29).** "Route as placed", D505–D508 where they are.

**r2 routing (D-069, D-070, D-071, D-072), for the owner's review.**
- The copies' copper is copied from the first board.
- The power path and the deliberate joins are scripted.
- The rest is routed by the first board's MCU fan-out and maze router (D-070). Freerouting's first pass (D-069) is
  replaced.
- Then the L1 / L4 ground fills.
- Pass 5 (D-071) retried the 29 open signals with relaxed limits (up to four vias): 4 routed.
- D-072: routed again from the MCU out, U301's nets first, with L3 as a third signal layer for the signal classes
  (L2 stays solid): 41 open (D-071: 42), U301 pins not reaching their part 11 (21), every supply whole. L3's GND
  fill is split in four pieces under B.Cu.
- DRC: 0 errors, parity 0, 41 unconnected (the first board: 46). The open items are listed in D-072.
- D-073, the re-layout study (`docs/relayout.md`): ENC_L_Z, ENC_R_Z and DRV_NSTALL dropped through the schematic,
  local fixes for the grounds on cut-off fill pieces, the pins inside the L1 power pours and DRV_BIN1 at U501, then
  pass 5 again. DRC: 0 errors, parity 0, 23 unconnected (7 on MCU signals, 16 elsewhere); U301 pins that miss an IC
  or a connector: 6. No part moved. L3's GND fill is in six pieces.
- Six of the seven open MCU signals are enclosed at U301's fan-out (SWDIO, VCP_TX, VCP_RX, NRST, LED_DATA,
  NFC_RF_DIS). The next step is at the package: other pins, or a rip-up of the lines that fence them.
- **Waiting for the owner (D-073, `docs/relayout.md` §8):** the test pads to remove; the buck's input loop (U201
  pin 4, the buck's power ground, is open until C203 moves); the IMU's pins. The first two re-open the placement gate
  for the parts they move.
- **D-075 (2026-12-07): the owner reset r2's copper to the three vendor copies and takes the layout.** The list above
  is the record of the routed board. r2 now: 271 tracks, 4 arcs and 251 vias, each one a copy's, and ST's 5 pours
  (TI's 12 pours went with D-077); 248 parts in place; DRC 0 errors, parity 0, 499 unconnected.
- **D-076:** r2's top edge is two arched ears; the board is 85 × 134.22 mm.
- **D-101:** everything above the bracket strip 12 mm down (`scripts/pcb/r2_height.py`); the board is 85 × 122.22 mm.
- **D-102:** the JLCPCB bill cut: 12 extended types to basic, J101 / J301 / J601 / J602 / J801 hand-soldered
  (`bom/bom_hand.csv`), U301 the STM32WB55REV6 (512 KB). 5 PCBs, 3 assembled first.
- **D-103:** D101 / D102 from JLCPCB's preferred list, FB801 the basic GZ2012D601TF, U702 the ZD25WQ80CSIGT (1 MB),
  C507 / F101 / F601 / F801 / Q101 / SW101 / U202 / U804 hand-soldered, U601 / U603 / U801 not fitted (study build).
- **D-104:** every Q* and U* machine-soldered again, as cheaper parts: four HL3407A for the AO4805 (two per side),
  the AMS1117-3.3 (with C210 10 µF tantalum and R205 330 Ω) for the TLV75533P, a BSS138 shifter (Q801, R812) for
  U804; by hand only C507 / F101 / F601 / F801 / SW101 and the connectors. The nine parts are parked below r2 for
  the owner.

## Phase 4: fab and bring-up
- `scripts/export_jlcpcb.py`: Gerbers, drill, and BOM/CPL in JLC format via `kicad-cli`. Check rotations in JLC's viewer. Order 5 PCBs, 2–3 assembled.
- `docs/bringup.md`, in order:
  1. Bench supply 12 V at 100 mA, then the rails.
  2. SWD connect; HSE start (no LSE on r2, D-082).
  3. HSE trim with a counter per AN5042, stored in OTP.
  4. BLE advertising and RSSI.
  5. MPU-6500 WHO_AM_I and DRV8711 register read-back (REQ-SYS-003).
  6. Motors at low Itrip.
  7. Encoder sign (REQ-ODOM-003) and one index pulse per revolution on PC5/PC3.
  8. Flash JEDEC ID read and an erase/program/verify cycle.
  9. VNA tuning of the pi network with battery and motors fitted.
  10. Thermal soak.
  11. Tri-state on tilt > 35° (REQ-SAFE-002).

## Firmware follow-ups (separate task in `e-inverted-pendulum`; no pin changes)
- New board preset and PlatformImpl, copied from `targets/platform_implementations/st/`, with:
  - clock config: SMPS on, HSE trim; r2 has no LSE (D-082): RF wake-up clock HSE / 1024 (`RfWakeupClock::highSpeedExternal`),
    no LSE start, no Stop modes while the radio is on;
  - RGB chain of 18 (D-081): 18 × 24-bit frame, an average-brightness cap and gyro bias tracking against TEMP_OUT;
  - IMU WHO_AM_I accepting 0x70 (MPU-6500);
  - IMU axis map for vertical mounting.
- VBAT ADC and the under-voltage fault.
- Rsense and Itrip from S0.
- Encoder CPR, gear ratio and wheel radius.
- Index latch on EXTI3/EXTI5 to close REQ-ODOM-005; the hardware wires it.
- SPI1 shared by the DRV8711 and the flash: per-device prescaler and CS polarity; parameter store and bonds in flash (REQ-TUNE-007).
- RGB LED chain on PA7 (TIM17 + DMA) and the status LED; IWDG.

## Verification
- `kicad-cli sch erc` and `kicad-cli pcb drc --schematic-parity`, both with zero errors, in CI.
- `python3 simulation/run_all.py` regenerates every number in `simulation/REPORT.md`; all checks pass (re-run 2026-11-16 after D-042 / D-043: no result changed).
- `python3 scripts/export_bom.py`, then `python3 scripts/jlc_stock.py bom/bom.csv --boards 5 --json bom/stock_check.json`, reports every LCSC part in stock for the build quantity.
- CubeMX opens the `.ioc` with no pin conflicts.
- Per-layer SVG renders reviewed at each layout phase.
- Bring-up checklist results recorded in `docs/bringup.md`.

## Remaining open points (non-blocking defaults; confirmed at the Phase 0 gate)
1. Gearbox ratio: chosen by the S0 sizing.
2. Wheel: 65–68 mm (firmware uses r = 0.034 m).
3. Battery capacity and size: default 3S 1000 mAh, about 75 × 35 × 25 mm. This sets the strap slots and CoM.
4. Encoder part, line count and output type (push-pull or open-collector): set by the purchased encoder. Defaults are 5V0 supply, OC pull-ups DNP, and CPR taken from S0.
5. LSE crystal variant: in stock with C_L ≤ 7 pF. Moot on r2: no LSE (D-082).
6. Rsense: stays 50 mΩ unless S0 or S2 says otherwise.
