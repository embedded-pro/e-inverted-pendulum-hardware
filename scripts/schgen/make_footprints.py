#!/usr/bin/env python3
"""Generate the project footprints in hardware/e-inverted-pendulum/e-inverted-pendulum.pretty from datasheet land patterns.

Each footprint lists its source (document and figure). Files are normalised with `kicad-cli fp upgrade`.
"""

import pathlib
import subprocess
import uuid

from sexpr import Str, Sym, dump

PRETTY = (pathlib.Path(__file__).resolve().parents[2] / "hardware" / "e-inverted-pendulum"
          / "e-inverted-pendulum.pretty")
NAMESPACE = uuid.UUID("0c3f6a47-2b8e-4f0e-8f5d-7a1d9e2c4b60")


def uid(*parts):
    return Str(str(uuid.uuid5(NAMESPACE, "/".join(map(str, parts)))))


SILK_TEXT = [Sym("font"), [Sym("size"), 1.0, 1.0], [Sym("thickness"), 0.15]]


def text(kind, value, x, y, layer, name):
    """Reference shown on the silkscreen at the fab minimum (1.0 / 0.15 mm, JLCPCB); the Value is kept but hidden."""
    hide = [[Sym("hide"), Sym("yes")]] if kind == "Value" else []
    return [Sym("property"), Str(kind), Str(value), [Sym("at"), x, y, 0], [Sym("layer"), Str(layer)]] + hide + [
            [Sym("uuid"), uid(name, kind)], [Sym("effects"), SILK_TEXT]]


def hidden(kind, value, name):
    return [Sym("property"), Str(kind), Str(value), [Sym("at"), 0, 0, 0], [Sym("unlocked"), Sym("yes")],
            [Sym("layer"), Str("F.Fab")], [Sym("hide"), Sym("yes")], [Sym("uuid"), uid(name, kind)],
            [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27], [Sym("thickness"), 0.15]]]]


def rect(x0, y0, x1, y1, layer, width, name, tag):
    return [Sym("fp_rect"), [Sym("start"), x0, y0], [Sym("end"), x1, y1],
            [Sym("stroke"), [Sym("width"), width], [Sym("type"), Sym("solid")]], [Sym("fill"), False],
            [Sym("layer"), Str(layer)], [Sym("uuid"), uid(name, tag)]]


def line(x0, y0, x1, y1, layer, width, name, tag):
    return [Sym("fp_line"), [Sym("start"), x0, y0], [Sym("end"), x1, y1],
            [Sym("stroke"), [Sym("width"), width], [Sym("type"), Sym("solid")]], [Sym("layer"), Str(layer)],
            [Sym("uuid"), uid(name, tag)]]


def model(path):
    return [Sym("model"), Str(path), [Sym("offset"), [Sym("xyz"), 0, 0, 0]], [Sym("scale"), [Sym("xyz"), 1, 1, 1]],
            [Sym("rotate"), [Sym("xyz"), 0, 0, 0]]]


def label(value, x, y, layer, name, tag):
    return [Sym("fp_text"), Sym("user"), Str(value), [Sym("at"), x, y, 0], [Sym("layer"), Str(layer)],
            [Sym("uuid"), uid(name, tag)], [Sym("effects"), SILK_TEXT]]


def smd(number, x, y, w, h, name, mask=None, paste=None, shape="rect"):
    node = [Sym("pad"), Str(number), Sym("smd"), Sym(shape), [Sym("at"), x, y], [Sym("size"), w, h],
            [Sym("layers"), Str("F.Cu"), Str("F.Paste"), Str("F.Mask")]]
    if mask is not None:
        node.append([Sym("solder_mask_margin"), mask])
    if paste is not None:
        node.append([Sym("solder_paste_margin"), paste])
    node.append([Sym("uuid"), uid(name, "pad", number, x, y)])
    return node


def tht(number, x, y, size, drill, name, square=False):
    return [Sym("pad"), Str(number), Sym("thru_hole"), Sym("rect" if square else "circle"), [Sym("at"), x, y],
            [Sym("size"), size, size], [Sym("drill"), drill], [Sym("layers"), Str("*.Cu"), Str("*.Mask")],
            [Sym("uuid"), uid(name, "pad", number, x, y)]]


