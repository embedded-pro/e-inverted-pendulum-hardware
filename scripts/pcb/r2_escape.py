#!/usr/bin/env python3
"""r2 routing from the MCU out (D-072): room round U301, its signals first, then the rest.

    python3 scripts/pcb/r2_escape.py --spread [--board PATH]          our parts out of the MCU zone (one shot)
    python3 scripts/pcb/r2_escape.py --caps [--board PATH]            our decoupling caps further out (CAPS, CAP_ZONE)
    python3 scripts/pcb/r2_escape.py --caps-back --board PATH         a scratch copy only: our 0402 caps at U301's pins
                                                                      on the back, under their pins (CAPS_BACK)
    python3 scripts/pcb/r2_escape.py --route mcu [--board PATH]       U301's supplies, then its signals, first
    python3 scripts/pcb/r2_escape.py --route simple|short|long|left   then route_simple (pass 1), route_maze
                                                                      --max-length 8 (pass 3), route_maze (pass 4) and
                                                                      pass 5's relaxed limits (D-071) on what is left
    python3 scripts/pcb/r2_escape.py --try-pins MAP --board PATH      a scratch copy only: U301's pads re-netted to a
                                                                      pin map (function pin per line), to compare maps
    python3 scripts/pcb/r2_escape.py --take-up REGEX --board PATH     a scratch copy only: the matching nets' tracks
                                                                      and vias removed, their pads left without a net
    python3 scripts/pcb/r2_escape.py --dead [--board PATH]            after a schematic drop: the tracks and vias of a
                                                                      net with fewer than two pads removed
    python3 scripts/pcb/r2_escape.py --unblock [--board PATH]         a via of ours out of another pin's only exit
                                                                      (UNBLOCK), along its own track
    python3 scripts/pcb/r2_escape.py --why [--nets REGEX] [--json FILE]   why each open connection stays open (reads
                                                                      only; with --inner --small-vias as r2 was routed)

Why (owner, 2026-11-30, "start by the MCU"): D-070 / D-071 left 25 signals open, most at U301's fan-out vias.
Between 5 and 8 mm from U301's centre r2 carried 4.4x the track per mm2 of the rest of the board (1.46 vs 0.33), almost
all of it U301's own nets running round the MCU close in; 11 of its signal pins face ST's RF strip (MB1355's F.Cu /
B.Cu GND pours, x -11.8..+18.2, y -12.7..-4.2 mm from U301's centre), which leaves them no way out.

--spread: our parts with no reason to sit at U301 leave the square of half-size ZONE round its centre: the nearest legal
spot (r2_place's rules: courtyard gap, edge, footprint keep-outs, the copies' copper) to the pin or part they serve
(r2_place.ATTACH), or to where they stand (the test pads). They go in ATTACH order, a part's own support parts after
it. Only SPREAD and the test pads move (with the parts attached to them); a part with no legal spot outside stays where
it is, an obstacle to the rest.

--route: route_maze (D-057 / D-058). --via-free MM: no new via within that Chebyshev distance of U301's centre, except
for U301's supplies (D-059's hops); off by default (the trial run: it cost the grounds and supplies near U301 their
vias). --small-vias: the fan-out's 0.25 / 0.15 mm via is offered too. --inner: L3 (In2.Cu) is a third signal layer
outside its hard pours, signal classes only (inner_layer). --band: ST's F.Cu strip ground gives way in BAND.
--nets REGEX: only the matching short net names. ZONE_COST can add a track cost near U301.
'mcu' routes only nets with a pad on U301: the MCU supply hops first (route_maze's MCU_REACH, D-059), then the
signals by ORDER; the supplies' other connections wait for the later passes.

--why (D-073): one terminal pair per missing connection (per net, the closest pairs that join its copper islands;
ground islands to the L2 plane only), each given to maze.Router.why with pass 5's limits (r2_maze.RELAXED) in a window
WHY_MARGIN round the pair. Per connection: the verdict, and for an enclosed end how far its pocket goes, how far the
terminal is from U301's pad ring, and what stands on the pocket's border. An end is "at the MCU" within NEAR_MCU of the
pad ring. Fill islands with no pad, via or track end have no terminal and are not listed (kicad-cli DRC counts them).
"""

