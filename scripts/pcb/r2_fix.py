#!/usr/bin/env python3
"""r2's fixes from the owner's review of dc7aa90 (D-098): part spacing, one via per capacitor, and the open ground and
supply connections. The vias kept large for their contacts are r2_vias.py --shrink's.

    python3 scripts/pcb/r2_fix.py --spacing  [--board PATH]   one shot
    python3 scripts/pcb/r2_fix.py --supplies [--board PATH]   one shot
    python3 scripts/pcb/r2_fix.py --routes   [--board PATH]   after --supplies; a no-op once joined

--spacing: JLCPCB's 0.5 mm between part bodies and 2.5 mm from a body to the edge (place_block, D-052) for the parts
           that broke them on dc7aa90 (respace.py --check): U501's support capacitors and R518 (MOVES), C306 beside
           C304, R601 at the left edge. Each part moves by the listed step; the tracks that end on it keep their angles
           (REPOINT). Where two capacitors shared one ground or supply via (C511 / C512 / R518 / C508 on one GND spine
           with two vias, C304 / C306 on one GND and one +3V3 via), that copper is taken up (TAKE_UP) and each pad gets
           its own 0.25 / 0.15 mm via to its plane (OWN_VIAS): one via per decoupling capacitor, never shared
           (rf-layout s5, SWRA640, AN91445). C306's ground pad keeps the via it had of its own.
--supplies: the open GND and supply connections of the parts on the board (the owner's item 10): one via per ground
           or +3V3 pad island off its plane, the buck's input and output, U501's VM field to L3_VBAT.
--routes:  the supply pads no via reaches (ROUTES): R104's VBAT, R601's +5V, C102's PP_S and the right encoders'
           ENC_VCC, each routed on F.Cu / B.Cu by maze.py to its net's copper.

Each step refuses a board it does not recognise or a step already done, changes nothing when a check fails, removes the
teardrops on the copper it changes (draw them again in KiCad), and saves as r2_moves.save does (every track and via
keeps its own net). Coordinates are design mm (x right of the centre line, z up from the bottom), as in r2_planes.
"""

import argparse
import pathlib
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r2_moves as RM  # noqa: E402
import r2_planes as RP  # noqa: E402
import r2_seed  # noqa: E402

MM, mm = pcbnew.FromMM, pcbnew.ToMM
B, D, short = RP.B, RP.D, RP.short
TOL = 0.002                 # mm, a point on dc7aa90 is where this file says it is
SMALL_VIA = (0.25, 0.15)    # mm, JLCPCB's 4-layer minimum (D-097)
PLANES = {"GND": ("L2_GND", pcbnew.In1_Cu), "+3V3": ("L3_+3V3", pcbnew.In2_Cu)}
KEEP = []                   # removed items stay referenced until the board is saved (SWIG frees them otherwise)

