#!/usr/bin/env python3
"""Render the board for review (power-pcb-layout s6.4): every copper layer, both sides, a whole-page overview
(board plus the staging area) and a 3D view; or, with --gif, the board turning once round its axis (README).

SVGs come from `kicad-cli pcb export svg` (board area only, no drawing sheet) and are rasterised with cairosvg on a
white background. The 3D views use `kicad-cli pcb render`. The PNGs go to docs/images/, which git ignores (D-105).

    python3 scripts/pcb/render.py [--out docs/images] [--dpi 300] [--no-3d] [--board other.kicad_pcb] [--views a,b]
    python3 scripts/pcb/render.py --gif [docs/board.gif] [--frames 72] [--size 480x640] [--fps 12]

--gif renders a copy of the board: parts outside the board outline (the staging area, the mechanical parts beside
it) are left out, and the parts' 3D models come from KiCad's library at MODELS_REF, fetched once into
.cache/kicad-3dmodels/ (gitignored). Footprints whose model the library does not have get the nearest one
(SUBSTITUTES; for the picture only). The board stands as it does on the robot, ears up, leaned back TILT degrees;
each frame turns it 360 / frames degrees more round the vertical, on a flat background, so its front and back both
show. Pillow joins the frames into one looping GIF with one shared palette.
"""

import argparse
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOARD = ROOT / "hardware" / "e-inverted-pendulum" / "e-inverted-pendulum.kicad_pcb"
GIF = ROOT / "docs" / "board.gif"
MODELS = ROOT / ".cache" / "kicad-3dmodels"
MODELS_REF = "10.0.0"   # KiCad's 3D library tag (gitlab.com/kicad/libraries/kicad-packages3D)
MODELS_URL = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/{ref}/{path}"
MODEL_VAR = "KICAD10_3DMODEL_DIR"
SUBSTITUTES = {          # model missing from the library -> (nearest model, scale x, y, z)
    "LED_SMD.3dshapes/LED_WS2812B-2020_PLCC4_2.0x2.0mm.step":
        ("LED_SMD.3dshapes/LED_WS2812B-Mini_PLCC4_3.5x3.5mm.step", 2.0 / 3.5, 2.0 / 3.5, 0.84 / 1.6),
    "Package_DFN_QFN.3dshapes/QFN-24_3x3mm_P0.4mm_EP1.7x1.54mm.step":
        ("Package_DFN_QFN.3dshapes/QFN-24_3x3mm_P0.4mm.step", 1, 1, 1),
    "Package_DFN_QFN.3dshapes/QFN-68-1EP_8x8mm_P0.4mm_EP6.4x6.4mm.step":
        ("Package_DFN_QFN.3dshapes/QFN-68-1EP_8x8mm_P0.4mm_EP5.2x5.2mm.step", 1, 1, 1),
}
TILT = -15               # degrees about X: the upright board seen a little from above
BACKGROUND = (255, 255, 255)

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
    import cairosvg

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


def blocks(text, head):
    """(start, end) of each top-level `(head ...` block in a .kicad_pcb, by balanced brackets."""
    out, depth, start = [], 0, None
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|[()]', text):
        token = m.group()
        if token == "(":
            depth += 1
            if depth == 2 and text.startswith(head, m.end()):
                start = m.start()
        elif token == ")":
            if depth == 2 and start is not None:
                out.append((start, m.end()))
                start = None
            depth -= 1
    return out


def outline_box(text):
    xs, ys = [], []
    for start, end in blocks(text, "gr_"):
        block = text[start:end]
        if '(layer "Edge.Cuts")' in block:
            for x, y in re.findall(r"\((?:start|end|mid|center|xy) (-?[\d.]+) (-?[\d.]+)\)", block):
                xs.append(float(x))
                ys.append(float(y))
    return min(xs), min(ys), max(xs), max(ys)


