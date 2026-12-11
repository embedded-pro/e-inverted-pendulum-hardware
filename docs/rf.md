# RF design: a copy of ST's NUCLEO-WB55 RF corner

The radio is chip-down with no certification (D-007). Since D-037 its **whole RF corner is a copy of ST's NUCLEO-WB55
board, MB1355 rev D-01**:
- the RF path and antenna;
- the VDDRF / VDDSMPS decoupling and the SMPS inductors;
- the HSE and LSE crystals (r2 has no LSE since D-082).

The copy covers schematic values, parts and land patterns, and the copper as ST laid it out. The owner's reason: copy
the manufacturer's proven layout instead of designing our own, to lower the risk. The `rf-layout` skill still governs
what the copy doesn't decide; its sections are cited as rf-layout §n.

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
  - The OPLA text itself couldn't be read from this environment (st.com blocks automated access); the owner accepted it
    when downloading.
- **Tools:**
  - `scripts/rf_reference.py` reads `MB1355D/MB1355.PcbDoc` through KiCad 10's Altium importer and writes:
    - `scripts/pcb/mb1355_rf.json`: parts, copper, vias, zones, rule areas, the tab outline and the net map;
    - the `MB1355_*` footprints: ST's land patterns re-centred on their pads, plus the antenna as one custom pad.
  - `scripts/pcb/rf_block.py --apply` pastes the corner onto our board, once.

## The circuit (MB1355 D-01 sheet 3 and BOM)

| Ours | MB1355 | Part | Role |
|---|---|---|---|
| FL401 | U12 | MLPF-WB55-01E3 (C2651048) | IPD: match + low-pass filter (DS12804) |
| R401 | R5 | 0R 0402, fitted | In the antenna path (ST's switch to the SMA; D-038); on r2 in line above FL401's output (D-094, D-095) |
| C401 | C36 | not fitted | antenna-match shunt; on r2 turned across the RF line's top (D-095) |
| L401 | L3 | 3.6 nH LQG15HS3N6S02D (C19216) | antenna-match series |
| C402 | C37 | 1.2 pF GJM1555C1H1R2WB01D (C76899) | antenna-match shunt |
| AE401 | (copper) | printed meander antenna, ST AN3359 type | `MB1355_Meander_Antenna` |
| L302 → L301 | L5 → L1 | 10 nH → 10 µH | SMPS: VLXSMPS → 10 nH → 10 µH → VFBSMPS (ST's order) |
| C314, C309, C318 | C29, C23, C24 | 4.7 µF, 4.7 µF + 100 nF | VFBSMPS; VDDSMPS |
| C307, C308 | C33, C34 | 100 nF, 100 pF | VDDRF (pin 33) |
| Y301 | X1 | NX2016SA 32 MHz (same part) | HSE, no external caps (HSETUNE) |
| Y302, C315, C316 | X2, C6, C7 | NX2012SA 32.768 kHz + 2 × 6.8 pF | LSE (rev A only; r2 has none, D-082) |
| SC401–SC404 | SC1–SC4 | Harwin S0951-46R clips, not fitted; removed from the board by the owner (D-047) | 17.2 × 17.2 mm shield (custom part) |

**PCB antenna only (D-038):** MB1355's SMA branch (R13, C39, L4, C40, J2) and its copper are left out. R401 stays as
ST laid it out on rev A; on r2 it sits upright at (−19.604, 106.5), in line above FL401's output (D-094, D-095). Its RF_50
pad is where a conducted test attaches (see Tuning and test).

**Deliberate differences from MB1355**, each owner-approved and recorded in D-037:
- **VDDRF caps on top.**
  - ST has C33 / C34 on the bottom under pin 33; this board is top-assembled.
  - C308 (100 pF) sits right above pin 33 (1.8 mm, centre to centre), after removing three of ST's GND vias.
  - C307 (100 nF) sits about 2.8 mm away, at the nearest spot that clears ST's copper.
  - Both are routed by the owner.
- **SMPS inductors:** ST's parts are out of stock at JLCPCB (74479777310A: 2 left; LQP15MN10NG02D: 0).
  - LQM21FN100M80L (10 µH) and LQG15HS10NJ02D (10 nH) sit on ST's pads.
  - ST's part numbers are listed as alternates in `bom/parts.csv`.
- **LSE:** ST's C_L 7 pF crystal (EXS00A-MU00389) isn't stocked. (Rev A; r2 has no LSE: the RF wake-up clock is
  HSE / 1024, AN5289 Rev 18 p. 47, D-082.)
  - NX2012SA STD-MUB-3 (C_L 6 pF, C889705) sits on ST's land with 2 × 6.8 pF (AN2867; ST: 2 × 10 pF).
  - With 10 pF, either stocked variant would pull 30–40 ppm.
- **Shield:** ST's 17.2 mm brass shield is a custom part. The clip pads are copied; the clips and the shield are not
  fitted.
- **Vias:** 60 of ST's vias are moved ≤ 0.045 mm, so that every hole is ≥ 0.20 mm from other-net copper (JLCPCB's
  published floor; ST used down to 0.16 mm).
- **No SMA branch** (D-038): R13 / C39 / L4 / C40 / J2 and their copper are not copied.
- **MCU decoupling on top** (D-038): see below.

## MCU decoupling (D-038)

Values are DS11929 Rev 11 §6.1.6 Fig. 16 (VDD n × 100 nF + 4.7 µF; VDDA 10 nF + 1 µF; VREF+ 100 nF + 1 µF) plus the
Nucleo's VBAT and VDDUSB caps. DS11929 asks for them "as close as possible to (or below) the appropriate pins on the
underside". This board is assembled on top only, so `scripts/pcb/rf_block.py` puts them on top:
- where the Nucleo has the cap on top, at the Nucleo's spot;
- where the Nucleo has it on the bottom, at the nearest top-side spot that clears ST's copper (courtyard and 0.15 mm
  pad clearance), measured centre to pin.

