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
  - `reference/boost-drv8711/boost_drv8711.json` (TI-derived, gitignored since D-063; `drv_block.py` says how to get it back).
- **Tools:**
  - `scripts/drv_reference.py` reads `BOARD/BOOST-DRV8711.PcbDoc` through KiCad 10's Altium importer, as
    `rf_reference.py` does for ST's board.
    - It selects the power stage.
    - It copies the stage's tracks, vias and pours inside its box, pruning the legs to TI's headers.
    - It checks every pad's net, and TI's mirrored Q2 / Q4 wiring.
  - `scripts/pcb/drv_block.py --apply` pasted it once, as the group "BOOST-DRV8711 drive" (ungrouped since D-046).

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

**Kept on top of TI's circuit** (owner, D-040), each at the nearest free top-side spot (`drv_block.py` reports the
distances):

| Part | Where | Distance from its target |
|---|---|---|
| D501–D504 SS34 (rev A only; none on r2, D-080) | phase-node clamps, anode GND (S2: the dead-time body-diode swing passes the −0.6 V phase-pin absolute maximum, SLVSC40H §6.1) | 5.4–7.0 mm from the FET's phase pads |
| C502 / C503, C505 / C506 | 10 µF + 100 nF per bridge at the high-side drains | 2.0–6.4 mm |
| C501 / C504 | 1 nF across xISENP / xISENN, not fitted | 2.8–2.9 mm from the ISEN pins |
| R515, R517, R518 | nFAULT / SDATO pull-ups, nSLEEP pull-down (r2 has no R516: nSTALL is open, D-073) | 1.5–4.8 mm from their pins |

**Dropped** (owner, D-040): the 8 gate and 4 sense series 0 Ω resistors. They would have cut TI's traces; the
DRV8711's IDRIVE sets the gate slew instead.

**Not copied:** TI's LaunchPad headers, terminal blocks, LEDs, R3–R6 and the routing to them. TI's R3 3.3 kΩ SDATO
pull-up is our R517 2.2 kΩ, sized for our shared SPI bus.

## Layout

- **Position:** TI's stage is turned 180° about its centre (owner, 2026-11-15; `placement.DRIVE_TURN`).
  - Its box (TI's parts and pours) was centred on x 0, from z 13.5 (1 mm above the bracket strip) to z 50.5. The owner
    moved the stage with its tracks 2.85 mm right (D-047, 49b38c1), and D-050 moved it 8 mm further right with its
    copper (`scripts/pcb/shift_block.py drive`): it is centred on x +10.85 now, about 12.8 mm clear of the left encoder chain.
  - The FETs are nearest the strip, in a row at z 25.0; the DRV8711 is above them, at (6.9, 40.0) (was −4.0, then −1.1).
  - TI's bends are exactly 45° since D-053 (`scripts/pcb/tidy_copper.py`): TI's mil coordinates left the diagonals
    1–100 nm off, which DRC read as 134.99°; each bend point slid along its straight track. No exclusions are needed.
  - Bridge A is on the right and drives the right motor (J602); bridge B is on the left and drives the left motor
    (J601). The phase pours end at z 13.5 on their own side, so the outputs don't cross (D-042). The bulk C507 is
    bottom-right, at (24.7, 18.9).
  - The DRV8711's 12 PowerPAD thermal vias (0.33 mm, plated, no lead) now sit inside `BATTERY_BACK`. The battery rule
    was scoped to plated holes over 0.4 mm, so they count as vias (already allowed there); real leads are still caught.
- **Since D-078 the stage stands under the MCU on r2** (the owner, 2026-12-07; `scripts/pcb/r2_blocks.py`).
  - TI's 19 parts with their 170 tracks and 144 vias, and 20 of our parts, moved 23.25 mm to the left as one piece.
  - The DRV8711 is at (−16.35, 40.0), 1.26 mm right of the MCU's axis. The FET row is still at z 25.0; C507 is at
    (1.45, 18.9).
  - J601 sets the limit: the stage's courtyards are 0.51 mm from J601's (bodies 1.12 mm). J602 is 25.8 mm away.
  - D507 and TP517 (ours) would touch J601. They wait beside the board with 18 other parts (D-078).
  - The spots in "Position" above are rev A's.
- **Since D-080 r2 has no phase clamps** (the owner, 2026-12-07): D501–D508 are gone, as on TI's board.
  - S2 without them (`simulation/bridge.py`, 2026-12-07): the dead-time freewheel holds the phase at −0.74 V for 3.0 µs
    of every 40 µs period; regenerating, it sits at VM + 0.73 V for 3.0 µs. SLVSC40H §6.1 allows −0.6 V and VM + 0.6 V.
    Edge spikes: −1.07 V at 5 nH, −1.63 V at 15 nH (stall, duty 0.5); −1.29 / −2.35 V in a full-speed reversal.
  - A TIM1 break, an OCP shutdown or SLEEPn sets the bridges to Z/Z, asynchronous fast decay (SLVSC40H Table 2): the
    motor current then decays through the body diodes for about L·I / V = 1 mH × 2 A / 13 V ≈ 150 µs (derived).
  - The hot loop (C507 → FETs → shunts, ≤ 5 nH, S2) is now the only limit on the ringing: keep it tight when the owner
    draws the stage's pours.
- **Since D-085 the stage stands 12.7 mm further right on r2** (`scripts/pcb/r2_moves.py --stage`): TI's 19 parts and 11
  of ours with their 264 tracks and vias. The block is centred (courtyards x −18.64 to +18.58), 13.11 mm from J601 and
  13.18 mm from J602. U501 is at (−3.65, 40.0); TP514 moved to (−8.35, 45.55), clear of it.
- **Since D-077 r2 has none of TI's pours** (the owner, 2026-12-07). TI's parts, tracks and vias stay. The owner draws
  the stage's power copper (VM, phases, sense nodes, ground) from the board's pours. The text below on pours describes
  rev A.
- **Since D-099 the owner's layout stands** (dc7aa90): the stage 10.4 mm up (U501 at (−3.65, 50.4)), the bulk capacitors
  C502 / C505 / C506 / C507 at the bridges' outer ends, the phases as F.Cu pours to J601 / J602 (in place of D-060's
  tracks), VBAT pours over the high-side drains. The sense nodes SENSE_A / SENSE_B do not reach their shunts yet.
