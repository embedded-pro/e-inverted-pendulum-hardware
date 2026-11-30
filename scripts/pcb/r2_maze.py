#!/usr/bin/env python3
"""The first board's MCU escape and routers on r2: ST's pin-30 via, the MCU fan-out, routing passes 1, 3 and 4 (D-070).

    python3 scripts/pcb/r2_maze.py --pin30                  ST's VDD stub and via at U301 pin 30 (one shot)
    python3 scripts/pcb/r2_maze.py --fanout                 mcu_escape.py's fan-out (D-048, one shot)
    python3 scripts/pcb/r2_maze.py --simple                 route_simple.py, pass 1 (D-054)
    python3 scripts/pcb/r2_maze.py --maze --max-length 8    route_maze.py, pass 3 (D-057)
    python3 scripts/pcb/r2_maze.py --maze                   route_maze.py, pass 4 (D-058, D-059)
    python3 scripts/pcb/r2_maze.py --maze --relaxed [--nets REGEX]   pass 5: what is left, with RELAXED limits (D-071)

Those scripts work on board.BOARD, the frozen first board (D-067); their pcbnew stage runs here with board.BOARD and
board.PROJECT set to r2, so the same code routes r2 and the first board's files are never touched. Each step keeps its
own rules (see its script) and is a no-op once it has nothing to do (exit 3).

--pin30 (owner, 2026-11-16, docs/rf.md: "ST's via, as ST does"): ST's L1 stub from U301 pin 30 and its via, copied from
MB1355.PcbDoc (MB1355 rev D-01, net VDD_MCU; ST's frame, mm): three 0.25 mm segments from the pin centre (136.7451,
89.0864) through (136.7451, 88.7019) and (136.7951, 88.6519) to (136.7951, 88.6229), and a 0.3 / 0.2 mm via at
(136.8299, 88.4538), mechanical (-19.121, 101.761), as rf_block.py maps ST's frame. ST goes on from the via on L4 to its
bottom-side cap; ours, C301, is on top, so route_maze joins the via to +3V3. It goes in before the fan-out can take the
spot (on the first board pin 29's fan-out via had, task #86). The stub and via are placed in ST's frame, as the rest of
ST's copied copper is (RF1 leaves pin 31 at ST's point, 17 um from the pad centre on r2); the stub must start on the
pad.
"""

import argparse
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
MCU = "U301"
PIN30 = "30"
PIN30_STUB = ((136.7451, 89.0864), (136.7451, 88.7019), (136.7951, 88.6519), (136.7951, 88.6229))
PIN30_STUB_WIDTH = 0.25
PIN30_VIA = (136.8299, 88.4538)
PIN30_VIA_SIZE = (0.3, 0.2)
# Pass 5 (D-071): the router's limits for the connections passes 3 and 4 left (maze.py: two vias of 0.6 / 0.3 or
# 0.45 / 0.2 mm, a window 4 then 12 mm round the ends, 600 000 expansions; route_maze: 3 tries per island gap). Here
# up to four vias, the board's smallest via too (0.25 / 0.15 mm, the fan-out's, D-048; r2 already has 0.15 mm holes,
# D-049), a third window of 25 mm, five times the expansions and six tries per gap.
RELAXED = {"via_sizes": ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15)), "max_vias": 4, "margins": (4.0, 12.0, 25.0),
           "max_expansions": 3_000_000, "tries_per_gap": 6}
KEEP = []


def pin30():
    import pcbnew
    import board as B
    import rf_block as RF
    B.pcbnew = pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    mcu = next(fp for fp in board.GetFootprints() if fp.GetReference() == MCU)
    pad = next(p for p in mcu.Pads() if p.GetNumber() == PIN30)
    if any(t.GetClass() != "PCB_VIA" and (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd()))
           for t in board.GetTracks() if t.GetNetCode() == pad.GetNetCode()):
        print(f"{MCU} pin {PIN30} has a track: nothing to do")
        sys.exit(3)
    start = RF.to_ours(*PIN30_STUB[0])
    if not pad.HitTest(start):
        sys.exit(f"{MCU} pin {PIN30} is not under ST's stub ({pcbnew.ToMM((start - pad.GetPosition()).EuclideanNorm()):.4f}"
                 f" mm off): ST's stub does not fit")
    points = [RF.to_ours(x, y) for x, y in PIN30_STUB]
    for a, b in zip(points, points[1:]):
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(a)
        track.SetEnd(b)
        track.SetWidth(pcbnew.FromMM(PIN30_STUB_WIDTH))
        track.SetLayer(pcbnew.F_Cu)
        track.SetNet(pad.GetNet())
        board.Add(track)
        KEEP.append(track)
    via = pcbnew.PCB_VIA(board)
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetPosition(RF.to_ours(*PIN30_VIA))
    via.SetWidth(pcbnew.FromMM(PIN30_VIA_SIZE[0]))
    via.SetDrill(pcbnew.FromMM(PIN30_VIA_SIZE[1]))
    via.SetNet(pad.GetNet())
    board.Add(via)
    KEEP.append(via)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(TARGET), board)
    print(f"{MCU} pin {PIN30}: ST's {PIN30_STUB_WIDTH} mm L1 stub ({len(points) - 1} segments) and its "
          f"{PIN30_VIA_SIZE[0]} / {PIN30_VIA_SIZE[1]} mm via at mechanical {RF.board_to_mech(via.GetPosition())}")