import argparse
import math
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
MCU = "U301"
ZONE = 11.0
# The parts the owner agreed to move (2026-11-30): the VBAT divider (C103, its charge reservoir, stays at the ADC pin),
# BOOT0's pull-down, the status LED and its resistor, the flash's WP pull-up, the LDO; and the test pads. A part
# attached to one of them (r2_place.ATTACH) goes with it. The SPI clock resistors stay: source terminations at their
# pins.
SPREAD = {"R104", "R105", "R302", "R801", "D801", "R703", "U202"}
# (Chebyshev mm from U301's centre, cost multiplier), outermost first. Empty: a 2-4x cost near U301 made the A* search
# exhaust maze.MAX_EXPANSIONS and report "no path" where one exists (trial run, 2026-11-30); routing U301's nets first
# is what gives them the room.
ZONE_COST = ()
VIA_FREE = 0.0
SMALL_VIAS = ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15))
SUPPLIES = ("+3V3", "VDDA")
# The PWR_* classes on L3 (0.5 oz): None keeps them off it; a width (mm) lets them on at that width, on every layer of
# the route (the plugin's netclasses check wants 0.297 mm for PWR_0.6A on 0.5 oz, D-072).
INNER_POWER = None
# --caps (owner, 2026-11-30: "move the caps away from the MCU to free J301's lines"): our decoupling caps round U301 go
# to the nearest legal spot (r2_place's rules) with their courtyard outside the square of half-size CAP_ZONE round
# U301's centre, their supply pad towards the pin they serve; they stay locked anchors. Not moved: C301 (pin 30, under
# ST's RF strip), the bulk C306 and C311 / FB301 (already further out), and ST's copied caps.
# Each cap's pin is the one its schematic note names (schgen design/mcu.py: VDD 45 / 68, VBAT 1, VDDUSB 55, VDDA 14,
# VREF+ 13, NRST 8). A cap ends at most CAP_MAX mm from that pin (supply pad to pad centre), else it stays where it is.
CAPS = {"C302": "45", "C303": "68", "C304": "1", "C305": "55", "C310": "14", "C312": "13", "C313": "13", "C317": "8"}
CAP_ZONE = 6.6
CAP_MAX = 4.5
# --caps-back (owner, 2026-12-07: "Scratch trial first"): a trial of bottom-side parts, on a scratch copy only. Our
# 0402 caps that serve a U301 pin go to the back, under the pin: ST's DS11929 section 6.1.6 asks for the decoupling
# under the pins on the underside; D-048 put it on top, 1.95 to 3.89 mm from the pins (one-sided assembly, D-038). Not
# moved: ST's copied caps, the 0603 caps C310 / C313 and the bulk C306. A cap ends with its pad on the pin's net at
# most CAP_BACK_MAX mm from the pin (pad centres, seen through the board), else it stays on top.
CAPS_BACK = {"C301": "30", "C302": "45", "C303": "68", "C304": "1", "C305": "55", "C312": "13", "C317": "8"}
CAP_BACK_MAX = 1.5
CAP_BACK_TIER = 0.1
# A via hole keeps JLCPCB's minimum solder-mask web (0.10 mm, the pcb-design-rules fab table) from a pad of any net.
HOLE_WEB = 0.1
# --band (owner, 2026-11-30: "pour gives way in a band"): ST's F.Cu RF-strip ground gives way to our tracks in a band
# above U301's top pins, as ST's own pour does on MB1355 (its top-side pins route through it), and as its B.Cu ground
# already does below RF_BAND_Z (D-058). mm from U301's centre (x right, y down): east of the RF1 stub (x -1.99, 0.265
# mm) by 1.7 mm, below the RF_50 line (y -7.41, 0.6 mm) by 1.5 mm.
BAND = (-0.3, -5.6, 18.2, -4.1)
ORDER = "longest"
WHY_MARGIN = 12.0
NEAR_MCU = 6.0
FENCE_NAMES = 5
# (net, the via's spot, its new spot), board mm. DRV_BIN2's via stood 0.035 mm from the only track that leaves U501
# pin 12 (DRV_BIN1); 0.87 mm up its own track it clears that lane and the +3V3 track on L3.
UNBLOCK = (("DRV_BIN2", (105.49, 105.87), (105.49, 105.0)),)
STATE = {"win": None, "net": ""}
KEEP = []


def use(board):
    global TARGET, PROJECT
    TARGET = pathlib.Path(board).resolve()
    PROJECT = TARGET.with_suffix(".kicad_pro")


def short(net):
    return net.rsplit("/", 1)[-1]


# --spread

def spread():
    import pcbnew
    from shapely.geometry import box as rect
    from shapely.ops import unary_union
    from shapely.prepared import prep
    import r2_place as RPL
    RPL.TARGET = TARGET
    board = pcbnew.LoadBoard(str(TARGET))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    centre = fps[MCU].GetPosition()
    cx, cy = pcbnew.ToMM(centre.x), pcbnew.ToMM(centre.y)
    zone = rect(cx - ZONE, cy - ZONE, cx + ZONE, cy + ZONE)

    def in_zone(fp):
        return rect(*RPL.court(fp)).intersects(zone)

    hosts = {ref: (host, key) for ref, host, key in RPL.ATTACH}
    order = [ref for ref, _, _ in RPL.ATTACH]
    movers = {ref for ref, fp in fps.items() if not fp.IsLocked() and (ref in SPREAD or ref.startswith("TP"))
              and in_zone(fp)}
    # a part that moves takes its own support parts along (ATTACH: parts attached to it)
    grew = True
    while grew:
        grew = False
        for ref, (host, _) in hosts.items():
            if host in movers and ref not in movers and not fps[ref].IsLocked():
                movers.add(ref)
                grew = True
    movers = sorted(movers, key=lambda r: (order.index(r) if r in order else len(order), r))
    start = {ref: (fps[ref].GetPosition(), fps[ref].GetOrientation()) for ref in movers}
    place = RPL.Place(board)
    place.blocked = prep(unary_union([zone] + ([place.blocked.context] if place.blocked else [])))
    for ref, fp in fps.items():
        if ref not in movers:
            place.take(RPL.court(fp))
    stuck = []
    for ref in movers:
        fp = fps[ref]
        if ref in hosts:
            result = place.attach(fp, RPL.target(fps, *hosts[ref]), RPL.ROOM.get(ref, 0.0))
        else:
            result = place_free(place, fp, RPL)
        if result is None:
            fp.SetPosition(start[ref][0])
            fp.SetOrientation(start[ref][1])
            place.take(RPL.court(fp))
            stuck.append(ref)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)
    for ref in movers:
        p = fps[ref].GetPosition()
        moved = math.hypot(pcbnew.ToMM(p.x - start[ref][0].x), pcbnew.ToMM(p.y - start[ref][0].y))
        cheb = max(abs(pcbnew.ToMM(p.x) - cx), abs(pcbnew.ToMM(p.y) - cy))
        print(f"  {ref:6s} moved {moved:5.2f} mm, now {cheb:5.2f} mm from {MCU}'s centre"
              + (f" (at {hosts[ref][0]} {hosts[ref][1]})" if ref in hosts else "")
              + (" no spot outside the zone: kept where it was" if ref in stuck else ""))
    print(f"{len(movers) - len(stuck)} of {len(movers)} parts out of the {2 * ZONE:.0f} mm square round {MCU}")


