#!/usr/bin/env python3
"""r2's L1 / L4 ground fills and their 5 mm stitching to the L2 plane: gnd_fills.py's work on r2 (D-061, D-069).

    python3 scripts/pcb/r2_fill.py --apply [--board PATH]     PATH: a scratch copy of r2's folder's board

The same fills, settings and rules as the first board (gnd_fills.py): L1_GND and L4_GND over the outline at the lowest
priority, outside the copies' own areas and the keep-outs; 0.3 / 0.6 mm stitching vias on a 5 mm lattice (not in ST's
RF strip, the NFC area or L3's VBAT corridor); one GND via per cut-off piece of TI's GND fills; islands removed. Run it
after the routing (r2_route.py), so the fills flow round the tracks. One shot: a no-op once both fills are on r2.

    python3 scripts/pcb/r2_fill.py --islands [--board PATH]

One GND via in each piece of a ground fill on L1 / L4 that later routing cut off from the L2 plane (D-073): every
ground zone, ours and the copies', with the widest of ISLAND_VIAS that fits (JLCPCB's 0.6 / 0.3, then 0.45 / 0.2, then
the fan-out's 0.25 / 0.15). A piece with no room for a via stays open and is counted. Repeatable: a no-op once no piece
is cut off.
"""

import argparse
import pathlib
import subprocess
import sys

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gnd_fills as F  # noqa: E402
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
ISLAND_VIAS = ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15))


def use(board):
    global TARGET, PROJECT
    TARGET = pathlib.Path(board).resolve()
    PROJECT = TARGET.with_suffix(".kicad_pro")


def stage():
    F.B.BOARD = TARGET
    F.stage()


def islands_stage():
    F.B.BOARD = TARGET
    board = pcbnew.LoadBoard(str(TARGET))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    names = tuple(sorted({z.GetZoneName() for z in board.Zones()
                          if not z.GetIsRuleArea() and z.GetNetname() == "GND"}))
    before = len(F.cut_off(board, names))
    added = F.repair_islands(board, names, ISLAND_VIAS) if before else 0
    if not added:
        print(f"{before} cut-off ground pieces, none with room for a via" if before else "no cut-off ground piece")
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    left = F.cut_off(board, names)
    print(f"{before} cut-off ground pieces: {added} vias added; {len(left)} left"
          + (": " + ", ".join(sorted({name for name, _, _ in left})) if left else ""))
    pcbnew.SaveBoard(str(TARGET), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="add r2's ground fills and stitching (one shot)")
    parser.add_argument("--islands", action="store_true", help="one GND via per cut-off ground piece (repeatable)")
    parser.add_argument("--pcbnew-stage", choices=("apply", "islands"), help=argparse.SUPPRESS)
    parser.add_argument("--board", type=pathlib.Path, help="a scratch copy of r2's folder's board instead of r2's")
    args = parser.parse_args()
    if args.board:
        use(args.board)
    if args.pcbnew_stage:
        (stage if args.pcbnew_stage == "apply" else islands_stage)()
        return
    if args.apply == args.islands:
        parser.error("give one of --apply, --islands")
    project = PROJECT.read_bytes()
    command = [sys.executable, __file__, "--pcbnew-stage", "apply" if args.apply else "islands"]
    command += ["--board", str(TARGET)] if args.board else []
    result = subprocess.run(command)
    PROJECT.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
