# PCB layout (Phase 3): placement brief for the owner

Status: **hand-off (2026-11-13, D-032).** The owner places the components in KiCad. The `.kicad_pcb` is the source of
truth for placement. The one-shot layout scripts that edited it are deleted; git history keeps them (D-105, last at
2e3468c).

**The board.** It took the earlier layout's outline, drawings, rule areas, holes, the owner's anchors and the three
vendor copies (D-066): the MB1355 RF corner (D-037, `docs/rf.md`), the MB1163 NFC corner (D-039) and TI's motor-driver
stage (D-040). Since D-078 and D-079 (2026-12-07):
- the motor-driver stage stands under the MCU: D-078 put the DRV8711 at (−16.35, 40.0), 23.25 mm left of its spot on
  the earlier layout; D-085, D-099 and D-101 moved it since;
- the power column is at the right edge: SW101, the buck and the LDO, the battery entry with J101;
- the NFC coil is round, 26.6 mm, in the right ear (`docs/nfc.md`); `NFC_COIL` and `NFC_POUR_GAP` follow it;
- D-078 parked 20 parts beside the board for the owner and lists them.

Parts not yet placed wait beside the board, among them the battery cradle's holes MC1–MC4 and the bumpers' MH1 / MH2.
Footprints `MountingHole_M3_NPTH_KeepOut7mm` and `..._M2_..._KeepOut5.5mm` are in the project library for more. For an
overview of the board and the parts beside it, run `python3 scripts/pcb/render.py`.

**Sources:**
- `docs/mechanical.md`: coordinates, bracket, battery, mass;
- `docs/rf.md`: 2.4 GHz antenna and RF path;
- `docs/nfc.md`: NFC coil;
- `docs/power-map.md`: net classes and current paths;
- decisions D-025 to D-032;
- the `power-pcb-layout`, `pcb-design-rules`, `rf-layout` and `interface-layout` skills.

## Board

| Item | Value | Source |
|---|---|---|
| Outline | 85 mm wide, two arched ears at the top (D-076, D-101), 122.22 mm tall at their tops, 110.52 mm between them (`docs/mechanical.md`; 134.22 / 122.52 mm before D-101 moved everything above the strip 12 mm down). The earlier layout: 85 mm wide; 130 mm tall at MB1355's antenna tab (top-left, x −42.5 to −14.0) and right of x +6.1 (MB1163 NFC corner), 122.5 mm between them (top edge z 110.02); 1 mm radii on the other corners | D-024, D-037, D-039 |
| Coordinates | Grid origin on the wheel axle at the centre line (x = 0, z = 0); the bottom edge is z −12.5, the ears' tops z 109.72 (D-101; the earlier layout's top edge z 117.5) (KiCad Y = 150 − z) | D-026 |
| Stack-up | JLC04161H-7628: L1 0.035 / 7628 0.2104 / L2 0.0152 / core 1.065 / L3 0.0152 / 7628 0.2104 / L4 0.035 mm | D-008 |
| Layers | L1 parts, RF, short power pours · L2 solid GND, never cut except MB1355's cut-out, under RF1 and FL401 only (D-094) · L3 (D-089, D-107) the +3V3 plane over the board outline with VBAT and +5V islands, ST's GND under the RF box (D-094), no signals (the earlier layout: VBAT/5V0/3V3 pours, slow signals, GND under the RF strip) · L4 signals + GND fill | `docs/plan.md`, D-037 |
| Net classes | The kit's standard set (`pcb-copper`, D-062): PWR_4.2A 2.174 mm (a pour), PWR_2A 0.781, PWR_1A 0.30, PWR_0.6A / PWR_0.2A, SENSE, ANALOG, CLK, GND and SIGNAL at 0.15; RF_50 0.3 over L2 (D-094; MB1355's 0.6 on the earlier layout); clearance 0.15 | `docs/power-map.md` |
| Fab rules | JLCPCB: track / space 0.09, via 0.15 / 0.25, via ring 0.05, PTH ring 0.15, hole-to-hole 0.20 (PTH 0.45), hole-to-copper 0.20 (PTH 0.28), edge 0.20, NPTH ≥ 0.50, silk text ≥ 1.0 / 0.15 mm | D-036, `pcb-design-rules` profiles |
| Silkscreen | The title block on the bracket strip's front: the app's logo, the name, `Rev ${REVISION}` and `${ISSUE_DATE}` in a 38 × 13 mm frame (D-106, `scripts/title_block.py`). Otherwise only the test pads' net names: 1.0 mm text, 0.15 mm line (JLCPCB's minimum), clear of every label, outline, pad, via, body and the edge, 0.5 mm from each other so two names never read as one, next to their pad; every other part's reference is on F.Fab (the assembly drawing), sized inside the part; nothing on a net tie. Outlines at 0.15 mm, pin-1 marks and J101's polarity stay | D-035, D-041, D-052, D-106, `scripts/pcb/silk.py` |
| Assembly spacing | 0.5 mm between neighbouring parts' pads and bodies (IPC-7351B medium density), 2.5 mm from every part's body to the board edge (JLCPCB assembly terms, DFM items 1 and 3); test pads count as pads, antennas, net ties and holes don't | D-052, `e-inverted-pendulum.assembly.json` (the kit's `place.py gate`) |
| Page | A4 (the earlier layout: A3, so its staging area fit on the sheet) | — |

