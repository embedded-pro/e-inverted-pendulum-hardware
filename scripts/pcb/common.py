"""Paths, stack-up and helpers shared by the board's layout tools (silk.py, vias.py, pinout.py) and scripts/nfc_field.py.

pcbnew (KiCad 10.0.x SWIG) is imported only where a function needs it: nfc_field.py and the stack-up readers import this
module without it.
"""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
KICAD = ROOT / "hardware" / "e-inverted-pendulum"
SCHEMATIC = KICAD / "e-inverted-pendulum.kicad_sch"
BOARD = KICAD / "e-inverted-pendulum.kicad_pcb"
PROJECT = KICAD / "e-inverted-pendulum.kicad_pro"

# The design frame (docs/mechanical.md): x across the plate, z up from the wheel axle, mm, seen from the front. A point
# (x, z) is at (ORIGIN[0] + x, ORIGIN[1] - z) on the board.
ORIGIN = (100.0, 150.0)

# JLC04161H-7628, 1.6 mm (D-008): (name, type, thickness mm, material, er), top to bottom.
STACKUP = [
    ("F.SilkS", "Top Silk Screen", None, None, None),
    ("F.Paste", "Top Solder Paste", None, None, None),
    ("F.Mask", "Top Solder Mask", 0.01, None, None),
    ("F.Cu", "copper", 0.035, None, None),
    ("dielectric 1", "prepreg", 0.2104, "7628", 4.4),
    ("In1.Cu", "copper", 0.0152, None, None),
    ("dielectric 2", "core", 1.065, "FR4", 4.6),
    ("In2.Cu", "copper", 0.0152, None, None),
    ("dielectric 3", "prepreg", 0.2104, "7628", 4.4),
    ("B.Cu", "copper", 0.035, None, None),
    ("B.Mask", "Bottom Solder Mask", 0.01, None, None),
    ("B.Paste", "Bottom Solder Paste", None, None, None),
    ("B.SilkS", "Bottom Silk Screen", None, None, None),
]

# The battery on the back (D-025, D-101): its box in the design frame, mm (docs/mechanical.md).
BATTERY = {"x0": -37.5, "x1": 37.5, "z0": 28.0, "z1": 63.0}   # the pack under the board, design mm (D-101)

SILK_TEXT_MIN = (1.0, 0.15)       # mm: JLCPCB's smallest silkscreen text height and line (pcb-design-rules, D-036)

# Pictures (pinout.py): tracks by layer, parts on the back in dark blue.
LAYER_COLOURS = {"F.Cu": "#d9534f", "In2.Cu": "#3c9d4a", "B.Cu": "#3b6fd4"}
BACK_COLOUR = "#1f3f8f"


def to_board(x, z):
    import pcbnew
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0] + x), pcbnew.FromMM(ORIGIN[1] - z))


def is_net_tie(fp):
    lib_id = fp.GetFPIDAsString()
    return lib_id.startswith("NetTie:") or "Net-Tie" in lib_id


def silk_label(fp):
    """The field a part shows on the silkscreen: a test pad's net name, nothing else (D-035, D-052). Every other part's
    reference is on the fab layer, the assembly drawing (fab_label)."""
    return fp.Value() if fp.GetFPIDAsString().startswith("TestPoint:") else None


def fab_label(fp):
    """The field a part shows on the assembly drawing (F.Fab, D-052): its reference; none on a test pad (its net name is
    on the silkscreen), a net tie (copper only, nothing to assemble) or the title block's logo (no pads, D-106)."""
    if is_net_tie(fp) or silk_label(fp) is not None or not len(fp.Pads()):
        return None
    return fp.Reference()


def box(item):
    b = item.GetBoundingBox()
    return b.GetX() / 1e6, b.GetY() / 1e6, b.GetWidth() / 1e6, b.GetHeight() / 1e6


def body(fp):
    """The part's courtyard box (x, y, w, h) in mm, or None."""
    import pcbnew
    court = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    if court.OutlineCount() == 0:
        return None
    b = court.BBox()
    return b.GetX() / 1e6, b.GetY() / 1e6, b.GetWidth() / 1e6, b.GetHeight() / 1e6


def draw_parts(ax, board, labels):
    """Courtyards grey, pads dark; a part on the back dashed dark blue, seen through the board."""
    from matplotlib.collections import PatchCollection
    from matplotlib.patches import Rectangle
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
    """Tracks by layer (LAYER_COLOURS), vias as dots."""
    import pcbnew
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.patches import Circle
    for name, colour in LAYER_COLOURS.items():
        layer = board.GetLayerID(name)
        lines, widths = [], []
        for t in board.GetTracks():
            if t.GetClass() != "PCB_VIA" and t.GetLayer() == layer:
                lines.append([(t.GetStart().x / 1e6, t.GetStart().y / 1e6), (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)])
                widths.append(max(0.3, t.GetWidth() / 1e6 * per_mm))
        ax.add_collection(LineCollection(lines, linewidths=widths, colors=colour, alpha=0.55, capstyle="round"))
    vias = [Circle((t.GetPosition().x / 1e6, t.GetPosition().y / 1e6), t.GetWidth(pcbnew.F_Cu) / 2e6)
            for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    ax.add_collection(PatchCollection(vias, facecolor="#444444", edgecolor="none", alpha=0.7))


ARC_STEPS = 256
TOL = 1e-3                        # mm: outline segments joined end to end


def outline(board):
    """The board's outline (Edge.Cuts) as one shapely polygon, arcs in ARC_STEPS pieces; None when it is not one
    closed loop."""
    import math
    import pcbnew
    from shapely.geometry import Polygon

    def xy(v):
        return (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))

    def sampled(shape):
        if shape.GetShape() != pcbnew.SHAPE_T_ARC:
            return [xy(shape.GetStart()), xy(shape.GetEnd())]
        centre, start = xy(shape.GetCenter()), xy(shape.GetStart())
        radius, first = math.dist(centre, start), math.atan2(start[1] - centre[1], start[0] - centre[0])
        sweep = math.radians(shape.GetArcAngle().AsDegrees())
        return [(centre[0] + radius * math.cos(first + sweep * i / ARC_STEPS),
                 centre[1] + radius * math.sin(first + sweep * i / ARC_STEPS)) for i in range(ARC_STEPS + 1)]

    paths = [sampled(d) for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    ring = paths.pop(0)
    while paths:
        following = next((p for p in paths if min(math.dist(p[0], ring[-1]), math.dist(p[-1], ring[-1])) < TOL), None)
        if following is None:
            return None
        paths.remove(following)
        ring += following[1:] if math.dist(following[0], ring[-1]) < TOL else following[-2::-1]
    loop = Polygon(ring)
    return loop if math.dist(ring[0], ring[-1]) < TOL and loop.is_valid else None
