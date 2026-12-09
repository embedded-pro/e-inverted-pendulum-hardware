#!/usr/bin/env python3
"""r2's planes and its MCU corner, after the owner's 4376cf2 (D-088 to D-096): nine one-shot steps, in this order.

    python3 scripts/pcb/r2_planes.py --back       [--board PATH]   D-090, D-091
    python3 scripts/pcb/r2_planes.py --mcu-vias   [--board PATH]   D-092
    python3 scripts/pcb/r2_planes.py --strip      [--board PATH]   D-088
    python3 scripts/pcb/r2_planes.py --planes     [--board PATH]   D-089
    python3 scripts/pcb/r2_planes.py --decoupling [--board PATH]   D-092
    python3 scripts/pcb/r2_planes.py --c318       [--board PATH]   D-093
    python3 scripts/pcb/r2_planes.py --rf         [--board PATH]   D-094
    python3 scripts/pcb/r2_planes.py --rf-straight [--board PATH]  D-095
    python3 scripts/pcb/r2_planes.py --top        [--board PATH]   D-096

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
  --rf:       the RF path from FL401 to the antenna's pi made short and plain (D-094): ST's 0.6 mm RF_50 line (it
              referenced L3 through ST's L2 cut-out) and the RF_MATCH run to the pi node go, with ST's taper pour; R401
              (0R, the conducted-test link) moves next to FL401's output (R401_AT), its pad keep-out with it; the new
              line is RF_W / RF_GAP (0.3 / 0.2 mm, 49.5 ohm over L2, scripts/gcpw.py) on F.Cu at 45° bends. ST's
              ground vias in the strip are thinned: the corridor's left edge, FL401's and those with tracks stay, each
              shunt part of the pi keeps its two nearest, the rest of the pi region keeps one per 1.1 mm; a fresh
              fence (FENCE_*) runs 0.65 mm off the line at 1.2 mm. ST's strip pours, the placement keep-outs and the
              L2 cut-out shrink to the RF box (the cut-out to RF1 and FL401 only, CUT_KEEP). The antenna, the RF1 ->
              FL401 track, FL401 and the pi's copper and parts stay ST's.
  --rf-straight: --rf's line made one straight run up FL401's column, as on the owner's Philips STM32WB55 board
              (D-095): R401 on the column (R401_LINE_Z); C401 (not fitted) turned across the line's top, pad 1 on ST's
              pi row where ST's 0.6 mm stub from L401 ends, pad 2 (GND) to the right (C401_PAD1_X); the line from
              FL401's output into R401 and from R401 into C401's pad 1, no bend. The strip's vias thinned and fenced as
              --rf does, each shunt's ground pad with two vias within 1 mm (SHUNT_*), the RF box shrunk to them.
  --top:      every part of U301's that --back and --decoupling left on the back comes to top (D-096; r2 is then
              assembled on one side). Their back-side copper goes (a via stays where a track, a pad of a part that
              stays, or the VDDRF feed via still holds it); teardrops no track of their net touches go too. The SMPS
              parts (TOP_SMPS) go on ST's lands, nudged off them for D-052's 0.5 mm (SMPS_NUDGE; C318 - L302 keep ST's
              0.333 mm, ST_GAPS), with ST's copper for them: SMPS_LX, SMPS_MID, VFBSMPS, the 0.5 mm +3V3 from C23 to the
              VDDSMPS via, VSSSMPS from C29 to pin 42 and into the exposed pad, and ST's ground vias on that run (ours
              give way where ST's hole would be too near). The rest go to TOP_SPOTS, 1.9-10.2 mm out, clear of the
              lanes the signal pins' fan-out needs (TOP_FREE past the tips of pins 1-17 and 35-68; on the right side
              2 mm or more of F.Cu past the tips of pins 5-17, the owner's ask), each on its own
              0.2 mm track from its pin (TOP_ROUTES, the VDDA bus at BUS_Z) and its own via to its plane. The owner's
              LED_GREEN legs under the SMPS lands go to B.Cu; VDDRF is fed from C307's +3V3 pad by B.Cu to FEED_VIA
              (L3 under the RF box is ST's ground), 0.5 mm off the RF nets.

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


def net_code(board, name):
    """The code of the net whose short name is name."""
    for n, item in board.GetNetsByName().items():
        if short(str(n)) == name:
            return item.GetNetCode()
    sys.exit(f"no net {name} on the board")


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

    def via(self, at, net, size, own=(), courts=True, clearance=CLEARANCE, hole_to_copper=HOLE_TO_COPPER):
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
                    if sh.Collide(ring, MM(clearance)) or sh.Collide(hole, MM(hole_to_copper)):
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


# --rf ---------------------------------------------------------------------------------------------------------------

RF_W, RF_GAP = 0.3, 0.2             # mm: 49.5 ohm GCPW over L2 on JLC04161H-7628 (scripts/gcpw.py); the gap is ST's
                                    # pour clearance, so the strip's F.Cu ground keeps its own setting
R401_AT = (-17.4, 107.2)            # design mm, vertical: pad 1 (RF_50) down to FL401, pad 2 (RF_MATCH) up to the pi
RF_NODE = (-19.629, 109.125)        # ST's RF_MATCH track end on C401 pad 1: the line keeps ST's way into the pi
FENCE_VIA, FENCE_OFFSET, FENCE_PITCH = (0.3, 0.2), 0.65, 1.2   # ST's via; rf-layout s2: 1-1.3 mm along an RF line
RF_FIT = 0.15                       # mm, the line against pads and tracks: the RF_50 class's clearance (ST's rule
                                    # allows 0.1); FL401's ground bump beside its output stands 0.2 mm off, as ST's
RF_STRIP_POUR = "MB1355 F.Cu RF_50"
PAD_KEEPOUT = "MB1355 pad keep-out"
CUT_KEEP = (-20.6, -18.45, 101.0, 104.25)   # ST's L2 cut-out kept under RF1 and FL401 only (x0, x1, z0, z1)
BOX_MARGIN = 0.55                   # from the outermost kept via's centre to the RF box's edge


def seg_dist(p, a, b):
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    t = 0.0 if dx == dz == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / (dx * dx + dz * dz)))
    return math.dist(p, (ax + t * dx, az + t * dz))


def line_dist(p, path):
    return min(seg_dist(p, a, b) for a, b in zip(path, path[1:]))


def rf_region(at):
    """Where ST's ground vias round the pi network and the antenna feed stand (thinned, not removed)."""
    x, z = at
    return (x <= -17.9 and z >= 108.2) or (x <= -18.4 and z >= 106.3)


