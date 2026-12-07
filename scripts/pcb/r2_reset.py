#!/usr/bin/env python3
"""Reset r2's copper to the three vendor copies (D-075, D-077): everything else on the copper layers goes.

    python3 scripts/pcb/r2_reset.py --apply

The owner asked for a board with no tracks and no pours but the vendors' (2026-12-07): r2's layout is the owner's. What
stays is what r2_copper.py took from the first board's history for the three literal copies (ST's MB1355 RF corner,
ST's MB1163 NFC corner, TI's BOOST-DRV8711 stage; r2_copper.chosen), less two things of ours that D-069 kept with them:
  - the D-049 ground-via lattice (33 vias in U301's exposed pad, 128 in ST's RF strip: 9f89f20 against a5cfe40);
  - D-060's motor phases and the clamps' ground vias.
What goes: every other track, arc and via (the fan-out, the routing passes, the joins, the stitching), every pour that
is not a copy's (L1_*, L2_GND, L3_*, L4_GND) and the `no fill: sliver` rule areas the ground fills left. Every other
rule area stays. A copy's item that r2 lacks is put back. No footprint is touched.
Since D-077 TI's 12 pours go too (the owner, 2026-12-07: the stage will take its copper from the board's pours); TI's
tracks and vias stay. The pours kept are ST's five (POURS). They are filled again. One shot: a no-op once nothing else
is left.
Since D-078 TI's stage sits elsewhere on r2: the script refuses to run (r2_copper.stage_moved), or it would take the
stage's copper for ours and remove it.
"""

import argparse
import collections
import pathlib
import subprocess
import sys
import tempfile

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_copper as RC  # noqa: E402

TARGET = RC.TARGET
PROJECT = RC.PROJECT
LATTICE = ("9f89f20", "a5cfe40")
POURS = ("MB1355", "MB1163")
SLIVER = "no fill: sliver"
KEEP = []


def stage():
    r2 = pcbnew.LoadBoard(str(TARGET))
    if RC.stage_moved(r2):
        sys.exit(RC.MOVED)
    first = pcbnew.LoadBoard(str(RC.FIRST))
    with tempfile.TemporaryDirectory() as folder:
        picked, _, _ = RC.chosen(r2, first, folder, less=RC.LESS + (LATTICE,), phases=False)
        vendor = {RC.key(item, first, net.GetNetname()): (item, net) for item, net in picked}
    ours = [t for t in r2.GetTracks() if t.GetClass() in RC.COPPER and RC.key(t, r2) not in vendor]
    pours = [z for z in r2.Zones() if not z.GetIsRuleArea() and not z.GetZoneName().startswith(POURS)]
    slivers = [z for z in r2.Zones() if z.GetIsRuleArea() and z.GetZoneName() == SLIVER]
    present = set(RC.copper(r2))
    back = [RC.duplicate(r2, item, net) for k, (item, net) in vendor.items() if k not in present]
    if not ours and not pours and not slivers and not back:
        print("r2 holds only the copies' copper: nothing to do")
        sys.exit(3)
    removed = collections.Counter(t.GetClass()[4:].lower() for t in ours)
    names, areas = sorted(z.GetZoneName() for z in pours), len(slivers)
    for item in ours + pours + slivers:
        r2.Delete(item)
    for copy in back:
        r2.Add(copy)
        KEEP.append(copy)
    pcbnew.ZONE_FILLER(r2).Fill(r2.Zones())
    left = collections.Counter(t.GetClass()[4:].lower() for t in r2.GetTracks())
    stray = sum(1 for t in r2.GetTracks() if RC.key(t, r2) not in vendor)
    zones = [z.GetZoneName() for z in r2.Zones() if not z.GetIsRuleArea()]
    print(f"removed {removed['track']} tracks, {removed['arc']} arcs, {removed['via']} vias, {len(names)} pours "
          f"({', '.join(names)}), {areas} sliver rule areas; put back {len(back)}")
    print(f"left {left['track']} tracks, {left['arc']} arcs, {left['via']} vias, {len(zones)} pours, all the copies' "
          f"({stray} items outside the set)")
    pcbnew.SaveBoard(str(TARGET), r2)
    if stray:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="remove everything but the copies' copper from r2 (one shot)")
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
