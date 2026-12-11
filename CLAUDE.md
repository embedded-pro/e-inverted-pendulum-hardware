# e-inverted-pendulum-hardware — Claude Code Instructions

Hardware for the self-balancing robot whose firmware lives in
`embedded-pro/e-inverted-pendulum`. The PCB is also the robot's chassis. The full
plan, with every decision and phase gate, is in `docs/plan.md`. Read it before changing anything.

## 1. Skills: load before working

The `hardware-design` plugin (marketplace `hardware-skills`, registered in
`.claude/settings.json`) holds the design rules. Load the matching skill before the work:

| Work | Skill |
|---|---|
| MCU support circuitry, decoupling, crystals, debug, GPIO/ESD | `mcu-circuit-design` |
| Battery divider, ADC drive, encoder input conditioning | `analog-circuit-design` |
| ngspice suite under `simulation/` | `circuit-simulation` |
| DRV8711 bridge, buck, power path, high-current copper | `power-pcb-layout` |
| STM32WB RF path, IPD, antenna, crystal, SMPS near RF | `rf-layout` |
| Connector ESD (encoders, Qwiic, battery) | `interface-layout` |

## 2. Sources of truth

- **Firmware is the requirement source.** Every hardware requirement in
  `docs/requirements.md` traces to a firmware `REQ-*` ID or to a decision in
  `docs/decisions.md`.
- **Pin map:** `pin-data/pinmap.csv`, validated by `scripts/check_pinmap.py` against the
  package and alternate-function data extracted from ST DS11929. It must stay
  1:1 with `targets/platform_implementations/st/` in the firmware for every pin the firmware
  already uses. The decided exceptions on r2: the index lines and nSTALL (D-073), the IMU on SPI1 (D-074), no signal on
  U301's antenna side, pins 18–34 (D-087).
- **Component values:** the KiCad schematic, once it exists. Simulations read values from
  `*.kicad_sch`; proposed changes live in the `PROPOSED` dict until accepted.
- **Parts:** `bom/parts.csv` carries the LCSC number for every line. `scripts/jlc_stock.py`
  checks it against JLCPCB before an order and before a schematic freeze.

## 3. Rules

- Every number needs a source: a datasheet (ID and section), app note, firmware file and line,
  or a script in `simulation/` that reproduces it. Unsourced numbers are marked
  **ASSUMPTION** and listed in the doc's open-items section.
- JLCPCB is the fab and assembler (D-036). Prefer parts in stock, basic before extended; footprints
  must match the LCSC part's package exactly.
- Stack-up: JLC04161H-7628, 4-layer 1.6 mm, 1 oz outer / 0.5 oz inner. L2 is solid GND and is
  never cut, except the copied MB1355 cut-out under the RF line (D-037; on r2 under RF1 and FL401 only, D-094) and the
  NFC coil keep-out (all layers, D-039). On r2, L2 is one GND pour over the whole board (D-088) and L3 is a power plane:
  +3V3 over the board, VBAT and +5V islands, ST's ground under the RF box, no signal tracks (D-089, superseding D-072's
  L3 signals; D-094).
  Design rules are JLCPCB's (`pcb-design-rules`, D-036).
- The RF corner (MCU, RF path, antenna tab, SMPS, crystals) is a literal copy of ST's NUCLEO-WB55 MB1355 rev D-01
  (D-037, `docs/rf.md`). Change it only with ST's reference in hand; ST's files stay in the gitignored `reference/`.
  The decided exceptions on r2: the tab's outline is an arched ear (D-076); U301's decoupling and BOOT0 pull-down on
  top at fixed spots 1.9–10.2 mm out, clear of the signal pins' fan-out lanes (2 mm or more on the right side), each
  with its own track and via, and its SMPS parts on ST's lands (C309, C314, L301 nudged 0.05 mm for D-052) with ST's
  copper and vias (D-096, after D-084 / D-090 / D-093 had them on the back); VDDRF fed by B.Cu from C307; no assembled
  part on the back; ST's strip
  pours, L2 cut-out and keep-outs cut to the RF corridor x −25.0..−10.66 (D-088), then to the RF box x −25.0..−17.35;
  the line from FL401 to the pi is ours: 0.3 mm over L2, 50 Ω, one straight run FL401 → R401 → C401, a 1.2 mm via
  fence, C401 (not fitted) turned across its top (D-094, D-095); ST's ground vias at 0.25 / 0.15 mm, same centres
  (D-097). RF1's track to FL401, FL401, the pi's fitted parts and
  the antenna stay ST's.
- The NFC corner (M24SR64-Y, ANT14 coil, tuning caps, copper) is a literal copy of ST's X-NUCLEO-NFC01A1 MB1163 rev C-01
  (D-039, `docs/nfc.md`), under the same rule. The decided exception on r2: the coil is ours, round, in the right ear
  (D-079); the tag, its capacitors and its copper stay ST's.
