# Phase 3 gate: layout checklist

The `docs/plan.md` *Phase 3* pass item: each skill checklist, answered for this board. Values, counts and results stay
in their sources; this page links to them.

Evidence key:
- **GATES** = `scripts/gates.py`: the kit's net-class, rules-and-geometry and review checks, with ratchet limits.
  Reports go to `gates/` (`netclasses.md`, `rules.md`, `review/review.md`).
- **DRC** = `scripts/release_drc.py`: KiCad DRC and schematic parity. It accepts `track_angle` only (D-128).
- **CI** = the `hardware` workflow (`.github/workflows/hardware.yml`): ERC and the build checks.
- **REVIEW** = the `board-reviewer` agent on `review_exports/e-inverted-pendulum/` (`export_review.py`).

Status legend: ✅ done · ⚠️ open (reason given) · ➖ not applicable.

## power-pcb-layout §7

| Item | Status | Evidence |
|---|---|---|
| Anchors untouched; each conflict reported with a proposed move | ✅ | The owner places and locks (D-032, D-045, D-075). Each conflict has a D-row, e.g. D-107, D-113, D-124. |
| Power map complete; net classes derived from it | ✅ | `docs/power-map.md`. GATES `netclasses`: no net in Default. Class vias at 0.25 / 0.15 mm on purpose (D-097). |
| Hot loops minimal, HF cap closest; switch node minimal; GND plane unbroken under the loops | ⚠️ | L2 is solid under the bridges (`docs/drive.md` *Layout*). S2's hot-loop target assumes TI's capacitor spots; D-099 moved them. The bridge has no phase clamps (D-080). Closes: S2 rerun with the layout's loop inductance (`simulation/REPORT.md` *Limits of the models*), and the phase-pin bench test (`docs/drive.md` open item 2). The buck loop: see the FB row. |
| Gate loops short, gate R and pull-down at the FET; bootstrap parts at the pins | ⚠️ | Bridges: TI's gate traces, no series R (D-040); A1LS on F.Cu (D-118); charge-pump parts as TI's. Buck: no record checks C204 against the TPS62933F layout section. Closes with the FB row. |
| FB divider and compensation at the IC; sense at the regulation point | ⚠️ | The rule is in `docs/power-map.md` (BUCK_* rows). No decision or check records U201's block against the TPS62933F datasheet layout section. Closes: REVIEW or the owner checks U201, its input, bootstrap and FB parts. U301's SMPS: ST's lands (D-096). |
| High-current pours sized per layer; vias per transition ≥ I / 1 A | ✅ | `docs/power-map.md` classes on JLC04161H-7628 copper (D-123). L3 VBAT island section (D-124). Drain vias (D-109). Narrow tracks and small VBAT vias accepted (D-132). Phase and sense pours (D-099, D-116, D-121). |
| No necks; inner copper weight stated; small passives on pours with thermal reliefs | ✅ | GATES `zone_necks` (outer layers); L3 by hand (D-124). Stack-up with inner copper in the board file (D-123, `scripts/pcb/common.py` `STACKUP`). The board's pours connect pads by thermal relief; power pads solid (board file). |
| Kelvin taps from the inner pad edges, as pairs; amplifier filter at the amplifier | ✅ | TI's net ties NT501–NT504 on B.Cu, class SENSE (D-040, `docs/drive.md`). The amplifier is inside the DRV8711. C501 / C504 are not fitted (`docs/design-calcs.md` *ISENSE filter*). |
| Exposed-pad via arrays per datasheet; hot parts at the edge; sensitive parts away from heat | ⚠️ | U301: D-092. DRV8711 PowerPAD: TI's vias (`docs/drive.md` *Thermal vias*). FET Tj: S2. Open: shunt temperature (`docs/drive.md` open item 3); LED heat near U701 (D-081). Closes: bench thermal check. |
| Isolation gaps on every layer; gap on silk | ➖ | No isolation barrier. All nets ≤ 30 V (`docs/power-map.md` *Clearance*). |
| Quality bar (§5) met; metrics report attached | ⚠️ | GATES passes with the ratchet limits (D-131). Soft warnings have no decision: `signal_over_plane_gap_mm` (D-132 covers SPI1_MISO only), `gnd_via_max_distance_mm`, `teardrops_missing` (D-110 lists fewer skips). Closes: the owner fixes each or records a D-row. Report: `gates/rules.md`, in the REVIEW package. |
| Zones refilled; DRC clean with schematic parity; ERC clean | ✅ | DRC passes (D-128). GATES `zone_unfilled`. ERC: CI. |
| Per-layer renders delivered | ⚠️ | `scripts/pcb/render.py` writes them to `docs/images/` (gitignored). Closes: a fresh set to the owner at the gate. |

## rf-layout §12

