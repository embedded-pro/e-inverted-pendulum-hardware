# NFC tag and I2C EEPROM

Both sit on I2C3 (PC0 SCL, PC1 SDA since D-087) with the Qwiic connector (D-031, D-039). The existing 2.2 kΩ pull-ups serve the
whole bus.

Since D-039 the **NFC corner is a copy of ST's X-NUCLEO-NFC01A1, board MB1163 rev C-01**. The copy covers:
- the tag, an M24SR64-Y;
- its ANT14 printed coil and tuning capacitors;
- its supply filter and pull-ups;
- ST's copper.

The owner's reason, as for the RF corner (D-037): follow the manufacturer's proven design instead of our own coil.

**On r2 the coil is ours (D-079).** The owner asked for a round coil in the right ear, to make room on the board.
The copy still covers the tag, its capacitors, its supply filter, its pull-ups and ST's copper. ANT14 stays on rev A.
See "Coil on r2" below.

| Device | Part (LCSC) | I2C address (7-bit) | Other pins | Source |
|---|---|---|---|---|
| EEPROM 64 Kbit | M24C64-RMN6TP (C79988) | 0x50 (E2..E0 = 0) | WC low: writes enabled | DocID16891 Rev 33, Fig. 2, s2.3–2.4 |
| NFC tag, NFC Forum Type 4 (ISO 14443-A), 64 Kbit | M24SR64-YMN6T/2 (C222221) | 0x56 (device select 1010110x) | GPO (open drain) → PA2 / EXTI2, 20 kΩ pull-up; RF disable ← PC13 (D-087), 30 kΩ pull-down | DocID023790 Rev 20, Table 1, s2.6–2.7, Table 80 |

External Qwiic devices must avoid 0x50 and 0x56.

**Bus loading.** Estimated bus capacitance is about 85 pF, below the 100 pF behind the 2.2 kΩ choice (SLVA689A window
967–3541 Ω at 400 kHz, `docs/design-calcs.md`).
- **ASSUMPTION:**
  - ≤ 10 pF per IC pin (MCU, EEPROM, NFC tag, ESD);
  - about 1 pF/cm over 15 cm of trace;
  - 30 pF for one Qwiic device with its cable.
- ST's own I2C pull-ups (R6 / R7 4k7) are copied as not fitted. Fitted, they would put 1.5 kΩ on the bus, still inside
  the window, but our 2.2 kΩ is the designed value.

## Provenance and licence

- **ST files**, uploaded by the owner and kept in the gitignored `reference/mb1163/`, never committed:

  | File | SHA-256 |
  |---|---|
  | `x-nucleo-nfc01a1_schematics.pdf` (MB1163 C-01) | `7847ac9166e011135a44ab7c49e325dd29b03b6b2674857e1f1517fd5f0fbc21` |
  | `x-nucleo-nfc01a1_gerbers.zip`: Gerbers, Excellon, pick-and-place, DRC rules | `a1fbee6806458fa21c830397e475ed1c2d07690f5868330554a49dbe14eca247` |

- **Licence:** ST's Open Platform License Agreement (www.st.com/opla), as for MB1355 (`docs/rf.md`). Everything derived
  carries "Derived from STMicroelectronics MB1163 rev C-01 (X-NUCLEO-NFC01A1)":
  - the `MB1163_*` footprints;
  - `scripts/pcb/mb1163_nfc.json`.
- **Tools:**
  - `scripts/nfc_reference.py` reads ST's Gerbers, drill file and pick-and-place directly; there is no Altium project
    for this board.
    - Nets come from copper connectivity, named from ST's schematic.
    - The script fails if a copper island would need two nets, if a pad's net differs from ST's schematic, or if the coil
      is not one path from AC0 to AC1.
  - `scripts/pcb/nfc_block.py --apply` pasted the corner once, as a group "MB1163 NFC corner" (ungrouped since D-046).
  - `scripts/nfc_coil.py` checks the coil (below).

