#!/usr/bin/env python3
"""Refine the r2 placement to the domain rules: each support part at the pin it serves (D-066).

    python3 scripts/pcb/r2_place.py --apply     the support parts at their pins
    python3 scripts/pcb/r2_place.py --silk      the silkscreen (D-052), after the optimizer has placed the test pads:
                                                each part's fields as board.py sets them (label_fields), then silk.py

The plugin's optimizer (pcb-placement place.py optimize) places every unlocked part by ratsnest and decoupling distance;
it does not see intent (pcb-placement §1, §3). On r2 it scattered the power entry, the clamps and an encoder buffer. This
applies the rules the optimizer can't see, the way the plugin's worked example does (examples/stepper-ble
make_board.py place):
  - FIXED: the SS34 clamps on the outer side of their own phase strips and C502 beside C507, at D-060's spots
    (route_phases.CLAMPS / PARTS: computed against the same TI anchors);
  - ATTACH, in order: each part at the pin (or the part) it serves. Its pad on the shared net is the part's pad nearest
    the pin (on a part with more than three pads: nearer the pin than the part's centre); the spot is the nearest one, in any direction, whose courtyard clears every placed courtyard by GAP (a lane
    for a track or a via; MIN_GAP when that is at least 1 mm nearer), stays EDGE inside the outline (D-052: bodies
    2.5 mm from the edge; this holds the courtyard to it) and out of the footprint keep-outs. Rotation is free in 90°
    steps; side is kept (top). The order follows the circuits: the power entry along its current path from J101 (fuse,
    switch, TVS, gate network); the VBAT divider at the MCU's ADC pin (power map); the buck to TI's layout order (input
    caps, boot, soft start, enable and feedback dividers at their pins, inductor at SW, output caps at the inductor),
    the LDO after it; BOOT0 and the SPI1 / SPI2 clock resistors at their MCU pins (source termination; the decoupling
    is ST's corner, an anchor); the DRV8711's sense caps and pull-ups at its pins, the bridges' bulk caps at their FETs'
    VBAT pads (drv_block EXTRAS) and the phase-to-VBAT clamps D505-D508 at their FETs' phase pads (D-068); each encoder
    chain from its connector (ESD at the pins, pull-ups, series R, buffer, filter caps), the encoder supply's fuse and
    caps; the IMU's, flash's and EEPROM's caps and pull-ups at their pins, the Qwiic supply's PTC and cap at J801 pin 2
    (D-068), the EEPROM on the Qwiic bus by its ESD part; each RGB LED's cap at its supply pin, the level shifter at the
    chain's first LED.
Copper already on the board is an obstacle (D-069): the copies' copper that r2_copper.py copied (F.Cu tracks and every
via, by half their width plus 0.15 mm, and the F.Cu pours other than GND fills) keeps our parts off it, so the copies
stay literal. Parts not listed (the test pads) keep the optimizer's spots (place.py optimize --only) unless a spot now
touches copper, a placed part or the edge: then they move to the nearest free spot (legalize). Every part that moved is
listed. Nothing is locked (D-045). Each run re-places the listed parts from where they stand, so it is repeatable.
"""

import argparse
import math
import pathlib
import subprocess
import sys

import numpy as np
import pcbnew
from shapely.geometry import LineString, Point, Polygon, box as rect
from shapely.ops import unary_union
from shapely.prepared import prep

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import route_phases as RP  # noqa: E402
import silk  # noqa: E402

B.pcbnew = pcbnew
TARGET = B.ROOT / "hardware" / "e-inverted-pendulum-r2" / "e-inverted-pendulum-r2.kicad_pcb"
PROJECT = TARGET.with_suffix(".kicad_pro")
GAP = 0.6
MIN_GAP = 0.3
NEARER = 1.0
EDGE = 2.5
REACH = (15.0, 30.0)
STEP = 0.25
GRID = 0.05
FAR = 6.0
COPPER_GAP = 0.15
# A pad placed by --only clears other nets' copper by the largest clearance r2's rules give our parts: the RF class's
# 0.2 mm (TI's DRV8711 nets take 0.178 mm, the .kicad_dru).
PAD_GAP = 0.2
FACING = 0.5
# Room (mm) a part keeps clear around it when placed, for the parts attached to it after.
ROOM = {"U201": 4.0, "L201": 1.0, "U202": 1.5, "Q101": 1.0, "U601": 1.0, "U603": 1.0, "U602": 1.5, "U604": 1.5,
        "U702": 1.0, "U802": 1.0, "U804": 1.5}