| Ours | Value | Pin | Nucleo (D-01) | Spot on our board |
|---|---|---|---|---|
| C308 | 100 pF | VDDRF 33 | C34, bottom | top, 1.75 mm (three ST GND vias removed, D-037) |
| C307 | 100 nF | VDDRF 33 | C33, bottom | top, 2.10 mm, beside C308 (D-048) |
| C303 | 100 nF | VDD 68 | C18, top | top, 2.26 mm, below the fan-out vias (D-048) |
| C304 | 100 nF | VBAT 1 | C28, top | top, 2.84 mm, below the fan-out vias (D-048) |
| C305 | 100 nF | VDDUSB 55 | C31, top | top, 3.89 mm, below the fan-out vias (D-048) |
| C306 | 4.7 µF | VDD | C17 (100 nF), top | Nucleo spot, 10.7 mm from pin 68, as ST's |
| C301 | 100 nF | VDD 30 | C19 / C20, bottom | top, 2.75 mm |
| C302 | 100 nF | VDD 45 | C19 / C20, bottom | top, 2.20 mm, above the SMPS pins: its +3V3 goes round the VLXSMPS route or through L3 (D-048) |
| C312 | 100 nF | VREF+ 13 | C32, bottom | top, 1.35 mm |
| C313 | 1 µF | VREF+ 13 | — | top, 4.35 mm |
| C310 | 10 nF | VDDA 14 | — | top, 2.90 mm |
| C311 | 1 µF | VDDA 14 | — | top, 4.75 mm |
| FB301 | GZ1608D601TF (BLM18PG221SN1D before D-102) | VDDA 14 | L2 ferrite, bottom | top, 6.00 mm |
| C317 | 100 nF | NRST 8 | C3, bottom | top, 1.95 mm, beside the right-hand fan-out vias (D-048) |

The crystals need nothing added: Y301 (HSE) has no external caps (HSETUNE), and Y302 with C315 / C316 sits on ST's lands
as copied (D-037). Its routing is the owner's.

Since D-048 (`scripts/pcb/mcu_escape.py --decoupling`) the caps the owner had parked (D-047) are back on top, after the
MCU fan-out:
- C309 (VDDSMPS 4.7 µF) on ST's land (MB1355 C23).
- C318 (VDDSMPS 100 nF) 0.05 mm from ST's land (C24): the land itself now touches L302's courtyard, since the owner moved
  L302 (D-047).
