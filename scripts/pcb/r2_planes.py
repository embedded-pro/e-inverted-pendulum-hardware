#!/usr/bin/env python3
"""r2's planes and back side, after the owner's 4376cf2 (D-088 to D-093): six one-shot steps, in this order.

    python3 scripts/pcb/r2_planes.py --back       [--board PATH]   D-090, D-091
    python3 scripts/pcb/r2_planes.py --mcu-vias   [--board PATH]   D-092
    python3 scripts/pcb/r2_planes.py --strip      [--board PATH]   D-088
    python3 scripts/pcb/r2_planes.py --planes     [--board PATH]   D-089
    python3 scripts/pcb/r2_planes.py --decoupling [--board PATH]   D-092
    python3 scripts/pcb/r2_planes.py --c318       [--board PATH]   D-093

Start from the owner's 4376cf2 with the schematic of D-087 (U301's signals off its antenna side) synced by the plugin's
pcb-placement/sync.py. Nothing is routed here but the plane feeds' own stubs.

  --back:     the copper on the pads of U301's SMPS parts and of its BOOT0 pull-down goes (the SMPS_LX, SMPS_MID,
              VFBSMPS and BOOT0 tracks and vias, and the ground stubs of C309 / C314 / C318); the parts go to the back
              under their pins with r2_escape's caps_back placer, in passes (BACK_PASSES), U301's exposed pad kept clear
              for its ground vias. Every test pad goes to the back: one parked off the board turns where it is; one on
              the board stays at its spot or takes the nearest clean one (TP_*), never over the battery (BATTERY_BACK).
              The rule area BATTERY_BACK (D-025, placement.RULE_AREAS) comes back on B.Cu.
  --mcu-vias: GND vias 0.25 / 0.15 mm in U301's exposed pad, on D-049's 0.8 mm lattice in the gaps of its paste windows;
              a point a back-side part's pad stands too near is skipped (at least EP_MIN).
  --strip:    ST's RF-strip pours (F.Cu, In2.Cu and B.Cu GND), ST's L2 cut-out and the placement keep-outs over the
              strip cut to the RF corridor (CORRIDOR); GND vias down the corridor's two new sides (EDGE_PITCH).
  --planes:   L2 = one GND pour over the whole outline (L2_GND, the owner's In1.Cu pour renamed and grown). L3 = +3V3
              over the whole outline at the lowest priority (L3_+3V3), with a VBAT island (L3_VBAT: the drive stage, the
              buck's input and the power entry) and a +5V island (L3_+5V: the LED eyes, their driver and the buck's
              output); ST's In2.Cu ground stays under the RF corridor. Feeds: VBAT vias in the power entry's VBAT pour
              beside Q101 (VBAT_FEED), +3V3 vias at the LDO's output (V3_FEED). The +5V island is fed by the owner's
              via array at L201.
  --decoupling: U301's GND and +3V3 to the planes: each pad of those nets on U301's back-side parts (DECOUPLING) that
              copper doesn't already join to its plane shares one via with U301's nearest pin of its net (F.Cu stub out
              of the pin, B.Cu stub into the pad, PAIR_REACH), or gets a via of its own; U301's pins left over get one
              each. Stubs run at multiples of 45°; no via under a paste window, no +3V3 via inside the RF corridor
              (ST's copy, D-037): those pads are reported for the owner.
  --c318:     C318 back on top on ST's land (MB1355's C24) with ST's copper for it: the 0.25 mm VDDSMPS track from
              pin 44 and the via beside its +3V3 pad (L3, and C309 on the back through it), at ST's 0.1 mm; ST's ground
              vias beside its ground pad only where one touches the pad and clears the rest at CLEARANCE (none on r2:
              C309's ground via, from --decoupling, overlaps the pad and carries it to L2). Its back-side copper from
              --decoupling goes. The SMPS input loop is ST's again (D-093).

Every step writes nothing when a check fails. Before the board is written, every zone is unfilled, every track and via
gets its own net back and the zones are filled again (stale fills rename vias, r2_moves.save).
"""

import argparse
import math
import pathlib
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import placement  # noqa: E402
import r2_moves as RM  # noqa: E402
import r2_seed  # noqa: E402

MM, mm = pcbnew.FromMM, pcbnew.ToMM
COPPER = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
CLEARANCE = 0.2          # other-net copper, mm (JLCPCB 0.09; the classes 0.15; TI's copy 0.178)
HOLE_TO_HOLE = 0.25      # JLCPCB 0.2 + margin
HOLE_TO_COPPER = 0.25    # JLCPCB 0.2 + margin

# --back
SMPS = ("L301", "L302", "C309", "C314", "C318")
BOOT = "R302"
BACK_NETS = ("SMPS_LX", "SMPS_MID", "VFBSMPS", "BOOT0")
# (parts and their U301 pin, search radius mm): VDDSMPS's input loop first (100 nF, then 4.7 uF: AN5165 Rev 11
# s5.3.2), then the switch node (pin 43 -> 10 nH), VFBSMPS's 4.7 uF and 10 uH, BOOT0's pull-down
BACK_PASSES = (
    ({"C318": "44"}, 1.5), ({"C309": "44"}, 1.5), ({"L302": "43"}, 1.5), ({"C314": "41"}, 2.0), ({"L301": "41"}, 3.0),
    ({"R302": "5"}, 2.0),
    ({"L302": "43", "C309": "44", "C318": "44", "C314": "41", "L301": "41", "R302": "5"}, 5.0),
)
TP_GAP, TP_COPPER, TP_STEP, TP_REACH, TP_EDGE = 0.25, 0.3, 0.25, 20.0, 1.0

# --mcu-vias (D-049's lattice)
EP_PITCH, EP_VIA, EP_MIN = 0.8, (0.25, 0.15), 25

# --strip: the RF line (x -22.9 .. -11.99 with its 0.6 mm width), ST's fence vias (x -24.3 .. -11.6) and ST's RF parts,
# design mm. The right side keeps ST's own margin under the line (L2 cut-out at z 103.006, the line's lower edge at
# z 104.335: 1.33 mm); the left side 0.7 mm past the outermost fence via.
CORRIDOR = (-25.0, -10.66)
EDGE_PITCH, EDGE_INSET, EDGE_VIA = 1.2, 0.55, (0.45, 0.2)
STRIP_ZONES = ("MB1355 F.Cu GND", "MB1355 In2.Cu GND", "MB1355 B.Cu GND")
CUT_OUT = "MB1355 L2 cut-out (RF line references L3)"
STRIP_KEEPOUTS = ("PLACE_KEEPOUT_RF_1", "PLACE_KEEPOUT_RF_2", "PLACE_KEEPOUT_RF_3")

