#!/usr/bin/env python3
"""title_block.py: the board's title block on F.SilkS: the app's logo, the name, the revision and the date (D-106).

    title_block.py footprint            write Logo_e-inverted-pendulum.kicad_mod into the project library
    title_block.py apply [--at X,Z]     put the block on the board, centred at design mm X,Z (default: where it is,
                                        else on the bracket strip's front at (0, 0))
    title_block.py check                exit 1 if the library or the board differs from what this script writes

The logo is the e-inverted-pendulum app's mark (embedded-pro/e-inverted-pendulum-app, store/play/graphics/mark.svg at
fc52766, Apache-2.0), in one colour: the tilt arc and its end dots, the body tilted 9 deg with its visor and eye, the
wheel with its hub, the ground bar. Gaps keep the body clear of the arc and of the wheel, as the colours do in the app.

The footprint holds the logo, the frame, the name and the date (${ISSUE_DATE}, from the board's title block). The
revision is the board text 'Rev ${REVISION}', which the kit's revision.py and silk.py check (one revision text, one
logo footprint). A group, TITLE_BLOCK, keeps the two together when the owner moves them.

Run with the kit's Python packages (.claude/skills/requirements.txt: shapely). It edits S-expression text, as the
kit's revision.py does; it does not use pcbnew.
"""
import argparse
import math
import re
import sys
import uuid
from pathlib import Path

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import split, unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/pcb-design-rules/scripts"))
import silk as KS  # noqa: E402  (the kit's text measure, KiCad 10 stroke font)

KICAD = ROOT / "hardware" / "e-inverted-pendulum"
BOARD = KICAD / "e-inverted-pendulum.kicad_pcb"
NAME = "Logo_e-inverted-pendulum"
LIBRARY = KICAD / "e-inverted-pendulum.pretty" / f"{NAME}.kicad_mod"
ORIGIN = (100.0, 150.0)       # board mm of design (0, 0): the wheel axle on the centre line (scripts/pcb/common.py)
DEFAULT_AT = (0.0, 0.0)       # design mm: the bracket strip's front, clear of parts and copper (D-026, D-106)
NS = uuid.UUID("2b0c7c1e-63f4-4b8e-9a63-6f3d1f0b7a41")

TITLE = "e-inverted-pendulum"
LOGO_H = 11.0                 # mm, the logo's height
PAD = 1.0                     # mm, frame to content and logo to divider
NAME_FONT = (1.5, 0.25)       # mm, height and stroke: above JLCPCB's 1.0 / 0.15 mm (pcb-design-rules profile)
LINE_FONT = (1.2, 0.18)
FRAME = 0.15                  # mm, frame and divider stroke: JLCPCB's minimum silk line
CORNER = 1.5                  # mm, frame corner radius

# The app's mark, SVG units, y down (mark.svg and androidApp's ic_launcher_monochrome.xml).
AXLE = (256.0, 356.0)         # the wheel's centre; the arc's centre and the body's pivot
ARC_R, ARC_W, ARC_ENDS = 200.0, 10.0, ((127.4, 202.8), (384.6, 202.8))
DOT_R = 7.0
BODY, BODY_TILT = (206.0, 118.0, 100.0, 250.0), 9.0   # x, y, w, h; rounded with r = w / 2; degrees
VISOR, EYE = (226.0, 150.0, 60.0, 26.0, 13.0), (268.0, 163.0, 7.0)
WHEEL_R, HUB_R, AXLE_R = 56.0, 22.0, 9.0
BAR = (140.0, 420.0, 232.0, 12.0, 6.0)
GAP = 9.0                     # SVG units between the body and the arc or the wheel: 0.32 mm at LOGO_H
SEAM = 0.5                    # SVG units the split pieces overlap: 0.018 mm


def rrect(x, y, w, h, r):
    return box(x + r, y + r, x + w - r, y + h - r).buffer(r, quad_segs=16)


