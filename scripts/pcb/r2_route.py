#!/usr/bin/env python3
"""Route r2's remaining nets with Freerouting, through the hardware-design plugin's pcb-routing skill (D-069).

    python3 scripts/pcb/r2_route.py --apply [--passes 20] [--keep DIR]

The plugin's route.py writes the board as a Specctra DSN from the .kicad_pcb text (pours as planes, rule areas as
keepouts, existing copper as fixed wiring), runs Freerouting 2.5.0 headless (GPL-3.0, a separate program; Java 25) and
imports the session's new tracks and vias. The router knows clearances, widths and vias, not intent, so the nets whose
copper is already deliberate stay out (pcb-routing §2): the classes PWR_4.2A (the power path: pours), PWR_2A (the motor
phases and sense nodes), SENSE (the Kelvin pairs), RF_50 and CLK (ST's copy), and the switch nodes and coil nets that
r2_power.py and the copies route (BUCK_SW, SMPS_LX, SMPS_MID, NFC_AC0, NFC_AC1). GND is routed: the L2 plane takes its
pads by vias.

route.py does not take back-side footprints yet; r2 has four, TI's net ties NT501-NT504 on B.Cu (D-040). The DSN is
written from a scratch copy without them, their pads' area a B.Cu keepout (no tracks, no vias); their nets are
skipped and their copper is copied (r2_copper.py). The session is then imported onto r2 itself. The zones are not
refilled here (r2_fill.py / pcb_rules apply do that after).
"""

import argparse
import fnmatch
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2_seed  # noqa: E402

TARGET = r2_seed.TARGET
PROJECT = TARGET.with_suffix(".kicad_pro")
HW = pathlib.Path("/home/user/gabrielfrasantos/hardware-design-skills/plugins/hardware-design/skills")
ROUTE = "pcb-routing/scripts/route.py"
JAVA = "/usr/lib/jvm/java-25-openjdk-amd64/bin/java"
SKIP_CLASSES = {"PWR_4.2A", "PWR_2A", "SENSE", "RF_50", "CLK"}
SKIP_NETS = ("BUCK_SW", "SMPS_LX", "SMPS_MID", "NFC_AC0", "NFC_AC1")
BACK = ("NT501", "NT502", "NT503", "NT504")
KEEPOUT_MARGIN = 0.2


def plugin_dir():
    import os
    return pathlib.Path(os.environ.get("HW", HW))


def skip_regex():
    """The nets to leave to their own copper, as a regular expression on the short net name."""
    pro = json.loads(PROJECT.read_text())["net_settings"]
    patterns = pro.get("netclass_patterns", [])
    names = set(SKIP_NETS)
    for p in patterns:
        if p["netclass"] in SKIP_CLASSES and not any(c in p["pattern"] for c in "*?["):
            names.add(p["pattern"].rsplit("/", 1)[-1])
    return r"(^|/)(" + "|".join(sorted(re.escape(n) for n in names)) + r")$"


def scratch_copy(path):
    """r2 without the back-side net ties; each one's pads become a B.Cu keepout."""
    import pcbnew
    board = pcbnew.LoadBoard(str(TARGET))
    keep = []
    for ref in BACK:
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            continue
        box = pcbnew.BOX2I()
        for pad in fp.Pads():
            box.Merge(pad.GetBoundingBox())
        box.Inflate(pcbnew.FromMM(KEEPOUT_MARGIN))
        zone = pcbnew.ZONE(board)
        zone.SetIsRuleArea(True)
        zone.SetZoneName(f"{ref} pads (r2_route.py)")
        layers = pcbnew.LSET()
        layers.AddLayer(pcbnew.B_Cu)
        zone.SetLayerSet(layers)
        outline = zone.Outline()
        outline.NewOutline()
        for x, y in ((box.GetLeft(), box.GetTop()), (box.GetRight(), box.GetTop()), (box.GetRight(), box.GetBottom()),
                     (box.GetLeft(), box.GetBottom())):
            outline.Append(x, y)
        zone.SetDoNotAllowTracks(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowZoneFills(False)
        zone.SetDoNotAllowPads(False)
        zone.SetDoNotAllowFootprints(False)
        board.Add(zone)
        keep.append(zone)
        board.Remove(fp)
        keep.append(fp)
    pcbnew.SaveBoard(str(path), board)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="route the remaining nets")
    parser.add_argument("--passes", type=int, default=20)
    parser.add_argument("--keep", type=pathlib.Path, help="keep the DSN, session and log here")
    parser.add_argument("--scratch-stage", type=pathlib.Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.scratch_stage:
        scratch_copy(args.scratch_stage)
        return
    if not args.apply:
        parser.error("nothing to do without --apply")
    route = plugin_dir() / ROUTE
    project = PROJECT.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        scratch = work / "e-inverted-pendulum-r2.kicad_pcb"
        shutil.copy(PROJECT, scratch.with_suffix(".kicad_pro"))
        for extra in TARGET.parent.glob("*.kicad_dru"):
            shutil.copy(extra, work / extra.name)
        subprocess.run([sys.executable, __file__, "--scratch-stage", str(scratch)], check=True)
        keep = args.keep or work / "route-work"
        keep.mkdir(parents=True, exist_ok=True)
        regex = skip_regex()
        print("skipped nets:", regex)
        result = subprocess.run([sys.executable, str(route), "run", str(scratch), "--skip-nets", regex,
                                 "--passes", str(args.passes), "--java", JAVA, "--keep", str(keep)])
        PROJECT.write_bytes(project)
        sessions = sorted(keep.glob("*.ses"))
        if not sessions:
            sys.exit(f"no session from Freerouting (exit {result.returncode}); see {keep}")
        subprocess.run([sys.executable, str(route), "import", str(TARGET), str(sessions[-1])], check=True)
    PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
