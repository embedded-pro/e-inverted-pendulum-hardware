#!/usr/bin/env python3
"""r2's moves of 2026-12-07, evening (D-081, D-084 to D-086): the owner's four asks, each one shot, in this order.

    python3 scripts/pcb/r2_moves.py --eyes      [--board PATH]   D-081: 18 RGB LEDs as two 3 x 3 eyes, 4 mm out
    python3 scripts/pcb/r2_moves.py --stage     [--board PATH]   D-085: the motor-driver stage centred, +12.7 mm
    python3 scripts/pcb/r2_moves.py --nfc       [--board PATH]   D-086: ST's NFC copy 5 mm toward the round coil
    python3 scripts/pcb/r2_moves.py --caps-back [--board PATH]   D-084: U301's decoupling on the back

Start from the board of 594f2ef (the owner's placement), then the plugin's pcb-placement/sync.py and
`r2_escape.py --dead` (the schematic of D-080 to D-083). `--nfc` also needs `scripts/nfc_round_coil.py` run with the
feed ends of D-086 (it writes the coil's footprint). Each step moves parts with their own copper; nothing is routed.

A block's copper is the tracks and vias inside its courtyards' box (BOX_GROW) on its nets that copper does not join,
through tracks and vias, to another part's pad (`classify`): the left encoder chain's ground beside the stage stays.
Copper that joins the block to another part (a bridge) stops the step, except the NFC copy's two antenna tracks, which
end on the coil's feed. Teardrops wholly inside the box on the block's nets go with it, except one that holds an end of
another part's copper (the encoder chain's GND / +3V3 teardrops beside the stage). Before the board is written,
every zone is unfilled, every track and via gets its own net back and the zones are filled again: with stale fills,
KiCad gives a moved via the net of the fill it lands in.

  --eyes:      each 2 x 3 eye 4 mm further from the centre line with its copper (R802 with the left eye, its LED_BUF
               track stretched), the six new LEDs as each eye's top row (EYE_TOP), C210 1 mm down with its two tracks,
               C805's ground on its own via, the new parts' labels as D813's / C817's (D-052).
  --stage:     TI's copy and our parts beside it (r2_blocks.TI + OURS) STAGE_DX to the right; TP514, unrouted, to the
               nearest clean spot; the two ground vias of the dropped clamps (D-060, D-080) where the stage's VBAT
               copper lands go.
  --nfc:       ST's NFC copy (NFC) NFC_DX to the right: its tuning capacitors then touch NFC_POUR_GAP. AE801 takes the
               regenerated footprint in place (fields, path, nets kept); NFC_COIL and NFC_POUR_GAP are drawn afresh
               (r2_blocks.coil_areas). The four ground stubs and vias of the dropped LSE capacitors (D-082) go.
  --caps-back: r2_escape's caps_back placer in passes (CAPS_PASSES): the 0402s within 1.5 mm of their pin; then, with
               U301's exposed pad kept clear for its ground vias (EP_KEEP), the 0603s, FB301 and the bulk C306.
"""

import argparse
import math
import pathlib
import re
import sys

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import r2_seed  # noqa: E402

MM, mm = pcbnew.FromMM, pcbnew.ToMM
BOX_GROW = 0.3
EYES = {"left": (("D802", "D803", "D804", "D805", "D806", "D807", "R802"), -4.0),
        "right": (("D808", "D809", "D810", "D811", "D812", "D813"), 4.0)}
# the new top rows, data right to left as the bottom rows (rot 0): D813 -> D814..D816 -> D817..D819; board mm
EYE_TOP = {"D814": 116.5, "D815": 113.0, "D816": 109.5, "D817": 90.5, "D818": 87.0, "D819": 83.5}
EYE_TOP_Y = 72.45
NEW_LABELS = {"D813": ("D814", "D815", "D816", "D817", "D818", "D819"),
              "C817": ("C825", "C826", "C827", "C828", "C829", "C830")}