def footprint(name, description, attr, body, courtyard, pads, extra=(), silk=True):
    x0, y0, x1, y1 = body
    cx0, cy0, cx1, cy1 = courtyard
    return [Sym("footprint"), Str(name), [Sym("version"), 20241229], [Sym("generator"), Str("pcbnew")],
            [Sym("generator_version"), Str("9.0")], [Sym("layer"), Str("F.Cu")], [Sym("descr"), Str(description)],
            text("Reference", "REF**", (x0 + x1) / 2, cy0 - 1.0, "F.SilkS", name),
            text("Value", name, (x0 + x1) / 2, cy1 + 1.0, "F.Fab", name),
            hidden("Datasheet", "", name), hidden("Description", "", name),
            [Sym("attr"), Sym(attr)],
            rect(x0, y0, x1, y1, "F.Fab", 0.1, name, "fab"),
            rect(cx0, cy0, cx1, cy1, "F.CrtYd", 0.05, name, "crtyd")] + (
            [rect(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, "F.SilkS", 0.12, name, "silk")] if silk else []
        ) + list(extra) + pads


def npth(x, y, w, h, name):
    shape = Sym("circle") if w == h else Sym("oval")
    drill = [Sym("drill"), w] if w == h else [Sym("drill"), Sym("oval"), w, h]
    return [Sym("pad"), Str(""), Sym("np_thru_hole"), shape, [Sym("at"), x, y], [Sym("size"), w, h], drill,
            [Sym("layers"), Str("*.Cu"), Str("*.Mask")], [Sym("uuid"), uid(name, "npth", x, y)]]


def stadium(length, width, segments=12):
    radius = width / 2.0
    half = (length - width) / 2.0
    import math
    points = []
    for end, start_angle in ((half, -90.0), (-half, 90.0)):
        for i in range(segments + 1):
            angle = math.radians(start_angle + 180.0 * i / segments)
            points.append((round(end + radius * math.cos(angle), 4), round(radius * math.sin(angle), 4)))
    return points


def keepout(points, name):
    return [Sym("zone"), [Sym("net"), 0], [Sym("net_name"), Str("")], [Sym("layers"), Str("F.Cu"), Str("B.Cu")],
            [Sym("uuid"), uid(name, "keepout")], [Sym("name"), Str("mechanical keep-out")],
            [Sym("hatch"), Sym("edge"), 0.5], [Sym("connect_pads"), [Sym("clearance"), 0]],
            [Sym("min_thickness"), 0.25], [Sym("filled_areas_thickness"), Sym("no")],
            [Sym("keepout"), [Sym("tracks"), Sym("not_allowed")], [Sym("vias"), Sym("not_allowed")],
             [Sym("pads"), Sym("allowed")], [Sym("copperpour"), Sym("not_allowed")],
             [Sym("footprints"), Sym("allowed")]],
            [Sym("fill"), [Sym("thermal_gap"), 0.5], [Sym("thermal_bridge_width"), 0.5]],
            [Sym("polygon"), [Sym("pts")] + [[Sym("xy"), x, y] for x, y in points]]]


def samtec_ftsh_dv(name, positions):
    """Samtec FTSH-1xx-01-L-DV-K, 2 rows, 1.27 mm, vertical SMT, keying shroud. Samtec 'Recommended PCB layout for
    FTSH-1XX-XX-XXX-DV-XXX', revision G, 2014-06-17, ECN-230320, FIG 1: pads 0.74 x 2.79 mm at 1.27 mm, 6.86 mm over
    both rows (rows 4.07 mm apart), connector outline 3.43 x (n x 1.27) mm, symmetric about the centreline; Table 1:
    no alignment holes for -K. FIG 2: stencil 1:1, 0.152 mm. Drawn in KiCad's PinHeader_2x07_P1.27mm_Vertical_SMD
    orientation (odd pins at -x, pin 1 at the top), so a part placed with that footprint keeps its position."""
    pitch, pad_w, pad_l, span, body_w = 1.27, 0.74, 2.79, 6.86, 3.43
    row_x = (span - pad_l) / 2
    first_y = -(positions - 1) * pitch / 2
    pads = []
    for i in range(positions):
        y = round(first_y + i * pitch, 3)
        pads.append(smd(str(2 * i + 1), -row_x, y, pad_l, pad_w, name))
        pads.append(smd(str(2 * i + 2), row_x, y, pad_l, pad_w, name))
    half_l = positions * pitch / 2
    silk_y = round(half_l + 0.11, 3)
    extra = [line(-body_w / 2, -silk_y, body_w / 2, -silk_y, "F.SilkS", 0.15, name, "silk_top"),
             line(-body_w / 2, silk_y, body_w / 2, silk_y, "F.SilkS", 0.15, name, "silk_bottom"),
             line(-span / 2, -silk_y, -body_w / 2, -silk_y, "F.SilkS", 0.15, name, "pin1"),
             model("${KICAD10_3DMODEL_DIR}/Connector_PinHeader_1.27mm.3dshapes/"
                   f"PinHeader_2x{positions:02d}_P1.27mm_Vertical_SMD.step")]
    courtyard_x, courtyard_y = round(span / 2 + 0.25, 2), round(half_l + 0.3, 2)
    return footprint(
        name, f"Samtec FTSH-1{positions:02d}-01-L-DV-K, 2 x {positions}, 1.27 mm, vertical SMT, keying shroud (STDC14): "
              "Samtec 'Recommended PCB layout for FTSH-1XX-XX-XXX-DV-XXX' rev G (2014-06-17, ECN-230320), FIG 1: pads "
              "0.74 x 2.79 mm, 6.86 mm over both rows, outline 3.43 mm x n x 1.27 mm; -K: no alignment holes (Table 1); "
              "FIG 2: stencil 1:1, 0.152 mm thick. Pin 1 at the top of the -x row (KiCad PinHeader orientation)",
        "smd", (-body_w / 2, -half_l, body_w / 2, half_l), (-courtyard_x, -courtyard_y, courtyard_x, courtyard_y),
        pads, extra, silk=False)


