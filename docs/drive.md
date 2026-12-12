# Motor driver: a copy of TI's BOOST-DRV8711

Since D-040 the **motor-driver power stage is a copy of TI's BOOST-DRV8711 BoosterPack**. The copy covers:
- the DRV8711;
- the four CSD88537ND half-bridges;
- the two 50 mΩ shunts and their Kelvin net ties;
- the DRV8711's support capacitors;
- TI's copper.

The owner's reason, as for the RF (D-037) and NFC (D-039) corners: follow the manufacturer's proven board. TI's board
is a stepper driver, but its hardware is two full H-bridges; we drive them in PWM mode (PWMMODE 1, D-002), bridge B
for the left motor and A for the right (D-042: each bridge feeds the connector on its own side).

## Provenance and licence

- **TI files**, uploaded by the owner and kept in the gitignored `reference/boost-drv8711/`, never committed:

  | File | SHA-256 |
  |---|---|
  | `slvc575b.zip`: BOOST-DRV8711 hardware and software files (Altium project, Gerbers, ODB++, BOM, PDFs) | `c2080fc05c273ee07dc64f03d715ba4cacdde6aab6a1f4a9d0eadcbc6b9526b2` |
  | `drv8711_slvsc40h.pdf`: DRV8711 datasheet SLVSC40H (May 2020) | `d04e2538bc6e1bea359037ce1e8ab39a36e8100197319951d4f3d19884a60843` |

- **Licence:** TI's design-file terms (the owner confirms publishing is allowed). Everything derived carries "Derived
  from Texas Instruments BOOST-DRV8711 design files (SLVC575B)":
  - the `BOOST_*` footprints;
  - `reference/boost-drv8711/boost_drv8711.json` (TI-derived, gitignored since D-063; rerun `scripts/drv_reference.py` with
    TI's files to get it back).
- **Tools:**
  - `scripts/drv_reference.py` reads `BOARD/BOOST-DRV8711.PcbDoc` through KiCad 10's Altium importer, as
    `rf_reference.py` does for ST's board.
    - It selects the power stage.
    - It copies the stage's tracks, vias and pours inside its box, pruning the legs to TI's headers.
    - It checks every pad's net, and TI's mirrored Q2 / Q4 wiring.
  - A one-shot script pasted it once onto the earlier layout, as the group "BOOST-DRV8711 drive" (D-040; ungrouped
    since D-046). The board took the copy from there (D-069, D-075).
  - The one-shot layout scripts this page cites by D-id are in git history (D-105).

## The circuit (BOOST-DRV8711 schematic and BOM, SLVSC40H)

| Ours | TI | Part | Role |
|---|---|---|---|
| U501 | U1 | DRV8711DCPR (C60013), TI's PowerPAD land with 12 thermal vias | gate driver, PWMMODE 1 |
| Q501 / Q503 | Q1 / Q3 | CSD88537ND (C117439) | xOUT1 half-bridges: FET1 high side, FET2 low side |
| Q502 / Q504 | Q2 / Q4 | CSD88537ND | xOUT2 half-bridges, **mirrored as TI wires them**: FET1 low side, FET2 high side |
| R509 / R512 | R1 / R2 | CRA2512-FZ-R050ELF, 50 mΩ 2512 3 W (C840617) | Rsense, bridge A / B |
| NT501 / NT502 | NT1 / NT2 | TI's 10 mil net tie, **on B.Cu** | xISENP Kelvin tap at the shunt's SENSE pad |
| NT503 / NT504 | NT3 / NT4 | TI's 10 mil net tie, **on B.Cu** | xISENN Kelvin tap at the shunt's GND pad |
| C508 | C2 | 10 nF 50 V 0603 X7R (C57112, basic; TI: 100 V, D-102) | VM at the pin |
| C514 | C8 | 1 µF 50 V 1206 X7R: CL31B105KBHNNNE (C1848, basic), for TI's 100 V HMK316B7105KL-T (D-102) | VM |
| C510 | C3 | 100 nF 50 V 0603 X7R (C14663, basic; TI: 100 V, D-102) | CP1–CP2 flying cap |
| C509 | C4 | 1 µF 50 V 0805 (C28323) | VCP to VM |
| C511 | C5 | 100 nF 50 V 0603 X7R (C14663, basic; TI: 25 V, D-102) | V5 |
| C512 | C6 | 1 µF 50 V 0603 X5R (C15849, basic; TI: 16 V X7R, D-102) | VINT |
| C513 | C7 | 1 nF 50 V 0603 X7R (C1588, basic; TI: 16 V, D-102) | BEMF |
| C507 | C1 | **220 µF 35 V SMD EEEFK1V221P** at the centre of TI's through-hole 100 µF 100 V | VM bulk (owner: SMT only); hand-soldered (D-103) |

The values follow TI's board, which matches the SLVSC40H pin table. The datasheet's layout section asks for 1 µF on V5;
the pin table and TI's board use 100 nF, and so do we.

**Kept on top of TI's circuit** (owner, D-040), each at the nearest free top-side spot (distances at D-040; D-099
rearranged them round U501):