def rf_short(board):
    """The RF line from FL401 to the pi network straight and short, 0.3 mm over L2 (D-094)."""
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    r401, fl401 = fps["R401"], fps["FL401"]
    if math.dist(D(r401.GetPosition()), R401_AT) < 0.01:
        sys.exit("--rf: done already (R401 is beside FL401)")
    a1 = next(p for p in fl401.Pads() if short(p.GetNetname()) == "RF_50")
    rf50, rfm = a1.GetNetCode(), next(p for p in fps["C401"].Pads() if short(p.GetNetname()) == "RF_MATCH").GetNetCode()
    gnd = board.FindNet("GND").GetNetCode()
    fl_gnd = [D(p.GetPosition()) for p in fl401.Pads() if p.GetNetCode() == gnd]
    # 1. ST's route: every RF_50 track, the RF_MATCH tracks right of the pi (ST's stub into C401 and L401 stays),
    #    the RF_50 taper pour at FL401 and the pad keep-out at R401's old pad
    gone = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and (
        t.GetNetCode() == rf50 or (t.GetNetCode() == rfm and max(D(t.GetStart())[0], D(t.GetEnd())[0]) > RF_NODE[0] + 0.01))]
    old_len = sum(mm(t.GetLength()) for t in gone)
    areas = [z for z in board.Zones() if z.GetZoneName() == RF_STRIP_POUR and not z.GetIsRuleArea()]
    between = [z for z in board.Zones() if z.GetZoneName() == PAD_KEEPOUT and z.GetIsRuleArea()
               and z.GetBoundingBox().Contains(r401.GetPosition())]
    if len(areas) != 1 or len(between) != 1:
        sys.exit(f"--rf: ST's RF_50 pour ({len(areas)}) or the no-pour area between R401's pads ({len(between)}) "
                 "not found once")
    for item in gone + areas:
        RM.drop(board, item)
    print(f"taken up: ST's line from FL401 to the pi, {len(gone)} pieces, {old_len:.2f} mm; its taper pour at FL401")

    # 2. R401 vertical beside FL401, pad 1 down
    r401.SetLocked(False)
    r401.SetPosition(B(*R401_AT))
    for rot in (90.0, 270.0):
        r401.SetOrientationDegrees(rot)
        pads = {p.GetNetCode(): D(p.GetPosition()) for p in r401.Pads()}
        if pads[rf50][1] < pads[rfm][1]:
            break
    p1, p2 = pads[rf50], pads[rfm]
    bb = between[0].GetBoundingBox()
    w, h = mm(bb.GetWidth()), mm(bb.GetHeight())
    set_outline(between[0], rect(R401_AT[0] - h / 2, R401_AT[0] + h / 2, R401_AT[1] - w / 2, R401_AT[1] + w / 2))
    print(f"R401 at {R401_AT}, {r401.GetOrientationDegrees():.0f} deg: pad 1 {p1}, pad 2 {p2}; ST's no-pour area "
          f"between its pads turned with it")

    # 3. the new line: FL401 A1 up 0.4 mm, 45 deg up-right to R401's column, up into pad 1; pad 2 up 0.4 mm, 45 deg
    #    up-left to ST's row into C401, left to ST's stub
    s = D(a1.GetPosition())
    k1 = (s[0], round(s[1] + 0.4, 3))
    k2 = (p1[0], round(k1[1] + (p1[0] - k1[0]), 3))
    if not k2[1] < p1[1]:
        sys.exit(f"--rf: the 45 deg run ends at {k2}, past R401's pad 1 {p1}")
    q1 = (p2[0], round(p2[1] + 0.4, 3))
    q2 = (round(q1[0] - (RF_NODE[1] - q1[1]), 3), RF_NODE[1])
    rf50_path, rfm_path = [s, k1, k2, p1], [p2, q1, q2, RF_NODE]
    path = rf50_path + rfm_path

    # 4. ST's ground vias in the strip. Kept: those with a track (a pad's own), those at FL401's ground bumps and the
    #    strip's left edge (D-088, 1.2 mm apart already), and round the pi network thinned to FENCE_PITCH, each shunt
    #    part's ground pad (C401, C402) keeping its two nearest (rf-layout s3). The old route's fence goes. None may
    #    stand in the new line's gap.
    vias = thin_strip_vias(board, fps, path, fl_gnd)

    fit = Fit(board)
    made = lay_line(board, fit, ((rf50, rf50_path), (rfm, rfm_path)))
    new_len = sum(mm(t.GetLength()) for t in made)
    print(f"the new line: {len(made)} segments, {new_len:.2f} mm of {RF_W} mm (plus R401), was {old_len:.2f} mm")

    # 5. the fence: ground vias FENCE_OFFSET either side of the line, FENCE_PITCH apart, counting the vias kept
    lay_fence(board, fit, path)

    # 6. the RF box: ST's strip pours cut to the line, its fence and the kept vias; L2's cut-out under RF1 and FL401
    #    only; the placement keep-outs cut to the box, R401 out of them
    rf_box(board, path, (r401,), vias)


def in_strip(at):
    return CORRIDOR[0] <= at[0] <= CORRIDOR[1] and 101.0 <= at[1] <= 110.0


def strip_gnd_vias(board):
    gnd = board.FindNet("GND").GetNetCode()
    return [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd
            and in_strip(D(t.GetPosition()))]


def thin_strip_vias(board, fps, path, fl_gnd):
    """--rf step 4: ST's strip vias thinned round the line; returns how many there were."""
    gnd = board.FindNet("GND").GetNetCode()
    vias = strip_gnd_vias(board)
    tracked = {D(p) for t in board.GetTracks() if t.GetClass() != "PCB_VIA" for p in (t.GetStart(), t.GetEnd())}
    shunts = [D(p.GetPosition()) for ref in ("C401", "C402") for p in fps[ref].Pads() if p.GetNetCode() == gnd]
    keep, pi = [], []
    for v in vias:
        at = D(v.GetPosition())
        if line_dist(at, path) < RF_W / 2 + RF_GAP + mm(v.GetWidth(pcbnew.F_Cu)) / 2:
            continue
        if at in tracked or at[0] <= -24.0 or any(math.dist(at, g) <= 0.9 for g in fl_gnd):
            keep.append(v)
        elif rf_region(at):
            pi.append(v)
    for pad in shunts:
        for v in sorted(pi, key=lambda v: math.dist(D(v.GetPosition()), pad))[:2]:
            if v not in keep:
                keep.append(v)
    for v in sorted(pi, key=lambda v: min(math.dist(D(v.GetPosition()), g) for g in shunts)):
        if v not in keep and all(math.dist(D(v.GetPosition()), D(k.GetPosition())) >= FENCE_PITCH - 0.1 for k in keep):
            keep.append(v)
    dropped = [v for v in vias if v not in keep]
    for v in dropped:
        RM.drop(board, v)
    print(f"ground vias in ST's strip: {len(vias)}, {len(dropped)} taken out, {len(keep)} kept "
          f"(round the pi thinned to {FENCE_PITCH} mm)")
    return len(vias)


def lay_line(board, fit, runs):
    """The RF line's segments on F.Cu, each checked at RF_FIT; nothing is added unless all fit."""
    made = []
    for net, pts in runs:
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) < 0.001:
                continue
            if not fit.track(B(*a), B(*b), RF_W, pcbnew.F_Cu, net, RF_FIT):
                sys.exit(f"the line {a} -> {b} does not clear the copper round it by {RF_FIT} mm")
            made.append((net, a, b))
    made = [make_track(board, B(*a), B(*b), RF_W, pcbnew.F_Cu, net) for net, a, b in made]
    for t in made:
        fit.add(t)
    return made


def lay_fence(board, fit, path):
    """--rf step 5: ground vias FENCE_OFFSET either side of the line, FENCE_PITCH apart, counting the vias there."""
    gnd = board.FindNet("GND").GetNetCode()
    reach = RF_W / 2 + RF_GAP + FENCE_VIA[0] / 2
    fence = [D(t.GetPosition()) for t in strip_gnd_vias(board)]
    added = []
    for a, b in zip(path, path[1:]):
        if math.dist(a, b) < 0.001:
            continue
        n = max(1, int(math.dist(a, b) / 0.05))
        ux, uz = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
        for i in range(n + 1):
            c = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            for side in (1, -1):
                at = (round(c[0] - side * uz * FENCE_OFFSET, 3), round(c[1] + side * ux * FENCE_OFFSET, 3))
                if line_dist(at, path) < reach - 1e-6 or not in_strip(at):
                    continue
                if any(math.dist(at, f) < FENCE_PITCH - 0.05 for f in fence):
                    continue
                if fit.via(B(*at), gnd, FENCE_VIA, courts=True, clearance=RF_GAP):
                    v = make_via(board, B(*at), gnd, FENCE_VIA)
                    fit.add(v)
                    fence.append(at)
                    added.append(at)
    print(f"fence: {len(added)} new ground vias {FENCE_VIA[0]} / {FENCE_VIA[1]} mm, {FENCE_OFFSET} mm off the line")
    return added


