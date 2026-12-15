# RF design: a copy of ST's NUCLEO-WB55 RF corner

The radio is chip-down with no certification (D-007). Since D-037 its **whole RF corner is a copy of ST's NUCLEO-WB55
board, MB1355 rev D-01**:
- the RF path and antenna;
- the VDDRF / VDDSMPS decoupling and the SMPS inductors;
- the HSE crystal.

The copy covers schematic values, parts and land patterns, and the copper as ST laid it out. The owner's reason: copy
the manufacturer's proven layout instead of designing our own, to lower the risk. The `rf-layout` skill governs what
the copy does not decide; its sections are cited as rf-layout §n.

## Provenance and licence

- **ST files**, provided by the owner and kept in the gitignored `reference/mb1355/`, never committed (the repository is
  public):

  | File | SHA-256 |
  |---|---|
  | `mb1355_bdp.zip`: Altium projects MB1355C and MB1355D | `ad7be995776e9f944c29ef07bcb9332485e4587c921fab62ec7ab5afaca39811` |
  | `mb1355_bom.zip`: C02 and D01 BOMs | `5ce83a5293de09aaa038f3d7e7bf76d534de2dc20eeb9228fb7f1be404a95dc0` |
  | `mb1355-wb55rg-d01_schematic.pdf` | `ba5a0e923b8c7be2b7bbff5ed9b2aba39222fa39b449c3b1ae075841b3643a88` |

- **Licence:** the files come under ST's **Open Platform License Agreement** (www.st.com/opla).
  - Everything derived from them carries "Derived from STMicroelectronics MB1355 rev D-01": the `MB1355_*` footprints,
    `scripts/pcb/mb1355_rf.json` and the values.
  - The OPLA text itself could not be read from this environment (st.com blocks automated access); the owner accepted
    it when downloading.
- **Tools:**
  - `scripts/rf_reference.py` reads `MB1355D/MB1355.PcbDoc` through KiCad 10's Altium importer and writes:
    - `scripts/pcb/mb1355_rf.json`: parts, copper, vias, zones, rule areas, the tab outline and the net map;
    - the `MB1355_*` footprints: ST's land patterns re-centred on their pads, plus the antenna as one custom pad.
  - One-shot scripts pasted the corner onto the board (D-037, D-069, D-075). They, and the other one-shot layout
    scripts this page cites by D-id, are in git history (D-105).

## The circuit

The schematic holds the values, the parts and each part's MB1355 reference: `scripts/schgen/design/rf.py` (sheet 4,
the RF path) and `scripts/schgen/design/mcu.py` (SMPS, HSE, decoupling).
- RF1 → FL401 (MLPF-WB55-01E3: match and low-pass filter, DS12804) → R401 (0 Ω, the conducted-test link) → pi match
  C401 (not fitted) / L401 / C402 → AE401, ST's printed meander antenna (AN3359 type).
- SMPS: VLXSMPS → L302 → L301 → VFBSMPS, in ST's order.
- HSE: Y301, ST's crystal, with no external capacitors (HSETUNE).

**Deliberate differences from MB1355**, each approved by the owner:
- **PCB antenna only (D-038):** MB1355's SMA branch (R13, C39, L4, C40, J2) and its copper are left out. R401 stays in
  the antenna path.
- **SMPS inductors (D-037):** ST's parts are out of stock at JLCPCB. Stocked parts sit on ST's pads; ST's part numbers
  are alternates in `bom/parts.csv`.
- **No LSE (D-082):** the RF wake-up clock is HSE / 1024 (AN5289 Rev 18 p. 47).
- **No shield (D-047):** ST's 17.2 mm brass shield is a custom part. Its clips are not on the board.
- **Vias (D-037, D-134):** ST's vias moved by ≤ 0.045 mm where needed, so each hole keeps JLCPCB's 0.20 mm
  hole-to-copper (ST used down to 0.16 mm). ST's ground vias are 0.45 / 0.30 mm (D-134), at
  ST's centres or up to 0.15 mm off them where DRC needs it.
- **U301's parts on top (D-096):** see "MCU decoupling and SMPS".
- **The RF line (D-094, D-095), the strip pours (D-088), the tab (D-076):** see the sections below.
- **Teardrops (D-110):** the copy carries the board's teardrops, except on the RF_50 nets.

## MCU decoupling and SMPS (D-096)

- **Which caps:** each is required by DS11929 Rev 18 §6.1.6 Fig. 16 or AN5165 Rev 11 Fig. 9. C304 (VBAT) and C317
  (NRST) follow ST (AN5165 Fig. 9; MB1355 C3). VDDUSB has no cap of its own (D-083).
- **Where:** DS11929 asks for the caps "as close as possible to (or below) the appropriate pins on the underside of the
  PCB". The board is assembled on one side (D-096), so they are on top, out of the lanes past the signal pins' tips.
  - Each cap has its own 0.2 mm track from its pin and its own via to its plane (one ground via per part,
    rf-layout §5).
  - R302 (BOOT0 pull-down) is on top too.
- **VDDRF:** pin 33 → C308 → C307. The supply enters at C307 (power enters at the far cap, rf-layout §5), on B.Cu from
  a +3V3 via outside the RF box, 0.5 mm or more from the RF nets. L3 under the RF box is ST's ground, so no +3V3 via
  goes down there.
- **Pin 30:** its track turns away from RF1 and comes no nearer RF1 than the pin's own pad.
- **SMPS:** C309, C314, C318, L301 and L302 are on ST's lands, with ST's copper and ST's two ground vias.
- **Check:** `simulation/smps_loop.py` sums the partial inductances of the SMPS input loop (pin 44 → C318 → ground →
  L2 → pin 42), the same way for ST's board and for ours. The limit is 2.0 nH (AN5165 Rev 11 §5.3.2). The sum ignores
  mutual inductance and puts ST's own loop over the limit, so the verdict is the ratio: the board's loop is smaller
  than ST's. Results: `simulation/REPORT.md` S6, `simulation/results/smps_loop.json`.