def mark():
    """The logo as shapely polygons, SVG units."""
    def tilt(g):
        return affinity.rotate(g, BODY_TILT, origin=AXLE)  # SVG rotate(): same matrix, y down

    x, y, w, h = BODY
    body = tilt(LineString([(x + w / 2, y + w / 2), (x + w / 2, y + h - w / 2)]).buffer(w / 2, quad_segs=32))
    visor, eye = tilt(rrect(*VISOR)), tilt(Point(EYE[:2]).buffer(EYE[2], quad_segs=16))
    wheel = Point(AXLE).buffer(WHEEL_R, quad_segs=64)
    a0, a1 = (math.atan2(py - AXLE[1], px - AXLE[0]) for px, py in ARC_ENDS)
    a1 += 2 * math.pi if a1 < a0 else 0
    arc = LineString([(AXLE[0] + ARC_R * math.cos(a0 + (a1 - a0) * i / 96),
                       AXLE[1] + ARC_R * math.sin(a0 + (a1 - a0) * i / 96)) for i in range(97)])
    arc = unary_union([arc.buffer(ARC_W / 2, quad_segs=8)] + [Point(p).buffer(DOT_R, quad_segs=16) for p in ARC_ENDS])
    parts = [
        arc.difference(body.buffer(GAP)),
        body.difference(wheel.buffer(GAP)).difference(visor),
        eye,
        wheel.difference(Point(AXLE).buffer(HUB_R, quad_segs=32)),
        Point(AXLE).buffer(AXLE_R, quad_segs=16),
        rrect(*BAR),
    ]
    return unary_union(parts)


def no_holes(geom):
    """Polygons without holes (a KiCad fp_poly has one outline): each split through its holes, the pieces grown
    SEAM into each other so no seam shows between them."""
    out = []
    for poly in getattr(geom, "geoms", [geom]):
        pieces, todo = [], [poly]
        while todo:
            p = todo.pop()
            if p.is_empty or not isinstance(p, Polygon):
                continue
            if not p.interiors:
                pieces.append(p)
                continue
            cx = Polygon(p.interiors[0]).centroid.x
            _, y0, _, y1 = p.bounds
            todo += list(split(p, LineString([(cx, y0 - 1), (cx, y1 + 1)])).geoms)
        if len(pieces) > 1:
            grown = [q.buffer(SEAM, join_style="mitre").intersection(poly) for q in pieces]
            pieces = [g for q in grown for g in getattr(q, "geoms", [q]) if isinstance(g, Polygon) and g.area > 1e-6]
        out += pieces
    return out


def logo_polys(cx, cy):
    """The logo in footprint mm, centred at (cx, cy), LOGO_H high: [[(x, y), ...], ...] and its width."""
    g = mark()
    x0, y0, x1, y1 = g.bounds
    s = LOGO_H / (y1 - y0)
    polys = []
    for p in no_holes(g):
        pts = [(round(cx + (x - (x0 + x1) / 2) * s, 4), round(cy + (y - (y0 + y1) / 2) * s, 4))
               for x, y in p.exterior.coords[:-1]]
        polys.append(pts)
    return sorted(polys), (x1 - x0) * s


def layout():
    """Footprint-relative positions (mm, origin at the frame's centre)."""
    def span(s, f):
        b = KS.text_box(0, 0, s, f[0], f[1])
        return b[2] - b[0], b[3] - b[1]

    _, logo_w = logo_polys(0, 0)
    name_w, _ = span(TITLE, NAME_FONT)
    rev_w, _ = span("Rev A", LINE_FONT)
    date_w, _ = span("2026-12-11", LINE_FONT)
    text_w = max(name_w, rev_w + 2.0 + date_w)
    w = PAD + logo_w + PAD + PAD + text_w + PAD
    h = LOGO_H + 2 * PAD
    left, top = -w / 2, -h / 2
    divider = left + PAD + logo_w + PAD
    t0 = divider + PAD
    return {
        "frame": (w, h), "logo": (left + PAD + logo_w / 2, 0.0), "divider": divider,
        "name": (t0 + name_w / 2, -1.6), "rev": (t0 + rev_w / 2, 2.1), "date": (t0 + text_w - date_w / 2, 2.1),
        "top": top,
    }


def uid(key):
    return str(uuid.uuid5(NS, key))


def effects(font, hide=False):
    h = "\n\t\t(hide yes)" if hide else ""
    return (f"{h}\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {font[0]} {font[0]})\n\t\t\t\t(thickness {font[1]})"
            f"\n\t\t\t)\n\t\t)")


