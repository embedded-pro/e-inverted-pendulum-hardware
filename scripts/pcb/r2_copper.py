#!/usr/bin/env python3
"""Copy the vendor copies' copper and the first board's fixed copper onto r2 (D-069).

    python3 scripts/pcb/r2_copper.py --apply

r2's anchors sit where the first board's do (r2_seed.py, D-066), so the copper of the three literal copies (ST's
MB1355 RF corner, ST's MB1163 NFC corner, TI's BOOST-DRV8711 stage, D-037 / D-039 / D-040) fits r2 as it is. The
copper is taken from the first board's history by provenance (ripup.py's keys: net, layer, ends, width; a via's
position, size and drill):
  - tracks and vias on the first board at b1e9a81 (the copies after pass 2 restored their open ends from the
    references, D-055), less routing pass 1 (86255bf vs 90d12ca, D-054), less the MCU fan-out of D-048 (34fd75e vs
    0342ff0, ours and placement-bound: Freerouting escapes the MCU on r2) and less the clamp copper D-060 took up
    (21076ec vs 7859536). The D-049 GND lattice (U301's pad, ST's RF strip) is part of what stays;
  - the motor phases and the clamps' GND vias of D-060 (7859536 vs 21076ec): the clamps and J601 / J602 sit at the same
    spots on r2;
  - the zones of the copies (BOOST-DRV8711 *, MB1355 *, MB1163 *) and the solid L2 GND plane (L2_GND), from the frozen
    first board. Its own power pours (L1_*, L3_*) and L1 / L4 fills are placement-bound: r2 gets its own.
Only items still on the frozen first board are taken (a later fix there wins). An item is kept where it belongs to a
copy or the phases: on a net with a pad on a copied part, and inside a copied part's courtyard (2 mm round) or one of
the copies' zones other than TI's two large GND fills (they reach over our own parts; only their GND vias, TI's
stitching restored by pass 2, are taken from there); or on a phase net. The copies'
own clearances are the first board's, already checked (RF1 to pin 30 keeps ST's 0.104 mm rule); r2's own parts that
now sit on the copied copper are listed: r2_place.py moves them off it. Nets are matched by name. Zones are filled. One
shot: a no-op once r2 has tracks.
Since D-078 TI's stage sits elsewhere on r2. The keys are the first board's coordinates, so the script refuses to run
while STAGE_ANCHOR is not at the first board's spot (stage_moved).
"""

import argparse
import pathlib
import subprocess
import sys
import tempfile

import pcbnew
from shapely.geometry import Point, Polygon, box as rect
from shapely.ops import unary_union
from shapely.prepared import prep

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import r2_seed  # noqa: E402

B.pcbnew = pcbnew
TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
FIRST = B.KICAD / "e-inverted-pendulum.kicad_pcb"
KEEP_AT = "b1e9a81"
LESS = (("86255bf", "90d12ca"), ("34fd75e", "0342ff0"), ("21076ec", "7859536"))
PHASES = ("7859536", "21076ec")
ZONE_PREFIXES = ("BOOST-DRV8711", "MB1355", "MB1163")
PLANES = ("L2_GND",)
WIDE_FILLS = ("BOOST-DRV8711 F.Cu GND 0", "BOOST-DRV8711 B.Cu GND 1")
PHASE_NETS = ("MOT_L_P", "MOT_L_N", "MOT_R_P", "MOT_R_N")
# The parts of the three copies (r2_seed.ANCHORS less the connectors, switch, IMU and LED rings, which are ours).
OURS = {"J101", "J601", "J602", "J801", "J301", "SW101", "U701"} | {f"D{n}" for n in range(802, 814)}
VENDOR = set(r2_seed.ANCHORS) - OURS
ANCHOR_MARGIN = 2.0
CLEARANCE = 0.15
STAGE_ANCHOR = "U501"
MOVED = "TI's stage is not at the first board's spot (D-078): its copper's keys do not match, nothing is done"
KEEP = []


COPPER = ("PCB_TRACK", "PCB_ARC", "PCB_VIA")


def key(item, board, net=None):
    net = net or item.GetNetname()
    if item.GetClass() == "PCB_VIA":
        p = item.GetPosition()
        return ("via", net, p.x, p.y, item.GetWidth(pcbnew.F_Cu), item.GetDrillValue())
    ends = sorted([(item.GetStart().x, item.GetStart().y), (item.GetEnd().x, item.GetEnd().y)])
    if item.GetClass() == "PCB_ARC":
        mid = item.GetMid()
        return ("arc", net, board.GetLayerName(item.GetLayer()), *ends[0], *ends[1], mid.x, mid.y, item.GetWidth())
    return ("track", net, board.GetLayerName(item.GetLayer()), *ends[0], *ends[1], item.GetWidth())