# --planes, design mm (x right, z up)
WHOLE = [(-43.0, -13.0), (43.0, -13.0), (43.0, 123.0), (-43.0, 123.0)]
L3_VBAT = [(-19.5, 12.5), (19.5, 12.5), (19.5, 48.0), (34.5, 48.0), (34.5, 64.0), (24.8, 64.0), (24.8, 57.0),
           (15.5, 57.0), (15.5, 51.0), (-19.5, 51.0)]
L3_5V = [(-19.5, 65.5), (15.0, 65.5), (15.0, 58.0), (23.8, 58.0), (23.8, 66.2), (18.4, 66.2), (18.4, 80.5),
         (6.5, 80.5), (6.5, 72.0), (-6.5, 72.0), (-6.5, 80.5), (-19.5, 80.5)]
ISLAND_CLEARANCE = 0.5
# VBAT feed: in the power entry's F.Cu VBAT pours (window, design mm), 0.6 / 0.3 mm vias first, then 0.45 / 0.2 mm,
# 0.3 mm of FR-4 between neighbours; count from the 4.2 A of the PWR_4.2A class at about 1 A per via (D-060)
VBAT_FEED = {"zone": (24.8, 34.5, 56.0, 64.0), "count": 6, "vias": ((0.6, 0.3), (0.45, 0.2)), "web": 0.3}
V3_FEED = {"pad": ("U202", "5"), "count": 2, "via": (0.6, 0.3), "stub": 0.3}


def B(x, z):
    return pcbnew.VECTOR2I(MM(100.0 + x), MM(150.0 - z))


def D(v):
    return (round(mm(v.x) - 100.0, 3), round(150.0 - mm(v.y), 3))


def poly(points):
    p = pcbnew.SHAPE_POLY_SET()
    p.NewOutline()
    for x, z in points:
        p.Append(B(x, z))
    return p


def rect(x0, x1, z0, z1):
    return poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])


def zone_named(board, name, rule=None):
    found = [z for z in board.Zones() if z.GetZoneName() == name and (rule is None or z.GetIsRuleArea() == rule)]
    return found


def set_outline(zone, shape):
    o = zone.Outline()
    o.RemoveAllContours()
    o.Append(shape)


def short(net):
    return net.rsplit("/", 1)[-1]


