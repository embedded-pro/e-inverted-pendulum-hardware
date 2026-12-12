# Re-layout study

Why the re-layout's routing stalls, what was tried, and what is left for the owner (D-073). It follows D-072, which left
**41 connections open** and **11 of U301's signal pins short of their IC or connector**.

**Since D-075 (2026-12-07) this is the record of a routed board that is gone.** The owner reset the board's copper to
the three vendor copies and takes the layout. The counts and commands below describe the routed board, not the board as
it is. The scripts named below were one-shot scripts: D-105 deleted them, and git history keeps them (last at 2e3468c).

The owner's scope (2026-12-06): pins and free parts first, no anchor moves. The encoder index lines, DRV_NSTALL and
some test pads may be dropped. `hminhphi/kicad-pcb-workflow` gives ideas only: nothing is installed, no code is copied.

## 1. What the linked repository teaches

It re-lays out one 2-layer ESP32 board. Its tools do not fit the board: two layers, a box outline, no rule areas, and
they delete copper they do not know. Its method does fit:

- Diagnose before routing: name what blocks each connection.
- Judge per net group, never on one total.
- Drop optional circuitry before fighting for it.
- Plan the structural routes as data and lay them first.
- Keep the best board; reject detours.
- The owner approves the floor plan from pictures before any routing.

## 2. Two groups, counted apart

The reach script (`reach.py`) splits KiCad's open connections (DRC, zones refilled):

| Group | Open (D-072) | Nets |
|---|---|---|
| MCU signals: the pin map's nets, their `_BUS` ends, NRST | 17 | DRV_BIN1 2, BOOT0, FLASH_NCS, IMU_INT, IMU_MISO, IMU_NCS, IMU_SCK_BUS, LED_DATA, LED_GREEN, NFC_RF_DIS, NRST, SPI1_SCK_BUS, SWDIO, VBAT_SENSE, VCP_RX, VCP_TX |
| The rest: supplies, ground, the vendor copies' own | 24 | GND 8, +3V3 5, NFC_AC1 2, PP_G 2, BUCK_BST, BUCK_EN, IMU_REGOUT, MOT_R_P, SENSE_A, SENSE_B, VBAT |