# (part, the part it serves, its pad there: a number or a net name), placed in this order.
ATTACH = [
    ("F101", "J101", "1"), ("Q101", "F101", "BAT_F"), ("D102", "Q101", "5"),
    ("R101", "Q101", "2"), ("C102", "Q101", "4"), ("D101", "Q101", "2"), ("R103", "Q101", "4"),
    ("C101", "R103", "PP_SS"), ("R102", "Q101", "2"),
    ("C103", "U301", "VBAT_SENSE"), ("R105", "U301", "VBAT_SENSE"), ("R104", "U301", "VBAT_SENSE"),
    ("U201", "D102", "VBAT"), ("C201", "U201", "VBAT"), ("C203", "U201", "VBAT"), ("L201", "U201", "5"),
    ("C204", "U201", "6"), ("C202", "U201", "VBAT"),
    ("C206", "L201", "+5V"), ("C207", "L201", "+5V"), ("C211", "L201", "+5V"), ("C208", "L201", "+5V"),
    ("R203", "U201", "8"), ("R204", "U201", "8"), ("R201", "U201", "2"), ("R202", "U201", "2"), ("C205", "U201", "7"),
    ("U202", "L201", "+5V"), ("C209", "U202", "1"), ("C210", "U202", "5"),
    ("R302", "U301", "5"), ("R301", "U301", "SPI1_SCK"), ("R705", "U301", "IMU_SCK"),
    ("U702", "U301", "SPI1_MISO"), ("C704", "U702", "8"), ("R702", "U702", "1"), ("R703", "U702", "3"),
    ("R704", "U702", "7"),
    ("C501", "U501", "33"), ("C504", "U501", "24"), ("R515", "U501", "18"),
    ("R517", "U501", "17"), ("R518", "U501", "8"),
    ("D505", "Q501", "MOT_R_P"), ("D506", "Q502", "MOT_R_N"), ("D507", "Q503", "MOT_L_P"), ("D508", "Q504", "MOT_L_N"),
    ("C503", "Q501", "VBAT"), ("C506", "Q503", "VBAT"), ("C505", "Q504", "VBAT"),
    ("C603", "J601", "6"), ("C607", "J602", "6"),
    ("U601", "J601", "3"), ("R603", "U601", "1"), ("R605", "U601", "2"), ("R604", "U601", "1"), ("R606", "U601", "2"),
    ("U602", "R604", "ENC_L_A_F"), ("C604", "U602", "1"), ("C605", "U602", "6"), ("C606", "U602", "+3V3"),
    ("F601", "J601", "2"), ("C601", "F601", "ENC_VCC"), ("C602", "F601", "ENC_VCC"),
    ("R601", "F601", "ENC_SRC"), ("R602", "F601", "ENC_SRC"),
    ("U603", "J602", "3"), ("R607", "U603", "1"), ("R609", "U603", "2"), ("R608", "U603", "1"), ("R610", "U603", "2"),
    ("U604", "R608", "ENC_R_A_F"), ("C608", "U604", "1"), ("C609", "U604", "6"), ("C610", "U604", "+3V3"),
    ("C701", "U701", "13"), ("C702", "U701", "8"), ("C703", "U701", "10"), ("R701", "U701", "22"),
    ("U801", "J801", "3"), ("F801", "J801", "2"), ("C824", "J801", "2"), ("R808", "U801", "1"), ("R809", "U801", "2"),
    ("U802", "U801", "QWIIC_SDA"), ("C802", "U802", "8"),
] + [(f"C{806 + k}", f"D{802 + k}", "4") for k in range(12)] + [
    ("R802", "D802", "3"), ("U804", "R802", "LED_BUF"), ("C801", "U804", "5"), ("R803", "U804", "2"),
    ("C805", "D807", "4"), ("R801", "U301", "38"), ("D801", "R801", "LED_G_A"),
]