def grown(shape, margin):
    """A copy of shape grown (margin > 0) or shrunk (margin < 0) by margin mm."""
    out = pcbnew.SHAPE_POLY_SET(shape)
    if margin > 0:
        out.Inflate(MM(margin), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    elif margin < 0:
        out.Deflate(MM(-margin), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    return out


def near(item, at, reach):
    bb = item.GetBoundingBox()
    r = MM(reach)
    return bb.GetLeft() - r <= at.x <= bb.GetRight() + r and bb.GetTop() - r <= at.y <= bb.GetBottom() + r


class Fit:
    """Clearance checks for a new via or track against the board's pads, tracks, vias and rule areas."""

    def __init__(self, board):
        self.board = board
        self.items = [p for f in board.GetFootprints() for p in f.Pads()] + list(board.GetTracks())
        self.no_via = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
        self.no_track = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
        self.courts = []
        for f in board.GetFootprints():
            f.BuildCourtyardCaches()
            for side in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                c = f.GetCourtyard(side)
                if c.OutlineCount():
                    self.courts.append((f.GetReference(), pcbnew.SHAPE_POLY_SET(c)))
        self.outline = pcbnew.SHAPE_POLY_SET()
        board.GetBoardPolygonOutlines(self.outline, False)
        self.shrunk = {}

    def inside(self, at, margin):
        if margin not in self.shrunk:
            self.shrunk[margin] = grown(self.outline, -margin)
        return self.shrunk[margin].Contains(at)

    def via(self, at, net, size, own=(), courts=True, clearance=CLEARANCE):
        dia, drill = size
        ring = pcbnew.SHAPE_CIRCLE(at, MM(dia) // 2)
        hole = pcbnew.SHAPE_CIRCLE(at, MM(drill) // 2)
        if not self.inside(at, dia / 2 + 0.3):
            return False
        for it in self.items:
            if not near(it, at, 1.5):
                continue
            drilled = it.GetClass() == "PCB_VIA" or (it.GetClass() == "PAD" and it.HasHole())
            if drilled and it.GetEffectiveHoleShape().Collide(hole, MM(HOLE_TO_HOLE)):
                return False
            if it.GetNetCode() == net:
                continue
            for layer in COPPER:
                if it.IsOnLayer(layer):
                    sh = it.GetEffectiveShape(layer)
                    if sh.Collide(ring, MM(clearance)) or sh.Collide(hole, MM(HOLE_TO_COPPER)):
                        return False
        if any(z.Outline().Collide(ring, 0) for z in self.no_via):
            return False
        if courts and any(ref not in own and c.Collide(ring, 0) for ref, c in self.courts):
            return False
        return True

    def track(self, a, b, width, layer, net, clearance=CLEARANCE):
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(a)
        t.SetEnd(b)
        t.SetWidth(MM(width))
        t.SetLayer(layer)
        seg = t.GetEffectiveShape()
        for it in self.items:
            if not (near(it, a, 1.5) or near(it, b, 1.5)):
                continue
            drilled = it.GetClass() == "PCB_VIA" or (it.GetClass() == "PAD" and it.HasHole())
            if it.GetNetCode() == net:
                continue
            if drilled and it.GetEffectiveHoleShape().Collide(seg, MM(HOLE_TO_COPPER)):
                return False
            if it.IsOnLayer(layer) and it.GetEffectiveShape(layer).Collide(seg, MM(clearance)):
                return False
        return not any(z.IsOnLayer(layer) and z.Outline().Collide(seg, 0) for z in self.no_track)

    def add(self, item):
        self.items.append(item)


def make_via(board, at, net, size):
    v = pcbnew.PCB_VIA(board)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetPosition(at)
    v.SetWidth(MM(size[0]))
    v.SetDrill(MM(size[1]))
    v.SetNetCode(net)
    board.Add(v)
    return v


def make_track(board, a, b, width, layer, net):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(b)
    t.SetWidth(MM(width))
    t.SetLayer(layer)
    t.SetNetCode(net)
    board.Add(t)
    return t


def fill_and_save(board, path, nets):
    RM.save(board, path, nets)


# --back -------------------------------------------------------------------------------------------------------------

def take_up(board):
    """The copper on the pads of the parts that go to the back: their own nets' tracks and vias, the ground stubs."""
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    gone, seen = [], set()
    for t in list(board.GetTracks()):
        if short(t.GetNetname()) in BACK_NETS:
            gone.append(t)
            seen.add(t.m_Uuid.AsString())
    for ref in SMPS + (BOOT,):
        for p in fps[ref].Pads():
            if short(p.GetNetname()) != "GND":
                continue
            for t in board.GetTracks():
                if t.GetClass() == "PCB_VIA" or t.GetNetCode() != p.GetNetCode() or not t.IsOnLayer(pcbnew.F_Cu):
                    continue
                if (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd())) and t.m_Uuid.AsString() not in seen:
                    gone.append(t)
                    seen.add(t.m_Uuid.AsString())
    # a ground via that only such a stub reached would be left on the plane alone (dangling)
    stubs = [t for t in gone if short(t.GetNetname()) == "GND" and t.GetClass() != "PCB_VIA"]
    for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and short(t.GetNetname()) == "GND"]:
        touches = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetCode() == v.GetNetCode() and
                   any((e - v.GetPosition()).EuclideanNorm() <= v.GetWidth(pcbnew.F_Cu) // 2
                       for e in (t.GetStart(), t.GetEnd()))]
        if touches and all(t in stubs for t in touches) and v.m_Uuid.AsString() not in seen:
            gone.append(v)
            seen.add(v.m_Uuid.AsString())
    for t in gone:
        RM.drop(board, t)
    return len(gone)


LAYER_NAMES = {pcbnew.F_Cu: "L1", pcbnew.In1_Cu: "L2", pcbnew.In2_Cu: "L3", pcbnew.B_Cu: "L4"}


def battery_area(board):
    """The rule area BATTERY_BACK back on B.Cu; pours that carry its name (copied with it) get their own, as the DRU's
    insideArea('BATTERY_BACK') reads every zone of that name."""
    for z in zone_named(board, "BATTERY_BACK", rule=False):
        name = f"{LAYER_NAMES[z.GetLayer()]}_{short(z.GetNetname())}"
        print(f"  pour BATTERY_BACK on {board.GetLayerName(z.GetLayer())} ({short(z.GetNetname())}) renamed {name}")
        z.SetZoneName(name)
    if any(z.GetIsRuleArea() for z in zone_named(board, "BATTERY_BACK")):
        return False
    spec = next(a for a in placement.RULE_AREAS if a["name"] == "BATTERY_BACK")
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName("BATTERY_BACK")
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(layers)
    set_outline(z, poly(spec["polygon"]))
    for setter in (z.SetDoNotAllowFootprints, z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads,
                   z.SetDoNotAllowZoneFills):
        setter(False)
    board.Add(z)
    return True


def tp_spot(board, fp, battery):
    """fp (flipped, on the board) at its spot or the nearest clean one on a TP_STEP grid: courtyard TP_GAP from the other
    back-side courtyards, pad TP_COPPER from other nets' B.Cu copper and from every via and hole, TP_EDGE from the edge,
    outside the battery and every rule area that keeps copper or parts off B.Cu."""
    ref = fp.GetReference()
    pad = fp.Pads()[0]
    net = pad.GetNetCode()
    others = []
    for f in board.GetFootprints():
        if f.GetReference() == ref or not f.IsFlipped():
            continue
        f.BuildCourtyardCaches()
        c = f.GetCourtyard(pcbnew.B_CrtYd)
        if c.OutlineCount():
            others.append(pcbnew.SHAPE_POLY_SET(c))
    copper = [p for f in board.GetFootprints() if f.GetReference() != ref for p in f.Pads()
              if p.IsOnLayer(pcbnew.B_Cu) or p.HasHole()] + list(board.GetTracks())
    blocked = [z for z in board.Zones() if z.GetIsRuleArea() and z.IsOnLayer(pcbnew.B_Cu) and
               (z.GetDoNotAllowZoneFills() or z.GetDoNotAllowFootprints() or z.GetDoNotAllowPads())]
    blocked.append(battery)
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    inner = grown(outline, -TP_EDGE)
    start = pcbnew.VECTOR2I(fp.GetPosition())

    def clean():
        fp.BuildCourtyardCaches()
        court = pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(pcbnew.B_CrtYd))
        shape = pad.GetEffectiveShape(pcbnew.B_Cu)
        at = pad.GetPosition()
        bb = pad.GetBoundingBox()
        corners = [pcbnew.VECTOR2I(x, y) for x in (bb.GetLeft(), bb.GetRight()) for y in (bb.GetTop(), bb.GetBottom())]
        if not all(inner.Contains(c) for c in corners):
            return False
        if court.OutlineCount() and any(o.Collide(court, MM(TP_GAP)) for o in others):
            return False
        for z in blocked:
            if shape.Collide(z.Outline(), 0):
                return False
        for it in copper:
            if not near(it, at, 2.0):
                continue
            drilled = it.GetClass() == "PCB_VIA" or (it.GetClass() == "PAD" and it.HasHole())
            if drilled and it.GetEffectiveHoleShape().Collide(shape, MM(TP_COPPER)):
                return False
            if it.GetNetCode() == net and not drilled:
                continue
            if it.IsOnLayer(pcbnew.B_Cu) and it.GetEffectiveShape(pcbnew.B_Cu).Collide(shape, MM(TP_COPPER)):
                return False
        return True

    if clean():
        return 0.0
    steps = int(TP_REACH / TP_STEP)
    for r in range(1, steps + 1):
        ring = []
        for k in range(-r, r + 1):
            ring += [(k, -r), (k, r), (-r, k), (r, k)]
        ring = sorted(set(ring), key=lambda d: math.hypot(*d))
        for dx, dy in ring:
            fp.SetPosition(pcbnew.VECTOR2I(start.x + MM(TP_STEP) * dx, start.y + MM(TP_STEP) * dy))
            if clean():
                return math.hypot(dx, dy) * TP_STEP
    fp.SetPosition(start)
    return None