- **Copper:** TI's 2-layer copper went on our F.Cu and B.Cu: 173 tracks, 144 vias and 12 pours (VM, phase, GND_A / B,
  GND). Since D-046 (owner) the group is gone; the parts, tracks and vias stay, unlocked, for the owner to edit.
  **TI's 12 pours are back since D-053** (`scripts/pcb/pours.py`, TI's polygons and settings moved with the stage): they
  carry the bridge current again (VM to the high-side drains, the phase nodes, the shunts' GND_A / GND_B) and connect
  TI's 118 GND / VBAT vias.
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
- **Phase outputs (D-060, `scripts/pcb/route_phases.py`):** as on TI's board, each phase pour leaves its FETs straight
  towards the terminal side, which on ours (turned 180°) is the bracket strip. Each motor's pair then runs on F.Cu, 0.8 mm
  at 1.6 mm pitch (1.2 mm under D501), across the top of the strip clear of the M3 / M2 keep-outs.
  - Left motor: up into the free area left of the bridges, left above MB1, up the left edge to C603 and J601.
  - Right motor: up beside C507 through the right margin of TI's F.Cu GND (outside the C507 → FETs → shunts loop), then
    to C607 and J602.
  - MOT_L_N (to J601 pin 1) and MOT_R_P (to J602 pin 6) cross their pin column on B.Cu through two 0.3 / 0.6 mm vias.
  - Lengths 51–70 mm. About 0.04 Ω per phase (1 oz, 0.8 mm, ρ_Cu 1.72e-8 Ω·m): 0.17 W at the 2 A trip, 11 mW at
    0.5 A.
- **Clamps (D-060):** since D-042's bridge swap, D502 and D503 sat in the other phase's copper and D501 / D502 / C502
  blocked MOT_R_N's exit.
  - Each SS34 now stands upright on the outer side of its own strip. Pad 1 (the phase) points up, 4.5–5.1 mm from its
    FET's phase pads. Pad 2 has a 0.3 / 0.6 mm GND via under the body to L2, as S2 models the clamp straight across the
    phase node.
  - C502 (bridge A's 10 µF) moves beside C507, its VBAT pad at the edge of TI's VBAT pour below TI's via array.
- **Net ties on the bottom:** copper only, nothing to assemble, no label.
- **Silkscreen (D-041, D-052):** references on F.Fab only. The extras are placed so that no two outlines overlap.
- **Assembly spacing (D-052):** JLCPCB's 0.5 mm between parts: TI's C510 (0.15 mm), C511 (0.15) and C514 (0.05) are
  nudged, their tracks staying on the moved pads; our C503 (3.2 mm), D504 (0.5), R515 (3.0), R517 (1.8, turned), R518
  (0.25) and D503 (0.05) move off TI's parts. D504 and C503 sat on TI's copper of their net and left it: route them.

## Open items

1. Owner: route the logic pins still open (SPI, AIN / BIN, nFAULT, nSLEEP, RESET) to the MCU, and the sense test pads
   TP501 / TP502. The phases are routed (D-060).
2. r2 has no clamps (D-080): scope the phase pins in stall, regeneration, a full-speed reversal and a TIM1 break (Z/Z
   fast decay) against SLVSC40H §6.1's −0.6 V / VM + 0.6 V. S2 puts the plateau at −0.74 V / VM + 0.73 V. If the bench
   confirms it, the fallback is the SS34 pair per phase of D-022 / D-068 on a later revision.
3. Shunt temperature at the 2.0 A trip (0.2 W in a 3 W 2512, TI's part).
4. Confirm TI's design-file licence for publishing the derived footprints and geometry.

## Routing pass 2 (D-055)

All 173 of TI's tracks are on the board. Of TI's 144 vias, 4 were missing; `scripts/pcb/vendor_gaps.py` put back the 2
that fit (VBAT at Q501, at x 16.92, z 20.06; GND at x 24.68, z 34.41). The other 2 (GND at x 24.68, z 38.22 and 42.03)
would sit under the right encoder chain's parts (U604 / C610, D-042) and stay out; TI's GND pours tie that area.
