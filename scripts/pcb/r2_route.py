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

The DSN is written from a scratch copy that guards what the router must not touch (scratch_copy: the inner planes,
the copied and power pours, the antenna tab) and works round three limits of route.py: no back-side footprints (TI's
net ties NT501-NT504 on B.Cu, D-040, become keepouts; their copper is copied, r2_copper.py), Edge.Cuts arcs that do
not close, and glob net-class patterns (written out as assignments, scratch_project). The session is then imported onto
r2 itself and the zones refilled.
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
FREEROUTING = "2.5.0"
SKIP_CLASSES = {"PWR_4.2A", "PWR_2A", "SENSE", "RF_50", "CLK"}
SKIP_NETS = ("BUCK_SW", "SMPS_LX", "SMPS_MID", "NFC_AC0", "NFC_AC1")
BACK = ("NT501", "NT502", "NT503", "NT504")
KEEPOUT_MARGIN = 0.2
ST_STRIP_BACK = "MB1355 B.Cu GND"
INNER = ("In1.Cu", "In2.Cu")
TI_CLEARANCE_NETS = "*/DRV_*"
TI_CLEARANCE = 0.178
# The router's vias, largest first: the classes' 0.6 / 0.3 mm; 0.45 / 0.2 mm (the first board's maze router's second
# size, ST's hole tier, D-037); 0.25 / 0.15 mm, the board's smallest (D-048, the owner: the smallest via from the MCU's
# pins; r2 already carries 0.15 mm holes in U301's pad and ST's strip, D-049).
VIAS = ((0.6, 0.3), (0.45, 0.2), (0.25, 0.15))


def plugin_dir():
    import os
    return pathlib.Path(os.environ.get("HW", HW))


def board_nets():
    """r2's full net names, from the .kicad_pcb text."""
    return set(re.findall(r'\(net (?:\d+ )?"([^"]*)"\)', TARGET.read_text())) - {""}


def skip_regex():
    """The nets to leave to their own copper, as a regular expression on the net name: the net-class patterns of the
    skipped classes matched against r2's nets (fnmatch, as KiCad does), and SKIP_NETS by their short name."""
    pro = json.loads(PROJECT.read_text())["net_settings"]
    patterns = [p["pattern"] for p in pro.get("netclass_patterns", []) if p["netclass"] in SKIP_CLASSES]
    names = set(SKIP_NETS)
    for net in board_nets():
        if any(fnmatch.fnmatchcase(net, p) for p in patterns):
            names.add(net.rsplit("/", 1)[-1])
    return r"(^|/)(" + "|".join(sorted(re.escape(n) for n in names)) + r")$"


def scratch_project():
    """r2's project with every net's class written out as an assignment and no patterns: route.py reads a null
    netclass_assignments as a dict and tries its glob patterns ('*/BAT_P') as regular expressions too, which fail.
    The DRV8711's own nets get a copy of their class with TI's 0.178 mm clearance (r2's .kicad_dru rule, D-040): the
    DSN carries the classes' clearances, not the custom rules."""
    pro = json.loads(PROJECT.read_text())
    settings = pro["net_settings"]
    patterns = [(p["pattern"], p["netclass"]) for p in settings.get("netclass_patterns") or []]
    assign = {}
    for net in sorted(board_nets()):
        cls = next((c for pattern, c in patterns if fnmatch.fnmatchcase(net, pattern)), None)
        if cls:
            assign[net] = cls
    classes = {c["name"]: c for c in settings["classes"]}
    for net, cls in list(assign.items()):
        if fnmatch.fnmatchcase(net, TI_CLEARANCE_NETS):
            name = f"{cls}_TI"
            if name not in classes:
                classes[name] = dict(classes[cls], name=name, clearance=TI_CLEARANCE)
                settings["classes"].append(classes[name])
            assign[net] = name
    settings["netclass_assignments"] = assign
    settings["netclass_patterns"] = []
    return pro


