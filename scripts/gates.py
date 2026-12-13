#!/usr/bin/env python3
"""The kit's layout gates on the board, as CI runs them (D-105; the kit's synced copy in .claude/skills/).
  - pcb-copper netclasses.py check: every net in a standard class, class values current, tracks at their class width;
  - pcb-design-rules pcb_rules.py check --no-drc: shorts, clearance, routing geometry, teardrops, pours, ground;
  - design-review review.py: the scripted review (decoupling, pull-ups, ratings, ESD, assembly spacing, ...), report
    only: until the owner places the parts parked beside the board (D-100, D-104) and the test pads, every one of them
    is a parts_off_board BLOCKER. Add --fail-on BLOCKER here when they are placed.
Gates that fail today have LIMITS at today's count: a ratchet. CI fails when a count rises; lower the limit when a
fix lands, never raise it without a decision. KiCad's DRC is not run here; kicad-bot runs it.
Reports go to gates/ (gitignored).
Run: python3 scripts/gates.py        (needs shapely, numpy, scipy)
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
BOARD = ROOT / "hardware" / "e-inverted-pendulum" / "e-inverted-pendulum.kicad_pcb"
OUT = ROOT / "gates"

# Ratchet limits: the counts at D-105 (2026-12-11), the board as the owner left it after D-104.
LIMITS = {
    "netclasses": {
        "nets_in_default": 1,             # QWIIC_3V3
        "class_values_stale": 10,         # every class's via at 0.25 / 0.15 mm on purpose (D-097, vias.py --defaults)
        "tracks_below_class_width": 140,  # +5V and other power tracks routed at 0.15-0.25 mm
    },
    "rules": {"acute_corners": 12, "right_angle_corners": 7, "track_junctions": 11, "jogs": 19,
              "zone_unfilled": 2},       # teardrops_disabled 210 -> 0 at D-110: the kit's own limit
}


def gates(name):
    return [arg for k, v in LIMITS[name].items() for arg in ("--gate", f"{k}={v}")]


def main():
    OUT.mkdir(exist_ok=True)
    steps = [
        ("net classes", "pcb-copper/scripts/netclasses.py",
         ["check", str(BOARD), "--report", str(OUT / "netclasses.md"), *gates("netclasses")]),
        ("rules and geometry", "pcb-design-rules/scripts/pcb_rules.py",
         ["check", str(BOARD), "--no-drc", "--report", str(OUT / "rules.md"), "--json", str(OUT / "rules.json"),
          *gates("rules")]),
        ("design review (report only)", "design-review/scripts/review.py",
         [str(BOARD.parent), "--out", str(OUT / "review"), "--skip", "erc,stock"]),
    ]
    failed = []
    for title, script, args in steps:
        print(f"\n=== {title} ({script})", flush=True)
        if subprocess.run([sys.executable, str(SKILLS / script), *args], cwd=ROOT).returncode != 0:
            failed.append(title)
    print("\ngates: " + ("FAIL: " + ", ".join(failed) if failed else "pass") + f"; reports in {OUT.name}/")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
