# Mechanical concept: the PCB on a WHEELTEC U-bracket

The owner's hardware sets the concept (D-025 to D-029). A dimension marked **ASSUMPTION** becomes an anchor once the
part is measured.

## Design frame

- **x:** across the plate, along the wheel axle; x = 0 on the vertical centreline. The plate spans x −42.5 … +42.5 mm.
- **z:** up the plate, with z = 0 on the wheel axle at the centre of the 25 mm bracket strip. The bottom edge is
  z −12.5. The top edge is two arched ears: z +109.72 at their tops, z +98.02 between them (D-024, D-026, D-076,
  D-101).
- **y:** through the plate, from its mid-plane, positive toward the **back** (where the bracket, motors and battery
  are). The front is the component side.

The pivot is the wheel axle: y = +18.8 mm, i.e. the bracket leg's hole 18 mm from the base plus the 0.8 mm half plate.
`scripts/pcb/common.py` maps the frame to KiCad's coordinates (ORIGIN) and holds the battery's box (BATTERY).

## Arrangement

Side view (robot drives left/right on the page):

```
                 front │ │ back
                (parts)│ │
   z 109.7 ────────────┤ │  tops of the two ears (D-076, D-101); the 2.4 GHz antenna is in the left one; z 98 between them
                       │ │
   z 63    ────────────┤ ├────────┐
                       │ │BATTERY │ 22 mm thick, on a printed cradle (4 × M3)
   z 28    ────────────┤ ├────────┘
                       │ │
   z 12.5  ────────────┤ ├─┐  bracket base (2 mm steel) on the back of the strip
   z 0     ─ ─ ─ ─ ─ ─ ┤ ├─┼──────(●) motor axis = wheel axle, y = +18.8 mm
   z −12.5 ────────────┴─┴─┘
```

Front view (component side):

```
 x −42.5          −11.9            +11.9           +42.5
   ╭─────────────────╮                ╭─────────────────╮ z 109.7: the ears' tops (D-076, D-101)
   │ ░ antenna ░░░░░ │                │  round NFC coil │
   │ ░ (MB1355) ░░░░ │                │  26.6 mm (D-079)│
   │ ░ no ground ░░░ ╰────────────────╯                 │ z 98.0 between the ears
   │  MCU + RF corner   M24SR64-Y tag ── feed ──► coil  │ z 80.7 (coil bottom)
   │  (MB1355 copy)     (MB1163 copy)   buck, LDO  SW101│ z ~72: SW101 push button (D-100)
   │                                                    │ z ~63
   │     (battery behind this band:    battery     J101 │ z 42–50: XT30 (D-078)
   │      SMD parts only)              entry            │ z ~28
   │◄J601 (L) bridge B DRV8711 bridge A        J602 (R)►│ PH6 plugs enter from the side edges (D-042)
   ├──────────────────────────────────────────────────┤ z 12.5
   │ ○M3  ∘M2     bracket strip: no parts        ∘M2  ○M3│ (axle z 0)
   └──────────────────────────────────────────────────┘ z −12.5
      bracket legs 8.5 mm outside each side edge (x ±51)
```

Left edge, top to bottom: J301 (STDC14, left of the MCU), J801 (Qwiic), J601 (left motor). Right edge, top to bottom:
SW101 (power button), J101 (XT30 battery input), J602 (right motor). The motor-driver stage stands under the MCU.