def footprint(ref="REF**", at=None, key="lib"):
    """The footprint's S-expression: the library's (at None) or the board's copy at board mm `at`."""
    L = layout()
    w, h = L["frame"]
    x0, y0, x1, y1, r = -w / 2, -h / 2, w / 2, h / 2, CORNER
    head = f'(footprint "{NAME}"' if at is None else f'(footprint "e-inverted-pendulum:{NAME}"'
    out = [head]
    if at is None:
        out += ["\t(version 20260206)", '\t(generator "pcbnew")', '\t(generator_version "10.0")']
    out += ['\t(layer "F.Cu")']
    if at is not None:
        out += [f'\t(uuid "{uid(key + ":footprint")}")', f"\t(at {at[0]:.4f} {at[1]:.4f})"]
    out += [('\t(descr "Title block (D-106): the e-inverted-pendulum app\'s logo (mark.svg, fc52766), the name and '
             'the date (${ISSUE_DATE}); the board text Rev ${REVISION} goes in its slot. scripts/title_block.py")'),
            '\t(tags "logo title block")']
    for prop, val, layer in (("Reference", ref, "F.Fab"), ("Value", NAME, "F.Fab"), ("Datasheet", "", "F.Fab"),
                             ("Description", "", "F.Fab")):
        out.append(f'\t(property "{prop}" "{val}"\n\t\t(at 0 {y1 + 1.0:.4f} 0)\n\t\t(layer "{layer}")'
                   f'\n\t\t(uuid "{uid(key + ":" + prop)}"){effects((1.0, 0.15), hide=True)}\n\t)')
    out.append("\t(attr board_only exclude_from_pos_files exclude_from_bom)")
    for k, s, f in (("name", TITLE, NAME_FONT), ("date", "${ISSUE_DATE}", LINE_FONT)):
        x, y = L[k]
        out.append(f'\t(fp_text user "{s}"\n\t\t(at {x:.4f} {y:.4f} 0)\n\t\t(unlocked yes)\n\t\t(layer "F.SilkS")'
                   f'\n\t\t(uuid "{uid(key + ":" + k)}"){effects(f)}\n\t)')
    stroke = f"\n\t\t(stroke\n\t\t\t(width {FRAME})\n\t\t\t(type solid)\n\t\t)\n\t\t(layer \"F.SilkS\")"
    lines = [((x0 + r, y0), (x1 - r, y0)), ((x1, y0 + r), (x1, y1 - r)), ((x1 - r, y1), (x0 + r, y1)),
             ((x0, y1 - r), (x0, y0 + r)), ((L["divider"], y0 + PAD), (L["divider"], y1 - PAD))]
    for i, (a, b) in enumerate(lines):
        out.append(f"\t(fp_line\n\t\t(start {a[0]:.4f} {a[1]:.4f})\n\t\t(end {b[0]:.4f} {b[1]:.4f}){stroke}"
                   f'\n\t\t(uuid "{uid(key + f":line{i}")}")\n\t)')
    m = r * (1 - math.sqrt(0.5))
    arcs = [((x0, y0 + r), (x0 + m, y0 + m), (x0 + r, y0)), ((x1 - r, y0), (x1 - m, y0 + m), (x1, y0 + r)),
            ((x1, y1 - r), (x1 - m, y1 - m), (x1 - r, y1)), ((x0 + r, y1), (x0 + m, y1 - m), (x0, y1 - r))]
    for i, (a, c, b) in enumerate(arcs):
        out.append(f"\t(fp_arc\n\t\t(start {a[0]:.4f} {a[1]:.4f})\n\t\t(mid {c[0]:.4f} {c[1]:.4f})"
                   f"\n\t\t(end {b[0]:.4f} {b[1]:.4f}){stroke}\n\t\t(uuid \"{uid(key + f':arc{i}')}\")\n\t)")
    polys, _ = logo_polys(*L["logo"])
    for i, pts in enumerate(polys):
        xy = " ".join(f"(xy {x} {y})" for x, y in pts)
        out.append(f"\t(fp_poly\n\t\t(pts {xy})\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type solid)\n\t\t)"
                   f'\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t\t(uuid "{uid(key + f":poly{i}")}")\n\t)')
    out += ["\t(embedded_fonts no)", ")"]
    return "\n".join(out) + "\n"


def board_items(at):
    """The footprint, the revision text and the group, for the board at board mm `at`, one tab deeper."""
    L = layout()
    fp = footprint("LOGO1", at, "board")
    rx, ry = at[0] + L["rev"][0], at[1] + L["rev"][1]
    rev = (f'(gr_text "Rev ${{REVISION}}"\n\t(at {rx:.4f} {ry:.4f} 0)\n\t(layer "F.SilkS")\n\t(uuid "{uid("rev")}")'
           f"{effects(LINE_FONT).replace(chr(10) + chr(9) + chr(9), chr(10) + chr(9))}\n)\n")
    group = (f'(group "TITLE_BLOCK"\n\t(uuid "{uid("group")}")\n'
             f'\t(members "{uid("board:footprint")}" "{uid("rev")}")\n)\n')
    def indent(s):
        return "".join("\t" + ln + "\n" for ln in s.rstrip("\n").split("\n"))

    return indent(fp), indent(rev), indent(group)


