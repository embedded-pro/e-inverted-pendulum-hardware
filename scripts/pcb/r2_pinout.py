#!/usr/bin/env python3
"""U301's pins on r2, top view: each pin's number, net and port, coloured by the block it serves, over the copper
round the package. Reads only.

    python3 scripts/pcb/r2_pinout.py [--board PATH] [--out FILE]

Default output: docs/images/r2/u301_pins.png. Inside the frame, r2_shots.py's drawing (courtyards, pads, tracks by
layer: F.Cu red, L3 green, B.Cu blue; parts on the back dashed dark blue, seen through the board); C318 outlined.
Outside it, one label per pin on a leader line. The antenna side (pins 18-34, no signal since D-087) is marked.
"""

import argparse
import pathlib
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pcbnew  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import r2_seed  # noqa: E402
import r2_shots as SH  # noqa: E402

MCU = "U301"
WINDOW = 7.0            # mm from U301's centre: the copper shown
LABEL_AT = 8.0          # mm from U301's centre: where the labels start
SPAN = 13.5             # mm from U301's centre: the picture's half-width
ANTENNA_SIDE = range(18, 35)
MARK = "C318"

GROUPS = [               # (name, colour, net pattern); first match wins
    ("RF, HSE crystal", "#7b2cbf", r"^(RF1|HSE_\w+)$"),
    ("supply", "#c0392b", r"^(\+3V3|VDDA)$"),
    ("SMPS", "#795548", r"^(SMPS_\w+|VFBSMPS)$"),
    ("ground", "#5d6d7e", r"^GND$"),
    ("DRV8711", "#ef6c00", r"^DRV_\w+$"),
    ("SPI1: flash, IMU, DRV8711", "#1565c0", r"^(SPI1_\w+|FLASH_NCS|IMU_\w+)$"),
    ("encoders", "#00897b", r"^ENC_\w+$"),
    ("I2C3 (Qwiic, EEPROM)", "#43a047", r"^QWIIC_\w+$"),
    ("NFC tag", "#d4a000", r"^NFC_\w+$"),
    ("LEDs", "#d81b60", r"^LED_\w+$"),
    ("debug, boot, VCP", "#212f3d", r"^(SWDIO|SWCLK|NRST|BOOT0|VCP_\w+)$"),
    ("battery sense", "#827717", r"^VBAT_SENSE$"),
]
FREE = ("free", "#b3b6b7")


def net_of(pad):
    name = pad.GetNetname().split("/")[-1]
    return None if not name or name.startswith("unconnected") else name


def group_of(net):
    if net is None:
        return FREE
    for name, colour, pattern in GROUPS:
        if re.match(pattern, net):
            return name, colour
    return "other", "#000000"


def port_of(pad):
    return pad.GetPinFunction().rsplit("_", 1)[0]


