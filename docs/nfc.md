# NFC tag and I2C EEPROM

Both sit on I2C3 with the Qwiic connector (D-031, D-039). Pins: `pin-data/pinmap.csv`. Addresses and firmware use:
`docs/firmware-interface.md`. The board's 2.2 kΩ pull-ups serve the whole bus.

**Bus loading:** about 85 pF, below the 100 pF behind the 2.2 kΩ choice (SLVA689A, `docs/design-calcs.md`).
**ASSUMPTION:** ≤ 10 pF per IC pin (MCU, EEPROM, NFC tag, ESD), about 1 pF/cm over 15 cm of trace, 30 pF for one
Qwiic device with its cable. ST's I2C pull-ups (R805 / R806) are not fitted.

Since D-039 the **NFC corner is a copy of ST's X-NUCLEO-NFC01A1, board MB1163 rev C-01**: the M24SR64-Y tag, its tuning
capacitors, supply filter and pull-ups, and ST's copper. The owner's reason, as for the RF corner (D-037): follow the
manufacturer's proven design. **The coil is ours (D-079):** the owner asked for a round coil in the right ear, to make
room on the board. ST's ANT14 coil is its reference.

## Provenance and licence

- **ST files**, uploaded by the owner and kept in the gitignored `reference/mb1163/`, never committed:

  | File | SHA-256 |
  |---|---|
  | `x-nucleo-nfc01a1_schematics.pdf` (MB1163 C-01) | `7847ac9166e011135a44ab7c49e325dd29b03b6b2674857e1f1517fd5f0fbc21` |
  | `x-nucleo-nfc01a1_gerbers.zip`: Gerbers, Excellon, pick-and-place, DRC rules | `a1fbee6806458fa21c830397e475ed1c2d07690f5868330554a49dbe14eca247` |

- **Licence:** ST's Open Platform License Agreement (www.st.com/opla), as for MB1355 (`docs/rf.md`). Everything derived
  carries "Derived from STMicroelectronics MB1163 rev C-01 (X-NUCLEO-NFC01A1)": the `MB1163_*` footprints and
  `scripts/pcb/mb1163_nfc.json`.
- **Tools:**
  - `scripts/nfc_reference.py` reads ST's Gerbers, drill file and pick-and-place directly (there is no Altium project).
    Nets come from copper connectivity, named from ST's schematic. The script fails if a copper island would need two
    nets, if a pad's net differs from ST's schematic, or if the coil is not one path from AC0 to AC1.
  - A one-shot script pasted the corner as a group (D-039; ungrouped since D-046); the board took the copy from there
    (D-069, D-075). The one-shot layout scripts this page cites by D-id are in git history (D-105).

## The circuit (MB1163 C-01 sheet 1)

The schematic holds the values, the parts and each part's MB1163 reference: `scripts/schgen/design/ui.py` (sheet 8).
- U803, the M24SR64-Y, is an NFC Forum Type 4 tag on I2C3.
- AE801, the coil, is across AC0 / AC1. C819 / C820 to GND tune it with the tag's internal C_TUN. C821–C823 are ST's
  trim positions, not fitted.
- FB801, C803, C804 and C818 filter the tag's supply (NFC_VCC).
- R810 pulls GPO up (> 4.7 kΩ, DocID023790 Table 1 note 1). R804 pulls RF disable down, so RF is on while the MCU is in
  reset (s2.6).

**Not copied:** the Arduino headers, LED1–LED3, R1–R4, R5 (RF disable to the headers), and ST's routing and vias out to
the headers.

**Deliberate differences from MB1163:**
- **The coil (D-079):** round, in the right ear.
- **Parts on ST's lands (D-102, D-103):** FB801 and C803 are JLCPCB basic parts.
- **Host pins (D-087):** ST drove RF disable from PA7, our LED data line. Ours is on PC13.
- **NFC power-on (D-100):** the GPO also turns the board on (HW-PWR-008). R810 reaches it through D820.
- **Plated layer changes:** ST's drill file lists ANT14's two layer changes as **non-plated** 0.5 mm holes, which would
  leave the coil open between F.Cu and B.Cu. Ours are plated (D-079).