## Stack-up and the RF line

- **ST's line:** 0.6 mm on L1 with 0.2 mm gaps, referenced to L3 through a cut-out in L2. Over an uncut L2 the same line
  is far below 50 Ω, which is why ST cuts L2.
- **The board's line (D-094, D-095):** a plain GCPW, 0.3 mm on L1 with ST's 0.2 mm gaps, over L2. It is one straight
  run, FL401 → R401 → C401's pad. The L2 cut-out stays under RF1 and FL401 only, so the chip-side match keeps ST's
  reference. The stack-up stays JLC04161H-7628 (D-008, D-036).
- **Via fence (D-094):** ground vias 0.65 mm off the line, 1.2 mm apart (rf-layout §2: 1–1.3 mm), plus the two vias
  nearest each shunt's ground pad (rf-layout §3).
- **Parasitics:** the pi and R401 sit over L2, so their pads add a small capacitance on RF_MATCH and RF_ANT (D-094).
  Open item 1 tunes it out.
- **Check:** `scripts/gcpw.py` uses the kit's conformal-mapping GCPW model with a thickness correction. Its self-check
  must give ST's DS12804 Fig. 13 line within 3 Ω of 50 Ω. Verdict: the board's line is 49.5 Ω; the fab-tolerance
  corners (**ASSUMPTION**) are in `simulation/results/gcpw.json` (`line`). The model ignores the solder mask, which
  lowers Z0 by about 1–2 Ω.

## Antenna and the tab

- **The tab is the left of two arched ears (D-076, the owner's choice): a deviation from ST's outline.**
  `docs/mechanical.md` gives the ear's shape.
  - Unchanged: the antenna's copper and position, the ground line, the feed and the match.
  - Changed: the FR-4 round the antenna. The ear's edge is farther from the antenna's copper than ST's edge. At the
    top-left corner the ear leaves out a small part of ST's tab, far from the copper.
  - Effect: dielectric beside a printed antenna lowers its resonance (rf-layout §4: a plastic enclosure, 100–200 MHz).
    The shift from this FR-4 is not known. **ASSUMPTION:** C401, L401 and C402 can correct it (open item 12).
  - `EAR_FOOT`, a no-pour rule area, follows ST's board edge at the tab's foot. There the ear's fillet moved the edge
    away, and ST's ground fill would grow without it.
- **Keep-out:** rule area `ANTENNA_TAB` on all four layers: no pour and no vias. It reaches 1 mm over the ear's top and
  0.5 mm past its fillet (D-076). A project DRC rule lets only the antenna feed (RF_ANT) cross it.
- **Near field:** no metal within about 5 mm of the tab. The bumper screws must stay clear of the tab (open item 4).

## Layout rules that come with the copy

- **What is left of the copy (D-046):** no group. ST's parts, tracks and vias stay, unlocked, for the owner to edit.
- **ST's rule areas stay:** the L2 cut-out (under RF1 and FL401 since D-094) and ST's two pad keep-outs. The RF path
  needs them: delete them only with ST's reference in hand. The cut-out is the RF exception to the solid L2 (D-088).
- **ST's strip pours, cut to the RF box (D-088, D-094):** ST's F.Cu, In2.Cu and B.Cu ground pours and the placement
  keep-outs over the strip end at the RF box. Outside the box L2 is the board's GND plane and L3 its power plane
  (D-089); inside, L3 stays ST's ground. No RF_50 pour (D-094).
- **Project DRC rules** (`hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_dru`, D-037, D-046): ST's own
  clearances on the RF, SMPS and HSE nets, C318 and the RF1 fan-out, except to pours, and ST's placement of Y301
  against U301. No DRC exclusions: ST's near-45° bends are exact (D-053).
- **Routing gate:** ST's short sideways jogs at the MCU pins stay as copied, except the upper +3V3 step (D-127). `scripts/gates.py` holds the limits.
  Shorts, clearance and the fab floor are not relaxed.
- **Assembly spacing (D-052):** JLCPCB keeps 0.5 mm between parts. ST packed some parts tighter; they moved, and the
  copied tracks stay on the moved pads. The match's geometry changes by at most 0.1 mm: tune C401 / C402 on the bench
  (open item 1).

## Tuning and test

- **VNA tuning** in the final assembly (battery, motors and wheels fitted), per rf-layout §3. Target SWR ≤ 2 across
  2400–2483.5 MHz.
  - Tune with C401 (not fitted) and C402: the robot's ground plane, battery and motors differ from MB1355's.
  - The match is ST's starting point, not a guarantee for this chassis.
- **Conducted test:** remove R401 and solder a 50 Ω pigtail to its FL401-side pad (RF_50, the lower pad), shield to
  the L1 ground beside it. There is no connector (D-038).

## Open items

1. VNA-tune C401 / C402 on the assembled robot (the copy carries ST's match for MB1355, not for this chassis).
2. The line (D-094): 0.3 / 0.2 mm over L2, 49.5 Ω. Check it with JLCPCB's calculator at order time.
3. Check AN5165 (RF hardware for STM32WB) and AN2867 against the copy once st.com can be read.
4. Owner: keep the bumper screws clear of the tab.

Items 5 to 11 and 13 are closed; git history keeps them.

12. **The ear (D-076).** Measure the antenna's S11 on the first assembled board, before any range test.
    **ASSUMPTION:** the pi network (C401, L401, C402) corrects the shift from the FR-4 round the antenna. If it does
    not, the remedy is ST's outline (D-037).
