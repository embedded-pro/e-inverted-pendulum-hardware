#!/usr/bin/env python3
"""U301's signal pins that copper does not join to their parts, and r2's open connections by net group (D-073).

    python3 scripts/pcb/r2_reach.py [--board PATH] [--json FILE]     PATH: a scratch copy of r2's folder's board

A signal pin is a U301 pin on a net of pin-data/pinmap.csv, or NRST. For each one: the parts of its net in the pin's
copper island (route_simple.Islands: KiCad's connectivity) and the parts outside it. States:
  - ok: every part of the net is joined to the pin;
  - part: the pin's IC or connector is joined, a resistor, capacitor or test pad is not;
  - short: an IC or connector is not joined (a net with none, BOOT0 or LED_GREEN: any part but a test pad).
Then KiCad's own open connections (kicad-cli DRC, zones refilled in memory), split into the MCU's signals (the pin
map's nets and their *_BUS ends behind a series resistor) and the rest (supplies, ground, the vendor copies' own).
Routing passes are judged per group: a pin map cannot close the second group. Reads only; --json writes the pins and
the missing parts' positions for r2_shots.py.
"""

import argparse
import csv
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import r2_seed  # noqa: E402
import route_simple as RS  # noqa: E402

MCU = "U301"
PINMAP = B.ROOT / "pin-data" / "pinmap.csv"
EXTRA_SIGNALS = {"NRST"}
PASSIVE = ("R", "C", "L", "FB", "TP", "NT")
TEST_PAD = "TP"


def signals():
    with PINMAP.open(encoding="utf-8") as handle:
        return {row["net"] for row in csv.DictReader(handle)} | EXTRA_SIGNALS


def prefix(ref):
    return re.match(r"[A-Z]+", ref).group(0)


def mains(refs):
    main = {r for r in refs if prefix(r) not in PASSIVE}
    return main or {r for r in refs if prefix(r) != TEST_PAD}


def state(parts):
    missing = {ref for ref, joined in parts.items() if not joined}
    if not missing:
        return "ok"
    return "short" if missing & mains(set(parts)) else "part"


def pin_rows(board):
    islands = RS.Islands(board)
    wanted = signals()
    by_net = defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            by_net[pad.GetNetCode()].append(pad)
    rows = []
    numbered = [p for p in board.FindFootprintByReference(MCU).Pads() if p.GetNumber().isdigit()]
    for pad in sorted(numbered, key=lambda p: int(p.GetNumber())):
        net = RS.short(pad.GetNetname())
        if net not in wanted:
            continue
        root = islands.find(RS.uid(pad))
        parts, spots = {}, {}
        for other in by_net[pad.GetNetCode()]:
            ref = other.GetParentFootprint().GetReference()
            if ref == MCU:
                continue
            joined = islands.find(RS.uid(other)) == root
            parts[ref] = parts.get(ref, True) and joined
            spots[ref] = [other.GetPosition().x / 1e6, other.GetPosition().y / 1e6]
        rows.append({"pin": int(pad.GetNumber()), "port": pad.GetPinFunction().rsplit("_", 1)[0], "net": net,
                     "state": state(parts), "at": [pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6],
                     "reached": sorted(r for r, j in parts.items() if j),
                     "missing": {r: spots[r] for r in sorted(parts) if not parts[r]}})
    return rows


def open_connections(board_path):
    with tempfile.TemporaryDirectory() as folder:
        report = pathlib.Path(folder) / "drc.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--severity-error", "--refill-zones", "--format", "json", "-o",
                        str(report), str(board_path)], capture_output=True)
        found = json.loads(report.read_text(encoding="utf-8"))
    nets = Counter()
    for item in found.get("unconnected_items", []):
        names = re.findall(r"\[([^\]]+)\]", item["items"][0]["description"])
        nets[RS.short(names[0]) if names else "?"] += 1
    errors = sum(1 for v in found.get("violations", []) if v["severity"] == "error")
    return nets, errors


def mcu_net(net, wanted):
    return net in wanted or (net.endswith("_BUS") and net[:-4] in wanted)


def report(rows, nets, errors):
    print(f"{'pin':>3}  {'port':5} {'net':12} {'state':5}  reached | missing")
    for row in rows:
        if row["state"] != "ok":
            print(f"{row['pin']:>3}  {row['port']:5} {row['net']:12} {row['state']:5}  "
                  f"{' '.join(row['reached']) or '-'} | {' '.join(row['missing'])}")
    count = Counter(row["state"] for row in rows)
    ics = sum(1 for row in rows if any(prefix(ref) not in PASSIVE for ref in row["missing"]))
    print(f"{len(rows)} signal pins: {count['ok']} reach every part, {count['part']} miss a passive or test pad, "
          f"{count['short']} are short ({ics} of an IC or connector, {count['short'] - ics} of a net's only parts)")
    wanted = signals()
    mcu = {n: c for n, c in nets.items() if mcu_net(n, wanted)}
    rest = {n: c for n, c in nets.items() if n not in mcu}
    for name, group in (("MCU signals", mcu), ("the rest", rest)):
        listed = ", ".join(f"{n} {c}" if c > 1 else n for n, c in sorted(group.items(), key=lambda g: (-g[1], g[0])))
        print(f"open connections, {name}: {sum(group.values())}  ({listed})")
    print(f"open connections: {sum(nets.values())}; DRC errors besides them: {errors}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a scratch copy of r2's board")
    parser.add_argument("--json", type=pathlib.Path, help="write the pins and the missing parts' positions here")
    args = parser.parse_args()
    board_path = args.board.resolve()
    rows = pin_rows(pcbnew.LoadBoard(str(board_path)))
    nets, errors = open_connections(board_path)
    report(rows, nets, errors)
    if args.json:
        args.json.write_text(json.dumps({"board": str(board_path), "pins": rows, "open": dict(nets)}, indent=1) + "\n",
                             encoding="utf-8")


if __name__ == "__main__":
    main()