STAGE_DX = 12.7
STAGE_FROM = (83.65, 110.0)
CLAMP_VIAS = ((106.51, 128.29), (106.51, 133.37))
NFC = ("U803", "FB801", "C803", "C804", "C818", "C819", "C820", "C821", "C822", "C823", "R810", "R804", "R805", "R806")
NFC_DX = 5.0
NFC_FROM = (99.40, 58.43)
LSE_STUB_X = 90.8
CAPS_PASSES = (
    ({"C301": "30", "C302": "45", "C303": "68", "C304": "1", "C307": "33", "C308": "33", "C312": "13", "C317": "8"},
     1.5, False),
    ({"C310": "14", "C311": "14", "C313": "13"}, 3.0, True),
    ({"C313": "13"}, 5.0, True),
    ({"FB301": "14"}, 5.0, True),
    ({"C306": "68"}, 8.0, True),
)
EP_KEEP = "U301 EP KEEP-CLEAR (r2_moves, temporary)"
EP_GROW = 0.2
TP_GAP, TP_COPPER, TP_STEP = 0.5, 0.3, 0.25


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


class Box:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1

    def contains(self, p):
        return self.x0 <= p.x <= self.x1 and self.y0 <= p.y <= self.y1

    def holds(self, bb):
        return self.x0 <= bb.GetX() and bb.GetRight() <= self.x1 and self.y0 <= bb.GetY() and bb.GetBottom() <= self.y1


def court(fp):
    c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False)
    return bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom()


def box_of(fps, grow=BOX_GROW):
    boxes = [court(f) for f in fps]
    g = MM(grow)
    return Box(min(b[0] for b in boxes) - g, min(b[1] for b in boxes) - g,
               max(b[2] for b in boxes) + g, max(b[3] for b in boxes) + g)


def ends(t):
    return [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]


