# e-inverted-pendulum: project context

Paste or attach this file at the start of a new conversation to restore the context.

## What it is

The hardware for the embedded-pro `e-inverted-pendulum` two-wheeled self-balancing robot
(github.com/embedded-pro/e-inverted-pendulum-hardware; firmware in github.com/embedded-pro/e-inverted-pendulum).
The PCB is the robot's chassis: one vertical 85 × 134 mm board (r2, with two rounded ears at the top, D-076) carries the electronics and the battery, and a WHEELTEC
102 mm steel U-bracket with two MG310 gear motors bolts to its bottom 25 mm strip. Built and assembled at JLCPCB.

The firmware is the requirement source: every hardware requirement in `docs/requirements.md` traces to a firmware
`REQ-*` ID or a decision in `docs/decisions.md`. The work runs in phases with user gates (`docs/plan.md`).

## Architecture (rev A schematic: KiCad 10, 8 sheets + root, 230 parts)

### Power

- **Battery:** 3S LiPo (9.0–12.6 V), XT30, 4 A fuse.
- **Power switch (D-011, D-021, D-104):** back-to-back P-FETs, four HL3407A, two in parallel per side (the AO4805
  before D-104). Side A blocks a reversed pack, side B switches the load
  from a slide switch. Gate network: 100k / 100k divider, BZT52C15 V_GS clamp, Miller soft start (1k + 47 nF, ~0.7 A
  inrush), 1 µF gate-source cap against hot-plug turn-on.
- **Clamp and bulk:** SMBJ15A after the FETs; 220 µF + per-bridge 10 µF / 100 nF on VBAT.
- **Rails:** TPS62933F buck VBAT → +5V at 1.2 MHz (EN UVLO start 9.1 V, stop 8.5 V); AMS1117-3.3 LDO +5V → +3V3 (D-104; 10 µF tantalum, 330 Ω minimum load).
- **VBAT sense:** 100k / 27k to PC1, 100 nF bucket; per-board calibration.

### MCU and radio

- STM32WB55REV6 (512 KB flash, D-102; the RGV6 before): internal SMPS (10 µH + 10 nH), HSE 32 MHz without external caps (HSETUNE), LSE 32.768 kHz,
  STDC14 (SWD + virtual COM on USART1), BOOT0 pull-down + test pad (no button).
- RF corner copied from ST's NUCLEO-WB55, MB1355 rev D-01 (D-037): RF1 → MLPF-WB55-01E3 → 0R switch → 3.6 nH / 1.2 pF
  → printed meander antenna on ST's ground-free tab at the top-left corner; no SMA (D-038). SMPS, HSE, LSE and
  their copper as ST laid them out, pasted by `scripts/pcb/rf_block.py`; ST's files stay in the gitignored `reference/`.
- Pin map in `pin-data/pinmap.csv`, kept 1:1 with the firmware's NUCLEO-WB55RG target (`scripts/check_pinmap.py`),
  but for D-073's drops and the IMU's bus (D-074).

### Motor drive

- DRV8711, PWMMODE 1 (TIM1 drives AIN1/2, BIN1/2 directly), four CSD88537ND dual N-FET half-bridges: the power stage
  is a copy of TI's BOOST-DRV8711 (D-040), placed by `scripts/pcb/drv_block.py`; SS34 clamps on the phase nodes kept.
- 50 mΩ 2512 low-side shunts with TI's four Kelvin net ties, DNP sense caps.
- Trip 2.0 A (ISGAIN 20, TORQUE 186); the 0.5 A continuous rating is enforced by a firmware I²t model (D-027).

### Encoders, sensors, I/O

- One JST PH 6-pin per motor (MG310 pinout, D-028). Hall A/B → TPD4E05U06 ESD (not fitted on the first build, D-103) → 100 Ω + 1 nF → SN74LVC3G17 → LPTIM1 /
  TIM2. No index: the third buffer channel is unused (input grounded, output open); PC5 / PC3 are free (D-073).
- One SPI bus (D-074): MPU-6500 (INT to PC6), the ZD25WQ80C flash (D-103) and the DRV8711 on SPI1 (33 Ω SCK termination). Rev A has
  the IMU alone on SPI2.
- I2C3: Qwiic + ESD, M24C64 EEPROM at 0x50, M24SR64-Y NFC tag (Type 4) at 0x56: the NFC corner (tag, ST's ANT14 coil,
  tuning caps, pour) is copied from ST's X-NUCLEO-NFC01A1, MB1163 rev C-01 (D-039); GPO on PA2, RF disable on PA3.
  On r2 the coil is ours: round, 26.6 mm, in the right ear (D-079).