def relax(M, RM):
    """Pass 5's router limits (RELAXED): more vias and room for the connections passes 3 and 4 left."""
    M.VIA_SIZES = RELAXED["via_sizes"]
    M.MAX_VIAS = RELAXED["max_vias"]
    M.MAX_EXPANSIONS = RELAXED["max_expansions"]
    RM.TRIES_PER_GAP = RELAXED["tries_per_gap"]
    route = M.Router.route

    def wider(self, a, b, width, *args, **kwargs):
        kwargs.setdefault("margins", RELAXED["margins"])
        return route(self, a, b, width, *args, **kwargs)
    M.Router.route = wider


def only(RM, pattern):
    """route_maze's candidate pairs limited to the nets whose short name matches pattern."""
    candidates = RM.candidates
    regex = re.compile(pattern)

    def chosen(*args, **kwargs):
        return [p for p in candidates(*args, **kwargs) if regex.fullmatch(p[1])]
    RM.candidates = chosen


def use(board):
    """Work on another copy of r2 (a scratch folder holding the whole project), not the repository's."""
    global TARGET, PROJECT
    TARGET = pathlib.Path(board).resolve()
    PROJECT = TARGET.with_suffix(".kicad_pro")


def stage(step, max_length, relaxed=False, nets=None):
    import pcbnew
    import board as B
    B.pcbnew = pcbnew
    B.BOARD, B.PROJECT = TARGET, PROJECT
    if step == "pin30":
        pin30()
    elif step == "fanout":
        import mcu_escape as E
        E.stage("fanout")
    elif step == "simple":
        import route_simple as RS
        RS.stage()
    else:
        import maze as M
        import route_maze as RM
        if relaxed:
            relax(M, RM)
        if nets:
            only(RM, nets)
        RM.stage(max_length, None)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = parser.add_mutually_exclusive_group(required=True)
    steps.add_argument("--pin30", action="store_const", const="pin30", dest="step", help="ST's pin-30 stub and via")
    steps.add_argument("--fanout", action="store_const", const="fanout", dest="step", help="the MCU fan-out")
    steps.add_argument("--simple", action="store_const", const="simple", dest="step", help="routing pass 1")
    steps.add_argument("--maze", action="store_const", const="maze", dest="step", help="routing pass 3 / 4")
    steps.add_argument("--pcbnew-stage", choices=("pin30", "fanout", "simple", "maze"), dest="stage",
                       help=argparse.SUPPRESS)
    parser.add_argument("--max-length", type=float, help="with --maze: only connections up to this length (pass 3)")
    parser.add_argument("--relaxed", action="store_true", help="with --maze: pass 5's limits (RELAXED)")
    parser.add_argument("--nets", help="with --maze: only nets whose short name matches this regular expression")
    parser.add_argument("--board", type=pathlib.Path, help="a scratch copy of r2's folder's board instead of r2's")
    args = parser.parse_args()
    if args.board:
        use(args.board)
    if args.stage:
        stage(args.stage, args.max_length, args.relaxed, args.nets)
        return
    if (args.max_length is not None or args.relaxed or args.nets) and args.step != "maze":
        parser.error("--max-length, --relaxed and --nets go with --maze")
    project = PROJECT.read_bytes()
    if args.step == "fanout":
        import mcu_escape as E
        project = E.add_via_size(project)
    command = [sys.executable, __file__, "--pcbnew-stage", args.step]
    if args.max_length is not None:
        command += ["--max-length", str(args.max_length)]
    if args.relaxed:
        command += ["--relaxed"]
    if args.nets:
        command += ["--nets", args.nets]
    if args.board:
        command += ["--board", str(TARGET)]
    result = subprocess.run(command)
    PROJECT.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode not in (0, 4):
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)
    if result.returncode == 4:
        print("some MCU pins found no fan-out spot (listed above)")


if __name__ == "__main__":
    main()