# --spacing ------------------------------------------------------------------------------------------------------------
# (design dx, dz) mm. The gaps on dc7aa90 (respace.violations, bodies = pads + F.Fab box): C509-C510 0.05, C512-C511
# 0.15, C508-C511 0.20, C508-C512 0.25, C304-C306 0.43, C512-R518 0.45, C514-C510 0.475; R601 2.275 mm from the edge.
MOVES = {
    "C510": (0.50, 0.0),    # 0.05 -> 0.55 from C509
    "C514": (0.55, 0.0),    # stays 0.525 from C510
    "C508": (0.30, 0.0),    # 0.20 -> 0.50 from C511
    "C512": (0.0, 0.40),    # 0.15 -> 0.55 from C511
    "R518": (0.0, 0.50),    # 0.45 -> 0.55 from C512
    "C306": (0.0, -0.10),   # 0.43 -> 0.53 from C304
    "R601": (0.30, 0.0),    # 2.225 -> 2.525 mm from the edge (x -42.5)
    "R602": (0.10, 0.0),    # 0.55 from R601, R601's body (0.95 mm) not fitting between the edge's 2.5 mm and R602
}
# (net, kind, points): the shared copper taken up
TAKE_UP = [
    ("GND", "track", ((0.2, 58.8), (0.2, 59.4))),
    ("GND", "track", ((0.2, 59.4), (0.2, 60.9))),
    ("GND", "track", ((0.2, 60.9), (0.2, 61.275))),
    ("GND", "track", ((0.2, 61.275), (0.525, 61.6))),
    ("GND", "track", ((1.5, 58.8), (0.2, 58.8))),
    ("GND", "via", ((0.2, 59.4),)),
    ("GND", "via", ((0.2, 60.9),)),
    ("+3V3", "track", ((-12.18, 92.5), (-12.18, 92.95))),
    ("+3V3", "track", ((-12.18, 91.9), (-12.18, 92.5))),
    ("+3V3", "via", ((-12.18, 92.5),)),
    ("GND", "track", ((-11.22, 92.4), (-11.22, 92.95))),
    ("GND", "track", ((-11.22, 91.9), (-11.22, 92.4))),
    ("GND", "via", ((-11.22, 92.4),)),
]
# (net, old point, new point): every track end of that net at the old point goes to the new one (angles kept)
REPOINT = [
    ("DRV_VINT", (-2.15, 59.85), (-2.15, 60.25)),
    ("DRV_VINT", (-1.9, 60.1), (-1.9, 60.5)),
    ("DRV_VINT", (-1.2, 60.1), (-1.2, 60.5)),
    ("DRV_NSLEEP", (-1.125, 61.6), (-1.625, 61.6)),
    ("DRV_CP1", (1.738, 54.4), (2.238, 54.4)),
    ("DRV_CP1", (2.4, 53.738), (2.9, 53.738)),
    ("DRV_CP2", (2.4, 55.138), (2.9, 55.138)),
    ("GND", (4.4, 53.75), (4.95, 53.75)),
    ("GND", (4.4, 52.859), (4.95, 53.409)),
    ("GND", (-11.22, 91.9), (-11.22, 91.8)),
    ("ENC_SRC", (-39.8, 50.825), (-39.5, 50.825)),
    ("ENC_SRC", (-38.1, 50.825), (-38.0, 50.825)),
    ("ENC_SRC", (-37.788, 51.138), (-37.688, 51.138)),
]
# (net, a, b, width mm): new F.Cu tracks
ADD = [("DRV_NSLEEP", (-1.625, 61.6), (-1.125, 62.1), 0.15)]
OWN_VIAS = [("C511", "2"), ("C512", "2"), ("R518", "2"), ("C508", "2"), ("C304", "2"), ("C306", "1")]


def at(p, q, tol=TOL):
    return abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol


def tracks_of(board, net, vias=False):
    return [t for t in board.GetTracks() if short(t.GetNetname()) == net and (t.GetClass() == "PCB_VIA") == vias]


def find_taken(board, net, kind, points):
    if kind == "via":
        found = [v for v in tracks_of(board, net, True) if at(D(v.GetPosition()), points[0])]
    else:
        a, b = points
        found = [t for t in tracks_of(board, net) if (at(D(t.GetStart()), a) and at(D(t.GetEnd()), b)) or
                 (at(D(t.GetStart()), b) and at(D(t.GetEnd()), a))]
    if len(found) != 1:
        sys.exit(f"--spacing: {len(found)} {net} {kind}(s) at {points}, 1 expected: not dc7aa90's copper")
    return found[0]


def teardrops_on(board, items):
    """The teardrop zones that lie on any of these items' copper (a pad, via or track of the same net)."""
    gone = {}
    for z in board.Zones():
        if not z.IsTeardropArea():
            continue
        layer = z.GetFirstLayer()
        for it in items:
            if it.GetNetCode() == z.GetNetCode() and it.IsOnLayer(layer) and \
                    z.Outline().Collide(it.GetEffectiveShape(layer), 0):
                gone[z.m_Uuid.AsString()] = z
                break
    return list(gone.values())


