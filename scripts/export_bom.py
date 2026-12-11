#!/usr/bin/env python3
"""Export the schematic BOM: bom/bom.csv (stock-check format) and bom/bom_jlc.csv (JLCPCB assembly format).

A thin wrapper (D-064): runs the hardware-design plugin's hardware-project/scripts/export_bom.py,
pinned in scripts/plugin.py, with the same arguments. `python3 scripts/export_bom.py --help` shows them.

Then bom/bom_hand.csv (stock-check format): the parts out of JLCPCB's BOM because they are bought from LCSC and
soldered by hand, the symbols with an `Assembly` field (D-102). `jlc_stock.py bom/bom_hand.csv` checks them.
"""
import collections
import csv
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plugin  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "hardware" / "e-inverted-pendulum-r2" / "e-inverted-pendulum-r2.kicad_sch"


def hand_bom(schematic):
    with tempfile.TemporaryDirectory() as work:
        net = pathlib.Path(work) / "board.xml"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net), str(schematic)],
                       check=True, capture_output=True)
        root = ET.parse(net).getroot()
    lines = collections.defaultdict(list)
    for comp in root.iter("comp"):
        fields = {f.get("name"): (f.text or "") for f in comp.iter("field")}
        if fields.get("Assembly") and fields.get("LCSC"):
            key = (fields["LCSC"], fields.get("MPN", ""), comp.findtext("footprint", "").split(":")[-1])
            lines[key].append((comp.get("ref"), comp.findtext("value", "")))
    with open(ROOT / "bom" / "bom_hand.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["group", "function", "mpn", "lcsc", "qty", "notes", "footprint"])
        for (lcsc, mpn, footprint), parts in sorted(lines.items(), key=lambda item: min(item[1])):
            values = " / ".join(sorted({value for _, value in parts}))
            writer.writerow(["hand", values, mpn, lcsc, len(parts), ",".join(sorted(ref for ref, _ in parts)), footprint])
    print(f"{len(lines)} hand-soldered lines, {sum(len(r) for r in lines.values())} parts -> bom/bom_hand.csv")


if __name__ == "__main__":
    status = plugin.run("hardware-project", "export_bom.py", sys.argv[1:])
    if status == 0 and "--help" not in sys.argv and "-h" not in sys.argv:
        schematics = [a for a in sys.argv[1:] if a.endswith(".kicad_sch")]
        hand_bom(pathlib.Path(schematics[0]) if schematics else DEFAULT)
    sys.exit(status)