- The motor-driver power stage (DRV8711, CSD88537ND bridges, shunts, net ties, support caps, copper) is a copy of TI's
  BOOST-DRV8711 (D-040, `docs/drive.md`), under the same rule; our extras sit beside it. The decided exception on r2:
  TI's 12 pours are gone (D-077); the stage's power copper comes from the board's pours, drawn by the owner; TI's GND
  and signal vias are 0.25 / 0.15 mm, its VBAT, phase and sense vias keep TI's size (D-097).
- Phases have gates (`docs/plan.md`). Do not start a phase before the previous gate is
  signed off by the user.
- Layout: the user places the anchors and they are never moved (`power-pcb-layout` §1).
- Visuals in docs: Mermaid or ASCII only.

## 4. Tooling

- KiCad 10 (`kicad-cli`, 10.0.8 from `ppa:kicad/kicad-10.0-releases`): ERC, DRC, exports.
  `pcbnew` SWIG still imports in 10.0.x. It is built for the system Python (3.12 on Ubuntu 24.04): where `python3` is
  newer, put a `python3` link to it first in `PATH` (the cloud sessions use `/opt/kicad-python/bin`).
  `schgen/build.py` needs the `kicad-symbols` and `kicad-footprints` packages.
- ngspice, plus Python 3 with numpy, scipy, matplotlib and spicelib.
- `python3 simulation/sizing.py`: motor/drive sizing (S0).
- `python3 scripts/check_pinmap.py`: pin map validation.
- `python3 scripts/gcpw.py`: 50 Ω GCPW width/gap for the stack-up, ST's line and r2's 0.3 / 0.2 mm line (`docs/rf.md`).
- `python3 scripts/nfc_coil.py`: ANT14 inductance and resonance on ST's board and ours (`docs/nfc.md`).
- `python3 simulation/smps_loop.py`: U301's SMPS input loop (VDDSMPS → C318 → VSSSMPS) on r2 (D-097: ST's lands, ST's
  vias at 0.25 / 0.15; the records D-096 at ST's 0.3 / 0.2, D-093 and D-090, C318 on the back), against ST's MB1355, as
  a sum of partial inductances; writes
  `simulation/results/smps_loop.json`.
- `python3 scripts/nfc_round_coil.py`: r2's round NFC coil (D-079): inductance by two methods, f0 with ST's capacitors,
  `simulation/results/nfc_round_coil.json` and the footprint `NFC_Coil_Round_26.6mm`. It writes nothing when a check fails.
- `python3 scripts/nfc_field.py [--tests] [--no-convergence] [--picture]`: r2's round coil at 13.56 MHz, alone and
  with the pours, SW101, the buck and the battery round it, and ANT14 the same way (`docs/nfc.md`, "Field-solver
  check"). The solver is `scripts/peec.py` (straight filaments, loop analysis, numpy). Known-answer tests gate the
  cases. It reads r2's board and writes only `simulation/results/nfc_field.json`; pictures go to the gitignored
  `simulation/work/nfc_field/`. It needs the Python with `pcbnew`, and about 40 minutes with the convergence runs.
- `python3 scripts/design_calcs.py`: values -> `scripts/schgen/values.json`, `docs/design-calcs.md`.
- **Two boards (D-066, D-067):** `hardware/e-inverted-pendulum-r2/` (rev B) is the design; `hardware/e-inverted-pendulum/`
  (rev A) is frozen as committed: no script writes its schematic or PCB any more. The libraries stay in the rev A folder,
  shared (new footprints are added there; existing ones never change).
- `python3 scripts/schgen/build.py`: regenerate r2's schematic (rev B) from `scripts/schgen/design/*.py` (D-020, D-033,
  D-067). Sheets follow e-psu-hardware: one titled box per functional block, circuits wired with `rail` / `link` / `path`,
  a design note in each box, `sh.desc` for the root page. Fails on layout lint.
- `python3 scripts/schgen/make_footprints.py`: the project footprints drawn from datasheet land patterns (XT30, switch,
  holes, Samtec FTSH-107 DV-K for J301, D-068), each with its source in its description.
- `python3 scripts/schgen/check.py`: the exported netlist matches `scripts/schgen/expected.json` (names included).
- `python3 scripts/schgen/check_equivalence.py <rev | file.net> [--project e-inverted-pendulum]`: same parts, fields and
  connectivity as a git revision (r2 by default); run it after any drawing-only change. `scripts/schgen/render.sh`:
  build, check, `docs/schematic.pdf` (r2), sheet PNGs.
- `python3 scripts/check_netlist.py` / `check_library.py` `[schematic]`: netlist and symbol/footprint checks (r2 by default).
- **The first board's layout scripts below** (`board.py` … `render.py` without `--board`) work on the frozen rev A
  board (D-067); r2's chain is listed after them.
