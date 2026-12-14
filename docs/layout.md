# PCB layout (Phase 3)

The owner places and routes the board (D-032, D-075). The `.kicad_pcb` is the source of placement.

- Board-wide rules (stack-up, L2 GND, L3 power, vias, teardrops, silkscreen, the three vendor copies and their decided
  exceptions): `AGENTS.md` *Domain* and the D-rows.
- Design frame, outline, chassis and battery: `docs/mechanical.md`.
- Net classes and copper per net: `docs/power-map.md`.
- RF corner: `docs/rf.md`. NFC coil: `docs/nfc.md`. Motor-driver stage: `docs/drive.md`.
- Skills: `power-pcb-layout`, `pcb-design-rules`, `rf-layout`, `interface-layout`.

Parts not yet placed wait beside the board. The project library has `MountingHole_M3_NPTH_KeepOut7mm` and
`..._M2_..._KeepOut5.5mm` for more holes. `python3 scripts/pcb/render.py` renders the board and the parts beside it.

## Board

| Item | Rule | Source |
|---|---|---|
| Stack-up | JLC04161H-7628, 1.6 mm: `scripts/pcb/common.py` STACKUP | D-008 |
| Layers | L1 parts, RF, short power pours, GND fill. L2 and L3: `AGENTS.md` *Domain*. L4 signals + GND fill | D-088, D-089, D-122 |
| Fab rules | The JLCPCB profile of `pcb-design-rules` (`pcb_rules.py apply`) | D-036 |
| Silkscreen | The title block on the bracket strip's front (`scripts/title_block.py`). Otherwise only the test pads' net names: 1.0 mm text, 0.15 mm line (JLCPCB's minimum), clear of every label, outline, pad, via, body and the edge, 0.5 mm from each other so two names never read as one, next to their pad. Every other part's reference is on F.Fab (the assembly drawing), sized inside the part; nothing on a net tie. Outlines at 0.15 mm, pin-1 marks and J101's polarity stay | D-035, D-041, D-052, D-106, `scripts/pcb/silk.py` |
| Test pads | On a 0.25 mm grid; 0.25 mm courtyard gap; ≥ 0.3 mm to other copper; ≥ 1 mm from the board edge | D-091 |
| Assembly spacing | 0.5 mm between neighbouring parts' pads and bodies (IPC-7351B medium density), 2.5 mm from every part's body to the board edge (JLCPCB assembly terms, DFM items 1 and 3); test pads count as pads, antennas, net ties and holes don't | D-052, `e-inverted-pendulum.assembly.json` (the kit's `place.py gate`) |

## What DRC enforces (rule areas and project rules)

The rule areas are on the board; the owner can move or edit them in KiCad. The project rules are in
`hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_dru`.

| Name | Where | Rule | Why |
|---|---|---|---|
| `ANTENNA_TAB` | MB1355's tab and the left ear over it (D-076), all layers | no vias or pour; only the antenna feed (RF_ANT) may cross it (project rule) | Ground-free antenna tab (D-037, `docs/rf.md`) |
| project rules (D-046) | the MB1355 and BOOST-DRV8711 copies | ST's 0.10 mm on the RF / SMPS / HSE nets and C318, TI's 0.178 mm on DRV_* nets (not to pours); Y301 / Y302 tight placement; the copied 90° corners are DRC exclusions | Vendor geometry kept as copied; anything new is checked in full |
| `NFC_COIL` | The round coil's circle + 0.5 mm and its feed (D-079), all layers | no tracks, vias or pour (the coil footprint excepted) | MB1163 copy (D-039, `docs/nfc.md`) |
| `NFC_POUR_GAP` | A circle of radius 17.7 mm round the coil's centre (D-079), all layers | no vias or pour | ST's pour edge on MB1163; ST's own cluster copper sits in it |
| `BRACKET_STRIP` | bottom 25 mm, front and back | **no footprints** except the bracket holes MB1–MB8 (project rule) | Chassis attachment (D-026) |
| `BRACKET_BASE_CONTACT` | bottom 25 mm, B.Cu | no tracks, vias or pour | The steel bracket base sits on the back |
| `BATTERY_BACK` | the battery on the back (`scripts/pcb/common.py` BATTERY), B.Cu; not on the board now (open item 6) | **no through-hole pins** (project rule; NPTH holes allowed), except J601 / J602 / J101 over the cradle's relief | The battery lies on the back (D-025, D-044, D-047) |
| project rule | RF1 net | 0.104 mm clearance | MB1355's 0.265 mm fan-out from pin 31 between the 0.4 mm-pitch pins |
| project rule | NPTH holes | 0.5 mm hole-to-copper | Screw threads touch the hole wall |
| project rule | silkscreen outlines of two parts | may sit closer than 0.15 mm, never overlap; labels keep 0.15 mm to everything (silk checks are errors) | JLCPCB gives no silk-to-silk figure; KiCad applies its silk-to-pad 0.15 mm to both (D-041) |

## After placing

1. Save in KiCad, then lock the parts you consider fixed. They become the anchors for routing (`power-pcb-layout` §1).
   The scripts lock nothing (D-045). The three copies are not groups (D-046): every part, track and via selects on
   its own.
2. Re-sync and check. The kit's `sync.py` updates the board from the schematic; `place.py gate` checks JLCPCB's
   assembly spacing (`AGENTS.md`, *Build*).
3. Lay the silkscreen labels out (D-041, D-052):

   ```bash
   python3 scripts/pcb/silk.py
   ```

   Clean test-pad names stay; the others move next to their pad; references go to F.Fab. `--check` reports without a
   change; `--relayout` lays every name out again.

4. Check and render:

   ```bash
   kicad-cli pcb drc --schematic-parity --severity-all hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb
   python3 scripts/pcb/render.py
   ```

5. Then the rest of Phase 3 (`docs/plan.md`): support placement round the anchors, power copper, critical routes, the
   rest of the routing, fills, DRC and fab outputs.

## Open items

1. STDC14 (J301) uses KiCad's generic `PinHeader_2x07_P1.27mm_Vertical_SMD`. The LCSC datasheet for C5307809 is Samtec's
   through-hole catalogue page, with no SMD land pattern. Check against Samtec's FTSH-1xx-01-xxx-DV-K footprint drawing.
2. MG310 cable: confirm that its pin 1 (M−) lands on the board socket's pin 1.
3. Bracket: which hole pattern carries the screws (both are drilled), and the 18 mm axis-to-base dimension.
4. NFC coil tuning and read-range check on the assembled robot (`docs/nfc.md`).
5. 3D models are not installed in this environment, so the 3D render shows pads only.
6. `BATTERY_BACK` is not on the board (since 3c28a39); the project rule still reads it.
7. The placement gate does not check the power entry's 89 unclassified parts (D-107).