def caps():
    import pcbnew
    from shapely.geometry import box as rect
    from shapely.ops import unary_union
    from shapely.prepared import prep
    import r2_place as RPL
    RPL.TARGET = TARGET
    board = pcbnew.LoadBoard(str(TARGET))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    mcu = fps[MCU]
    M_MM = pcbnew.FromMM
    centre = mcu.GetPosition()
    cx, cy = pcbnew.ToMM(centre.x), pcbnew.ToMM(centre.y)
    zone = rect(cx - CAP_ZONE, cy - CAP_ZONE, cx + CAP_ZONE, cy + CAP_ZONE)
    start = {ref: (fps[ref].GetPosition(), fps[ref].GetOrientation()) for ref in CAPS}
    pins = {ref: next(p for p in mcu.Pads() if p.GetNumber() == pin) for ref, pin in CAPS.items()}
    place = RPL.Place(board)
    place.blocked = prep(unary_union([zone] + ([place.blocked.context] if place.blocked else [])))
    stuck = []
    for ref in CAPS:
        fp = fps[ref]
        place.taken = place.taken[:0]
        for other, ofp in fps.items():
            if other != ref:
                place.take(RPL.court(ofp))
        fp.SetLocked(False)
        placed = place.attach(fp, pins[ref], 0.0)
        far = placed is not None and min((q.GetPosition() - pins[ref].GetPosition()).EuclideanNorm() for q in fp.Pads()
                                         if q.GetNetCode() == pins[ref].GetNetCode()) > M_MM(CAP_MAX)
        if placed is None or far:
            fp.SetPosition(start[ref][0])
            fp.SetOrientation(start[ref][1])
            stuck.append(ref)
        fp.SetLocked(True)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)
    for ref in CAPS:
        fp = fps[ref]
        p = fp.GetPosition()
        moved = math.hypot(pcbnew.ToMM(p.x - start[ref][0].x), pcbnew.ToMM(p.y - start[ref][0].y))
        near = min(pcbnew.ToMM((q.GetPosition() - pins[ref].GetPosition()).EuclideanNorm()) for q in fp.Pads()
                   if q.GetNetCode() == pins[ref].GetNetCode())
        print(f"  {ref:5s} moved {moved:4.2f} mm; its supply pad {near:4.2f} mm from {MCU} pin {pins[ref].GetNumber()}"
              + (f" (no spot outside within {CAP_MAX} mm: kept)" if ref in stuck else ""))


# --caps-back

def on_pads(board, fp):
    """The tracks and vias of fp's own nets that end on one of its pads."""
    hits = []
    for pad in fp.Pads():
        for item in board.GetTracks():
            if item.GetNetCode() != pad.GetNetCode():
                continue
            if item.GetClass() == "PCB_VIA":
                ends = [item.GetPosition()]
            elif pad.IsOnLayer(item.GetLayer()):
                ends = [item.GetStart(), item.GetEnd()]
            else:
                continue
            if any(pad.HitTest(end) for end in ends):
                hits.append(item)
    return hits


def near(window, items):
    """The items (their bounding box third) that touch the window."""
    return [item for item in items if window.Intersects(item[2])]