- `python3 scripts/pcb/board.py --rules <pcb_rules.py>`: update the PCB from the schematic (footprints, nets, net classes
  from `docs/power-map.md`, JLCPCB rules, D-036). Placement is the owner's (D-032): it never
  moves or reshapes what is on the board; it adds missing items (new parts go to the first free spot in the staging
  area) and removes parts deleted from the schematic. Only the test pads' net names show on the silkscreen; every
  reference is on F.Fab (D-035, D-052). `--stage-all` is a one-shot reset to staging.
- `python3 scripts/pcb/silk.py [--check | --relayout]`: the test pads' net names at JLCPCB's 1.0 mm / 0.15 mm, clear of
  every label, outline, pad, via, body and the edge, next to their pad (D-041); every other reference on F.Fab, sized
  inside its part (D-052). `board.py` and the paste scripts run it last; run it after moving parts in KiCad. Clean
  labels never move; `--relayout` lays them all out afresh.
- `python3 scripts/rf_reference.py`: ST's MB1355 files (`reference/mb1355/`, gitignored, OPLA) -> `scripts/pcb/mb1355_rf.json`
  and the `MB1355_*` footprints (D-037).
- `python3 scripts/pcb/rf_block.py --apply`: paste the MB1355 RF corner (one shot; no-op once U301 is on the board).
  The scripts lock nothing: locking is the owner's, in KiCad (D-045).
- `python3 scripts/pcb/ungroup_copies.py --apply | --exclusions`: the three copies without groups or pours (D-046), and the
  copied routing's corners as DRC exclusions in the project (`--exclusions` recomputes them: none since D-053).
- `python3 scripts/pcb/pours.py --apply`: the solid L2 GND plane over the board, ST's RF-strip pours and the L2 cut-out,
  ST's NFC B.Cu ground, TI's 12 drive pours, and the board's rule areas; fills the zones (D-053). One shot.
- `python3 scripts/pcb/tidy_copper.py --apply`: exact 45° bends (copied diagonals 1–500 nm off), branches started on
  pads, a ground tee turned into a via, vias moved to JLCPCB's 0.20 mm hole-to-copper (D-053). No-op when tidy.
- `python3 scripts/pcb/route_simple.py --apply`: routing pass 1 (D-054). Each net's islands joined closest-first: pad-to-pad
  links up to 8 mm on one layer (straight or one 45° bend, class width narrowed only to a narrower pad, ≥ 0.15 mm), GND
  ties between a part's adjacent pins, short gaps to free track ends / vias, and one GND via per island off the L2 plane.
  Skips PWR_4.2A (pours), the vendor copies' own connections and a crystal unless both nets route. No-op when nothing
  simple is left.
- `python3 scripts/pcb/vendor_gaps.py --apply`: routing pass 2 (D-055). The vendor copies' missing tracks restored from the
  references where their ends land (or up to a hop onto a part that moved), the rest of a copy's own open connections
  re-joined by `maze.py` at the vendor's width (crystals, switch nodes, RF: F.Cu, no via; crystals as a pair), TI's missing
  vias where they fit, one GND via per open vendor ground pad. No-op when nothing is left.
- `python3 scripts/pcb/power_pours.py --apply`: the power bus (D-056). L3 = `L3_VBAT` corridor (`placement.L3_VBAT`) +
  `L3_GND`; `BUCK_SW_QUIET` on L3 / L4; L1 pours from `placement.L1_POWER`; VBAT via arrays (5 × 0.3 mm at Q101, 2 at the
  buck) and one via per VBAT pad off the plane; TP102 joined. Checks necks (L1 deflated 1.1 mm, L3 5.6 mm). One shot.
- `python3 scripts/pcb/route_maze.py --apply [--max-length 8]`: routing passes 3 / 4 (D-057, D-058). Each net's islands
  joined closest-first by `maze.py` (F.Cu / B.Cu, ≤ 2 vias, no jogs); `--max-length` = pass 3 (short, vias costly),
  without = pass 4 (by priority: encoders, VBAT_SENSE, DRV8711, SPI, I2C, SWD, supplies); in both, the MCU's +3V3 / VDDA
  pins within 10 mm of U301 go first (D-059). Skips PWR_4.2A and the crystals (CLK). Widths are the classes' (D-062: 0.15 mm below 1 A); 3 tries per island gap, in rounds until one routes nothing (several minutes to an hour). GND fills outside
  TI's bridges and ST's B.Cu strip below z 103 give way (D-058). No-op when nothing routable is left.
- `scripts/pcb/maze.py`: the grid router (0.05 mm, F.Cu / B.Cu, 45° turns only, layer-direction costs, ≤ 2 vias, every
  segment and via checked exactly) that `vendor_gaps.py` and `route_maze.py` use.
- `python3 scripts/pcb/route_phases.py --apply`: the four motor phases from TI's strips to J601 / J602 (D-060): each
  motor's pair on F.Cu across the top of the bracket strip, 0.8 mm; the SS34 clamps on their own strips with a GND via
  under the body; C502 beside C507; C603 turned; the phase test pads on their tracks. Checked exactly; one shot.
