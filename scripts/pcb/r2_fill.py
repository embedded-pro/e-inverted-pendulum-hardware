#!/usr/bin/env python3
"""r2's L1 / L4 ground fills and their 5 mm stitching to the L2 plane: gnd_fills.py's work on r2 (D-061, D-069).

    python3 scripts/pcb/r2_fill.py --apply [--board PATH]     PATH: a scratch copy of r2's folder's board

The same fills, settings and rules as the first board (gnd_fills.py): L1_GND and L4_GND over the outline at the lowest
priority, outside the copies' own areas and the keep-outs; 0.3 / 0.6 mm stitching vias on a 5 mm lattice (not in ST's
RF strip, the NFC area or L3's VBAT corridor); one GND via per cut-off piece of TI's GND fills; islands removed. Run it
after the routing (r2_route.py), so the fills flow round the tracks. One shot: a no-op once both fills are on r2.

    python3 scripts/pcb/r2_fill.py --islands [--board PATH]

One GND via in each piece of a ground fill on L1 / L4 that later routing cut off from the L2 plane (D-073): every
ground zone, ours and the copies', with the widest of ISLAND_VIAS that fits (JLCPCB's 0.6 / 0.3, then 0.45 / 0.2, then
the fan-out's 0.25 / 0.15). A piece with no room for a via stays open and is counted. Repeatable: a no-op once no piece
is cut off.

It also takes out the bare slivers: a piece of a ground fill, on any layer, that touches no GND pad, via or track and
has no room for a via. KiCad clips a fill by a same-net zone of higher priority after its minimum-width pass, so a
track laid beside ST's L3 ground leaves copper thinner than the minimum between the two. Each sliver gets a no-fill
rule area of its own shape, grown SLIVER_GROW, on its layer; the area stops at every other zone's outline. The step
lays these areas afresh on every run, so one whose track has gone does not stay.
"""

import argparse
import pathlib
import subprocess
import sys

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gnd_fills as F  # noqa: E402
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
ISLAND_VIAS = ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15))
SLIVER = "no fill: sliver"
SLIVER_GROW = 0.02
KEEP = []


def use(board):
    global TARGET, PROJECT
    TARGET = pathlib.Path(board).resolve()
    PROJECT = TARGET.with_suffix(".kicad_pro")


def stage():
    F.B.BOARD = TARGET
    F.stage()


def bare(board):
    """Pieces of the ground fills, on any copper layer, that touch no GND pad, via or track."""
    gnd = board.FindNet("GND").GetNetCode()
    items = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() == gnd]
    items += [t for t in board.GetTracks() if t.GetNetCode() == gnd]
    boxes = [item.GetBoundingBox() for item in items]
    found = []
    for zone in board.Zones():
        if zone.GetIsRuleArea() or zone.GetNetCode() != gnd:
            continue
        for layer in zone.GetLayerSet().CuStack():
            fill = zone.GetFilledPolysList(layer)
            for i in range(fill.OutlineCount()):
                piece = pcbnew.SHAPE_POLY_SET(fill.Outline(i))
                box = piece.BBox()
                if not any(item.IsOnLayer(layer) and box.Intersects(ibox) and piece.Collide(item.GetEffectiveShape(layer), 0)
                           for item, ibox in zip(items, boxes)):
                    found.append((zone, layer, piece))
    return found


def no_fill(board, own, layer, piece):
    """A rule area that keeps the fills out of this piece's own shape, on its layer only. It stops at the outline of
    every other zone there, so it takes nothing from a vendor's pour."""
    shape = pcbnew.SHAPE_POLY_SET(piece)
    shape.Inflate(F.mm(SLIVER_GROW), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, F.mm(0.005))
    for zone in board.Zones():
        if not zone.GetIsRuleArea() and zone.IsOnLayer(layer) and zone.GetZoneName() != own.GetZoneName():
            shape.BooleanSubtract(zone.Outline())
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(SLIVER)
    zone.SetLayer(layer)
    outline = zone.Outline()
    outline.NewOutline()
    chain = shape.Outline(0)
    for k in range(chain.PointCount()):
        outline.Append(chain.CPoint(k).x, chain.CPoint(k).y)
    for deny in (zone.SetDoNotAllowTracks, zone.SetDoNotAllowVias, zone.SetDoNotAllowPads, zone.SetDoNotAllowFootprints):
        deny(False)
    zone.SetDoNotAllowZoneFills(True)
    board.Add(zone)
    return zone


def marks(board):
    return sorted((z.GetLayer(), *(round(v / 1e4) for v in (z.GetBoundingBox().GetLeft(), z.GetBoundingBox().GetTop(),
                                                           z.GetBoundingBox().GetRight(), z.GetBoundingBox().GetBottom())))
                  for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == SLIVER)


def slivers(board):
    """The no-fill areas laid afresh; a bare piece with room for a via gets the via. Returns (vias, areas, changed)."""
    before = marks(board)
    old = [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == SLIVER]
    KEEP.extend(old)
    for zone in old:
        board.Remove(zone)
    if old:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    world = F.RS.World(board)
    gnd = board.FindNet("GND")
    vias = areas = 0
    for zone, layer, piece in bare(board):
        spot = next((s for s in ((F.via_spot(board, world, gnd, piece, via), via) for via in ISLAND_VIAS) if s[0] is not None),
                    None)
        if spot:
            F.RP.add_via(board, world, gnd, *spot)
            vias += 1
        else:
            no_fill(board, zone, layer, piece)
            areas += 1
    return vias, areas, bool(vias) or marks(board) != before


def islands_stage():
    F.B.BOARD = TARGET
    board = pcbnew.LoadBoard(str(TARGET))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    names = tuple(sorted({z.GetZoneName() for z in board.Zones()
                          if not z.GetIsRuleArea() and z.GetNetname() == "GND"}))
    before = len(F.cut_off(board, names))
    added = F.repair_islands(board, names, ISLAND_VIAS) if before else 0
    if added:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    vias, areas, changed = slivers(board)
    print(f"{before} cut-off ground pieces, none with room for a via" if before and not added
          else "no cut-off ground piece" if not before else f"{before} cut-off ground pieces: {added} vias added")
    print(f"bare ground pieces: {vias} vias added, {areas} no-fill areas" + ("" if changed else " (as before)"))
    if not added and not changed:
        sys.exit(3)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    left = F.cut_off(board, names)
    print(f"left: {len(left)} cut-off" + (" (" + ", ".join(sorted({name for name, _, _ in left})) + ")" if left else "")
          + f", {len(bare(board))} bare")
    pcbnew.SaveBoard(str(TARGET), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="add r2's ground fills and stitching (one shot)")
    parser.add_argument("--islands", action="store_true", help="one GND via per cut-off ground piece; bare slivers taken out (repeatable)")
    parser.add_argument("--pcbnew-stage", choices=("apply", "islands"), help=argparse.SUPPRESS)
    parser.add_argument("--board", type=pathlib.Path, help="a scratch copy of r2's folder's board instead of r2's")
    args = parser.parse_args()
    if args.board:
        use(args.board)
    if args.pcbnew_stage:
        (stage if args.pcbnew_stage == "apply" else islands_stage)()
        return
    if args.apply == args.islands:
        parser.error("give one of --apply, --islands")
    project = PROJECT.read_bytes()
    command = [sys.executable, __file__, "--pcbnew-stage", "apply" if args.apply else "islands"]
    command += ["--board", str(TARGET)] if args.board else []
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
