#!/usr/bin/env python3
"""Seed the r2 board from the first board: outline, drawings, rule areas, holes and the owner's anchors (D-066).

    python3 scripts/pcb/r2_seed.py --apply

The r2 board (hardware/e-inverted-pendulum-r2/) is started afresh with the hardware-design plugin: its footprints come
from the schematic (pcb-placement sync.py), and every part that is not an anchor is placed by the plugin's optimizer
(place.py). The owner chose to keep the first board's anchors (2026-11-29), so this copies from
hardware/e-inverted-pendulum/:
  - the outline (Edge.Cuts) and the mechanical drawings (User.Drawings, User.Comments);
  - the board's rule areas (antenna tab, NFC coil and pour gap, battery back, bracket strip and base contact, MB1355's L2
    cut-out and pad keep-outs). BUCK_SW_QUIET is left out: it belongs to where the buck sat on the first board;
  - the mechanical holes (MB*, MC*, MH*: footprints the schematic does not place), locked where they are;
  - the anchors, at the same position, rotation and side, locked: the connectors and the switch, the MCU and the IMU,
    the RGB LED rings, and the three vendor copies' parts (ST's MB1355 RF corner with the MCU decoupling that D-038 put
    inside its group, at ST's lands and the nearest spots to their pins; ST's MB1163 NFC corner; TI's BOOST-DRV8711
    stage).
No copper is copied: the vendor copies' copper and the routing come in later phases.
Then it adds placement keep-outs (rule areas that forbid footprints only, which place.py reads) where parts must not
go: the bracket strip between its holes (D-026) and ST's RF strip and antenna tab (D-037). The plugin reads a keep-out
as one outline with no holes, and counts any footprint in one, locked or not, so each keep-out is that area less the
anchors' courtyards (0.3 mm round), cut into pieces without holes. One shot: a no-op once the outline is on the board.
Nothing but the anchors and holes is locked (D-045: locking is the owner's; these are the owner's chosen anchors).
"""

import argparse
import pathlib
import subprocess
import sys

import pcbnew
from shapely.geometry import Polygon, box as rect
from shapely.ops import split, unary_union
from shapely.geometry import LineString

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import board as B  # noqa: E402
import gnd_vias as G  # noqa: E402
import placement  # noqa: E402

B.pcbnew = pcbnew
mm = pcbnew.FromMM
SOURCE = B.KICAD / "e-inverted-pendulum.kicad_pcb"
TARGET = B.ROOT / "hardware" / "e-inverted-pendulum-r2" / "e-inverted-pendulum-r2.kicad_pcb"
PROJECT = TARGET.with_suffix(".kicad_pro")
DRAWING_LAYERS = ("Edge.Cuts", "User.Drawings", "User.Comments")
SKIP_RULE_AREAS = {"BUCK_SW_QUIET"}
HOLES = ("MB", "MC", "MH")
ANCHORS = (
    ["J101", "J601", "J602", "J801", "J301", "SW101", "U301", "U701"]
    + [f"D{n}" for n in range(802, 814)]
    + ["AE401", "C309", "C314", "C315", "C316", "C318", "C401", "C402", "FL401", "L301", "L302", "L401", "R401", "Y301",
       "Y302"]
    + ["C301", "C302", "C303", "C304", "C305", "C306", "C307", "C308", "C310", "C311", "C312", "C313", "C317", "FB301"]
    + ["AE801", "C803", "C804", "C818", "C819", "C820", "C821", "C822", "C823", "FB801", "R804", "R805", "R806", "R810",
       "U803"]
    + ["U501", "Q501", "Q502", "Q503", "Q504", "R509", "R512", "NT501", "NT502", "NT503", "NT504"]
    + [f"C{n}" for n in range(507, 515)]
)
COURT_GAP = 0.3
KEEPOUT_PREFIX = "PLACE_KEEPOUT"
KEEP = []


def mech_box(x0, x1, z0, z1):
    return rect(min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1))


def placement_areas():
    """(name, shapely polygon in mechanical mm) where no part may go: the bracket strip between its holes, ST's RF strip
    and the antenna tab."""
    strip = mech_box(-placement.WIDTH / 2, placement.WIDTH / 2, placement.BOTTOM_Z, placement.STRIP_TOP_Z)
    tab = next(a for a in placement.RULE_AREAS if a["name"] == "ANTENNA_TAB")
    rf = unary_union([mech_box(*G.strip_rectangle()), Polygon(tab["polygon"])])
    return [("STRIP", strip), ("RF", rf)]


