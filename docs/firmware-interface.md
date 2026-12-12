# Firmware interface: what the board needs from the firmware

The firmware's board target for this PCB (a copy of `targets/platform_implementations/st/`) must apply these settings.
Pins, alternate functions and EXTI lines: `pin-data/pinmap.csv`. `python3 scripts/pcb/pinout.py` draws each U301 pin
with its net and port.

## Pin map check

`scripts/check_pinmap.py` checks `pin-data/pinmap.csv`:

- Each pin is bonded on VFQFPN68, and each alternate function or ADC channel exists on its pin. The package data,
  `pin-data/stm32wb55rgvx_vfqfpn68.csv`, comes from KiCad 10's `MCU_ST_STM32WB:STM32WB55RGVx` symbol
  (`scripts/extract_pin_data.py`). ST's STM32_open_pin_data generates that symbol. Spot-checked against DS11929 Rev 11
  Tables 16 and 18.
- One signal per pin. The check lists each net that reaches two pins (D-108: one MCU pin per net).
- EXTI lines are unique (the EXTI line is the pin number).
- With `--firmware <checkout>`: each pin in the firmware's `targets/platform_implementations/st/*.hpp` is on the same
  pin under the same symbol. Until the firmware has this board's target, the check reports each row of the next
  table. CI runs the check without `--firmware`.

## Pin changes against the firmware

| Signal (firmware symbol) | Firmware | Board | Decision |
|---|---|---|---|
| IMU bus (`clock`, `miso`, `mosi`) | PB13, PB14, PB15 (SPI2) | PB3, PB4, PA12 (SPI1, shared) | D-074, D-087 |
| IMU_CS (`chipSelect`) | PB12 | PC12 | D-087 |
| BRIDGE_B_IN1 / IN2 (`leftInput1` / `leftInput2`) | PA8 / PA9 (TIM1_CH1 / CH2) | PB13 / PB14 (TIM1_CH1N / CH2N) | D-087 |
| DRV_FAULT_BREAK (`faultBreak`) | PA6 (TIM1_BKIN) | PB12 (TIM1_BKIN) | D-087 |
| Driver fault interrupt (`faultInterrupt`) | PC4 (EXTI4) | none: the TIM1_BRK interrupt | D-108 |
| SPI1_MOSI (`spiMosi`) | PB5 | PA12 | D-087 |
| DRV_CS (`spiSelect`) | PA4 | PD1 | D-087 |
| DRV_RESET (`resetPin`) | PB9 | PD0 | D-087 |
| ENC_L_A (`leftPhaseA`) | PC0 (LPTIM1_IN1) | PB5 (LPTIM1_IN1) | D-087 |
| Encoder index (`leftIndex`, `rightIndex`) | PC5, PC3 | none | D-073 |
| I2C3_SCL / SDA (`eepromScl` / `eepromSda`) | PB10 / PB11 | PC0 / PC1 | D-087 |

A CSV row with an empty `firmware_symbol` is a new signal. The next table gives what each one needs.

## Settings

