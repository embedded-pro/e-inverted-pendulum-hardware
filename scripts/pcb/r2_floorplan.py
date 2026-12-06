#!/usr/bin/env python3
"""r2's floor plan seen from U301: where each signal's pin faces and where its part lies (D-073).

    python3 scripts/pcb/r2_floorplan.py --study [--board PATH]     prints Markdown; reads only

For each U301 signal pin (r2_reach.signals: the pin map's nets and NRST):
  - side: the package side the pin is on, in the board's frame (N is towards the antenna tab);
  - to: the parts the signal goes to, its net's ICs and connectors; where the net ends in a series resistor, the parts
    on the resistor's far net (the *_BUS nets), unless that net is a supply;
  - bearing: the compass direction from U301's centre to those parts' pads (0 = N, 90 = E), and the distance;
  - off: the angle between the pin's outward direction and the line from the pin to the parts. Over OFF_SIDE the pin
    leaves on the wrong side: its track has to turn round the package.
Then the pin-order score: the most signals that can leave in the order of their pins without one crossing another (the
longest run of pins, round the package, whose bearings turn the same way). It is a proxy for crossings, not a routing
result. Then the free GPIO by side, the plugin's placement metrics (scripts/plugin.py, $HW honoured) and a block map.
"""

import argparse
import json
import math
import pathlib
import subprocess
import sys
from collections import Counter, defaultdict

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import r2_reach  # noqa: E402
import r2_seed  # noqa: E402
import route_simple as RS  # noqa: E402

MCU = r2_reach.MCU
OFF_SIDE = 90.0
SUPPLIES = {"GND", "+3V3", "+5V", "VBAT", "VDDA"}
SIDES = {"N": (0.0, -1.0), "E": (1.0, 0.0), "S": (0.0, 1.0), "W": (-1.0, 0.0)}
CELL = (2.0, 4.0)
BLOCKS = (("M", ("U301",)), ("A", ("AE401",)), ("N", ("AE801", "U803")), ("J", ("J301",)), ("I", ("U701",)),
          ("F", ("U702",)), ("L", tuple(f"D{n}" for n in range(802, 814))),
          ("D", ("U501", "Q501", "Q502", "Q503", "Q504")), ("B", ("U201", "U202", "L201")),
          ("P", ("J101", "F101", "Q101")), ("S", ("SW101",)), ("Q", ("J801",)), ("E", ("J601", "J602")))
LEGEND = ("M U301, A antenna, N NFC coil and tag, J J301 debug, I IMU, F flash, L RGB LEDs, D DRV8711 and bridges, "
          "B buck and LDO, P power entry, S switch, Q Qwiic, E motor and encoder connectors")


def xy(point):
    return point.x / 1e6, point.y / 1e6


def compass(dx, dy):
    return math.degrees(math.atan2(dx, -dy)) % 360.0


def side_of(dx, dy):
    if abs(dx) > abs(dy):
        return "E" if dx > 0 else "W"
    return "S" if dy > 0 else "N"


def far_parts(pad, by_net):
    """The ICs and connectors a pin's signal reaches: on its net, or behind a series resistor on it."""
    refs = defaultdict(list)
    for other in by_net[pad.GetNetCode()]:
        ref = other.GetParentFootprint().GetReference()
        if ref != MCU:
            refs[ref].append(other)
    direct = {r: p for r, p in refs.items() if r2_reach.prefix(r) not in r2_reach.PASSIVE}
    if direct:
        return direct
    behind = {}
    for ref, pads in refs.items():
        if r2_reach.prefix(ref) != "R":
            continue
        for far in pads[0].GetParentFootprint().Pads():
            if far.GetNetCode() == pad.GetNetCode() or RS.short(far.GetNetname()) in SUPPLIES:
                continue
            for other in by_net[far.GetNetCode()]:
                name = other.GetParentFootprint().GetReference()
                if r2_reach.prefix(name) not in r2_reach.PASSIVE:
                    behind.setdefault(name, []).append(other)
    return behind or {r: p for r, p in refs.items() if r2_reach.prefix(r) != r2_reach.TEST_PAD}


def pin_rows(board):
    mcu = board.FindFootprintByReference(MCU)
    cx, cy = xy(mcu.GetPosition())
    wanted = r2_reach.signals()
    by_net = defaultdict(list)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            by_net[pad.GetNetCode()].append(pad)
    rows, free = [], []
    for pad in sorted((p for p in mcu.Pads() if p.GetNumber().isdigit()), key=lambda p: int(p.GetNumber())):
        px, py = xy(pad.GetPosition())
        side = side_of(px - cx, py - cy)
        port = pad.GetPinFunction().rsplit("_", 1)[0]
        if pad.GetNetname().startswith("unconnected-") and port[:1] == "P":
            free.append((side, port, int(pad.GetNumber())))
        net = RS.short(pad.GetNetname())
        if net not in wanted:
            continue
        parts = far_parts(pad, by_net)
        spots = [xy(p.GetPosition()) for pads in parts.values() for p in pads]
        tx, ty = sum(s[0] for s in spots) / len(spots), sum(s[1] for s in spots) / len(spots)
        nx, ny = SIDES[side]
        cosine = ((tx - px) * nx + (ty - py) * ny) / math.hypot(tx - px, ty - py)
        off = math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
        rows.append({"pin": int(pad.GetNumber()), "port": port, "net": net, "side": side, "to": sorted(parts),
                     "ring": compass(px - cx, py - cy), "bearing": compass(tx - cx, ty - cy),
                     "distance": math.hypot(tx - cx, ty - cy), "off": off})
    return rows, free