- **Front:** every SMD part (JLC single-side PCBA), with no parts in the bottom 25 mm strip.
- **Back:** the bracket in the strip, the motors behind it, and the battery above them. No parts.
- **Plate (D-076, D-101):** 85 mm wide × 1.6 mm; 122.22 mm tall at the tops of two arched ears, 110.52 mm between
  them (top edge z 98.02, ST's ground line, D-037).
  - Each ear is 30.6 mm wide and 11.7 mm high: three tangent arcs, R 10 mm at the sides and R 19.13 mm at the crown.
  - R 2 mm fillets join the ears to the dip. The dip is 23.8 mm wide between the ears' feet; 20.1 mm of it is straight.
  - The left ear stands on MB1355's antenna tab (x −42.5 to −11.9). The right ear is its mirror, over the NFC corner.
  - The left ear carries no copper and no part. The right ear carries the round NFC coil (D-079, `docs/nfc.md`).
- **Mechanical holes:** NPTH with an outer-layer copper keep-out (7 mm for M3, 5.5 mm for M2). The strip has no
  B.Cu copper at all, because the steel base presses on it.
- **Lean:** the axle is 18.8 mm behind the plate's mid-plane. The plate, the parts and even the back-mounted battery
  are in front of it, so the body leans toward the front (S0; firmware: `docs/firmware-interface.md`, Model row).

## Chassis: WHEELTEC U-bracket (D-026)

From the owner's drawing (2026-11-13):

| Item | Value |
|---|---|
| Length over the legs | 102 mm |
| Base width | 25 mm |
| Sheet | 2 mm steel |
| Base holes | 4 × Ø3.3 on 64 × 17 mm; 4 × Ø2.4 on 77 × 14 mm |
| Leg | R12.5 end, Ø8 shaft hole, motor screws Ø3.2 on Ø17 PCD |
| Motor axis | 18 mm from the base |

**Fitting to the board:**
- The base lies flat on the back of the strip, centred on x = 0, and is bolted through 4 × M3 (64 × 17 mm). The
  4 × Ø2.4 holes (77 × 14 mm) are provided as well.
- The motors sit inside the U, gearbox faces against the legs, shafts out through them.
- **ASSUMPTION:** the 18 mm dimension is measured from the base's outer face. Check it on the part.
- **Track width ≈ 0.15 m** (HW-MEC-002): the wheel centre planes sit about 24 mm outside the 102 mm bracket (shaft, hub
  and half the wheel width). Measure it once assembled.

## Motors: MG310 1:20 (D-027)

- **Rating:** 7.4 V; 0.4 kgf·cm at 400 rpm; stall 1.5 kgf·cm.
- **Encoder:** Hall A/B, no index.
- **Cable:** 6 wires (1 M−, 2 encoder VCC, 3 A, 4 B, 5 GND, 6 M+), ending in a PH 2.0 6-pin plug.
- **Mass:** 65 g each, **ASSUMPTION** (60–70 g in listings).
- **Stall current:** 2.0 A at 7.4 V, **ASSUMPTION** (the listing says "≤ 2 mA").

## Mass budget

`mechanical/mass_budget.csv` is the single source for `simulation/sizing.py`: each item's mass, position and source.
Results (m, ℓ, J, τ, lean): `simulation/results/sizing_summary.json`. Consequences for the firmware:
`docs/firmware-interface.md` (Model, IMU position and axes rows).

## Open items

1. Weigh the motors, wheels, bracket and battery; update `mass_budget.csv`; rerun `sizing.py`.
2. Confirm the bracket's 18 mm axis-to-base dimension and which base holes carry the screws.
3. Design the battery cradle on the 4 × M3 holes (MC1–MC4). Falling backward lands on the battery, so the cradle
   should have a lip that takes the impact.
4. Bumpers (HW-MEC-004): MH1 top-left and MH2 on the right edge below the NFC coil. Use nylon hardware, and keep metal
   at least ST's 4.4 mm pour gap from the coil (`docs/nfc.md`). The power column stands under the coil (D-078, D-079),
   so MH2 needs a new spot. MH1 and MH2 wait beside the board; the owner places them.
5. Motor plugs (D-042, D-052): J601 / J602 keep JLCPCB's 2.5 mm from body to edge, so their plugs start about 2.5 mm
   inside the edge and the cables enter over the board. Check the PH plug, its latch and the cable bend against the
   bracket legs (x ±51, behind the board) and the wheels on the assembled robot.
6. **Battery cradle reliefs:** J601 / J602's upper pins and J101's pins sit over the battery's edges. Their through-hole
   tails stick out on the back (**ASSUMPTION**: about 1.5 mm; measure the S6B-PH-K and the XT30UPB-F). The cradle needs
   a relief at each: the pads plus 0.5 mm, taken from the board (D-044, D-052, D-078, D-101). The battery lead leaves on
   the right.
7. **Power button (D-100):** SW101 is a C&K KMR231NGLFS SMD push button (KMR2, 1.9 mm high) at the right edge. The hole
   or plunger a cover needs over it is the owner's.