def rf_box(board, path, parts, vias_before):
    """--rf step 6: the strip's pours and keep-outs cut to the RF box, the parts' courtyards out of the keep-outs."""
    x0, x1 = CORRIDOR
    fence = [D(t.GetPosition()) for t in strip_gnd_vias(board)]
    right = max([x for x, z in fence] + [x for x, z in path]) + BOX_MARGIN
    right = math.ceil(right * 20) / 20
    keep_box = rect(-60.0, right, 90.0, 120.0)
    for name in STRIP_ZONES:
        (z,) = zone_named(board, name, rule=False)
        shape = pcbnew.SHAPE_POLY_SET(z.Outline())
        a = mm(mm(shape.Area()))
        shape.BooleanIntersection(keep_box)
        set_outline(z, shape)
        print(f"  {name}: {a:.0f} -> {mm(mm(shape.Area())):.0f} mm2")
    (cut,) = zone_named(board, CUT_OUT, rule=True)
    shape = pcbnew.SHAPE_POLY_SET(cut.Outline())
    a = mm(mm(shape.Area()))
    shape.BooleanIntersection(rect(*CUT_KEEP))
    set_outline(cut, shape)
    print(f"  {CUT_OUT}: {a:.1f} -> {mm(mm(shape.Area())):.1f} mm2 (under RF1 and FL401)")
    courts = pcbnew.SHAPE_POLY_SET()
    for fp in parts:
        fp.BuildCourtyardCaches()
        courts.BooleanAdd(grown(fp.GetCourtyard(pcbnew.F_CrtYd), 0.3))
    for name in STRIP_KEEPOUTS:
        for z in zone_named(board, name, rule=True):
            shape = pcbnew.SHAPE_POLY_SET(z.Outline())
            a = mm(mm(shape.Area()))
            shape.BooleanIntersection(keep_box)
            shape.BooleanSubtract(courts)
            if shape.OutlineCount() == 0 or mm(mm(shape.Area())) < 0.5:
                RM.drop(board, z)
                print(f"  {name}: {a:.1f} mm2 -> gone")
                continue
            if any(shape.HoleCount(i) for i in range(shape.OutlineCount())):
                shape.Fracture()
            set_outline(z, shape)
            print(f"  {name}: {a:.1f} -> {mm(mm(shape.Area())):.1f} mm2")
    left = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and in_strip(D(t.GetPosition())))
    print(f"RF box x {x0} .. {right}; freed beside it: {(x1 - right) * (109.96 - 101.415):.0f} mm2 on each layer; "
          f"vias in ST's strip {vias_before} -> {left}")


# --rf-straight -------------------------------------------------------------------------------------------------------

R401_LINE_Z = 106.5     # design mm, R401's centre on FL401's column: 1.5 mm of pad-to-body gap to FL401 and to C401,
                        # D-052's 0.5 mm with room for the fence beside it
C401_PAD1_X = -19.45    # C401 across the line's top: pad 1 (RF_MATCH) over the line's end (0.15 mm off its centre,
                        # the 0.3 mm line inside the 0.635 mm pad) and 0.515 mm from L401's pad 1 (D-052's 0.5 mm)
SHUNT_VIAS, SHUNT_REACH = 2, 1.0    # rf-layout s3: two ground vias per shunt part, within 1 mm of its ground pad


def shunt_vias(board, fit, pads):
    """At least SHUNT_VIAS ground vias within SHUNT_REACH of each shunt part's ground pad; adds the missing ones."""
    gnd = board.FindNet("GND").GetNetCode()
    added = []
    for ref, pad in pads:
        at0 = D(pad.GetPosition())
        have = [D(t.GetPosition()) for t in strip_gnd_vias(board) if math.dist(D(t.GetPosition()), at0) <= SHUNT_REACH]
        for r in (0.75, 0.85, 0.95):
            for k in range(24):
                if len(have) >= SHUNT_VIAS:
                    break
                a = math.radians(15 * k)
                at = (round(at0[0] + r * math.cos(a), 3), round(at0[1] + r * math.sin(a), 3))
                if any(math.dist(at, h) < FENCE_PITCH - 0.4 for h in have):
                    continue
                if fit.via(B(*at), gnd, FENCE_VIA, courts=True, clearance=RF_GAP):
                    fit.add(make_via(board, B(*at), gnd, FENCE_VIA))
                    have.append(at)
                    added.append((ref, at))
        if len(have) < SHUNT_VIAS:
            sys.exit(f"--rf-straight: {ref}'s ground pad has {len(have)} ground via(s) within {SHUNT_REACH} mm")
    print(f"shunt ground vias: {len(added)} added " + ", ".join(f"{r} {a}" for r, a in added))


def rf_straight(board):
    """The RF line from FL401 to the pi as one straight run up FL401's column, R401 in it, C401 across its top
    (D-095, after --rf)."""
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    r401, c401, l401, fl401 = fps["R401"], fps["C401"], fps["L401"], fps["FL401"]
    a1 = next(p for p in fl401.Pads() if short(p.GetNetname()) == "RF_50")
    s = D(a1.GetPosition())
    if abs(D(r401.GetPosition())[0] - s[0]) < 0.01:
        sys.exit("--rf-straight: done already (R401 is on FL401's column)")
    if math.dist(D(r401.GetPosition()), R401_AT) > 0.01:
        sys.exit("--rf-straight: R401 is not where --rf puts it; run --rf first")
    rf50 = a1.GetNetCode()
    rfm = next(p for p in c401.Pads() if short(p.GetNetname()) == "RF_MATCH").GetNetCode()
    gnd = board.FindNet("GND").GetNetCode()
    fl_gnd = [D(p.GetPosition()) for p in fl401.Pads() if p.GetNetCode() == gnd]
    l1 = next(p for p in l401.Pads() if p.GetNetCode() == rfm)
    row = D(l1.GetPosition())[1]                  # ST's pi row (L401, C401's pad 1, C402's pad 1)

    # 1. --rf's line: every RF_50 track and the RF_MATCH tracks but ST's 0.6 mm stub out of L401
    gone = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and (
        t.GetNetCode() == rf50 or (t.GetNetCode() == rfm and mm(t.GetWidth()) < 0.59))]
    stub = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetCode() == rfm and mm(t.GetWidth()) >= 0.59]
    if len(stub) != 1:
        sys.exit(f"--rf-straight: ST's 0.6 mm RF_MATCH stub out of L401 found {len(stub)} times")
    old_len = sum(mm(t.GetLength()) for t in gone)
    for t in gone:
        RM.drop(board, t)
    print(f"taken up: --rf's line, {len(gone)} pieces, {old_len:.2f} mm")

    # 2. R401 on FL401's column, pad 1 down; ST's no-pour area between its pads moved with it
    between = [z for z in board.Zones() if z.GetZoneName() == PAD_KEEPOUT and z.GetIsRuleArea()
               and z.GetBoundingBox().Contains(r401.GetPosition())]
    if len(between) != 1:
        sys.exit(f"--rf-straight: the no-pour area between R401's pads found {len(between)} times")
    old = r401.GetPosition()
    r401.SetPosition(B(s[0], R401_LINE_Z))
    between[0].Move(r401.GetPosition() - old)
    pads = {p.GetNetCode(): D(p.GetPosition()) for p in r401.Pads()}
    p1, p2 = pads[rf50], pads[rfm]
    if not p1[1] < p2[1]:
        sys.exit("--rf-straight: R401's RF_50 pad is not the lower one")
    print(f"R401 at {(s[0], R401_LINE_Z)}: pad 1 {p1}, pad 2 {p2}")

    # 3. C401 across the line's top, pad 1 (RF_MATCH) left on ST's pi row, pad 2 (GND) right
    c401.SetLocked(False)
    for rot in (0.0, 180.0):
        c401.SetOrientationDegrees(rot)
        cp = {p.GetNetCode(): p for p in c401.Pads()}
        if cp[rfm].GetPosition().x < cp[gnd].GetPosition().x:
            break
    c401.SetPosition(c401.GetPosition() + B(C401_PAD1_X, row) - cp[rfm].GetPosition())
    c1, c2 = D(cp[rfm].GetPosition()), D(cp[gnd].GetPosition())
    half = mm(cp[rfm].GetBoundingBox().GetWidth()) / 2
    if abs(c1[0] - s[0]) > half - RF_W / 2 + 1e-6:
        sys.exit(f"--rf-straight: the line's end leaves C401's pad 1 ({c1})")
    gap = (c1[0] - half) - mm(l1.GetBoundingBox().GetRight()) + 100
    if gap < 0.5 - 1e-6:
        sys.exit(f"--rf-straight: C401's pad 1 is {gap:.3f} mm from L401's (D-052: 0.5 mm)")
    print(f"C401 at {D(c401.GetPosition())}, {c401.GetOrientationDegrees():.0f} deg: pad 1 {c1}, pad 2 (GND) {c2}; "
          f"{gap:.3f} mm from L401's pad 1")

    # 4. the line: FL401 A1 straight up into R401's pad 1; pad 2 straight up to ST's pi row inside C401's pad 1
    top = (s[0], row)
    path = [s, p1, p2, top]
    vias_before = thin_strip_vias(board, fps, path, fl_gnd)
    fit = Fit(board)
    made = lay_line(board, fit, ((rf50, [s, p1]), (rfm, [p2, top])))
    new_len = sum(mm(t.GetLength()) for t in made)
    print(f"the new line: {len(made)} segments, {new_len:.2f} mm of {RF_W} mm (plus R401), straight; was "
          f"{old_len:.2f} mm")
    lay_fence(board, fit, path)
    shunt_vias(board, fit, [(ref, p) for ref in ("C401", "C402") for p in fps[ref].Pads() if p.GetNetCode() == gnd])
    rf_box(board, path, (r401, c401), vias_before)