def mechanical(name, description, length, width, keepout_width):
    half_l, half_w = max(length, keepout_width) / 2.0, keepout_width / 2.0
    k_len = length - width + keepout_width
    node = footprint(name, description, "smd", (-length / 2, -width / 2, length / 2, width / 2),
                     (-k_len / 2, -half_w, k_len / 2, half_w),
                     [npth(0, 0, length, width, name)], [keepout(stadium(k_len, keepout_width), name)], silk=False)
    attr = next(item for item in node if isinstance(item, list) and item and item[0] == Sym("attr"))
    attr[1:] = [Sym("board_only"), Sym("exclude_from_pos_files"), Sym("exclude_from_bom")]
    return node


FOOTPRINTS = {
    "Samtec_FTSH-107-01-L-DV-K_2x07_P1.27mm_Vertical_SMD": lambda n: samtec_ftsh_dv(n, 7),
    "AMASS_XT30UPB-F_1x02_P5.00mm_Vertical": lambda n: footprint(
        n, "AMASS XT30UPB-F PCB socket, 2 x Ø1.6 pins at 5.00 mm, recommended holes Ø1.9 (AMASS drawing p.2-3); "
           "pad 1 = +; check against the molded marking at assembly",
        "through_hole", (-2.6, -2.8, 7.6, 2.8), (-2.85, -3.05, 7.85, 3.05),
        [tht("1", 0, 0, 3.2, 1.9, n, square=True), tht("2", 5.0, 0, 3.2, 1.9, n)],
        [label("+", 0, -3.8, "F.SilkS", n, "plus"), label("-", 5.0, -3.8, "F.SilkS", n, "minus")]),
    "SW_Slide_SPDT_SS-12D10L5_P4.70mm": lambda n: footprint(
        n, "SS-12D10L5 slide switch, 3 pins 0.8 x 1.3 mm at 4.7 mm pitch, centre pin common (datasheet page 1); "
           "hole diameter not given, Ø1.7 chosen to clear the 1.53 mm pin diagonal",
        "through_hole", (-1.8, -3.4, 11.2, 3.4), (-2.05, -3.65, 11.45, 3.65),
        [tht("1", 0, 0, 2.6, 1.7, n, square=True), tht("2", 4.7, 0, 2.6, 1.7, n), tht("3", 9.4, 0, 2.6, 1.7, n)]),
    "MountingHole_M3_NPTH_KeepOut7mm": lambda n: mechanical(
        n, "M3 NPTH hole, 3.2 mm drill, outer-layer copper keep-out to 7 mm (M3 washer); inner layers 0.5 mm hole clearance (project rule); docs/mechanical.md",
        3.2, 3.2, 7.0),
    "MountingHole_M2_NPTH_KeepOut5.5mm": lambda n: mechanical(
        n, "M2 / Ø2.4 NPTH hole (WHEELTEC bracket 77 x 14 mm pattern), outer-layer copper keep-out to 5.5 mm; inner layers "
           "0.5 mm hole clearance (project rule); docs/mechanical.md",
        2.4, 2.4, 5.5),
    "MountingSlot_M3_10mm_NPTH_KeepOut7mm": lambda n: mechanical(
        n, "M3 NPTH slot, 3.2 mm wide with 10 mm travel (13.2 mm long), outer-layer copper keep-out 7 mm wide, inner layers "
           "0.5 mm hole clearance (project rule); "
           "adjustable motor-mount default, docs/mechanical.md",
        13.2, 3.2, 7.0),
}


def main():
    PRETTY.mkdir(parents=True, exist_ok=True)
    for name, make in FOOTPRINTS.items():
        path = PRETTY / f"{name}.kicad_mod"
        path.write_text(dump(make(name)) + "\n", encoding="utf-8")
    subprocess.run(["kicad-cli", "fp", "upgrade", "--force", str(PRETTY)], check=True, capture_output=True)
    print(f"wrote {len(FOOTPRINTS)} footprints to {PRETTY}")


if __name__ == "__main__":
    main()