def in_order(rows):
    """The most signals whose bearings turn the same way as their pins round the package (non-crossing)."""
    ring = sorted(rows, key=lambda r: r["ring"])
    best = []
    for start in range(len(ring)):
        turned = ring[start:] + ring[:start]
        values = [(r["bearing"] - turned[0]["bearing"]) % 360.0 for r in turned]
        runs = [[0]]
        for k in range(1, len(values)):
            fits = [run for run in runs if values[run[-1]] <= values[k]]
            runs.append(max(fits, key=len) + [k])
        longest = max(runs, key=len)
        if len(longest) > len(best):
            best = [turned[k]["pin"] for k in longest]
    return best


def metrics(board_path):
    command = [sys.executable, str(B.ROOT / "scripts" / "plugin.py"), "pcb-placement", "placement_metrics.py",
               str(board_path), "--json"]
    result = subprocess.run(command, capture_output=True, text=True)
    return json.loads(result.stdout) if result.stdout.strip().startswith("{") else {}


def block_map(board):
    edge = board.GetBoardEdgesBoundingBox()
    x0, y0, x1, y1 = edge.GetX() / 1e6, edge.GetY() / 1e6, edge.GetRight() / 1e6, edge.GetBottom() / 1e6
    cols, rows = math.ceil((x1 - x0) / CELL[0]), math.ceil((y1 - y0) / CELL[1])
    grid = [["."] * cols for _ in range(rows)]
    for letter, refs in BLOCKS:
        for ref in refs:
            fp = board.FindFootprintByReference(ref)
            if fp is None:
                continue
            box = fp.GetBoundingBox(False)
            left, right = (int((v / 1e6 - x0) // CELL[0]) for v in (box.GetX(), box.GetRight()))
            top, bottom = (int((v / 1e6 - y0) // CELL[1]) for v in (box.GetY(), box.GetBottom()))
            for j in range(max(0, top), min(rows - 1, bottom) + 1):
                for i in range(max(0, left), min(cols - 1, right) + 1):
                    grid[j][i] = letter
    return ["".join(line) for line in grid]


def study(board_path):
    board = pcbnew.LoadBoard(str(board_path))
    rows, free = pin_rows(board)
    print("| pin | port | signal | side | to | bearing | mm | off |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        flag = " **off**" if r["off"] > OFF_SIDE else ""
        print(f"| {r['pin']} | {r['port']} | {r['net']} | {r['side']} | {' '.join(r['to'])} | {r['bearing']:.0f}° | "
              f"{r['distance']:.0f} | {r['off']:.0f}°{flag} |")
    sides = Counter(r["side"] for r in rows)
    off = [r for r in rows if r["off"] > OFF_SIDE]
    south_east = sum(1 for r in rows if 90.0 <= r["bearing"] <= 180.0)
    ordered = in_order(rows)
    print()
    print(f"- Signal pins by side: " + ", ".join(f"{s} {sides[s]}" for s in "NESW") + f" ({len(rows)}).")
    print(f"- Parts between east and south of {MCU}: {south_east} of {len(rows)}.")
    print(f"- Pins that leave on the wrong side (off over {OFF_SIDE:.0f}°): {len(off)} of {len(rows)}: "
          + ", ".join(f"{r['net']} ({r['side']})" for r in off) + ".")
    print(f"- Pin-order score: {len(ordered)} of {len(rows)} signals can leave in pin order without crossing.")
    print("- Free GPIO: " + "; ".join(f"{s}: " + ", ".join(f"{port} ({pin})" for side, port, pin in free if side == s)
                                      for s in "NESW" if any(side == s for side, _, _ in free)) + ".")
    found = metrics(board_path)
    if found:
        keys = ("ratsnest_mm", "crossings", "decap_median_mm", "decap_p90_mm", "decap_max_mm", "overlaps",
                "parts_off_board")
        print("- Placement metrics: " + ", ".join(f"{k} {found[k]}" for k in keys if k in found) + ".")
    print()
    print("```text")
    for line in block_map(board):
        print(line)
    print("```")
    print(f"One cell is {CELL[0]:.0f} mm wide and {CELL[1]:.0f} mm high. {LEGEND}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--study", action="store_true", help="print the study (Markdown)")
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a scratch copy of r2's board")
    args = parser.parse_args()
    if not args.study:
        parser.error("nothing to do without --study")
    study(args.board.resolve())


if __name__ == "__main__":
    main()