def classify(board, block, box, nets):
    """The copper in box on nets: block (joined only to the block's pads), foreign (only to other pads), bridge (both),
    free (to no pad). Joined = touching ends through tracks and vias; pads and zones do not pass it on."""
    items = [t for t in board.GetTracks() if t.GetNetCode() in nets]
    cell = lambda p: (round(p.x / 5000), round(p.y / 5000))
    grid = {}
    for i, t in enumerate(items):
        for p in ends(t):
            k = cell(p)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    grid.setdefault((k[0] + dx, k[1] + dy), set()).add(i)

    def touch(a, b):
        if a.GetNetCode() != b.GetNetCode():
            return False
        if a.GetClass() == "PCB_VIA" or b.GetClass() == "PCB_VIA":
            v, o = (a, b) if a.GetClass() == "PCB_VIA" else (b, a)
            return any((p - v.GetPosition()).EuclideanNorm() <= v.GetWidth(pcbnew.F_Cu) // 2 for p in ends(o))
        return any((p - q).EuclideanNorm() < 5000 for p in ends(a) for q in ends(b))

    adj = {i: set() for i in range(len(items))}
    for i, t in enumerate(items):
        for j in set().union(*(grid.get(cell(p), set()) for p in ends(t))):
            if j != i and touch(t, items[j]):
                adj[i].add(j)
                adj[j].add(i)
    mine = {f.GetReference() for f in block}
    seeds = {True: set(), False: set()}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() not in nets:
                continue
            bb = pad.GetBoundingBox()
            for i, t in enumerate(items):
                if any(bb.Contains(p) and pad.HitTest(p) for p in ends(t)):
                    seeds[fp.GetReference() in mine].add(i)

    def flood(start):
        seen, todo = set(start), list(start)
        while todo:
            for j in adj[todo.pop()]:
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        return seen

    rb, rf = flood(seeds[True]), flood(seeds[False])
    out = {"block": [], "foreign": [], "bridge": [], "free": []}
    for i, t in enumerate(items):
        if any(box.contains(p) for p in ends(t)):
            out["bridge" if i in rb and i in rf else "block" if i in rb else "foreign" if i in rf else "free"].append(t)
    return out


def drop(board, item):
    """Take item off the board and leave it to C++: pcbnew's Remove() hands it to the Python wrapper, which frees it
    when collected while the board's connectivity still points at it (SwigPyObject types and crashes later)."""
    board.Remove(item)
    item.thisown = 0


def shift(parts, copper, delta):
    for fp in parts:
        locked = fp.IsLocked()
        fp.SetLocked(False)
        fp.Move(delta)
        fp.SetLocked(locked)
    for t in copper:
        t.Move(delta)


def teardrops_with(board, box, nets, delta, foreign=()):
    """Move the teardrops of nets inside box, but not one that holds an end of foreign copper (another part's)."""
    pins = [V(mm(p.x), mm(p.y)) for t in foreign for p in ends(t)]
    n = 0
    for z in list(board.Zones()):
        if not (z.IsTeardropArea() and z.GetNetCode() in nets and box.holds(z.GetBoundingBox())):
            continue
        if any(z.GetBoundingBox().Contains(p) for p in pins):
            continue
        z.Move(delta)
        n += 1
    return n


def drop_teardrops_at(board, points, reach=0.3):
    n = 0
    for z in list(board.Zones()):
        if not z.IsTeardropArea():
            continue
        bb, g = z.GetBoundingBox(), MM(reach)
        near = Box(bb.GetX() - g, bb.GetY() - g, bb.GetRight() + g, bb.GetBottom() + g)
        if any(near.contains(p) for p in points):
            drop(board, z)
            n += 1
    return n


def track(board, a, b, like):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(b)
    t.SetWidth(like.GetWidth())
    t.SetLayer(like.GetLayer())
    t.SetNet(like.GetNet())
    board.Add(t)
    return t


def find_track(board, net, start, end, tol=0.01):
    """The track of net with these two ends (either way round), board mm."""
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA" or t.GetNetname() != net:
            continue
        e = [(mm(p.x), mm(p.y)) for p in (t.GetStart(), t.GetEnd())]
        if all(min(math.dist(q, w) for w in e) <= tol for q in (start, end)):
            return t
    sys.exit(f"no {net} track from {start} to {end}")


def at(fp, spot, tol=0.01):
    return math.dist((mm(fp.GetPosition().x), mm(fp.GetPosition().y)), spot) <= tol


def save(board, path, nets):
    """Unfill, put every copper item's own net back, fill, again, save (see the module's doc)."""
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            z.UnFill()

    def restore():
        n = 0
        for t in board.GetTracks():
            want = nets.get(t.m_Uuid.AsString())
            if want is not None and t.GetNetCode() != want:
                t.SetNetCode(want)
                n += 1
        return n

    fixed = restore()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    fixed += restore()
    pcbnew.SaveBoard(str(path), board)
    print(f"written {path.name}; {fixed} net(s) put back")


def eyes(board):
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    if at(fps["D814"], (EYE_TOP["D814"], EYE_TOP_Y)):
        sys.exit("--eyes: done already")
    if not at(fps["D802"], (91.0, 79.55)):
        sys.exit("--eyes: D802 is not on the owner's spot of 594f2ef")
    groups = {side: ([fps[r] for r in refs], dx) for side, (refs, dx) in EYES.items()}
    boxes = {side: box_of(parts, 0.45) for side, (parts, _) in groups.items()}
    c805 = find_track(board, "GND", (104.55, 82.20), (104.55, 80.135))
    c805_id = c805.m_Uuid.AsString()
    for side, (parts, dx) in groups.items():
        box = boxes[side]
        nets = {p.GetNetCode() for f in parts for p in f.Pads()} - {0}
        delta, inside, stretched = V(dx, 0), [], 0
        for t in board.GetTracks():
            if t.m_Uuid.AsString() == c805_id or t.GetNetCode() not in nets:
                continue
            a = [box.contains(p) for p in ends(t)]
            if all(a):
                inside.append(t)
            elif any(a):
                if t.GetClass() == "PCB_VIA" or abs(t.GetStart().y - t.GetEnd().y) > 10:
                    sys.exit(f"--eyes: {t.GetNetname()} leaves the {side} eye off the horizontal")
                if a[0]:
                    t.SetStart(t.GetStart() + delta)
                else:
                    t.SetEnd(t.GetEnd() + delta)
                stretched += 1
        shift(parts, inside, delta)
        n = teardrops_with(board, box, nets, delta)
        print(f"{side} eye {dx:+.1f} mm: {len(parts)} parts, {len(inside)} tracks and vias, {stretched} stretched, "
              f"{n} teardrops")
    # C805's ground reached D808's old ground pad: it drops to L2 through its own via now
    w, layer, net = c805.GetWidth(), c805.GetLayer(), c805.GetNet()
    drop(board, c805)
    stub = pcbnew.PCB_TRACK(board)
    stub.SetStart(V(104.55, 82.20))
    stub.SetEnd(V(105.55, 82.20))
    stub.SetWidth(w)
    stub.SetLayer(layer)
    stub.SetNet(net)
    board.Add(stub)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(V(105.55, 82.20))
    via.SetWidth(MM(0.6))
    via.SetDrill(MM(0.3))
    via.SetNet(net)
    board.Add(via)
    sliver = find_track(board, "GND", (108.55, 80.135), (108.585, 80.10))
    drop(board, sliver)
    for ref, x in EYE_TOP.items():
        fp = fps[ref]
        fp.SetLocked(False)
        fp.SetPosition(V(x, EYE_TOP_Y))
        fp.SetOrientationDegrees(0)
        fp.SetLocked(True)
    for src, refs in NEW_LABELS.items():
        for ref in refs:
            s, d = fps[src], fps[ref]
            for a, c in ((s.Reference(), d.Reference()), (s.Value(), d.Value())):
                c.SetLayer(a.GetLayer())
                c.SetVisible(a.IsVisible())
                c.SetTextSize(a.GetTextSize())
                c.SetTextThickness(a.GetTextThickness())
                c.SetPosition(d.GetPosition() + (a.GetPosition() - s.GetPosition()))
                c.SetTextAngle(a.GetTextAngle())
    # C210 1 mm down, out of the right eye's courtyards: its ground track shortened, its +3V3 track with one 45 deg bend
    fps["C210"].Move(V(0, 1.0))
    gnd = find_track(board, "GND", (117.70, 82.675), (117.70, 84.15))
    gnd.SetStart(V(117.70, 83.675)) if mm(gnd.GetStart().y) < 83 else gnd.SetEnd(V(117.70, 83.675))
    v33 = find_track(board, "+3V3", (119.40, 81.125), (117.70, 81.125))
    if mm(v33.GetStart().x) < mm(v33.GetEnd().x):
        v33.SetStart(V(118.70, mm(v33.GetEnd().y)))
    else:
        v33.SetEnd(V(118.70, mm(v33.GetStart().y)))
    track(board, V(118.70, 81.125), V(117.70, 82.125), v33)
    n = drop_teardrops_at(board, [V(117.70, 82.675), V(117.70, 81.125)])
    print(f"top rows: {', '.join(EYE_TOP)} at y {EYE_TOP_Y}; C210 1 mm down ({n} teardrops at its old pads dropped)")


def stage(board):
    import r2_blocks as RB
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    if at(fps["U501"], (STAGE_FROM[0] + STAGE_DX, STAGE_FROM[1])):
        sys.exit("--stage: done already")
    if not at(fps["U501"], STAGE_FROM):
        sys.exit("--stage: U501 is not on its spot of 594f2ef")
    parts = [fps[r] for r in RB.TI + RB.OURS if r in fps and 57 < mm(fps[r].GetPosition().x) < 143]
    nets = {p.GetNetCode() for f in parts for p in f.Pads()} - {0}
    box = box_of(parts)
    found = classify(board, parts, box, nets)
    if found["bridge"]:
        sys.exit(f"--stage: {len(found['bridge'])} item(s) join the stage to another part")
    copper = found["block"] + found["free"]
    if any(not all(box.contains(p) for p in ends(t)) for t in copper):
        sys.exit("--stage: some of the stage's copper leaves its box")
    delta = V(STAGE_DX, 0)
    shift(parts, copper, delta)
    n = teardrops_with(board, box, nets, delta, found["foreign"])
    gone = 0
    for t in list(board.GetTracks()):
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND" and \
                min(math.dist((mm(t.GetPosition().x), mm(t.GetPosition().y)), v) for v in CLAMP_VIAS) < 0.01:
            drop(board, t)
            gone += 1
    tp = fps["TP514"]
    before = (mm(tp.GetPosition().x), mm(tp.GetPosition().y))
    clean_spot(board, tp)
    print(f"stage {STAGE_DX:+.1f} mm: {len(parts)} parts, {len(copper)} tracks and vias, {n} teardrops; "
          f"{len(found['foreign'])} items of other parts' copper stay; {gone} clamp ground vias gone; "
          f"TP514 {before} -> ({mm(tp.GetPosition().x):.2f}, {mm(tp.GetPosition().y):.2f})")


def clean_spot(board, fp):
    """The nearest spot (TP_STEP grid) where fp's courtyard keeps TP_GAP from every other courtyard and TP_COPPER from
    other nets' F.Cu tracks and every via."""
    ref = fp.GetReference()
    others = [court(f) for f in board.GetFootprints()
              if f.GetReference() != ref and 57 < mm(f.GetPosition().x) < 143]
    net = fp.Pads()[0].GetNetCode()
    copper = [(t.GetStart(), t.GetEnd(), t.GetWidth() // 2) if t.GetClass() != "PCB_VIA" else
              (t.GetPosition(), t.GetPosition(), t.GetWidth(pcbnew.F_Cu) // 2)
              for t in board.GetTracks() if t.GetNetCode() != net and
              (t.GetClass() == "PCB_VIA" or t.GetLayer() == pcbnew.F_Cu)]

    def gap(p, a, e):
        dx, dy = e.x - a.x, e.y - a.y
        L = dx * dx + dy * dy
        u = 0 if L == 0 else max(0, min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L))
        return math.hypot(a.x + u * dx - p.x, a.y + u * dy - p.y)

    p0 = pcbnew.VECTOR2I(fp.GetPosition())
    x0, y0, x1, y1 = court(fp)
    hw, hh, g = (x1 - x0) / 2, (y1 - y0) / 2, MM(TP_GAP)
    for r in range(400):
        for k in range(-r, r + 1):
            for dx, dy in ((k, -r), (k, r), (-r, k), (r, k)):
                q = pcbnew.VECTOR2I(p0.x + MM(TP_STEP) * dx, p0.y + MM(TP_STEP) * dy)
                b = (q.x - hw - g, q.y - hh - g, q.x + hw + g, q.y + hh + g)
                if any(b[0] < o[2] and o[0] < b[2] and b[1] < o[3] and o[1] < b[3] for o in others):
                    continue
                if any(gap(q, a, e) < w + max(hw, hh) + MM(TP_COPPER) for a, e, w in copper):
                    continue
                fp.SetPosition(q)
                return
    sys.exit(f"--stage: no clean spot for {fp.GetReference()}")


def nfc(board):
    import r2_blocks as RB
    import nfc_round_coil as COIL
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    if at(fps["U803"], (NFC_FROM[0] + NFC_DX, NFC_FROM[1])):
        sys.exit("--nfc: done already")
    if not at(fps["U803"], NFC_FROM):
        sys.exit("--nfc: U803 is not on its spot of 594f2ef")
    want = {k: (100.0 + x, 150.0 - z) for k, (x, z) in COIL.FEED_ENDS.items()}
    lib = HERE.parents[1] / "hardware" / "e-inverted-pendulum" / "e-inverted-pendulum.pretty"
    new = pcbnew.FootprintLoad(str(lib), COIL.NAME)
    old = fps["AE801"]
    new.SetPosition(old.GetPosition())
    new.SetOrientation(old.GetOrientation())
    feed = {p.GetNumber(): (mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in new.Pads() if p.GetDrillSizeX() == 0}
    parts = [fps[r] for r in NFC]
    nets = {p.GetNetCode() for f in parts for p in f.Pads()} - {0}
    box = box_of(parts)
    found = classify(board, parts, box, nets)
    if found["foreign"]:
        sys.exit("--nfc: other parts' copper in the NFC copy's box")
    stubs = [t for t in found["free"] if t.GetNetname() == "GND" and
             abs(mm((t.GetPosition() if t.GetClass() == "PCB_VIA" else t.GetStart()).x) - LSE_STUB_X) < 0.01]
    copper = found["block"] + found["bridge"] + [t for t in found["free"] if t not in stubs]
    bridged = {t.GetNetname().rsplit("/", 1)[-1] for t in found["bridge"]}
    if bridged - {"NFC_AC0", "NFC_AC1"}:
        sys.exit(f"--nfc: copper joins the NFC copy to another part on {sorted(bridged)}")
    ends_after = {"1": (107.8 + NFC_DX, 58.9), "2": (107.8 + NFC_DX, 57.6)}
    if any(math.dist(feed[k], ends_after[k]) > 0.01 or math.dist(want[k], ends_after[k]) > 0.01 for k in ends_after):
        sys.exit(f"--nfc: run scripts/nfc_round_coil.py with FEED_ENDS at ST's track ends + {NFC_DX} mm first")
    drop_teardrops_at(board, [p for t in stubs for p in ends(t)], 0.2)
    for t in stubs:
        drop(board, t)
    delta = V(NFC_DX, 0)
    shift(parts, copper, delta)
    n = teardrops_with(board, box, nets, delta)
    # AE801 takes the regenerated footprint; its fields, path, attributes and pad nets stay
    new.SetFPID(old.GetFPID())
    new.SetReference(old.GetReference())
    new.SetValue(old.GetValue())
    for a, c in ((old.Reference(), new.Reference()), (old.Value(), new.Value())):
        c.SetLayer(a.GetLayer())
        c.SetVisible(a.IsVisible())
        c.SetTextSize(a.GetTextSize())
        c.SetTextThickness(a.GetTextThickness())
        c.SetPosition(a.GetPosition())
        c.SetTextAngle(a.GetTextAngle())
    for field in old.GetFields():
        if field.GetName() not in ("Reference", "Value", "Footprint"):
            new.SetField(field.GetName(), field.GetText())
            f = new.GetField(field.GetName())
            f.SetVisible(field.IsVisible())
            f.SetLayer(field.GetLayer())
            f.SetPosition(field.GetPosition())
    new.SetPath(old.GetPath())
    new.SetSheetname(old.GetSheetname())
    new.SetSheetfile(old.GetSheetfile())
    new.SetAttributes(old.GetAttributes())
    pad_net = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    for p in new.Pads():
        p.SetNet(pad_net[p.GetNumber()])
    drop(board, old)
    board.Add(new)
    new.SetLocked(True)
    for z in list(board.Zones()):
        if z.GetIsRuleArea() and z.GetZoneName() in (RB.COIL_AREA, RB.GAP_AREA):
            drop(board, z)
    RB.coil_areas(board, new)
    print(f"NFC copy {NFC_DX:+.1f} mm: {len(parts)} parts, {len(copper)} tracks and vias, {n} teardrops; "
          f"{len(stubs)} LSE-capacitor ground stubs and vias gone; AE801's feed ends at {sorted(feed.values())}")


def caps_back(path):
    import r2_escape as RE
    board = pcbnew.LoadBoard(str(path))
    refs = [r for caps, _, _ in CAPS_PASSES for r in caps]
    if any(board.FindFootprintByReference(r).IsFlipped() for r in refs):
        sys.exit("--caps-back: done already (a part is on the back)")
    RE.use(str(path))

    def keep_clear(add):
        b = pcbnew.LoadBoard(str(path))
        for z in list(b.Zones()):
            if z.GetIsRuleArea() and z.GetZoneName() == EP_KEEP:
                drop(b, z)
        if add:
            ep = next(p for p in b.FindFootprintByReference("U301").Pads() if p.GetNumber() == "69").GetBoundingBox()
            g = MM(EP_GROW)
            z = pcbnew.ZONE(b)
            z.SetIsRuleArea(True)
            z.SetZoneName(EP_KEEP)
            layers = pcbnew.LSET()
            layers.AddLayer(pcbnew.B_Cu)
            z.SetLayerSet(layers)
            o = z.Outline()
            o.NewOutline()
            for x, y in ((ep.GetX() - g, ep.GetY() - g), (ep.GetRight() + g, ep.GetY() - g),
                         (ep.GetRight() + g, ep.GetBottom() + g), (ep.GetX() - g, ep.GetBottom() + g)):
                o.Append(int(x), int(y))
            z.SetDoNotAllowFootprints(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowZoneFills(False)
            b.Add(z)
        pcbnew.SaveBoard(str(path), b)

    for caps, limit, clear in CAPS_PASSES:
        keep_clear(clear)
        RE.CAPS_BACK, RE.CAP_BACK_MAX = caps, limit
        print(f"-- {', '.join(caps)}: within {limit} mm of the pin{', off the exposed pad' if clear else ''}")
        try:
            RE.caps_back()
        except SystemExit as stop:
            if stop.code not in (None, 0, 3):
                raise
    keep_clear(False)
    board = pcbnew.LoadBoard(str(path))
    left = [r for r in refs if not board.FindFootprintByReference(r).IsFlipped()]
    print(f"{len(set(refs)) - len(set(left))} of {len(set(refs))} on the back" + (f"; on top: {left}" if left else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = parser.add_mutually_exclusive_group(required=True)
    for name in ("eyes", "stage", "nfc", "caps-back"):
        steps.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--board", type=pathlib.Path, default=r2_seed.TARGET, help="a copy of r2's board")
    args = parser.parse_args()
    path = args.board.resolve()
    if args.caps_back:
        caps_back(path)
        return
    board = pcbnew.LoadBoard(str(path))
    nets = {t.m_Uuid.AsString(): t.GetNetCode() for t in board.GetTracks()}
    {"eyes": eyes, "stage": stage, "nfc": nfc}[next(k for k in ("eyes", "stage", "nfc") if getattr(args, k))](board)
    save(board, path, nets)


if __name__ == "__main__":
    main()