| Part | Where | Distance from its target |
|---|---|---|
| D501–D504 SS34 (removed by D-080) | phase-node clamps, anode GND (S2: the dead-time body-diode swing passes the −0.6 V phase-pin absolute maximum, SLVSC40H §6.1) | 5.4–7.0 mm from the FET's phase pads |
| C502 / C503, C505 / C506 | 10 µF + 100 nF per bridge at the high-side drains | 2.0–6.4 mm |
| C501 / C504 | 1 nF across xISENP / xISENN, not fitted | 2.8–2.9 mm from the ISEN pins |
| R515, R517, R518 | nFAULT / SDATO pull-ups, nSLEEP pull-down (no R516: nSTALL is open, D-073) | 1.5–4.8 mm from their pins |

**Dropped** (owner, D-040): the 8 gate and 4 sense series 0 Ω resistors. They would have cut TI's traces; the
DRV8711's IDRIVE sets the gate slew instead.

**Not copied:** TI's LaunchPad headers, terminal blocks, LEDs, R3–R6 and the routing to them. TI's R3 3.3 kΩ SDATO
pull-up is our R517 2.2 kΩ, sized for our shared SPI bus.

## Layout

- **Position:** TI's stage is turned 180° about its centre (owner, 2026-11-15).
  - Until D-078 it stood above the bracket strip: the owner moved it 2.85 mm right (D-047, 49b38c1) and D-050 8 mm
    further, to x +10.85, the DRV8711 at (6.9, 40.0). D-078, D-085 and D-099 set today's spot (below).
  - TI's bends are exactly 45° since D-053: TI's mil coordinates left the diagonals 1–100 nm off, which DRC read as
    134.99°; each bend point slid along its straight track. No exclusions are needed.
  - Bridge A is on the right and drives the right motor (J602); bridge B is on the left and drives the left motor
    (J601), so the outputs don't cross (D-042).
  - The DRV8711's 12 PowerPAD thermal vias (0.33 mm, plated, no lead) sit inside `BATTERY_BACK`. The battery rule
    was scoped to plated holes over 0.4 mm, so they count as vias (already allowed there); real leads are still caught.
- **Since D-078 the stage stands under the MCU** (the owner, 2026-12-07).
  - TI's 19 parts with their 170 tracks and 144 vias, and 20 of our parts, moved 23.25 mm to the left as one piece.
  - The DRV8711 was at (−16.35, 40.0), 1.26 mm right of the MCU's axis. The FET row was still at z 25.0; C507 was at
    (1.45, 18.9).
  - J601 set the limit: the stage's courtyards were 0.51 mm from J601's (bodies 1.12 mm). J602 was 25.8 mm away.
  - D507 and TP517 (ours) would have touched J601. They were parked beside the board with 18 other parts (D-078).
- **Since D-080 the board has no phase clamps** (the owner, 2026-12-07): D501–D508 are gone, as on TI's board.
  - S2 without them (`simulation/bridge.py`, 2026-12-07): the dead-time freewheel holds the phase at −0.74 V for 3.0 µs
    of every 40 µs period; regenerating, it sits at VM + 0.73 V for 3.0 µs. SLVSC40H §6.1 allows −0.6 V and VM + 0.6 V.
    Edge spikes: −1.07 V at 5 nH, −1.63 V at 15 nH (stall, duty 0.5); −1.29 / −2.35 V in a full-speed reversal.
  - A TIM1 break, an OCP shutdown or SLEEPn sets the bridges to Z/Z, asynchronous fast decay (SLVSC40H Table 2): the
    motor current then decays through the body diodes for about L·I / V = 1 mH × 2 A / 13 V ≈ 150 µs (derived).
  - The hot loop (C507 → FETs → shunts, ≤ 5 nH, S2) is now the only limit on the ringing: keep it tight when the owner
    draws the stage's pours.