def mm_of(v):
    return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)


def court(fp):
    """Courtyard box (left, top, right, bottom) in mm."""
    fp.BuildCourtyardCaches()
    c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    b = c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))


def polygon(poly_set, i):
    shell = [mm_of(poly_set.Outline(i).CPoint(k)) for k in range(poly_set.Outline(i).PointCount())]
    holes = [[mm_of(poly_set.Hole(i, j).CPoint(k)) for k in range(poly_set.Hole(i, j).PointCount())]
             for j in range(poly_set.HoleCount(i))]
    return Polygon(shell, holes)


def target(fps, ref, key):
    pads = [p for p in fps[ref].Pads() if p.GetNumber() == key] or \
        [p for p in fps[ref].Pads() if p.GetNetname().rsplit("/", 1)[-1] == key]
    if not pads:
        sys.exit(f"{ref} has no pad {key}")
    return pads[0]


def copper(board, layer=pcbnew.F_Cu):
    """The copper already on the board as areas our parts keep off, on the parts' side (layer: F.Cu, or B.Cu for parts
    on the back): its tracks and every via (half the width plus COPPER_GAP), and its pours other than GND fills (parts
    may sit in a GND fill; it flows round their pads)."""
    shapes = []
    for item in board.GetTracks():
        if item.GetClass() == "PCB_VIA":
            shapes.append(Point(mm_of(item.GetPosition())).buffer(pcbnew.ToMM(item.GetWidth(layer)) / 2 + COPPER_GAP))
        elif item.GetClass() == "PCB_TRACK" and item.GetLayer() == layer:
            shapes.append(LineString([mm_of(item.GetStart()), mm_of(item.GetEnd())]).buffer(
                pcbnew.ToMM(item.GetWidth()) / 2 + COPPER_GAP))
    for zone in board.Zones():
        if (not zone.GetIsRuleArea() and zone.GetLayer() == layer
                and zone.GetNetname().rsplit("/", 1)[-1] != "GND"):
            shapes.append(polygon(zone.Outline(), 0).buffer(COPPER_GAP))
    return shapes


def offsets(reach):
    n = int(reach / STEP)
    g = np.arange(-n, n + 1) * STEP
    dx, dy = np.meshgrid(g, g)
    dx, dy = dx.ravel(), dy.ravel()
    d = np.hypot(dx, dy)
    keep = d <= reach
    order = np.argsort(d[keep], kind="stable")
    return dx[keep][order], dy[keep][order]


