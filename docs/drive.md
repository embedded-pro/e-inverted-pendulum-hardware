# Motor driver: a copy of TI's BOOST-DRV8711

Since D-040 the **motor-driver power stage is a copy of TI's BOOST-DRV8711 BoosterPack**: the DRV8711, the four
CSD88537ND half-bridges, the two 50 mΩ shunts with their Kelvin net ties, the DRV8711's support capacitors, and TI's
copper. The owner's reason, as for the RF (D-037) and NFC (D-039) corners: follow the manufacturer's proven board. TI's
board is a stepper driver, but its hardware is two full H-bridges. We drive them in PWM mode (PWMMODE 1, D-002), bridge
B for the left motor and A for the right (D-042).

## Provenance and licence

- **TI files**, uploaded by the owner and kept in the gitignored `reference/boost-drv8711/`, never committed:

  | File | SHA-256 |
  |---|---|
  | `slvc575b.zip`: BOOST-DRV8711 hardware and software files (Altium project, Gerbers, ODB++, BOM, PDFs) | `c2080fc05c273ee07dc64f03d715ba4cacdde6aab6a1f4a9d0eadcbc6b9526b2` |
  | `drv8711_slvsc40h.pdf`: DRV8711 datasheet SLVSC40H (May 2020) | `d04e2538bc6e1bea359037ce1e8ab39a36e8100197319951d4f3d19884a60843` |

- **Licence:** TI's design-file terms (the owner confirms publishing is allowed). Everything derived carries "Derived
  from Texas Instruments BOOST-DRV8711 design files (SLVC575B)":
  - the `BOOST_*` footprints;
  - `reference/boost-drv8711/boost_drv8711.json` (TI-derived, gitignored since D-063; rerun `scripts/drv_reference.py`
    with TI's files to get it back).
- **Tools:**
  - `scripts/drv_reference.py` reads `BOARD/BOOST-DRV8711.PcbDoc` through KiCad 10's Altium importer, as
    `rf_reference.py` does for ST's board. It selects the power stage, copies its tracks, vias and pours inside its
    box (pruning the legs to TI's headers), and checks every pad's net and TI's mirrored Q2 / Q4 wiring.
  - A one-shot script pasted the stage as a group (D-040; ungrouped since D-046); the board took the copy from there
    (D-069, D-075). The one-shot layout scripts this page cites by D-id are in git history (D-105).

## The circuit (BOOST-DRV8711 schematic and BOM, SLVSC40H)

The schematic holds the values, the parts and each part's TI reference: `scripts/schgen/design/drive.py` (sheet 5).
- Q502 / Q504 are **mirrored as TI wires them** (TI's Q2 / Q4): FET1 is the low side, FET2 the high side.
- The Kelvin taps are TI's four net ties, on B.Cu: copper only, nothing to assemble.
- The values follow TI's board, which matches the SLVSC40H pin table. The datasheet's layout section asks for 1 µF on
  V5; the pin table and TI's board use 100 nF, and so do we.
- TI's 100 V / 25 V / 16 V capacitors are JLCPCB basic 50 V parts (D-102). C507, the VM bulk, is an SMD electrolytic at
  the centre of TI's through-hole one (owner: SMT only), soldered by hand (D-103).

**Kept on top of TI's circuit** (owner, D-040): 10 µF + 100 nF per bridge at the high-side drains; 1 nF across each
xISENP / xISENN, not fitted; the nFAULT / SDATO pull-ups and the nSLEEP pull-down (no nSTALL pull-up: nSTALL is open,
D-073).

**Dropped** (owner, D-040): the 8 gate and 4 sense series 0 Ω resistors. They would have cut TI's traces; the
DRV8711's IDRIVE sets the gate slew instead.

**Not copied:** TI's LaunchPad headers, terminal blocks, LEDs, R3–R6 and the routing to them. TI's R3 3.3 kΩ SDATO pull-up
is our R517, sized for our shared SPI bus (`docs/design-calcs.md`).

**No phase clamps (D-080),** as on TI's board. Check: `simulation/bridge.py` (S2) runs one bridge at transistor level
and compares the phase pins with SLVSC40H §6.1's −0.6 V / VM + 0.6 V. Verdict: fail. Without clamps the body diodes hold the
phase at −0.74 V (dead time) and VM + 0.73 V (regenerating) for about 3 µs per period, and edge spikes go further. Accepted as a deviation
(D-080); open item 2 benches it. Results: `simulation/REPORT.md` S2 finding 6, `simulation/results/s2_bridge.json`.

## Layout

- **Orientation:** TI's stage is turned 180° about its centre (owner, D-040). Bridge A is on the right and drives the
  right motor (J602); bridge B is on the left and drives the left motor (J601), so the outputs do not cross (D-042).
  D-078, D-085 and D-099 set its place.
- **Pours (D-077):** the board's pours replace TI's. TI's parts, tracks and vias stay, except A1LS's path (D-118); the
  owner draws the stage's power copper (VM, phases, sense nodes, ground) from the board's pours. The phases are F.Cu
  pours (D-099). As on TI's top layer, a pour joins each high-side source to its phase (D-116), a pour joins each
  shunt's SENSE pad to the low-side source next to it (D-121), and GND pours cover U501 and R512 (D-117).
- **L2** stays solid GND under the stage, never cut: closer to the hot loops than TI's bottom layer.
- **Hot loop:** C507 → FETs → shunts, ≤ 5 nH (S2). Without clamps it is the only limit on the phase ringing: keep it
  tight.
- **Vias (D-097):** TI's GND and signal vias are 0.25 / 0.15 mm; vias on the PWR_4.2A, PWR_2A and SENSE nets keep
  their size. Two of TI's
  vias moved 0.01 mm to keep JLCPCB's 0.20 mm hole-to-copper from the net ties' bridges.
- **Teardrops (D-110):** the copy carries the board's teardrops.
- **Thermal vias:** the DRV8711's 12 PowerPAD vias sit inside `BATTERY_BACK`. The battery rule is scoped to plated
  holes over 0.4 mm, so they count as vias; real leads are still caught (D-040).
- **Project DRC rules** (`hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_dru`, D-040, D-046): TI's 0.178 mm
  clearance on the DRV8711's own nets (DRV_*), except to pours. No DRC exclusions: TI's bends are exact 45° (D-053).
- **Routing gate:** TI's short jogs stay as copied, except A2HS (D-127). `scripts/gates.py` holds the limits. Shorts, clearance
  and the fab floor are not relaxed.
- **Assembly spacing (D-052):** JLCPCB keeps 0.5 mm between parts. TI's C510, C511 and C514 moved ≤ 0.15 mm, their
  tracks on the moved pads.

## Open items

1. Owner: route the logic pins still open (SPI, AIN / BIN, nFAULT, nSLEEP, RESET) to the MCU, and the sense test pads
   TP501 / TP502.
2. The board has no clamps (D-080): scope the phase pins in stall, regeneration, a full-speed reversal and a TIM1 break
   (Z/Z fast decay) against SLVSC40H §6.1's −0.6 V / VM + 0.6 V. If the bench confirms S2, the fallback is the SS34 pair
   per phase of D-022 / D-068 on a later revision.
3. Shunt temperature at the 2.0 A trip (0.2 W in a 3 W 2512, TI's part).
4. Confirm TI's design-file licence for publishing the derived footprints and geometry.