- The others at the Nucleo's spot or the nearest free spot (table above, centre to pin).
- While they were placed, the copy's routes the owner took up were kept free: VLXSMPS pin 43 → L302, HSE pins 34 / 35
  → Y301.
- C301, C308, C310–C313 and FB301 stay where the owner placed them.
- Since D-052 every reference is on F.Fab (only test pads' names on the silkscreen), and JLCPCB's 0.5 mm assembly gap
  moved C302 (0.45 mm), C303 (1.4), C307 (1.2, turned), C308 (2.0, turned), C301 (+0.05) and C317 (+0.15): each
  cap's nearest pad is now 1.9–3.6 mm from its pin (C306 10.2 mm, the Nucleo's spot).

## MCU decoupling on r2: on top, out of the pins' lanes (D-096; D-084, D-083 the record)

Each cap in the table above is required: DS11929 Rev 18 §6.1.6 Fig. 16 lists them (VDD n × 100 nF + 4.7 µF; VDDA
10 nF + 1 µF behind the ferrite; VREF+ 100 nF + 1 µF; VDDRF 100 nF + 100 pF), AN5165 Rev 11 Fig. 9 shows the same set,
and two more are ST's: C304 on VBAT (AN5165 Fig. 9, C7–C10) and C317 on NRST (MB1355 C3). The one exception is C305 on
VDDUSB, in neither figure: it is gone (D-083). DS11929 asks for the caps "as close as possible to (or below) the
appropriate pins on the underside of the PCB", and MB1355 has C19, C20, C32, C33, C34, L2 and C3 on its bottom. On r2
(`scripts/pcb/r2_moves.py --caps-back`, D-084) they went to the back; U301's exposed pad was kept clear. Since D-096
(`scripts/pcb/r2_planes.py --top`, the owner's call) they are on top again, at fixed spots 1.9–10.2 mm out, clear of
1.2 mm past the tips of the signal pins 1–17 and 35–68 (the lanes of D-048's two fan-out via rows): each on its own
0.2 mm track from its pin and its own 0.25 / 0.15 mm via to its plane (one ground via per part, rf-layout §5; +3V3 vias
at C302, C306 and FB301). On the right side the owner asked for room to route: there 2 mm or more of F.Cu past
the tips of pins 5–17 is free of parts (R302 across the unused pins 3 / 4, C317 turned flat, the VDDA row 1.5 mm out).
r2 is assembled on one side. Centre to pin:

| Ours | Pin | r2, top (D-048) | r2, back (D-084) | r2, top (D-096, the board) |
|---|---|---|---|---|
| C301 | VDD 30 | 2.52 mm | 0.08 mm, under the pin | 3.30 mm, right of the RF box |
| C302 | VDD 45 (D-096: VDD 30) | 1.97 mm | 0.07 mm, under the pin | 3.97 mm, beside C301 at pin 30, as ST's C19 / C20 (both 1.9–2.0 mm from pin 30 on MB1355) |
| C303 | VDD 68 | 3.73 mm | 0.09 mm, under the pin | 1.99 mm, in the corner past pins 68 and 1 |
| C304 | VBAT 1 | 2.73 mm | 0.90 mm | 1.87 mm |
| C306 | VDD bulk | 10.20 mm | 1.59 mm | 3.45 mm from pin 68 |
| C307 / C308 | VDDRF 33 | 2.82 / 3.59 mm | 0.38 / 1.50 mm | 3.71 / 3.14 mm: pin 33 → C308 (100 pF) → C307 |
| C310 / C311 | VDDA 14 | 3.00 / 7.95 mm | 1.78 / 2.33 mm | 3.84 / 7.90 mm, on a VDDA bus from pins 13 / 14 |
| C312 / C313 | VREF+ 13 | 1.92 / 4.65 mm | 0.10 / 3.90 mm | 5.11 / 6.43 mm, on the same bus |
| C317 | NRST 8 | 1.88 mm | 0.10 mm, under the pin | 3.40 mm, flat across pin 8's row |
| FB301 | VDDA 14 | 6.85 mm | 4.07 mm | 10.23 mm, the bus's far end |

R302 (BOOT0 pull-down) is on top too, 4.04 mm from pin 5, across the rows of the unused pins 3 / 4. VDDRF's supply enters at C307 (power enters the far cap,
rf-layout §5): a +3V3 via beside C307 and 5.82 mm of B.Cu to the +3V3 via at (−22.557, 99.992), kept 0.5 mm from the
RF nets (D-059); L3 under the RF box is ST's ground, so no +3V3 via goes down there. Pin 30's track leaves the pin
straight for 0.27 mm and turns 45° away from RF1: it comes no nearer RF1 than pin 30's pad does (0.16 mm).

C309, C314 and C318 stayed on top on ST's lands under D-084. Under D-090 C309, C314, L301, L302 and R302 went to the
back, at the owner's request (`scripts/pcb/r2_planes.py --back`). C318 went with them and came back (D-093,
`r2_planes.py --c318`) on ST's C24 land with ST's 0.25 mm VDDSMPS track from pin 44 and ST's via beside its +3V3 pad;
its ground pad reached L2 through C309's ground via. Since D-096 (`r2_planes.py --top`) the whole SMPS cluster is on
top on ST's lands: C309, C314, L301 and L302 on C23, C29, L1 and L5, C309 and L301 0.05 mm left and C314 0.05 mm up for
D-052's 0.5 mm; C318 – L302 keep ST's 0.333 mm (lifting L302 puts its SMPS_LX pad on ST's VSSSMPS track). ST's copper
for them is back at ST's 0.1 mm (SMPS_LX, SMPS_MID, VFBSMPS, the 0.5 mm +3V3 from C23 to the VDDSMPS via, VSSSMPS from
C29 to pin 42 and into the exposed pad), with ST's two ground vias: C24's beside C318's ground pad and pin 42's, which
replaces D-092's via 0.13 mm from it. ST draws them 0.3 / 0.2 mm; since D-097 (`scripts/pcb/r2_vias.py --shrink`, the
owner's request for the smallest via everywhere but the power nets) they are 0.25 / 0.15 mm, at the same centres. The
SMPS input loop wants ESL ≤ 2.0 nH (AN5165 Rev 11 §5.3.2); `simulation/smps_loop.py`, the same partial-inductance sum
for every case, closed through pin 42: ST's 3.17 nH, r2's 2.34 nH (0.74 × ST's: our L1-to-L2 is thinner; each of the
two vias 0.12 → 0.13 nH for D-097), D-096's 2.32 nH with ST's via size, D-093's 2.35 nH, C318 on the back 4.51 nH
(1.42 ×). The sum overestimates all of them. With no part on the back the board takes JLCPCB Economic top-side assembly: $160.14 against
$200.74 for Standard both sides, 5 boards (−$40.60, `docs/relayout.md` §6).