class Place:
    """Legal spots for parts on one side of the board (side: F.Cu, or B.Cu for the back). The footprint keep-outs and
    the copper are that side's; the caller gives take() the courtyards of that side's parts only."""

    def __init__(self, board, side=pcbnew.F_Cu):
        outline = pcbnew.SHAPE_POLY_SET()
        board.GetBoardPolygonOutlines(outline, False)
        board_poly = unary_union([polygon(outline, i) for i in range(outline.OutlineCount())])
        self.inside = prep(board_poly.buffer(-EDGE))
        blocked = [polygon(z.Outline(), 0) for z in board.Zones()
                   if z.GetIsRuleArea() and z.GetDoNotAllowFootprints() and z.IsOnLayer(side)]
        blocked += copper(board, side)
        self.blocked = prep(unary_union(blocked)) if blocked else None
        self.taken = np.zeros((0, 4))
        self.grids = [offsets(reach) for reach in REACH]

    def fits(self, box, gap):
        t = self.taken
        if len(t) and np.any((box[0] < t[:, 2] + gap) & (t[:, 0] < box[2] + gap) &
                             (box[1] < t[:, 3] + gap) & (t[:, 1] < box[3] + gap)):
            return False
        shape = rect(*box)
        return self.inside.contains(shape) and not (self.blocked and self.blocked.intersects(shape))

    def take(self, box):
        self.taken = np.vstack([self.taken, np.array(box)[None, :]])

    def candidates(self, fp, pad, tx, ty, grid):
        """Every (distance, rotation, x, y, box) with the shared pad nearest the pin, nearest first."""
        net = pad.GetNetCode()
        rows = []
        for rot in (0.0, 90.0, 180.0, 270.0):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            pads = [p for p in fp.Pads() if p.GetNumber()]
            own = [p for p in pads if p.GetNetCode() == net] or pads
            ax, ay = mm_of(own[0].GetPosition())
            others = np.array([mm_of(p.GetPosition()) for p in pads if p is not own[0]] or [(1e9, 1e9)])
            l, t, r, b = court(fp)
            x = np.round((tx + grid[0] - ax) / GRID) * GRID
            y = np.round((ty + grid[1] - ay) / GRID) * GRID
            d = np.hypot(x + ax - tx, y + ay - ty)
            if len(pads) <= 3:
                nearest = np.min(np.hypot(x[:, None] + others[None, :, 0] - tx,
                                          y[:, None] + others[None, :, 1] - ty), axis=1) >= d - 1e-6
            else:
                cx, cy = np.mean([mm_of(p.GetPosition()) for p in pads], axis=0)
                nearest = np.hypot(x + cx - tx, y + cy - ty) >= d + FACING
            boxes = np.stack([x + l, y + t, x + r, y + b], axis=1)
            rows.append((d[nearest], np.full(nearest.sum(), rot), x[nearest], y[nearest], boxes[nearest]))
        d, rot, x, y, boxes = (np.concatenate(c) for c in zip(*rows))
        order = np.argsort(d, kind="stable")
        return d[order], rot[order], x[order], y[order], boxes[order]

    def first_legal(self, d, boxes, gap, limit, room):
        t = self.taken
        gap = gap + room
        free = ~np.any((boxes[:, None, 0] < t[None, :, 2] + gap) & (t[None, :, 0] < boxes[:, None, 2] + gap) &
                       (boxes[:, None, 1] < t[None, :, 3] + gap) & (t[None, :, 1] < boxes[:, None, 3] + gap), axis=1) \
            if len(t) else np.ones(len(boxes), bool)
        for i in np.nonzero(free & (d < limit))[0]:
            shape = rect(*boxes[i])
            if self.inside.contains(shape) and not (self.blocked and self.blocked.intersects(shape)):
                return i
        return None

    def attach(self, fp, pad, room):
        tx, ty = mm_of(pad.GetPosition())
        was = fp.GetOrientation(), fp.GetPosition()
        for grid in self.grids:
            d, rot, x, y, boxes = self.candidates(fp, pad, tx, ty, grid)
            best = self.first_legal(d, boxes, GAP, np.inf, room)
            closer = self.first_legal(d, boxes, MIN_GAP, (d[best] - NEARER) if best is not None else np.inf, room)
            pick = closer if closer is not None else best
            if pick is not None:
                break
        if pick is None:
            fp.SetOrientation(was[0])
            fp.SetPosition(was[1])
            return None
        fp.SetOrientationDegrees(float(rot[pick]))
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(x[pick])), pcbnew.FromMM(float(y[pick]))))
        self.take(court(fp))
        return float(d[pick]), MIN_GAP if pick is closer else GAP


def f_copper(board, layer=pcbnew.F_Cu):
    """The copper a part's pads must clear on their side (layer: F.Cu, or B.Cu for a part on the back), as (net,
    shape, bbox): every track, arc and via on it, and every pour on it but the GND fills (they flow round the pads)."""
    items = []
    for item in board.GetTracks():
        if item.GetClass() != "PCB_VIA" and item.GetLayer() != layer:
            continue
        items.append((item.GetNetCode(), item.GetEffectiveShape(layer), item.GetBoundingBox()))
    for zone in board.Zones():
        if zone.GetIsRuleArea() or not zone.IsOnLayer(layer):
            continue
        if zone.GetNetname().rsplit("/", 1)[-1] == "GND":
            continue
        items.append((zone.GetNetCode(), zone.Outline(), zone.GetBoundingBox()))
    return items


