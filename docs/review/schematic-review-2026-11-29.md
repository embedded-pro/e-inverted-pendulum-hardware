# Schematic review, 2026-11-29

The schematic review made with the hardware-design plugin (`gabrielfrasantos/hardware-design-skills`, `main` at
0f908b2; the repo's wrappers pin `v0.1.0`, D-064) before the r2 board (D-066). **Nothing in the schematic is changed by
this review**: the owner chooses which findings to act on (owner, 2026-11-29: "report, then ask").

## How it was made

1. `scripts/export_review.py`: the review package in `review_exports/e-inverted-pendulum/` (gitignored): schematic PDF,
   netlist, ERC, DRC, BOM, the plugin's scripted findings.
2. The plugin's `design-review` `review.py`, schematic only: the exported netlist (`kicad-cli sch export netlist
   --format kicadsexpr`) with `--skip rules,netclasses,placement,blocks`. ERC 0 violations, library check clean,
   0 BLOCKER, 0 MAJOR, 5 MINOR, 1 NOTE (F1–F6 below).
3. The `pendulum-board-reviewer` agent (`.claude/agents/`), read-only, on the package, with `docs/requirements.md` as the
   contract, `simulation/REPORT.md` as evidence, `docs/decisions.md` as intent and
   `docs/robot-hardware-design-guide.md` as the rubric; PCB sections out of scope.
4. Spot checks of the agent's claims against the netlist, the BOM and `datasheets/` (column "Checked" below).

## Verdict

**Conditional go: 0 BLOCKER, 3 MAJOR, 12 MINOR, 6 NOTE.** ERC 0, library 0 pin / pad mismatches, schematic parity 0.
Every IC pin the agent traced matches its datasheet's pin table; the reset safe state, the pull-ups and the protection
chain are correct. The agent's conditions before placement: decide #1 (phase pins above VM), close #3 (J301 land
pattern) and the cable checks (MG310 pinout, XT30 gender and polarity), and settle the MINORs that add or resize
footprints (#4, #5, #6, #12, #13). The owner chose to place r2 now and re-run the placement after any change (D-066).

## Findings

Footprint: what accepting the fix does to the board (new parts or a changed land pattern need the r2 placement re-run).

| # | Sev | Finding | Proposed fix | Footprint | Checked |
|---|---|---|---|---|---|
| 1 | MAJOR | **Phase pins above VM, unclamped.** DRV8711 AOUTx / BOUTx: −0.6 V to VM (local copy C60013, 2014, abs max table); −0.6 V to VM + 0.6 V in TI's current SLVSC40H. With current flowing into a phase (braking, reversal, a pushed robot) the high-side body diode holds the phase at VM + V_SD during each 850 ns dead time; CSD88537ND V_SD 0.8 V typ at 8 A (C117439). D501–D504 clamp only the negative side. S2 covers motoring cases only, though `plan.md`'s S2 criterion asks for a full-speed reversal. | Rerun S2 with a regenerating case and the reversal; if the peak is above VM + 0.6 V, 4 × SS34 (C8678) phase → VBAT beside D501–D504 (about VM + 0.4 V). | +4 SMA at the FETs | Yes: D501 pin 1 on the phase, pin 2 on GND (netlist); local abs max −0.6 V … VM |
| 2 | MAJOR | **The 25 kHz PWM (HW-DRV-007) is inside the MPU-6500 gyro's drive band:** mechanical frequencies 25 / 27 / 29 kHz (PS-MPU-6500A-01 §3.1 Table 1). The motors and the bridge share the plate with the IMU. | Owner / firmware: PWM ≥ 35–40 kHz (τe = 1 mH / 3.7 Ω = 270 µs ≫ 25 µs), rerun S2 / S3, record a decision; or keep 25 kHz and justify it with a bench gyro-noise test. | none | Yes: datasheet line 331 |
| 3 | MAJOR | **J301 is still the generic `PinHeader_2x07_P1.27mm_Vertical_SMD`**, not Samtec's FTSH-107-01-L-DV-K land pattern with its shroud (open since Phase 1, `checklists/phase1.md` item 1). | Samtec's footprint, courtyard sized to the shroud. | J301 (an anchor) | — |
| 4 | MINOR | **Qwiic 3V3 not limited:** J801 pin 2 sits on +3V3. A shorted or hot-plugged module browns out the MCU and the robot falls. | PTC (100 mA hold, like F601) or a load switch, plus 1 µF at J801. | +2 parts | Yes: netlist |
| 5 | MINOR | **Encoder pull-ups not fitted** (R603 / R605 / R607 / R609 2.2k DNP): with J601 / J602 unplugged, or an open-collector encoder, the Schmitt inputs float. The MG310's output stage is undocumented. | Fit 10 kΩ (C25804); τ = 11 µs ≪ 104 µs quarter period at 2.4 kHz. | none (value / fit) | Yes: BOM DNP |
| 6 | MINOR | **+5V headroom for the RGB LEDs:** +5V is 4.89–5.08 V; WS2812B-2020-V6 max 5.3 V; a 432 mA full-white → off step on about 13 µF effective C_OUT (S4), TI's Table 10-2 gives 20 µF typical; overshoot not quantified. | A third 22 µF 25 V 0805 (C45783) on +5V; "+5V peak < 5.2 V on the off-step" in the S4 bench item. | +1 cap | — |
| 7 | MINOR | **ESD waivers not recorded** where they count: HW-IF-003 asks for ESD at every off-board signal; J301 and the motor outputs rely on a `phase1.md` note. | A decision exempting the service port and the motor outputs, or a TPD4E05U06 on J301. | none, or +1 | Scripted F1 |
| 8 | MINOR | **HW-DRV-002's text predates D-042** (AIN1 / AIN2 / BIN1 / BIN2 → PA8–PA11); the netlist has AIN1 = PA10, AIN2 = PA11, BIN1 = PA8, BIN2 = PA9, as D-042 and `firmware-interface.md` say. | Update the requirement row. | none | — |
| 9 | MINOR | **Start threshold vs HW-PWR-001 (runs from 9.0 V):** buck EN rises at 9.11 V typ, about 9.8 V worst case (ZHCSO99D §8.5, 1 % resistors). | Reword HW-PWR-001 or accept it under D-019 (firmware arms above 9.9 V). | none | — |
| 10 | MINOR | **LSE gain margin 2.2** with LSEDRV = 10 (guide asks ≥ 3); 3.6 with LSEDRV = 11 (DS11929 Table 54). | Firmware: LSEDRV = 11; record it in `firmware-interface.md`. | none | — |
| 11 | MINOR | **SMPS clock not recorded for firmware:** 10 µH is for a 4 MHz SMPS clock (DS11929 Table 6). | "SMPS clock = 4 MHz" in `firmware-interface.md`. | none | — |
| 12 | MINOR | **No series-resistor footprint on IMU_SCK** (PB13 → U701 pin 23, reads up to 20 MHz); SPI1 has R301. | 33 Ω (or 0 Ω fitted) at PB13. | +1 resistor | — |
| 13 | MINOR | **Effective capacitance of the 25 V VBAT MLCCs** (C201, C202, C502, C505, CL21A106KAYNNNE) assumed −50 % at 12.6 V (`simulation/common.py`, ASSUMPTION); their 25 V rating covers the 24.4 V clamp with no margin. | Read Samsung's curve for C15850; below 5 µF, 10 µF 50 V 1206. C502 / C505 are ours, not TI's copy. | 0805 → 1206 (×4) | Scripted F2–F5 |
| 14 | MINOR | **BOM drift:** C210's value says 25 V, its MPN CL10A225KO8NNNC is 16 V (Samsung "O"); `bom/parts.csv` lists parts the BOM doesn't use (CL10A106KP8NNNC 10 V "on VM") and misses C15850. | Fix C210's value field; regenerate `parts.csv` from `bom.csv`. | none | Yes: BOM |
| 15 | MINOR | **Stale text:** sheet notes (buzzer on +5V, "NT501 / NT502", "UFQFPN-68", D-002 in the drive title, "105 kHz"), `design-calcs.md` C_OUT "~22 µF", `phase1.md` (BOOT0 button, buzzer diode, DNP pi, VDDSMPS), the 2014 DRV8711 datasheet in `datasheets/`. | Regenerate the notes through schgen; refresh the docs and the datasheet. | none | — |
| 16 | NOTE | D-040's consequences: no gate resistors; no sense-line series R, so the not-fitted C501 / C504 can't form the datasheet's sense filter; a hard phase-to-VM short puts 0.5–1.3 V on the shunt vs ±0.7 V on the sense pins (TI's board is the same). | Optional: 0 Ω series footprints on the sense pairs. | optional +4 | — |
| 17 | NOTE | Hot plug V_GS reaches −0.73 V at 13.5 V with C101 +10 % / C102 −10 % vs Q101's V_GS(th) min 1.0 V (drops hot). | Optional: C102 2.2 µF (−0.34 V; turn-off about 2× slower); rerun S1. | none | — |
| 18 | NOTE | L201 I_sat 3.2 A is below the buck's 4.2–5.8 A current limit: saturates only in a hard +5V short (documented). | None. | none | — |
| 19 | NOTE | PA2 (NFC_GPO) and PB2 (DRV_NSTALL) share EXTI line 2; nSTALL must stay polled. | Note in `firmware-interface.md`. | none | — |
| 20 | NOTE | Q101 (TECH PUBLIC AO4805) pinout matches; no SOA / transient-thermal data: S1's 32 mJ switch-off stays a bench check. | None. | none | — |
| 21 | NOTE | C507 ripple 0.878 A rms in recovery bursts vs 0.57 A (limited by firmware I²t); PH contacts 2 A = 2.0 A trip (D-028). | None (accepted). | none | — |

## Scripted findings (review.py, schematic only)

| ID | Check | Anchor | Verdict |
|---|---|---|---|
| F1 | connector_esd | J301: NRST, SWCLK, SWDIO, VCP_RX, VCP_TX | Confirmed → #7 |
| F2–F5 | ratings (DC bias) | C201, C202, C502, C505 | Confirmed, needs the vendor curve → #13 |
| F6 | test_points | DRV_V5, DRV_VINT, NFC_VCC | False positive as a defect: V5 / VINT are the DRV8711's internal regulator pins (probe at C511 / C512), NFC_VCC at C804; HW-IF-002's rails all have pads |

## Requirements not plainly passing

| Req | Status | Why |
|---|---|---|
| HW-PWR-001 | RISK | start threshold (#9) |
| HW-DRV-002 | FAIL as written | text predates D-042 (#8); the hardware matches D-042 |
| HW-DRV-007 | RISK | 25 kHz in the gyro band (#2) |
| HW-DRV-009 | PASS, zero margin | 2 A contact = 2 A trip (D-028) |
| HW-SNS-004 | PASS for push-pull; CANNOT-VERIFY | encoder output stage (#5) |
| HW-IF-003 | RISK | ESD waivers (#7) |

Every other requirement in scope passes by review (R) or simulation (S), or waits for the bench (NOT-YET: HW-RF-001
and the B methods).

## Could not be verified from the package

- MG310 cable pinout (1 M−, 2 VCC, 3 A, 4 B, 5 GND, 6 M+, D-028) against the bought cable; its encoder output stage.
- XT30UPB-F gender against the pack's lead and its polarity mark (C108769's PDF has no text).
- Samtec FTSH-107-01-L-DV-K SMT land pattern (#3).
- DC-bias curves of CL21A106KAYNNNE (C15850) and CL21A226MAQNNNE (C45783).
- SWPA4030S4R7MT (C57269) I_sat / I_rms; CRA2512-FZ-R050ELF (C840617) pulse rating (`datasheets/` holds the
  superseded shunt).
- Q101 SOA and transient thermal; DRV8711 charge-pump budget (8 × 14 nC × 25 kHz ≈ 2.8 mA) and gate hold-off below UVLO.
- 1206FA-4A breaking capacity against about 210 A prospective (60 mΩ pack resistance is an ASSUMPTION).
- ST AN5165, AN2867 and the STM32WB errata (`phase1.md` item 2); stock (last check 2026-11-16).

## Owner's decisions

Each accepted fix goes into `scripts/schgen/design/*.py` (both boards build from it, D-066), then
`check_equivalence.py` / ERC, then the r2 board: `sync.py`, `r2_place.py --apply` (new parts added to `ATTACH`), the
optimizer for the test pads, `r2_place.py --silk`, the placement gate.

1. #1: rerun S2 with the regenerating case; add the 4 phase → VBAT SS34 if it fails.
2. #2: the PWM frequency (firmware and HW-DRV-007).
3. #3: J301's Samtec land pattern.
4. Footprint MINORs: #4 Qwiic limiter, #6 third 22 µF, #12 IMU_SCK resistor, #13 1206 50 V bus MLCCs; #5 fit the 10 kΩ
   pull-ups; optional #16.
5. Paperwork: #7, #8, #9 (requirement and decision rows), #10, #11, #19 (firmware constraints), #14, #15 (BOM, notes,
   docs).