def closed_outline(board, pcbnew):
    """route.py chains Edge.Cuts lines and arcs with exact end matching; its arc points miss the lines' ends by about
    1e-11 mm, so r2's rounded corners never close. The scratch copy gets the outline as one polygon instead (KiCad's
    own, arcs to 5 um)."""
    outlines = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outlines, True):
        sys.exit("r2's outline does not close")
    gone = [item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts]
    for item in gone:
        board.Remove(item)
    shape = pcbnew.PCB_SHAPE(board)
    shape.SetShape(pcbnew.SHAPE_T_POLY)
    shape.SetLayer(pcbnew.Edge_Cuts)
    shape.SetWidth(pcbnew.FromMM(0.1))
    shape.SetPolyShape(outlines)
    board.Add(shape)
    return gone + [shape]


def rule_area(board, pcbnew, name, outline, layers, vias):
    """A rule area on the scratch copy: no tracks; no vias either unless vias."""
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(f"{name} (r2_route.py)")
    zone.SetLayerSet(layers)
    copy = pcbnew.SHAPE_POLY_SET(outline)
    copy.thisown = False
    zone.SetOutline(copy)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(not vias)
    zone.SetDoNotAllowZoneFills(False)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    board.Add(zone)
    return zone


def layer_set(pcbnew, *layers):
    s = pcbnew.LSET()
    for layer in layers:
        s.AddLayer(layer)
    return s


def scratch_copy(path):
    """The board the router sees: r2 with
      - the outline as one polygon (closed_outline);
      - no back-side net ties; each one's pads a B.Cu keepout, no tracks, no vias;
      - the pours on F.Cu / B.Cu as the first board's maze router took them (D-058, maze.py): every pour that carries
        current (the copies' VBAT, phase and sense pours, the power path's L1 pours) and ST's RF-strip F.Cu ground are
        solid, no tracks and no vias over them (the router would run other nets through them, the refill would cut
        them); the GND fills (TI's drive GND, ST's NFC ground) give way outside TI's bridges (maze.BRIDGES) and ST's
        B.Cu strip ground along the MCU's top pins (maze.rf_band): they leave the scratch copy, their hard part stays
        a keepout, and the refill flows round the new copper;
      - no tracks over the antenna tab (its rule area forbids only vias and fills).
    """
    import pcbnew
    import maze as M
    board = pcbnew.LoadBoard(str(TARGET))
    keep = closed_outline(board, pcbnew)
    for zone in list(board.Zones()):
        name = zone.GetZoneName()
        if zone.GetIsRuleArea():
            if name == "ANTENNA_TAB":
                keep.append(rule_area(board, pcbnew, name, zone.Outline(), zone.GetLayerSet(), vias=False))
            continue
        outer = [layer for layer in (pcbnew.F_Cu, pcbnew.B_Cu) if zone.IsOnLayer(layer)]
        if not outer:
            continue
        hard = pcbnew.SHAPE_POLY_SET(zone.Outline())
        soft = M.soft_fill(zone) or name == ST_STRIP_BACK
        if M.soft_fill(zone):
            hard.BooleanIntersection(M.bridges())
        elif name == ST_STRIP_BACK:
            hard.BooleanSubtract(M.rf_band())
        if soft:
            board.Remove(zone)
            keep.append(zone)
        if hard.OutlineCount():
            keep.append(rule_area(board, pcbnew, name, hard, layer_set(pcbnew, *outer), vias=False))
    for ref in BACK:
        fp = next((f for f in board.GetFootprints() if f.GetReference() == ref), None)
        if fp is None:
            continue
        box = pcbnew.BOX2I()
        for pad in fp.Pads():
            box.Merge(pad.GetBoundingBox())
        box.Inflate(pcbnew.FromMM(KEEPOUT_MARGIN))
        square = pcbnew.SHAPE_POLY_SET()
        square.NewOutline()
        for x, y in ((box.GetLeft(), box.GetTop()), (box.GetRight(), box.GetTop()), (box.GetRight(), box.GetBottom()),
                     (box.GetLeft(), box.GetBottom())):
            square.Append(x, y)
        keep.append(rule_area(board, pcbnew, f"{ref} pads", square, layer_set(pcbnew, pcbnew.B_Cu), vias=False))
        board.Remove(fp)
        keep.append(fp)
    pcbnew.SaveBoard(str(path), board)


