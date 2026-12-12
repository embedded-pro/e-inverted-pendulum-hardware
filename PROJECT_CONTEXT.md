# e-inverted-pendulum: project context

Paste or attach this file at the start of a new conversation to restore the context. Keep it short and current:
update it at every gate.

## What it is

The PCB of embedded-pro's two-wheeled self-balancing robot, which is also its chassis (rev A, D-105). Firmware:
`embedded-pro/e-inverted-pendulum`, the requirement source (read-only here). Built and assembled at JLCPCB (D-036),
4 layers JLC04161H-7628, 1.6 mm, 1 oz outer / 0.5 oz inner.

One vertical 85 × 122.22 mm board with two arched ears at the top (D-076, D-101) carries the electronics and the
battery. A WHEELTEC 102 mm steel U-bracket with two MG310 gear motors bolts to its bottom strip.

## State

- Phase 3 (layout). Phases 0–2 are signed off. The owner signed off the placement gate on 2026-11-29.
- The owner lays out the board from the three vendor copies (D-075). Placement and routing are the owner's.
- Schematic: 8 sheets + root, 259 parts, 127 nets; ERC is in CI (`hardware.yml`).
- Open on the board (the owner's):
  - 30 parts and test pads sit outside the outline (D-104), with MC1–MC4 and MH1–MH2.
  - One +5V F.Cu track at (142.71, 83.30) is 0.06 mm from the edge.
  - 9 references are not on F.Fab yet (`scripts/pcb/silk.py --check`).
- `scripts/gates.py` holds the kit's gates at the D-105 counts (ratchet; teardrops at 0 since D-110). It fails on
  34b3a21's routing: acute_corners 22 > 16, jogs 46 > 19, one PP_S neck on F.Cu. The review is report-only until
  every part is inside the outline.
- Other open items: `docs/plan.md` and each doc's open-items section.

## Architecture

### Power

- 3S LiPo (9.0–12.6 V), XT30, 4 A fuse.
- Power path (D-011, D-021, D-104): four HL3407A P-FETs back to back, two in parallel per side. Side A blocks a
  reversed pack; side B switches the load. 100k / 100k divider, BZT52C15 clamp, Miller soft start (1k + 47 nF),
  1 µF gate-source capacitor against hot-plug turn-on. SMBJ15A after the FETs.
- On and off (D-100): a push button, an NFC session or the MCU's hold pulls SW_ON low (a soft latch, no standby).
- Rails: TPS62933F buck VBAT → +5V; AMS1117-3.3 +5V → +3V3 with C210 10 µF tantalum and R205 330 Ω (D-104).
- VBAT sense: 100k / 27k to PC1; calibrate each board.

### MCU and radio

- STM32WB55REV6 (512 KB flash, D-102), internal SMPS (10 µH + 10 nH), HSE 32 MHz with HSETUNE, no LSE: the RF wake-up
  clock is HSE / 1024 (D-082). STDC14 debug (SWD + USART1 VCP).
- RF corner: ST's NUCLEO-WB55, MB1355 rev D-01 (D-037, `docs/rf.md`). FL401 (MLPF-WB55-01E3) → R401 → C401 on a 0.3 mm
  line over L2: 49.5 Ω (43.1–56.4 Ω over the corners, `scripts/gcpw.py`), 1.2 mm via fence (D-094, D-095). ST's
  printed antenna sits in the left ear; its tab outline is ours (D-076): measure S11 at bring-up.
- U301's decoupling, BOOT0 pull-down and SMPS parts on top, out of its pins' lanes (D-096). SMPS loop 2.34 nH against
  ST's 3.17 nH, 0.74× (`simulation/smps_loop.py`).
- Pin map `pin-data/pinmap.csv`, 1:1 with the firmware but for D-073, D-074 and D-087 (no signal on pins 18–34).

### Motor drive

- DRV8711, PWMMODE 1 (TIM1 drives AIN1/2, BIN1/2), four CSD88537ND half-bridges: a copy of TI's BOOST-DRV8711 (D-040,
  `docs/drive.md`), with the board's pours in place of TI's (D-077) and the owner's stage layout (D-099).
- 50 mΩ 2512 low-side shunts with Kelvin net ties. Trip 2.0 A (ISGAIN 20, TORQUE 186); the firmware's I²t model holds
  the 0.5 A continuous rating (D-027).