- **Since D-085 the stage stands 12.7 mm further right:** TI's 19 parts and 11 of ours with their 264 tracks and
  vias. The block is centred (courtyards x −18.64 to +18.58), 13.11 mm from J601 and 13.18 mm from J602. U501 was at
  (−3.65, 40.0) until D-099; TP514 moved to (−8.35, 45.55), clear of it.
- **Since D-077 the board has none of TI's pours** (the owner, 2026-12-07). TI's parts, tracks and vias stay. The owner
  draws the stage's power copper (VM, phases, sense nodes, ground) from the board's pours.
- **Since D-099 the owner's layout stands** (dc7aa90): the stage 10.4 mm up (U501 at (−3.65, 50.4)), the bulk capacitors
  C502 / C505 / C506 / C507 at the bridges' outer ends, the phases as F.Cu pours to J601 / J602 (in place of D-060's
  tracks), VBAT pours over the high-side drains. The sense nodes SENSE_A / SENSE_B do not reach their shunts yet.
- **Copper:** TI's 2-layer copper went on our F.Cu and B.Cu: 173 tracks, 144 vias and 12 pours (VM, phase, GND_A / B,
  GND). Since D-046 (owner) the group is gone; the parts, tracks and vias stay, unlocked, for the owner to edit. TI's
  12 pours, restored by D-053, are gone since D-077.
  - L2 stays solid GND under it, never cut: closer to the hot loops than TI's bottom layer.
  - Two of TI's vias moved 0.01 mm, to reach JLCPCB's 0.20 mm hole-to-copper from the net ties' bridges.
- **Project DRC rules**, scoped by net since D-046:
  - TI's 0.178 mm clearance on the DRV8711's own nets (DRV_*), except to pours (under the router's 0.2 mm to PWR_4.2A / PWR_2A,
    above JLCPCB's 0.09);
  - no DRC exclusions: TI's corners are exact 45° bends (D-053), so everything is checked in full.
- **Routing gate:** `--gate jogs=5 --gate track_junctions=1`.
  - One of the jogs is TI's: 0.19 mm on A2HS.
  - The other four jogs and the T-junction are ST's copies.
  - Shorts, clearance and the fab floor are not relaxed.
- **Phase outputs:** D-060 ran each motor's pair on 0.8 mm F.Cu tracks across the bracket strip to J601 / J602; D-075
  took them up. The phases are F.Cu pours since D-099 (above).
- **Clamps:** D-060 stood each SS34 upright on its own phase strip, with a GND via under it. The clamps are gone since
  D-080.
- **Net ties on the bottom:** copper only, nothing to assemble, no label.
- **Silkscreen (D-041, D-052):** references on F.Fab only. The extras are placed so that no two outlines overlap.
- **Assembly spacing (D-052):** JLCPCB's 0.5 mm between parts: TI's C510 (0.15 mm), C511 (0.15) and C514 (0.05) are
  nudged, their tracks staying on the moved pads. Our C503 (3.2 mm), D504 (0.5), R515 (3.0), R517 (1.8, turned), R518
  (0.25) and D503 (0.05) moved off TI's parts then; D-080 removed the diodes and D-099 rearranged the rest round U501.

## Open items

1. Owner: route the logic pins still open (SPI, AIN / BIN, nFAULT, nSLEEP, RESET) to the MCU, and the sense test pads
   TP501 / TP502. The phases are routed (D-099).
2. The board has no clamps (D-080): scope the phase pins in stall, regeneration, a full-speed reversal and a TIM1 break (Z/Z
   fast decay) against SLVSC40H §6.1's −0.6 V / VM + 0.6 V. S2 puts the plateau at −0.74 V / VM + 0.73 V. If the bench
   confirms it, the fallback is the SS34 pair per phase of D-022 / D-068 on a later revision.
3. Shunt temperature at the 2.0 A trip (0.2 W in a 3 W 2512, TI's part).
4. Confirm TI's design-file licence for publishing the derived footprints and geometry.

## Routing pass 2 (D-055)

All 173 of TI's tracks are on the board. Of TI's 144 vias, 4 were missing; a one-shot script put back the 2 that fit
(VBAT at Q501; GND), at x 16.92, z 20.06 and x 24.68, z 34.41 before D-078. The other 2 (GND, then at x 24.68,
z 38.22 and 42.03) would have sat under the right encoder chain's parts (U604 / C610, D-042) and stayed out; TI's GND
pours tied that area until D-077.
