#!/usr/bin/env python3
"""r2's routed copper to the routing gate's geometry: 45-degree corners, no tees, no necks (D-069).

    python3 scripts/pcb/r2_tidy.py --check | --apply

The routing gate (pcb-design-rules, r2's .kicad_dru "quality: 45-degree corners only") wants no corner sharper than
134 degrees. Freerouting draws right-angle corners, and the plugin's route.py import chamfers them by 0.3 mm only where
that clears; the rest stay. Here a corner of two tracks of one net on one layer, meeting end to end with nothing else at
the point (no pad, via or third track), is cut by the largest chamfer in CHAMFERS that fits: both tracks shortened by
it and a diagonal track at the narrower width between the new ends. The diagonal must clear every other net's track,
arc, via and pad, the copies' and the power path's pours (GND fills flow round it) and the edge (pair_gap, below). Only tracks are touched, never a pad or a part, and only the
inside of the corner gains copper. Copper copied from the first board (the copies' and the phases', r2_copper.py: any
item whose net, layer, ends and width match one there) is never changed; a tee with one copied track keeps that
track's end where it is.

A tee (three tracks at a point, or a track ending on another's middle) cannot meet the rule: three angles of 134 degrees
do not fit round a point. It becomes a via (0.45 / 0.2 mm, else 0.25 / 0.15 mm, where it clears as above), with each
track ending inside it 0.1 mm from its centre on its own side, so no two tracks share an end (as D-053 turned a ground
tee into a via; a GND via also ties the junction to L2). Two tracks doubling back on each other lose the shorter. A track
the router necked below 0.1 mm at a small pin is widened to 0.1 mm where that clears. Clearances are r2's rules written
out (pair_gap: pcbnew's scripting gives the classes' only): 0.15 mm, TI's 0.178 mm on the DRV8711's nets, 0.2 mm to the
RF class and to pours. Repeatable: a no-op once nothing
is left that fits. --check counts the corners and tees.
"""

import argparse
import fnmatch
import math
import pathlib
import subprocess
import sys

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_copper  # noqa: E402
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
MIN_ANGLE = 134.0
CHAMFERS = (0.5, 0.4, 0.3, 0.2, 0.15, 0.1, 0.05)
CLEARANCE = 0.15
TI_CLEARANCE = 0.178
RF_CLEARANCE = 0.2
RF_NETS = ("RF1", "RF_50", "RF_MATCH", "RF_ANT")
EDGE = 0.3
LEFT = 0.01
# A tee's via: the classes' second size, then the board's smallest (r2_route.VIAS); the tracks end TEE_INSET inside it.
TEE_VIAS = ((0.45, 0.2), (0.25, 0.15))
TEE_INSET = 0.1
MIN_WIDTH = 0.1
KEEP = []
COPIED = set()


def copied(item, board):
    """Copper copied from the first board (the vendor copies', the phases': r2_copper.py) stays as it is."""
    return r2_copper.key(item, board) in COPIED


def key(p):
    return (p.x, p.y)


def corner_angle(a, o, b):
    """The angle at o between o->a and o->b, in degrees (180 is straight)."""
    ax, ay, bx, by = a.x - o.x, a.y - o.y, b.x - o.x, b.y - o.y
    na, nb = math.hypot(ax, ay), math.hypot(bx, by)
    if not na or not nb:
        return 180.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (ax * bx + ay * by) / (na * nb)))))


def far_end(track, point):
    return track.GetEnd() if key(track.GetStart()) == key(point) else track.GetStart()


def along(o, towards, distance):
    dx, dy = towards.x - o.x, towards.y - o.y
    n = math.hypot(dx, dy)
    return pcbnew.VECTOR2I(int(round(o.x + dx / n * distance)), int(round(o.y + dy / n * distance)))