## The circuit (MB1163 C-01 sheet 1)

| Ours | MB1163 | Part | Role |
|---|---|---|---|
| U803 | U1 | M24SR64-YMN6T/2 (C222221) | NFC Forum Type 4 tag, I2C |
| AE801 | Antenna1 "ANT14" | printed coil, `MB1163_ANT14`; on r2 `NFC_Coil_Round_26.6mm` (ours, D-079) | 13.56 MHz antenna |
| C820, C819 | C8, C6 | 47 pF C0G 0603 (CL10C470JB8NNNC, C1671) | AC0 / AC1 to GND: 23.5 pF across the coil |
| C822, C821 | C9, C7 | not fitted | tuning spares, AC0 / AC1 to GND |
| C823 | C2 | not fitted | tuning spare across the coil |
| FB801 | L1 | Sunlord GZ2012D601TF (C1017, JLCPCB basic) on ST's 0805 land; ST fits Würth 742792042 (D-103) | VCC ferrite |
| C803, C804, C818 | C3, C4, C5 | 1 µF: a 50 V X7R 1206 ceramic (CL31B105KBHNNNE, C1848, basic) on ST's 293D-A tantalum land (D-102), 100 nF, 100 pF | VCC decoupling (NFC_VCC) |
| R810 | R8 | 20 kΩ | GPO pull-up (> 4.7 kΩ required, DocID023790 Table 1 note 1) |
| R804 | R9 | 30 kΩ | RF disable pull-down: RF on while the MCU is in reset (DocID023790 s2.6) |
| R805, R806 | R6, R7 | 4.7 kΩ, not fitted | ST's I2C pull-ups |

**Not copied:**
- the Arduino headers, LED1–LED3 and R1–R4;
- R5, the 0 Ω that routes RF disable to the headers;
- ST's routing from the cluster out to the headers.