def board_at(revision, folder):
    relative = FIRST.relative_to(B.ROOT).as_posix()
    text = subprocess.run(["git", "show", f"{revision}:{relative}"], cwd=B.ROOT, check=True, capture_output=True).stdout
    path = pathlib.Path(folder) / f"{revision}.kicad_pcb"
    path.write_bytes(text)
    board = pcbnew.LoadBoard(str(path))
    KEEP.append(board)
    return board


def copper(board):
    return {key(t, board): t for t in board.GetTracks() if t.GetClass() in COPPER}


def short(name):
    return name.rsplit("/", 1)[-1]


def mm_xy(v):
    return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)


def poly(outline):
    pts = [mm_xy(outline.CPoint(k)) for k in range(outline.PointCount())]
    return Polygon(pts) if len(pts) >= 3 else None


def region(first, r2):
    """Where the copies' copper belongs: their zones and their parts' courtyards, 2 mm round."""
    shapes = []
    for zone in first.Zones():
        if (not zone.GetIsRuleArea() and zone.GetZoneName().startswith(ZONE_PREFIXES)
                and zone.GetZoneName() not in WIDE_FILLS):
            shapes.append(poly(zone.Outline().Outline(0)))
    for fp in r2.GetFootprints():
        if fp.GetReference() in VENDOR:
            b = fp.GetBoundingBox(False, False)
            shapes.append(rect(pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()),
                               pcbnew.ToMM(b.GetBottom())).buffer(ANCHOR_MARGIN))
    return prep(unary_union([s for s in shapes if s is not None]))


def fills(first):
    return prep(unary_union([poly(z.Outline().Outline(0)) for z in first.Zones()
                             if not z.GetIsRuleArea() and z.GetZoneName() in WIDE_FILLS]))


def inside(item, area):
    if item.GetClass() == "PCB_VIA":
        return area.contains(Point(mm_xy(item.GetPosition())))
    return area.contains(Point(mm_xy(item.GetStart()))) and area.contains(Point(mm_xy(item.GetEnd())))


def ti_nets(first, r2):
    """The nets of TI's copy: those with a pad on one of its parts (the copied parts inside TI's drive box). Our own
    tracks in TI's wide GND fills (the first board's encoder lines) are on nets that touch only ST's MCU and our parts."""
    box = next(z for z in first.Zones() if z.GetZoneName() == WIDE_FILLS[0]).Outline()
    return {pad.GetNetname() for fp in r2.GetFootprints() if fp.GetReference() in VENDOR and box.Contains(fp.GetPosition())
            for pad in fp.Pads() if pad.GetNetname()}


def clash(r2, item, nets):
    """An r2 part of ours (not a copy's) with a pad of another net that the copied item would touch or come within the
    clearance of."""
    net = item.GetNetCode()
    shape = item.GetEffectiveShape(item.GetLayer() if item.GetClass() == "PCB_TRACK" else pcbnew.F_Cu)
    for fp in r2.GetFootprints():
        if fp.GetReference() in VENDOR or fp.IsLocked():
            continue
        for pad in fp.Pads():
            if pad.GetNetCode() == net and net > 0:
                continue
            layers = [pcbnew.F_Cu, pcbnew.B_Cu] if item.GetClass() == "PCB_VIA" else [item.GetLayer()]
            for layer in layers:
                if not pad.IsOnLayer(layer):
                    continue
                if pad.GetEffectiveShape(layer).Collide(shape, pcbnew.FromMM(CLEARANCE)):
                    return f"{fp.GetReference()}.{pad.GetNumber()} ({short(pad.GetNetname()) or 'no net'})"
    return None


def chosen(r2, first, folder, less=LESS, phases=True):
    """The first board's tracks, arcs and vias that belong on r2, each with its net on r2: the copies' own (less the
    steps in `less`) and, with `phases`, D-060's. Also the count left behind and the nets r2 lacks."""
    nets = {short(str(name)): r2.FindNet(str(name)) for name in r2.GetNetsByName().keys()}
    nets.update({str(name): r2.FindNet(str(name)) for name in r2.GetNetsByName().keys()})
    area = region(first, r2)
    gnd_fill = fills(first)
    frozen = set(copper(first))
    vendor_nets = {pad.GetNetname() for fp in r2.GetFootprints() if fp.GetReference() in VENDOR for pad in fp.Pads()}
    drive_nets = ti_nets(first, r2)
    source = board_at(KEEP_AT, folder)
    wanted = {k: v for k, v in copper(source).items() if k in frozen}
    for after, before in less:
        drop = set(copper(board_at(after, folder))) - set(copper(board_at(before, folder)))
        wanted = {k: v for k, v in wanted.items() if k not in drop}
    candidates = [(item, False) for item in wanted.values()]
    if phases:
        phase_board, prior = board_at(PHASES[0], folder), board_at(PHASES[1], folder)
        earlier = set(copper(prior))
        candidates += [(item, True) for k, item in copper(phase_board).items() if k not in earlier and k in frozen]
    picked, outside, missing = [], 0, set()
    for item, is_phase in candidates:
        name = item.GetNetname()
        net = nets.get(name) or nets.get(short(name))
        if net is None:
            missing.add(short(name))
            continue
        stitching = item.GetClass() == "PCB_VIA" and short(name) == "GND" and inside(item, gnd_fill)
        drive = net.GetNetname() in drive_nets and short(name) != "GND" and inside(item, gnd_fill)
        if not (is_phase and short(name) in PHASE_NETS) and not stitching and not drive and (
                net.GetNetname() not in vendor_nets or not inside(item, area)):
            outside += 1
            continue
        picked.append((item, net))
    return picked, outside, missing