def holes_clear(fp, holes, layer, mask):
    """No via hole in or at a pad's solder-mask opening, whatever the via's net (HOLE_WEB): an open hole there draws
    the solder off the pad."""
    import pcbnew
    for pad in fp.Pads():
        if not pad.IsOnLayer(layer):
            continue
        shape = pad.GetEffectiveShape(layer)
        margin = max(0, pad.GetSolderMaskExpansion(mask)) + pcbnew.FromMM(HOLE_WEB)
        for at, drill, box in holes:
            if box.Intersects(pad.GetBoundingBox()) and shape.Collide(pcbnew.SHAPE_CIRCLE(at, drill // 2), margin):
                return False
    return True


def back_spot(place, fp, pin, centre, grid, items, holes, RPL):
    """The legal spot on the back with fp's pad on the pin's net nearest the pin; at one distance (in steps of
    CAP_BACK_TIER), the spot nearest U301's centre first (the other pad towards the exposed pad's ground vias). None
    when there is none within CAP_BACK_MAX."""
    import numpy as np
    import pcbnew
    from shapely.geometry import box as rect
    tx, ty = RPL.mm_of(pin.GetPosition())
    d, rot, x, y, boxes = place.candidates(fp, pin, tx, ty, grid)
    inward = np.hypot(x - centre[0], y - centre[1])
    order = np.lexsort((inward, np.floor(d / CAP_BACK_TIER)))
    order = order[d[order] <= CAP_BACK_MAX + 1e-6]
    taken = place.taken
    for gap in (RPL.GAP, RPL.MIN_GAP):
        for i in order:
            b = boxes[i]
            if len(taken) and np.any((b[0] < taken[:, 2] + gap) & (taken[:, 0] < b[2] + gap) &
                                     (b[1] < taken[:, 3] + gap) & (taken[:, 1] < b[3] + gap)):
                continue
            shape = rect(*b)
            if not place.inside.contains(shape) or (place.blocked and place.blocked.intersects(shape)):
                continue
            fp.SetOrientationDegrees(float(rot[i]))
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(x[i])), pcbnew.FromMM(float(y[i]))))
            if RPL.pads_clear(fp, items, pcbnew.B_Cu) and holes_clear(fp, holes, pcbnew.B_Cu, pcbnew.B_Mask):
                return float(d[i]), gap
    return None


def caps_back():
    """Scratch only: CAPS_BACK flipped to the back, each at the nearest legal spot under its pin. A spot is legal when
    the courtyard clears the other back-side courtyards (r2_place's GAP, then MIN_GAP), the edge and the back's
    footprint keep-outs; the pads clear other nets' B.Cu copper, every other-net via and the through-hole pads by
    r2_place's PAD_GAP; and no via hole lies in a pad's mask opening. A cap with copper on its pads stays on top (a
    copied or routed connection is never taken up here: run this before the routing passes). The caps stay locked."""
    import numpy as np
    import pcbnew
    from shapely.ops import unary_union
    from shapely.prepared import prep
    import r2_place as RPL
    RPL.TARGET = TARGET
    board = pcbnew.LoadBoard(str(TARGET))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    mcu = fps[MCU]
    back = pcbnew.B_Cu
    centre = RPL.mm_of(mcu.GetPosition())
    pins = {ref: next(p for p in mcu.Pads() if p.GetNumber() == pin) for ref, pin in CAPS_BACK.items()}
    place = RPL.Place(board, back)
    keepouts = [RPL.polygon(z.Outline(), 0) for z in board.Zones()
                if z.GetIsRuleArea() and z.GetDoNotAllowFootprints() and z.IsOnLayer(back)]
    place.blocked = prep(unary_union(keepouts)) if keepouts else None
    for ref, fp in fps.items():
        if fp.IsFlipped() and ref not in CAPS_BACK:
            place.take(RPL.court(fp))
    copper = RPL.f_copper(board, back)
    copper += [(p.GetNetCode(), p.GetEffectiveShape(back), p.GetBoundingBox()) for ref, fp in fps.items()
               if ref not in CAPS_BACK for p in fp.Pads() if p.IsOnLayer(back)]
    vias = [(t.GetPosition(), t.GetDrillValue(), t.GetBoundingBox()) for t in board.GetTracks()
            if t.GetClass() == "PCB_VIA"]
    n = int(CAP_BACK_MAX / RPL.GRID)
    g = np.arange(-n, n + 1) * RPL.GRID
    grid = tuple(v.ravel() for v in np.meshgrid(g, g))
    reach = pcbnew.FromMM(CAP_BACK_MAX + 3.0)
    rows, moved = [], 0
    for ref, pin in pins.items():
        fp = fps[ref]
        if fp.IsFlipped():
            rows.append((ref, pin, "already on the back"))
            place.take(RPL.court(fp))
            continue
        if on_pads(board, fp):
            rows.append((ref, pin, "copper on its pads: kept on top"))
            continue
        start = fp.GetPosition(), fp.GetOrientation()
        fp.SetLocked(False)
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        window = pin.GetBoundingBox()
        window.Inflate(reach)
        spot = back_spot(place, fp, pin, centre, grid, near(window, copper), near(window, vias), RPL)
        if spot is None:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientation(start[1])
            fp.SetPosition(start[0])
            rows.append((ref, pin, f"no legal spot within {CAP_BACK_MAX} mm of its pin: kept on top"))
        else:
            place.take(RPL.court(fp))
            copper += [(p.GetNetCode(), p.GetEffectiveShape(back), p.GetBoundingBox()) for p in fp.Pads()]
            moved += 1
            rows.append((ref, pin, f"on the back, {spot[1]} mm courtyard gap"))
        fp.SetLocked(True)
    for ref, pin, note in rows:
        fp = fps[ref]
        x, y = RPL.mm_of(fp.GetPosition())
        own = min(pcbnew.ToMM((q.GetPosition() - pin.GetPosition()).EuclideanNorm()) for q in fp.Pads()
                  if q.GetNetCode() == pin.GetNetCode())
        print(f"  {ref:5s} {MCU} pin {pin.GetNumber():>2s} ({short(pin.GetNetname())}): at ({x:.2f}, {y:.2f}), "
              f"{fp.GetOrientationDegrees():.0f} deg, its pad {own:4.2f} mm from the pin; {note}")
    on_back = sum(1 for ref in CAPS_BACK if fps[ref].IsFlipped())
    print(f"{on_back} of {len(CAPS_BACK)} caps on the back, each within {CAP_BACK_MAX} mm of its pin")
    if not moved:
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)


