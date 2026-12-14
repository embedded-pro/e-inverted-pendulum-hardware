# e-inverted-pendulum — Hardware

[![hardware](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/hardware.yml/badge.svg)](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/hardware.yml)
[![kicad-bot](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/kicad-bot.yml/badge.svg)](https://github.com/embedded-pro/e-inverted-pendulum-hardware/actions/workflows/kicad-bot.yml)
[![KiCad](https://img.shields.io/badge/KiCad-10-blue.svg)](https://www.kicad.org/)

<p align="center"><img src="docs/board.gif" alt="The e-inverted-pendulum board, turning" width="360"></p>

Hardware for the [e-inverted-pendulum](https://github.com/embedded-pro/e-inverted-pendulum) two-wheeled self-balancing
robot. The PCB is the robot's chassis: one vertical 4-layer board with two arched ears at the top. It carries the
electronics, the battery and the motor bracket. JLCPCB makes and assembles it (D-036).

This repository holds the KiCad 10 design, the schematic generator and the ngspice suite. The firmware is the
requirement source.

Phases and gates: [docs/plan.md](docs/plan.md). State and open items: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

`docs/board.gif` is a `kicad-cli` render: `python3 scripts/pcb/render.py --gif` makes it again.

## Blocks

- **MCU and radio:** STM32WB55 with BLE. The RF corner is a copy of ST's NUCLEO-WB55 (D-037,
  [docs/rf.md](docs/rf.md)); the printed antenna is in the left ear.
- **Motor drive:** a DRV8711 with four external half-bridges for two MG310 gear motors. The stage is a copy of TI's
  BOOST-DRV8711 (D-040, [docs/drive.md](docs/drive.md)).
- **Power:** a 3S LiPo through a fuse and a back-to-back P-FET power path with soft start. A push button turns the board
  on and the MCU holds it on (D-100). A buck makes +5V and an LDO +3V3.
- **Sensors and storage:** IMU, SPI flash and DRV8711 on one SPI bus (D-074); EEPROM, Qwiic and an NFC tag on I2C3.
  The NFC corner is a copy of ST's X-NUCLEO-NFC01A1 (D-039, [docs/nfc.md](docs/nfc.md)) with our round coil in the
  right ear (D-079).
- **Encoders:** Hall A/B inputs with ESD, an RC filter and Schmitt buffers.
- **UI:** 18 RGB LEDs in two 3 × 3 eyes (D-081) and a status LED.

[docs/architecture.md](docs/architecture.md) has the block diagram, the sheets and the hardware safety chain.

## Documents

| Document | Content |
|---|---|
| [docs/requirements.md](docs/requirements.md) | Hardware requirements, traced to the firmware |
| [docs/firmware-interface.md](docs/firmware-interface.md) | What the firmware must configure for this board |
| [docs/decisions.md](docs/decisions.md) | Decision log (D-xxx) |
| [docs/design-calcs.md](docs/design-calcs.md) | Part values and their sizing (generated) |
| [docs/power-map.md](docs/power-map.md) | Rails, currents, net classes, copper rules |
| [docs/mechanical.md](docs/mechanical.md) | Design frame, outline, chassis, mass |
| [docs/layout.md](docs/layout.md) | Layout rules and open items |
| [simulation/REPORT.md](simulation/REPORT.md) | Simulation results |
| [docs/design-guide.md](docs/design-guide.md) | Review rubric |

## Repository layout

```
hardware/e-inverted-pendulum/   KiCad 10 project: root + 8 sheets, .kicad_pcb, .kicad_dru, project libraries
scripts/schgen/                 schematic generator: design/*.py -> hardware/; config.py holds REV
scripts/pcb/                    pcbnew tools: render.py, silk.py, vias.py, pinout.py
scripts/                        gates.py, title_block.py, check_*.py, design_calcs.py, export_bom.py, RF and NFC tools
simulation/                     ngspice suite S0–S5, smps_loop.py, REPORT.md
pin-data/                       pin map and the package data it is checked against
bom/                            BOMs (JLCPCB and hand-soldered), passive catalogue, stock check
docs/                           requirements, decisions, plan, topic documents
.claude/skills/, .claude/agents/  hardware-agent-kit (.hardware-agent-kit.json)
.github/workflows/              CI
```

Generated outputs are gitignored: `review_exports/`, `manufacturing/`, `release/`, `diff/`, `gates/`, `docs/images/`.

## Getting started

Open `hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pro` in KiCad 10.

```bash
pip install -r .claude/skills/requirements.txt
python3 scripts/schgen/build.py      # after a change in scripts/schgen/design/<sheet>.py
python3 scripts/schgen/check.py      # netlist against intent
python3 simulation/run_all.py        # S0–S5
```

[AGENTS.md](AGENTS.md) *Build* lists every check, simulation and export command. The three vendor copies come from files
in the gitignored `reference/`.

The scripts in `.claude/skills/` are the [hardware-agent-kit](https://github.com/gabrielfrasantos/hardware-agent-kit)'s
(D-105): among them `export_review.py` (the `board-reviewer` agent's package), `export_jlcpcb.py` (fab files) and
`jlc_stock.py` (stock).

## Before ordering

Pass the Phase 3 gate ([docs/plan.md](docs/plan.md)) and run the stock check for both BOMs. Solder the parts in
`bom/bom_hand.csv` by hand.

## Continuous integration

[`.github/workflows/`](.github/workflows/): `hardware.yml` (pin map, schematic rebuild, netlist, ERC, library checks,
`scripts/gates.py`), `kicad-bot.yml` (ERC/DRC with schematic parity), `kicad-diff.yml` (visual diff on pull requests),
`release.yml` (release-please from Conventional Commits, with the fabrication bundle) and `agents.yml` (the agent kit's
files). CI is a guardrail, not a design review.