def pads_clear(fp, copper_items, layer=pcbnew.F_Cu):
    """Every pad of fp on layer clears all copper but its own net's by PAD_GAP (copper_items: f_copper of that layer)."""
    gap = pcbnew.FromMM(PAD_GAP)
    for pad in fp.Pads():
        if not pad.IsOnLayer(layer):
            continue
        shape = pad.GetEffectiveShape(layer)
        box = pad.GetBoundingBox()
        box.Inflate(gap)
        net = pad.GetNetCode()
        for other_net, other, obox in copper_items:
            if (other_net != net or net <= 0) and box.Intersects(obox) and other.Collide(shape, gap):
                return False
    return True


def only_stage(only):
    """Re-place the named parts alone (ATTACH parts at their pins, the others at the nearest free spot), every other part
    held where it is: for parts the copied copper now covers, once the board has copper of its own that a full run would
    treat as an obstacle to the parts on it. Here a spot is legal when the part's courtyard clears the other parts' (the
    0.5 mm assembly gap, then MIN_GAP), the edge and the footprint keep-outs, and its pads clear other nets' copper and
    F.Cu pours by PAD_GAP (its body may cross a track; its own nets' copper is a connection)."""
    board = pcbnew.LoadBoard(str(TARGET))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    unknown = sorted(set(only) - set(fps))
    if unknown:
        sys.exit(f"not on r2: {', '.join(unknown)}")
    start = {ref: (fps[ref].GetPosition(), fps[ref].GetOrientation()) for ref in only}
    place = Place(board)
    keepouts = [polygon(z.Outline(), 0) for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowFootprints()]
    place.blocked = prep(unary_union(keepouts)) if keepouts else None
    for ref, fp in fps.items():
        if ref not in only:
            place.take(court(fp))
    hosts = {ref: (host, key) for ref, host, key in ATTACH}
    stuck = []
    for ref in only:
        fp = fps[ref]
        if fp.IsLocked():
            sys.exit(f"{ref} is locked (an anchor): never moved")
        pad = target(fps, *hosts[ref]) if ref in hosts else next(iter(fp.Pads()))
        tx, ty = mm_of(pad.GetPosition())
        copper_items = f_copper(board)
        chosen = None
        for grid in place.grids:
            d, rot, x, y, boxes = place.candidates(fp, pad, tx, ty, grid)
            for gap in (GAP, MIN_GAP):
                t = place.taken
                free = ~np.any((boxes[:, None, 0] < t[None, :, 2] + gap) & (t[None, :, 0] < boxes[:, None, 2] + gap) &
                               (boxes[:, None, 1] < t[None, :, 3] + gap) & (t[None, :, 1] < boxes[:, None, 3] + gap),
                               axis=1)
                for i in np.nonzero(free)[0]:
                    shape = rect(*boxes[i])
                    if not place.inside.contains(shape) or (place.blocked and place.blocked.intersects(shape)):
                        continue
                    fp.SetOrientationDegrees(float(rot[i]))
                    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(x[i])), pcbnew.FromMM(float(y[i]))))
                    if pads_clear(fp, copper_items):
                        chosen = (float(d[i]), gap)
                        break
                if chosen:
                    break
            if chosen:
                break
        if chosen is None:
            fp.SetPosition(start[ref][0])
            fp.SetOrientation(start[ref][1])
            stuck.append(ref)
            continue
        place.take(court(fp))
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)
    for ref in only:
        now = fps[ref].GetPosition()
        moved = math.hypot(pcbnew.ToMM(now.x - start[ref][0].x), pcbnew.ToMM(now.y - start[ref][0].y))
        pin = (target(fps, *hosts[ref]) if ref in hosts else next(iter(fps[ref].Pads()))).GetPosition()
        near = min(math.hypot(pcbnew.ToMM(p.GetPosition().x - pin.x), pcbnew.ToMM(p.GetPosition().y - pin.y))
                   for p in fps[ref].Pads())
        print(f"  {ref}: moved {moved:.2f} mm; its nearest pad {near:.2f} mm from {hosts.get(ref, ('', ''))[0]} "
              f"{hosts.get(ref, ('', ''))[1]}" + (" (no free spot: left where it was)" if ref in stuck else ""))
    if stuck:
        sys.exit(1)