| Area | Requirement | Source |
|---|---|---|
| Clocks | **No LSE (D-082).** RF wake-up clock **HSE / 1024** (`RfWakeupClock::highSpeedExternal`, `PlatformImpl.hpp:122`); a clock init that never starts the LSE (no LSEDRV, no LSE-ready wait); the BLE stack's sleep-clock accuracy set for the HSE (±50 ppm after trim); **no Stop modes while the radio is on** (the HSE stops in Stop); PC15 in analog mode (PC14 is BUTTON, D-100). No RTC from the LSE | AN5289 Rev 18 p. 47; D-082 |
| Clocks | HSE trim (HSETUNE): median of a sample of boards, stored in OTP | AN5042; rf-layout s6 |
| Power | SMPS may be enabled (10 µH + 10 nH fitted); **SMPS clock 4 MHz** (the 10 µH value is for 4 MHz; 2.2 µH would be needed at 8 MHz); bypass for precision ADC reads if needed | DS11929 s3.7, Table 6; review #11, D-068 |
| Power button (D-100) | SW101 (the power button) or an NFC session turns the board on; the MCU's hold keeps it on. **Set PWR_HOLD high first after reset** (5 ms of firmware: **ASSUMPTION**, open item 8); R107 releases the board while the MCU is in reset. A reset releases PWR_HOLD too: the board rides through a normal reset, not a long hold in reset. Read BTN_SENSE at boot: high = the button, low = an NFC session. Debounce BTN_SENSE ≥ 5 ms (KMR2 bounce ≤ 3 ms). To turn off (long press, low battery): stop the motors, then release PWR_HOLD; after a long press the board turns off when the button is released. Before PWR_HOLD is released, close every I2C session with the tag: in Session Open mode GPO stays low while a session is open, and the board stays on. Off takes about 100 ms: R101 turns the FETs off with τ 105 ms | D-100; `docs/design-calcs.md` "Power button"; `scripts/schgen/design/power_entry.py` (sheet notes); DocID023790 s2.7 |
| Debug | SWD only: PA15 (JTDI) is FLASH_CS, so JTAG must stay off. No SWO: PB3 is SPI1_SCK. No USB: PA11 is TIM1_CH4 and PA12 is SPI1_MOSI | `pin-data/pinmap.csv`; D-009, D-087 |
| Unused pins | Every unconnected GPIO in analog mode | mcu-circuit-design s6 |
| SPI1 | **The board's one SPI bus (D-074).** Shared by the DRV8711 (DRV_CS, active-high, ≤ 4 MHz), the ZD25WQ80C flash (FLASH_CS, active-low, ≤ 104 MHz, READ 03h ≤ 80 MHz; D-103) and the MPU-6500 (IMU_CS, active-low, ≤ 1 MHz for config, ≤ 20 MHz for sensor reads); per-device prescaler. **Mode 0 only:** until I2C_IF_DIS is set the MPU-6500 also listens for I2C on SCLK / SDI; in mode 0 SDI never changes while SCLK is high, so no START forms. **While the control loop runs, no transfer to the flash or the DRV8711 holds the bus longer than 500 µs** (ASSUMPTION, open item 3): an IMU read (about 120 µs) then starts at most 500 µs late, inside REQ-RT-004's 3 ms. One owner of the bus puts the three drivers' transfers in sequence | SLVSC40 p.8; ZD25WQ80C s3.1, AC characteristics; PS-MPU-6500A-01 s6.1, s6.3, s6.5; D-074 |
| IMU | MPU-6500: accept WHO_AM_I 0x70; set I2C_IF_DIS right after start-up (≤ 100 ms from power-up); INT active-high push-pull pulse | PS-MPU-6500A-01 s6.1, s6.5, Tables 4, 5 and 8 |
| IMU position and axes | **U701 on the centre line, 66 mm above the axle** (D-043, D-101): subtract the tangential acceleration r·θ̈ (r = 66 mm) from the accelerometer (θ̈ from the gyro) or keep the complementary-filter crossover low. **Axis map:** the MPU-6500 sits at rotation 0, pin 1 top-left as seen from the component side, so chip +X points across the plate to the right (+x), +Y up the plate (+z) and +Z out of the component side. With forward = the component side, **body (x, y, z) = chip (+Z, +X, +Y)** (a right-handed cyclic permutation); with forward = the back, body x and y both change sign. Set it in the board implementation's signed permutation and verify by tilting (`imu-sensing.md` Part C) | D-043; PS-MPU-6500A-01 §9.1; REQ-IMU-007, HW-SNS-002 |
| DRV8711 | **Bridge B drives the left motor and bridge A the right (D-042).** TIM1 CH1N / CH2N (`leftInput1/2`) reach BIN1 / BIN2 and TIM1 CH3 / CH4 (`rightInput1/2`) reach AIN1 / AIN2. **Channels 1 and 2 drive only their complementary pins: CC1E = CC2E = 0, CC1NE = CC2NE = 1, CC1NP = CC2NP = 0, so OCxN = OCxREF** (RM0434 Rev 16 Table 177); no dead time is inserted on these channels ("Dead-time insertion is enabled by setting both CCxE and CCxNE bits", RM0434 Rev 16 §27.3.15). The STATUS register's B bits (BOCP, BPDF) are the left motor's and the A bits the right's. PWMMODE = 1; **ISGAIN 20, TORQUE 186 (I_trip 2.0 A with 50 mΩ)**; IDRIVEP = IDRIVEN = 00; TBLANK ≥ 1.2 µs; DTIME 850 ns as today; 0.5 A continuous motor rating enforced by an I²t model | S0 (D-027), S2 (D-022); SLVSC40 p.7, p.11 |
| Driver fault (D-108) | **nFAULT reaches one MCU pin: TIM1_BKIN (DRV_FAULT_BREAK).** Take the fault from TIM1's break, not from an EXTI line. A break clears MOE; with OSSI = 0 the four outputs float onto their pull-downs (disable, in hardware). With AOE = 0, MOE stays clear until the firmware sets it again (latch). BIF in TIM1_SR records the break; BIE in TIM1_DIER raises the TIM1_BRK interrupt, IRQ 24 (report). This meets REQ-DRIVE-004 with one pin. The firmware can read nFAULT's level from PB12's input data register in alternate-function mode. **Firmware change:** `MotorDriverStm` drops `faultInterrupt` and enables the break interrupt; hal-st's `PwmStm` configures the break (`PwmStm.cpp:341-344`, `:380`) but has no break callback yet. A fault cannot wake the MCU from Stop (TIM1 does not run in Stop): open item 7 | D-108; RM0434 Rev 16 Table 177; `stm32wb55xx.h` lines 105, 11297, 11344, 11754, 11757; RM0434 Rev 16 §10.4.11 "Alternate function configuration" (the input data register samples the pin every AHB clock) |
| Flash | **ZD25WQ80CSIGT (D-103):** JEDEC ID BAh 40h 14h; 1 MB in 256 × 4 KB sectors, 16 × 64 KB blocks, 256-byte pages; Winbond's commands (03h, 0Bh, 02h, 20h / 52h / D8h / C7h, 05h / 35h / 01h / 31h, 06h, 9Fh, B9h / ABh, 4Bh, 5Ah, 66h / 99h); first access at least 0.3 ms after VCC reaches its minimum; ships with QE = 0 (SR = 00h); page program 1.5 / 3 ms, sector erase 13 / 20 ms (typical / max) | ZD25WQ80C Table-9, Table-10, s2.2, Table-17, s5.2, AC characteristics |
| MCU flash (D-102) | **U301 is the STM32WB55REV6: 512 KB.** ST's full BLE stack goes to 0x0805C000 (`-fwupgrade stm32wb5x_BLE_Stack_full_fw.bin 0x0805C000`); the application gets 0x08000000-0x0805BFFF, 368 KiB. SRAM unchanged (256 KB) | STM32CubeWB v1.24.0 wireless binaries release notes (install addresses); DS11929 Table 2; D-102 |
| Battery | VBAT = ADC(VBAT_SENSE) / 0.2126, sampled at ≤ 100 Hz; per-board calibration stored in flash (needed for ±50 mV/cell); arm only above 9.9 V; undervoltage fault and disarm below ~9.5 V under load (hardware cut-off at 8.47 V) | `docs/design-calcs.md`; S3, S5 |
| Encoders | MG310 Hall A/B only: **no index**, so REQ-ODOM-005 can't be met with this motor (D-073, HW-SNS-005). Gear 20; CPR = 4 × 13 × 20 = **1040** counts per wheel revolution (13 PPR ASSUMED, count at bring-up); LPTIM1 clocked from PCLK/HSI16 | S0; D-027, D-028 |
| Motor voltage | Cap the **average motor voltage at 7.4 V** (duty ≤ 7.4 / VBAT): the MG310 is a 7.4 V motor on a 3S bus | S0 (D-027) |
| Model | Plant parameters: `simulation/results/sizing_summary.json` (`body`: m, l, J, r, lean_deg; `tau_s`). J is about the **centre of mass** (the firmware's `pendulum-dynamics.md` labels it "about the axle"). Include the reflected rotor inertia J_R = 2·J_rotor·G² (S0). The body leans toward the front (`lean_deg`): calibrate the pitch setpoint, and measure the fall limit (REQ-SAFE-002) from it, not from vertical. Wheel radius and track width: HW-MEC-002 | S0 (`simulation/sizing.py`); `docs/mechanical.md` |
| UI | Status LED LED_STATUS (active high). D801 is red since D-102; the net keeps the name LED_GREEN. **18 × WS2812B-2020-V6 RGB LEDs on LED_RGB (TIM17_CH1 PWM + DMA)**, two 3 × 3 eyes (D-081): WS2812 protocol, GRB order, MSB first, 1.25 µs bit, reset ≥ 280 µs; one frame is 18 × 24 bits; LED_RGB idles low (10k pull-down). Chain order: D802–D813 (each eye's 2 × 3), then the eyes' top row D814 → D819 (the right eye's outer LED first, seen from the component side). The hardware is sized for all 18 at full white (`docs/power-map.md`); brightness is a firmware choice. **Cap the average brightness** (e.g. ≤ 25 %, ≈ 0.8 W) and track the gyro bias against TEMP_OUT: the LEDs heat the board round U701 (review 2026-12-07 #4, open). No buzzer (D-035). The only button is SW101, the power button (D-100). BOOT0: no button; use the boot option bytes over SWD, or bridge TP302 to +3V3 at reset | WS2812B-2020-V6 datasheet p.4–5; D-035, D-081, D-102 |
| EXTI | One EXTI line per pin number; the lines in use are the CSV's `exti` rows. The DRV8711's nFAULT has no EXTI line (D-108). The board does not wire the DRV8711's nSTALL (unused in PWM mode, D-073) | DS11929 (EXTI line = pin number); review #19, D-068, D-073 |
| I2C3 devices | Qwiic expansion (3V3 through F801, a 100 mA PTC; D-068), **M24C64 EEPROM at 0x50** (E2..E0 = 0, WC low: writes enabled; 32-byte pages, 5 ms write cycle) and **M24SR64-Y NFC tag at 0x56** (device select 1010110x); keep external Qwiic devices off these addresses | D-031, D-039, D-068; M24C64 DocID16891, M24SR64-Y DocID023790 Rev 20 Table 80 |
| NFC tag | **M24SR64-Y, NFC Forum Type 4 (ISO 14443-A)**: the host talks to it over I2C with the Type 4 command set (session open, select NDEF / system / CC file, read / update binary), not as a plain memory. **GPO (NFC_GPO, EXTI)**: open drain with a 20k pull-up, configured in the system file (session open on delivery); it also turns the board on (D-100, Power button row). **RF disable (NFC_RF_DISABLE)**: output; high = RF off; a 30k pull-down keeps RF on while the MCU is in reset. PC13 is a backup-domain pin: drive it as a slow push-pull output, ≤ 2 MHz | D-039; DocID023790 Rev 20 s2.6, s2.7; DS11929 Rev 18 Table 16 note 1 |

## Open items

1. Firmware repo: set the IMU's signed permutation (body = chip Z, X, Y for forward = the component side) and r = 66 mm,
   and verify both by tilting the robot (D-043).
2. Firmware repo: `documentation/design/motion-actuation.md` Part A says "the left motor hangs on the first bridge".
   Since D-042 the left motor is on bridge B; update that sentence there.
3. **ASSUMPTION** (D-074): the 500 µs bound on other SPI1 transfers while the loop runs. It is a proposal, not a
   measured value. A 256-byte flash page with its four header bytes takes 0.26 ms on the bus at 8 MHz. Firmware
   repo: measure the IMU read's delay with flash writes and DRV8711 status reads in progress.
4. Firmware repo (D-108): `MotorDriverStm` takes the driver fault from TIM1_BRK and drops `faultInterrupt`. hal-st's
   `PwmStm` needs a break callback.
5. Firmware repo: a target for this board with the pin changes above (D-073, D-074, D-087, D-108). The IMU shares
   SPI1 with two other drivers; `InertialSensorStm.hpp:31-37` names SPI2.
6. Firmware repo (D-102): the board's U301 has 512 KB of flash. Its README installs the stack at 0x080CE000 (V1.17.0,
   the 1 MB part), while the pinned hal-st says V1.24.0 at 0x080D0000; on the REV6 the address is 0x0805C000. The
   linker script's FLASH region (`mem_stm32wb55.ld`, 512K) should end at the stack, 368K, so an overlap fails the link.
7. **ASSUMPTION** (D-108): the firmware does not use Stop mode while the drive is armed. A fault cannot wake the MCU
   from Stop. Firmware repo to confirm.
8. **ASSUMPTION** (D-100): the firmware sets PWR_HOLD 5 ms after reset. The ≥ 100 ms button press rests on it
   (`docs/design-calcs.md` "Power button").
9. No CubeMX `.ioc` (clock tree, SMPS; no LSE, D-082): STM32CubeMX does not run in this environment.
   `scripts/check_pinmap.py` replaces it for the pins. Someone with CubeMX makes it.
10. Firmware repo: enable the IWDG.
11. Firmware repo: keep the parameter store and the BLE bonds in the external flash (REQ-TUNE-007, HW-MEM-001).