**Host pins:**
- ST drove RF disable from PA7, our LED data line until D-087, so ours was on PA3 and is on **PC13** since D-087 (off
  U301's antenna side; a static level, within DS11929 Rev 18 Table 16 note 1).
- GPO stays on PA2.

## Coil: ANT14 (`scripts/nfc_coil.py`)

| Item | Value | Source |
|---|---|---|
| Geometry | 31.0 × 30.0 mm, 0.6 mm tracks at 1.2 mm pitch; about 4 turns on F.Cu spiralling in, a layer change, 3.5 turns on B.Cu spiralling out, wound the same way | `mb1163_nfc.json` |
| Inductance on MB1163 (2-layer 1.6 mm) | **2.295 µH** (Greenhouse, segments walked AC0 → AC1, B.Cu at 1.565 mm) | `nfc_coil.py` |
| Inductance on ours (JLC04161H-7628) | **2.298 µH** (B.Cu at 1.551 mm) | `nfc_coil.py` |
| Capacitance across the coil | C_TUN 25 pF typ (22.5–27.5) + C819 / C820 in series 23.5 pF + 1 pF pads (**ASSUMPTION**) | DocID023790 Rev 20; MB1163 schematic |
| f0 | **14.9 MHz** on both boards (14.6–15.3 over C_TUN); ours vs ST's −0.05 % | `nfc_coil.py` |
| Method check | Greenhouse vs modified Wheeler on a regular 4-turn spiral of ANT14's outline: +3.2 % | `nfc_coil.py` |

**What the numbers say:**
- **The copy keeps ST's tuning.** Our stack-up moves f0 by −0.05 %, because our outer copper layers sit 1.551 mm apart
  against ST's 1.565 mm.
- **The calculated f0 sits about 10 % above 13.56 MHz.** This calculation has two limits:
  - It doesn't include the capacitance between the stacked F.Cu and B.Cu spirals. Their overlap is roughly 6 pF in
    parallel-plate terms; part of it appears across the terminals and lowers f0.
  - ST's files don't state ST's target. Tags are often tuned above the carrier, because a reader's antenna pulls them
    down.
- **So measure before changing anything.**
  - To bring the calculated f0 to 13.56 MHz would take about +10.5 pF across the coil (C823), or about 21 pF on each of
    C821 / C822.
  - Fit these only after a loop-probe / VNA measurement or a phone read-range check.

## Coil on r2: round, 26.6 mm (`scripts/nfc_round_coil.py`, D-079)

| Item | Value | Source |
|---|---|---|
| Geometry | Outer diameter 26.6 mm; 4 turns on F.Cu and 4 on B.Cu, wound the same way; 0.4 mm track, 0.4 mm gap; mean radii 12.9 to 10.5 mm; each turn is two half circles | `nfc_round_coil.py` |
| Layer changes | Two plated holes, 0.6 mm pad / 0.3 mm drill: one 0.5 mm inside the inner turn, one 1.0 mm outside the outer turn | `nfc_round_coil.py` |
| Feed | Two 0.4 mm tracks on F.Cu, in the footprint: 6.8 mm long, 1.57 mm apart, 7.5 nH (10.5 mm and 11.8 nH before D-086) | `nfc_round_coil.py` |
| Inductance (JLC04161H-7628, copper 1.551 mm apart) | **2.308 µH** with the feed (ANT14: 2.298 µH) | `nfc_round_coil.py` |
| Capacitance across the coil | As ANT14's row above: 49.5 pF typ | `nfc_coil.py` |
| f0 | **14.89 MHz** (14.53–15.28 over C_TUN); ANT14 14.92 MHz, −0.2 % | `nfc_round_coil.py` |
| Method check, one layer | Coaxial rings 0.702 µH, current sheet 0.712 µH: −1.4 % | `nfc_round_coil.py` |
| Outline area | 556 mm², 60 % of ANT14's 930 mm²; turns × area 3 461 mm² | `nfc_round_coil.py` |

**Method.** Each turn is a ring at its mean radius.
- Mutual inductance between two rings: Maxwell's formula for coaxial circles, with elliptic integrals.
- Self-inductance of a ring: the same formula at the track's geometric mean distance (Grover, *Inductance
  Calculations*, 1946).
- The check uses Mohan's current-sheet formula for a circular spiral (IEEE JSSC 34(10), 1999).
- The results are in `simulation/results/nfc_round_coil.json`.

**What the numbers say:**
- **ST's capacitors stay.** The inductance is 0.4 % above ANT14's, so f0 moves by −0.2 %.
  - The field-solver check (next section) gives the other sign: f0 0.98 % above ANT14's on MB1163. Both figures are
    inside the 2 % limit.
- **The tuning is calculated, not proven.** ANT14 on MB1163 is ST's tested design; this coil is not.
  - The calculation leaves out the capacitance between the stacked spirals, as ANT14's does.
  - To bring the calculated f0 to 13.56 MHz would take about +10.1 pF across the coil (C823), or about 20.2 pF on each
    of C821 / C822. Fit these only after a measurement.
- **Expect a shorter read range.** The coil's outline is 60 % of ANT14's (**ASSUMPTION**: the range is not calculated
  and not measured).

## Field-solver check of r2's coil (`scripts/nfc_field.py`)

The section above takes the coil alone, with uniform current. This check solves the coil's copper as it is on r2's
board, at 13.56 MHz, alone and with the copper and the parts round it. It solves ANT14 the same way. The results are
in `simulation/results/nfc_field.json`.

**Solver.** `scripts/peec.py`, our own: straight copper bars, their partial inductances, loop analysis, numpy.
- A track is a row of bars. Each bar is split across its width into 5 strips, so the current can crowd at the edges.
- A copper sheet is a grid of bars one cell wide. A floating sheet, plate or ring gets its own current loops.
- Formulas: two parallel tapes in closed form (Ruehli, IBM J. Res. Develop. 16(5), 1972; Hoer and Love, J. Res. NBS
  69C(2), 1965); other pairs by the Neumann integral of their centre lines.