def orphan_teardrops(board):
    """Teardrop zones on no copper of their net: dc7aa90 has 141, all VBAT, drawn while a22acae's ground and +3V3
    copper carried VBAT's name; refilled, four of them still leave loose VBAT copper. They go in every step."""
    items = [p for f in board.GetFootprints() for p in f.Pads()] + list(board.GetTracks())
    gone = [z for z in board.Zones() if z.IsTeardropArea() and not any(
        it.GetNetCode() == z.GetNetCode() and it.IsOnLayer(z.GetFirstLayer()) and
        z.Outline().Collide(it.GetEffectiveShape(z.GetFirstLayer()), 0) for it in items)]
    for z in gone:
        board.Remove(z)
    KEEP.extend(gone)
    if gone:
        print(f"{len(gone)} orphan teardrops removed ({', '.join(sorted({short(z.GetNetname()) for z in gone}))})")


def own_via(board, pad, world, RS):
    """The nearest spot for pad's own via to its plane (route_simple.via_spot: every rule, a stub on the pad's side),
    a via that touches no other copper of its net."""
    name, layer = PLANES[short(pad.GetNetname())]
    zone = next(z for z in board.Zones() if z.GetZoneName() == name and not z.GetIsRuleArea())
    world.plane_fill = pcbnew.SHAPE_POLY_SET(zone.GetFilledPolysList(layer))
    probe = RS.probe_for(board, pad.GetNet())
    return RS.via_spot(world, pad, probe)


def spacing(board):
    import respace
    import route_simple as RS
    fps = {ref: board.FindFootprintByReference(ref) for ref in MOVES}
    if at(D(fps["C508"].GetPosition()), (2.5, 58.8)):
        sys.exit("--spacing: done already")
    if not at(D(fps["C508"].GetPosition()), (2.2, 58.8)):
        sys.exit("--spacing: C508 is not where dc7aa90 has it")
    taken = [find_taken(board, *row) for row in TAKE_UP]
    moved_pads = [p for f in fps.values() for p in f.Pads()]
    repointed = []
    for net, old, new in REPOINT:
        ends = [(t, end) for t in tracks_of(board, net) for end, p in (("start", t.GetStart()), ("end", t.GetEnd()))
                if at(D(p), old)]
        if not ends:
            sys.exit(f"--spacing: no {net} track end at {old}: not dc7aa90's copper")
        repointed.append((ends, new))
    edited = [t for ends, _ in repointed for t, _ in ends]
    drops = teardrops_on(board, taken + edited + moved_pads)
    for it in drops + taken:
        board.Remove(it)
    KEEP.extend(drops + taken)
    for ref, (dx, dz) in MOVES.items():
        fps[ref].Move(pcbnew.VECTOR2I(MM(dx), MM(-dz)))
    for ends, new in repointed:
        for t, end in ends:
            (t.SetStart if end == "start" else t.SetEnd)(B(*new))
    for net, a, b, width in ADD:
        RP.make_track(board, B(*a), B(*b), width, pcbnew.F_Cu, RP.net_code(board, net))
    print(f"moved {', '.join(f'{r} {d}' for r, d in MOVES.items())}")
    print(f"taken up: {len(taken)} shared tracks and vias; {sum(len(e) for e, _ in repointed)} track ends moved; "
          f"{len(drops)} teardrops removed")
    RS.VIA_SIZES = (SMALL_VIA,)
    world = RS.World(board)
    for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):   # the planes: a via passes through the other net's plane
        world.fills[layer] = []
    made = []
    for ref, number in OWN_VIAS:
        pad = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number)
        spot = own_via(board, pad, world, RS)
        if spot is None:
            sys.exit(f"--spacing: no spot for {ref}.{number}'s own via; nothing written")
        d, where, diameter, drill, layer, width = spot
        via = RP.make_via(board, where, pad.GetNetCode(), (mm(diameter), mm(drill)))
        stub = RP.make_track(board, pad.GetPosition(), where, mm(width), layer, pad.GetNetCode())
        world.tracks += [via, stub]
        made.append(f"{ref}.{number} {short(pad.GetNetname())} via at {D(where)}, stub {d:.2f} mm")
    print("own vias:\n  " + "\n  ".join(made))
    pairs, edges = respace.violations(board)
    mine = set(MOVES) | {"C509", "C511", "C304", "F601"}
    left = [(g, a.GetReference(), b.GetReference()) for g, a, b in pairs
            if {a.GetReference(), b.GetReference()} & mine]
    left_edge = [f.GetReference() for f in edges if f.GetReference() in mine]
    if left or left_edge:
        sys.exit(f"--spacing: still too close {left} / at the edge {left_edge}; nothing written")


