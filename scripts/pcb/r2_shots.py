#!/usr/bin/env python3
"""Pictures of which U301 signal pins reach their parts on r2 (r2_reach.py), drawn over the parts and the copper.

    python3 scripts/pcb/r2_shots.py [--board PATH] [--out DIR] [--name NAME]

Two PNGs in DIR (default docs/images/r2): NAME_board.png, the whole board, and NAME_mcu.png, U301 and ZOOM mm round it.
Drawn from the board itself (matplotlib), top view: courtyards grey, pads dark, tracks by layer (F.Cu red, L3 green,
B.Cu blue), vias as dots. A part on the back has a dashed dark-blue outline and dark-blue pads, seen through the board. A U301 pin is green when copper joins it to every part of its net, orange when only a
passive or a test pad is left, red when its IC or connector is not reached; a red or orange dashed line runs from the
pin to each part it misses, with the net's name at the part. Reads only.
"""

import argparse
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pcbnew  # noqa: E402
from matplotlib.collections import LineCollection, PatchCollection  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import r2_reach  # noqa: E402
import r2_seed  # noqa: E402

ZOOM = 18.0
LAYER_COLOURS = {pcbnew.F_Cu: "#d9534f", pcbnew.In2_Cu: "#3c9d4a", pcbnew.B_Cu: "#3b6fd4"}
STATE_COLOURS = {"ok": "#1a9c3c", "part": "#f08c00", "short": "#e01b24"}
BACK_COLOUR = "#1f3f8f"
SIZE_INCHES = 10.0


def box(item):
    b = item.GetBoundingBox()
    return b.GetX() / 1e6, b.GetY() / 1e6, b.GetWidth() / 1e6, b.GetHeight() / 1e6


def body(fp):
    court = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    if court.OutlineCount() == 0:
        return None
    b = court.BBox()
    return b.GetX() / 1e6, b.GetY() / 1e6, b.GetWidth() / 1e6, b.GetHeight() / 1e6


def draw_parts(ax, board, labels):
    bodies, pads, back_bodies, back_pads = [], [], [], []
    for fp in board.GetFootprints():
        back = fp.IsFlipped()
        outline = body(fp)
        if outline:
            (back_bodies if back else bodies).append(Rectangle(outline[:2], outline[2], outline[3]))
            if labels:
                ax.text(outline[0] + outline[2] / 2, outline[1] + outline[3] / 2, fp.GetReference(), fontsize=4,
                        ha="center", va="center", color=BACK_COLOUR if back else "#555555", clip_on=True,
                        zorder=7 if back else None)
        (back_pads if back else pads).extend(Rectangle(box(p)[:2], box(p)[2], box(p)[3])
                                             for p in fp.Pads() if p.GetNumber())
    ax.add_collection(PatchCollection(bodies, facecolor="#eeeeee", edgecolor="#999999", linewidth=0.4))
    ax.add_collection(PatchCollection(pads, facecolor="#777777", edgecolor="none", alpha=0.6))
    ax.add_collection(PatchCollection(back_pads, facecolor=BACK_COLOUR, edgecolor="none", alpha=0.45, zorder=6))
    ax.add_collection(PatchCollection(back_bodies, facecolor="none", edgecolor=BACK_COLOUR, linewidth=0.6,
                                      linestyle=(0, (3, 2)), zorder=6))


def draw_copper(ax, board, per_mm):
    for layer, colour in LAYER_COLOURS.items():
        lines, widths = [], []
        for t in board.GetTracks():
            if t.GetClass() != "PCB_VIA" and t.GetLayer() == layer:
                lines.append([(t.GetStart().x / 1e6, t.GetStart().y / 1e6), (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)])
                widths.append(max(0.3, t.GetWidth() / 1e6 * per_mm))
        ax.add_collection(LineCollection(lines, linewidths=widths, colors=colour, alpha=0.55, capstyle="round"))
    vias = [Circle((t.GetPosition().x / 1e6, t.GetPosition().y / 1e6), t.GetWidth(pcbnew.F_Cu) / 2e6)
            for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    ax.add_collection(PatchCollection(vias, facecolor="#444444", edgecolor="none", alpha=0.7))


def draw_reach(ax, rows, per_mm):
    for row in rows:
        colour = STATE_COLOURS[row["state"]]
        ax.add_patch(Circle(row["at"], 0.22, facecolor=colour, edgecolor="black", linewidth=0.3, zorder=5))
        for ref, at in row["missing"].items():
            ax.plot([row["at"][0], at[0]], [row["at"][1], at[1]], color=colour, linewidth=max(0.6, 0.1 * per_mm),
                    linestyle=(0, (4, 2)), zorder=4)
            ax.text(at[0], at[1], f"{row['net']} > {ref}", fontsize=5.5, color=colour, zorder=6, clip_on=True,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.75, "pad": 0.6})


def picture(board, rows, window, labels, title, path):
    x0, y0, x1, y1 = window
    height = SIZE_INCHES * (y1 - y0) / (x1 - x0)
    fig, ax = plt.subplots(figsize=(SIZE_INCHES, height), dpi=220)
    per_mm = SIZE_INCHES * 72 / (x1 - x0)
    draw_parts(ax, board, labels)
    draw_copper(ax, board, per_mm)
    draw_reach(ax, rows, per_mm)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9)
    ax.tick_params(labelsize=6)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a scratch copy of r2's board")
    parser.add_argument("--out", type=pathlib.Path, default=B.ROOT / "docs" / "images" / "r2")
    parser.add_argument("--name", default="reach")
    args = parser.parse_args()
    board = pcbnew.LoadBoard(str(args.board.resolve()))
    rows = r2_reach.pin_rows(board)
    short = sum(1 for row in rows if row["state"] == "short")
    title = f"{args.name}: {short} of {len(rows)} U301 signal pins do not reach their part"
    edge = board.GetBoardEdgesBoundingBox()
    whole = (edge.GetX() / 1e6 - 2, edge.GetY() / 1e6 - 2, edge.GetRight() / 1e6 + 2, edge.GetBottom() / 1e6 + 2)
    centre = board.FindFootprintByReference(r2_reach.MCU).GetPosition()
    cx, cy = centre.x / 1e6, centre.y / 1e6
    args.out.mkdir(parents=True, exist_ok=True)
    picture(board, rows, whole, False, title, args.out / f"{args.name}_board.png")
    picture(board, rows, (cx - ZOOM, cy - ZOOM, cx + ZOOM, cy + ZOOM), True, title, args.out / f"{args.name}_mcu.png")


if __name__ == "__main__":
    main()