# --top ---------------------------------------------------------------------------------------------------------------

TOP_SMPS = {"C309": "C23", "C314": "C29", "L301": "L1", "L302": "L5"}   # ours: ST's MB1355 part (C318 = C24, D-093)
SMPS_NUDGE = {"C309": (-0.05, 0.0), "L301": (-0.05, 0.0), "C314": (0.0, 0.05)}
# design mm off ST's lands, for D-052's 0.5 mm: on the lands L301-L302 are 0.497, L302-C314 0.491 and C309-C318
# 0.478 mm apart; ST's tracks stay on the moved pads
ST_GAPS = {("C318", "L302"): 0.333}
# ST's own spacing, kept (an exception to D-052): C24 to L5 on MB1355. Lifting L302 0.17 mm puts its SMPS_LX pad on ST's
# VSSSMPS track from C29 to pin 42; lowering C318 puts its ground pad on ST's 0.5 mm VDDSMPS track from C23
TOP_SPOTS = {   # ours, design mm: centre, and the net of the pad that faces the pin (or the feed) with its side
    "C308": (-22.313, 103.61, "+3V3", "+x"),   # rev A's VDDRF spots (D-037, D-048): the 100 pF nearer pin 33
    "C307": (-21.482, 104.67, "+3V3", "+x"),
    "C301": (-16.35, 102.75, "+3V3", "-x"),    # right of the RF box over the free pins 26-29 (D-087): VDD 30's pair,
    "C302": (-16.35, 103.87, "+3V3", "-x"),    #   as ST's C19 / C20 sit together on MB1355
    "C303": (-13.45, 91.6, "+3V3", "+z"),      # the corner past pins 68 and 1, where no pin escapes; 0.5 mm off
                                               #   the square of U301's pad tips (D-052 counts it whole)
    "C304": (-12.2, 92.95, "+3V3", "+z"),
    "C306": (-11.7, 91.2, "+3V3", "-x"),
    # the right side (the owner, 2026-12-09): 2 mm or more of F.Cu past the tips of pins 5-17 before a part
    "R302": (-9.7, 95.226, "BOOT0", "-x"),     # across the rows of the unused pins 3 / 4: no signal row behind it
    "C317": (-10.33, 96.6, "NRST", "-x"),      # flat across pin 8's row, 0.23 mm under pin 9's: only pin 7's row
                                               #   behind it; 0.505 mm under C103 (D-052)
    "C310": (-10.0, 100.151, "VDDA", "-z"),    # the VDDA row on its bus from pins 13 / 14: 10 nF, 100 nF, 1 uF, 1 uF,
    "C312": (-8.715, 99.856, "VDDA", "-z"),    #   the ferrite last; the VDDA pads 0.15 mm over the bus so that they
    "C313": (-7.43, 100.151, "VDDA", "-z"),    #   keep 0.5 mm from C103 (D-052); C311 and FB301 courtyards apart
    "C311": (-5.88, 100.151, "VDDA", "-z"),    #   (0.08 mm)
    "FB301": (-3.5, 99.376, "VDDA", "-x"),
}
TOP = tuple(TOP_SPOTS)
TOP_FREE = 1.2       # mm past each signal-side pin's tip (pins 1-17, 35-68) kept free of the new parts: D-048's two
                     # fan-out via rows (0.30 and 0.75 mm past the tips, 0.25 mm vias) and their clearance
VDDA_BUS, BUS_Z = ("C310", "C312", "C313", "C311", "FB301"), 99.226   # pin 14's row
TOP_ROUTES = (   # F.Cu, TOP_W: U301's pin, the bends, the pad ("REF:NET"); every end is checked to sit in its pad
    ("U301.30", (-19.212, 101.85), (-18.312, 102.75), "C301:+3V3"),
    ("C301:+3V3", "C302:+3V3"),
    ("U301.33", (-20.412, 102.308), "C308:+3V3"),       # rev A's pin-33 run (D-059), 0.5 mm off RF1
    ("C308:+3V3", (-20.883, 104.441), "C307:+3V3"),
    ("U301.68", (-14.412, 92.85), (-13.642, 92.08), "C303:+3V3"),
    ("U301.1", (-12.796, 94.026), "C304:+3V3"),
    ("U301.5", (-12.6, 95.626), (-12.2, 95.226), "R302:BOOT0"),
    ("U301.8", (-12.0, 96.826), (-11.774, 96.6), "C317:NRST"),
    ("U301.13", "U301.14"),                             # VREF+ to VDDA across the pins' gap, as ST's 44-45 link
)
TOP_W, TOP_FIT = 0.2, 0.15     # mm: ST's VDD stub width (D-059); the classes' clearance below 1 A (D-062)
TOP_STUB = 0.3                 # mm, a pad's stub to its own via (ST's VDDSMPS via stub is 0.25; one via per cap)
PAD_GAP = 0.05                 # mm, a new via ring off its pad: no via in a pad (solder wicks down an open hole)
VIA_REACH = 1.5                # mm, pad centre to its via at most
FEED_VIA = (-22.557, 99.992)   # the +3V3 via to L3 left of pin 36 (D-092), outside the RF box: VDDRF's feed
RF_NETS = ("RF1", "RF_50", "RF_MATCH", "RF_ANT")
RF_QUIET = 0.5                 # mm, VDDRF's feed from the RF nets' copper (D-059)


def stale_teardrops(board):
    """Teardrops that no track of their net touches any more: copper left by tracks taken up since 4376cf2."""
    tracks = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetCode() > 0]
    gone = []
    for z in list(board.Zones()):
        if not z.IsTeardropArea():
            continue
        layer = z.GetLayer()
        if not any(t.GetNetCode() == z.GetNetCode() and t.IsOnLayer(layer) and
                   z.Outline().Collide(t.GetEffectiveShape(layer), 0) for t in tracks):
            gone.append(z)
    for z in gone:
        RM.drop(board, z)
    return len(gone)