A pin map can close the first group at most. Of U301's 38 signal pins, 13 do not reach a part: 11 an IC or a connector
(D-072's figure), and BOOT0 and LED_GREEN, whose nets hold only a resistor.

## 3. The floor plan seen from U301

The floor-plan script (`floorplan.py --study`) prints the table per pin. On the re-layout as D-072 left it:

- Signal pins by side: N 11, E 11, S 9, W 7. All 11 north pins face ST's RF ground strip.
- 27 of the 38 signals go to parts between east and south of U301.
- 24 of 38 pins leave on a side more than 90° from their part.
- Pin-order score: 10 of 38 signals can leave in pin order without one crossing another.
- Free GPIO: PA5 (N); PC13 (E); PA12, PC10, PC11, PC12, PD0, PD1 (S); PB1, PE4 (W).
- Placement metrics (the plugin's `placement_metrics.py`): ratsnest 3820.5 mm, 748 crossings.

```text
........AAAAAA.............................
........AAAAAA.............................
.........................NNNNNNNNNNNNNNNNN.
.JJJJJ....MMMMM..........NNNNNNNNNNNNNNNNN.
.JJJJJ....MMMMM..........NNNNNNNNNNNNNNNNN.
.JJJJJ....MMMMM...NNNNNN.NNNNNNNNNNNNNNNNN.
.SSSSJ.BBBMMMMM...NNNNNN.NNNNNNNNNNNNNNNNN.
.SSSS..BBB.....FFFFNNNNN.NNNNNNNNNNNNNNNNN.
.SSSS..BBB.....FFFF......NNNNNNNNNNNNNNNNN.
.SSSS..BBB.....FFFF.III..NNNNNNNNNNNNNNNNN.
.QQQQ..BBB....LLLLLLIIILLLLLLNNNNNNNNNNNNN.
.QQQQ..BBB....LLLLLL...LLLLLL..............
.QQQQ.........LLLLLL...LLLLLL..............
.PPPP......................................
.PPPPPPPPPPP...............................
.PPPPPPPPPPP...............................
.PPPP......................................
.EEEEE...............................EEEEE.
.EEEEE................DDDDDD.........EEEEE.
.EEEEE................DDDDDD.........EEEEE.
.EEEEE................DDDDDD.........EEEEE.
.EEEEE...............................EEEEE.
..................DDDDDDDDDDDDD............
..................DDDDDDDDDDDDD............
..................DDDDDDDDDDDDD............
```

One cell is 2 mm wide and 4 mm high; the empty rows below the drive are left out. M U301, A antenna, N NFC coil and
tag, J J301, I IMU, F flash, L RGB LEDs, D DRV8711 and bridges, B buck and LDO, P power entry, S switch, Q Qwiic,
E motor and encoder connectors.

One crossing is built in. J301 is west of U301, the IMU and the flash are south-east. The console pins PB6 / PB7 are at
the east end of the south side and go west. The IMU's five pins are on the west side and go south-east. The two groups
cross at U301's south-west corner, and each trial below shows them taking each other's channels.

## 4. Why each connection stays open

The escape script (`escape.py --why --inner --small-vias`) gives each missing connection to `maze.Router.why`, with
pass 5's limits (D-071). It adds nothing to the board. Per connection it tells whether a legal path exists now, and
for an enclosed end how far its pocket goes and what stands on the pocket's border.

### MCU signals (17)

| Net | From | To | mm | Verdict | Enclosed end: how far its pocket goes (what stands on its border) |
|---|---|---|---|---|---|
| BOOT0 | via (-11.70, 89.72) | via (-12.96, 95.63) | 6.0 | b enclosed | via (-12.96, 95.63): 7.1 mm (GND via 30 %, DRV_BIN2 track 22 %, DRV_NFAULT track 13 %) |
| DRV_BIN1 | U501.12 | TP509.1 | 16.6 | a enclosed | U501.12: 1.1 mm (U501.13 DRV_BIN2 36 %, DRV_AIN2 track 22 %, U501.11 DRV_AIN2 20 %) |
| DRV_BIN1 | TP509.1 | via (-16.41, 101.88) | 50.7 | b enclosed | via (-16.41, 101.88): 6.8 mm (DRV_BIN2 track 21 %, DRV_NFAULT track 16 %, GND pour 7 %) |
| FLASH_NCS | TP706.1 | via (-18.81, 92.13) | 10.7 | routes | - |
| IMU_INT | TP705.1 | via (-22.71, 94.43) | 29.8 | routes | - |
| IMU_MISO | via (-0.15, 82.60) | via (-22.71, 95.23) | 25.9 | exact check: crossing | - |
| IMU_NCS | R701.1 | via (-22.71, 96.03) | 26.8 | routes | - |
| IMU_SCK_BUS | R705.2 | U701.23 | 29.9 | routes | - |
| LED_DATA | TP801.1 | via (-16.01, 102.33) | 41.3 | b enclosed | via (-16.01, 102.33): 7.1 mm (DRV_BIN2 track 19 %, DRV_NFAULT track 16 %, GND pour 8 %) |
| LED_GREEN | R801.1 | via (-22.26, 99.23) | 6.2 | routes | - |
| NFC_RF_DIS | end (0.54, 88.51) | via (-14.41, 101.88) | 20.1 | b enclosed | via (-14.41, 101.88): 3.2 mm (DRV_NFAULT track 21 %, GND pour 16 %, DRV_SCS track 15 %) |
| NRST | via (-12.51, 96.83) | TP301.1 | 18.3 | a enclosed | via (-12.51, 96.83): 6.2 mm (DRV_BIN2 track 24 %, ENC_R_B track 9 %, DRV_NFAULT track 8 %) |
| SPI1_SCK_BUS | U702.6 | R301.2 | 12.6 | routes | - |
| SWDIO | J301.4 | via (-20.01, 92.13) | 16.0 | routes | - |
| VBAT_SENSE | R104.2 | TP104.1 | 5.0 | routes | - |
| VCP_RX | J301.13 | via (-14.81, 92.58) | 23.4 | routes | - |
| VCP_TX | J301.14 | via (-15.21, 92.13) | 18.9 | routes | - |

Coordinates are in the mechanical frame (x = board x − 100, z = 150 − board y).

- Ten connections have a legal path now. D-072 ran pass 5 before its repairs and never ran it again, so the board was
  not at a fixed point.
- One fails only the exact check (IMU_MISO).
- Six are enclosed. Five of them are enclosed within 6 mm of U301's pads, all at the north band's fan-out vias, and
  the fence is other north-side signals: DRV_BIN2, DRV_NFAULT, DRV_SCS.

**Gate G0.** The plan stops the pin work when fewer than a third of the open MCU signals are enclosed at U301. The
figure is 5 of 17 (29 %). So the package side is not the first cause, and the pin work waits. The order of work
becomes: the passes to a fixed point, the schematic drops, the local fixes, and pins only for what is still open.

The count understates one group. The IMU's five lines leave U301 on its west side and their part is south-east. Each
has a legal path, but the path turns round the package: IMU_INT 29.8 mm direct, 48.6 mm routed; IMU_MISO 25.9 mm,
49.3 mm; IMU_NCS 26.8 mm, 48.5 mm; three or four vias each. They route, and they take the channels of the lines that
come after them. Section 8.3 holds the pin change that would remove the turn.

### The rest (15 with a terminal)

| Net | From | To | mm | Verdict | Enclosed end: how far its pocket goes (what stands on its border) |
|---|---|---|---|---|---|
| +3V3 | U301.30 | C301.1 | 2.5 | a and b enclosed | U301.30: 0.5 mm (QWIIC_SDA track 30 %, RF1 track 27 %, U301.29 QWIIC_SDA 18 %); C301.1: 0.2 mm (GND pour 95 %, GND via 5 %) |
| +3V3 | C305.1 | via (-19.27, 90.24) | 2.9 | a enclosed | C305.1: 1.5 mm (own track 32 %, SPI1_MISO via 22 %, C305.2 GND 19 %) |
| +3V3 | C308.1 | C301.1 | 3.1 | a and b enclosed | C308.1: 0.2 mm (GND pour 72 %, own track 28 %); C301.1: 0.3 mm (GND pour 93 %, GND via 7 %) |
| +3V3 | C302.1 | U301.30 | 4.8 | a and b enclosed | C302.1: 5.2 mm (GND via 39 %, QWIIC_SDA track 11 %, SWCLK track 10 %); U301.30: 0.5 mm (QWIIC_SDA track 30 %, RF1 track 27 %, U301.31 RF1 18 %) |
| +3V3 | R703.2 | C303.1 | 5.0 | b enclosed | C303.1: 1.8 mm (own track 25 %, QWIIC_SCL track 19 %, SPI1_MISO via 18 %) |
| BUCK_BST | C204.1 | U201.6 | 1.8 | b enclosed | U201.6: 0.3 mm (U201.7 BUCK_SS 36 %, U201.5 BUCK_SW 33 %, BUCK_SW track 17 %) |
| BUCK_EN | U201.2 | R201.2 | 3.3 | a enclosed | U201.2: 0.2 mm (U201.1 GND 38 %, U201.3 VBAT 32 %, VBAT pour 29 %) |
| GND | via (25.00, 70.00) | TP804.1 | 4.9 | routes | - |
| IMU_REGOUT | C703.1 | U701.10 | 3.3 | b enclosed | U701.10: 0.4 mm (U701.11 GND 34 %, U701.9 IMU_MISO 21 %, IMU_MISO via 16 %) |
| MOT_R_P | Q501.1 | D505.2 | 7.8 | b enclosed | D505.2: 1.2 mm (GND pour 100 %) |
| PP_G | R102.1 | R101.1 | 2.0 | b enclosed | R101.1: 0.4 mm (PP_S pour 100 %) |
| PP_G | Q101.4 | Q101.2 | 2.5 | b enclosed | Q101.2: 0.9 mm (PP_S pour 100 %) |
| SENSE_A | via (15.03, 33.61) | TP501.1 | 3.1 | a enclosed | via (15.03, 33.61): 0.6 mm (own track 74 %, R509.1 own 26 %) |
| SENSE_B | TP502.1 | via (-1.11, 33.65) | 4.0 | b enclosed | via (-1.11, 33.65): 7.9 mm (R512.1 own 23 %, B1LS via 19 %, B1HS track 13 %) |
| VBAT | C503.1 | D505.1 | 8.1 | a enclosed | C503.1: 0.0 mm (own track 100 %) |

Fourteen of fifteen are enclosed, each within its own few millimetres. No pin map closes them.

The other nine of the 24 have no terminal to route from:

- **Ground, 7.** They are pads on a piece of a ground fill that nothing ties to the L2 plane: U201 pins 1 and 4,
  C303, C305, C306 pad 2, Y301 pad 2, and one piece with room for a via. KiCad's connectivity holds a zone as one
  item, so pass 1's "one via per ground island" (D-054) never saw them.
- **NFC_AC1, 2.** AE801 has three pads numbered 2, joined by the footprint's own copper. It is not a routing gap; the
  earlier layout showed the same two (D-069).

## 5. What these opens mean for the board

Counting hides what matters. As D-072 left the re-layout, these keep the board from working:

| Open | Effect |
|---|---|
| U201 pin 4 (GND) | The buck has no power ground: no 5 V, no 3.3 V. |
| U201 pin 2 (BUCK_EN), pin 6 (BUCK_BST) | The buck is never enabled and has no bootstrap. |
| PP_G at Q101 pin 2 and R101 | One of the two power-path FETs has no gate drive. |
| U301 pins 30 and 33 (+3V3), C301, C302 | Two MCU supply pins are not fed (`docs/rf.md` §11). |
| SWDIO, NRST to J301 | No debug access. |
| C303, C305, C306 pad 2 (GND), C303 / C305 pad 1 (+3V3) | Three of U301's decoupling capacitors do nothing. |
| IMU_REGOUT | The IMU's regulator has no capacitor. |
| IMU_NCS, IMU_MISO, IMU_INT, IMU_SCK_BUS, FLASH_NCS, SPI1_SCK_BUS | No IMU, no flash. |
| DRV_BIN1 | One bridge input is not driven. |

The cause at the buck: the power script (`power.py`) shapes each L1 power pour as the convex hull of its pads (D-069).
The hull of U201 pin 3 and C201–C203 covers U201 itself, so the pour walls in pins 1, 2 and 4. At Q101 the PP_S hull
walls in gate pin 2 and R101.

One more measured figure. The copper path of PP_S between Q101's two source pads is 0.84 mm wide on the re-layout. The
power map asks for no neck below 2.2 mm on that path (`docs/power-map.md`). `power.py --joins` now measures it
(`pour_widths`); the links added here do not change it.

## 6. Trials

Each trial is a scratch copy of the re-layout given pass 5 (`escape.py --route left --inner --small-vias`) in the order
named, then `reach.py`. Open connections are MCU signals / the rest; pins short are those that miss an IC or a
connector.

| Trial | Board | Order | Open | Pins short |
|---|---|---|---|---|
| D-072 | re-layout | - | 41: 17 / 24 | 11 |
| t1 | re-layout | IMU and flash lines first, then the rest | 35: 11 / 24 | 7 |
| t2 | re-layout | J301's lines first, then the rest | 36: 12 / 24 | 8 |
| t3 | re-layout less ENC_L_Z, ENC_R_Z, DRV_NSTALL (`--take-up`) | J301's and the north lines, then IMU and flash | 32: 8 / 24 | 6 |

- Order matters as much as room: t1 and t2 differ only in order and close different lines.
- Without the three signals four more MCU lines route (t2 against t3). The owner allowed the drop, so it is made
  through the schematic (section 7).
- Detours, reported as the plan asks: FLASH_NCS 10.7 mm direct, 63.1 mm with four vias in t3; LED_GREEN 6.2 mm direct,
  77.8 mm in t2. Both are static lines. A candidate with such a route is kept only when nothing shorter exists.

### Pass 5 after the local fixes

The start is the re-layout with section 7's steps 1 to 3 (36 open: 17 / 19). Each trial gives pass 5 in the order named.
The closing chain of section 7 follows for o2 and o3.

| Trial | Order | Open | Pins short |
|---|---|---|---|
| o1 | IMU and flash lines; J301's and the north lines; every open connection | 25: 8 / 17 | 7 |
| o2 | J301's and the north lines; IMU and flash lines; every open connection | 26: 8 / 18 | 6 |
| o2 + closing chain | - | 24: 7 / 17 | 5 |
| o3 | Nine short MCU nets; every open connection | 25: 8 / 17 | 7 |
| o3 + closing chain (**the re-layout after D-073**) | - | **23: 7 / 16** | **6** |

- The nine nets of o3: LED_GREEN, BOOT0, SWDIO, VCP_TX, VCP_RX, NRST, FLASH_NCS, SPI1_SCK_BUS, VBAT_SENSE.
- o1 and o3 end with the same open connections.
- o2 routes SWDIO (two vias) and VCP_TX (four vias), which o3 leaves open. It leaves IMU_INT and SPI1_SCK_BUS open,
  which o3 routes. The two sets compete for the same room at U301: the order decides which one gets it.
- The re-layout holds o3's board: one connection fewer. o2's board has one pin fewer short and it has SWD (SWDIO and
  SWCLK), but the flash has no clock and the IMU has no interrupt. Neither board can be built, so the count decides.
- o2's `--nets` lists, to build it again: first `SWDIO|VCP_TX|VCP_RX|LED_GREEN|NRST|BOOT0|DRV_BIN1|LED_DATA|NFC_RF_DIS`;
  then `FLASH_NCS|IMU_INT|IMU_NCS|IMU_SCK_BUS|SPI1_SCK_BUS|VBAT_SENSE|IMU_MISO|GND` plus the first list; then none.
- No route is over twice its direct length or has more than four vias. The longest ratio is IMU_MISO: 25.9 mm direct,
  49.3 mm routed, four vias. FLASH_NCS: 10.7 mm direct, 17.5 mm routed, three vias.

### What stops the seven open MCU signals now

`escape.py --why` on the re-layout after pass 5:

| Signal | Open between | Verdict | On the pocket's border |
|---|---|---|---|
| SWDIO | U301's via and J301 pin 4 | Enclosed, 1.2 mm from U301 | +3V3's via, DRV_AIN2's, SWCLK's and DRV_AIN1's tracks |
| VCP_TX | U301's via and J301 pin 14 | Enclosed, 1.2 mm from U301 | ENC_L_B's track, SPI1_MISO's via, DRV_RESET's and SPI1_MOSI's tracks |
| VCP_RX | U301's via and J301 pin 13 | Enclosed, 0.8 mm from U301 | The same four, and VCP_TX's via |
| NRST | U301's via and TP301, J301 pin 12 | Enclosed, 1.2 mm from U301 | ENC_R_B's and ENC_L_A's tracks, Y302 pad 2, DRV_RESET's via |
| LED_DATA | U301's via and TP801, U804 | Enclosed, 1.2 mm from U301 | DRV_BIN2's, DRV_NFAULT's and BOOT0's tracks, DRV_BIN1's via |
| NFC_RF_DIS | U301's via and R804 | Enclosed, 0.8 mm from U301 | DRV_NFAULT's and DRV_SCS's tracks, DRV_SCS's via |
| IMU_SCK_BUS | R705 and U701 pin 23 | A wall across the search window | - |

Six of the seven are enclosed within 6 mm of U301. Before the local fixes it was five of 17, under the third that gate
G0 asks. Now the fan-out at U301 is the cause, so the next step is at the package: other pins (section 8.3) or a rip-up
of the lines that fence these six.

### U301's decoupling capacitors on the back (stopped, no verdict)

A scratch trial put U301's seven decoupling capacitors on the back, to free its fan-out. The owner stopped it before
pass 5, so it has no verdict. What it showed up to there:

- Start: the re-layout without its routing passes (the board of `8e7d0ea`, today's schematic), with the fan-out of 35
  pins.
- `escape.py --caps-back` puts the seven on the back: 0 DRC errors, parity 0. Six sit under their
  pin (0.07 to 0.10 mm off). C304 sits 0.90 mm from pin 1.
- After `--route mcu`, with the capacitors on top (arm A) and on the back (arm B):

| Arm | Pins short | Open: MCU signals | Open: the rest | Capacitors joined to their pin |
|---|---|---|---|---|
| A: on top | 16 | 24 | 213 | 2 of 7 (2.13 and 2.70 mm) |
| B: on the back | 14 | 20 | 212 | 4 of 7 (1.05 to 2.26 mm, one via each) |

- Three capacitors stay open in arm B. Pin 30 faces ST's RF strip. Pins 68 and 1 end in ST's stubs in U301's
  corner, and the router allows no via under a body.
- The passes simple, short and long ran in both arms; pass 5 did not. The figures are mid-chain: they do not compare
  with the re-layout's 23 open connections and 6 pins short.
- The cost at JLCPCB, five boards, assembly fees without parts and boards (76 BOM lines, 49 of them extended; help
  page "PCB Assembly Cost", dated 2026-10-22): Economic, top side only, $160.14; Standard, top side only, $166.97;
  Standard, both sides, $200.74. Parts on the back need Standard: $40.60 more than Economic.
- Parts on the back stay the owner's decision (D-048). The step refuses the board itself.
- Since D-096 no assembled part is on the back (`planes.py --top`: U301's 18 back-side parts on top, out of the
  signal pins' fan-out lanes): the board takes Economic top-side assembly, $40.60 less than Standard both sides by the
  figures above. Re-quote before ordering: the figures are from 2026-10-22.

## 7. What changed on the re-layout

1. **Three signals dropped through the schematic** (owner, 2026-12-06): ENC_L_Z (PC5), ENC_R_Z (PC3) and DRV_NSTALL
   (PB2, with R516). The buffers' third channels keep a grounded input and an open output; DRV8711 pin 19 is open.
   `sync.py`, then `escape.py --dead` took their copper off the board.
2. **Ground pads on cut-off fill pieces**: `fill.py --islands` gives a piece a via where one fits;
   `power.py --joins` links the others to the nearest ground via (U201 pin 1, Y301 pad 2).
3. **Pins walled in by an L1 power pour**: `power.py --joins` lays PP_G (twice) and BUCK_BST through the pour at
   0.2 mm and takes a link back when a pour's path gets narrower.
4. **A via in a pin's only exit**: `escape.py --unblock` moves DRV_BIN2's via 0.87 mm up its own track. It stood
   0.035 mm from the only track that leaves U501 pin 12. DRV_BIN1 then routes: both its connections close.
5. **Pass 5 again**, in o3's order (section 6): 11 more connections close (34 to 23, with step 6).
6. **The closing chain**: `escape.py --unblock` and DRV_BIN1 (step 4), `tidy.py --apply`, `fill.py --islands`,
   `power.py --joins`, `fill.py --islands`, `pcb_rules.py apply`.
   - `--joins` now checks a new via against L3's tracks. Its routes use L1 and L4, so one ground via landed on
     DRV_AIN2's L3 track in the first run.
   - `--islands` now takes out bare slivers. The centre of IMU_INT's new L3 track is 0.34 mm below ST's L3 ground.
     Two pieces of our L3 ground, 0.064 mm high, stayed between them; they touch no pad, via or track. Each gets a
     no-fill rule area of its own shape. ST's fill loses 0.07 mm² beside them: four wedges thinner than the fill's
     minimum width.

**The re-layout after D-073: DRC 0 errors, parity 0, 23 open: 7 on MCU signals, 16 elsewhere; 6 pins miss an IC or a
connector** (D-072: 41, 17 / 24, 11). No part moved: the 97 locked footprints and the 155 free ones stand where D-072
left them. Pictures of the pins that reach their parts, on the board and at U301 (`shots.py --name reach`): in git
history (D-105).

The kit's gates, the same command before and after (`pcb_rules.py check --fab jlcpcb --allow-unrouted`):

| Metric | D-072 | After D-073 |
|---|---|---|
| Shorts, clearance, acute or right-angle corners, track junctions | 0 | 0 |
| zone_islands | 0 | 0 |
| jogs | 1 | 1 |
| dangling | 18 | 11 |
| unstitched_ground | 10 | 9 |
| gnd_plane_splits | 3 | 5 |
| signal_over_plane_gap_mm | 470.8 | 543.2 |
| detour_p90 | 1.63 | 1.69 |
| segments_per_connection_p90 | 8.29 | 10.00 |
| vias_per_connection_max | 4 | 4 |
| long_diagonals | 203 | 211 |
| nets_in_default / tracks_below_class_width | 2 / 86 | 2 / 86 |

Two get worse, and both come from more signals on L3. L3's ground fill is in six pieces (four before), and signal
tracks run 72 mm more over gaps in their nearest plane. L2 stays solid under L1. B.Cu's nearest plane is L3, so each new
L3 track costs B.Cu some reference.

Still open, each with its cause:

| Open | Cause | Way out |
|---|---|---|
| SWDIO, VCP_TX, VCP_RX, NRST, LED_DATA, NFC_RF_DIS | Enclosed at U301's fan-out (section 6) | Other pins, or a rip-up at U301 |
| IMU_SCK_BUS | A wall between R705 and U701 | Section 8.3 |
| U201 pin 4 (GND), BUCK_EN | The pour's shape and C203's place | Section 8.2, the owner's gate |
| U301 pins 30 / 33, C301, C302 (+3V3, 3 connections) | ST's pin-30 via fails JLCPCB's hole-to-copper | `docs/rf.md` §11 |
| C303, C305, C306 pad 2 (GND); C305 pad 1 (+3V3) | Fenced by SPI1_MISO's via and SPI1_SCK's track | A rip-up of those lines, or section 8.1's pads |
| D505 (VBAT, MOT_R_P) | Enclosed by TI's ground pour and its own track | A hand lane; the clamp's place is the owner's (D-060) |
| TP501, TP502 (SENSE_A / B) | A link would cut TI's pours | Section 8.1 |
| IMU_REGOUT | Fenced by IMU_MISO's pad and via at U701 | A rip-up of IMU_MISO at U701 |
| NFC_AC1, 2 | AE801's three pads numbered 2: no routing gap | None needed (D-069) |

What the board cannot do as it stands: no programming or console (SWDIO, VCP), no reset from J301, no IMU (its clock),
no LED chain, no 5 V or 3.3 V (U201 pin 4).

## 8. For the owner

Three things need a decision. None is applied to the re-layout.

### 8.1 Test pads to remove

The re-layout had 45 test pads. TP701, TP702 and TP703 left the schematic with the IMU's own bus (D-074), so 42 are
left. The owner allowed some to go (2026-12-06). These five are proposed, each with its reason:

| Pad | Net | mm from U301 | Why it can go |
|---|---|---|---|
| TP501 | SENSE_A | 68 | Open. Its link would cut TI's pour. A stub on a Kelvin node adds error; probe at R509 pad 1. |
| TP502 | SENSE_B | 63 | As TP501; probe at R512 pad 1. |
| TP301 | NRST | 13 | NRST is on J301 pin 12 and C317. Its link is one of the open connections. |
| TP706 | FLASH_NCS | 16 | Its track fences C306's ground pad. Probe at R702 or U702 pin 1 (SOIC). |
| TP804 | GND | 47 | Open. Five other ground pads stay (TP105, TP203, TP516, TP517, TP606). |

Kept on purpose: TP302 (BOOT0 has no other access), TP104 (the battery divider's node), TP509 (routed by D-073), every
supply pad and every drive pad.

No trial ran without these pads. The gain is not measured: it is room at U301's south-east corner and three open
connections that go with their pad (SENSE_A, SENSE_B, NRST's pad link).

### 8.2 The buck's input loop

U201 pin 4 is the buck's power ground. It has no copper on the re-layout, so the board has no 5 V and no 3.3 V. A thin
link is wrong there: the pin closes the converter's hot loop (`power-pcb-layout` §3.1, TI's layout example for the
TPS62933). BUCK_EN at pin 2 is open for the same cause.

Today (picture: in git history, D-105): C203 (100 nF) stands 2 mm east of the pins. Its ground goes down a
via. C201's ground (10 µF) is a 0.15 mm track 5 mm long. The VBAT pour covers U201 and walls in pins 1, 2 and 4.

Proposed (picture: in git history, D-105): the power script (`power.py --buck`) makes it on a scratch copy:

| Item | Today | Proposed |
|---|---|---|
| C203 | (76.90, 75.75), 90° | (75.00, 78.195), 0°: pad 1 under pin 3, pad 2 beside pin 4 |
| C201 | (75.90, 79.30) | (75.90, 80.07): 0.77 mm down, behind C203 |
| Pin 3 to C203 pad 1 | through the pour, 2 mm | a straight 0.3 mm track, 0.6 mm |
| Pin 4 to C203 pad 2 | none | a 0.3 mm track, 1.1 mm |
| Ground vias | one, 0.9 mm from C203 | two 0.6 / 0.3 mm beside C203 pad 2, tied to C201 pad 2 at 0.5 mm |
| VBAT vias to the L3 corridor | two at the pour | two beside C203 / C201 pad 1, one at C202 |
| `L1_VBAT_BUCK` | the hull of four pads, over U201 | C203 pad 1, C201 pad 1 and their two vias |
| BUCK_EN | open | 0.15 mm from pin 2 west and down to R201 pad 2 |
| C202 | in the pour | on the L3 corridor through its own via (second bulk capacitor) |

Coordinates are the board's, in mm. The hot loop shrinks from about 2 mm × 2.5 mm through a via and the L2 plane to
about 1.6 mm × 0.6 mm on L1. Spacing between the three parts' pads is 0.5 mm or more (D-052).

Measured on a scratch copy of the re-layout with the drops: 0 DRC errors, parity 0, open connections 36 → 34 (U201 pin
4, BUCK_EN). No anchor moves: U201, C201, C202 and C203 are not locked.

**Gate:** it moves two parts, so the owner signs it from the two pictures. Then `--buck` loses its scratch-only
guard, the placement script gets the two spots and the power script builds the pour from `BUCK_POUR`.

### 8.3 The IMU's pins

D-074 put the IMU on SPI1 in the schematic: IMU_SCK, IMU_MOSI and IMU_MISO are gone, on the board too since D-075;
its layout is the owner's (2026-12-07). Two IMU lines still leave U301 on its west side, 142° off their part. This map would turn them to the south side (ST DS11929,
`pin-data/stm32wb55rgvx_vfqfpn68.csv`):

| Signal | Today | Proposed | Function on the new pin |
|---|---|---|---|
| IMU_NCS | PB12 (pin 46, west) | PD0 (pin 61, south) | GPIO |
| IMU_INT | PC6 (pin 50, west) | PC12 (pin 60, south) | EXTI12 |

Both lines are routed today. The map is not routed. A map that scored better routed worse once (D-072, e1), so the
routed count decides, not the score.
**Gate:** the owner approves the map before a routed trial. The firmware's new target follows the accepted map.

### 8.4 A parity gap that was there before

`python3 scripts/check_pinmap.py --firmware` reports `eepromScl` and `eepromSda` (PB10, PB11) with no row in
`pin-data/pinmap.csv`. The re-layout's map never had them; CI runs the check without `--firmware`. After D-073's drops
it also reports `leftIndex` (PC5) and `rightIndex` (PC3): the firmware still names the two index inputs. Both belong to
the firmware's new target for this board.