def back(path):
    import r2_escape as RE
    board = pcbnew.LoadBoard(str(path))
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    if any(fps[r].IsFlipped() for r in SMPS + (BOOT,)):
        sys.exit("--back: done already (an SMPS part or R302 is on the back)")
    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    n = take_up(board)
    print(f"taken up: {n} tracks and vias on the pads of {', '.join(SMPS + (BOOT,))}")
    RM.save(board, path, nets)

    RE.use(str(path))
    run_passes(RE, path)
    board = pcbnew.LoadBoard(str(path))
    left = [r for r in SMPS + (BOOT,) if not board.FindFootprintByReference(r).IsFlipped()]
    if left:
        sys.exit(f"--back: no spot on the back for {left}; the board keeps the parts that moved (rerun on a fresh copy)")

    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    battery_area(board)
    battery = next(z for z in zone_named(board, "BATTERY_BACK", rule=True))
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    rows = []
    for fp in sorted((f for f in board.GetFootprints() if f.GetReference().startswith("TP")),
                     key=lambda f: f.GetReference()):
        if fp.IsFlipped():
            continue
        on_board = outline.Contains(fp.GetPosition())
        was = D(fp.GetPosition())
        locked = fp.IsLocked()
        fp.SetLocked(False)
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        if on_board:
            moved = tp_spot(board, fp, battery)
            if moved is None:
                sys.exit(f"--back: no clean spot on the back for {fp.GetReference()} within {TP_REACH} mm")
            rows.append((fp.GetReference(), was, D(fp.GetPosition()), moved))
        fp.SetLocked(locked)
    n_tp = sum(1 for f in board.GetFootprints() if f.GetReference().startswith("TP") and f.IsFlipped())
    print(f"test pads on the back: {n_tp}; on the board:")
    for ref, a, b, d in rows:
        print(f"  {ref:6s} {a} -> {b}" + (f"  ({d:.2f} mm)" if d else "  (in place)"))
    RM.save(board, path, nets)


def run_passes(RE, path):
    """r2_moves.caps_back's loop with BACK_PASSES: each pass with U301's exposed pad kept clear."""
    import contextlib
    for caps, limit in BACK_PASSES:
        board = pcbnew.LoadBoard(str(path))
        todo = {r: p for r, p in caps.items() if not board.FindFootprintByReference(r).IsFlipped()}
        if not todo:
            continue
        keep_clear(path, True)
        RE.CAPS_BACK, RE.CAP_BACK_MAX = todo, limit
        print(f"-- {', '.join(todo)}: within {limit} mm of the pin, off the exposed pad")
        with contextlib.suppress(SystemExit):
            RE.caps_back()
        keep_clear(path, False)


def keep_clear(path, add):
    b = pcbnew.LoadBoard(str(path))
    for z in list(b.Zones()):
        if z.GetIsRuleArea() and z.GetZoneName() == RM.EP_KEEP:
            RM.drop(b, z)
    if add:
        ep = next(p for p in b.FindFootprintByReference("U301").Pads() if p.GetNumber() == "69").GetBoundingBox()
        g = MM(RM.EP_GROW)
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetZoneName(RM.EP_KEEP)
        layers = pcbnew.LSET()
        layers.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(layers)
        o = z.Outline()
        o.NewOutline()
        for x, y in ((ep.GetX() - g, ep.GetY() - g), (ep.GetRight() + g, ep.GetY() - g),
                     (ep.GetRight() + g, ep.GetBottom() + g), (ep.GetX() - g, ep.GetBottom() + g)):
            o.Append(int(x), int(y))
        z.SetDoNotAllowFootprints(True)
        for setter in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowZoneFills):
            setter(False)
        b.Add(z)
    pcbnew.SaveBoard(str(path), b)


# --mcu-vias ---------------------------------------------------------------------------------------------------------