- `python3 scripts/pcb/gnd_fills.py --apply`: L1_GND / L4_GND fills over the board, outside the vendor copies' areas and
  the keep-outs, lowest priority; 0.3 / 0.6 mm stitching vias on a 5 mm lattice (not in the RF strip, the NFC area or L3's
  VBAT corridor), plus one GND via per cut-off piece of TI's GND fills (D-061). One shot.
- `python3 scripts/pcb/ripup.py --apply`: take up the routing of passes 1, 3 and 4 (the tracks and vias they added, known
  from the history: 86255bf vs 90d12ca, 6926847 vs ae59e46); the copies, pass 2, the power bus, the fan-out, the GND
  lattice and the pours stay (D-059). No-op once gone. Re-route with `route_simple` then `route_maze` (pass 3, pass 4).
- `python3 scripts/pcb/improve_placement.py --study | --apply <groups>`: the ratsnest's length (per-net Manhattan MST, the
  pcb-design-rules skill's measure) and the parts / groups whose move would shorten it; `--apply` moves the named groups
  (`j301`, `mcu_tp`, `flash`, `imu_tp`, `drive_tp`) each by the shortest-total translation that passes `place_block`'s
  checks, the pours, the keep-outs and a clean silk spot for every name, and writes the new spots into `placement.py`
  (D-059). Run it on a board without passes 1, 3 and 4.
- `python3 scripts/nfc_reference.py`: ST's MB1163 Gerbers (`reference/mb1163/`, gitignored) -> `scripts/pcb/mb1163_nfc.json`
  and the `MB1163_*` footprints (D-039). `python3 scripts/pcb/nfc_block.py --apply`: paste the NFC corner, as rf_block does.
- `python3 scripts/drv_reference.py`: TI's BOOST-DRV8711 PcbDoc (`reference/boost-drv8711/`, gitignored) ->
  `reference/boost-drv8711/boost_drv8711.json` (gitignored, D-063) and the `BOOST_*` footprints (D-040). `python3 scripts/pcb/drv_block.py --apply`: paste it.
- `python3 scripts/pcb/place_block.py --apply <block>`: place a block of parts at the owner's spots from `placement.py`, once
  (`--replace` moves a placed block to its changed table): `motor_io` = J601 / J602 at the side edges
  with their encoder chains and supply (D-042, D-044); `imu_memory` = the IMU on the centre line, the flash and the
  EEPROM left of the MCU (D-043); `power` = the TPS62933F buck and the TLV75533P LDO right of the power entry, to TI's
  layout guidance (D-049); `power_entry` = J101, F101, Q101 and their parts at the left edge, the owner's arrangement
  (D-047, D-052); `leds` = the 12 RGB LEDs as two square rings in the centre, their caps, the chain's driver and
  the status LED (D-050); `rest` = the power switch and the Qwiic port at the left edge, the support parts at their
  pins and the test pads in rows per block (D-051). The tables hold the owner's positions from KiCad (D-047): after
  moving parts, update them so `--replace` changes nothing; parts parked off the board (MC1–MC4, MH1 / MH2) are not in
  them. It refuses a spot that touches a courtyard, other-net copper or a silk outline, puts a pad under another
  part's silkscreen, or breaks JLCPCB's assembly spacing (0.5 mm between parts, 2.5 mm body to edge, D-052).
- `python3 scripts/pcb/respace.py --check | --apply`: JLCPCB's assembly spacing (IPC-7351B medium density: 0.5 mm
  between neighbouring parts' pads and bodies; 2.5 mm from a body to the edge, D-052). `--apply` moves the parts no table
  holds by the smallest step, tracks kept at their angles, a vendor's track end staying on the moved pad; one shot,
  no-op when clean. Run `--check` after moving parts.