def take_up_back(board, refs):
    """The B.Cu copper of the back-side parts: each track ending in one of their pads, and each via at its far end that
    nothing else holds (another track, a pad of a part that stays, FEED_VIA)."""
    pads = [p for r in refs for p in board.FindFootprintByReference(r).Pads()]
    moving = set(refs) | {"C318"}
    stays = [p for f in board.GetFootprints() if f.GetReference() not in moving for p in f.Pads()]
    gone = {}
    for t in list(board.GetTracks()):
        if t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.B_Cu and \
                any(p.HitTest(e) for e in (t.GetStart(), t.GetEnd()) for p in pads):
            gone[t.m_Uuid.AsString()] = t
    ends = [e for t in gone.values() for e in (t.GetStart(), t.GetEnd())]
    feed = B(*FEED_VIA)
    for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]:
        r = v.GetWidth(pcbnew.F_Cu) // 2
        if not any((e - v.GetPosition()).EuclideanNorm() <= r for e in ends) or (v.GetPosition() - feed).EuclideanNorm() < MM(0.01):
            continue
        held = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.m_Uuid.AsString() not in gone and
                t.GetNetCode() == v.GetNetCode() and any((e - v.GetPosition()).EuclideanNorm() <= r for e in (t.GetStart(), t.GetEnd()))]
        ring = pcbnew.SHAPE_CIRCLE(v.GetPosition(), r)
        on_pad = [p for p in stays if p.GetNetCode() == v.GetNetCode() and near(p, v.GetPosition(), 1.0) and
                  any(p.IsOnLayer(l) and p.GetEffectiveShape(l).Collide(ring, 0) for l in (pcbnew.F_Cu, pcbnew.B_Cu))]
        if not held and not on_pad:
            gone[v.m_Uuid.AsString()] = v
    for item in gone.values():
        RM.drop(board, item)
    return len(gone)


def face(fp, net, side):
    """Turn fp (on top) so that its pad of net lies on side of its centre ('-x', '+x', '-z', '+z')."""
    for rot in (0.0, 90.0, 180.0, 270.0):
        fp.SetOrientationDegrees(rot)
        pad = next(p for p in fp.Pads() if short(p.GetNetname()) == net)
        dx, dz = (mm(v) for v in (pad.GetPosition() - fp.GetPosition()))
        dz = -dz
        if {"+x": dx > 0.1, "-x": dx < -0.1, "+z": dz > 0.1, "-z": dz < -0.1}[side]:
            return
    sys.exit(f"--top: no rotation puts {fp.GetReference()}'s {net} pad on its {side} side")


def to_top(fp):
    fp.SetLocked(False)
    if fp.IsFlipped():
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def place_smps(board, to_r2, data):
    """L301, L302, C309 and C314 on ST's lands (each pad on ST's pad of the same net), then SMPS_NUDGE."""
    for ref, st in TOP_SMPS.items():
        fp = board.FindFootprintByReference(ref)
        to_top(fp)
        part = next(p for p in data["parts"] if p["st"] == st)
        nets = data["st_parts"][st]["pads"]
        want = [(to_r2(x, y), data["net_map"].get(nets[n], nets[n])) for n, x, y in part["pads"]]
        fp.SetPosition(to_r2(*part["at"]))
        for extra in (0.0, 180.0):
            fp.SetOrientationDegrees(part["rot"] + extra)
            if all(any((p.GetPosition() - at).EuclideanNorm() < MM(0.01) and short(p.GetNetname()) == net
                       for p in fp.Pads()) for at, net in want):
                break
        else:
            sys.exit(f"--top: no orientation puts {ref}'s pads on ST's {st} pads with the same nets")
        dx, dz = SMPS_NUDGE.get(ref, (0.0, 0.0))
        fp.SetPosition(fp.GetPosition() + pcbnew.VECTOR2I(MM(dx), -MM(dz)))


def place_top(board):
    """The other parts at TOP_SPOTS, on top."""
    mcu = board.FindFootprintByReference("U301")
    tips = pcbnew.BOX2I(mcu.GetPosition(), pcbnew.VECTOR2L(0, 0))
    for p in mcu.Pads():
        if p.GetNumber() != "69" and p.GetNumber():
            tips.Merge(p.GetBoundingBox())
    for ref, (x, z, net, side) in TOP_SPOTS.items():
        fp = board.FindFootprintByReference(ref)
        to_top(fp)
        fp.SetPosition(B(x, z))
        face(fp, net, side)
    return tips


def spacing_problems(board, refs, tips):
    """D-052 against every other part, and TOP_FREE past U301's pad tips on its signal sides."""
    import place_block as PB
    problems = []
    fps = [f for f in board.GetFootprints()]
    for ref in refs:
        fp = board.FindFootprintByReference(ref)
        for other in fps:
            o = other.GetReference()
            if o != ref and (o not in refs or o > ref) and PB.gap_problem(fp, other):
                pair = tuple(sorted((ref, o)))
                if pair in ST_GAPS:
                    import respace as RS_
                    gap = RS_.gap_mm(fp, other)
                    if gap < ST_GAPS[pair] - 0.005:
                        problems.append(f"{ref} {gap:.3f} mm from {o}, under ST's own {ST_GAPS[pair]} mm")
                    else:
                        print(f"  {pair[0]} - {pair[1]}: {gap:.3f} mm, ST's spacing on MB1355 (kept, D-052 exception)")
                    continue
                problems.append(f"{ref} within {PB.ASSEMBLY_GAP} mm of {o}")
    mcu = board.FindFootprintByReference("U301")
    lanes = []
    for pin in mcu.Pads():
        if not pin.GetNumber().isdigit() or not (1 <= int(pin.GetNumber()) <= 17 or 35 <= int(pin.GetNumber()) <= 68):
            continue          # the antenna side, pins 18-34, has no signal (D-087)
        bb = pin.GetBoundingBox()
        d = pin.GetPosition() - mcu.GetPosition()
        g = MM(TOP_FREE)
        if abs(d.x) > abs(d.y):
            bb = pcbnew.BOX2I(pcbnew.VECTOR2I(bb.GetX() - (g if d.x < 0 else 0), bb.GetY()), pcbnew.VECTOR2L(bb.GetWidth() + g, bb.GetHeight()))
        else:
            bb = pcbnew.BOX2I(pcbnew.VECTOR2I(bb.GetX(), bb.GetY() - (g if d.y < 0 else 0)), pcbnew.VECTOR2L(bb.GetWidth(), bb.GetHeight() + g))
        lanes.append((pin.GetNumber(), bb))
    for ref in TOP:
        for p in board.FindFootprintByReference(ref).Pads():
            hit = [n for n, bb in lanes if bb.Intersects(p.GetBoundingBox())]
            if hit:
                problems.append(f"{ref}.{p.GetNumber()} within {TOP_FREE} mm of U301 pin {hit[0]}'s tip")
    return problems


def copper_problems(board, refs):
    """Each moved pad against other nets' tracks and vias: the classes' clearance (ST's for ST's SMPS parts)."""
    problems = []
    items = [t for t in board.GetTracks()]
    for ref in refs:
        gap = ST_CLEARANCE if ref in TOP_SMPS else TOP_FIT
        for p in board.FindFootprintByReference(ref).Pads():
            sh = p.GetEffectiveShape(pcbnew.F_Cu)
            for t in items:
                if t.GetNetCode() == p.GetNetCode() or not t.IsOnLayer(pcbnew.F_Cu) or not near(t, p.GetPosition(), 1.5):
                    continue
                if t.GetEffectiveShape(pcbnew.F_Cu).Collide(sh, MM(gap)):
                    problems.append(f"{ref}.{p.GetNumber()} within {gap} mm of {short(t.GetNetname())} at {D(t.GetPosition())}")
    return problems


