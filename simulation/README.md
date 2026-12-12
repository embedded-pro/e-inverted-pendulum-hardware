# Simulation suite

Built per the `circuit-simulation` skill. Results land in `results/` and plots in `plots/`.
Raw simulator output goes to `work/`, which is gitignored. Findings are in `REPORT.md`.

| ID | Script | Question | Status |
|---|---|---|---|
| S0 | `sizing.py` | Gear ratio, current trip, PWM ripple, encoder rate (Python model, no SPICE) | done |
| S1 | `power_entry.py` | Inrush, hot plug, reverse battery, regeneration at switch-off | done (2 fixes) |
| S2 | `bridge.py` | H-bridge switching, phase-node limits, FET losses | done (1 fix) |
| S3 | `bus.py` | Bus ripple, battery sag, UVLO margins | done |
| S4 | `rails.py` | Buck and AMS1117-3.3 LDO by datasheet equations (D-104) | done (buck dynamics, 3V3 ripple at 25 kHz: bench) |
| S5 | `analog.py` | VBAT ADC settling and accuracy, encoder edges | done |
| S6 | `smps_loop.py` | U301's SMPS input loop: the SMPS parts on ST's lands with ST's vias at 0.25 / 0.15 (D-097) and at ST's 0.3 / 0.2 (D-096), C318 on ST's land with our vias (D-093) and on the back (D-090), against ST's MB1355 (partial-inductance sum, no SPICE) | done (0.74 × ST's) |

Requirements: Python 3 with numpy ≥ 2 (`np.trapezoid`), scipy and matplotlib; ngspice ≥ 42 for S1–S5.
`fetch_models.py` fetches TI's TLV75533P and TPS62933P models (TI copyright, not committed); no script uses them
since D-104 (the LDO is an AMS1117-3.3, which has no vendor model), it stays for the record.

```bash
python3 simulation/run_all.py
```

Models: `models/devices.lib` (our datasheet-derived MOSFET, TVS, zener, Schottky and capacitor models).