# --supplies -----------------------------------------------------------------------------------------------------------
# U501's VM vias (the 0.6 / 0.3 mm field at x -0.9 .. 5.1, z 54.7 .. 57.7 that moved with TI's stage) stand 4-7 mm above
# L3_VBAT's top edge (z 51, D-089) in the +3V3 plane: the island grows over them. No +3V3 via is in this box on dc7aa90.
VM_BUMP = (-1.9, 6.0, 51.0, 58.6)
# (net, points, width mm, what): F.Cu copper the owner's placement asks for (power-pcb-layout s3.1: the buck's input on
# top, C203 the HF capacitor at VIN and GND; TPS62933F layout guidance via D-049)
SUPPLY_TRACKS = [
    ("VBAT", [(19.1, 53.8), (19.1, 52.575), (19.875, 51.8)], 0.3, "U201 VIN (pin 3) to C203"),
    ("VBAT", [(19.875, 51.8), (20.7, 51.8), (21.1, 52.2), (21.1, 53.475)], 0.5, "C203 to R201's VBAT pad"),
    ("VBAT", [(21.1, 53.475), (23.5, 55.875)], 0.5, "R201 to C202"),
    ("VBAT", [(23.7, 55.875), (26.1, 55.875)], 0.8, "C202 to C201"),
    ("VBAT", [(26.1, 55.875), (26.1, 57.6)], 0.8, "C201 to C101's VBAT pad on L1_VBAT"),
    ("+5V", [(19.3, 58.5), (20.4, 58.5)], 0.6, "L201's +5V pad to the output via"),
    ("+5V", [(19.3, 59.3), (20.4, 59.3)], 0.6, "L201's +5V pad to the output via"),
    ("+5V", [(19.3, 60.2), (20.4, 60.2)], 0.6, "L201's +5V pad to the output via"),
    ("+5V", [(19.3, 61.0), (20.4, 61.0)], 0.6, "L201's +5V pad to the output via"),
    ("GND", [(0.65, 76.4), (0.65, 74.95), (1.28, 74.32)], 0.15, "U701 GND (pin 11) to C703's GND pad"),
]
ST_PIN = ("U301", "32")     # ST's GND stub from pin 32 into the exposed pad (MB1355, scripts/pcb/mb1355_rf.json)
SUPPLY_PLANES = {"GND": ("L2_GND", pcbnew.In1_Cu), "+3V3": ("L3_+3V3", pcbnew.In2_Cu),
                 "+5V": ("L3_+5V", pcbnew.In2_Cu), "VBAT": ("L3_VBAT", pcbnew.In2_Cu)}
POWER_PARTS = ("U201", "U202", "L201", "D102")   # an island with one of these carries the converters' current
POWER_VIAS = ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15))   # about 1 A per 0.3 mm drill (power-pcb-layout s3.5)


def zone_called(board, name):
    found = [z for z in board.Zones() if z.GetZoneName() == name and not z.GetIsRuleArea()]
    if len(found) != 1:
        sys.exit(f"--supplies: {len(found)} zones called {name}, 1 expected")
    return found[0]


