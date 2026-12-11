#!/usr/bin/env python3
"""r2 made DROP mm shorter (D-101): everything above the bracket strip moves down as one piece.

    python3 scripts/pcb/r2_height.py --apply [--board PATH]     one shot; refuses once the ears' tops are lower

The owner asked (2026-12-10, 2026-12-11): the layout of dc7aa90 leaves the band between the bracket strip's top edge
(z STRIP_TOP) and the motor phases' pours (z 24.7) empty. Every item whose z lies above CUT moves down DROP mm: parts
(the ones parked beside the board too), tracks, arcs, vias, zones and rule areas (teardrops included), drawings and
texts, the ears. Items below CUT stay: the strip, its holes MB1–MB8 and rule areas, the bottom edge, the parts parked
under the board. The two side edges and the zones that cross CUT (the L2 / L3 planes and L3's VBAT island) keep their
vertices below CUT and move the others. Nothing changes relative to anything else above the strip.
Checks (the board is not written when one fails):
  - the ears' tops are at EAR_TOP (the board is the one this script knows);
  - no item that moves comes nearer than CLEAR to the strip's top edge: the pads, courtyards, tracks, vias, zone
    outlines and drawings of the parts on the board, measured after the move;
  - only the side edges and the plane zones cross CUT;
  - every pad keeps its connected group (KiCad's connectivity before and after, by pad).
The pours are filled again and every track keeps its own net (r2_moves.save). --board runs it on a scratch copy.
"""
import argparse
import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pcbnew  # noqa: E402

import placement  # noqa: E402
import r2_moves  # noqa: E402
import r2_place as P  # noqa: E402

DROP = placement.R2_DROP  # 12.0 mm; the empty band is 12.2 mm (z 12.5 to the phase pours' 24.7)
CUT = 18.0  # z, mm: inside the empty band
STRIP_TOP = 12.5  # z, mm: the bracket strip's top edge (D-026)
CLEAR = 0.2  # mm: JLCPCB's copper-to-edge, kept from the strip's edge too
EAR_TOP = 121.72  # z of the ears' tops before the move (D-076)
SPANNING = {"L2_GND", "L3_+3V3", "L3_VBAT"}
TOL = 1e-3

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--apply", action="store_true", required=True)
ap.add_argument("--board", type=pathlib.Path, default=P.TARGET)
path = ap.parse_args().board
board = pcbnew.LoadBoard(str(path))
mm, to_mm = pcbnew.FromMM, pcbnew.ToMM


def z(y):
    return 150 - to_mm(y)


def extent():
    """The outline's lowest and highest z (the edge lines' centres, not their width)."""
    poly = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(poly, False)
    box = poly.BBox()
    return z(box.GetBottom()), z(box.GetTop())


edges = board.GetBoardEdgesBoundingBox()
bottom, top = extent()
if abs(top - EAR_TOP) > 0.05:
    sys.exit(f"r2_height: the ears' tops are at z {top:.2f}, not {EAR_TOP}: done already, or not the board it knows")
x_lo, x_hi = to_mm(edges.GetLeft()), to_mm(edges.GetRight())
nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
down = pcbnew.VECTOR2I(0, mm(DROP))
floor = STRIP_TOP + DROP + CLEAR  # the least z a moving item may reach down to, before the move
problems = []


def groups():
    """Each pad's connected group, as the set of pads (ref.number) in it, with the pours filled afresh."""
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    out = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() <= 0:
                continue
            key = f"{fp.GetReference()}.{pad.GetNumber()}"
            pads = [i.Cast() for i in conn.GetConnectedItems(pad) if i.Type() == pcbnew.PCB_PAD_T]
            out[key] = frozenset(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" for p in pads) | {key}
    return out


def low(name, value):
    if value < floor - TOL:
        problems.append(f"{name} reaches z {value:.2f}, below {floor:.2f} (would be {value - DROP:.2f} after the move)")


before = groups()
moved = collections.Counter()

# Parts: by position. A part parked beside the board moves with the board and is not checked.
for fp in board.GetFootprints():
    if z(fp.GetPosition().y) <= CUT:
        continue
    on_board = x_lo <= to_mm(fp.GetPosition().x) <= x_hi
    if on_board:
        fp.BuildCourtyardCaches()
        for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            cy = fp.GetCourtyard(layer)
            if cy.OutlineCount():
                low(f"{fp.GetReference()} courtyard", z(cy.BBox().GetBottom()))
        for pad in fp.Pads():
            low(f"{fp.GetReference()} pad {pad.GetNumber()}", z(pad.GetBoundingBox().GetBottom()))
    fp.Move(down)
    moved["parts"] += 1

# Tracks, arcs, vias.
for t in board.GetTracks():
    ends = [z(t.GetStart().y), z(t.GetEnd().y)]
    if max(ends) <= CUT:
        continue
    if min(ends) <= CUT:
        problems.append(f"{t.GetClass()} {t.GetNetname()} crosses z {CUT}")
        continue
    low(f"{t.GetClass()} {t.GetNetname()}", z(t.GetBoundingBox().GetBottom()))
    t.Move(down)
    moved["copper"] += 1

# Zones and rule areas: whole when above CUT, vertex by vertex when they cross it.
for zone in board.Zones():
    box = zone.GetBoundingBox()
    if z(box.GetTop()) <= CUT:
        continue
    name = zone.GetZoneName() or zone.GetNetname()
    if z(box.GetBottom()) > CUT:
        low(f"zone {name}", z(box.GetBottom()))
        zone.Move(down)
        moved["zones"] += 1
        continue
    if zone.GetZoneName() not in SPANNING:
        problems.append(f"zone {name} crosses z {CUT}")
        continue
    outline = zone.Outline()
    for i in range(outline.TotalVertices()):
        p = outline.CVertex(i)
        if z(p.y) > CUT:
            low(f"zone {name} vertex", z(p.y))
            outline.SetVertex(i, pcbnew.VECTOR2I(p.x, p.y + mm(DROP)))
    zone.SetNeedRefill(True)
    moved["planes reshaped"] += 1

# Drawings and texts: whole when above CUT; the two straight side edges keep their lower end.
for d in board.GetDrawings():
    box = d.GetBoundingBox()
    if z(box.GetTop()) <= CUT:
        continue
    if z(box.GetBottom()) > CUT:
        d.Move(down)
        moved["drawings"] += 1
        continue
    if (d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_SEGMENT
            and d.GetStart().x == d.GetEnd().x):
        if z(d.GetStart().y) > CUT:
            d.SetStart(d.GetStart() + down)
        else:
            d.SetEnd(d.GetEnd() + down)
        moved["side edges shortened"] += 1
        continue
    problems.append(f"{d.GetClass()} on {board.GetLayerName(d.GetLayer())} crosses z {CUT}")

if moved["side edges shortened"] != 2:
    problems.append(f"{moved['side edges shortened']} side edges cross z {CUT}, not 2")
if problems:
    print("\n".join(problems[:40]))
    sys.exit(f"r2_height: {len(problems)} problem(s); nothing written")

after = groups()
changed = sorted(k for k in before if before[k] != after.get(k))
if changed:
    print("\n".join(changed[:40]))
    sys.exit(f"r2_height: {len(changed)} pad(s) changed their connected group; nothing written")

print(", ".join(f"{n} {k}" for k, n in moved.items()))
new_bottom, new_top = extent()
print(f"ears' tops z {top:.2f} -> {new_top:.2f}; board {top - bottom:.2f} -> {new_top - new_bottom:.2f} mm tall")
r2_moves.save(board, path, nets)