- No phase clamps (D-080): S2's phase-pin checks fail without them. Bench item.

### Encoders, sensors, I/O

- One JST PH 6-pin per motor (D-028). Hall A/B → TPD4E05U06 (not fitted on the first build, D-103) → 100 Ω + 1 nF →
  SN74LVC3G17 → LPTIM1 / TIM2. No index (D-073).
- SPI1 (D-074): MPU-6500 (INT on PC6), ZD25WQ80C flash (1 MB, D-103) and the DRV8711.
- I2C3: Qwiic, M24C64 EEPROM (0x50), M24SR64-Y NFC tag (0x56). NFC corner: ST's X-NUCLEO-NFC01A1, MB1163 rev C-01
  (D-039, `docs/nfc.md`), with our round coil in the right ear (D-079): 26.6 mm, 4 + 4 turns, 2.3077 µH, f0
  14.891 MHz with ST's capacitors (−0.22 % against ANT14, `scripts/nfc_round_coil.py`). Measure f0 and read range at
  bring-up.
- 18 WS2812B-2020-V6, two 3 × 3 eyes (D-081), on PB9 through a BSS138 shifter to +5V (D-104). Status LED on PB0.
- Test pads with net names on the silkscreen (D-035, D-052).

## Simulation (`simulation/`, REPORT.md)

- S0 sizing: trip 2.0 A; the 7.4 V average-voltage cap. Since D-101 the IMU is 66 mm above the axle.
- S1 power entry: two failures found and fixed by D-021's gate network; passes with the four HL3407A.
- S2 bridge: fails since D-080 (no phase clamps). Bench item.
- S3–S5 and the SMPS loop pass, with the firmware conditions in `docs/firmware-interface.md`.

## PCB

- L1 parts and RF. L2 one GND plane, cut only under RF1 and FL401 and in the NFC coil keep-out (D-088, D-094, D-039).
  L3 power: +3V3, VBAT and +5V islands, ST's ground under the RF box, no signal tracks (D-089, D-107). L4 signals.
- Vias 0.25 / 0.15 mm, except on PWR_4.2A, PWR_2A and SENSE nets (D-097, `scripts/pcb/vias.py`). Open: 28 VBAT vias of
  0.25 / 0.15 mm at (30, 45) (D-109).
- Teardrops on every pad and via with a track, except RF_50 and DIFF_* nets (D-110).
- Assembled on one side (D-096). Hand-soldered parts have `Assembly` = `hand` and go in `bom/bom_hand.csv`
  (D-102, D-103, D-104). JLCPCB, 2026-12-11: $195.03 for 3 boards, $266.24 for 5 (D-104).
- Silkscreen: test-pad net names and the title block (logo, name, revision, date; D-106, `scripts/title_block.py`);
  references on F.Fab (D-052, `scripts/pcb/silk.py`).

## Still to check

- Mechanical ASSUMPTIONs in `docs/mechanical.md`: MG310 mass and stall current, masses, the bracket's reference face.
- Encoder resolution: 13 PPR is an ASSUMPTION. REQ-ODOM-005 (index pulse) cannot be met with the MG310.
- Bench (`docs/plan.md` Phase 4): buck load step, AMS1117 stability, HSE trim, antenna S11 and pi tuning, NFC coil
  tuning, phase-pin waveforms, thermal soak.
- Stock check before the order (`bom/bom.csv`, `bom/bom_hand.csv`).

## Where things are

- `docs/requirements.md` (contract), `docs/decisions.md` (intent), `docs/plan.md` (phases, gates),
  `docs/design-guide.md` (review rubric), `simulation/REPORT.md` (evidence).
- `scripts/schgen/` (schematic; `config.py` holds REV), `hardware/e-inverted-pendulum/` (KiCad project).
- `scripts/pcb/` (renders, silkscreen, vias), `scripts/title_block.py` (title block), `scripts/gates.py` (the kit's
  gates, CI).
- `pin-data/` (pin map), `bom/` (BOMs, passive catalogue, stock check).
- `.claude/skills/`, `.claude/agents/board-reviewer.md`: hardware-agent-kit (D-105). AGENTS.md has the rules and the
  build commands.
