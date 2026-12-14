#!/usr/bin/env python3
"""Release DRC gate (D-128): KiCad DRC at error severity, zones refilled, schematic parity, all track errors.

Each DRC error fails the gate, except the types in ACCEPTED. Unconnected items and parity errors always fail.
ACCEPTED types are ratcheted by scripts/gates.py (acute_corners, right_angle_corners, track_junctions).

    python3 scripts/release_drc.py [--kicad-cli PATH]
"""
import argparse
import collections
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb"
# track_angle: the copied vendor tracks keep their corners (D-115); gates.py ratchets the count.
ACCEPTED = {"track_angle"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kicad-cli", default="kicad-cli")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "drc.json"
        subprocess.run([a.kicad_cli, "pcb", "drc", "--format", "json", "--severity-error", "--refill-zones",
                        "--schematic-parity", "--all-track-errors", "-o", str(out), str(BOARD)], check=True)
        rep = json.loads(out.read_text())
    types = collections.Counter(v["type"] for v in rep.get("violations", []))
    failing = {t: n for t, n in types.items() if t not in ACCEPTED}
    unconnected = len(rep.get("unconnected_items", []))
    parity = len(rep.get("schematic_parity", []))
    for t, n in sorted(types.items()):
        print(f"{t:32} {n:5}  {'accepted (D-128)' if t in ACCEPTED else 'FAIL'}")
    print(f"{'unconnected_items':32} {unconnected:5}  {'FAIL' if unconnected else 'ok'}")
    print(f"{'schematic_parity':32} {parity:5}  {'FAIL' if parity else 'ok'}")
    ok = not failing and not unconnected and not parity
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