## Stack-up and the RF line

| Item | Value | Source |
|---|---|---|
| Our stack-up | JLC04161H-7628, 1.6 mm (unchanged, D-008 / D-036) | JLCPCB |
| MB1355 stack-up | L1 1.6 mil / 18 mil FR-4 Dk 4.2 / L2 1.2 mil / 20 mil Dk 4.4 / L3 / 18 mil / L4 | `MB1355.PcbDoc` |
| RF line (copied, rev A) | 0.6 mm on L1, 0.2 mm gaps to the L1 ground pour | `mb1355_rf.json` |
| Reference plane (rev A) | **L3**: ST cuts L2 out under the line and the match (copied as rule area "MB1355 L2 cut-out"); L3 is ground under the RF strip | `MB1355.PcbDoc` |
| Z0 on MB1355 | 56.3 Ω (corners 51.1–61.5) | `scripts/gcpw.py` |
| Z0 of ST's line on ours (rev A) | 56.9 Ω (corners 51.9–61.9): +0.6 Ω vs ST | `scripts/gcpw.py` |
| Same line over an uncut L2 | 33.9 Ω, which is why the cut-out is part of the copy | `scripts/gcpw.py` |
| **r2's line (D-094, D-095)** | **0.3 mm on L1, 0.2 mm gaps, over L2: 49.5 Ω** (corners 43.1–56.4); 4.05 mm plus R401, one straight run FL401 → R401 → C401's pad; the L2 cut-out stays under RF1 and FL401 only | `scripts/gcpw.py`, `r2_planes.py --rf`, `--rf-straight` |