def band_patch(M, centre):
    """ST's F.Cu RF-strip ground (MB1355 F.Cu GND) gives way in BAND: the router treats it as soft there."""
    import pcbnew
    cx, cy = centre.x, centre.y
    soft_fill, bridges = M.soft_fill, M.bridges
    current = {}

    def soft(zone):
        current["zone"] = zone.GetZoneName()
        return soft_fill(zone) or current["zone"] == "MB1355 F.Cu GND"

    def hard_part():
        if current.get("zone") != "MB1355 F.Cu GND":
            return bridges()
        poly = pcbnew.SHAPE_POLY_SET()
        poly.NewOutline()
        big = M.mm(500)
        for x, y in ((-big, -big), (big, -big), (big, big), (-big, big)):
            poly.Append(int(cx + x), int(cy + y))
        band = pcbnew.SHAPE_POLY_SET()
        band.NewOutline()
        x0, y0, x1, y1 = BAND
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            band.Append(int(cx + M.mm(x)), int(cy + M.mm(y)))
        poly.BooleanSubtract(band)
        return poly
    M.soft_fill, M.bridges = soft, hard_part


def place_free(place, fp, RPL):
    """A part with no host (a test pad): the nearest legal spot to where it stands."""
    x0, y0 = RPL.mm_of(fp.GetPosition())
    l, t, r, b = RPL.court(fp)
    for grid in place.grids:
        for dx, dy in zip(*grid):
            box = (l + dx, t + dy, r + dx, b + dy)
            if place.fits(box, RPL.GAP) or place.fits(box, RPL.MIN_GAP):
                fp.SetPosition(pcbnew_vec(x0 + dx, y0 + dy))
                place.take(RPL.court(fp))
                return (math.hypot(dx, dy), RPL.GAP)
    return None


def pcbnew_vec(x, y):
    import pcbnew
    return pcbnew.VECTOR2I(pcbnew.FromMM(round(x / 0.05) * 0.05), pcbnew.FromMM(round(y / 0.05) * 0.05))


# --try-pins

def try_pins(path):
    """Scratch only: U301's pads re-netted to a pin map ('FUNCTION PIN ...' per line, the net named as the function;
    NET~2 is the net's second pin); pads that lose their function get no net."""
    import pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    mcu = board.FindFootprintByReference(MCU)
    by_name = {}
    import csv
    for row in csv.DictReader(open(r2_seed.B.ROOT / "pin-data" / "stm32wb55rgvx_vfqfpn68.csv")):
        by_name[row["name"]] = row["number"]
    nets = {short(str(name)): net for name, net in board.GetNetsByName().items()}
    wanted = {}
    for line in open(path):
        if not line.strip() or line.startswith("#"):
            continue
        function, pin = line.split()[:2]
        wanted[by_name[pin]] = function.split("~")[0]
    functions = set(wanted.values())
    for pad in mcu.Pads():
        old = short(pad.GetNetname())
        if pad.GetNumber() in wanted:
            pad.SetNet(nets[wanted[pad.GetNumber()]])
        elif old in functions:
            pad.SetNetCode(0)
    pcbnew.SaveBoard(str(TARGET), board)
    print(f"{len(wanted)} functions put on their pins")
    import r2_place as RPL
    RPL.TARGET = TARGET
    RPL.only_stage([ref for ref, host, key in RPL.ATTACH if host == MCU and not key.isdigit()])


# --take-up

def take_up(pattern):
    """Scratch only: what the room of some nets is worth, before the schematic drops them (D-073). The tracks and vias
    of the nets whose short name matches go, and their pads lose the net, so no later pass routes them again."""
    import re
    import pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    regex = re.compile(pattern)
    gone = [t for t in board.GetTracks() if regex.fullmatch(short(t.GetNetname()))]
    length = sum(t.GetLength() for t in gone if t.GetClass() != "PCB_VIA") / 1e6
    vias = sum(1 for t in gone if t.GetClass() == "PCB_VIA")
    for t in gone:
        board.Remove(t)
    pads = [p for fp in board.GetFootprints() for p in fp.Pads() if regex.fullmatch(short(p.GetNetname()))]
    for p in pads:
        p.SetNetCode(0)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)
    print(f"taken up: {len(gone) - vias} tracks ({length:.1f} mm), {vias} vias; {len(pads)} pads without a net")


def dead():
    """After a schematic drop (D-073): a net with fewer than two pads has nothing to join, so its tracks and vias go.
    Repeatable: a no-op on a board with none."""
    from collections import Counter
    import pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    pads = Counter(p.GetNetCode() for fp in board.GetFootprints() for p in fp.Pads())
    gone = [t for t in board.GetTracks() if pads[t.GetNetCode()] < 2]
    if not gone:
        print("no copper on a net with fewer than two pads")
        sys.exit(3)
    nets = sorted({short(t.GetNetname()) for t in gone})
    vias = sum(1 for t in gone if t.GetClass() == "PCB_VIA")
    length = sum(t.GetLength() for t in gone if t.GetClass() != "PCB_VIA") / 1e6
    for t in gone:
        board.Remove(t)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)
    print(f"removed: {len(gone) - vias} tracks ({length:.1f} mm), {vias} vias of {', '.join(nets)}")