def picture(board, out):
    mcu = board.FindFootprintByReference(MCU)
    cx, cy = mcu.GetPosition().x / 1e6, mcu.GetPosition().y / 1e6
    fig, ax = plt.subplots(figsize=(11, 11), dpi=200)
    per_mm = 11 * 72 / (2 * SPAN)

    window = Rectangle((cx - WINDOW, cy - WINDOW), 2 * WINDOW, 2 * WINDOW, transform=ax.transData)
    first_collection, first_text = len(ax.collections), len(ax.texts)
    SH.draw_parts(ax, board, True)
    SH.draw_copper(ax, board, per_mm)
    for item in ax.collections[first_collection:] + ax.texts[first_text:]:
        item.set_clip_path(window)
    ax.add_patch(Rectangle((cx - WINDOW, cy - WINDOW), 2 * WINDOW, 2 * WINDOW, fill=False, edgecolor="#888888",
                           linewidth=0.6))

    mark = SH.body(board.FindFootprintByReference(MARK))
    if mark:
        ax.add_patch(Rectangle(mark[:2], mark[2], mark[3], fill=False, edgecolor="#00a3a3", linewidth=1.6, zorder=8))
        ax.annotate(f"{MARK} (top, ST's land, D-093)", (mark[0], mark[1] + mark[3] / 2), (cx - WINDOW + 0.3, cy + 5.5),
                    fontsize=6.5, color="#007a7a", zorder=9,
                    arrowprops={"arrowstyle": "-", "color": "#00a3a3", "linewidth": 0.8},
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 0.8})

    used = set()
    for pad in mcu.Pads():
        number = pad.GetNumber()
        if not number.isdigit() or int(number) > 68:
            continue                                   # the exposed pad
        x, y = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
        dx, dy = x - cx, y - cy
        net = net_of(pad)
        group, colour = group_of(net)
        used.add((group, colour))
        w, h = pad.GetBoundingBox().GetWidth() / 1e6, pad.GetBoundingBox().GetHeight() / 1e6
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, facecolor=colour, edgecolor="black", linewidth=0.25,
                               zorder=9))
        if abs(dx) > abs(dy):                          # left or right side: horizontal label
            sx = 1 if dx > 0 else -1
            start, end = (x + sx * w / 2, y), (cx + sx * LABEL_AT, y)
            rotation, ha, va = 0, "left" if sx > 0 else "right", "center"
        else:                                          # top or bottom: vertical label
            sy = 1 if dy > 0 else -1
            start, end = (x, y + sy * h / 2), (x, cy + sy * LABEL_AT)
            rotation, ha, va = 90, "center", "top" if sy > 0 else "bottom"
        ax.plot(*zip(start, end), color=colour, linewidth=0.5, zorder=8)
        near_first = ha == "left" or va == "bottom"    # the pin number next to the package
        text = f"{number}  {net or '—'}  {port_of(pad)}" if near_first else f"{port_of(pad)}  {net or '—'}  {number}"
        ax.text(*end, text, rotation=rotation, ha=ha, va=va, fontsize=6.3, color=colour, zorder=9,
                fontweight="bold" if net else "normal", family="DejaVu Sans Mono")

    antenna = [p for p in mcu.Pads() if p.GetNumber().isdigit() and int(p.GetNumber()) in ANTENNA_SIDE]
    ys = [p.GetPosition().y / 1e6 for p in antenna]
    xs = [p.GetPosition().x / 1e6 for p in antenna]
    ax_x, ax_y = sum(xs) / len(xs), sum(ys) / len(ys)
    side = "top" if ax_y < cy - 1 else "bottom" if ax_y > cy + 1 else "left" if ax_x < cx else "right"
    note = "antenna side, pins 18–34: no signal (D-087)"
    if side in ("top", "bottom"):
        ty = cy + (-1 if side == "top" else 1) * (SPAN - 0.4)
        ax.text(cx, ty, note, ha="center", va="top" if side == "top" else "bottom", fontsize=8, color="#7b2cbf",
                fontweight="bold")
    else:
        tx = cx + (-1 if side == "left" else 1) * (SPAN - 0.4)
        ax.text(tx, cy, note, ha="center", va="center", rotation=90, fontsize=8, color="#7b2cbf", fontweight="bold")

    ax.set_xlim(cx - SPAN, cx + SPAN)
    ax.set_ylim(cy + SPAN, cy - SPAN)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    order = [g[:2] for g in GROUPS] + [FREE, ("other", "#000000")]
    handles = [Line2D([], [], marker="s", linestyle="", markersize=7, color=c, label=n) for n, c in order
               if (n, c) in used]
    handles += [Line2D([], [], color=c, linewidth=2, label=n) for n, c in
                (("F.Cu", "#d9534f"), ("L3 (In2.Cu)", "#3c9d4a"), ("B.Cu", "#3b6fd4"))]
    handles.append(Line2D([], [], color=SH.BACK_COLOUR, linestyle="--", linewidth=1, label="part on the back"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=5, fontsize=7, frameon=False)
    ax.set_title("U301 (STM32WB55RGV6) on r2, top view: pin, net, port", fontsize=10)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a scratch copy of r2's board")
    parser.add_argument("--out", type=pathlib.Path, default=B.ROOT / "docs" / "images" / "r2" / "u301_pins.png")
    args = parser.parse_args()
    picture(pcbnew.LoadBoard(str(args.board.resolve())), args.out)


if __name__ == "__main__":
    main()