def _end(text, start):
    """Index just past the ')' closing the '(' at start."""
    depth, quoted, i = 0, False, start
    while i < len(text):
        c = text[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced parentheses")


def find(text, pattern):
    """(start, end) of each top-level item whose head matches pattern, line start included."""
    out = []
    for m in re.finditer(pattern, text):
        s = text.rfind("\n", 0, m.start()) + 1
        e = _end(text, m.start())
        e += 1 if text[e:e + 1] == "\n" else 0
        out.append((s, e))
    return out


def ours(text):
    """The board's current title-block items: [(start, end)], sorted."""
    spans = find(text, r'(?m)^\t\(footprint "e-inverted-pendulum:' + NAME + '"')
    spans += find(text, r'(?m)^\t\(gr_text "Rev \$\{REVISION\}"')
    spans += find(text, r'(?m)^\t\(group "TITLE_BLOCK"')
    return sorted(spans)


def current_at(text):
    for s, e in find(text, r'(?m)^\t\(footprint "e-inverted-pendulum:' + NAME + '"'):
        m = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", text[s:e])
        if m:
            return float(m.group(1)), float(m.group(2))
    return None


def apply(at_design=None):
    text = BOARD.read_text(encoding="utf-8")
    at = current_at(text)
    if at_design is not None or at is None:
        x, z = at_design if at_design is not None else DEFAULT_AT
        at = (ORIGIN[0] + x, ORIGIN[1] - z)
    for s, e in reversed(ours(text)):
        text = text[:s] + text[e:]
    fp, rev, group = board_items(at)
    end = text.rstrip().rfind(")")
    text = text[:end] + fp + rev + group + text[end:]
    BOARD.write_text(text, encoding="utf-8")
    return at


# Nodes KiCad writes with their default value when it saves; the script leaves them out.
KICAD_DEFAULTS = {"duplicate_pad_numbers_are_jumpers", "embedded_fonts"}
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+')


def tree(text):
    """S-expression text as nested lists of atoms."""
    stack = [[]]
    for tok in TOKEN.findall(text):
        if tok == "(":
            stack.append([])
        elif tok == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(tok)
    return stack[0]


def canon(node):
    """A form that KiCad's save does not change: numbers rounded to 1 nm, sub-lists in sorted order, KiCad's default
    nodes left out. Point order in a polygon is not compared."""
    if isinstance(node, str):
        try:
            return f"{round(float(node), 6):g}"
        except ValueError:
            return node
    atoms = [canon(n) for n in node if isinstance(n, str)]
    if atoms and atoms[0] in KICAD_DEFAULTS:
        return None
    lists = sorted(c for c in (canon(n) for n in node if isinstance(n, list)) if c is not None)
    return "(" + " ".join(atoms + lists) + ")"


def same(a, b):
    return [canon(n) for n in tree(a)] == [canon(n) for n in tree(b)]


def check():
    errors = []
    if not LIBRARY.exists() or not same(LIBRARY.read_text(encoding="utf-8"), footprint()):
        errors.append(f"{LIBRARY.name} differs from title_block.py (run: title_block.py footprint)")
    text = BOARD.read_text(encoding="utf-8")
    at = current_at(text)
    if at is None:
        errors.append(f"{BOARD.name}: no title block (run: title_block.py apply)")
    else:
        have = "".join(text[s:e] for s, e in ours(text))
        want = "".join(board_items(at))
        if not same(have, want):
            errors.append(f"{BOARD.name}: the title block differs from title_block.py at {at} (run: title_block.py "
                          "apply; moved by hand? move the group, not its members)")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["footprint", "apply", "check"])
    ap.add_argument("--at", help="apply: block centre, design mm X,Z (x right, z up from the wheel axle)")
    a = ap.parse_args(argv)
    if a.cmd == "footprint":
        LIBRARY.write_text(footprint(), encoding="utf-8")
        print(f"wrote {LIBRARY.relative_to(ROOT)}")
    elif a.cmd == "apply":
        at = apply(tuple(float(v) for v in a.at.split(",")) if a.at else None)
        print(f"title block at board ({at[0]:.2f}, {at[1]:.2f}), design ({at[0] - ORIGIN[0]:.2f}, "
              f"{ORIGIN[1] - at[1]:.2f}) mm; size {layout()['frame'][0]:.1f} x {layout()['frame'][1]:.1f} mm")
    else:
        errors = check()
        print("\n".join(errors) if errors else "PASS title block")
        sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
