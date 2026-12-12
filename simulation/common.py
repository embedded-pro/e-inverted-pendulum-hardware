"""Shared helpers: operating assumptions, schematic values, ngspice runs, result writing and plotting.

Values and runs go through the kit's circuit-simulation scripts (.claude/skills/circuit-simulation/scripts):
kicad_values.Design reads the board's schematic, spice.run drives ngspice. PROPOSED holds candidate changes
({ref: value}) that get() applies on top of the schematic.
"""

import json
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
RESULTS = ROOT / "results"
PLOTS = ROOT / "plots"
WORK = ROOT / "work"
MODELS = ROOT / "models"
BOARD = ROOT.parent / "hardware" / "e-inverted-pendulum"   # the schematic schgen builds (D-105)

sys.path.insert(0, str(ROOT.parent / ".claude" / "skills" / "circuit-simulation" / "scripts"))
import kicad_values as KV  # noqa: E402
import spice as SPICE  # noqa: E402

DESIGN = KV.Design(BOARD)
PROPOSED = DESIGN.proposed


def get(ref):
    """A part's value from the schematic, or from PROPOSED; a DNP part raises."""
    return DESIGN.get(ref)


def values():
    """{ref: {value, raw, dnp, fields}} as drawn."""
    return DESIGN.table


def run(name, netlist, vectors, analysis, pspice=False, timeout=600):
    """One ngspice run in work/<name>; {"x": scale, vector: array}."""
    return SPICE.run(name, netlist, vectors, analysis, work=WORK, pspice=pspice, timeout=timeout)


def include(*names):
    return SPICE.include(MODELS, *names)

ASSUMPTIONS = {
    "battery_r_int": {"nominal": 0.060, "worst": 0.150, "source": "ASSUMPTION 3S 1000 mAh LiPo pack: 60 mOhm new, 150 mOhm cold/aged"},
    "battery_loop_l": {"value": 150e-9, "source": "ASSUMPTION ~15 cm XT30 lead pair"},
    "fuse_r": {"value": 0.035, "source": "1206FA-4A cold resistance 0.035 Ohm typ"},
    "mlcc_10u_bus_at_12v": {"value": 5e-6, "source": "ASSUMPTION 10 uF VBAT MLCCs (C201 / C202 / C502 / C505, Samsung "
                             "CL31A106KBHNNNE 50 V 1206 since D-068) at -50 % at 12.6 V: conservative at 25 % of the "
                             "rating; Samsung's per-part DC-bias curve not reachable (2026-11-29)"},
    "mlcc_22u_25v_at_5v": {"value": 13e-6, "source": "ASSUMPTION CL21A226MAQNNNE DC-bias ~-40 % at 5 V"},
    "motor_r": {"value": 3.7, "source": "S0: 7.4 V / 2.0 A stall (MG310, D-027; stall current ASSUMPTION)"},
    "motor_l": {"value": 1.0e-3, "source": "ASSUMPTION 1 mH (S0); measure at bring-up"},
    "motor_ke": {"value": 0.00609, "source": "S0 motor constant (MG310)"},
    "logic_power": {"value": 4.74, "source": "docs/architecture.md: 5 V x 0.806 A / 0.85 (18 RGB LEDs at full white, D-035, "
                    "D-081; the AMS1117's I_Q and minimum load and the LED shifter's pull-up, D-104)"},
}


def save(name, payload):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(payload, indent=2, default=float) + "\n", encoding="utf-8")


def figure(rows, title):
    fig, axes = plt.subplots(rows, 1, figsize=(8, 2.2 * rows + 0.6), sharex=True)
    if rows == 1:
        axes = [axes]
    axes[0].set_title(title)
    return fig, axes


def finish(fig, name):
    PLOTS.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(PLOTS / f"{name}.png", dpi=110)
    plt.close(fig)