def keepouts_round(board, refs):
    """The strip's placement keep-outs give way to the parts placed in them, by their courtyard and 0.3 mm (as --rf);
    any other footprint keep-out a part touches is a failure."""
    courts = pcbnew.SHAPE_POLY_SET()
    problems = []
    for ref in refs:
        fp = board.FindFootprintByReference(ref)
        fp.BuildCourtyardCaches()
        court = fp.GetCourtyard(pcbnew.F_CrtYd)
        for z in board.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowFootprints() and z.IsOnLayer(pcbnew.F_Cu) and \
                    z.Outline().Collide(court.Outline(0), 0):
                if z.GetZoneName() in STRIP_KEEPOUTS:
                    courts.BooleanAdd(grown(court, 0.3))
                else:
                    problems.append(f"{ref} in the keep-out {z.GetZoneName()}")
    if courts.OutlineCount():
        for name in STRIP_KEEPOUTS:
            for z in zone_named(board, name, rule=True):
                shape = pcbnew.SHAPE_POLY_SET(z.Outline())
                a = mm(mm(shape.Area()))
                shape.BooleanSubtract(courts)
                if any(shape.HoleCount(i) for i in range(shape.OutlineCount())):
                    shape.Fracture()
                set_outline(z, shape)
                if abs(mm(mm(shape.Area())) - a) > 0.01:
                    print(f"  {name}: {a:.1f} -> {mm(mm(shape.Area())):.1f} mm2 (round the VDDRF caps)")
    return problems


def smps_copper(board, to_r2, data):
    """ST's copper for the SMPS parts back on its lands: SMPS_LX, SMPS_MID, VFBSMPS, C23 -> VDDSMPS via's 0.5 mm +3V3,
    and VSSSMPS from C29's ground pad to pin 42 and on into the exposed pad, with ST's ground vias that touch a ground
    pad of the cluster or that ground run beside it. Our ground vias whose holes those would hit give way (D-092's
    pin-42 via); a track end that misses its nudged pad runs on into it; an end ST left beside a via of its net (C23's
    track stops 0.29 mm from the VDDSMPS via, joined on MB1355 by overlap only) slides onto the via's axis."""
    gnd = board.FindNet("GND").GetNetCode()
    cluster = [p for r in tuple(TOP_SMPS) + ("C318",) for p in board.FindFootprintByReference(r).Pads()]
    gnd_pads = [p for p in cluster if p.GetNetCode() == gnd]
    pin42 = end_of(board, "U301.42")
    segs = [[data["net_map"].get(t["net"], t["net"]), to_r2(*t["start"]), to_r2(*t["end"]), t["width"]]
            for t in data["tracks"]]
    wanted = [t for t in segs if t[0] in ("SMPS_LX", "SMPS_MID", "VFBSMPS") or (t[0] == "+3V3" and t[3] == 0.5)]
    ground = [t for t in segs if t[0] == "GND"]
    chain = [t for t in ground if any(p.HitTest(e) for e in t[1:3] for p in gnd_pads)]
    while True:
        more = [t for t in ground if t not in chain and any(
            (e - f).EuclideanNorm() < MM(0.01) and not pin42.HitTest(f) for e in t[1:3] for c in chain for f in c[1:3])]
        if not more:
            break
        chain += more
    into_ep = [t for t in ground if t not in chain and any((e - pin42.GetPosition()).EuclideanNorm() < MM(0.01) for e in t[1:3])]
    wanted += chain + into_ep
    st_vias = []
    for v in data["vias"]:
        at, size = to_r2(*v["at"]), (v["size"], v["drill"])
        ring = pcbnew.SHAPE_CIRCLE(at, MM(size[0]) // 2)
        if v["net"] == "GND" and (any(p.GetEffectiveShape(pcbnew.F_Cu).Collide(ring, 0) for p in gnd_pads) or
                                  any(pcbnew.SEG(a, b).Distance(at) <= MM(w / 2) for _, a, b, w in chain)):
            st_vias.append((at, size))
    for at, size in st_vias:
        ours = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetCode() == gnd and
                MM(0.005) < (v.GetPosition() - at).EuclideanNorm() < MM(size[1] / 2 + mm(v.GetDrill()) / 2 + HOLE_TO_HOLE)]
        for v in ours:
            stubs = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetCode() == gnd and
                     v.GetPosition() in (t.GetStart(), t.GetEnd())]
            for t in stubs + [v]:
                RM.drop(board, t)
            print(f"  our ground via at {D(v.GetPosition())} ({len(stubs)} stub) gives way to ST's at {D(at)}")
    have = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA"]
    key = lambda p: (p.x // 1000, p.y // 1000)
    todo = [t for t in wanted if not any(short(h.GetNetname()) == t[0] and {key(h.GetStart()), key(h.GetEnd())} ==
                                         {key(t[1]), key(t[2])} for h in have)]
    for seg in todo:
        net, a, b, w = seg
        for k in (1, 2):
            e, u = seg[k], seg[k] - seg[3 - k]
            if any((o is not seg) and ((o[1] - e).EuclideanNorm() < MM(0.01) or (o[2] - e).EuclideanNorm() < MM(0.01))
                   for o in wanted):
                continue          # meets another of ST's tracks
            pads = [p for p in cluster + [pin42] + list(board.FindFootprintByReference("U301").Pads())
                    if short(p.GetNetname()) == net and p.HitTest(e)]
            if pads and any(p.GetEffectiveShape(pcbnew.F_Cu).Collide(pcbnew.SHAPE_CIRCLE(e, 1), -MM(0.05)) for p in pads):
                continue          # well inside a pad of its net
            close = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and short(v.GetNetname()) == net and
                     (v.GetPosition() - e).EuclideanNorm() <= v.GetWidth(pcbnew.F_Cu) // 2 + MM(w / 2)]
            if close or (net == "GND" and any((at - e).EuclideanNorm() <= MM(size[0] / 2) for at, size in st_vias)):
                if close and (close[0].GetPosition() - e).EuclideanNorm() > close[0].GetWidth(pcbnew.F_Cu) // 2:
                    c = close[0].GetPosition()
                    seg[k] = pcbnew.VECTOR2I(c.x, e.y) if u.y == 0 else (pcbnew.VECTOR2I(e.x, c.y) if u.x == 0 else c)
                    print(f"  {net}: ST's end {D(e)} runs on to {D(seg[k])}, onto the via at {D(c)}")
                continue
            near_pads = [p for p in cluster if short(p.GetNetname()) == net and (p.GetPosition() - e).EuclideanNorm() < MM(0.6)]
            if not near_pads:
                sys.exit(f"--top: ST's {net} end {D(e)} lands on nothing of its net")
            c = near_pads[0].GetPosition()
            cross = u.x * (c.y - e.y) - u.y * (c.x - e.x)
            if abs(cross) / max(1, u.EuclideanNorm()) >= MM(0.03):
                sys.exit(f"--top: ST's {net} end {D(e)} misses its pad and does not point at it")
            seg[k] = pcbnew.VECTOR2I(c.x, e.y) if u.y == 0 else (pcbnew.VECTOR2I(e.x, c.y) if u.x == 0 else c)
            print(f"  {net}: ST's end {D(e)} runs on to {D(seg[k])} in {near_pads[0].GetParentFootprint().GetReference()}")
    fit = Fit(board)
    made = []
    for net, a, b, w in todo:
        code = net_code(board, net)
        if not fit.track(a, b, w, pcbnew.F_Cu, code, ST_CLEARANCE - 0.001):   # ST's tracks sit 0.1 mm apart exactly
            sys.exit(f"--top: ST's {net} track {D(a)} -> {D(b)} does not fit at ST's {ST_CLEARANCE} mm")
        made.append(make_track(board, a, b, w, pcbnew.F_Cu, code))
        fit.add(made[-1])
    vias, skipped = [], []
    for at, size in st_vias:
        if any(t.GetClass() == "PCB_VIA" and (t.GetPosition() - at).EuclideanNorm() < MM(0.005) for t in board.GetTracks()):
            continue
        if fit.via(at, gnd, size, own=tuple(TOP_SMPS) + ("C318", "U301"), courts=False, clearance=ST_CLEARANCE - 0.001,
                   hole_to_copper=0.2 - 0.001):   # ST's via sits 0.2 mm (JLCPCB's hole-to-copper) from its SMPS_LX track
            vias.append(make_via(board, at, gnd, size))
            fit.add(vias[-1])
        else:
            skipped.append(D(at))
    if skipped:
        sys.exit(f"--top: no room for ST's ground vias at {skipped}")
    print(f"ST's SMPS copper: {len(made)} track segments, ground vias at {[D(v.GetPosition()) for v in vias]}"
          + (f"; no room for {skipped}" if skipped else ""))


def led_green_middle(board):
    """The owner's LED_GREEN run (4376cf2) crosses ST's C314 land on its way from pin 38 to R801, and between the
    SMPS lands and HSE_IN there is no 0.15 mm channel on top: its two middle legs go (laid again on B.Cu by
    led_green_back). Returns the two ends left: the pin-38 leg's and R801's leg's free ends."""
    tracks = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and short(t.GetNetname()) == "LED_GREEN"
              and t.GetLayer() == pcbnew.F_Cu]
    pin = end_of(board, "U301.38")
    led = end_of(board, "R801:LED_GREEN")
    first = [t for t in tracks if pin.HitTest(t.GetStart()) or pin.HitTest(t.GetEnd())]
    last = [t for t in tracks if led.HitTest(t.GetStart()) or led.HitTest(t.GetEnd())]
    if len(tracks) != 4 or len(first) != 1 or len(last) != 1:
        sys.exit("--top: the owner's LED_GREEN run is not the four legs of 4376cf2")
    ends = []
    for t, pad in ((first[0], pin), (last[0], led)):
        ends.append(pcbnew.VECTOR2I(t.GetEnd() if pad.HitTest(t.GetStart()) else t.GetStart()))
    for t in tracks:
        if t is not first[0] and t is not last[0]:
            RM.drop(board, t)
    return ends


