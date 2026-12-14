#!/usr/bin/env python3
"""No via below 0.45 / 0.30 mm: the smallest via JLCPCB builds without a surcharge (D-134).

    python3 scripts/pcb/vias.py --check    [--board PATH]     reads only; exit 1 if a via is too small
    python3 scripts/pcb/vias.py --defaults [--project PATH]   repeatable

--check:    the vias by size (diameter / drill mm), and each via below DIAMETER or DRILL. The D-097 shrink and its
            check are in git history (D-105).
--defaults: every net class's via and the board's via list at 0.45 / 0.30 mm in the .kicad_pro, so that a via placed in
            KiCad is the smallest free one by default. The kit's netclasses.py apply and pcb_rules.py apply --netclasses
            put the classes' vias back to 0.6 / 0.3 mm: run --defaults after either.

Sizes: JLCPCB charges for via holes below 0.30 mm (pcb-design-rules skill, profiles/jlcpcb.json). The quote of issue
#17 shows the charge: $35.97 for the via size, plus the 4-wire Kelvin test and TG155 that it forces. 0.45 mm gives a
0.075 mm annular ring, above JLCPCB's 0.05 mm minimum; the profile's 0.15 mm larger-than-the-hole rule holds. Current:
about 1 A per 0.3 mm drill via (power-pcb-layout s3.5).
"""

import argparse
import collections
import json
import pathlib
import sys

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

mm = pcbnew.ToMM
DIAMETER, DRILL = 0.45, 0.3            # mm, JLCPCB's smallest via without a surcharge (D-134)
EPS = 1e-4                             # mm


def size(v):
    return round(mm(v.GetWidth(pcbnew.F_Cu)), 3), round(mm(v.GetDrillValue()), 3)


def where(v):
    return f"({mm(v.GetPosition().x) - 100:.2f}, {150 - mm(v.GetPosition().y):.2f})"


def check(board):
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    print(f"{len(vias)} vias; by size (diameter / drill mm): {sorted(collections.Counter(map(size, vias)).items())}")
    small = [v for v in vias if size(v)[0] < DIAMETER - EPS or size(v)[1] < DRILL - EPS]
    for v in small:
        print(f"   below {DIAMETER} / {DRILL} mm: {v.GetNetname()} {size(v)} at {where(v)}")
    print(f"below {DIAMETER} / {DRILL} mm: {len(small)}")
    return 1 if small else 0


def defaults(project):
    data = json.loads(project.read_text())
    classes = data["net_settings"]["classes"]
    changed = 0
    for c in classes:
        if (c.get("via_diameter"), c.get("via_drill")) != (DIAMETER, DRILL):
            c["via_diameter"], c["via_drill"] = DIAMETER, DRILL
            changed += 1
    ds = data["board"]["design_settings"]
    if ds.get("via_dimensions") != [{"diameter": DIAMETER, "drill": DRILL}]:
        ds["via_dimensions"] = [{"diameter": DIAMETER, "drill": DRILL}]
        changed += 1
    if not changed:
        print(f"--defaults: every class and the via list are at {DIAMETER} / {DRILL} mm already")
        return
    project.write_text(json.dumps(data, indent=2) + "\n")
    print(f"--defaults: {project.name}: {len(classes)} classes and the via list at {DIAMETER} / {DRILL} mm "
          f"({changed} entries changed)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    step = parser.add_mutually_exclusive_group(required=True)
    step.add_argument("--check", action="store_true")
    step.add_argument("--defaults", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=common.BOARD, help="the board, or a copy of it")
    parser.add_argument("--project", type=pathlib.Path, default=common.PROJECT, help="the .kicad_pro, or a copy of it")
    args = parser.parse_args()
    if args.defaults:
        defaults(args.project.resolve())
        return 0
    return check(pcbnew.LoadBoard(str(args.board.resolve())))


if __name__ == "__main__":
    sys.exit(main())