def court_mech(fp):
    fp.BuildCourtyardCaches()
    court = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    polys = []
    for i in range(court.OutlineCount()):
        line = court.Outline(i)
        pts = [(pcbnew.ToMM(line.CPoint(k).x) - B.ORIGIN[0], B.ORIGIN[1] - pcbnew.ToMM(line.CPoint(k).y))
               for k in range(line.PointCount())]
        if len(pts) >= 3:
            polys.append(Polygon(pts).buffer(COURT_GAP))
    return unary_union(polys) if polys else None


def without_holes(poly):
    """Cut a polygon along a vertical line through each hole until no piece has a hole."""
    pieces, done = [poly], []
    while pieces:
        piece = pieces.pop()
        if piece.is_empty or piece.area < 1.0:
            continue
        if not piece.interiors:
            done.append(piece)
            continue
        hx = piece.interiors[0].centroid.x
        _, z0, _, z1 = piece.bounds
        for part in split(piece, LineString([(hx, z0 - 1), (hx, z1 + 1)])).geoms:
            pieces.append(part)
    return done


def add_keepout(board, name, poly):
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(name)
    zone.SetLayerSet(pcbnew.LSET.AllCuMask())
    zone.SetDoNotAllowFootprints(True)
    zone.SetDoNotAllowTracks(False)
    zone.SetDoNotAllowVias(False)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowZoneFills(False)
    outline = zone.Outline()
    outline.NewOutline()
    for x, z in list(poly.exterior.coords)[:-1]:
        outline.Append(B.to_board(round(x, 4), round(z, 4)))
    board.Add(zone)
    KEEP.append(zone)


def stage():
    source = pcbnew.LoadBoard(str(SOURCE))
    board = pcbnew.LoadBoard(str(TARGET))
    if any(s.GetLayer() == pcbnew.Edge_Cuts for s in board.GetDrawings()):
        print("the r2 board has its outline: nothing to do")
        sys.exit(3)
    for shape in source.GetDrawings():
        if source.GetLayerName(shape.GetLayer()) in DRAWING_LAYERS:
            copy = shape.Duplicate()
            board.Add(copy)
            KEEP.append(copy)
    rules = 0
    for zone in source.Zones():
        if zone.GetIsRuleArea() and zone.GetZoneName() not in SKIP_RULE_AREAS:
            copy = pcbnew.ZONE(zone)
            board.Add(copy)
            KEEP.append(copy)
            rules += 1
    holes = 0
    present = {fp.GetReference() for fp in board.GetFootprints()}
    for fp in source.GetFootprints():
        if fp.GetReference().startswith(HOLES) and fp.GetReference() not in present:
            copy = pcbnew.FOOTPRINT(fp)
            copy.SetLocked(True)
            board.Add(copy)
            KEEP.append(copy)
            holes += 1
    theirs = {fp.GetReference(): fp for fp in source.GetFootprints()}
    ours = {fp.GetReference(): fp for fp in board.GetFootprints()}
    missing = [ref for ref in ANCHORS if ref not in theirs or ref not in ours]
    if missing:
        sys.exit(f"anchors missing on a board: {', '.join(missing)}")
    for ref in ANCHORS:
        src, dst = theirs[ref], ours[ref]
        if src.IsFlipped() != dst.IsFlipped():
            dst.Flip(dst.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        dst.SetOrientation(src.GetOrientation())
        dst.SetPosition(src.GetPosition())
        dst.SetLocked(True)
    taken = unary_union([c for c in (court_mech(ours[ref]) for ref in ANCHORS) if c is not None] +
                        [c for c in (court_mech(fp) for fp in board.GetFootprints()
                                     if fp.GetReference().startswith(HOLES)) if c is not None])
    count = 0
    for name, area in placement_areas():
        free = area.difference(taken)
        parts = list(free.geoms) if hasattr(free, "geoms") else [free]
        for k, piece in enumerate(p for part in parts for p in without_holes(part)):
            add_keepout(board, f"{KEEPOUT_PREFIX}_{name}_{k + 1}", piece)
            count += 1
    title = board.GetTitleBlock()
    title.SetTitle("e-inverted-pendulum r2: self-balancing robot chassis PCB")
    title.SetComment(0, "r2: started afresh with the hardware-design plugin (D-066); the first board stays in hardware/e-inverted-pendulum/")
    board.SetTitleBlock(title)
    pcbnew.SaveBoard(str(TARGET), board)
    print(f"r2 seeded: outline and drawings, {rules} rule areas, {holes} holes, {len(ANCHORS)} anchors locked, "
          f"{count} placement keep-outs")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="seed the r2 board (one shot)")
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