def grow_vm(board):
    zone = zone_called(board, "L3_VBAT")
    x0, x1, z0, z1 = VM_BUMP
    box = RP.rect(x0, x1, z0, z1)
    if zone.Outline().Contains(B((x0 + x1) / 2, z1 - 0.5)):
        sys.exit("--supplies: done already (L3_VBAT reaches U501's VM vias)")
    plus = [v for v in tracks_of(board, "+3V3", True) if box.Contains(v.GetPosition())]
    if plus:
        sys.exit(f"--supplies: +3V3 vias in the VM box {[D(v.GetPosition()) for v in plus]}; nothing written")
    shape = pcbnew.SHAPE_POLY_SET(zone.Outline())
    shape.BooleanAdd(box)
    shape.Simplify()
    RP.set_outline(zone, shape)
    print(f"L3_VBAT grown over U501's VM vias: x {x0} .. {x1}, z {z0} .. {z1}")


def terminal_at(RS, board, net, at, tracks, end):
    """The pad of net under at, else the end of a track laid here, else a via of net at at; None for a pour of net or a
    bend. A polyline's own ends (end=True) must land on a pad, a via or a pour of their net."""
    for f in board.GetFootprints():
        for p in f.Pads():
            if short(p.GetNetname()) == net and p.HitTest(at):
                return RS.Terminal(p, at)
    for t in tracks:
        if at in (t.GetStart(), t.GetEnd()):
            return RS.Terminal(t, at, track=t)
    for v in tracks_of(board, net, True):
        if (v.GetPosition() - at).EuclideanNorm() <= MM(TOL):
            return RS.Terminal(v, at)
    if end and not any(not z.GetIsRuleArea() and short(z.GetNetname()) == net and z.GetLayer() == pcbnew.F_Cu and
                       z.Outline().Contains(at) for z in board.Zones()):
        sys.exit(f"--supplies: nothing of {net} at {D(at)}")
    return None


def lay_tracks(board, world, RS, rows):
    """Each row's polyline on F.Cu, every segment checked exactly (World.track_problem) before it is added."""
    made = []
    for net, points, width, what in rows:
        code = RP.net_code(board, net)
        probe = RS.probe_for(board, board.GetNetsByNetcode()[code])
        new = []
        for k, (a, b) in enumerate(zip(points, points[1:])):
            pa, pb = B(*a), B(*b)
            own = [t for t in (terminal_at(RS, board, net, pa, new, k == 0),
                               terminal_at(RS, board, net, pb, new, k == len(points) - 2)) if t]
            why = world.track_problem(pa, pb, pcbnew.F_Cu, MM(width), probe, own)
            if why:
                sys.exit(f"--supplies: {what} {a} -> {b}: {why}; nothing written")
            t = RP.make_track(board, pa, pb, width, pcbnew.F_Cu, code)
            world.tracks.append(t)
            new.append(t)
        made.append(f"{net} {what}: {len(new)} segment(s) at {width} mm")
    return made


def st_pin_stub(board, world, RS):
    """ST's track from U301's pin 32 (GND) into the exposed pad, from MB1355's file in r2's frame (D-037)."""
    import math
    mcu = board.FindFootprintByReference(ST_PIN[0])
    to_r2, data = RP.st_frame(mcu)
    st_pin = data["mcu"]["pads"][ST_PIN[1]]
    rows = [t for t in data["tracks"] if t["net"] == "GND" and t["layer"] == "F.Cu" and
            min(math.dist(t["start"], st_pin), math.dist(t["end"], st_pin)) < 0.01]
    if len(rows) != 1:
        sys.exit(f"--supplies: {len(rows)} ST GND tracks at U1 pin {ST_PIN[1]}, 1 expected")
    t = rows[0]
    a, b = D(to_r2(*t["start"])), D(to_r2(*t["end"]))
    return lay_tracks(board, world, RS, [("GND", [a, b], t["width"], f"ST's stub from U301 pin {ST_PIN[1]}")])