def ep_points(mcu):
    """D-049's points: on the gaps between the exposed pad's paste windows, EP_PITCH apart along them."""
    windows = [p for p in mcu.Pads() if not p.GetNumber() and p.IsOnLayer(pcbnew.F_Paste)]
    xs = sorted({w.GetPosition().x for w in windows})
    ys = sorted({w.GetPosition().y for w in windows})
    gaps_x = [(a + b) // 2 for a, b in zip(xs, xs[1:])]
    gaps_y = [(a + b) // 2 for a, b in zip(ys, ys[1:])]

    def along(values):
        count = round((values[-1] - values[0]) / MM(EP_PITCH)) + 1
        return [values[0] + round(k * (values[-1] - values[0]) / (count - 1)) for k in range(count)]

    points = {(x, y) for x in gaps_x for y in along(ys)} | {(x, y) for y in gaps_y for x in along(xs)}
    return [pcbnew.VECTOR2I(x, y) for x, y in sorted(points)], windows


def mcu_vias(board):
    mcu = board.FindFootprintByReference("U301")
    ep = next(p for p in mcu.Pads() if p.GetNumber() == "69")
    if any(t.GetClass() == "PCB_VIA" and ep.HitTest(t.GetPosition()) for t in board.GetTracks()):
        sys.exit("--mcu-vias: done already (the exposed pad has vias)")
    fit = Fit(board)
    points, windows = ep_points(mcu)
    placed, skipped = 0, []
    for at in points:
        ring = pcbnew.SHAPE_CIRCLE(at, MM(EP_VIA[0]) // 2)
        if any(w.GetEffectiveShape(pcbnew.F_Paste).Collide(ring, 0) for w in windows):
            sys.exit(f"--mcu-vias: a via at {D(at)} would sit under a paste window")
        if not ep.HitTest(at) or not fit.via(at, ep.GetNetCode(), EP_VIA, own=("U301",)):
            skipped.append(D(at))
            continue
        fit.add(make_via(board, at, ep.GetNetCode(), EP_VIA))
        placed += 1
    if placed < EP_MIN:
        sys.exit(f"--mcu-vias: only {placed} of {len(points)} exposed-pad vias fit (EP_MIN {EP_MIN})")
    print(f"U301's exposed pad: {placed} of {len(points)} GND vias {EP_VIA[0]} / {EP_VIA[1]} mm on the {EP_PITCH} mm "
          f"lattice" + (f"; no room at {skipped} (a part on the back under the pad's edge)" if skipped else ""))


# --strip ------------------------------------------------------------------------------------------------------------

def strip(board):
    zones = {n: zone_named(board, n, rule=False) for n in STRIP_ZONES}
    if any(len(v) != 1 for v in zones.values()):
        sys.exit(f"--strip: ST's strip pours not found once each: { {k: len(v) for k, v in zones.items()} }")
    x0, x1 = CORRIDOR
    if all(D(z[0].GetBoundingBox().GetEnd())[0] <= x1 + 0.01 for z in zones.values()):
        sys.exit("--strip: done already (the strip's pours end at the corridor)")
    box = rect(x0, x1, 100.0, 111.0)
    before = {}
    for name, (z,) in zones.items():
        shape = pcbnew.SHAPE_POLY_SET(z.Outline())
        before[name] = mm(mm(shape.Area()))
        shape.BooleanIntersection(box)
        set_outline(z, shape)
        print(f"  {name}: {before[name]:.0f} -> {mm(mm(shape.Area())):.0f} mm2 outline")
    cut = zone_named(board, CUT_OUT, rule=True)
    if len(cut) != 1:
        sys.exit("--strip: ST's L2 cut-out not found")
    shape = pcbnew.SHAPE_POLY_SET(cut[0].Outline())
    a = mm(mm(shape.Area()))
    shape.BooleanIntersection(rect(-60.0, x1, 90.0, 120.0))
    set_outline(cut[0], shape)
    print(f"  {CUT_OUT}: {a:.1f} -> {mm(mm(shape.Area())):.1f} mm2")
    for name in STRIP_KEEPOUTS:
        for z in zone_named(board, name, rule=True):
            shape = pcbnew.SHAPE_POLY_SET(z.Outline())
            a = mm(mm(shape.Area()))
            shape.BooleanIntersection(box)
            if shape.OutlineCount() == 0 or mm(mm(shape.Area())) < 0.5:
                RM.drop(board, z)
                print(f"  {name}: {a:.1f} mm2 -> gone")
            else:
                set_outline(z, shape)
                print(f"  {name}: {a:.1f} -> {mm(mm(shape.Area())):.1f} mm2")
    gnd = zones[STRIP_ZONES[0]][0].GetNetCode()
    fit = Fit(board)
    added = []
    for x in (x0 + EDGE_INSET, x1 - EDGE_INSET):
        z = 101.415 + 0.6
        while z <= 109.96 - 0.6:
            at = B(x, z)
            if fit.via(at, gnd, EDGE_VIA):
                added.append(make_via(board, at, gnd, EDGE_VIA))
                fit.add(added[-1])
            z = round(z + EDGE_PITCH, 3)
    print(f"  GND vias {EDGE_VIA[0]} / {EDGE_VIA[1]} mm down the corridor's sides: {len(added)}")


# --planes -----------------------------------------------------------------------------------------------------------

def like(board, model, name, layer, net, shape, priority, clearance=None):
    """A new pour with the model's fill settings. Not pcbnew.ZONE(model): the filler hangs on a copied zone."""
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetMinThickness(model.GetMinThickness())
    z.SetPadConnection(model.GetPadConnection())
    z.SetThermalReliefGap(model.GetThermalReliefGap())
    z.SetThermalReliefSpokeWidth(model.GetThermalReliefSpokeWidth())
    z.SetIslandRemovalMode(model.GetIslandRemovalMode())
    z.SetMinIslandArea(model.GetMinIslandArea())
    z.SetFillMode(model.GetFillMode())
    z.SetLocalClearance(model.GetLocalClearance())
    z.SetNetCode(board.FindNet(net).GetNetCode())
    z.SetZoneName(name)
    z.SetAssignedPriority(priority)
    if clearance is not None:
        z.SetLocalClearance(MM(clearance))
    set_outline(z, shape)
    z.UnFill()
    board.Add(z)
    return z


def region(shape, at, margin):
    """at inside shape and margin from its border."""
    return grown(shape, -margin).Contains(at)


def planes(board, path):
    if zone_named(board, "L3_+3V3"):
        sys.exit("--planes: done already (L3_+3V3 exists)")
    l2 = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In1_Cu]
    if len(l2) != 1 or short(l2[0].GetNetname()) != "GND":
        sys.exit(f"--planes: expected one GND pour on In1.Cu, found {[(z.GetZoneName(), z.GetNetname()) for z in l2]}")
    l2 = l2[0]
    was = l2.GetZoneName()
    set_outline(l2, poly(WHOLE))
    l2.SetZoneName("L2_GND")
    l2.SetAssignedPriority(0)
    print(f"L2: the In1.Cu GND pour ({was!r}) over the whole outline, named L2_GND")
    st_l3 = zone_named(board, "MB1355 In2.Cu GND", rule=False)[0]
    st_l3.SetAssignedPriority(1)
    v3 = like(board, l2, "L3_+3V3", pcbnew.In2_Cu, "+3V3", poly(WHOLE), 0)
    vb = like(board, l2, "L3_VBAT", pcbnew.In2_Cu, "VBAT", poly(L3_VBAT), 2, ISLAND_CLEARANCE)
    v5 = like(board, l2, "L3_+5V", pcbnew.In2_Cu, "+5V", poly(L3_5V), 2, ISLAND_CLEARANCE)
    v3.SetLocalClearance(MM(CLEARANCE))
    fit = Fit(board)
    # VBAT: vias in the power entry's VBAT pour beside Q101, inside the VBAT island
    feed = VBAT_FEED
    x0, x1, z0, z1 = feed["zone"]
    pours = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.F_Cu and
             short(z.GetNetname()) == "VBAT"]
    pcbnew.ZONE_FILLER(board).Fill(pours)
    vbat = vb.GetNetCode()
    spots = []
    for size in feed["vias"]:
        r = size[0] / 2
        island = grown(poly(L3_VBAT), -(r + ISLAND_CLEARANCE + 0.1))
        z = z0
        while z <= z1 and len(spots) < feed["count"]:
            x = x0
            while x <= x1 and len(spots) < feed["count"]:
                at = B(x, z)
                ring = [pcbnew.VECTOR2I(at.x + int(MM(r + 0.05) * math.cos(a)), at.y + int(MM(r + 0.05) * math.sin(a)))
                        for a in [k * math.pi / 4 for k in range(8)]]
                in_pour = any(all(p.GetFilledPolysList(pcbnew.F_Cu).Contains(q) for q in ring + [at]) for p in pours)
                spaced = all((s - at).EuclideanNorm() >= MM(r + d / 2 + feed["web"]) for s, d in spots)
                if in_pour and spaced and island.Contains(at) and fit.via(at, vbat, size):
                    spots.append((at, size[0]))
                    fit.add(make_via(board, at, vbat, size))
                x = round(x + 0.05, 3)
            z = round(z + 0.05, 3)
    if len(spots) < feed["count"]:
        sys.exit(f"--planes: only {len(spots)} of {feed['count']} VBAT feed vias fit in the power entry's pours")
    print(f"L3_VBAT fed by {len(spots)} vias in the VBAT pours beside Q101: {[(D(s), d) for s, d in spots]}")
    # +3V3: vias at the LDO's output, outside both islands, each with a stub on F.Cu
    ref, number = V3_FEED["pad"]
    pad = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number)
    net3 = pad.GetNetCode()
    keep = [grown(poly(L3_VBAT), 0.3 + ISLAND_CLEARANCE + 0.1), grown(poly(L3_5V), 0.3 + ISLAND_CLEARANCE + 0.1)]
    centre = pad.GetPosition()
    found = []
    for d in [round(0.9 + 0.05 * k, 2) for k in range(40)]:
        for a in range(0, 360, 45):
            at = pcbnew.VECTOR2I(centre.x + int(MM(d) * math.cos(math.radians(a))),
                                 centre.y - int(MM(d) * math.sin(math.radians(a))))
            if any(s.Contains(at) for s in keep):
                continue
            if any((f - at).EuclideanNorm() < MM(1.0) for f, _ in found):
                continue
            if not fit.via(at, net3, V3_FEED["via"], own=(ref,)):
                continue
            if not fit.track(centre, at, V3_FEED["stub"], pcbnew.F_Cu, net3):
                continue
            found.append((at, a))
            if len(found) == V3_FEED["count"]:
                break
        if len(found) == V3_FEED["count"]:
            break
    if not found:
        sys.exit("--planes: no +3V3 feed via fits at the LDO's output")
    for at, _ in found:
        fit.add(make_via(board, at, net3, V3_FEED["via"]))
        fit.add(make_track(board, centre, at, V3_FEED["stub"], pcbnew.F_Cu, net3))
    print(f"L3_+3V3 fed by {len(found)} vias at {ref} pin {number}: {[D(f) for f, _ in found]}")
    inner5 = grown(poly(L3_5V), -0.3)
    five = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and short(t.GetNetname()) == "+5V" and
            inner5.Contains(t.GetPosition())]
    print(f"L3_+5V: {len(five)} of the owner's +5V vias inside it (the buck's output array and the eyes)")