- **Teardrops (D-110):** the copy carries the board's teardrops.
- **SDA and SCL vias (D-125):** not kept. ST used them to reach its headers.
- **SDA track (D-126):** straight. ST's step at its via is gone.

## Coil: ANT14 (`scripts/nfc_coil.py`)

ST's coil, on the board until D-079: about 4 turns on F.Cu and 3.5 on B.Cu, wound the same way
(`scripts/pcb/mb1163_nfc.json`).

**Method.** Greenhouse's sum (IEEE Trans. PHP-10(2), 1974; the kit's `coil.py`), the coil walked from AC0 to AC1 for
each segment's current direction. Resonance: the tag's C_TUN (25 pF typ, 22.5–27.5 pF, DocID023790 Rev 20), plus
C819 / C820 in series, plus 1 pF of pads (**ASSUMPTION**). Checks: Greenhouse against modified Wheeler (Mohan et al.,
IEEE JSSC 34(10), 1999) on a regular spiral of ANT14's outline, limit 5 %; f0 on our stack-up against MB1163's,
limit 2 %. Results: `simulation/results/nfc_coil.json`.

**Verdict.**
- **The copy keeps ST's tuning on our stack-up** (f0 −0.05 %).
- **The calculated f0 sits about 10 % above 13.56 MHz.** The calculation leaves out the capacitance between the stacked
  spirals; part of it appears across the terminals and lowers f0. ST's files do not state ST's target, and tags are
  often tuned above the carrier, because a reader's antenna pulls them down.
- **So measure before changing anything** (open item 1).

## Round coil, 26.6 mm (`scripts/nfc_round_coil.py`, D-079)

The script holds the geometry, writes the footprint `NFC_Coil_Round_26.6mm` and calculates it.

**Method.** Each turn is a ring at its mean radius: Maxwell's formula for coaxial circles, and the same at the track's
geometric mean distance for self-inductance (Grover, *Inductance Calculations*, 1946). The feed counts. Resonance: as
for ANT14. Checks: one layer against Mohan's current-sheet formula (IEEE JSSC 34(10), 1999), limit 5 % (`CHECK`); f0
against ANT14's on our stack-up, limit 2 % (`MATCH`). Results: `simulation/results/nfc_round_coil.json`.

**Verdict.**
- **Pass: ST's capacitors stay** (f0 −0.2 % from ANT14's).
- **The tuning is calculated, not proven.** ANT14 on MB1163 is ST's tested design; this coil is not.
- **Expect a shorter read range.** The outline is 60 % of ANT14's (**ASSUMPTION**: the range is not calculated and not
  measured).

## Field-solver check of the round coil (`scripts/nfc_field.py`)

The formulas take the coil alone, with uniform current. This check solves the coil's copper on the board at 13.56 MHz,
alone and with the copper and parts round it, and ANT14 the same way.

**Solver:** the kit's `peec.py` (`.claude/skills/rf-layout/scripts/`): partial inductances of straight copper bars,
split into strips so the current can crowd at the edges; loop analysis. **It is not FastHenry:** the plan named
FastHenry 3.0wr, but this session's permission check refused its build, twice. No third-party code confirms the
results (open item 14).

**Gates.** No result unless each known-answer test passes (rings, a shorted ring and a rectangle to 1 %, a plane to
3 %, each whole coil against its formula to 5 %) and each case moves L by less than 1 % with one setting finer.

**Cases:** the round coil alone (R0); with the board's pours (R1); with pours on all four layers up to `NFC_POUR_GAP`
(R2); with SW101, the buck or the battery (R3 to R5); with all of them (R6). ANT14 alone (A0), and with ST's ground
pours on MB1163, ST's tested design (A1). Results: `simulation/results/nfc_field.json`.

**Verdict.**
- **No action:** f0 of R6 is +0.98 % from A1's, limit 2 %. ST's capacitors stay.
- **The margin is thin:** with the stacked spirals' capacitance (an estimate) it is +1.99 %. Fit nothing before the
  measurement (open item 9).
