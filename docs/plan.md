# Plan: e-inverted-pendulum, rev A

The phases and gates of the board (D-105). Each phase ends at a gate. The owner signs off each gate; the next phase
starts only after the sign-off (AGENTS.md *Workflow*). `$HW` and `$B` are as in AGENTS.md *Build*.

At every gate:
- `python3 $HW/hardware-project/scripts/trace.py` passes (add `--firmware <checkout>`);
- `PROJECT_CONTEXT.md` is current;
- after a design change, the `board-reviewer` verdict: each BLOCKER fixed, each MAJOR fixed or accepted in
  `docs/decisions.md`.

## Gate state

| Phase | State |
|---|---|
| 0: requirements, sizing, mechanics | Signed off, 2026-11-04 |
| 1: schematic | Signed off (date not recorded) |
| 2: simulation | Signed off (date not recorded). S2 fails since D-080: a bench item (`simulation/REPORT.md`) |
| 3: layout | Placement gate signed off, 2026-11-29: "Route as placed" (D-069). Layout gate open: `PROJECT_CONTEXT.md` *Phase and gate* |
| 4: fab and bring-up | Not started |

## Phase 0: requirements, sizing, mechanics

Gate:
- `docs/requirements.md`: one row per firmware `REQ-*` that constrains the hardware; `trace.py` passes.
- S0 sizing (`simulation/sizing.py`, `simulation/REPORT.md` S0): gear ratio, trip, Rsense / ISGAIN / TORQUE, PWM
  ripple against τ_e, encoder edge rate against the timer inputs. Torque margin ≥ 2× for recovery from 10° at 9 V.
- Mechanics and mass budget: `docs/mechanical.md`, `mechanical/mass_budget.csv`.
- Owner review.

## Phase 1: schematic

Rules: `mcu-circuit-design`, `analog-circuit-design`, `power-circuit-design`, `interface-layout`; the datasheets win.

Gate commands, each with exit code 0:

```bash
python3 scripts/check_pinmap.py
python3 scripts/design_calcs.py
python3 scripts/schgen/build.py && python3 scripts/schgen/check.py
python3 scripts/check_netlist.py && python3 scripts/check_library.py
kicad-cli sch erc --severity-all --exit-code-violations hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_sch
python3 $HW/schematic-capture/scripts/library_check.py $B
python3 scripts/export_bom.py && python3 $HW/hardware-project/scripts/jlc_stock.py bom/bom.csv --boards 5
```

Pass: ERC clean; the `mcu-circuit-design` §12 and `analog-circuit-design` §10 checklists done in
`docs/checklists/phase1.md`; every BOM line in stock for 5 boards; owner review.

## Phase 2: simulation

Commands: `python3 simulation/run_all.py` (S0–S5) and `python3 simulation/smps_loop.py`. Values come from the
schematic; a proposed value goes in `simulation/common.PROPOSED` (`circuit-simulation`).

| ID | Question | Pass criterion |
|---|---|---|
| S1 | Power entry: hot plug, switch-on, reverse battery, switch-off while regenerating | Inrush within FET SOA and fuse I²t; reverse leakage < 1 mA and \|V_GS\| < 20 V; VM peak < 24 V with TVS energy within rating |
| S2 | H-bridge and motor: 25 kHz slow decay, trip chopping, full-speed reversal | No shoot-through; switch-node overshoot < 20 % of VM; current ripple per S0; FET T_j < 100 °C; bulk-capacitor ripple current within rating |
| S3 | Bus coupling: VM ripple and sag into the buck input; input-filter stability if a filter is added | No buck UVLO or LDO dropout; filter peak below the buck's input impedance |
| S4 | Logic rails: 5V0 load and line steps, LDO PSRR at f_sw, 3V3 ripple, start-up against BOR | 3V3 ripple at VDDRF inside AN5165 limits (5–15 mV p-p); monotonic ramp |
| S5 | VBAT divider and ADC settling (Monte Carlo); encoder channel at the maximum edge rate; power-up with 5V0 ahead of 3V3 | Settles within the sampling time; under-voltage threshold within ±50 mV/cell at 3σ; A/B phase error < 25 % of a quarter period at maximum speed; no current into MCU pins while 3V3 = 0 |

Gate: every check passes as drawn, or its `PROPOSED` change is in the schematic. `simulation/REPORT.md` lists the
constraints for the firmware. A model that does not run is replaced by an averaged or behavioural one, and the report
says so (`circuit-simulation` §4).

## Phase 3: layout

Rules: AGENTS.md *Layout* and *Domain*; `power-pcb-layout` (the owner places, the agent follows). Deliver in steps, with
per-layer renders (`scripts/pcb/render.py`): support placement, power copper, critical routes, other routes, fills and
DRC.

Layout gate commands, each with exit code 0:

```bash
python3 scripts/gates.py
python3 $HW/pcb-design-rules/scripts/pcb_rules.py check $B --report pcb-quality.md --no-drc \
    --gate acute_corners=6 --gate track_junctions=10 --gate jogs=3                     # D-131; no --allow-unrouted
python3 scripts/release_drc.py                                                         # DRC and parity (D-128)
python3 scripts/pcb/silk.py --check && python3 scripts/pcb/vias.py --check
python3 scripts/title_block.py check && python3 $HW/hardware-project/scripts/revision.py check
python3 $HW/hardware-project/scripts/export_review.py --name e-inverted-pendulum
```

Pass:
- DRC clean with schematic parity, except `track_angle` (D-128);
- the `power-pcb-layout` §7, `rf-layout` §12 and `interface-layout` §2 checklists done in `docs/checklists/phase3.md`;
- JLCPCB's rules (D-036); no via below 0.45 / 0.30 mm (D-134, `scripts/pcb/vias.py --check`);
- the `board-reviewer` verdict; owner review.

## Phase 4: fab and bring-up

Commands, each with exit code 0:

```bash
python3 scripts/export_bom.py
python3 $HW/hardware-project/scripts/jlc_stock.py bom/bom.csv --boards 5
python3 $HW/hardware-project/scripts/jlc_stock.py bom/bom_hand.csv --boards 5
python3 $HW/hardware-project/scripts/export_jlcpcb.py --name e-inverted-pendulum
```

Before the order: rotations checked in JLC's viewer; the fab's DFM report reviewed; order options as designed (D-008:
stack-up, inner copper; no impedance control, D-135; `docs/cost.md`); thin-stock parts reserved. Order 5 PCBs, 2–3 assembled.

Bring-up in `docs/bringup.md`, in this order:
1. Bench supply 12 V at 100 mA, then the rails.
2. SWD; HSE start (no LSE, D-082).
3. HSE trim with a counter, stored in OTP (AN5042).
4. BLE advertising and RSSI.
5. MPU-6500 WHO_AM_I and DRV8711 register read-back (REQ-SYS-003).
6. Motors at low Itrip.
7. Encoder sign (REQ-ODOM-003).
8. Flash JEDEC ID; erase, program, verify.
9. Antenna S11, then VNA tuning of the pi network with battery and motors fitted.
10. Thermal soak.
11. Tri-state on tilt > 35° (REQ-SAFE-002).
12. The bench items in `simulation/REPORT.md`, `docs/rf.md` and `docs/nfc.md`.

Gate: each `HW-*` row verified by B closed in `docs/bringup.md` (no `trace.py` bring-up warning); owner sign-off.

## Firmware follow-ups

`docs/firmware-interface.md` *Open items* lists them.

## Remaining open points

1. Encoder line count: 13 PPR is an ASSUMPTION. Count it at bring-up (`docs/firmware-interface.md`).