def stage():
    board = pcbnew.LoadBoard(str(TARGET))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    start = {ref: fp.GetPosition() for ref, fp in fps.items()}
    place = Place(board)
    listed = {ref for ref, _, _ in ATTACH} | {ref for ref, _ in RP.CLAMPS} | {ref for ref, *_ in RP.PARTS}
    for fp in board.GetFootprints():
        if fp.IsLocked() and fp.GetReference() not in listed:
            place.take(court(fp))
    for ref, x in RP.CLAMPS:
        fps[ref].SetLocked(False)
        RP.place(fps[ref], x, RP.CLAMP_Z, RP.CLAMP_ROTATION)
        place.take(court(fps[ref]))
    for ref, x, z, rot in RP.PARTS:
        RP.place(fps[ref], x, z, rot)
        place.take(court(fps[ref]))
    failed, far, tight = [], [], []
    for ref, host, key in ATTACH:
        fp = fps[ref]
        fp.SetLocked(False)
        result = place.attach(fp, target(fps, host, key), ROOM.get(ref, 0.0))
        if result is None:
            failed.append(f"{ref} (at {host} {key})")
            continue
        if result[0] > FAR:
            far.append(f"{ref} {result[0]:.1f} mm from {host} {key}")
        if result[1] == MIN_GAP:
            tight.append(ref)
    rest = sorted(fp.GetReference() for fp in board.GetFootprints()
                  if not fp.IsLocked() and fp.GetReference() not in listed)
    stuck = []
    for ref in rest:
        fp = fps[ref]
        box = court(fp)
        if place.fits(box, MIN_GAP):
            place.take(box)
        elif place.attach(fp, next(iter(fp.Pads())), 0.0) is None:
            stuck.append(ref)
    fills = [z for z in board.Zones() if not z.GetIsRuleArea()]
    if fills:
        pcbnew.ZONE_FILLER(board).Fill(fills)
    pcbnew.SaveBoard(str(TARGET), board)
    moved = sorted((ref, math.hypot(*(pcbnew.ToMM(a - b) for a, b in
                                       ((fps[ref].GetPosition().x, start[ref].x), (fps[ref].GetPosition().y, start[ref].y)))))
                   for ref in fps if fps[ref].GetPosition() != start[ref])
    print(f"placed {len(ATTACH) - len(failed)} of {len(ATTACH)} support parts at their pins, "
          f"{len(RP.CLAMPS) + len(RP.PARTS)} at D-060's spots; {len(tight)} at {MIN_GAP} mm")
    for line in far:
        print("  far:", line)
    for line in failed:
        print("  no spot:", line)
    print(f"moved this run: {len(moved)} parts" + (": " + ", ".join(f"{r} {d:.2f}" for r, d in moved) if moved else ""))
    for ref in stuck:
        print("  no free spot (left where it was):", ref)
    if failed or stuck:
        sys.exit(1)


def silk_stage():
    board = pcbnew.LoadBoard(str(TARGET))
    for fp in board.GetFootprints():
        B.label_fields(fp)
    fab_changed = []
    silk.report(*silk.layout(board, False, fab_changed=fab_changed), check=False)
    if fab_changed:
        print(f"references moved to the fab layer: {len(fab_changed)}")
    pcbnew.SaveBoard(str(TARGET), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="re-place the support parts at their pins")
    parser.add_argument("--silk", action="store_true", help="lay out the silkscreen labels (silk.py, D-052)")
    parser.add_argument("--only", nargs="+", metavar="REF", help="with --apply: re-place these parts alone")
    parser.add_argument("--pcbnew-stage", choices=("place", "silk"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pcbnew_stage:
        if args.pcbnew_stage == "silk":
            silk_stage()
        elif args.only:
            only_stage(args.only)
        else:
            stage()
        return
    if args.apply == args.silk:
        parser.error("give one of --apply, --silk")
    if args.only and not args.apply:
        parser.error("--only goes with --apply")
    project = PROJECT.read_bytes()
    result = subprocess.run([sys.executable, __file__, "--pcbnew-stage", "place" if args.apply else "silk"]
                            + (["--only", *args.only] if args.only else []))
    PROJECT.write_bytes(project)
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