- The copper and parts round the coil change L by less than 0.5 %. The pours make a C, not a ring (open item 15).
- SW101's steel can only raise L; an upper bound (Aharoni, J. Appl. Phys. 83(6), 1998) does not change the verdict.
- The calculated f0 is again about 10 % above the carrier. The reasons under "Coil: ANT14" hold: measure first.

**Limits:** R is a floor and Q a ceiling (no skin effect through the copper). No capacitance or magnetic material in
the solver: the estimate and the bound cover them. No reader, tag chip or switching noise.

## Layout

- **The cluster:** ST's tag cluster stays one piece; ST's copper moves with its parts (D-039, D-086). ST's layout is
  turned 90° counter-clockwise (a rotation, no mirror; owner). The cluster's tuning capacitors touch `NFC_POUR_GAP`
  (D-086).
- **The coil:** AE801 in the right ear, its feed pair in the footprint (D-079, D-086), its copper 2.0 mm from the board
  edge (open item 11).
- **Rule areas**, on all four layers, so L2 is open under the coil (the NFC exception to the solid L2, D-039):
  - `NFC_COIL`: the coil + 0.5 mm, and the feed. No tracks, vias or pour but the coil's own copper.
  - `NFC_POUR_GAP`: the coil + ST's 4.4 mm pour gap (MB1163's pour edge). No pour or vias. ST's cluster copper sits in
    it, as on MB1163.
  - Both reach 1 mm over the ear's top (D-076).
- **Pours:** the board's pours, not ST's, surround the cluster.
- **ST's ground T-branch** on B.Cu ends on a via at the junction (D-053).

## Open items

1. Measure f0 on the assembled robot (loop probe / VNA) and check the read range with an Android and an iOS phone; fit
   C823 or C821 / C822 only if the measurement asks for it.
2. ST's MB1163 BOM is not in hand. Confirm the 47 pF part (tolerance, dielectric) when it is; ours is C0G ±5%.
3. Owner: route NFC_GPO, NFC_RF_DIS, QWIIC_SDA / SCL and +3V3 into the cluster; pour the cluster's ground to the
   board-wide ground.
4. Owner: keep the bumper screws, the battery cradle and any metal out of `NFC_POUR_GAP`.

Items 5 to 8 were ANT14's and closed with it (D-079).

9. **The tuning is calculated, by two methods, not measured.** Measure f0 on the first assembled board (loop probe /
   VNA), with the battery fitted, before any range test. Trim with C823 or C821 / C822.
10. **ASSUMPTION:** the read range with 60 % of ANT14's outline area is enough for a phone. Check it with an Android
    and an iOS phone, with the bumper fitted.
11. **ASSUMPTION:** the coil's copper 2.0 mm from the board edge (2.4 mm from the ear's arch), as ANT14's.
12. **The buck and SW101 near the coil (D-107).** As conductors they move L by less than 0.01 % (field check). Open:
    SW101's steel as a magnetic body (bounded) and the buck's switching noise in the tag. Read the tag with the robot
    powered and the motors driven, and compare with the robot off.
13. **The feed pair is unshielded.** Keep other tracks out of `NFC_COIL`; route nothing along the pair.
14. **No independent solver confirms the field check.** Owner: permit the FastHenry build for a cross-check, or take
    item 9's measurement as the check.
15. **Owner: no closed copper loop round the coil.** No guard ring and no track that closes round it: a closed track
    takes 20 % off the inductance. `NFC_COIL` keeps tracks 0.5 mm from the coil; `NFC_POUR_GAP` does not forbid
    tracks.
16. **ASSUMPTIONS of the field check:** plated holes with 0.02 mm of copper; the battery a copper plate 1.0 mm under
    B.Cu (no cradle drawing yet); MB1163's FR-4 at εr 4.5; SW101's shell low-carbon steel, µr 100, 6e6 S/m; the stacked
    spirals' capacitance as parallel plates without fringing (a lower bound), a third at the terminals; A1 without the
    Nucleo board.
17. **GPO power-on bench test (D-100, HW-PWR-008).** On an X-NUCLEO-NFC01A1 with VCC removed, pull GPO up through
    200 kΩ and tap with a phone. GPO must go low for the RF session. If not, take R114 off (notes in
    `scripts/schgen/design/power_entry.py`).