| Item | Status | Evidence |
|---|---|---|
| Module vs chip-down; certification path and test budget | ✅ | Chip-down, no certification (D-007, D-037). |
| Stack-up copies the reference; 50 Ω GCPW from `gcpw.py`, checked with the fab's calculator | ⚠️ | The stack-up is JLC04161H-7628, not MB1355's (D-008, D-037). The line is re-sized for it (D-094, `scripts/gcpw.py`, `docs/rf.md` *Stack-up and the RF line*). Closes: JLCPCB's calculator at order time (`docs/rf.md` open item 2). |
| RF path copied geometrically: pads, parts, trace from the pin, ground vias per shunt, direction | ✅ | ST's MB1355 copy (D-037, `docs/rf.md`). Decided deviations: D-052, D-094, D-095, D-097. FL401 direction per DS12804 (`docs/rf.md` *The circuit*). |
| RF line: outer layer, no vias, stubs or test points, smooth bends, via fence, nothing underneath | ✅ | One straight L1 run over L2 (D-094, D-095). Fence per rf-layout §2 (`docs/rf.md` *Via fence*). No RF_50 vias or teardrops (`docs/power-map.md`, D-110). L3 is ST's ground under the RF box (D-089). |
| Antenna: corner per the maker; keep-out on all layers; ground size; enclosure clearances | ⚠️ | ST's corner and antenna (D-037); `ANTENNA_TAB` on all layers (`docs/layout.md`). The ear changes the FR-4 round the antenna (D-076, **ASSUMPTION**). Clip-on bumpers are not drawn (D-129, `docs/mechanical.md` open item 4). Closes: S11 on the first board (`docs/rf.md` open items 4, 12). |
| Antenna feed: DNP pi / T | ✅ | C401 not fitted, L401, C402 (`docs/rf.md` *The circuit*). |
| DC-DC per vendor layout, away from RF; decoupling per vendor topology, unshared vias | ✅ | U301's SMPS on ST's lands with ST's copper (D-096); S6 (`simulation/REPORT.md`). One via per decoupling pad (D-098). The buck is in the power column, away from the RF corner (D-078); forced PWM (D-018). |
| Crystal ppm budget with pulling; sleep clock; trim plan; harmonics against used channels | ⚠️ | ST's crystal (D-017); sleep clock HSE / 1024 (D-082, HW-RF-002); trim plan in `docs/firmware-interface.md` (Clocks). The budget lacks CS06654's temperature and ageing data; harmonics are not checked (`docs/checklists/phase1.md`). Closes: the datasheet figures, then the budget in `docs/design-calcs.md`. |
| Conducted test port; DTM / test-firmware plan; pre-compliance harmonic scan | ⚠️ | Port: a pigtail on R401's pad (`docs/rf.md` *Tuning and test*). No DTM plan in the repository. No scan: no certification (D-007). Closes: a DTM plan in `docs/firmware-interface.md`, or a D-row that drops it. |
| Coexistence isolation budget | ➖ | One 2.4 GHz radio. The NFC tag is passive at 13.56 MHz (D-039). |
| Tuning and range test in the final enclosure, in the use position | ⚠️ | Bench item: VNA on the assembled robot (`docs/rf.md` *Tuning and test*, open items 1, 12; HW-RF-001). |

## interface-layout §2

| Item | Status | Evidence |
|---|---|---|
| TVS as close to the connector as the rules allow; protected IC far away | ⚠️ | U601 / J601, U603 / J602, U801 / J801 (HW-IF-003). No check or decision records their distance. Closes: REVIEW or the owner. |
| Pass-through: connector → TVS pin → IC, no stub, no via between connector and TVS | ⚠️ | Not checked on the layout. Closes: as above. |
| Ground via beside each TVS ground pin, into the unbroken plane | ⚠️ | Not checked on the layout. Closes: as above. |
| Keep-out between connector and TVS; no unprotected trace parallel to a protected one; noisy traces away from connectors | ⚠️ | The ENC_* / MOT_* separation rule is in `docs/power-map.md`. No gate checks it. Closes: as above. |
| No sharp corners on exposed traces | ⚠️ | GATES `right_angle_corners`. D-131 accepts the acute corners for DRC; one is on ENC_L_A_RAW near J601 (`gates/rules.md`). Closes: the owner accepts it for ESD or removes it. |
| Chassis bonded beside the TVS ground | ➖ | No earthed chassis: a battery robot. The steel bracket touches no copper (D-026, `BRACKET_BASE_CONTACT` in `docs/layout.md`). |
| I/O ground area bonded to the enclosure, ≥ 2 screws | ➖ | No enclosure and no chassis holes (D-129). |
| I/O filter capacitors below 1000 pF | ⚠️ | The encoder input RC uses a 1 nF capacitor (`docs/design-calcs.md` *Encoders*). Closes: the owner accepts it, or a smaller value with S5 rerun. |
| Shield RC capacitors | ➖ | No shielded cable. |
| Cable shields 360° at both ends | ➖ | The motor and Qwiic cables are unshielded and stay inside the robot (D-028). |
| Filter or clamp every conductor at entry | ✅ | ESD footprints at J601, J602, J801; encoder RC; SMBJ15A on VBAT (HW-IF-003). Waivers: J301 and the motor outputs (D-068, D-080). The first build leaves the arrays off (D-103). |
| Solid ground plane, no analog / digital split | ✅ | L2 is one GND pour, cut only for RF and NFC (D-088, D-094, D-039). GATES `zone_islands`, `unstitched_ground`. |

## Other Pass items (`docs/plan.md`)

1. JLCPCB's rules (D-036) and fiducials (D-130): DRC and GATES. Open: the quote for vias below JLCPCB's standard
   hole, before the order (D-097).
2. The surface finish: ENIG, in the board file and the Gerber job file (D-133).
3. The REVIEW verdict and the owner's review.