- **It is not FastHenry.** The plan named FastHenry 3.0wr. This session's permission check refused its build, twice,
  so it was not built. No third-party code confirms these numbers: the tests below are the only gate (open item 14).

**Known-answer tests.** No case runs before all of them pass.

| Test | Solver | Reference | Error | Limit |
|---|---|---|---|---|
| Two coaxial rings, radii 12.9 and 12.1 mm, 1.551 mm apart: mutual inductance | 32.363 nH | 32.364 nH (Maxwell) | −0.00 % | 1 % |
| The 12.9 mm ring: self-inductance | 107.010 nH | 106.992 nH (µ0 a (ln(8a / GMD) − 2)) | +0.02 % | 1 % |
| A 10.5 mm ring inside a floating closed 14 mm ring | 58.057 nH | 57.935 nH (the two rings' L, M and R) | +0.21 % | 1 % |
| The same, against a two-port run with the outer ring cut | 58.057 nH | 58.057 nH (Z11 − Z12 Z21 / Z22) | −0.00 % | 1 % |
| What a floating 48 mm copper plane takes off a 6 mm ring 4 mm over it | −1.883 nH | −1.874 nH (the ring's image) | +0.48 % | 3 % |
| A 31 × 30 mm rectangle of 0.6 mm track: ANT14's outline, width and square corners | 112.350 nH | 112.141 nH (its sides as straight filaments, Rosa 1908) | +0.19 % | 1 % |
| The round coil alone, uniform current | 2.2971 µH | 2.3120 µH (the ring model above) | −0.64 % | 5 % |
| ANT14 alone, uniform current | 2.3338 µH | 2.2977 µH (Greenhouse) | +1.57 % | 5 % |

The last two also prove the winding sense. A B.Cu spiral wound against the F.Cu one would give about 0.5 µH
(derived: one layer is 0.702 µH, both are 2.300 µH without the feed).

**Model.**
- Round coil: AE801's arcs and lines on F.Cu and B.Cu, read from r2's board. Arcs are 1.5 mm chords. The two plated
  holes join the layers. The port is at the two pads.
- ANT14: `scripts/pcb/mb1163_nfc.json`, its runs in 3 mm pieces.
- Copper heights and thicknesses: `scripts/pcb/board.py`, `STACKUP`. Copper 5.8e7 S/m.
- Sheets: cell 1.5 mm, inside a window 40 mm each way from the coil's centre. The layers are not tied to each other.
- Parts: a copper plate of the body's F.Fab outline at half the body's height. SW101 5.0 mm (**ASSUMPTION**),
  U201 0.6 mm, L201 3.0 mm (datasheets).
- Battery: a copper plate of its outline, 1.0 mm under B.Cu (**ASSUMPTION**).
- The script reads r2's board. It writes nothing to it.

**Cases at 13.56 MHz.** f0 is with 49.5 pF across the coil, as in the sections above.

| Case | Coil | Round it | L (µH) | L against the coil alone | R (Ω) | Q | f0 (MHz) |
|---|---|---|---|---|---|---|---|
| R0 | round | nothing | 2.2703 | | 1.28 | 151 | 15.01 |
| R1 | round | r2's filled pours as they are today (ST's four in the RF strip; the owner's six of 594f2ef, the L2 ground among them) | 2.2628 | −0.33 % | 1.29 | 150 | 15.04 |
| R2 | round | copper on all four layers, everywhere outside `NFC_POUR_GAP` | 2.2597 | −0.47 % | 1.28 | 150 | 15.05 |
| R3 | round | SW101 | 2.2702 | −0.003 % | 1.28 | 151 | 15.01 |
| R4 | round | the buck (U201, L201) | 2.2703 | −0.000 % | 1.28 | 151 | 15.01 |
| R5 | round | the battery | 2.2702 | −0.003 % | 1.28 | 151 | 15.01 |
| **R6** | round | R2 + R3 + R4 + R5 | **2.2597** | −0.47 % | 1.28 | 150 | **15.05** |
| A0 ours | ANT14 | nothing, on our stack-up | 2.3065 | +0.10 % | 0.98 | 200 | 14.90 |
| A0 | ANT14 | nothing, on MB1163 | 2.3042 | | 0.98 | 199 | 14.90 |
| **A1** | ANT14 | ST's ground pours on MB1163: ST's tested design | **2.3041** | −0.004 % | 0.98 | 199 | **14.90** |

Over C_TUN's range f0 is 14.68 to 15.44 MHz for R6 and 14.54 to 15.29 MHz for A1.

**Convergence.** Each case ran again with one setting finer at a time: chords 0.75 mm, 7 strips, cell 1.0 mm, part
cell 0.35 mm, window 55 mm, twice the integration points. The largest change of L is 0.105 % (R2 and R6, cell).
The limit is 1 %.

**What the numbers say:**
- **No action, by the limit this document uses.** f0 of R6 is 15.049 MHz and f0 of A1 is 14.903 MHz: +0.98 %,
  limit 2 %. ST's capacitors stay.
- **The margin is thin when the capacitance between the stacked spirals counts.**
  - Estimate, parallel plates, a third of it at the terminals: 0.58 pF for the round coil (66 mm² of overlap),
    1.59 pF for ANT14 (183 mm²). ANT14's tracks are wider.
  - With it, f0 is 14.961 MHz for R6 and 14.669 MHz for A1: **+1.99 %**.
  - +0.97 pF across the coil (C823) would bring R6 to A1 without that estimate; about twice that with it. Fit
    nothing before the measurement (open item 9).
- **The round coil's inductance is under ANT14's, not over it.** Alone: 2.270 µH against 2.304 µH, −1.5 %. The
  formulas gave +0.4 %. Each formula is within 1.6 % of the solver, with opposite signs (the tests' last two rows).
- **Today's copper takes 0.33 % off L** (f0 +0.17 %): the owner's pours of 594f2ef, the L2 ground plane among them,
  reach `NFC_POUR_GAP` (−0.002 % with ST's five pours alone, before).
- **Pours up to `NFC_POUR_GAP` on all four layers take 0.47 % off L** (f0 +0.23 %). This is the most the rule areas
  allow. The pours make a C, open at the right edge and at the arch, not a ring.
- **A closed ring would not be harmless.** A closed 0.2 mm track 1 mm outside the coil's copper takes 20.2 % off L and
  adds 1.0 Ω (what-if, not on r2). The rule areas do not forbid such a track (open item 15).
- **SW101, the buck and the battery, as conductors: under 0.01 % each** (since 594f2ef SW101's pins are 10.96 mm from
  the coil's copper, the buck's U201 37.6 mm and L201 31.7 mm).
  - SW101's plate on the board: −0.003 %. At the top of its body: −0.002 %. With steel's surface resistance: −0.002 %
    and +0.002 Ω.
  - The battery's foil 0.1 mm under B.Cu, not 1.0 mm: −0.003 %. The battery's edge is 17.7 mm from the coil.
- **Since D-100 SW101 is a KMR2 push button, not the slide switch: the SW101 cases above and below are a record of the
  slide switch. The button's spot is the owner's; re-run `scripts/nfc_field.py` once it is placed.**
- **SW101's steel shell as a magnetic body can only raise L.**
  - Upper bound: ΔL ≤ µ0 (V / N) (H / I)², with the body's volume V, its smallest demagnetising factor N (Aharoni,
    J. Appl. Phys. 83(6), 1998) and the coil's largest field H in the body.
  - SW101: at most +2.9 nH (+0.13 %); with the rms field in the body, +0.7 nH. L201's ferrite: under 0.01 nH.
  - With the whole bound, f0 of R6 against A1 is +0.91 % (+1.92 % with the stacked spirals' capacitance).
- **By this method too, the calculated f0 is about 10 % above the carrier.** R6 at 13.56 MHz would take +11.46 pF
  across the coil. The reasons under "Coil: ANT14" hold: measure first.

**Limits:**
- **Our own solver.** See "Solver" above. The tests cover rings, a rectangle and a plane, to 1 % and 3 %. The whole
  ANT14 is tested against Greenhouse only, to 5 %.
- **R is a floor and Q a ceiling.** With 7 strips R is 3.5 % (round) and 11.9 % (ANT14) higher than with 5: the strips
  do not resolve the edge crowding. The model has no skin effect through the copper's thickness. L moves by under
  0.04 %.
- **No capacitance in the solver.** The stacked spirals' estimate has no fringing: a lower bound (**ASSUMPTION**).
- **No magnetic material in the solver.** The bound above covers it.
- **No reader, no tag chip, no switching noise.** The read range and the buck's noise in the tag are not covered.
- **A1 is MB1163 alone**, without the Nucleo board under ST's shield (**ASSUMPTION**).

## Layout

- **r2 since D-078 and D-079.** The items below describe rev A and r2 up to D-077. On r2 now:
  - AE801 is the round coil, centred at (+27.195, 106.0) on the right ear's axis. Its ring spans x +13.9 to +40.5
    and z 92.7 to 119.3: 2.0 mm from the right edge (**ASSUMPTION**, as ANT14's 2 mm) and 2.4 mm from the ear's arch.
  - Since D-086 ST's tag cluster (14 parts and their copper) stands 5.0 mm to the right, as one piece: its tuning
    capacitors touch `NFC_POUR_GAP`. The feed ends on ST's two antenna tracks at (+12.8, 91.1) and (+12.8, 92.4)
    ((+7.8, …) before).
  - `NFC_COIL`: the coil's circle plus 0.5 mm, and the feed from x +13.4 to the ring. No tracks, vias or pour.
  - `NFC_POUR_GAP`: a circle of radius 17.7 mm round the coil's centre (the coil plus ST's 4.4 mm). No pour or vias.
  - The battery's top edge (z 75) is 17.7 mm below the coil (ANT14: 1.5 mm). The right LED ring is out of the gap.
  - Nearest metal, pad copper to the outer turn: SW101's pins 10.96 mm, the buck IC U201 37.6 mm, its inductor L201
    31.7 mm, since the owner's 594f2ef (4.86, 7.4 and 12.4 mm at D-078); ST's C821 4.48 mm (D-086). The 2.4 GHz
    antenna's copper is 30.6 mm away.
  - Both layer changes are plated, as ANT14's are on our boards (see "Deviation" below).
- **What is left of the copy (D-046, owner):** AE801, the 14 cluster parts, ST's 58 tracks and 13 vias; no group and no
  pours, all unlocked. ST's GND pour (F.Cu and B.Cu, cut to the cluster, 0.3 mm clearance) is gone: the owner pours the
  ground, and `NFC_POUR_GAP` still keeps any pour 4.4 mm from the coil. Every reference is on the silkscreen (D-041).
  `nfc_block.py` does nothing once AE801 is on the board.
- **Position:**
  - ST's layout is turned 90° counter-clockwise (a rotation, no mirror; owner, 2026-11-15: D-039's 180°, then 90°
    clockwise). The coil is at the right edge; the tag cluster sits to its left, toward the MCU.
  - The whole group sits 8 mm below the corner (`placement.NFC_DROP`), so the tag clears the RF corner's copper. In the
    corner it overlapped the MCU's VDDA / VREF caps and ST's RF ground-strip vias by 0.65 mm.
  - ANT14 copper spans x 10.5 to 40.5 and z 76.5 to 107.5 (mechanical, `docs/mechanical.md`). That is 2 mm in from the
    right edge (**ASSUMPTION**; ST had ≥ 7.6 mm of bare board around it on a board end).
  - U803 is at (−0.6, 91.6); the cluster spans about x −11 to +8, z 82 to 100.
- **Outline:** right of x +6.1 the top edge is back at z 117.5. x +6.1 is the coil's left edge minus ST's 4.4 mm
  coil-to-pour gap. Between the RF tab and x +6.1 the edge stays on MB1355's step at z 110.02 (D-037). With the coil
  8 mm lower, the strip above it (z 107.5 to 117.5) carries no parts, only the keep-outs.
- **Outline on r2 (D-076):** the right of two arched ears stands over the corner, from x +11.9 to the right edge, with
  its top at z 121.72. Between the ears the edge is at z 110.02. Since D-101 both are 12 mm lower (z 109.72 / 98.02),
  with the coil and the whole NFC corner: every distance here stands.
  - The coil's copper keeps 2.0 mm to the right edge, as before, and 2.58 mm to the ear and the dip.
  - A bare piece of the corner left of the ear is gone: 50 mm², x +6.1 to +15.3, above z 110.02. No copper, no part.
  - `NFC_COIL` and `NFC_POUR_GAP` reach 1 mm over the ear's top: the ear carries no copper.
- **Rule areas** (all four layers, so L2 is open under the coil, the NFC exception to "L2 never cut"):
  - `NFC_COIL`: the coil + 0.5 mm, to the board edges. No tracks, vias or pour; only the coil footprint's own copper.
  - `NFC_POUR_GAP`: the coil + ST's 4.4 mm pour gap (MB1163's pour edge). No pour or vias. ST's own cluster copper sits
    in it, as on MB1163.
- **Clearances:**
  - from metal: the battery's top edge (z 75, on the back) is **1.5 mm** below the coil. That is under the 5 mm this
    doc asked for: accepted by the owner with the 90° turn. Expect more downward detuning; C821–C823 are the spares;
  - from the 2.4 GHz antenna (x ≤ −14.0): ≥ 24.5 mm.
- **DRC and the routing gate:**
  - ST's GND T-branch on B.Cu (from the VSS via to the C6 / C8 ground vias) is a 0.45 / 0.20 mm via at the junction
    since D-053: the two in-line arms went, the branch ends on the via, and ST's B.Cu ground pour (restored, D-053) and
    the L2 plane tie the three vias. ST's near-45° bends are exact; no DRC exclusions are left.
  - The routing gate runs with `--gate track_junctions=1` (and `jogs=4` for MB1355). Shorts, clearance and the fab
    floor are not relaxed.
- **Deviation:** ST's drill file lists ANT14's two layer changes as **non-plated** 0.5 mm holes. A non-plated hole
  would leave the coil open between F.Cu and B.Cu, so ours are plated (0.5 mm drill, 1.27 mm pads, as ST's lands).
- **Open ends closed from ST's reference (D-055, `scripts/pcb/vendor_gaps.py`):** NFC_VCC (C804 → C803 and U803 → FB801,
  which moved 8 mm) and NFC_RF_DIS (U803 → R804, moved 2.2 mm) re-joined at 0.2 mm on F.Cu; one GND via at C803 and
  R804. ST's 4 missing vias are not restored: they led to the Arduino header, which this board does not have.

## Firmware notes (`docs/firmware-interface.md`)

- **Type 4 command set:** the M24SR64-Y is not a plain I2C memory. The host opens an I2C session and selects the NDEF,
  system or CC file, then reads or updates binary. ST's X-CUBE-NFC1 driver is the reference.
- **RF disable (PC13, D-087):** high turns RF off. The 30 kΩ pull-down keeps RF on while the MCU is in reset.
- **GPO (PA2):** delivered as "session opened" (DocID023790 s2.7). It is configured in the system file.

## Open items

1. Measure f0 on the assembled robot (loop probe / VNA) and check the read range with an Android and an iOS phone; fit
   C823 or C821 / C822 only if the measurement asks for it.
2. ST's MB1163 BOM is not in hand. Confirm the 47 pF part (tolerance, dielectric) when it is; ours is C0G ±5%.
3. Owner: route NFC_GPO (PA2), NFC_RF_DIS (PC13), QWIIC_SDA / SCL and +3V3 into the cluster; pour the cluster's ground
   to the board-wide ground.
4. Owner: keep the bumper screws, the battery cradle and any metal out of `NFC_POUR_GAP`.
5. **ASSUMPTION:** the coil's 2 mm from the board edge. Check the phone read range with the bumper fitted.
6. The coil is 1.5 mm above the battery (owner, 2026-11-15). Measure f0 with the battery fitted, not on a bare board.
7. **`NFC_COIL` and `NFC_POUR_GAP` are back on the board (D-053),** with ST's B.Cu ground pour cut to the cluster (ST's
   1.5 mm² F.Cu patch is left out: here it would reach one pad only). C803 is back on ST's land in the cluster (D-051).
8. **The right LED ring's top row (D809–D811, D-050) sits in the 4.4 mm pour gap,** its pads about 1.6 mm below the coil.
   D-039's rule forbids vias and pour there, not pads, and ST's own cluster copper sits in the gap too. Keep the LED
   routing's vias out of it, and measure f0 with the LEDs fitted. Rev A only: on r2 the ring is out of the gap (D-079).

**r2's round coil (D-079).** Items 1, 2, 3 and 4 hold for r2 too. Items 5 to 8 are ANT14's. For r2 add:

9. **The tuning is calculated, by two methods now, not measured** (ring formulas: 14.89 MHz; the filament solver:
   15.05 MHz with the pours and the parts round it). Measure f0 on the first assembled board (loop probe / VNA), with
   the battery fitted, before any range test. Trim with C823 or C821 / C822.
10. **ASSUMPTION:** the read range with 60 % of ANT14's outline area is enough for a phone. Check it with an Android
    and an iOS phone, with the bumper fitted.
11. **ASSUMPTION:** the coil's copper 2.0 mm from the board edge (2.4 mm from the ear's arch).
12. **The buck stands 37.6 mm (U201) and 31.7 mm (L201) from the coil; SW101's pins 10.96 mm** (594f2ef). As
    conductors they move the coil's inductance by under 0.01 % ("Field-solver check"). Two effects stay open: SW101's
    steel as a magnetic body (bound: at most +0.13 % of L) and the buck's switching noise in the tag. Read the tag with the robot
    powered and the motors driven, and compare with the robot off.
13. **The feed pair (6.8 mm since D-086) is unshielded.** Keep other tracks out of `NFC_COIL`; route nothing along the pair.
14. **No independent solver confirms the field check.** FastHenry was not built: the session's permission check
    refused the build. Owner: permit the build for a cross-check, or take item 9's measurement as the check.
15. **Owner: no closed copper loop round the coil.** No guard ring and no track that closes round it: a closed track
    takes 20 % off the inductance. `NFC_COIL` keeps tracks 0.5 mm from the coil; `NFC_POUR_GAP` does not forbid
    tracks.
16. **ASSUMPTIONS of the field check:**
    - plated holes with 0.02 mm of copper (1 mΩ of the coil's resistance);
    - the battery's foil 1.0 mm under B.Cu (the cradle's floor is not drawn yet);
    - MB1163's FR-4 with εr 4.5 (ST gives no value);
    - SW101's shell 5.0 mm high, of low-carbon steel: µr 100, 6e6 S/m;
    - the stacked spirals' capacitance as parallel plates, a third of it at the terminals;
    - A1 without the Nucleo board.