- **Why our stack-up is close enough:** ST references the line to L3, about 1 mm down, so the line is set mostly by its
  0.2 mm coplanar gaps. Our L1→L3 is 1.29 mm and theirs 0.995 mm.
  - The owner kept JLC04161H-7628 (no stack-up change) after this was found. JLC04161H-2116A, which matches ST's
    0.457 mm L1→L2, would have given 56.6 Ω.
  - The model ignores the solder mask, which lowers both lines by about 1–2 Ω.
- **Impedance-control note for the order:** on rev A the line is not a textbook 50 Ω on L2.
  - Order impedance control only if JLCPCB will hold ST's geometry as drawn (0.6 / 0.2 mm, L1 referenced to L3).
  - Otherwise order without it. The geometry is ST's, and the VNA step covers the residual.
  - r2's line (D-094) is a plain GCPW over L2, 0.3 / 0.2 mm, which JLCPCB's impedance calculator can hold.
- **Calculator check:** `gcpw.py` reproduces ST's DS12804 Fig. 13 line (47.9 Ω, against ~50 Ω expected).

## Antenna and the tab

- **Antenna:** the meander antenna of MB1355 (ST AN3359 type), copied as copper: one custom pad on F.Cu, under solder mask.
- **The tab on r2 is the left of two arched ears (D-076, the owner's choice): a deviation from ST's outline.**
  - The ear spans x −42.5 to −11.9 and rises 11.7 mm above the ground line, to z 121.72 (z 109.72 since D-101 moved
    everything above the bracket strip 12 mm down; the corner's geometry is unchanged). It is three tangent arcs
    (R 10 mm, R 19.13 mm, R 10 mm) and an R 2 mm fillet to the dip (`scripts/pcb/r2_ears.py`).
  - Unchanged: the antenna's copper and position, the ground line (z 109.98), the feed and the match.
  - A no-pour rule area (`EAR_FOOT`) follows ST's board edge at the tab's foot. There the fillet moved the edge
    away, and ST's ground fill would grow by 0.2 mm² per layer without it.
  - Changed: the FR-4 round the antenna. ST's edge is 1.11 mm above the antenna's copper. The ear's edge is 1.51 mm
    away at the nearest point and up to 5.3 mm above it.
  - Right of the antenna every point of ST's tab is inside the ear. At the top-left corner the ear's shoulder leaves
    out 6.2 mm² of ST's tab, 13.8 mm or more from the antenna's copper.
  - Effect: dielectric beside a printed antenna lowers its resonance (rf-layout §4: a plastic enclosure, 100–200 MHz).
    The shift from this FR-4 is not known. **ASSUMPTION:** C401, L401 and C402 can correct it (open item 12).
- **The tab on rev A**, with MB1355's outline copied at our top-left corner (D-037, D-024 amended):
  - 28.5 mm wide, from the left edge to x −14.0, with ST's 45° chamfers;
  - the board edge is 1.1 mm above the antenna;
  - ground starts 7.5 mm down, at z 109.98;
  - right of the tab the top edge steps down to z 110.02, the ground line, as on ST (where ST's edge SMA sits; not
    fitted here, D-038), up to x +6.1, where it rises back to z 117.5 for the MB1163 NFC corner (D-039).
- **Keep-out:** rule area `ANTENNA_TAB` on all four layers: no pour and no vias. On r2 it reaches 1 mm over the
  ear's top and 0.5 mm past its fillet (D-076).
  - A project DRC rule allows only the antenna feed (RF_ANT) to cross it.
  - It replaces the full-width `ANTENNA_KEEPOUT` / `ANTENNA_BASE` band of D-029.
- **Positions:** antenna feed at mechanical (−22.87, 110.26); the MCU centre is at about (−17.6, 97.2).
- **Near field:** no metal within about 5 mm of the tab.
  - The NFC coil (ANT14, x ≥ 10.5, D-039) is ≥ 24.5 mm away from the antenna (x ≤ −14.0). On r2 the round coil
    in the right ear (D-079) is 30.6 mm from the antenna's copper (`scripts/pcb/r2_blocks.py --report`).
  - The battery (top edge z 75, on the back) is ≥ 35 mm below.
  - The bracket holes are at the bottom.
  - The bumper screws must stay clear of the tab (the owner places them).

## Layout rules that come with the copy

- **What is left of the copy (D-046, owner):** no group and no pours. The owner edits it freely.
  - Kept: 34 footprints (U301, the RF-corner parts, the MCU decoupling of D-038), ST's 61 tracks and arcs and 317 vias, all
    unlocked (D-045).
  - Kept, as rule areas: the L2 cut-out under the RF line and ST's two pad keep-outs. The RF line needs them; delete them
    only with ST's reference in hand.
  - ST's pours, removed by D-046, are back since D-053 (`scripts/pcb/pours.py`, ST's polygons and settings): the strip's
    F.Cu ground beside the line (coplanar, GCPW), the In2.Cu ground the line references, the B.Cu ground, and the
    small RF_50 patch between FL401 and R401. ST's In1.Cu ground is the board's L2 plane, with ST's cut-out.
  - `rf_block.py` does nothing once U301 is on the board; `--replace` refuses, since there is no group left.
- **Project DRC rules** (`scripts/pcb/board.py`), scoped by net and reference since D-046:
  - ST's 0.10 mm clearance on the RF nets, the SMPS nets, the HSE nets and C318, except to pours (JLCPCB's floor is
    0.09);
  - ST's tight placement: Y301 against U301, Y302 against SC403;
  - no DRC exclusions: ST's near-45° bends (1–500 nm off) are exact since D-053 (`scripts/pcb/tidy_copper.py`).
  - The RF1 fan-out from pin 31 keeps 0.104 mm between the 0.4 mm-pitch pins.