def back_hop(board, fit, net, a, b, what):
    """A via at a and at b (the larger size that fits) and a B.Cu track between them by maze, TOP_W."""
    import r2_power as RP
    import route_simple as RS
    code = net_code(board, net)
    vias = []
    for at in (a, b):
        size = next((sz for sz in VIA_SIZES if fit.via(at, code, sz)), None)
        if size is None:
            sys.exit(f"--top: no room for {what}'s via at {D(at)}")
        vias.append(make_via(board, at, code, size))
        fit.add(vias[-1])
    _, _, router = RP.rebuild(board)
    result, why = router.route(RS.Terminal(vias[0], a), RS.Terminal(vias[1], b), MM(TOP_W), allow_vias=False, layers=(1,),
                               margins=(2.0, 4.0), soft_pours="GND", quiet=(RF_NETS, RF_QUIET))
    if not result:
        sys.exit(f"--top: no B.Cu path for {what} ({why})")
    for t in result[0]:
        fit.add(t)
    print(f"{what}: vias at {D(a)} and {D(b)}, {sum(mm(t.GetLength()) for t in result[0]):.2f} mm on B.Cu")


def end_of(board, spec):
    """'U301.30' (a pin) or 'C301:+3V3' (a part's pad of that net) -> the pad."""
    if ":" in spec:
        ref, net = spec.split(":")
        return next(p for p in board.FindFootprintByReference(ref).Pads() if short(p.GetNetname()) == net)
    ref, num = spec.split(".")
    return next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)


def lay_routes(board, fit):
    """TOP_ROUTES and the VDDA bus at TOP_W, every segment at TOP_FIT; each end checked to lie in its pad."""
    routes = [list(r) for r in TOP_ROUTES]
    bus = [end_of(board, f"{r}:VDDA") for r in VDDA_BUS]
    routes.append(["U301.14"] + [(D(p.GetPosition())[0], BUS_Z) for p in bus[:-1]] + [(D(bus[-1].GetPosition())[0], BUS_Z)])
    made = []
    for r in routes:
        pts, ends = [], []
        for k, q in enumerate(r):
            if isinstance(q, str):
                pad = end_of(board, q)
                pts.append(pad.GetPosition())
                ends.append((k, pad))
            else:
                pts.append(B(*q))
        for k, pad in ends:
            if not pad.HitTest(pts[k]):
                sys.exit(f"--top: {r[k]} is not where the route expects it")
        last = r[-1]
        if not isinstance(last, str):
            hit = [p for f in board.GetFootprints() for p in f.Pads() if p.HitTest(pts[-1]) and p.GetParentFootprint().GetReference() != "U301"]
            if not hit:
                sys.exit(f"--top: the route from {r[0]} ends at {last}, on no pad")
        net = end_of(board, r[0]).GetNetCode()
        for a, b in zip(pts, pts[1:]):
            if not fit.track(a, b, TOP_W, pcbnew.F_Cu, net, TOP_FIT):
                sys.exit(f"--top: {r[0]}'s track {D(a)} -> {D(b)} does not clear other nets by {TOP_FIT} mm")
        for a, b in zip(pts, pts[1:]):
            made.append(make_track(board, a, b, TOP_W, pcbnew.F_Cu, net))
            fit.add(made[-1])
    print(f"tracks: {len(made)} segments in {len(routes)} runs, {TOP_W} mm")
    return made