- `python3 scripts/pcb/shift_block.py --apply drive | motor_left | motor_right`: move a placed block with its copper
  (tracks and vias inside its courtyards' box, on its nets) to the target of its anchor in `placement.py`; refuses on
  any clash or spacing break; no-op once there (D-050, D-052).
- `python3 scripts/pcb/mcu_escape.py --fanout | --decoupling`: a 0.2 mm stub and a 0.15 / 0.25 mm via from every MCU pin
  another part uses, staggered in two rows, clear of the crystals and the RF nets; then the MCU decoupling caps at ST's
  lands, the Nucleo's spots or the nearest free spot to their pin, top side (D-048). One shot each; no-op when done.
- `python3 scripts/pcb/gnd_vias.py --apply`: GND vias on a regular lattice, 0.15 / 0.25 mm: 33 in U301's exposed pad
  (0.8 mm, in the paste gaps) and a 1.2 mm stitching grid over ST's RF ground strip, skipping points that don't fit
  (D-049). One shot; no-op when done.
- `python3 scripts/pcb/render.py`: per-layer, side, overview and 3D renders into `docs/images/` (`--board`, `--views`:
  the r2 board's into `docs/images/r2/`).
- The r2 board (`hardware/e-inverted-pendulum-r2/`, D-066), started afresh with the plugin; the first board is untouched:
  plugin `pcb-placement/sync.py` (footprints from the schematic) → `python3 scripts/pcb/r2_seed.py --apply` (one shot:
  outline, drawings, rule areas, holes and the owner's 83 anchors from the first board, locked; placement keep-outs over
  the bracket strip and ST's RF strip) → plugin `netclasses.py apply` and `pcb_rules.py apply --fab jlcpcb
  --netclasses` → plugin `place.py optimize --seed 1 --effort 3` → `python3 scripts/pcb/r2_place.py --apply` (98 support
  parts at the pins they serve, `ATTACH`; the clamps and C502 at D-060's spots; repeatable) → plugin `place.py optimize
  --only <test pads>` → `python3 scripts/pcb/r2_place.py --silk` (D-052) → plugin `place.py gate --baseline` (the first
  board's metrics). After a schematic change: `sync.py`, net-class patterns for new nets in r2's `.kicad_pro` (as
  `docs/power-map.md`), `netclasses.py apply` and `pcb_rules.py apply`, new parts into `ATTACH`, then from
  `r2_place.py --apply` on.
- **r2 since D-075:** the owner reset r2's copper to the three vendor copies. r2's layout is the owner's
  (2026-12-07): run no placement or routing script on r2 unless the owner asks. The r2 copper, routing and re-layout
  chains below (D-069 to D-073) are the record of the routed board.
  - `python3 scripts/pcb/r2_reset.py --apply` (one shot, D-075, D-077): takes every track and via off r2 but the
    copies' (`r2_copper.chosen`, less the D-049 lattice and D-060's phases), every pour but ST's five (`POURS`), and
    the `no fill: sliver` areas. No part moves. Since D-078 it refuses to run: TI's stage is off its first-board spot,
    and the script knows TI's copper by those coordinates. `r2_copper.py` refuses for the same reason.
  - `python3 scripts/pcb/r2_ears.py --apply [--board PATH]` (repeatable, D-076): r2's top edge as two arched ears
    (three tangent arcs each, R 2 mm fillets to the dip), the left ear's two keep-outs grown over it and the `EAR_FOOT`
    no-pour area at the tab's foot. It checks the outline, ST's FR-4 near the antenna, the antenna's and the coil's
    distance to the edge and the pours' fills. It writes nothing when a check fails. Since D-101 it refuses r2: it
    draws the ears at their first spot and is D-076's record.
  - `python3 scripts/pcb/r2_blocks.py --apply [--board PATH]` (one shot, D-078, D-079), after the plugin's `sync.py`:
    moves whole blocks as one piece. The motor-driver stage goes under the MCU with TI's tracks and vias. SW101, the
    battery entry and the buck with the LDO go to the right edge, each turned 180°. AE801, the round coil, goes to the
    right ear. It draws `NFC_COIL` and `NFC_POUR_GAP` round the coil, parks the free parts a block covers beside the
    board (the owner places them) and lays the labels out (`silk.py`). It writes nothing when a check fails.
    `--report` prints the figures the documents quote; it reads only.
  - `python3 scripts/pcb/r2_moves.py --eyes | --stage | --nfc | --caps-back [--board PATH]` (one shot each, in that
    order, D-081 to D-086), after the plugin's `sync.py` and `r2_escape.py --dead` on the owner's 594f2ef; `--nfc` needs
    `nfc_round_coil.py` run first. `--eyes`: each 2 × 3 eye 4 mm out with its copper, the new top row, C210 down;
    `--stage`: the motor-driver stage +12.7 mm with the copper it owns (told apart by connectivity); `--nfc`: ST's NFC
    copy +5 mm and AE801's footprint replaced in place; `--caps-back`: U301's decoupling to the back under its pins
    (`r2_escape.py`'s placer, in passes). It refuses a step that is done or a board it doesn't recognise, and saves with
    every track's and via's own net (stale fills otherwise rename moved vias).
  - `python3 scripts/pcb/r2_planes.py --back | --mcu-vias | --strip | --planes | --decoupling | --c318 | --rf |
    --rf-straight | --top [--board PATH]` (one shot each, in that order, D-088 to D-096), after the plugin's `sync.py`
    on the owner's 4376cf2 with D-087's schematic.
    `--back`: U301's SMPS parts and R302 to the back with their copper taken up, every test pad to the back, the
    BATTERY_BACK rule area restored (pours that carried its name renamed); `--mcu-vias`: GND vias in U301's exposed
    pad; `--strip`: ST's strip pours, L2 cut-out and keep-outs cut to the RF corridor, its sides stitched; `--planes`:
    L2_GND over the board, L3_+3V3 with the L3_VBAT and L3_+5V islands and their feed vias; `--decoupling`: U301's
    GND / +3V3 pins and back-side pads joined to their planes, sharing a via where a pin and a pad meet; `--c318`: C318
    back on top on ST's C24 land with ST's VDDSMPS track and via, its back-side copper taken up; `--rf`: ST's RF_50
    line and RF_MATCH run replaced by a 0.3 mm line FL401 → R401 (moved beside FL401) → the pi, ST's strip vias thinned
    to a 1.2 mm fence, the strip's pours, keep-outs and L2 cut-out shrunk to the RF box; `--rf-straight`: that line
    as one straight run up FL401's column, R401 in it, C401 turned across its top; `--top`: U301's 18 back-side
    parts to top, the SMPS parts on ST's lands with ST's copper and vias, the rest at `TOP_SPOTS` on their own 0.2 mm
    tracks and vias, the owner's LED_GREEN legs under the SMPS lands to B.Cu, VDDRF fed by B.Cu from C307. Each step
    writes nothing when a check fails and saves as `r2_moves.save` does. Under KiCad 10's SWIG a zone made with
    `pcbnew.ZONE(other)` hangs the zone filler: build new zones from `pcbnew.ZONE(board)`.
  - `python3 scripts/pcb/r2_vias.py --check | --shrink | --defaults [--board PATH] [--project PATH]` (D-097): r2's vias
    at JLCPCB's smallest, 0.25 / 0.15 mm. `--check` reads only. `--shrink` (one shot) takes each via's net from the
    schematic through its copper, shrinks it at the same centre unless its net's class is PWR_4.2A, PWR_2A or SENSE or
    the smaller disc would lose a track end or a pad that no other copper of its net joins to it (D-098), takes up its
    teardrops and saves as `r2_moves.save` does; it writes nothing if any pad's connected group would change.
    `--defaults` (repeatable) sets every net class's via and the board's via list to 0.25 / 0.15 in the `.kicad_pro`:
    run it after the plugin's `netclasses.py apply` or `pcb_rules.py apply --netclasses`, which write 0.3 / 0.6 back.
    The buck's 8 GND vias at 0.6 / 0.45 mm (D-098) are kept for the converter's current: `--check` lists them.
  - `python3 scripts/pcb/r2_fix.py --spacing | --supplies | --routes [--board PATH]` (D-098, one shot each, in that order,
    `r2_vias.py --shrink` between `--spacing` and `--supplies`): the owner's review of dc7aa90. `--spacing`: JLCPCB's
    assembly spacing for U501's capacitors, R518, C306, R601 / R602 (`MOVES`, tracks kept at their angles), and one
    0.25 / 0.15 mm via per capacitor pad where two shared one (`TAKE_UP`, `OWN_VIAS`). `--supplies`: `L3_VBAT` over
    U501's VM vias, the buck's input and output copper, U701's GND, ST's pin-32 stub, one plane via per capacitor pad of
    every GND / +3V3 / +5V / VBAT island off its plane. `--routes`: the supply pads no via reaches (`ROUTES`), by
    `maze.py` on F.Cu / B.Cu. Before each step, teardrops on no copper of their net are removed; regenerate teardrops
    in KiCad afterwards. Teardrop fills do not block a new track (they refill round it). Each step writes nothing when
    a check fails and saves as `r2_moves.save` does.
- `python3 scripts/pcb/r2_d100.py --apply [--board PATH]` (one shot, D-100), after the plugin's `sync.py`: SW101 and
  the 21 parts of D-100 at the pins they serve (`r2_place.py`'s rules), the test pads on the back; takes up ST's NFC_GPO
  tracks on R810 pad 1. It refuses once SW101 is on the board.
- `python3 scripts/pcb/r2_height.py --apply [--board PATH]` (one shot, D-101): r2 12 mm shorter. Every item above
  z 18 (parts, the parked ones too, tracks, vias, zones, rule areas, drawings, the ears) moves down
  `placement.R2_DROP`; the side edges and the planes crossing z 18 keep their lower vertices; the strip, its holes and
  the bottom edge stay. It checks the strip's 0.2 mm clearance and every pad's connected group, saves as
  `r2_moves.save` does, and refuses once the ears' tops are lower. The design frame stays (z = 0 on the axle): z values
  above the strip in records before D-101 are 12 mm higher than on r2 now. r2's battery is `placement.R2_BATTERY`.
- r2's copper (D-069), in order:
  - `python3 scripts/pcb/r2_copper.py --apply`: the three copies' copper (tracks, arcs, vias) and pours plus the L2
    plane, copied from the first board's history by provenance (net, layer, ends, width), and D-060's phases.
    Repeatable: it adds only what r2 lacks.
  - `python3 scripts/pcb/r2_place.py --apply --only <refs>`: moves our parts that sit on copied copper, with the rest
    held. A spot is legal where the pads clear other nets by 0.2 mm (a full `--apply` keeps whole courtyards off
    copper, so it belongs before any copper of r2's own).
  - `python3 scripts/pcb/r2_power.py --apply` (one shot): the L1 power-entry pours, the L3 VBAT corridor and GND, the
    via arrays, the buck switch node, the thin VBAT branches and the clamps.
  - `python3 scripts/pcb/r2_power.py --joins` (repeatable): ties every loose pad of the deliberate nets (VBAT, the
    phases, the sense nodes and inputs) to its net's main copper.
  - `python3 scripts/pcb/r2_maze.py --fanout | --simple | --maze [--max-length 8]` (D-070, D-071, r2's routing): runs the
    first board's tools on r2 (`board.BOARD` set to r2 in its pcbnew stage), in this order:
    - `--fanout`: `mcu_escape.py`'s MCU fan-out;
    - `--simple`: `route_simple.py`, pass 1;
    - `--maze --max-length 8`: `route_maze.py`, pass 3;
    - `--maze`: `route_maze.py`, pass 4.

    Each step is a no-op once done. `--maze --relaxed [--nets REGEX]` is pass 5 (D-071): the connections left, with up
    to four vias, the 0.25 / 0.15 mm via too, a 25 mm window, 5× the expansions and six tries; `--nets` limits it to
    the matching short net names. `--board PATH` runs a step on a scratch copy of r2's folder (pass 5 takes about an
    hour). `--pin30` tries ST's pin-30 stub and via; it fails JLCPCB's hole-to-copper beside pin 29, so it isn't
    applied (`docs/rf.md` §11).
  - `python3 scripts/pcb/r2_route.py --apply [--passes 20] [--keep DIR]` (D-069, superseded by D-070, kept as the
    record): Freerouting 2.5.0 (Java 25) through the plugin's `route.py` for the rest. The skip list covers the classes PWR_4.2A / PWR_2A / SENSE / RF_50 / CLK, the
    switch nodes and the NFC coil. The scratch copy keeps tracks off L2 / L3 (power layers) and off the pours (D-058's
    give-way rules). Each class's via list is 0.6/0.3, 0.45/0.2, 0.25/0.15. It works round three `route.py` bugs
    (outline arcs, glob net classes, via padstacks).
  - `python3 scripts/pcb/r2_tidy.py --check | --apply` (repeatable): 90° corners become two 45° bends (0.5 down to
    0.05 mm), tees become vias (each track ends inside the via, on its own side), and the router's 0.075 mm necks are
    widened. Clearances are r2's rules written out. Copied copper is never touched.
  - `python3 scripts/pcb/r2_fill.py --apply [--board PATH]` (one shot): `gnd_fills.py`'s L1 / L4 GND fills and 5 mm
    stitching, on r2 (stitching vias keep clear of L3 tracks).
- r2's routing from the MCU out (D-072, replaces `r2_maze.py`'s passes 1, 3, 4 and 5 on r2; the fan-out stays):
  `python3 scripts/pcb/r2_escape.py --route mcu --inner --small-vias`, then `--route simple`, `--route short`,
  `--route long`, `--route left`, each with `--inner`, then `r2_tidy.py`, `r2_fill.py`, `pcb_rules apply`.
  - `--route mcu`: U301's supply hops first (D-059), then its signals, longest first; the other nets wait.
  - `--inner`: L3 as a third signal layer for the signal classes (`INNER_POWER`, `--inner-power MM` for PWR_* on L3).
  - `--small-vias`: the fan-out's 0.25 / 0.15 mm via too; `--nets REGEX`: only those nets; `--board PATH`: a scratch
    copy. `left` is pass 5's relaxed limits (D-071).
  - Tried, not applied to r2 (worse, D-072): `--spread` (our free parts out of the 22 mm square round U301), `--caps` (U301's
    decoupling caps further out), `--band` (ST's F.Cu strip ground gives way beside U301), `--via-free MM`,
    `--try-pins MAP` (scratch only).
- r2's re-layout study and its local fixes (D-073, `docs/relayout.md`). The first three read only:
  - `python3 scripts/pcb/r2_reach.py [--board PATH] [--json FILE]`: U301's signal pins that copper does not join to
    their parts, and the open connections in two groups (MCU signals; the rest). Judge a routing pass per group.
  - `python3 scripts/pcb/r2_floorplan.py --study [--board PATH]`: each signal's package side, its part's bearing, the
    off-side pins, the pin-order score, the free GPIO and a block map.
  - `python3 scripts/pcb/r2_escape.py --why --inner --small-vias [--nets REGEX] [--json FILE]`: per open connection,
    whether a legal path exists now, or how far the enclosed end's pocket goes and what stands on its border.
  - `python3 scripts/pcb/r2_shots.py [--board PATH] [--out DIR] [--name NAME]`: two pictures (board, U301 zoom) of the
    pins that reach their parts and those that do not.
  - `python3 scripts/pcb/r2_pinout.py [--board PATH] [--out FILE]`: U301's 68 pins, top view, each with its number, net
    and port, coloured by block, over the copper round it (`docs/images/r2/u301_pins.png`). Reads only.
  - `python3 scripts/pcb/r2_escape.py --take-up REGEX --board PATH`: scratch only, a what-if before a schematic drop.
  - `python3 scripts/pcb/r2_escape.py --caps-back --board PATH`: scratch only, U301's seven decoupling capacitors on
    the back under their pins. The trial stopped with no verdict (`docs/relayout.md` §6).
  - `python3 scripts/pcb/r2_escape.py --dead [--board PATH]`: after a schematic drop and `sync.py`, removes the copper
    of nets with fewer than two pads. Repeatable.
  - `python3 scripts/pcb/r2_fill.py --islands [--board PATH]` (repeatable): one GND via per cut-off piece of any ground
    fill with room for one (0.6 / 0.3, 0.45 / 0.2 or 0.25 / 0.15 mm). It also takes out bare slivers: a ground fill piece
    that touches no GND pad, via or track gets a no-fill rule area (`no fill: sliver`) of its own shape. It lays these
    areas afresh on each run.
  - `python3 scripts/pcb/r2_power.py --joins [--board PATH]` also joins PP_G, BUCK_EN and BUCK_BST through the L1 power
    pours (0.2 mm), and each ground pad on a cut-off fill piece to the nearest ground via (0.3 down to 0.15 mm). It
    takes a link back when a power pour's path gets narrower, a vendor's pour is cut or its via would touch a track on
    L3 (`pour_widths`, `vendor_areas`, `inner_clash`). U201 pin 4 gets no thin link: it sits in the buck's hot loop.
  - `python3 scripts/pcb/r2_escape.py --unblock [--board PATH]` (repeatable): moves the vias in `UNBLOCK` along their
    own tracks, out of a pin's only exit (DRV_BIN2's via beside U501 pin 12).
  - `python3 scripts/pcb/r2_power.py --buck --board PATH`: scratch only, the proposal for the buck's input loop
    (`docs/relayout.md` §8.2). It refuses r2 itself until the owner signs the move of C201 and C203.
  - After a schematic drop: `schgen/build.py`, plugin `sync.py`, `r2_escape.py --dead`, `r2_fill.py --islands`,
    `r2_power.py --joins`.
  - Pass 5 again, the order that r2 holds (`docs/relayout.md` §6): `r2_escape.py --route left --inner --small-vias
    --nets 'LED_GREEN|BOOT0|SWDIO|VCP_TX|VCP_RX|NRST|FLASH_NCS|SPI1_SCK_BUS|VBAT_SENSE'`, then the same without
    `--nets`. Each run takes up to an hour.
  - The closing chain: `r2_escape.py --unblock`, `r2_escape.py --route left --inner --small-vias --nets DRV_BIN1`,
    `r2_tidy.py --apply`, `r2_fill.py --islands`, `r2_power.py --joins`, `r2_fill.py --islands`, plugin
    `pcb_rules.py apply --fab jlcpcb --netclasses`.
- `python3 scripts/plugin.py <skill> <script> [args]`: run any hardware-design plugin script at the pinned tag
  (`PLUGIN_TAG`, fetched into the gitignored `.hw/`; `$HW` overrides). The export, BOM, stock, datasheet and visual-diff
  scripts below are thin wrappers around the plugin's (D-064).
- `python3 scripts/plugin_gates.py`: the plugin's gates as CI runs them (net classes, routing geometry, ground, the
  scripted design review), with ratchet limits at today's counts; reports in `plugin-gates/` (D-064).
- `python3 scripts/export_bom.py hardware/e-inverted-pendulum-r2/e-inverted-pendulum-r2.kicad_sch` (also writes
  `bom/bom_hand.csv`: the parts with an `Assembly` field, bought from LCSC and soldered by hand, outside JLCPCB's BOM
  and CPL: the connectors, D-102, and four more part types, D-103 / D-104) then
  `python3 scripts/jlc_stock.py bom/bom.csv --boards 5 --json bom/stock_check.json`: BOM and stock (r2, D-067).
- `python3 scripts/passive_catalog.py`: resistors and capacitors resolved to JLCPCB parts in `bom/passives.json`;
  `bom/parts.csv` lists the other parts by MPN (read by `scripts/schgen/parts.py`).
- `python3 scripts/fetch_datasheet.py <LCSC>`: datasheets into the gitignored `datasheets/`.
- `python3 scripts/export_review.py`: review package in `review_exports/e-inverted-pendulum/`.
  `export_jlcpcb.py` (fab + assembly), `export_release.py` (release zip), `visual_diff.py` (PR diff); all outputs are
  gitignored.
- `.mcp.json`: kicad-mcp-pro on `hardware/` (schematic profile), as in e-psu-hardware.

## 5. Review

Design reviews use the `pendulum-board-reviewer` agent (`.claude/agents/`): read-only, works from
`review_exports/e-inverted-pendulum/`, with `docs/requirements.md` as the contract, `simulation/REPORT.md` as the
evidence and `docs/robot-hardware-design-guide.md` as the rubric. CI is a guardrail, not a review.