def duplicate(r2, item, net):
    """A copy of a first-board track, arc or via for r2, on r2's net; not added yet."""
    if item.GetClass() == "PCB_VIA":
        copy = pcbnew.PCB_VIA(r2)
        copy.SetPosition(item.GetPosition())
        copy.SetViaType(item.GetViaType())
        copy.SetWidth(item.GetWidth(pcbnew.F_Cu))
        copy.SetDrill(item.GetDrillValue())
        copy.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    else:
        copy = pcbnew.PCB_ARC(r2) if item.GetClass() == "PCB_ARC" else pcbnew.PCB_TRACK(r2)
        copy.SetStart(item.GetStart())
        if item.GetClass() == "PCB_ARC":
            copy.SetMid(item.GetMid())
        copy.SetEnd(item.GetEnd())
        copy.SetWidth(item.GetWidth())
        copy.SetLayer(item.GetLayer())
    copy.SetNet(net)
    return copy


def stage_moved(board):
    """True when TI's stage is off the first board's spot (D-078): provenance by coordinates then takes it for ours."""
    spot, home = board.FindFootprintByReference(STAGE_ANCHOR).GetPosition(), B.to_board(*B.placement.DRIVE_TARGET)
    return abs(spot.x - home.x) > 1 or abs(spot.y - home.y) > 1


def stage():
    r2 = pcbnew.LoadBoard(str(TARGET))
    if stage_moved(r2):
        sys.exit(MOVED)
    present = set(copper(r2))
    zone_names = {z.GetZoneName() for z in r2.Zones()}
    nets = {short(str(name)): r2.FindNet(str(name)) for name in r2.GetNetsByName().keys()}
    nets.update({str(name): r2.FindNet(str(name)) for name in r2.GetNetsByName().keys()})
    first = pcbnew.LoadBoard(str(FIRST))
    with tempfile.TemporaryDirectory() as folder:
        picked, outside, missing = chosen(r2, first, folder)
        added, blocking = [], {}
        for item, net in picked:
            if key(item, first) in present:
                continue
            copy = duplicate(r2, item, net)
            why = clash(r2, copy, nets)
            if why:
                blocking.setdefault(why.split(".")[0], set()).add(short(item.GetNetname()))
            r2.Add(copy)
            KEEP.append(copy)
            added.append(copy)
    zones = 0
    for zone in first.Zones():
        name = zone.GetZoneName()
        if zone.GetIsRuleArea() or not (name.startswith(ZONE_PREFIXES) or name in PLANES) or name in zone_names:
            continue
        copy = pcbnew.ZONE(zone)
        net = nets.get(zone.GetNetname()) or nets.get(short(zone.GetNetname()))
        if net is None:
            missing.add(short(zone.GetNetname()))
            continue
        r2.Add(copy)
        copy.SetNet(net)
        KEEP.append(copy)
        zones += 1
    if not added and not zones:
        print("r2 has all the copies' copper: nothing to do")
        sys.exit(3)
    pcbnew.ZONE_FILLER(r2).Fill(r2.Zones())
    tracks = sum(1 for c in added if c.GetClass() == "PCB_TRACK")
    arcs = sum(1 for c in added if c.GetClass() == "PCB_ARC")
    print(f"copied {tracks} tracks, {arcs} arcs, {len(added) - tracks - arcs} vias, {zones} zones; {outside} items "
          f"outside the copies and the phases left behind; {len(blocking)} of r2's own parts sit on the copied copper "
          f"(r2_place.py moves them)")
    for item in added:
        if len(added) <= 40:
            at = mm_xy(item.GetPosition() if item.GetClass() == "PCB_VIA" else item.GetStart())
            print(f"  + {item.GetClass()[4:].lower():5} {short(item.GetNetname()):12} ({at[0]:.2f}, {at[1]:.2f})")
    for ref, on in sorted(blocking.items()):
        print(f"  {ref}: on {', '.join(sorted(on))}")
    if missing:
        print("  nets not on r2:", ", ".join(sorted(missing)))
    pcbnew.SaveBoard(str(TARGET), r2)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="copy the copies' copper onto r2 (one shot)")
    parser.add_argument("--pcbnew-stage", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pcbnew_stage:
        stage()
        return
    if not args.apply:
        parser.error("nothing to do without --apply")
    project = PROJECT.read_bytes()
    result = subprocess.run([sys.executable, __file__, "--pcbnew-stage"])
    PROJECT.write_bytes(project)
    if result.returncode == 3:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(TARGET)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
