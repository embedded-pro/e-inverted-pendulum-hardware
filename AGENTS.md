# e-inverted-pendulum — Agent Rules

<!-- hw-shared:begin 0.3.0 sha256:67f04004dc2bf85f -->
Canonical rules for Claude, Copilot and sub-agents on a KiCad board repository. Sections marked *(shared)* come from
gabrielfrasantos/hardware-agent-kit: edit them there, not here. *(repo)* sections belong to this repository.
*Exceptions* overrides a shared rule.

## Behaviour *(shared)*

- **Be as terse as possible.** No preamble or closing summary. Report file paths and pass/fail.
  In a long task, give a one-line status when you start each new step.
- Everything you write — docs, agent files, PR text — uses the fewest words that stay unambiguous.
- Prose (docs, comments, agent files, commit and PR text) follows ASD-STE100 Simplified Technical English:
  one word, one meaning; active voice; one instruction per sentence; sentences ≤ 20 words (procedures) or ≤ 25 (descriptions).
- Ambiguous request: ask. Clear request: act.
- Do only what was asked. No unrelated changes, no extra features.
- Batch reads, don't re-read, prefer targeted edits.
- Never change a shared section. Add a deviation to *Exceptions* only when the user approves it.

## Workflow *(shared)*

1. Read `docs/plan.md`. Work only in the current phase.
   Do not start a phase before the owner signs off the gate of the previous phase.
2. Read *Domain* and *Build*. Load the skill for the work (see *Skills*) before you start.
3. Change the schematic in `scripts/schgen/`, not in the `.kicad_sch` files. Build it.
   Then check it against intent.
4. A changed decision gets a new `D-<NNN>` row in `docs/decisions.md`.
   Mark the old row "Superseded by D-<NNN> (date)". Never delete it.
5. Run the *Build* commands that the change touches. Fix each failure.
   Never weaken a gate, a baseline or a test to get green.
6. Run `trace.py` at each gate. Update `PROJECT_CONTEXT.md` at each gate.
7. Design change: run the `board-reviewer` agent, or ask the user to run it. Fix each BLOCKER.
   Fix each MAJOR finding, or record an accepted deviation in `docs/decisions.md`.
8. Report changed files and the pass/fail of each command.

## Commits & pull requests *(shared)*

release-please makes the changelog and the version from these titles. It ignores a title that is not a Conventional Commit.