def islands(board, net):
    """net's copper in islands joined by KiCad's connectivity (zones filled): [(zone names, pads)]."""
    code = RP.net_code(board, net)
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    items = [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetCode() == code]
    items += [t for t in board.GetTracks() if t.GetNetCode() == code]
    items += [z for z in board.Zones() if z.GetNetCode() == code and not z.GetIsRuleArea() and not z.IsTeardropArea()]
    index = {it.m_Uuid.AsString(): i for i, it in enumerate(items)}
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, it in enumerate(items):
        for other in conn.GetConnectedItems(it):
            j = index.get(other.m_Uuid.AsString())
            if j is not None:
                parent[find(i)] = find(j)
    groups = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), []).append(it)
    return [({z.GetZoneName() for z in g if z.GetClass() == "ZONE"}, [p for p in g if p.GetClass() == "PAD"])
            for g in groups.values()]


def plane_vias(board, RS):
    """One via to its plane per capacitor pad of every island of GND, +3V3, +5V and VBAT that is off its plane and has
    pads on the board (or, with no capacitor, per island); converter islands (POWER_PARTS) also at their IC's, diode's
    and inductor's pads and with the larger vias first."""
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    world = world_of(board, RS)
    for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):
        world.fills[layer] = []
    made, lost = [], []
    for net, (plane, layer) in SUPPLY_PLANES.items():
        zone = zone_called(board, plane)
        world.plane_fill = pcbnew.SHAPE_POLY_SET(zone.GetFilledPolysList(layer))
        for zones, pads in islands(board, net):
            pads = [p for p in pads if outline.Contains(p.GetPosition()) and not p.HasHole()]
            if plane in zones or not pads:
                continue
            refs = {p.GetParentFootprint().GetReference() for p in pads}
            power = bool(refs & set(POWER_PARTS))
            RS.VIA_SIZES = POWER_VIAS if power else (SMALL_VIA,)
            caps = [p for p in pads if p.GetParentFootprint().GetReference().startswith("C")]
            extra = [p for p in pads if power and p.GetParentFootprint().GetReference() in POWER_PARTS]
            wanted = sorted(caps, key=name_of) + sorted(extra, key=name_of)
            rest = sorted((p for p in pads if p not in wanted), key=name_of)
            done = 0
            for pad in wanted + rest:
                if pad in rest and done:
                    break
                probe = RS.probe_for(board, pad.GetNet())
                spot = RS.via_spot(world, pad, probe)
                if spot is None:
                    continue
                d, where, diameter, drill, side, width = spot
                via = RP.make_via(board, where, pad.GetNetCode(), (mm(diameter), mm(drill)))
                stub = RP.make_track(board, pad.GetPosition(), where, mm(width), side, pad.GetNetCode())
                world.tracks += [via, stub]
                done += 1
                made.append(f"{net:5} {name_of(pad):9} via {mm(diameter)} / {mm(drill)} at {D(where)}, stub {d:.2f} mm")
            if not done:
                lost.append(f"{net} {'+'.join(map(name_of, pads))}")
    return made, lost


def world_of(board, RS):
    """route_simple's World without the teardrops' fills: a teardrop is a zone that fills round other nets' copper with
    its clearance, as the next refill does, so it blocks nothing."""
    for z in board.Zones():
        if z.IsTeardropArea():
            z.UnFill()
    return RS.World(board)


def name_of(pad):
    return f"{pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}"


