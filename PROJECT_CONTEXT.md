# e-inverted-pendulum: project context

Paste or attach this file at the start of a new conversation to restore the context. Keep it short and current:
update it at every gate.

## What it is

The PCB of embedded-pro's two-wheeled self-balancing robot. The PCB is also the robot's chassis (rev A, D-105).
Firmware: `embedded-pro/e-inverted-pendulum`, the requirement source (read-only here). JLCPCB builds and assembles it
(D-036). Blocks, rails and interfaces: [docs/architecture.md](docs/architecture.md). Board-wide layout rules:
[AGENTS.md](AGENTS.md) *Domain*.

## Phase and gate

- Phase 3 (layout). The owner signed off Phases 0–2 and the placement gate (2026-11-29).
- The owner lays out the board from the three vendor copies and owns placement and routing (D-075).
- Gate status: the Phase 3 gate is open; `scripts/gates.py` fails on the routing in progress (2a32214).

## Open items that block the Phase 3 gate

- MC1–MC4 and MH1–MH2 wait outside the outline (D-104); the review is report-only until they are in (D-105). MH2
  needs a new spot under the NFC coil (D-078, D-079, `docs/mechanical.md`).
- The `board-reviewer` verdict on fe5f0dd is NO-GO. The DRV8711 phase pins go below their absolute minimum without
  clamps (D-080, `simulation/REPORT.md` S2). The owner decides: clamp footprints, TI's written limit, or the bench
  test first.
- Routing: right-angle corners and jogs above the limits (`scripts/gates.py`, DRC).
- ST's SDA and SCL vias in the NFC copy join one layer only, so DRC reports them as dangling (D-039). The owner
  decides if they go.
- 28 VBAT vias of 0.25 / 0.15 mm beside D102 and the buck input (D-097, D-109).
- The surface finish is not decided (D-123).
- The gate's checklists: `power-pcb-layout` §7, `rf-layout` §12, `interface-layout` §2 (`docs/plan.md`).
- Stock check for `bom/bom.csv` and `bom/bom_hand.csv` before the order.

Later items (bench, firmware, mechanical ASSUMPTIONs): `docs/plan.md` Phase 4 and each document's *Open items*.

## Where things are

- `docs/requirements.md` (contract), `docs/firmware-interface.md` (contract to the firmware), `docs/decisions.md`
  (intent), `docs/plan.md` (phases, gates), `docs/design-guide.md` (review rubric), `simulation/REPORT.md` (evidence).
- Topic documents: `docs/power-map.md`, `docs/mechanical.md`, `docs/layout.md`, `docs/rf.md`, `docs/nfc.md`,
  `docs/drive.md`.
- `scripts/schgen/` (schematic; `config.py` holds REV), `hardware/e-inverted-pendulum/` (KiCad project).
- `scripts/pcb/` (renders, silkscreen, vias), `scripts/title_block.py` (title block), `scripts/gates.py` (the kit's
  gates, CI).
- `pin-data/pinmap.csv` (pins), `bom/` (BOMs, passive catalogue, stock check).
- `.claude/skills/`, `.claude/agents/board-reviewer.md`: hardware-agent-kit (D-105). `AGENTS.md` has the rules and the
  build commands.