- Write each commit title and each pull request title as a Conventional Commit: `<type>(<scope>)!: <summary>`.
- Types: `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `build`, `ci`, `chore`.
  Only `feat`, `fix` and `perf` go into the changelog.
- Scope: the sheet, block or tool the change touches, e.g. `fix(power): ...`. Omit it if no single scope fits.
- Breaking change: add `!` after the scope and a `BREAKING CHANGE:` footer.
- Summary: imperative, sentence case, no full stop, ≤ 72 characters.

## Sources *(shared)*

- Every number needs a source: a datasheet (document ID and section), an app note, a standard, the fab's capability
  page, a firmware file and line, or a script in `simulation/` that reproduces it.
- A number without a source is marked **ASSUMPTION** and listed in the open items of its document.
- The firmware is the requirement source. Each `docs/requirements.md` row traces to a firmware `REQ-*` ID,
  a firmware file and line, a skill section, or a `D-<NNN>`.
- `trace.py --firmware <checkout>` confirms that each cited `REQ-*` ID exists in the firmware.
- The datasheet wins over a skill. A decision that departs from a skill states the reason.

## Parts & pins *(shared)*

- Each BOM line has an LCSC number and an MPN (`library_check.py`). Check stock before each gate (`jlc_stock.py`).
- `REV` in `scripts/schgen/config.py` is the board revision. Tag each release `<board>-v<REV>`.
  Record each change and erratum in `docs/changes.md`.
- The firmware's pin needs are in `pin-data/pin-needs.txt`.
  `pins.py assign` writes `pin-data/pinmap.txt` after placement. A decision freezes it.
- `pins.py export` writes `pin-data/board.json`, the board description for firmware (D41).
  Commit it with each pin or rail change. CI checks it with `--check`.

## Layout *(shared)*

- The owner places and locks the anchors. Never move a locked footprint.
- Placement findings are proposals: the rule, the measured problem, the smallest move.
- The owner routes the critical nets. Autoroute only the other nets (`pcb-routing`).
- Board rules come from the fab profile (`pcb_rules.py apply`). Net classes come from `pcb-copper`.

## Tools *(shared)*

- KiCad 10 or later. The scripts read and write KiCad files as S-expressions and call `kicad-cli`.
  No `pcbnew` (SWIG) code.
- The skills and their scripts are in `.claude/skills/<skill>/`. `$HW` is `.claude/skills`.
- Python packages: `pip install -r .claude/skills/requirements.txt`.

## Skills *(shared)*

Load the skill before the work, when it is installed:

| Work | Skill |
|---|---|
| Project files, requirements, decisions, gates, exports, BOM and stock | `hardware-project` |
| Scripted checks and the review package | `design-review` |
| Schematic as code, library, netlist checks | `schematic-capture` |
| Fab rules, teardrops, pours, layout-quality gates | `pcb-design-rules` |
| Net classes | `pcb-copper` |
| Board from schematic, placement, MCU pin assignment | `pcb-placement` |
| Autorouting of non-critical nets | `pcb-routing` |
| A vendor's layout block (RF, NFC, power stage) from `reference/` | `reference-block` |
| Test points and fixture access for production test | `production-test` |
| MCU support circuits: supplies, decoupling, clocks, debug, GPIO, ESD | `mcu-circuit-design` |
| Input protection, rails, bridges, gate drive, current sense | `power-circuit-design` |
| Op-amps, references, ADC drive, sensors | `analog-circuit-design` |
| SPICE suite in `simulation/` | `circuit-simulation` |
| Power stages, high-current copper | `power-pcb-layout` |
| 2.4 GHz radios | `rf-layout` |
| Memories, displays, cameras, clocks | `high-speed-digital-layout` |
| USB, CAN, RS-485, Ethernet, connector ESD | `interface-layout` |

## Documentation *(shared)*

- Update `docs/` with each design change.
- One fact, one place: link, never restate.
- Visuals: Mermaid or ASCII.

## Review *(shared)*

- The `board-reviewer` agent reviews. It is read-only and works from `review_exports/<board>/` (`export_review.py`).
- `docs/requirements.md` is the contract, `simulation/REPORT.md` the evidence, `docs/decisions.md` the intent and
  `docs/design-guide.md` the board rubric.
- CI is a guardrail, not a review. Only the owner signs off a gate.
<!-- hw-shared:end -->

## Domain *(repo)*

- Board: e-inverted-pendulum rev A, the self-balancing robot's PCB, which is also its chassis
  (`hardware/e-inverted-pendulum/`, D-105).
- Firmware: `embedded-pro/e-inverted-pendulum`. It is read-only for this repository.
- Fab and assembler: JLCPCB (D-036), 4 layers, JLC04161H-7628, 1.6 mm, 1 oz outer / 0.5 oz inner copper.

- Pin map: `pin-data/pinmap.csv`, checked by `scripts/check_pinmap.py` against ST DS11929.
  It stays 1:1 with the firmware's `targets/platform_implementations/st/` for each pin the firmware uses.
  Decided exceptions: index lines and nSTALL (D-073), IMU on SPI1 (D-074), no signal on U301 pins 18–34 (D-087),
  nFAULT on PB12 alone (D-108).
- Component values: the schematic. The simulations read them with the kit's `kicad_values.py`.
  A proposed value goes in `simulation/common.PROPOSED` until it is accepted.
- L2 is one GND pour over the board (D-088). It is cut only under RF1 and FL401 (D-037, D-094) and in the NFC coil
  keep-out, which is on all layers (D-039).
- L3 is a power plane: +3V3, VBAT and +5V islands, and ST's ground under the RF box. No signal tracks (D-089).
- Three blocks are vendor copies. Change one only with the vendor's files in the gitignored `reference/`. All three
  carry the board's teardrops, except on RF_50 nets (D-110):
  - RF corner: ST NUCLEO-WB55 MB1355 rev D-01 (D-037, `docs/rf.md`). Decided exceptions: arched-ear antenna tab
    (D-076); U301's decoupling, BOOT0 pull-down and SMPS parts on top, each with its own track and via, the SMPS parts
    on ST's lands with ST's copper (D-096); VDDRF fed on B.Cu from C307; ST's strip pours cut to the RF box (D-088);
    our 0.3 mm 50 Ω line FL401 → R401 → C401 over L2 with a 1.2 mm via fence (D-094, D-095); ST's ground vias at
    0.25 / 0.15 mm (D-097).
  - NFC corner: ST X-NUCLEO-NFC01A1 MB1163 rev C-01 (D-039, `docs/nfc.md`). Decided exception: our round coil in the
    right ear (D-079).
  - Motor-driver stage: TI BOOST-DRV8711 (D-040, `docs/drive.md`). Decided exceptions: the board's pours replace TI's
    (D-077); TI's GND and signal vias at 0.25 / 0.15 mm (D-097).
- Silkscreen: the test pads' net names and the title block (D-106). Every other reference is on F.Fab (D-035, D-052).
  `scripts/pcb/silk.py` lays the names out. `scripts/title_block.py` makes the block.
- Vias: 0.25 / 0.15 mm, except on PWR_4.2A, PWR_2A and SENSE nets (D-097). Run `scripts/pcb/vias.py --defaults` after
  `netclasses.py apply` or `pcb_rules.py apply --netclasses`.
- A part soldered by hand has `Assembly` = `hand`. It stays out of JLCPCB's BOM (D-102, D-103, D-104).
- pcbnew (SWIG) is built for the system Python 3.12. Where `python3` is newer, put `/opt/kicad-python/bin` first in
  `PATH`.

## Build *(repo)*

```bash
HW=.claude/skills
B=hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb
python3 scripts/check_pinmap.py
python3 scripts/design_calcs.py                    # values -> scripts/schgen/values.json, docs/design-calcs.md
python3 scripts/schgen/build.py                    # schematic from scripts/schgen/design/*.py; REV in config.py
python3 scripts/schgen/check.py                    # netlist against scripts/schgen/expected.json
python3 scripts/schgen/check_equivalence.py HEAD   # after a drawing-only change
python3 scripts/check_netlist.py && python3 scripts/check_library.py
kicad-cli sch erc --severity-all --exit-code-violations hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_sch
python3 $HW/schematic-capture/scripts/library_check.py $B
python3 scripts/gates.py                           # net classes, rules, review; ratchet limits (CI)
python3 $HW/pcb-design-rules/scripts/pcb_rules.py check $B --report pcb-quality.md
python3 scripts/pcb/silk.py --check && python3 scripts/pcb/vias.py --check
python3 $HW/hardware-project/scripts/revision.py check
python3 scripts/title_block.py check              # logo, name, rev, date on the silkscreen (D-106)
python3 $HW/hardware-project/scripts/trace.py      # add --firmware <firmware checkout>
python3 simulation/run_all.py                      # S0-S5; also simulation/smps_loop.py
python3 scripts/gcpw.py && python3 scripts/nfc_coil.py && python3 scripts/nfc_round_coil.py
python3 scripts/nfc_field.py                       # pcbnew Python, about 40 min
python3 scripts/export_bom.py && python3 $HW/hardware-project/scripts/jlc_stock.py bom/bom.csv --boards 5
python3 $HW/hardware-project/scripts/jlc_stock.py bom/bom_hand.csv --boards 5
python3 $HW/hardware-project/scripts/export_review.py --name e-inverted-pendulum --allow-unrouted
python3 $HW/hardware-project/scripts/export_jlcpcb.py --name e-inverted-pendulum
python3 scripts/pcb/render.py                      # renders to docs/images/ (gitignored); --gif: docs/board.gif
```

## Exceptions *(repo)*

- Schematic: `scripts/schgen/build.py` with `scripts/schgen/design/*.py`, not the kit's `schgen.py`. It predates the
  kit (D-020, D-033). `scripts/schgen/config.py` holds only REV.
- Pins: `pin-data/pinmap.csv` and `scripts/check_pinmap.py`, not `pin-needs.txt`, `pins.py` or `board.json`. The pin
  map was frozen against the firmware before the kit had them (D-073, D-074, D-087).
- Changes and errata: `docs/decisions.md`, no `docs/changes.md`. Every change is a D-row (D-105).
- pcbnew (SWIG) code: `scripts/pcb/*.py` and `scripts/nfc_field.py`. They read the board's geometry; only `silk.py`
  writes it.
- Gates: `scripts/gates.py` runs the kit's net-class, rules and review checks with ratchet limits at the D-105
  counts. The board still has parts outside the outline (D-104), so the review is report-only there.