def supplies(board):
    import route_simple as RS
    grow_vm(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    world = world_of(board, RS)
    made = lay_tracks(board, world, RS, SUPPLY_TRACKS) + st_pin_stub(board, world, RS)
    print("tracks:\n  " + "\n  ".join(made))
    vias, lost = plane_vias(board, RS)
    print(f"plane vias ({len(vias)}):\n  " + "\n  ".join(vias))
    if lost:
        print("no via spot for: " + "; ".join(lost))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    for net in SUPPLY_PLANES:
        left = [(sorted(z), [name_of(p) for p in pads]) for z, pads in islands(board, net)
                if SUPPLY_PLANES[net][0] not in z and pads]
        print(f"{net}: {len(left)} island(s) off {SUPPLY_PLANES[net][0]} left: {left}")


# The supply pads --supplies cannot reach with a via: (pad, a pad of the copper it joins, widths tried, vias tried, why).
ROUTES = (
    ("R104.1", "Q101.5", (0.3, 0.2), POWER_VIAS, "VBAT to the battery divider's top (R104, VBAT_SENSE: microamps)"),
    ("R601.1", "L201.2", (0.3, 0.2), (SMALL_VIA,), "+5V to the encoders' 0 ohm supply selector (R601, D-016)"),
    ("C102.2", "Q101.1", (0.3, 0.2), POWER_VIAS, "PP_S to the gate capacitor C102"),
    ("R609.2", "F601.2", (0.3, 0.2, 0.15), (SMALL_VIA,), "ENC_VCC: the right encoders' supply to the left's (F601)"),
)
ROUTE_MARGINS = (6.0, 14.0)


def pad_named(board, name):
    ref, number = name.split(".")
    found = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number]
    if len(found) != 1:
        sys.exit(f"--routes: {len(found)} pads called {name}")
    return found[0]


def routes(board):
    """Each of ROUTES on F.Cu / B.Cu by maze.py (45 degree bends, no jogs, every segment and via checked exactly; L2 and
    L3 are planes the vias carve), from its pad to the nearest copper of the island holding the second pad."""
    import board as BD
    import maze as M
    import route_simple as RS
    BD.pcbnew = pcbnew
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    made, left = [], []
    for start_name, main_name, widths, vias, what in ROUTES:
        world = world_of(board, RS)
        islands = RS.Islands(board)
        router = M.Router(board, world, islands)
        start, main = pad_named(board, start_name), pad_named(board, main_name)
        if islands.find(RS.uid(start)) == islands.find(RS.uid(main)):
            left.append(f"{what}: joined already")
            continue
        here = RS.Terminal(start, start.GetPosition())
        terms = sorted((t for t in RS.terminals(board)[start.GetNetCode()]
                        if islands.find(RS.uid(t.item)) == islands.find(RS.uid(main))),
                       key=lambda t: (t.at - start.GetPosition()).EuclideanNorm())[:12]
        M.VIA_SIZES = vias
        result, why = None, "no copper of the net"
        for width in widths:
            for t in terms:
                result, why = router.route(here, t, MM(width), allow_vias=True, via_cost=3.0, layers=(0, 1),
                                           margins=ROUTE_MARGINS)
                if result:
                    length = sum(mm(x.GetLength()) for x in result[0])
                    made.append(f"{what}: to {t.name()}, {width} mm, {length:.1f} mm, {len(result[1])} via(s)")
                    break
            if result:
                break
        if not result:
            left.append(f"{what}: not routed ({why})")
    print("routed:\n  " + "\n  ".join(made) if made else "routed: none")
    if left:
        print("left:\n  " + "\n  ".join(left))
    if not made:
        sys.exit("--routes: nothing routed; nothing written")


STEPS = {"spacing": spacing, "supplies": supplies, "routes": routes}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for step in STEPS:
        parser.add_argument(f"--{step}", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET)
    args = parser.parse_args()
    chosen = [s for s in STEPS if getattr(args, s)]
    if len(chosen) != 1:
        parser.error("give one step")
    board = pcbnew.LoadBoard(str(args.board))
    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    orphan_teardrops(board)
    STEPS[chosen[0]](board)
    RM.save(board, args.board, nets)


if __name__ == "__main__":
    main()