def pad_via(board, fit, pad, ref, layer, outward):
    """One via from pad to its plane, off the pad by PAD_GAP: the shortest stub, the outward direction first."""
    net = pad.GetNetCode()
    shape = pad.GetEffectiveShape(pcbnew.F_Cu)
    best = None
    for i, d in enumerate(sorted(dirs(), key=lambda d: -(d[0] * outward[0] + d[1] * outward[1]))):
        s = 0.3
        while s <= VIA_REACH and (best is None or s + 0.1 * i < best[0]):
            at = along(pad.GetPosition(), d, s)
            for size in VIA_SIZES:
                ring = pcbnew.SHAPE_CIRCLE(at, MM(size[0]) // 2)
                if shape.Collide(ring, MM(PAD_GAP)) or not plane_there(board, layer, net, at, size[0] / 2 + 0.3):
                    continue
                if fit.via(at, net, size, own=(ref,)) and fit.track(pad.GetPosition(), at, TOP_STUB, pcbnew.F_Cu, net, TOP_FIT):
                    best = (s + 0.1 * i, at, size)
                    break
            if best is not None and best[1] == at:
                break
            s = round(s + RAY_STEP, 3)
    if best is None:
        return None
    _, at, size = best
    v = make_via(board, at, net, size)
    t = make_track(board, pad.GetPosition(), at, TOP_STUB, pcbnew.F_Cu, net)
    fit.add(v)
    fit.add(t)
    return v, size


def unit(v):
    n = math.hypot(v.x, v.y) or 1
    return (v.x / n, v.y / n)


def via_reached(board, pad):
    """pad's copper reaches a via or a drilled pad through tracks and pads of its net on its layer (pours not
    counted: each capacitor gets a via of its own, rf-layout s5)."""
    layer, net = pcbnew.F_Cu if pad.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu, pad.GetNetCode()
    tracks = [t for t in board.GetTracks() if t.GetNetCode() == net and t.GetClass() == "PCB_TRACK" and t.GetLayer() == layer]
    vias = [t for t in board.GetTracks() if t.GetNetCode() == net and t.GetClass() == "PCB_VIA"]
    pads = [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetCode() == net and p.IsOnLayer(layer)]
    seen, todo = set(), [pad]

    def at(item, q):
        if item.GetClass() == "PCB_TRACK":
            return any((q - e).EuclideanNorm() <= item.GetWidth() // 2 for e in (item.GetStart(), item.GetEnd()))
        return item.HitTest(q)

    while todo:
        it = todo.pop()
        if it.m_Uuid.AsString() in seen:
            continue
        seen.add(it.m_Uuid.AsString())
        if it.GetClass() == "PAD" and it.HasHole():
            return True
        ends = (it.GetStart(), it.GetEnd()) if it.GetClass() == "PCB_TRACK" else ()
        if any(v.HitTest(e) for v in vias for e in ends) or (it.GetClass() == "PAD" and any(it.HitTest(v.GetPosition()) for v in vias)):
            return True
        for t in tracks:
            if any(at(it, e) for e in (t.GetStart(), t.GetEnd())):
                todo.append(t)
        for p in pads:
            if any(p.HitTest(e) for e in ends):
                todo.append(p)
    return False


def plane_vias(board, fit):
    """A ground via for each ground pad of the moved parts that copper doesn't already take to L2; a +3V3 via at the
    feed end of C301 / C302 (C302), C306 and FB301."""
    made, lost = [], []
    jobs = []
    for ref in TOP + tuple(TOP_SMPS) + ("C318",):
        fp = board.FindFootprintByReference(ref)
        for p in fp.Pads():
            name = short(p.GetNetname())
            if name == "GND" and not via_reached(board, p):
                jobs.append((ref, p, pcbnew.In1_Cu))
            elif name == "+3V3" and ref in ("C302", "C306", "FB301"):
                jobs.append((ref, p, pcbnew.In2_Cu))
    for ref, p, layer in jobs:
        fp = board.FindFootprintByReference(ref)
        out = unit(p.GetPosition() - fp.GetPosition())
        if ref == "C302":
            out = (0.0, -1.0)      # up, away from the RF box (L3 is ST's ground there)
        new = pad_via(board, fit, p, ref, layer, out)
        if new is None:
            lost.append(f"{ref}.{p.GetNumber()} ({short(p.GetNetname())})")
            continue
        made.append((f"{ref}.{p.GetNumber()}", short(p.GetNetname()), D(new[0].GetPosition()), new[1]))
    for what, net, at, size in made:
        print(f"  {what:9s} {net:5s} via {size[0]} / {size[1]} at {at}")
    print(f"{len(made)} vias to the planes; no room for {len(lost)}: {', '.join(lost) or '-'}")
    if lost:
        sys.exit("--top: a pad has no via to its plane")


def vddrf_feed(board, fit):
    """VDDRF's supply: a +3V3 via at C307's +3V3 pad (the far cap: power enters the caps first, rf-layout s5), a B.Cu
    track from it out of the RF box to FEED_VIA, whose L3 is +3V3 (L3 under the box is ST's ground)."""
    import r2_power as RP
    import route_simple as RS
    plus = board.FindNet("+3V3").GetNetCode()
    feed = next((t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and (t.GetPosition() - B(*FEED_VIA)).EuclideanNorm() < MM(0.01)), None)
    if feed is None or feed.GetNetCode() != plus:
        sys.exit(f"--top: no +3V3 via at {FEED_VIA} to feed VDDRF")
    pad = end_of(board, "C307:+3V3")
    rf = [t for t in board.GetTracks() if short(t.GetNetname()) in RF_NETS] + \
         [p for f in board.GetFootprints() for p in f.Pads() if short(p.GetNetname()) in RF_NETS]
    shape = pad.GetEffectiveShape(pcbnew.F_Cu)
    tried = []
    for d in sorted(dirs(), key=lambda d: (d[0] > 0.1, abs(d[1]))):
        s = 0.3
        while s <= VIA_REACH:
            at = along(pad.GetPosition(), d, s)
            size = VIA_SIZES[-1] if s < 0.5 else VIA_SIZES[0]
            for size in VIA_SIZES:
                ring = pcbnew.SHAPE_CIRCLE(at, MM(size[0]) // 2)
                if shape.Collide(ring, MM(PAD_GAP)):
                    continue
                if any(it.GetEffectiveShape(pcbnew.F_Cu).Collide(ring, MM(RF_QUIET)) for it in rf if near(it, at, 2.0)):
                    continue
                if fit.via(at, plus, size, own=("C307",)) and fit.track(pad.GetPosition(), at, TOP_STUB, pcbnew.F_Cu, plus, TOP_FIT):
                    tried.append((s, at, size))
                    break
            if tried and tried[-1][1] == at:
                break
            s = round(s + RAY_STEP, 3)
    for s, at, size in sorted(tried, key=lambda t: t[0]):
        v = make_via(board, at, plus, size)
        stub = make_track(board, pad.GetPosition(), at, TOP_STUB, pcbnew.F_Cu, plus)
        _, _, router = RP.rebuild(board)
        result, _ = router.route(RS.Terminal(v, at), RS.Terminal(feed, feed.GetPosition()), MM(TOP_W), allow_vias=False,
                                   layers=(1,), margins=(2.0, 4.0), soft_pours="GND", quiet=(RF_NETS, RF_QUIET))
        if result:
            fit.add(v)
            fit.add(stub)
            for t in result[0]:
                fit.add(t)
            length = sum(mm(t.GetLength()) for t in result[0])
            print(f"VDDRF feed: via {size[0]} / {size[1]} at {D(at)} beside C307, {length:.2f} mm of B.Cu to {FEED_VIA}")
            return
        RM.drop(board, stub)
        RM.drop(board, v)
    sys.exit("--top: no B.Cu path from C307's +3V3 pad to the feed via")


def top_report(board):
    mcu = board.FindFootprintByReference("U301")
    pins = {p.GetNumber(): p for p in mcu.Pads()}
    which = {"C301": "30", "C302": "30", "C307": "33", "C308": "33", "C303": "68", "C304": "1", "C306": "68", "R302": "5",
             "C317": "8", "C310": "14", "C312": "13", "C313": "13", "C311": "14", "FB301": "14", "C309": "44",
             "C314": "41", "L301": "41", "L302": "43"}
    for ref, pin in which.items():
        fp = board.FindFootprintByReference(ref)
        tip = pins[pin].GetPosition()
        print(f"  {ref:6s} pin {pin:2s} at {D(fp.GetPosition())} {fp.GetOrientationDegrees():6.1f} deg, centre to pin "
              f"{mm((fp.GetPosition() - tip).EuclideanNorm()):.2f} mm")


def top(board):
    """U301's parts from the back to the top (D-096): ST's SMPS parts on ST's lands with ST's copper, the decoupling,
    the ferrite and BOOT0's pull-down at TOP_SPOTS, each on its own track from its pin and its own via to its plane."""
    fps = {r: board.FindFootprintByReference(r) for r in TOP + tuple(TOP_SMPS)}
    if not any(f.IsFlipped() for f in fps.values()):
        sys.exit("--top: done already (U301's parts are on top)")
    mcu = fps and board.FindFootprintByReference("U301")
    to_r2, data = st_frame(mcu)
    print(f"stale teardrops taken out: {stale_teardrops(board)}")
    print(f"taken up: {take_up_back(board, [r for r, f in fps.items() if f.IsFlipped()])} tracks and vias on the back")
    place_smps(board, to_r2, data)
    tips = place_top(board)
    led_ends = led_green_middle(board)
    refs = tuple(fps)
    problems = spacing_problems(board, refs, tips) + copper_problems(board, refs) + keepouts_round(board, refs)
    if problems:
        sys.exit("--top: " + "; ".join(problems))
    smps_copper(board, to_r2, data)
    fit = Fit(board)
    lay_routes(board, fit)
    back_hop(board, fit, "LED_GREEN", led_ends[0], led_ends[1], "LED_GREEN (the owner's run) under the SMPS lands")
    vddrf_feed(board, fit)
    plane_vias(board, Fit(board))
    top_report(board)
    back = [f.GetReference() for f in board.GetFootprints() if f.IsFlipped() and not f.GetReference().startswith(("TP", "NT"))]
    print(f"parts left on the back: {', '.join(back) or 'none'} (test pads and net ties are not assembled)")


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
    for name in ("back", "mcu-vias", "strip", "planes", "decoupling", "c318", "rf", "rf-straight", "top"):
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
    elif args.rf:
        rf_short(board)
    elif args.rf_straight:
        rf_straight(board)
    elif args.top:
        top(board)
    else:
        planes(board, path)
    RM.save(board, path, nets)
    if args.planes:
        report(pcbnew.LoadBoard(str(path)))


if __name__ == "__main__":
    main()