def corners(board):
    """(point, track a, track b) for each corner sharper than MIN_ANGLE with only the two tracks at the point."""
    ends = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            for p in (t.GetStart(), t.GetEnd()):
                ends.setdefault((t.GetLayer(), key(p)), []).append(t)
    vias = {key(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
    pads = []
    for fp in board.GetFootprints():
        pads.extend(fp.Pads())
    out = []
    for (layer, point), tracks in ends.items():
        if len(tracks) != 2 or point in vias:
            continue
        a, b = tracks
        if a.GetNetCode() != b.GetNetCode() or copied(a, board) or copied(b, board):
            continue
        o = pcbnew.VECTOR2I(*point)
        if corner_angle(far_end(a, o), o, far_end(b, o)) >= MIN_ANGLE:
            continue
        if any(p.IsOnLayer(layer) and p.HitTest(o) for p in pads):
            continue
        out.append((o, a, b))
    return out


def short(name):
    return name.rsplit("/", 1)[-1]


def pair_gap(name, other_name, other_is_area):
    """r2's clearance between a net and another item (the .kicad_pro classes and the .kicad_dru rules, which pcbnew's
    scripting does not evaluate): 0.15 mm; TI's 0.178 mm where either is a DRV8711 net; 0.2 mm to the RF class and to
    pours and rule areas."""
    if other_is_area or short(name) in RF_NETS or short(other_name) in RF_NETS:
        return RF_CLEARANCE
    if fnmatch.fnmatchcase(name, "*/DRV_*") or fnmatch.fnmatchcase(other_name, "*/DRV_*"):
        return TI_CLEARANCE
    return CLEARANCE


# The signal layers: L1, L4 and L3 (In2.Cu, a signal layer outside its pours since D-072). L2 is the solid GND plane.
SIGNAL_LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


class Obstacles:
    def __init__(self, board):
        self.items = []
        for t in board.GetTracks():
            layers = SIGNAL_LAYERS if t.GetClass() == "PCB_VIA" else (t.GetLayer(),)
            for layer in layers:
                self.items.append((t.GetNetCode(), layer, t.GetEffectiveShape(layer), t.GetBoundingBox(), t,
                                   t.GetNetname(), False))
        for fp in board.GetFootprints():
            for p in fp.Pads():
                for layer in SIGNAL_LAYERS:
                    if p.IsOnLayer(layer):
                        self.items.append((p.GetNetCode(), layer, p.GetEffectiveShape(layer), p.GetBoundingBox(), p,
                                           p.GetNetname(), False))
        for z in board.Zones():
            if z.GetIsRuleArea():
                if z.GetDoNotAllowTracks():
                    for layer in SIGNAL_LAYERS:
                        if z.IsOnLayer(layer):
                            self.items.append((-1, layer, z.Outline(), z.GetBoundingBox(), z, "", True))
                continue
            if z.GetNetname().rsplit("/", 1)[-1] == "GND":
                continue
            for layer in SIGNAL_LAYERS:
                if z.IsOnLayer(layer):
                    self.items.append((z.GetNetCode(), layer, z.Outline(), z.GetBoundingBox(), z, z.GetNetname(), True))
        edge = pcbnew.SHAPE_POLY_SET()
        board.GetBoardPolygonOutlines(edge, True)
        edge.Deflate(pcbnew.FromMM(EDGE), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.01))
        self.inside = edge

    def add(self, item, layer):
        self.items.append((item.GetNetCode(), layer, item.GetEffectiveShape(layer), item.GetBoundingBox(), item,
                           item.GetNetname(), False))

    def clear(self, segment, net, layer, skip):
        shape = segment.GetEffectiveShape(layer)
        box = segment.GetBoundingBox()
        box.Inflate(pcbnew.FromMM(RF_CLEARANCE))
        name = segment.GetNetname()
        if not (self.inside.Contains(segment.GetStart()) and self.inside.Contains(segment.GetEnd())):
            return False
        for other_net, other_layer, other, obox, item, other_name, area in self.items:
            if other_layer != layer or any(item is s for s in skip) or (other_net == net and net > 0):
                continue
            if box.Intersects(obox) and other.Collide(shape, pcbnew.FromMM(pair_gap(name, other_name, area))):
                return False
        return True


def at_pad_or_via(board, layer, point, vias):
    if key(point) in vias:
        return True
    return any(p.IsOnLayer(layer) and p.HitTest(point) for fp in board.GetFootprints() for p in fp.Pads())


def reversals(board):
    """Two collinear tracks of one net doubling back from an end where nothing else is: the shorter is dropped and the
    longer ends where the shorter did (the same copper, no spur)."""
    vias = {key(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
    ends = {}
    for tr in board.GetTracks():
        if tr.GetClass() == "PCB_TRACK":
            for p in (tr.GetStart(), tr.GetEnd()):
                ends.setdefault((tr.GetLayer(), key(p)), []).append(tr)
    fixed = 0
    gone = []
    for (layer, point), tracks in ends.items():
        if len(tracks) != 2 or any(any(tr is g for g in gone) for tr in tracks):
            continue
        a, b = tracks
        o = pcbnew.VECTOR2I(*point)
        if a.GetNetCode() != b.GetNetCode() or corner_angle(far_end(a, o), o, far_end(b, o)) > 1.0:
            continue
        if copied(a, board) or copied(b, board):
            continue
        if at_pad_or_via(board, layer, o, vias):
            continue
        longer, shorter = (a, b) if a.GetLength() >= b.GetLength() else (b, a)
        new_end = far_end(shorter, o)
        if key(longer.GetStart()) == key(o):
            longer.SetStart(new_end)
        else:
            longer.SetEnd(new_end)
        board.Remove(shorter)
        gone.append(shorter)
        KEEP.append(shorter)
        fixed += 1
    return fixed


def tees(board):
    """(point, layer, tracks ending there) for each junction with no pad or via: three or more tracks ending at one
    point, or a track ending on another track's middle (that track is split there first)."""
    vias = {key(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
    tracks = [tr for tr in board.GetTracks() if tr.GetClass() == "PCB_TRACK"]
    ends = {}
    for tr in tracks:
        for p in (tr.GetStart(), tr.GetEnd()):
            ends.setdefault((tr.GetLayer(), key(p)), []).append(tr)
    found = []
    for (layer, point), at in ends.items():
        o = pcbnew.VECTOR2I(*point)
        if at_pad_or_via(board, layer, o, vias):
            continue
        if len(at) >= 3:
            found.append((o, layer, at, None))
        elif len(at) == 1:
            trunk = next((tr for tr in tracks if tr is not at[0] and tr.GetLayer() == layer
                          and tr.GetNetCode() == at[0].GetNetCode() and key(tr.GetStart()) != point
                          and key(tr.GetEnd()) != point and tr.HitTest(o, 0)), None)
            if trunk is not None:
                found.append((o, layer, at, trunk))
    return found


def via_fits(board, obstacles, at, size, net):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(at)
    via.SetWidth(pcbnew.FromMM(size[0]))
    via.SetDrill(pcbnew.FromMM(size[1]))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    name = net.GetNetname()
    code = net.GetNetCode()
    if not obstacles.inside.Contains(at):
        return None
    ring = pcbnew.SHAPE_CIRCLE(at, via.GetWidth(pcbnew.F_Cu) // 2)
    for z in board.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowVias() and z.Outline().Collide(ring, 0):
            return None
    for layer in SIGNAL_LAYERS:
        shape = via.GetEffectiveShape(layer)
        for other_net, other_layer, other, obox, item, other_name, area in obstacles.items:
            if area and layer == pcbnew.In2_Cu and item.GetClass() == "ZONE" and not item.GetIsRuleArea():
                continue
            if other_layer == layer and (other_net != code or code <= 0) and \
                    other.Collide(shape, pcbnew.FromMM(pair_gap(name, other_name, area))):
                return None
    for item in board.GetTracks():
        if item.GetClass() == "PCB_VIA":
            reach = (item.GetWidth(pcbnew.F_Cu) + via.GetWidth(pcbnew.F_Cu)) / 2 + pcbnew.FromMM(RF_CLEARANCE)
            if (item.GetPosition() - at).EuclideanNorm() < reach:
                return None
    return via


def tee_to_via(board, obstacles):
    """Each tee becomes a via: the tracks end inside it, each TEE_INSET from its centre on its own side, so no two share
    an end (KiCad's angle rule looks at tracks that share one; 3 x 134 degrees do not fit round a point)."""
    done, left = 0, []
    for o, layer, at, trunk in tees(board):
        inset = pcbnew.FromMM(TEE_INSET)
        fixed = [tr for tr in at if copied(tr, board)]
        if (trunk is not None and copied(trunk, board)) or len(fixed) > 1:
            left.append((pcbnew.ToMM(o.x), pcbnew.ToMM(o.y), short(at[0].GetNetname()) + " (copied copper)"))
            continue
        at = [tr for tr in at if not copied(tr, board)] + fixed
        reach = [tr.GetLength() for tr in at if not copied(tr, board)]
        if trunk is not None:
            reach += [(trunk.GetStart() - o).EuclideanNorm(), (trunk.GetEnd() - o).EuclideanNorm()]
        if min(reach) <= inset * 1.5:
            left.append((pcbnew.ToMM(o.x), pcbnew.ToMM(o.y), short(at[0].GetNetname())))
            continue
        via = next((v for v in (via_fits(board, obstacles, o, size, at[0].GetNet()) for size in TEE_VIAS)
                    if v is not None), None)
        if via is None:
            left.append((pcbnew.ToMM(o.x), pcbnew.ToMM(o.y), short(at[0].GetNetname())))
            continue
        tracks = list(at)
        if trunk is not None:
            tail = pcbnew.PCB_TRACK(board)
            tail.SetStart(o)
            tail.SetEnd(trunk.GetEnd())
            tail.SetWidth(trunk.GetWidth())
            tail.SetLayer(trunk.GetLayer())
            tail.SetNet(trunk.GetNet())
            trunk.SetEnd(o)
            board.Add(tail)
            KEEP.append(tail)
            tracks += [trunk, tail]
        for tr in tracks:
            if any(tr is f for f in fixed):
                continue
            if key(tr.GetStart()) == key(o):
                tr.SetStart(along(o, tr.GetEnd(), inset))
            else:
                tr.SetEnd(along(o, tr.GetStart(), inset))
        via.SetNet(at[0].GetNet())
        board.Add(via)
        KEEP.append(via)
        for lay in SIGNAL_LAYERS:
            obstacles.add(via, lay)
        done += 1
    return done, left


def chamfer_corners(board, obstacles):
    cut, left, sizes = 0, [], {}
    for o, a, b in corners(board):
        ea, eb = far_end(a, o), far_end(b, o)
        la, lb = (math.hypot(e.x - o.x, e.y - o.y) for e in (ea, eb))
        width = min(a.GetWidth(), b.GetWidth())
        done = False
        for c in CHAMFERS:
            d = pcbnew.FromMM(c)
            if d >= min(la, lb) - pcbnew.FromMM(LEFT):
                continue
            pa, pb = along(o, ea, d), along(o, eb, d)
            diagonal = pcbnew.PCB_TRACK(board)
            diagonal.SetStart(pa)
            diagonal.SetEnd(pb)
            diagonal.SetWidth(width)
            diagonal.SetLayer(a.GetLayer())
            diagonal.SetNet(a.GetNet())
            if not obstacles.clear(diagonal, a.GetNetCode(), a.GetLayer(), (a, b)):
                continue
            if abs(corner_angle(ea, pa, pb) - 135.0) > 1.0 or abs(corner_angle(eb, pb, pa) - 135.0) > 1.0:
                continue
            for tr, p in ((a, pa), (b, pb)):
                if key(tr.GetStart()) == key(o):
                    tr.SetStart(p)
                else:
                    tr.SetEnd(p)
            board.Add(diagonal)
            KEEP.append(diagonal)
            layer = a.GetLayer()
            obstacles.add(diagonal, layer)
            sizes[c] = sizes.get(c, 0) + 1
            cut += 1
            done = True
            break
        if not done:
            left.append((pcbnew.ToMM(o.x), pcbnew.ToMM(o.y), a.GetNetname().rsplit("/", 1)[-1]))
    return cut, left, sizes


def widen_necks(board, obstacles):
    """Tracks below the board's minimum width (the router's neck-down at small pins) go to MIN_WIDTH where that clears."""
    widened, left = 0, []
    for tr in board.GetTracks():
        if tr.GetClass() != "PCB_TRACK" or tr.GetWidth() >= pcbnew.FromMM(MIN_WIDTH) or copied(tr, board):
            continue
        was = tr.GetWidth()
        tr.SetWidth(pcbnew.FromMM(MIN_WIDTH))
        if obstacles.clear(tr, tr.GetNetCode(), tr.GetLayer(), (tr,)):
            widened += 1
        else:
            tr.SetWidth(was)
            left.append((pcbnew.ToMM(tr.GetStart().x), pcbnew.ToMM(tr.GetStart().y), tr.GetNetname().rsplit("/", 1)[-1]))
    return widened, left


def stage(apply, path=TARGET):
    board = pcbnew.LoadBoard(str(path))
    first = pcbnew.LoadBoard(str(r2_copper.FIRST))
    KEEP.append(first)
    COPIED.update(r2_copper.copper(first))
    if not apply:
        print(f"{len(corners(board))} corners sharper than {MIN_ANGLE:g} degrees between two tracks; "
              f"{len(tees(board))} tees without a pad or via")
        return
    total = {"reversals": 0, "corners": 0, "tees": 0, "necks": 0}
    sizes, left = {}, {}
    for _ in range(3):
        changed = reversals(board)
        total["reversals"] += changed
        obstacles = Obstacles(board)
        n, left["corners"], s = chamfer_corners(board, obstacles)
        total["corners"] += n
        changed += n
        for c, k in s.items():
            sizes[c] = sizes.get(c, 0) + k
        obstacles = Obstacles(board)
        n, left["tees"] = tee_to_via(board, obstacles)
        total["tees"] += n
        changed += n
        n, left["necks"] = widen_necks(board, Obstacles(board))
        total["necks"] += n
        changed += n
        if not changed:
            break
    print(f"{total['reversals']} reversals merged; {total['corners']} corners cut to two 45-degree bends ("
          + ", ".join(f"{n} at {c} mm" for c, n in sorted(sizes.items(), reverse=True)) + f"); {total['tees']} tees "
          f"turned into vias; {total['necks']} necks widened to {MIN_WIDTH} mm")
    for what, items in left.items():
        for x, y, net in items:
            print(f"  left ({what}): {net} at ({x:.2f}, {y:.2f})")
    if not any(total.values()):
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(path), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="cut the corners")
    parser.add_argument("--check", action="store_true", help="count the corners")
    parser.add_argument("--board", type=pathlib.Path, default=TARGET, help="another board (a scratch copy)")
    parser.add_argument("--pcbnew-stage", choices=("check", "apply"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pcbnew_stage:
        stage(args.pcbnew_stage == "apply", args.board)
        return
    if args.apply == args.check:
        parser.error("give one of --apply, --check")
    project = PROJECT.read_bytes()
    result = subprocess.run([sys.executable, __file__, "--pcbnew-stage", "apply" if args.apply else "check",
                             "--board", str(args.board)])
    PROJECT.write_bytes(project)
    if result.returncode == 3 or args.check:
        return
    if result.returncode:
        sys.exit(result.returncode)
    subprocess.run(["kicad-cli", "pcb", "upgrade", "--force", str(args.board)], check=True, capture_output=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