def power_layers(text):
    """L2 is the solid GND plane and L3 the VBAT corridor and GND (D-056): power layers in the DSN, so Freerouting
    lays no tracks on them and its vias pass through (a keepout would stop the vias too)."""
    for layer in INNER:
        text = text.replace(f"(layer {layer} (type signal)", f"(layer {layer} (type power)")
    return text


def via_name(diameter, drill):
    return f"Via[0-3]_{diameter * 1000:g}:{drill * 1000:g}_um"


def via_choices(text):
    """Each class's via list: its own (0.6 / 0.3 mm) first, then the smaller ones where it does not fit (VIAS)."""
    def widen(match):
        names = [match.group(1)] + [via_name(*v) for v in VIAS if via_name(*v) != match.group(1)]
        return "(use_via " + " ".join(names) + ")"
    return re.sub(r'\(use_via "?([^\s")]+)"?\)', widen, text)


def add_via_padstacks(text):
    """route.py's DSN defines a padstack for each net class's via only; the copied copper has vias of other sizes (TI's
    0.635 / 0.381 mm and more), named in the wiring but never defined, and Freerouting rejects the file. Define them,
    and the smaller vias of the classes' lists."""
    layers = re.search(r"\(structure(.*?)\(boundary", text, re.S).group(1)
    copper = re.findall(r"\(layer (\S+) \(type", layers)
    defined = set(re.findall(r'\(padstack "?([^\s")]+)', text))
    used = set(re.findall(r'\(via "?(Via\[[^\s")]+)', text)) | {via_name(*v) for v in VIAS}
    used = sorted(used - defined)
    blocks = []
    for name in used:
        diameter = re.search(r"_([\d.]+):", name).group(1)
        shapes = "\n".join(f"      (shape (circle {layer} {diameter}))" for layer in copper)
        blocks.append(f"    (padstack {name}\n{shapes}\n      (attach off)\n    )")
    at = text.index("\n  )\n  (network")
    return text[:at] + "\n" + "\n".join(blocks) + text[at:], used


def freerouting_jar():
    import os
    jar = os.environ.get("FREEROUTING_JAR") or pathlib.Path.home() / ".cache" / "hardware-design" / \
        f"freerouting-{FREEROUTING}.jar"
    if not pathlib.Path(jar).exists():
        sys.exit(f"Freerouting {FREEROUTING} not found: python3 {plugin_dir() / ROUTE} fetch")
    return str(jar)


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
    route = str(plugin_dir() / ROUTE)
    project = PROJECT.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        scratch = work / "e-inverted-pendulum-r2.kicad_pcb"
        subprocess.run([sys.executable, __file__, "--scratch-stage", str(scratch)], check=True)
        PROJECT.write_bytes(project)
        scratch.with_suffix(".kicad_pro").write_text(json.dumps(scratch_project(), indent=2))
        keep = args.keep or work / "route-work"
        keep.mkdir(parents=True, exist_ok=True)
        dsn, ses, log = keep / "board.dsn", keep / "board.ses", keep / "freerouting.log"
        ses.unlink(missing_ok=True)
        regex = skip_regex()
        print("skipped nets:", regex)
        subprocess.run([sys.executable, route, "dsn", str(scratch), "--out", str(dsn), "--skip-nets", regex],
                       check=True)
        text, added = add_via_padstacks(via_choices(power_layers(dsn.read_text())))
        dsn.write_text(text)
        print("via padstacks added:", ", ".join(added) or "none")
        command = [JAVA, "-Djava.awt.headless=true", "-jar", freerouting_jar(), "-de", str(dsn), "-do", str(ses),
                   "-mp", str(args.passes), "--gui.enabled=false"]
        print("running:", " ".join(command), flush=True)
        result = subprocess.run(command, capture_output=True, text=True)
        log.write_text(result.stdout + result.stderr)
        if not ses.exists():
            sys.exit(f"no session from Freerouting (exit {result.returncode}); see {log}")
        unrouted = re.findall(r"(\d+) unrouted", result.stdout + result.stderr)
        print(f"Freerouting: {unrouted[-1] if unrouted else '?'} unrouted")
    PROJECT.write_text(json.dumps(scratch_project(), indent=2))
    try:
        subprocess.run([sys.executable, route, "import", str(TARGET), str(ses)], check=True)
    finally:
        PROJECT.write_bytes(project)


if __name__ == "__main__":
    main()