## What DRC enforces (rule areas and project rules)

These are on the board as rule areas (they can be moved or edited in KiCad) and in `hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_dru`.

The board took its rule areas from the earlier layout (D-066). `ANTENNA_TAB`, `NFC_COIL` and `NFC_POUR_GAP` grew over
the ears (D-076); D-079 redrew the NFC pair round the coil.

| Name | Where | Rule | Why |
|---|---|---|---|
| `ANTENNA_TAB` | MB1355's tab and the left ear over it (D-076), all layers; on the earlier layout x −42.5 to −14.0, z 109.98 → top edge | no vias or pour; only the antenna feed (RF_ANT) may cross it (project rule) | Ground-free antenna tab (D-037, `docs/rf.md`) |
| project rules (D-046) | the MB1355 and BOOST-DRV8711 copies | ST's 0.10 mm on the RF / SMPS / HSE nets and C318, TI's 0.178 mm on DRV_* nets (not to pours); Y301 / Y302 tight placement; the copied 90° corners are DRC exclusions | Vendor geometry kept as copied; anything new is checked in full |
| `NFC_COIL` | The round coil's circle + 0.5 mm and its feed (D-079), all layers; on the earlier layout ANT14 + 0.5 mm: x 10.0 → edge, z 76.0 → edge | no tracks, vias or pour (the coil footprint excepted) | MB1163 copy (D-039, `docs/nfc.md`) |
| `NFC_POUR_GAP` | A circle of radius 17.7 mm round the coil's centre (D-079), all layers; on the earlier layout ANT14 + ST's 4.4 mm coil-to-pour gap: x 6.1 → edge, z 72.1 → edge | no vias or pour | ST's pour edge on MB1163; ST's own cluster copper sits in it |
| `BRACKET_STRIP` | bottom 25 mm, front and back | **no footprints** except the bracket holes MB1–MB8 (project rule) | Chassis attachment (D-026) |
| `BRACKET_BASE_CONTACT` | bottom 25 mm, B.Cu | no tracks, vias or pour | The steel bracket base sits on the back |
| `BATTERY_BACK` | x ±38.5, z 39–76 (before D-101), B.Cu. Not on the board since 3c28a39 (D-091 had restored it); the project rule still reads it | **no through-hole pins** (project rule; NPTH holes allowed), except J601 / J602 / J101 over the cradle's relief | The battery lies on the back (D-025, D-044, D-047) |
| project rule | RF1 net | 0.104 mm clearance | MB1355's 0.265 mm fan-out from pin 31 between the 0.4 mm-pitch pins |
| project rule | NPTH holes | 0.5 mm hole-to-copper | Screw threads touch the hole wall |
| project rule | silkscreen outlines of two parts | may sit closer than 0.15 mm, never overlap; labels keep 0.15 mm to everything (silk checks are errors) | JLCPCB gives no silk-to-silk figure; KiCad applies its silk-to-pad 0.15 mm to both (D-041) |

## The earlier layout's placement and routing

The earlier layout pasted the three vendor copies (D-037, D-039, D-040, D-046) and fanned out the MCU (D-048). It
placed the blocks, the support parts and the test pads (D-047, D-049 to D-052) and restored the pours (D-053). Then it
routed in passes and poured the power bus and the ground fills (D-054 to D-061). D-105 deleted it; git history keeps
it, its layout scripts and this file's placement guidance for it (last at 2e3468c).

## After placing

1. Save in KiCad, then lock the parts you consider fixed (they become the anchors for routing; power-pcb-layout §1).
   The scripts lock nothing (D-045), and the three copies are no longer groups (D-046): every part, track and via selects
   on its own.
2. Re-sync and check. The kit's `sync.py` updates the board from the schematic; `place.py gate` checks JLCPCB's assembly
   spacing (`AGENTS.md`, *Build*).

   Lay the silkscreen labels out (D-041, D-052):

   ```bash
   python3 scripts/pcb/silk.py
   ```

   The test pads' names that are clean stay put, the others move next to their pad; references go to F.Fab.
   `python3 scripts/pcb/silk.py --check` reports without changing anything; `--relayout` lays every name out afresh.

   ```bash
   kicad-cli pcb drc --schematic-parity --severity-all hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb
   ```

   ```bash
   python3 scripts/pcb/render.py
   ```

3. Phase 3 steps 4–8 follow: support placement around your anchors, power copper, critical routes, the rest of the
   routing, fills, DRC and fab outputs.

## Previous generated draft (gate A v2, not applied; superseded by the MB1355 RF corner, D-037)

The owner rejected a generated draft placement for the earlier layout at gate A v2. D-105 deleted that layout; git
history keeps the draft's table in this file (last at 2e3468c).

## Open items

1. STDC14 (J301) uses KiCad's generic `PinHeader_2x07_P1.27mm_Vertical_SMD`. The LCSC datasheet for C5307809 is Samtec's
   through-hole catalogue page, with no SMD land pattern. Check against Samtec's FTSH-1xx-01-xxx-DV-K footprint drawing.
2. MG310 cable: confirm that its pin 1 (M−) lands on the board socket's pin 1.
3. Bracket: which hole pattern carries the screws (both are drilled), and the 18 mm axis-to-base dimension.
4. NFC coil tuning and read-range check on the assembled robot (`docs/nfc.md`).
5. 3D models are not installed in this environment, so the 3D render shows pads only.