def on_segment(track, x, y, slack=0.005):
    ax, ay, bx, by = (v / 1e6 for v in (track.GetStart().x, track.GetStart().y, track.GetEnd().x, track.GetEnd().y))
    length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    if not length:
        return False
    along = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length
    across = abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / length
    return -slack <= along <= length + slack and across <= slack


def unblock():
    """A via of ours that stands in another pin's only exit moves along its own track (D-073, docs/relayout.md).
    UNBLOCK: (net, where the via is, where it goes). On a layer where one track of the net ends at the via, that end
    follows it; on a layer where two meet there, they stay and the new spot must lie on one of them. DRC judges the
    result. Repeatable: a no-op once no via of UNBLOCK is at its old spot."""
    import pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    tracks = list(board.GetTracks())
    moved = 0
    for net, (x0, y0), (x1, y1) in UNBLOCK:
        def here(point):
            return abs(point.x / 1e6 - x0) < 0.02 and abs(point.y / 1e6 - y0) < 0.02
        mine = [t for t in tracks if short(t.GetNetname()) == net]
        via = next((t for t in mine if t.GetClass() == "PCB_VIA" and here(t.GetStart())), None)
        if via is None:
            continue
        spot = pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1))
        for layer in {t.GetLayer() for t in mine if t.GetClass() != "PCB_VIA"}:
            ends = [t for t in mine if t.GetClass() != "PCB_VIA" and t.GetLayer() == layer
                    and (here(t.GetStart()) or here(t.GetEnd()))]
            if len(ends) == 1:
                (ends[0].SetStart if here(ends[0].GetStart()) else ends[0].SetEnd)(spot)
            elif ends and not any(on_segment(t, x1, y1) for t in ends):
                sys.exit(f"--unblock: {net}'s tracks on {board.GetLayerName(layer)} do not pass ({x1}, {y1}); nothing saved")
        via.SetPosition(spot)
        moved += 1
        print(f"{net}: via ({x0}, {y0}) -> ({x1}, {y1})")
    if not moved:
        print("no via of UNBLOCK at its old spot")
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
    pcbnew.SaveBoard(str(TARGET), board)


# --route

def zone_patch(M, centre):
    import numpy as np
    cx, cy = centre.x, centre.y
    init = M.Window.__init__

    def window(self, box, origin, pitch=M.PITCH):
        init(self, box, origin, pitch)
        STATE["win"] = self
    M.Window.__init__ = window
    masks = M.Router.masks

    def zoned(self, *args, **kwargs):
        free, via_ok, cost = masks(self, *args, **kwargs)
        win = STATE["win"]
        xs = np.abs(win.x0 + np.arange(win.nx) * win.p - cx) / 1e6
        ys = np.abs(win.y0 + np.arange(win.ny) * win.p - cy) / 1e6
        cheb = np.maximum(xs[None, :], ys[:, None])
        mult = np.ones(cheb.shape, dtype=np.uint16)
        for reach, factor in ZONE_COST:
            mult[cheb < reach] = factor
        cost = [np.minimum(255, c.astype(np.uint16) * mult).astype(np.uint8) for c in cost]
        if VIA_FREE and STATE["net"] not in SUPPLIES:
            via_ok = via_ok & (cheb >= VIA_FREE)
        return free, via_ok, cost
    M.Router.masks = zoned
    route = M.Router.route

    def named(self, a, b, width, *args, **kwargs):
        STATE["net"] = short(a.item.GetNetname())
        return route(self, a, b, width, *args, **kwargs)
    M.Router.route = named


def mcu_first(RM, mcu_nets):
    candidates = RM.candidates

    def chosen(board, islands, found, plane, max_length):
        pairs = [p for p in candidates(board, islands, found, plane, max_length) if p[1] in mcu_nets]
        centre = board.FindFootprintByReference(MCU).GetPosition()
        supply = [p for p in pairs if RM.mcu_supply(p[1], p[2], p[3], centre)]
        rest = [p for p in pairs if p[1] not in SUPPLIES]
        if ORDER == "longest":
            rest.sort(key=lambda p: (-p[0], p[1]))
        return supply + rest
    RM.candidates = chosen


def inner_layer(M, RS):
    """L3 (In2.Cu) as a third signal layer (owner, 2026-11-30; ST routes MB1355's top-side MCU pins on its inner
    layers): maze routes on it outside its hard pours (the L3 VBAT corridor, ST's In2 RF-strip ground, TI's pours),
    and L3's GND fill gives way like the outer GND fills (maze.soft_fill). A via or a through-hole pad can start or end
    a route on it directly. L2 stays solid. The PWR_* classes stay off it: L3 is 0.5 oz, where the plugin's netclasses
    check wants 0.297 mm for PWR_0.6A against 0.15 mm outside (D-072)."""
    import pcbnew
    M.LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu)
    layers = RS.Terminal.layers

    def with_inner(self):
        found = layers(self)
        if self.kind == "via" or (self.kind == "pad" and self.item.HasHole()):
            found = found + [pcbnew.In2_Cu]
        return found
    RS.Terminal.layers = with_inner
    route = M.Router.route

    def inner_width(self, a, b, width, *args, **kwargs):
        if a.item.GetNetClassName().startswith("PWR_") and kwargs.get("layers") is None and len(args) < 3:
            if INNER_POWER is None:
                kwargs["layers"] = (0, 1)
            else:
                width = max(width, pcbnew.FromMM(INNER_POWER))
        return route(self, a, b, width, *args, **kwargs)
    M.Router.route = inner_width