DECOUPLING = ("C301", "C302", "C303", "C304", "C306", "C307", "C308", "C309", "C310", "C311", "C312", "C313", "C314",
              "C317", "C318", "FB301", "R302")   # U301's parts on the back (D-084, D-090)
PLANE_NETS = {"GND": pcbnew.In1_Cu, "+3V3": pcbnew.In2_Cu}
PAIR_REACH = 3.5          # mm, a back-side pad and U301's pin of its net that share one via
RAY_REACH, RAY_STEP = 3.0, 0.05
VIA_SIZES = ((0.45, 0.2), (0.25, 0.15))
STUB = {pcbnew.F_Cu: (0.15, 0.15), pcbnew.B_Cu: (0.25, 0.2)}   # width, clearance (the classes' 0.15 beside the pins)
CORRIDOR_BOX = (CORRIDOR[0], CORRIDOR[1], 100.0, 111.0)   # no +3V3 via here: ST's copy, without ST's files (D-037)


def on_plane(conn, item, layer):
    """item's copper reaches a pour on layer (the plane) through what touches it."""
    todo, seen = [item], set()
    while todo and len(seen) < 400:
        it = todo.pop()
        key = it.m_Uuid.AsString()
        if key in seen:
            continue
        seen.add(key)
        if it.GetClass() == "ZONE" and it.GetLayer() == layer and not it.GetIsRuleArea():
            return True
        if it.GetClass() != "ZONE":
            todo.extend(conn.GetConnectedItems(it))
    return False


def dirs(start=0):
    return [(math.cos(math.radians(a)), -math.sin(math.radians(a))) for a in range(start, 360, 45)]


def along(at, d, s):
    return pcbnew.VECTOR2I(at.x + int(MM(s) * d[0]), at.y + int(MM(s) * d[1]))


def into(pad, at, d):
    """The first point on the ray from at along d inside pad, carried 0.1 mm further in when that stays inside."""
    t = 0.0
    while t <= RAY_REACH:
        q = along(at, d, t)
        if pad.HitTest(q):
            deeper = along(at, d, t + 0.1)
            return (deeper, t + 0.1) if pad.HitTest(deeper) else (q, t)
        t = round(t + RAY_STEP, 3)
    return None


def plane_there(board, layer, net, at, r):
    """The pour of net on layer covers a circle of r mm round at (it is there to take the via)."""
    ring = [along(at, d, r) for d in dirs()] + [at]
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetLayer() == layer and z.GetNetCode() == net and z.IsFilled():
            if all(z.GetFilledPolysList(layer).Contains(q) for q in ring):
                return True
    return False