- 12 × WS2812B-2020-V6 RGB LEDs on +5V from PA7 (TIM17 + DMA) through a BSS138 level shifter (D-104; the firmware sets T0H ≥ 250 ns); status LED on PB0 (red since D-102).
  No buttons, no buzzer: the robot doubles as a toy (D-035).
- Test pads with net names on the silkscreen on every sheet: rails, motor phases and shunts, PWM, SPI, encoders,
  IMU, I2C, LED data (D-035).

## Simulation (ngspice, `simulation/`, REPORT.md)

- **S0 sizing:** the trip must be 2.0 A (1.0–1.5 A recover only 12–18° worst case); a 7.4 V average-voltage cap cruises
  1.0 m/s at 57 % of the cap. Lean setpoint ~18° with the bracket.
- **S1 power entry:** two failures found and fixed (hot-plug turn-on, 44.6 A inrush) by the D-021 gate network.
- **S2 bridge:** phase node below the DRV8711 abs max; fixed with SS34 clamps, IDRIVE 00.
- **S3–S5:** bus ripple, UVLO margins, rails, VBAT ADC and encoder edges pass, with firmware conditions
  (`docs/firmware-interface.md`).

## PCB (Phase 3, `hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb`)

- 85 × 130 mm (MB1355's antenna tab at the top-left; the top edge steps down 7.5 mm right of it, D-037), 4 layers
  JLC04161H-7628, 1 oz outer / 0.5 oz inner. L1 parts and RF, L2 solid GND (never cut, except MB1355's cut-out), L3
  power pours, L4 signals + GND fill. Built and assembled at JLCPCB only (D-036).
- Net classes from `docs/power-map.md`; JLC rules from the `pcb-design-rules` skill; custom DRC rules for the RF1
  trace, keep-outs and the bracket strip. RF line: MB1355's 0.6 / 0.2 mm on L1 over L3 (L2 cut out locally): 56.9 Ω
  vs 56.3 Ω on ST's board (`scripts/gcpw.py`).
- The silkscreen shows only the test pads' net names, at JLCPCB's smallest text, placed by `scripts/pcb/silk.py` clear
  of everything; every reference is on F.Fab (D-035, D-041, D-052). Every part keeps JLCPCB's assembly spacing: 0.5 mm
  to its neighbours, 2.5 mm from its body to the edge (`scripts/pcb/respace.py --check`, D-052).
- **Placement belongs to the owner (D-032),** except the MB1355 RF corner, pasted at ST's position (ungrouped, no pours since D-046)
  (D-037), the NFC and drive copies (D-039, D-040) the motor connectors with their encoder inputs at the side edges
  (D-042), and the IMU, flash and EEPROM (D-043). Since 49b38c1 the owner places in KiCad (D-047): the power entry and
  J301 are on the board. The pours are back (D-053): a solid L2 ground plane, ST's RF-strip and NFC ground, TI's drive
  pours, with the rule areas `ANTENNA_TAB`, `NFC_COIL`, `NFC_POUR_GAP`, `BATTERY_BACK` and the L2 cut-out; DRC has no
  errors and no exclusions (51 fan-out vias wait for routing). Every MCU pin another part uses has a 0.2 mm stub to a 0.15 / 0.25 mm via, and the MCU decoupling is back on top beside the pins (D-048, `scripts/pcb/mcu_escape.py`). GND vias sit on a regular
  lattice in the MCU's exposed pad and over the RF strip, and the buck and LDO are placed right of the power entry
  (D-049). The drive stage sits 8 mm further right, and the RGB LEDs are two square rings in the centre (D-050). The
  rest is placed for short tracks (D-051): SW101 and the Qwiic port at the left edge, the support parts at their pins,
  the test pads in rows per block. Only the cradle and bumper holes (MC1–MC4, MH1 / MH2) are still off the board, for
  the owner. Routing pass 1 is done (D-054, `scripts/pcb/route_simple.py`): 90 short single-layer links, 3 GND ties, 1
  gap and 83 GND vias; 204 connections are left for pass 2 and the owner (long buses, blocked hops, the power bus for
  its pours, the vendor copies' own gaps). Routing pass 2 closed the vendor copies' open ends from their references (D-055, `scripts/pcb/vendor_gaps.py`). The power bus is poured (D-056, `scripts/pcb/power_pours.py`): L3 is a VBAT corridor plus GND, L1 pours at the power entry and the buck input. Routing pass 3 made 46 short connections around parts (D-057) and pass 4 the long runs (D-058, `scripts/pcb/route_maze.py`). A placement study (D-059, `scripts/pcb/improve_placement.py`, `scripts/pcb/ripup.py`) found the chosen moves made routing worse, so placement is unchanged; the MCU's +3V3 hops got ST's stub width and a top-side path through ST's strip ground. The motor phases run from TI's strips across the top of the bracket strip to J601 / J602, with the SS34 clamps re-placed on their own strips (D-060, `scripts/pcb/route_phases.py`). L1 and L4 carry GND fills stitched to L2 every 5 mm (D-061, `scripts/pcb/gnd_fills.py`): 46 connections, mostly at U301's crowded fan-out and the IMU's and TI's ground, are left for the owner (`docs/layout.md`). `scripts/pcb/board.py` only syncs from the schematic: it never moves or reshapes parts, new
  parts go to a free spot in the staging area, and parts removed from the schematic are removed.
- Brief for the owner: `docs/layout.md`.

## PCB r2 (`hardware/e-inverted-pendulum-r2/`, rev B: the design since D-067)

- A second board started afresh with the hardware-design plugin (D-066). The first board (rev A) is frozen as committed
  (D-067); schgen builds only r2, and the checks, simulations, BOM and `docs/schematic.pdf` follow it.
- The 2026-11-29 review's fixes are in r2 (D-068, `docs/review/schematic-review-2026-11-29.md`): SS34 D505–D508 from
  each phase to VBAT (S2: 0.36 V above VM while regenerating, 0.73 V without), J301 on Samtec's SMT land pattern, a
  100 mA PTC on the Qwiic 3V3, fitted 10 kΩ encoder pull-ups, a third 22 µF on +5V, a 33 Ω on the IMU clock, 10 µF
  50 V 1206 bus caps; HW-PWR-001 / HW-DRV-002 / HW-IF-003 and the firmware constraints updated. Open: the PWM frequency
  against the gyro's 25–29 kHz band (#2), and the flash's stock (2 at JLCPCB for 6 needed).
- Placement: the owner's 83 anchors (locked), the plugin's optimizer, then `scripts/pcb/r2_place.py` puts 106 support
  parts at the pins they serve and the clamps at D-060's spots; the optimizer places the test pads. Gate: valid,
  ratsnest 1.049× and crossings 1.000× the first board's; JLC spacing clean; DRC 0, parity 0. Renders:
  `docs/images/r2/`. The owner signed off the placement gate on 2026-11-29.
- Routing (D-069 to D-073). **History since D-075: r2 is unrouted again.**
  - The copies' copper is copied from the first board: 326 tracks, 4 arcs, 421 vias, 17 pours and the L2 plane.
  - The power path is scripted: L1 pours, the L3 VBAT corridor, via arrays and joins.
  - The rest is routed by the first board's MCU fan-out (38 pins) and routing passes 1, 3 and 4 (`r2_maze.py`).
  - Pass 5 (D-071): the 29 signals left open, with up to four vias and a wider search: 4 routed (ENC_R_Z,
    VBAT_SENSE, SPI1_MISO, SPI1_MOSI); 25 find no path into the fan-out.
  - D-072 replaced passes 1, 3, 4 and 5: U301's nets first (`r2_escape.py`), with L3 as a third signal layer for
    the signal classes; L2 stays solid. U301 pins not reaching their part: 11 (D-071: 21).
  - L1 / L4 GND fills with 107 stitching vias.
  - DRC: 0 errors, parity 0, 41 unconnected. Freerouting's first pass left 86 open and 70 corner errors.
  - D-073 (`docs/relayout.md`): the index lines and nSTALL dropped; grounds on cut-off fill pieces, pins inside the
    L1 power pours and DRV_BIN1 at U501 fixed by script; pass 5 again. DRC: 0 errors, parity 0, 23 unconnected (7 on
    MCU signals, 16 elsewhere); 6 U301 pins miss an IC or a connector (D-072: 41, 17 / 24, 11).
  - Open at U301's fan-out: SWDIO, VCP_TX, VCP_RX, NRST, LED_DATA, NFC_RF_DIS. IMU_SCK_BUS is open too. The board
    has no programming access and no IMU clock until these close.
  - D-074 (the IMU on SPI1) came as a schematic change. The board's layout is the owner's (2026-12-07).
  - Open items of the routed board are listed in D-072 and D-073.
- **D-075 (2026-12-07): the owner reset r2's copper to the three vendor copies.**
  - The board's parts and nets match the schematic (R705 and TP701 to TP703 are gone).
  - r2 holds 271 tracks, 4 arcs and 251 vias, each one ST's or TI's, and ST's 5 pours (`scripts/pcb/r2_reset.py`).
    TI's 12 pours went too (D-077): the stage takes its power copper from the board's pours.
  - No L2 plane, no power pours, no routing of ours. All 248 parts stand where they were.
  - DRC: 0 errors, parity 0, 499 unconnected. The layout is the owner's.
- **D-076: r2's top edge is two arched ears**, 85 × 134.22 mm (`scripts/pcb/r2_ears.py`). The antenna tab's outline
  is no longer ST's on r2: measure S11 at bring-up (`docs/rf.md` open item 12).
- **D-078: r2's floor plan changed** (the owner's requests; `scripts/pcb/r2_blocks.py`, whole blocks moved as one piece).
  - The motor-driver stage stands under the MCU: the DRV8711 at x −16.35, 1.26 mm right of the MCU's axis.
  - The power column (SW101, the buck and the LDO, the battery entry with J101) is at the right edge.
  - 20 parts lost their spot and wait beside the board; the owner places them.
  - +3V3 is long now: the LDO is 51.9 mm from the MCU.
- **D-079: r2's NFC coil is round and ours**, 26.6 mm, 4 + 4 turns, in the right ear (`scripts/nfc_round_coil.py`).
  - Calculated 2.312 µH and 14.88 MHz with ST's capacitors (ANT14: 2.298 µH, 14.92 MHz).
  - It is not ST's proven coil: measure f0 and the read range at bring-up (`docs/nfc.md` open items 9 to 13).
- **D-101: r2 is 12 mm shorter**, 85 × 122.22 mm (`scripts/pcb/r2_height.py`): everything above the bracket strip moved
  down as one piece, the battery with it. S0: ℓ 23.6 mm, τ 77 ms, static lean ≈ 21.5°; the IMU 66 mm above the axle.
- **D-102: the JLCPCB bill cut**: 12 extended part types swapped for basic ones (values and lands kept), the five
  connectors bought from LCSC and soldered by hand (`bom/bom_hand.csv`), U301 the STM32WB55REV6 (512 KB flash). Parts +
  PCBA fees $297 for 5 assembled boards (was $409), $228 for 3 (was $320); PCBs and shipping on top.
- **D-103: more off the bill**: D101 / D102 from JLCPCB's preferred list (no loading fee), FB801 a basic ferrite,
  U702 the ZD25WQ80CSIGT (1 MB, the W25Q16JV's pins and commands, $0.22), seven more part types hand-soldered, the
  ESD arrays U601 / U603 / U801 not fitted (study build). JLCPCB $233 for 5 boards, $175 for 3; with the LCSC parts
  for hand soldering $267 / $196.

## Still to check or do

- r2's layout from the vendor copies up (the owner, D-075): the L2 plane, the power path, the routing, the fills.
- The 60 connections routing left (`docs/layout.md`), GND fill on L1 / L4 with stitching, then DRC with schematic parity, and the `power-pcb-layout` §7 / `rf-layout` §12
  checklists (Phase 3 gate).
- Mechanical ASSUMPTIONS in `docs/mechanical.md`: MG310 mass and stall current (the listing says "≤ 2 mA"), battery
  and component masses, the bracket's 18 mm reference face.
- Encoder resolution: 13 PPR is assumed (1040 counts per wheel revolution).
- REQ-ODOM-005 (index pulse) can't be met with the MG310; reported to the firmware.
- Bench items: buck load step, HSE trim, pi-network VNA tuning, NFC coil tuning (spares C821–C823), thermal soak (`docs/plan.md`
  Phase 4).
- Re-run the JLC stock check before the order.

## Repository (same shape as embedded-pro/e-psu-hardware, D-033)

- `hardware/e-inverted-pendulum/`: KiCad 10 project with project symbols and footprints.
- `scripts/schgen/`: schematic generator (`design/*.py` → `hardware/`), e-psu's engine ported to KiCad 10; `check.py`
  (netlist vs `expected.json`), `check_equivalence.py` (drawing-only changes), `render.sh`.
- `scripts/pcb/`: board sync and renders. `scripts/export_*.py`, `visual_diff.py`: review, fab, release and diff
  packages.
- `simulation/`: S0–S5, values read from the schematic.
- `docs/`: plan, requirements, decisions, design calcs, power map, RF, NFC, layout brief, design guide, schematic PDF.
- `.claude/agents/pendulum-board-reviewer.md`: design-review agent.
- `.github/workflows/`: hardware checks, kicad-bot ERC/DRC, visual diff, release-please.
- Commit messages follow Conventional Commits (`feat:`, `fix:`, `chore:`, …).