- **Exception to "L2 is solid GND, never cut"** (CLAUDE.md): only the copied cut-out under the RF line and match; on
  r2 only under RF1 and FL401 (D-094).
- **r2's strip, cut to the RF corridor (D-088):** ST's three strip pours, its L2 cut-out and the placement keep-outs
  over the strip end at x −25.0..−10.66 (`r2_planes.py --strip`); the RF line (x −23.17..−11.69) and its match are
  inside, with the same copper above, beside and under them as before, so Z0 stays 56.9 Ω. 12 GND vias 0.45 / 0.2 mm
  stitch the corridor's new sides, 1.2 mm apart. Outside the corridor L2 is the board's GND plane and L3 its +3V3
  plane (D-089); inside, L3 stays ST's ground.
- **r2's RF path, short and plain (D-094, `r2_planes.py --rf`), the owner's request after a Philips STM32WB55 board with
  fewer vias and less pour between the pad and the antenna:**
  - ST's 0.6 mm line from FL401 ran 6.4 mm right to R401 at (−12.92, 106.77) and back to the pi (15.69 mm). It is
    replaced by 6.62 mm of 0.3 mm line, 0.2 mm gaps, over L2 (49.5 Ω): FL401 → R401, upright at (−17.4, 107.2) → the pi
    node. ST's RF_50 taper pour goes.
  - Ground vias in ST's strip 101 → 29. Kept: the corridor's left edge (D-088), FL401's, those with tracks and the two
    nearest each shunt's ground pad (C401, C402, rf-layout §3). New: a fence of 8 vias 0.3 / 0.2 mm, 0.65 mm off the
    line, 1.2 mm apart (rf-layout §2: 1–1.3 mm).
  - ST's strip pours, keep-outs and L3 ground cut to the RF box, x −25.0..−16.2: 123 → 75 mm² per pour layer, 47 mm²
    freed beside it on each layer (F.Cu and B.Cu free, L2 GND, L3 +3V3). The L2 cut-out 76.8 → 3.5 mm², under RF1 and
    FL401 only: the chip-side match keeps ST's reference.
  - The pi (C401, L401, C402) and R401 now sit over L2: about +0.05 pF per 0402 pad (parallel plate, εr 4.4, 0.21 mm
    against 1.29 mm, no fringing; derived), +0.15 pF on RF_MATCH and +0.10 pF on RF_ANT. Open item 1 tunes it out.
  - **Straight since D-095** (`r2_planes.py --rf-straight`, the owner: "like in the photo"): R401 on FL401's output
    column at (−19.604, 106.5); C401 (not fitted) turned to 0° across the line's top, its pad 1 on ST's pi row where
    ST's 0.6 mm stub from L401 ends, its ground pad to the right with two vias. The line is 4.05 mm of 0.3 mm plus
    R401, no bend (D-094's had four 45° bends, 6.65 mm). Vias in the strip 29 → 24; the RF box ends at x −17.35,
    57 mm² per layer freed beside it.
- **U301 to the planes (D-092, D-096):** 30 GND vias in the exposed pad on D-049's lattice; the back-side decoupling
  joined to its pins and planes through 26 vias (`r2_planes.py --decoupling`), replaced since D-096 by the top-side
  decoupling's own tracks and 17 vias (`r2_planes.py --top`). No +3V3 via enters the RF box: VDDRF is fed by B.Cu
  from C307 (item 11).
- **Routing-quality gate:** ST's routing has four short sideways jogs (0.15–0.23 mm, on VFBSMPS, VDDSMPS and
  OSC32_IN, at the MCU pins). They stay as copied, so the gate is run as
  `pcb_rules.py check --allow-unrouted --gate jogs=4`. Shorts, clearance and the fab floor are not relaxed.