class Barred:
    """Where the decoupling vias may not go: under U301's paste windows, and +3V3 inside the RF corridor."""

    def __init__(self, board, mcu):
        self.windows = [w.GetEffectiveShape(pcbnew.F_Paste) for w in ep_points(mcu)[1]]
        self.plus = board.FindNet("+3V3").GetNetCode()

    def __call__(self, at, net, size):
        ring = pcbnew.SHAPE_CIRCLE(at, MM(size[0]) // 2)
        if any(w.Collide(ring, 0) for w in self.windows):
            return True
        x, z = D(at)
        x0, x1, z0, z1 = CORRIDOR_BOX
        return net == self.plus and x0 <= x <= x1 and z0 <= z <= z1


def joint(board, fit, pin, pad, ref, mcu, barred):
    """One via for U301's pin and a back-side pad of its net: F.Cu stub out of the pin, B.Cu stub into the pad."""
    net = pin.GetNetCode()
    out = pin.GetPosition() - mcu.GetPosition()
    found = []
    for d in dirs():
        if d[0] * out.x + d[1] * out.y <= 0:
            continue
        s = 0.3
        while s <= RAY_REACH:
            at = along(pin.GetPosition(), d, s)
            for e in dirs():
                hit = into(pad, at, e)
                if hit:
                    found.append((s + hit[1], at, hit[0]))
            s = round(s + RAY_STEP, 3)
    for _, at, end in sorted(found, key=lambda f: f[0]):
        for size in VIA_SIZES:
            if (not barred(at, net, size) and fit.via(at, net, size, own=("U301", ref)) and
                    fit.track(pin.GetPosition(), at, STUB[pcbnew.F_Cu][0], pcbnew.F_Cu, net, STUB[pcbnew.F_Cu][1]) and
                    fit.track(at, end, STUB[pcbnew.B_Cu][0], pcbnew.B_Cu, net, STUB[pcbnew.B_Cu][1])):
                return [(make_via(board, at, net, size), size),
                        make_track(board, pin.GetPosition(), at, STUB[pcbnew.F_Cu][0], pcbnew.F_Cu, net),
                        make_track(board, at, end, STUB[pcbnew.B_Cu][0], pcbnew.B_Cu, net)]
    return None


def plane_via(board, fit, pad, ref, layer, side, barred, outward=None):
    """One via from pad to its plane: a stub on the pad's own side along one of eight directions, shortest first."""
    net = pad.GetNetCode()
    for d in dirs():
        if outward is not None and d[0] * outward.x + d[1] * outward.y <= 0:
            continue
        s = 0.3
        while s <= RAY_REACH:
            at = along(pad.GetPosition(), d, s)
            for size in VIA_SIZES:
                if (not barred(at, net, size) and plane_there(board, layer, net, at, size[0] / 2 + 0.3) and fit.via(at, net, size, own=("U301", ref))
                        and fit.track(pad.GetPosition(), at, STUB[side][0], side, net, STUB[side][1])):
                    return [(make_via(board, at, net, size), size), make_track(board, pad.GetPosition(), at, STUB[side][0],
                                                                                side, net)]
            s = round(s + RAY_STEP, 3)
    return None


def decoupling(board):
    """U301's plane nets to the planes (D-092): each back-side pad of GND / +3V3 that copper doesn't already join to its
    plane shares one via with U301's nearest pin of its net (PAIR_REACH), or gets its own; the pins left get their own."""
    mcu = board.FindFootprintByReference("U301")
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    fit = Fit(board)
    barred = Barred(board, mcu)
    pins = [p for p in mcu.Pads() if short(p.GetNetname()) in PLANE_NETS and p.GetNumber() != "69"
            and not on_plane(conn, p, PLANE_NETS[short(p.GetNetname())])]
    pads = []
    for ref in DECOUPLING:
        f = board.FindFootprintByReference(ref)
        if f is None or not f.IsFlipped():
            continue
        pads += [(ref, p) for p in f.Pads() if short(p.GetNetname()) in PLANE_NETS and
                 not on_plane(conn, p, PLANE_NETS[short(p.GetNetname())])]
    if not pins and not pads:
        sys.exit("--decoupling: done already (every pad of U301's plane nets reaches its plane)")
    pairs = sorted(((p.GetPosition() - q.GetPosition()).EuclideanNorm(), i, j) for i, (_, p) in enumerate(pads)
                   for j, q in enumerate(pins) if p.GetNetCode() == q.GetNetCode())
    paired, used = {}, set()
    for dist, i, j in pairs:
        if dist <= MM(PAIR_REACH) and i not in paired and j not in used:
            paired[i] = j
            used.add(j)
    made, lost = [], []
    for i, (ref, pad) in enumerate(pads):
        layer = PLANE_NETS[short(pad.GetNetname())]
        new = None
        if i in paired:
            pin = pins[paired[i]]
            new = joint(board, fit, pin, pad, ref, mcu, barred)
            what = f"{ref}.{pad.GetNumber()} + U301.{pin.GetNumber()}"
            if new is None:
                used.discard(paired[i])
        if new is None:
            new = plane_via(board, fit, pad, ref, layer, pcbnew.B_Cu, barred)
            what = f"{ref}.{pad.GetNumber()}"
        if new is None:
            lost.append(f"{ref}.{pad.GetNumber()} ({short(pad.GetNetname())})")
            continue
        for item in new:
            fit.add(item[0] if isinstance(item, tuple) else item)
        made.append((what, short(pad.GetNetname()), D(new[0][0].GetPosition()), new[0][1]))
    for j, pin in enumerate(pins):
        if j in used:
            continue
        new = plane_via(board, fit, pin, "U301", PLANE_NETS[short(pin.GetNetname())], pcbnew.F_Cu, barred,
                        outward=pin.GetPosition() - mcu.GetPosition())
        if new is None:
            lost.append(f"U301.{pin.GetNumber()} ({short(pin.GetNetname())})")
            continue
        for item in new:
            fit.add(item[0] if isinstance(item, tuple) else item)
        made.append((f"U301.{pin.GetNumber()}", short(pin.GetNetname()), D(new[0][0].GetPosition()), new[0][1]))
    for what, net, at, size in made:
        print(f"  {what:22s} {net:5s} via {size[0]} / {size[1]} at {at}")
    print(f"{len(made)} plane vias at U301's decoupling; no room for {len(lost)}: {', '.join(lost) or '-'}")


# --c318 -------------------------------------------------------------------------------------------------------------

C318_ST = "C24"           # MB1355's part for our C318 (scripts/pcb/mb1355_rf.json)
C318_NET = "NetC23_1"     # ST's VDDSMPS net (our +3V3)
C318_TRACK = 0.25         # mm, ST's VDDSMPS track from pin 44 to C24 (the 0.5 mm one goes on to C23, our C309: back)
C318_GND_REACH = 0.5      # mm, ST's ground vias beside C24's ground pad
ST_CLEARANCE = 0.1        # mm, ST's rule, which the DRU grants C318 and the SMPS nets (D-037, D-046); a ground via
                          # is neither, so it gets the classes' CLEARANCE and must touch C318's ground pad itself


def st_frame(mcu):
    """ST's board coordinates to r2's: rf_block's to_ours plus the offset that puts U301's pads on ST's U1 pads."""
    import rf_block as RB
    st = RB.DATA["mcu"]["pads"]
    pads = {p.GetNumber(): p.GetPosition() for p in mcu.Pads() if p.GetNumber() in st}
    dx = sum(pads[n].x - RB.to_ours(*st[n]).x for n in pads) / len(pads)
    dy = sum(pads[n].y - RB.to_ours(*st[n]).y for n in pads) / len(pads)

    def to_r2(x, y):
        v = RB.to_ours(x, y)
        return pcbnew.VECTOR2I(int(round(v.x + dx)), int(round(v.y + dy)))

    worst = max((pads[n] - to_r2(*st[n])).EuclideanNorm() for n in pads)
    if worst > MM(0.02):
        sys.exit(f"--c318: U301's pads are {mm(worst):.3f} mm off ST's U1 pads; this is not ST's corner")
    return to_r2, RB.DATA


def c318_top(board):
    """C318 back on ST's land (C24) with ST's copper; its back-side copper of --decoupling goes (D-093)."""
    fp = board.FindFootprintByReference("C318")
    if not fp.IsFlipped():
        sys.exit("--c318: done already (C318 is on top)")
    mcu = board.FindFootprintByReference("U301")
    to_r2, data = st_frame(mcu)
    others = [p for p in mcu.Pads()] + list(fp.Pads())

    def ends_on(point, pads):
        return any(p.HitTest(point) for p in pads)

    # 1. its copper on the back: each B.Cu stub into its pads, and the via at the stub's far end with every track there
    #    when all of them are stubs from its pads or U301's (the pin-44 joint)
    gone = {}
    for t in list(board.GetTracks()):
        if t.GetClass() == "PCB_VIA" or t.GetLayer() != pcbnew.B_Cu:
            continue
        for a, b in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
            if not ends_on(a, fp.Pads()) or ends_on(b, fp.Pads()):
                continue
            gone[t.m_Uuid.AsString()] = t
            for v in board.GetTracks():
                if v.GetClass() != "PCB_VIA" or v.GetNetCode() != t.GetNetCode() or (v.GetPosition() - b).EuclideanNorm() > 1000:
                    continue
                at_via = [u for u in board.GetTracks() if u.GetClass() != "PCB_VIA" and u.GetNetCode() == v.GetNetCode()
                          and (u.GetStart() == v.GetPosition() or u.GetEnd() == v.GetPosition())]
                far = [u.GetEnd() if u.GetStart() == v.GetPosition() else u.GetStart() for u in at_via]
                if all(ends_on(e, others) for e in far):
                    gone[v.m_Uuid.AsString()] = v
                    gone.update({u.m_Uuid.AsString(): u for u in at_via})
    for item in gone.values():
        RM.drop(board, item)
    print(f"taken up: {len(gone)} tracks and vias of C318 on the back")

    # 2. C318 on ST's C24 land, top, every pad on ST's pad of the same net
    part = next(p for p in data["parts"] if p["st"] == C318_ST)
    nets = data["st_parts"][C318_ST]["pads"]
    want = [(to_r2(x, y), data["net_map"].get(nets[n], nets[n])) for n, x, y in part["pads"]]
    fp.SetLocked(False)
    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetPosition(to_r2(*part["at"]))
    for extra in (0.0, 180.0):
        fp.SetOrientationDegrees(part["rot"] + extra)
        if all(any((p.GetPosition() - at).EuclideanNorm() < MM(0.01) and short(p.GetNetname()) == net for p in fp.Pads())
               for at, net in want):
            break
    else:
        sys.exit("--c318: no orientation puts C318's pads on ST's C24 pads with the same nets")
    print(f"C318 on top at {D(fp.GetPosition())}, {fp.GetOrientationDegrees():.0f} deg (ST's C24)")

    # 3. ST's copper for C24: the VDDSMPS track from pin 44 and the via beside pad 1 (to L3's +3V3, so C309 on the back
    #    and the plane join), at ST's clearance; ST's ground vias beside pad 2 (to L2) where one touches the pad and
    #    clears the rest at the classes' clearance (on ST's board the F.Cu ground pour joins them; r2 has none there)
    fit = Fit(board)
    plus, gnd = board.FindNet("+3V3").GetNetCode(), board.FindNet("GND").GetNetCode()
    pad2 = next(to_r2(x, y) for n, x, y in part["pads"] if nets[n] == "GND")
    gnd_pad = next(p for p in fp.Pads() if p.GetNetCode() == gnd)

    def on_pad(at, size):
        return gnd_pad.GetEffectiveShape(pcbnew.F_Cu).Collide(pcbnew.SHAPE_CIRCLE(at, MM(size[0]) // 2), 0)
    made, skipped = [], []
    for t in data["tracks"]:
        if t["net"] != C318_NET or t["width"] != C318_TRACK:
            continue
        a, b = to_r2(*t["start"]), to_r2(*t["end"])
        if not fit.track(a, b, t["width"], pcbnew.F_Cu, plus, ST_CLEARANCE):
            sys.exit(f"--c318: ST's VDDSMPS track {D(a)} -> {D(b)} no longer fits")
        made.append(make_track(board, a, b, t["width"], pcbnew.F_Cu, plus))
    for v in data["vias"]:
        at = to_r2(*v["at"])
        if v["net"] == C318_NET:
            net = plus
        elif v["net"] == "GND" and (at - pad2).EuclideanNorm() <= MM(C318_GND_REACH):
            net = gnd
        else:
            continue
        size = (v["size"], v["drill"])
        if net == gnd and not on_pad(at, size):
            skipped.append(("GND", D(at), "off the pad"))
        elif fit.via(at, net, size, own=("C318", "U301"), courts=False,
                     clearance=ST_CLEARANCE if net == plus else CLEARANCE):
            made.append(make_via(board, at, net, size))
        else:
            skipped.append((short(board.FindNet(net).GetNetname()), D(at), "no room"))
    for item in made:
        fit.add(item)
    print(f"ST's copper for C24: {sum(1 for m in made if m.GetClass() != 'PCB_VIA')} track segments, "
          f"{sum(1 for m in made if m.GetClass() == 'PCB_VIA')} vias" + (f"; no room for {skipped}" if skipped else ""))
    if not any(m.GetClass() == "PCB_VIA" and m.GetNetCode() == plus for m in made):
        sys.exit("--c318: ST's VDDSMPS via doesn't fit; C309 would lose its path to pin 44")
    grounds = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd
               and on_pad(t.GetPosition(), (mm(t.GetWidth(pcbnew.F_Cu)),))]
    if not grounds:
        sys.exit("--c318: no ground via touches C318's ground pad")
    print("C318's ground pad on L2 through " + ", ".join(f"the via at {D(t.GetPosition())}" for t in grounds))


def report(board):
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetLayer() not in (pcbnew.In1_Cu, pcbnew.In2_Cu):
            continue
        area = mm(mm(z.GetFilledPolysList(z.GetLayer()).Area())) if z.IsFilled() else 0
        print(f"  {board.GetLayerName(z.GetLayer()):7s} {z.GetZoneName():22s} {short(z.GetNetname()):5s} "
              f"prio {z.GetAssignedPriority()}  fill {area:7.0f} mm2")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = parser.add_mutually_exclusive_group(required=True)
    for name in ("back", "mcu-vias", "strip", "planes", "decoupling", "c318"):
        steps.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a copy of r2's board")
    args = parser.parse_args()
    path = args.board.resolve()
    if args.back:
        back(path)
        return
    board = pcbnew.LoadBoard(str(path))
    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    if args.mcu_vias:
        mcu_vias(board)
    elif args.strip:
        strip(board)
    elif args.decoupling:
        decoupling(board)
    elif args.c318:
        c318_top(board)
    else:
        planes(board, path)
    RM.save(board, path, nets)
    if args.planes:
        report(pcbnew.LoadBoard(str(path)))


if __name__ == "__main__":
    main()
