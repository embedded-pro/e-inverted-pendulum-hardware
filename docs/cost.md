# Order cost

How the board and its assembly stay cheap at JLCPCB. The quote that started it is in issue #17. The decisions are
D-133 to D-136.

## Bare board

- **Vias:** no via below 0.45 / 0.30 mm (D-134). One smaller via adds the via fee, the 4-wire Kelvin test and TG155
  to the whole order. `python3 scripts/pcb/vias.py --check` fails on a smaller via.
  Place vias at the net class's default; `vias.py --defaults` sets it.
- **Impedance control:** do not order it (D-135). Select the JLC04161H-7628 stack-up (D-008) and keep it.
- **Surface finish:** ENIG (D-133). Do not change it to save money: U301 and U701 have 0.4 mm pitch.

## Assembly

- **Standard PCBA** (D-136). FL401, the WS2812B-2020 LEDs and the MPU-6500 are Standard-only parts
  (JLCPCB's parts API, `componentProductType` 2).
- **Feeder loading is charged per part type, basic parts too.** A swap from an extended part to a basic part saves
  nothing. A new part type adds a fee. Before you add a type, use a value or part that the BOM has already.
- **Fixed cost per order:** setup, stencil and the PCB engineering fee do not change with quantity. Assemble every
  board that you will need in one order.

Estimate the assembly before each order:

```bash
python3 .claude/skills/hardware-project/scripts/jlc_cost.py bom/bom.csv \
    --board hardware/e-inverted-pendulum/e-inverted-pendulum.kicad_pcb --boards 2 --option standard --hand bom/bom_hand.csv
```

## Order options

- PCB: 4 layers, 1.6 mm, JLC04161H-7628, 1 oz outer / 0.5 oz inner, ENIG, no impedance control.
- PCBA: Standard, top side.
- Compare the quote with `jlc_cost.py`. Investigate a difference of more than a few dollars.

## Open items

1. **Vias in DRC conflict after D-134.** Some vias of 0.45 / 0.30 mm break clearance: GND, +5V and +3V3 vias
   beside the LED and capacitor pads, and signal vias in U301's and U701's fan-out. Fix them by hand in KiCad with
   the interactive router (push and shove). Run KiCad's DRC for the list. The layout gate stays open until DRC passes.
2. Re-quote in JLCONE when item 1 is closed. Record the result in issue #17.
3. The kit's `pcb-routing/scripts/route.py` fails on this board: a null `netclass_assignments`, an outline of lines
   and arcs, back-side footprints, glob net-class patterns, and via sizes that the library does not list. Report them
   upstream (gabrielfrasantos/hardware-agent-kit).