# --why

def gaps(RS, RM, board, islands, plane):
    """One terminal pair per missing connection: (length mm, net, a, b), closest first within a net."""
    import itertools
    from collections import defaultdict
    found = []
    for terms in RS.terminals(board).values():
        skip = RM.escaped(islands, terms)
        groups = defaultdict(list)
        for t in terms:
            if RS.uid(t.item) not in skip:
                groups[islands.find(RS.uid(t.item))].append(t)
        name = RS.short(terms[0].item.GetNetname()) if terms else ""
        pairs = []
        for p, q in itertools.combinations(groups, 2):
            if name == RM.GND and plane not in (p, q):
                continue
            a, b = min(((a, b) for a in groups[p] for b in groups[q]),
                       key=lambda ab: (ab[1].at - ab[0].at).EuclideanNorm())
            pairs.append(((b.at - a.at).EuclideanNorm() / 1e6, p, q, a, b))
        joined = {root: root for root in groups}

        def find(root):
            while joined[root] != root:
                root = joined[root]
            return root
        for length, p, q, a, b in sorted(pairs, key=lambda pair: pair[0]):
            if find(p) != find(q):
                joined[find(p)] = find(q)
                found.append((length, name, a, b))
    return sorted(found, key=lambda gap: (gap[1], gap[0]))


def why_row(M, router, mcu, length, name, a, b):
    """One connection's diagnosis as a plain dict (no pcbnew objects)."""
    ring = max(max(abs(p.GetPosition().x - mcu.GetPosition().x), abs(p.GetPosition().y - mcu.GetPosition().y))
               for p in mcu.Pads() if p.GetNumber().isdigit())
    power = a.item.GetNetClassName().startswith("PWR_") and INNER_POWER is None
    layers = (0, 1) if power and len(M.LAYERS) > 2 else None
    width = M.RS.link_width(a.item.GetNetClassName(), a, b)
    result = router.why(a, b, width, layers, WHY_MARGIN)
    row = {"net": name, "class": a.item.GetNetClassName(), "a": a.name(), "b": b.name(), "length": round(length, 2),
           "verdict": result["verdict"]}
    for key, term in (("a", a), ("b", b)):
        side = result[key]
        centre = mcu.GetPosition()
        away = max(abs(term.at.x - centre.x), abs(term.at.y - centre.y)) - ring
        row[f"{key}_from_mcu"] = round(max(0.0, away / 1e6), 2)
        if side is not None and not side["open"]:
            row[f"{key}_pocket"] = round(side["extent"], 2)
            row[f"{key}_fence"] = [[n, round(share, 2)] for n, share in side["fence"][:FENCE_NAMES]]
    return row


def why(M, RM, RS, board, pattern, out):
    import json
    import re
    import r2_maze
    import r2_reach
    r2_maze.relax(M, RM)
    world = RS.World(board)
    islands = RS.Islands(board)
    router = M.Router(board, world, islands)
    mcu = board.FindFootprintByReference(MCU)
    wanted = r2_reach.signals()
    rows = []
    for length, name, a, b in gaps(RS, RM, board, islands, islands.find(RS.uid(world.plane))):
        if pattern and not re.fullmatch(pattern, name):
            continue
        row = why_row(M, router, mcu, length, name, a, b)
        row["group"] = "mcu" if r2_reach.mcu_net(name, wanted) else "rest"
        rows.append(row)
        print(f"{row['net']:13} {row['a']:>24} -> {row['b']:<24} {row['length']:6.2f} mm  {row['verdict']}", flush=True)
        for key in ("a", "b"):
            if f"{key}_pocket" in row:
                fence = ", ".join(f"{n} {share:.0%}" for n, share in row[f"{key}_fence"])
                print(f"    {key}: pocket {row[f'{key}_pocket']:.2f} mm, {row[f'{key}_from_mcu']:.2f} mm from {MCU}: "
                      f"{fence}", flush=True)
    for group in ("mcu", "rest"):
        mine = [r for r in rows if r["group"] == group]
        enclosed = [r for r in mine if "enclosed" in r["verdict"]]
        at_mcu = [r for r in enclosed if any(f"{k}_pocket" in r and r[f"{k}_from_mcu"] <= NEAR_MCU for k in "ab")]
        print(f"{group}: {len(mine)} connections, {len(enclosed)} with an enclosed end, {len(at_mcu)} of them within "
              f"{NEAR_MCU:.0f} mm of {MCU}'s pads; verdicts: "
              + ", ".join(f"{v} {sum(1 for r in mine if r['verdict'] == v)}"
                          for v in sorted({r['verdict'] for r in mine})))
    if out:
        pathlib.Path(out).write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")