def board_copy(board, folder):
    """The board with only the parts inside its outline, and substitute models; returns its path and models."""
    text = board.read_text(encoding="utf-8")
    x0, y0, x1, y1 = outline_box(text)
    kept, dropped = [], 0
    last = 0
    for start, end in blocks(text, "footprint"):
        x, y = map(float, re.search(r"\(at (-?[\d.]+) (-?[\d.]+)", text[start:end]).groups())
        if x0 <= x <= x1 and y0 <= y <= y1:
            continue
        kept.append(text[last:start])
        last = end
        dropped += 1
    text = "".join(kept) + text[last:]
    for old, (new, sx, sy, sz) in SUBSTITUTES.items():
        text = re.sub(r'\(model "\$\{%s\}/%s"(\s*\(offset\s*\(xyz [^)]*\)\s*\))\s*\(scale\s*\(xyz [^)]*\)\s*\)'
                      % (MODEL_VAR, re.escape(old)),
                      lambda m: f'(model "${{{MODEL_VAR}}}/{new}"{m.group(1)} (scale (xyz {sx:.4f} {sy:.4f} {sz:.4f}))',
                      text)
    copy = folder / board.name
    copy.write_text(text, encoding="utf-8")
    for suffix in (".kicad_pro", ".kicad_prl"):
        if board.with_suffix(suffix).exists():
            shutil.copy(board.with_suffix(suffix), copy.with_suffix(suffix))
    models = sorted(set(re.findall(r'\(model "\$\{%s\}/([^"]+)"' % MODEL_VAR, text)))
    print(f"{board.name}: {dropped} parts outside the outline left out of the picture")
    return copy, models


def fetch_models(models, cache):
    for path in models:
        target = cache / path
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with urllib.request.urlopen(MODELS_URL.format(ref=MODELS_REF, path=path), timeout=60) as response:
                target.write_bytes(response.read())
        except OSError as error:
            print(f"no 3D model {path} at {MODELS_REF} ({error}); the part shows as bare pads")


def render_gif(out, board, frames, size, fps):
    width, height = (int(v) for v in size.lower().split("x"))
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        copy, models = board_copy(board, folder)
        fetch_models(models, MODELS)
        env = dict(os.environ, **{MODEL_VAR: str(MODELS)})
        images = []
        for n in range(frames):
            png = folder / f"frame_{n:03d}.png"
            angle = 360.0 * n / frames
            subprocess.run(["kicad-cli", "pcb", "render", "--width", str(width), "--height", str(height), "--quality",
                            "high", "--background", "transparent", "--rotate",
                            f"{TILT},{angle:.2f},0", "--zoom", "0.75", "-o", str(png), str(copy)],
                           check=True, capture_output=True, env=env)
            frame = Image.new("RGBA", (width, height), BACKGROUND + (255,))
            frame.alpha_composite(Image.open(png).convert("RGBA"))
            images.append(frame.convert("RGB"))
        strip = Image.new("RGB", (width, height * len(images)))
        for n, image in enumerate(images):
            strip.paste(image, (0, n * height))
        palette = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        frames_p = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images]
        out.parent.mkdir(parents=True, exist_ok=True)
        frames_p[0].save(out, save_all=True, append_images=frames_p[1:], duration=round(1000 / fps), loop=0,
                         optimize=True, disposal=1)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--gif", type=pathlib.Path, nargs="?", const=GIF, help=f"write the turning board (default {GIF.relative_to(ROOT)})")
    parser.add_argument("--frames", type=int, default=72)
    parser.add_argument("--size", default="480x640", help="frame width x height, px")
    parser.add_argument("--fps", type=float, default=12)
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "docs" / "images")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--no-3d", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=BOARD)
    parser.add_argument("--views", help="comma-separated subset of " + ",".join(VIEWS))
    args = parser.parse_args()
    if args.gif:
        path = render_gif(args.gif.resolve(), args.board.resolve(), args.frames, args.size, args.fps)
        print(f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: {path.stat().st_size / 1e6:.1f} MB")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    views = {name: VIEWS[name] for name in args.views.split(",")} if args.views else VIEWS
    written = [render_svg(name, layers, args.out, args.dpi, args.board.resolve()) for name, layers in views.items()]
    if not args.no_3d:
        written.append(render_3d(args.out, args.board.resolve()))
    for path in written:
        print(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


if __name__ == "__main__":
    main()
