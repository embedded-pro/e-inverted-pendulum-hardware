#!/usr/bin/env python3
"""D-100's parts on r2: the owner asked (2026-12-11) after the plugin's sync.py had parked them off the board.

    python3 scripts/pcb/r2_d100.py --apply [--board PATH]     one shot; refuses once SW101 is on the board

Top parts at the pin they serve, in the circuit's order (r2_place.py's only_stage rules: courtyard gap 0.6 then 0.3 mm,
2.5 mm inside the edge, out of the footprint keep-outs of their side, pads 0.2 mm clear of other nets' copper and
pours); SW101 at the nearest legal spot to its D-078 spot (J801 holds it now); the test pads on the back, beside their
parts (respace.py counts both sides). ST's two NFC_GPO tracks on R810 pad 1 (MB1163 uses R8 as the junction; the pad is
NFC_GPO_PU since D-100) are taken up first. Labels as board.py / silk.py set them (D-052). Saves as r2_moves.save does.
Routing is the owner's.
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pcbnew  # noqa: E402
from shapely.geometry import box as rect  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
from shapely.prepared import prep  # noqa: E402

import r2_place as P  # noqa: E402
import r2_moves  # noqa: E402
import board as B  # noqa: E402
import silk  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--apply", action="store_true", required=True)
ap.add_argument("--board", type=pathlib.Path, default=P.TARGET)
path = str(ap.parse_args().board)
board = pcbnew.LoadBoard(path)
nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
if board.GetBoardEdgesBoundingBox().Contains(fps["SW101"].GetPosition()):
    sys.exit("r2_d100: SW101 is on the board already: done")

# 1. ST's NFC_GPO tracks on R810 pad 1.
pad1 = P.target(fps, "R810", "1")
gone = []
for t in list(board.GetTracks()):
    if t.GetClass() != "PCB_TRACK" or t.GetLayer() != pcbnew.F_Cu or t.GetNetCode() == pad1.GetNetCode():
        continue
    if any(pad1.HitTest(e) for e in (t.GetStart(), t.GetEnd())):
        gone.append((t.GetNetname(), P.mm_of(t.GetStart()), P.mm_of(t.GetEnd()), pcbnew.ToMM(t.GetWidth())))
        board.Delete(t)
for g in gone:
    print(f"taken up: {g[0]} {g[1][0]-100:.2f},{150-g[1][1]:.2f} -> {g[2][0]-100:.2f},{150-g[2][1]:.2f} w {g[3]}")

# 2. Placement order: (ref, host ref, host pad number or net, room mm); SW101 aims at its D-078 spot.
TOP = [
    ("SW101", None, (136.5, 150 - 83.7), 0.0),
    ("Q102", "R102", "SW_ON", 1.0),
    ("R115", "Q102", "3", 0.0),
    ("R114", "Q102", "3", 0.0),
    ("R107", "Q102", "1", 0.0),
    ("D105", "Q102", "1", 0.0),
    ("D104", "Q102", "1", 0.0),
    ("R109", "D105", "BTN_G", 0.0),
    ("R108", "D105", "BTN_G", 0.0),
    ("R110", "R108", "BTN_V", 0.0),
    ("D103", "R114", "NFC_ON_A", 0.0),
    ("Q103", "D103", "NFC_ON_D", 0.5),
    ("R113", "Q103", "1", 0.0),
    ("R112", "Q103", "1", 0.0),
    ("C104", "U301", "3", 0.0),
    ("R111", "C104", "BTN_SENSE", 0.0),
    ("D820", "R810", "1", 0.0),
    ("R811", "R810", "1", 0.0),
]
BACK = [("TP106", "Q102", "3"), ("TP107", "D104", "2"), ("TP108", "C104", "1"), ("TP109", "Q103", "1")]
new = [r for r, *_ in TOP] + [r for r, *_ in BACK]
for ref in new:
    if fps[ref].IsLocked():
        sys.exit(f"{ref} is locked")


def placer(side):
    place = P.Place(board, side)
    keep = [P.polygon(z.Outline(), 0) for z in board.Zones()
            if z.GetIsRuleArea() and z.GetDoNotAllowFootprints() and z.IsOnLayer(side)]
    place.blocked = prep(unary_union(keep)) if keep else None
    back_refs = {r for r, *_ in BACK}
    for ref, fp in fps.items():
        if side == pcbnew.F_Cu and ref not in new and not fp.IsFlipped():
            place.take(P.court(fp))
        elif side == pcbnew.B_Cu and ref not in back_refs and P.court(fp)[0] < 300:
            place.take(P.court(fp))  # back pads also keep beside the top parts (respace.py counts both sides)
    return place


def put(place, fp, pad, txy, room, layer):
    copper_items = P.f_copper(board, layer)
    tx, ty = txy
    for grid in place.grids:
        d, rot, x, y, boxes = place.candidates(fp, pad, tx, ty, grid)
        for gap in (P.GAP, P.MIN_GAP):
            t = place.taken
            g = gap + room
            free = ~np.any((boxes[:, None, 0] < t[None, :, 2] + g) & (t[None, :, 0] < boxes[:, None, 2] + g) &
                           (boxes[:, None, 1] < t[None, :, 3] + g) & (t[None, :, 1] < boxes[:, None, 3] + g), axis=1)
            for i in np.nonzero(free)[0]:
                s = rect(*boxes[i])
                if not place.inside.contains(s) or (place.blocked and place.blocked.intersects(s)):
                    continue
                fp.SetOrientationDegrees(float(rot[i]))
                fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(x[i])), pcbnew.FromMM(float(y[i]))))
                if P.pads_clear(fp, copper_items, layer):
                    place.take(P.court(fp))
                    return float(d[i]), gap
    return None


top = placer(pcbnew.F_Cu)
for ref, host, key, room in TOP:
    fp = fps[ref]
    if host is None:
        pad, txy = next(p for p in fp.Pads() if p.GetNumber() == "1"), key
    else:
        pad = next(p for p in fp.Pads() if p.GetNetCode() == P.target(fps, host, key).GetNetCode())
        txy = P.mm_of(P.target(fps, host, key).GetPosition())
    r = put(top, fp, pad, txy, room, pcbnew.F_Cu)
    if r is None:
        sys.exit(f"{ref}: no legal spot")
    x, y = P.mm_of(fp.GetPosition())
    print(f"{ref:6} at ({x-100:6.2f}, {150-y:6.2f}) rot {fp.GetOrientationDegrees():5.0f}  {r[0]:.2f} mm from "
          f"{host or 'its target'} {key if host else ''} (gap {r[1]})")

for ref, *_ in BACK:
    if not fps[ref].IsFlipped():
        fps[ref].Flip(fps[ref].GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
back = placer(pcbnew.B_Cu)
for ref, host, key in BACK:
    fp = fps[ref]
    hp = P.target(fps, host, key)
    pad = next(iter(fp.Pads()))
    r = put(back, fp, pad, P.mm_of(hp.GetPosition()), 0.0, pcbnew.B_Cu)
    if r is None:
        sys.exit(f"{ref}: no legal spot")
    x, y = P.mm_of(fp.GetPosition())
    print(f"{ref:6} at ({x-100:6.2f}, {150-y:6.2f}) back  {r[0]:.2f} mm from {host} {key} (gap {r[1]})")

for ref in new:
    B.label_fields(fps[ref])
fab_changed = []
silk.report(*silk.layout(board, False, fab_changed=fab_changed), check=False)
r2_moves.save(board, pathlib.Path(path), nets)