def stage(step, via_free=None, small_vias=False, inner=False, band=False, nets=None, inner_power=None, out=None):
    global VIA_FREE, INNER_POWER
    if inner_power is not None:
        INNER_POWER = inner_power
    if via_free is not None:
        VIA_FREE = via_free
    import pcbnew
    import board as B
    B.pcbnew = pcbnew
    B.BOARD, B.PROJECT = TARGET, PROJECT
    if step == "spread":
        spread()
        return
    if step == "caps":
        caps()
        return
    if step == "capsback":
        caps_back()
        return
    if step.startswith("pins:"):
        try_pins(step[5:])
        return
    if step.startswith("takeup:"):
        take_up(step[7:])
        return
    if step == "dead":
        dead()
        return
    if step == "unblock":
        unblock()
        return
    import maze as M
    import route_maze as RM
    import route_simple as RS
    import r2_maze
    board = pcbnew.LoadBoard(str(TARGET))
    mcu = board.FindFootprintByReference(MCU)
    zone_patch(M, mcu.GetPosition())
    if band:
        band_patch(M, mcu.GetPosition())
    if small_vias:
        M.VIA_SIZES = SMALL_VIAS
    if inner:
        inner_layer(M, RS)
    if step == "why":
        why(M, RM, RS, board, nets, out)
        sys.exit(3)
    if nets:
        r2_maze.only(RM, nets)
    if step == "mcu":
        nets = {short(p.GetNetname()) for p in mcu.Pads() if p.GetNetCode() > 0} - {"GND"}
        mcu_first(RM, nets)
        RM.stage(None, None)
    elif step == "simple":
        RS.stage()
    elif step == "short":
        RM.stage(8.0, None)
    elif step == "long":
        RM.stage(None, None)
    elif step == "left":
        r2_maze.relax(M, RM)
        RM.stage(None, None)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = parser.add_mutually_exclusive_group(required=True)
    steps.add_argument("--spread", action="store_const", const="spread", dest="step", help="parts out of the zone")
    steps.add_argument("--caps", action="store_const", const="caps", dest="step",
                       help="our decoupling caps outside CAP_ZONE round U301")
    steps.add_argument("--caps-back", action="store_const", const="capsback", dest="step",
                       help="scratch only: CAPS_BACK to the back, under their U301 pins")
    steps.add_argument("--route", choices=("mcu", "simple", "short", "long", "left"), dest="step",
                       help="a routing pass with the zone round U301")
    steps.add_argument("--try-pins", metavar="MAP", help="scratch only: re-net U301's pads to a pin map")
    steps.add_argument("--take-up", metavar="REGEX", help="scratch only: remove the matching nets' copper")
    steps.add_argument("--dead", action="store_const", const="dead", dest="step",
                       help="remove the copper of nets with fewer than two pads (after a schematic drop)")
    steps.add_argument("--unblock", action="store_const", const="unblock", dest="step",
                       help="move the vias of UNBLOCK out of another pin's only exit")
    steps.add_argument("--why", action="store_const", const="why", dest="step",
                       help="why each open connection stays open (reads only)")
    steps.add_argument("--pcbnew-stage", dest="stage", help=argparse.SUPPRESS)
    parser.add_argument("--board", type=pathlib.Path, help="a scratch copy of r2's folder's board instead of r2's")
    parser.add_argument("--via-free", type=float, help="with --route: no new via within this Chebyshev mm of U301")
    parser.add_argument("--inner", action="store_true", help="with --route: L3 (In2.Cu) as a third signal layer")
    parser.add_argument("--band", action="store_true", help="with --route: ST's F.Cu strip ground gives way in BAND")
    parser.add_argument("--small-vias", action="store_true",
                        help="with --route: the fan-out's 0.25 / 0.15 mm via (D-048) after 0.6 / 0.3 and 0.45 / 0.2")
    parser.add_argument("--inner-power", type=float, metavar="MM",
                        help="with --inner: the PWR_* classes on L3 too, at this width (INNER_POWER)")
    parser.add_argument("--nets", metavar="REGEX",
                        help="with --route short / long / left and --why: only the matching short net names")
    parser.add_argument("--json", type=pathlib.Path, metavar="FILE", help="with --why: write the rows here")
    args = parser.parse_args()
    if args.board:
        use(args.board)
    if args.stage:
        stage(args.stage, args.via_free, args.small_vias, args.inner, args.band, args.nets, args.inner_power,
              args.json)
        return
    if args.take_up:
        step = f"takeup:{args.take_up}"
    else:
        step = args.step or f"pins:{pathlib.Path(args.try_pins).resolve()}"
    if step.startswith(("pins:", "takeup:")) and not args.board:
        parser.error("--try-pins and --take-up break schematic parity: only on a scratch copy (--board)")
    if step == "capsback" and not args.board:
        parser.error("--caps-back is a trial: parts on the back are the owner's decision (D-048), so only on a "
                     "scratch copy (--board)")
    project = PROJECT.read_bytes()
    command = [sys.executable, __file__, "--pcbnew-stage", step]
    if args.board:
        command += ["--board", str(TARGET)]
    if args.via_free is not None:
        command += ["--via-free", str(args.via_free)]
    if args.small_vias:
        command += ["--small-vias"]
    if args.inner:
        command += ["--inner"]
    if args.band:
        command += ["--band"]
    if args.nets:
        command += ["--nets", args.nets]
    if args.inner_power is not None:
        command += ["--inner-power", str(args.inner_power)]
    if args.json:
        command += ["--json", str(args.json.resolve())]
    result = subprocess.run(command)
    PROJECT.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
