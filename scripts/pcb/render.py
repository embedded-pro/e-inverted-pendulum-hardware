#!/usr/bin/env python3
"""Render the board for review (power-pcb-layout s6.4): every copper layer, both sides, a whole-page overview
(board plus the staging area) and a 3D view.

SVGs come from `kicad-cli pcb export svg` (board area only, no drawing sheet) and are rasterised with cairosvg on a
white background. The 3D view uses `kicad-cli pcb render`; parts without installed 3D models show as bare pads.

Run: python3 scripts/pcb/render.py [--out docs/images] [--dpi 300] [--no-3d] [--board other.kicad_pcb] [--views a,b]
(the r2 board, D-066: --board hardware/e-inverted-pendulum-r2/e-inverted-pendulum-r2.kicad_pcb --out docs/images/r2
--views top,placement,overview)
"""

import argparse
import pathlib
import subprocess
import tempfile

import cairosvg

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOARD = ROOT / "hardware" / "e-inverted-pendulum" / "e-inverted-pendulum.kicad_pcb"

VIEWS = {
    "top": "F.Cu,F.SilkS,F.Mask,F.CrtYd,F.Fab,User.Drawings,User.Comments,Edge.Cuts",
    "bottom": "B.Cu,B.SilkS,B.CrtYd,User.Drawings,Edge.Cuts",
    "L1_F.Cu": "F.Cu,Edge.Cuts",
    "L2_In1.Cu": "In1.Cu,Edge.Cuts",
    "L3_In2.Cu": "In2.Cu,Edge.Cuts",
    "L4_B.Cu": "B.Cu,Edge.Cuts",
    "placement": "F.CrtYd,F.Fab,F.SilkS,User.Drawings,User.Comments,Edge.Cuts",
    "overview": "F.CrtYd,F.Fab,User.Drawings,User.Comments,Edge.Cuts",
}
WHOLE_PAGE = {"overview"}
MIRRORED = {"bottom", "L4_B.Cu"}


def render_svg(name, layers, out, dpi, board=BOARD):
    with tempfile.TemporaryDirectory() as tmp:
        svg = pathlib.Path(tmp) / f"{name}.svg"
        command = ["kicad-cli", "pcb", "export", "svg", "-l", layers, "--exclude-drawing-sheet",
                   "--page-size-mode", "0" if name in WHOLE_PAGE else "2", "-o", str(svg), str(board)]
        if name in MIRRORED:
            command.insert(-1, "--mirror")
        subprocess.run(command, check=True, capture_output=True)
        png = out / f"{name}.png"
        cairosvg.svg2png(url=str(svg), write_to=str(png), dpi=dpi, background_color="white")
    return png


def render_3d(out, board=BOARD):
    png = out / "3d_top.png"
    subprocess.run(["kicad-cli", "pcb", "render", "--side", "top", "--width", "1400", "--height", "2000",
                    "--quality", "basic", "--background", "opaque", "-o", str(png), str(board)],
                   check=True, capture_output=True)
    return png


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "docs" / "images")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--no-3d", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD)
    parser.add_argument("--views", help="comma-separated subset of " + ",".join(VIEWS))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    views = {name: VIEWS[name] for name in args.views.split(",")} if args.views else VIEWS
    written = [render_svg(name, layers, args.out, args.dpi, args.board.resolve()) for name, layers in views.items()]
    if not args.no_3d:
        written.append(render_3d(args.out, args.board.resolve()))
    for path in written:
        print(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


if __name__ == "__main__":
    main()