- **Silkscreen:** no references on the silk since D-052, all on F.Fab (the assembly drawing).
- **Assembly spacing (D-052):** JLCPCB assembles to IPC-7351B medium density, so neighbours keep 0.5 mm. ST packed
  some parts tighter; `scripts/pcb/respace.py` nudged them, the copied tracks staying on the moved pads: Y301 0.20 mm
  from U301, C309 0.15 from L301, C315 / C316 0.10 from Y302, L401 0.05 and C401 0.10 along the RF line (C402 stays:
  ST's GND fence via leaves no room), C314 0.05, L301 0.05 and C318 0.35 from L302. The matching network's
  geometry changes by at most 0.1 mm: tune C401 / C402 on the bench (open item 1, already planned).
- **Ground and stitching:**
  - All ground pours are the owner's now (D-046), the RF strip's included; L2 stays cut out under the RF line.
  - Until then DRC lists ST's stitching vias as dangling.

## Tuning and test

- **VNA tuning** in the final assembly (battery, motors and wheels fitted), per rf-layout §3. Target SWR ≤ 2 across
  2400–2483.5 MHz.
  - Tune with C401 (not fitted) and C402 (1.2 pF): the robot's ground plane, battery and motors differ from MB1355's.
  - The match is ST's starting point, not a guarantee for this chassis.
- **Conducted test:** remove R401 and solder a 50 Ω pigtail to its FL401-side pad (RF_50; on r2 the lower pad, D-094),
  shield to the L1 ground beside it. There is no connector since D-038.

## Open items

1. VNA-tune C401 / C402 on the assembled robot (the copy carries ST's match for MB1355, not for this chassis).
2. Rev A: ask JLCPCB whether they hold a non-standard GCPW (0.6 / 0.2 mm referenced to L3) under impedance control; if
   not, order without it. r2 (D-094): 0.3 / 0.2 mm over L2, 49.5 Ω; check it with JLCPCB's calculator at order time.
3. Check AN5165 (RF hardware for STM32WB) and AN2867 against the copy once st.com can be read.
4. Owner: route the decoupling (C301–C313, C317, FB301) to its pins and +3V3, and keep the bumper screws clear of the
   tab. The board-wide ground (L2) is poured (D-053).
5. Check the VDDA / VREF+ caps (4.35–6.0 mm from pins 13 / 14). They are the farthest; unlock the group to bring
   them closer if routing frees a spot.
6. **The L2 cut-out under the RF line is back (D-053),** with the L2 plane and ST's In2.Cu ground under the line, so the
   line references L3 again: 56.9 Ω (`scripts/gcpw.py`); without the cut-out it would be 33.9 Ω.
7. **ST's RF-strip ground field (236 GND vias) was removed by the owner (D-047);** the 54 vias beside the RF line stay.
   A regular 1.2 mm stitching grid replaces the field (128 vias, D-049). The strip's ground pours and `ANTENNA_TAB` are
   back over it (D-053).
8. **The owner's GND via beside RF_50** moved from (−19.30, 105.20) to (−19.39, 105.27) (D-053): it was 0.18 mm
   hole-to-copper from RF_50, under JLCPCB's 0.20 mm.
9. The MCU decoupling is back on the board (D-048). R301 (SPI1 SCK 33 Ω source termination) is placed 6 mm down the
   SCK route from its fan-out via (D-051): route pin 63's via to it first, then on to U702 and U501.
10. U301's exposed pad has its ground vias back: 33 on a 0.8 mm lattice in the paste gaps (D-049), where ST had 50
    irregular ones before the owner removed the field (D-047).
9. **ST's missing routing is back from the reference (D-055, `scripts/pcb/vendor_gaps.py`):** HSE_OUT as drawn; SMPS_LX
   as drawn to a hop onto L302 (moved 0.88 mm); HSE_IN, the OSC32 load caps C315 / C316, SMPS_MID, VFBSMPS and +3V3 on
   U301 pins 44–45 / 1–68 re-joined at ST's widths and 0.1 mm rule, on F.Cu with no via for the crystals and the SMPS
   loop; one GND via at C309, C314, C315, C316 and C318. ST's +3V3 chain from pin 44 to C318 and its VFBSMPS chain now
   cross our MCU fan-out and C302 (D-048) and are not restored; U301's other VDD pins, which ST joins through its own
   planes, are routed in the later passes.
11. **VDDRF on top through ST's strip ground (D-059):** pin 33 to C307 and C307 to C308 run on F.Cu, 0.2 mm (ST's VDD
    stub width), through the strip's F.Cu ground, which flows round them as round ST's own VDDRF stubs; every such hop
    keeps 0.5 mm from RF1 / RF_50 / RF_ANT copper (rf-layout §5). Pin 30 to C301 has no such path (C301 is right of the
    RF1 line, boxed in by the fan-out). ST escapes pin 30 with a 0.64 mm L1 stub to a 0.3 / 0.2 mm via at
    (−19.12, 101.76), 0.2 mm from RF1's copper, then L4 to its bottom-side cap: adding it changes the copy beside RF1,
    so it is the owner's call.
    - The owner chose ST's via (2026-11-16).
    - On r2 it was tried before the fan-out, as `r2_maze.py --pin30` (D-070): ST's three 0.25 mm stub segments and its
      0.3 / 0.2 mm via, from MB1355.PcbDoc, net VDD_MCU.
    - It does not meet our rules beside pin 29 (QWIIC_SDA): the via hole is 0.187 mm from the pad (JLCPCB's 0.2 mm),
      and the stub is 0.098 mm from it (the class's 0.15 mm). ST built to its own 0.1 mm rules, which our
      `.kicad_dru` grants only to the RF, SMPS and HSE nets.
    - So pin 30, pin 33, C301 and C302 stayed open on r2, for the owner.
    - Since D-096 they are joined on top: pin 30 → C301 → C302 on 0.2 mm F.Cu, no via beside pin 29 (C302's +3V3
      via is 3.9 mm from pin 30, right of the RF box); pin 33 → C308 → C307, fed from C307 by B.Cu to a +3V3 via
      outside the box, 0.5 mm off the RF nets.
12. **r2's ear (D-076).** Measure the antenna's S11 on the first assembled board, before any range test.
    **ASSUMPTION:** the pi network (C401, L401, C402) corrects the shift from the FR-4 above the antenna. If it does
    not, the remedy is ST's outline, as on rev A.
13. **Since D-075 r2 holds ST's copper only.** The L2 plane (items 4 and 6), the stitching grid (item 7), U301's pad
    vias (item 10) and D-059's VDDRF hops (item 11) are on rev A, not on r2. The owner's layout puts back what it
    needs. ST's L2 cut-out rule area, the strip's three ground pours and the RF_50 pour are on r2. Since D-088 to D-096
    r2 has its own planes, pad vias, RF line and decoupling routing, and no RF_50 pour.
