# e-inverted-pendulum — Hardware

[![hardware](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/hardware.yml/badge.svg)](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/hardware.yml)
[![kicad-bot](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/kicad-bot.yml/badge.svg)](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/kicad-bot.yml)
[![KiCad](https://img.shields.io/badge/KiCad-10-blue.svg)](https://www.kicad.org/)

<p align="center"><img src="docs/board.gif" alt="The e-inverted-pendulum board, turning" width="360"></p>

Hardware for the [e-inverted-pendulum](https://github.com/embedded-pro/e-inverted-pendulum) two-wheeled self-balancing
robot. The PCB is the robot's chassis: one vertical 85 × 122.22 mm 4-layer board with two arched ears at the top
carries the electronics, the battery and the motor bracket. JLCPCB makes and assembles it (D-036).

This repository holds the KiCad 10 design, the Python that generates the schematic, and the ngspice suite. The firmware
has its own repository and is the requirement source.

> **Status: Phase 3 (layout), rev A.** Phases 0–2 (requirements, schematic, simulation) are signed off. The owner signed
> off the placement gate and lays out the board from the three vendor copies (D-075). [docs/plan.md](docs/plan.md) has
> the gates; [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) has the open items.

`docs/board.gif` is a `kicad-cli` render: `python3 scripts/pcb/render.py --gif` makes it again.

---

## Highlights

- **STM32WB55REV6** (512 KB flash, D-102) with BLE 5. The RF corner is a copy of ST's NUCLEO-WB55 (MB1355 rev D-01,
  D-037): internal SMPS, 32 MHz HSE, no LSE (the BLE wake-up clock is HSE / 1024, D-082), `MLPF-WB55-01E3`, a
  0.3 mm 50 Ω line over L2 (D-094, D-095) and ST's printed antenna in the left ear (D-076).
- **DRV8711 with four external half-bridges** (`CSD88537ND`) for two MG310 gear motors: PWMMODE 1, 50 mΩ low-side
  shunts with Kelvin taps, 2.0 A trip, no phase clamps (D-080). The stage is a copy of TI's BOOST-DRV8711 (D-040).
- **Battery path:** XT30, 4 A fuse, four `HL3407A` P-FETs back to back (two in parallel per side, D-104) for reverse
  polarity and switching, a Miller soft start and `SMBJ15A`. A push button turns the board on; the MCU holds it on
  (D-100).
- **Rails:** `TPS62933F` buck to 5 V, `AMS1117-3.3` LDO to 3.3 V (D-104), ferrite-filtered VDDA.
- **18 RGB LEDs** (`WS2812B-2020-V6`), two 3 × 3 eyes (D-081), on PB9 through a `BSS138` level shifter (D-104).
- **Sensors and storage:** `MPU-6500` IMU, `ZD25WQ80C` flash (D-103) and the DRV8711 on one SPI bus (D-074);
  `M24C64` EEPROM, Qwiic and an `M24SR64-Y` NFC tag on I2C3. The NFC corner is a copy of ST's X-NUCLEO-NFC01A1
  (D-039) with our round 26.6 mm coil in the right ear (D-079).
- **Encoder inputs:** ESD at the connector (not fitted on the first build, D-103), 100 Ω + 1 nF, `SN74LVC3G17`.
- **Test pads** on the back for each block, with net names on the silkscreen (D-035, D-091).
- **Title block** on the front: the app's logo, the name, the revision and the date (D-106).

---

## Board architecture

8 hierarchical sheets, one block each (D-033):

| Sheet | Function | Key parts |
|-------|----------|-----------|
| `e-inverted-pendulum.kicad_sch` | Root: sheet descriptions, power flow, grounding | — |
| `power_entry` | Battery input, fuse, power path with soft start, push button with MCU hold and NFC power-on (D-100), TVS, VBAT sense | 4 × `HL3407A`, `SMBJ15A`, XT30 |
| `logic_power` | 5V0 buck and 3V3 LDO | `TPS62933F`, `AMS1117-3.3` |
| `mcu` | MCU pin map, decoupling, SMPS, clock, reset/boot, STDC14 debug | `STM32WB55REV6` |
| `rf` | 2.4 GHz path and printed antenna | `MLPF-WB55-01E3` |
| `drive` | Gate driver, four half-bridges, current sense | `DRV8711`, `CSD88537ND` |
| `motors_encoders` | Motor and encoder connectors, encoder conditioning | JST PH 6-pin, `TPD4E05U06`, `SN74LVC3G17` |
| `imu_flash` | IMU and SPI flash | `MPU-6500`, `ZD25WQ80C` |
| `ui` | Status LED, 18 RGB LEDs, Qwiic, EEPROM, NFC tag | `WS2812B-2020-V6`, `BSS138`, `M24C64`, `M24SR64-Y` |

---

## Design requirements

[docs/requirements.md](docs/requirements.md) traces each hardware requirement to a firmware `REQ-*` ID or to a
decision in [docs/decisions.md](docs/decisions.md). The key targets:

| Item | Target | Source |
|------|--------|--------|
| Battery | 3S LiPo, 9.0–12.6 V, XT30, reverse-polarity protected | D-011, D-021 |
| Motors | 2 × MG310 1:20 (7.4 V); the firmware caps the average motor voltage at 7.4 V | D-027 |
| Drive | DRV8711, PWMMODE 1, trip 2.0 A (ISGAIN 20, TORQUE 186), 0.5 A continuous by firmware I²t | D-027, S0 |
| Encoders | Hall A/B, no index; 1040 counts per wheel revolution (13 PPR is an ASSUMPTION) | D-028, D-073 |
| Radio | BLE on the STM32WB55, RF corner copied from ST's MB1355 | D-001, D-007, D-037 |
| PCB | 85 × 122.22 mm, two arched ears, 4 layers JLC04161H-7628, L2 one GND plane, JLCPCB assembly | D-024, D-076, D-088, D-101 |

[docs/firmware-interface.md](docs/firmware-interface.md) lists the settings the firmware must apply.

`python3 simulation/run_all.py` runs S0–S5. `bridge.py` fails since D-080 (no phase clamps): a bench item.
Details: [simulation/REPORT.md](simulation/REPORT.md).

---

## Repository layout

```
e-inverted-pendulum-hardware/
├── hardware/e-inverted-pendulum/     # KiCad 10 project: root + 8 sheets, .kicad_pcb, .kicad_dru, project .kicad_sym / .pretty
├── scripts/
│   ├── schgen/                       # schematic generator: design/*.py -> hardware/; config.py holds REV
│   ├── pcb/                          # pcbnew tools: render.py (renders, board.gif), silk.py, vias.py, pinout.py
│   ├── gates.py                      # the kit's net-class, rules and review checks with ratchet limits (CI)
│   ├── title_block.py                # the silkscreen title block: app logo, name, rev, date (D-106)
│   ├── rf_reference.py, nfc_reference.py, drv_reference.py   # vendor files in reference/ (gitignored) -> layout data
│   └── check_*.py, design_calcs.py, export_bom.py, gcpw.py, nfc_coil.py, nfc_round_coil.py, nfc_field.py
├── simulation/                       # ngspice suite S0–S5, smps_loop.py, REPORT.md
├── pin-data/                         # pin map and the DS11929 package data it is checked against
├── bom/                              # BOM (JLCPCB and hand-soldered), passive catalogue, stock check
├── docs/                             # plan, requirements, decisions, design calcs, power map, rf, nfc, drive, layout,
│                                     # design-guide.md, schematic.pdf, board.gif
├── .claude/skills/, .claude/agents/  # hardware-agent-kit (.hardware-agent-kit.json)
├── AGENTS.md                         # agent rules, build commands
├── PROJECT_CONTEXT.md                # design summary and open items
└── .github/workflows/                # hardware checks, kicad-bot, visual diff, release, agent-kit check
```

Generated outputs are gitignored: `review_exports/`, `manufacturing/`, `release/`, `diff/`, `gates/`, `docs/images/`.

---

## Getting started

Open `hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pro` in KiCad 10.

```bash
pip install -r .claude/skills/requirements.txt
```

[AGENTS.md](AGENTS.md) *Build* lists every check, simulation and export command.

The schematic is generated: change `scripts/schgen/design/<sheet>.py`, then run `python3 scripts/schgen/build.py` and
`python3 scripts/schgen/check.py`. After a drawing-only change, run `python3 scripts/schgen/check_equivalence.py HEAD`.

The three vendor copies come from files in the gitignored `reference/` (`docs/rf.md`, `docs/nfc.md`, `docs/drive.md`).

### Review and fabrication

The scripts are the [hardware-agent-kit](https://github.com/gabrielfrasantos/hardware-agent-kit)'s, in
`.claude/skills/` (D-105).

- `export_review.py`: the review package for the `board-reviewer` agent ([.claude/agents/](.claude/agents/)), with
  [docs/design-guide.md](docs/design-guide.md) as its rubric.
- `export_jlcpcb.py`: Gerbers, drill, BOM and CPL for JLCPCB.
- `python3 scripts/export_bom.py`, then `jlc_stock.py`: the BOMs and live stock.

---

## Before ordering

1. Finish Phase 3: routing, DRC clean with schematic parity, the `power-pcb-layout` §7 and `rf-layout` §12 checklists
   ([docs/plan.md](docs/plan.md)).
2. Re-run the stock check for `bom/bom.csv` and `bom/bom_hand.csv`.
3. JLCPCB options (D-036): 4 layers, JLC04161H-7628, 1.6 mm, 1 oz outer / 0.5 oz inner. Check each CPL rotation in
   JLCPCB's preview.
4. Solder the parts in `bom/bom_hand.csv` by hand (D-102, D-103, D-104). Leave the DNP parts off.

---

## Continuous integration

- [`hardware.yml`](.github/workflows/hardware.yml): pin map, schematic rebuilt with no diff, netlist against intent,
  ERC, netlist and library checks, and `scripts/gates.py`.
- [`kicad-bot.yml`](.github/workflows/kicad-bot.yml): [kicad-bot](https://github.com/embedded-pro/kicad-bot) ERC/DRC
  with schematic parity. DRC does not fail the build until the board is routed.
- [`kicad-diff.yml`](.github/workflows/kicad-diff.yml): visual diff of schematic and board on pull requests.
- [`release.yml`](.github/workflows/release.yml): [release-please](https://github.com/googleapis/release-please) from
  Conventional Commits; each release attaches the fabrication bundle.
- [`agents.yml`](.github/workflows/agents.yml): checks the agent kit's files against `.hardware-agent-kit.json`.
- `scripts/install_kicad.sh 10` pins KiCad 10 on GitHub runners.

Third-party actions are pinned to a full commit SHA. CI is a guardrail, not a design review.
