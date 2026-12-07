# Firmware interface: what the board needs from the firmware

The firmware's board target for this PCB (a copy of `targets/platform_implementations/st/`) must
apply these settings. Existing pins are unchanged, with one exception: the IMU's bus moves from SPI2 to SPI1
(D-074, `docs/pinmap.md`).

| Area | Requirement | Source |
|---|---|---|
| Clocks | **No LSE (D-082).** RF wake-up clock **HSE / 1024** (`RfWakeupClock::highSpeedExternal`, `PlatformImpl.hpp:122`); a clock init that never starts the LSE (no LSEDRV, no LSE-ready wait); the BLE stack's sleep-clock accuracy set for the HSE (±50 ppm after trim); **no Stop modes while the radio is on** (the HSE stops in Stop); PC14 / PC15 in analog mode. No RTC from the LSE | AN5289 Rev 18 p. 47; D-082 |
| Clocks | HSE trim (HSETUNE): median of a sample of boards, stored in OTP | AN5042; rf-layout s6 |
| Power | SMPS may be enabled (10 µH + 10 nH fitted); **SMPS clock 4 MHz** (the 10 µH value is for 4 MHz; 2.2 µH would be needed at 8 MHz); bypass for precision ADC reads if needed | DS11929 s3.7, Table 6; review #11, D-068 |
| Debug | SWD only; PA15 (JTDI) is FLASH_CS, so JTAG must stay off | `docs/pinmap.md` |
| Unused pins | Every unconnected GPIO in analog mode | mcu-circuit-design s6 |
| IMU | MPU-6500 on SPI1 (CS PB12, active-low; D-074): accept WHO_AM_I 0x70; set I2C_IF_DIS right after start-up (≤ 100 ms from power-up); SPI ≤ 1 MHz for config, ≤ 20 MHz for sensor reads; INT active-high push-pull pulse | PS-MPU-6500A-01 s6.1, s6.5, Tables 4, 5 and 8 |
| IMU axes | Board mounted vertically: publish the body-frame axis map once the layout fixes the IMU orientation (REQ-IMU-007) | HW-SNS-002 |
| SPI1 | **The board's one SPI bus (D-074).** Shared by the DRV8711 (CS PA4, active-high, ≤ 4 MHz), the W25Q16 (CS PA15, active-low, ≤ 133 MHz) and the MPU-6500 (CS PB12, active-low, ≤ 1 MHz for config, ≤ 20 MHz for sensor reads); per-device prescaler. **Mode 0 only:** until I2C_IF_DIS is set the MPU-6500 also listens for I2C on SCLK / SDI; in mode 0 SDI never changes while SCLK is high, so no START forms. **While the control loop runs, no transfer to the flash or the DRV8711 holds the bus longer than 500 µs** (ASSUMPTION, open item 3): an IMU read (about 120 µs) then starts at most 500 µs late, inside REQ-RT-004's 3 ms. One owner of the bus puts the three drivers' transfers in sequence | SLVSC40 p.8; W25Q16JV s6.1; PS-MPU-6500A-01 s6.1, s6.3, s6.5; D-074 |
| DRV8711 | **Bridge B drives the left motor and bridge A the right (D-042).** TIM1 CH1/CH2 (PA8/PA9, `leftInput1/2`) reach BIN1/BIN2 and TIM1 CH3/CH4 (PA10/PA11, `rightInput1/2`) reach AIN1/AIN2, so the pins and timer channels are as the firmware has them; the STATUS register's B bits (BOCP, BPDF) are the left motor's and the A bits the right's. PWMMODE = 1; **ISGAIN 20, TORQUE 186 (I_trip 2.0 A with 50 mΩ)**; IDRIVEP = IDRIVEN = 00; TBLANK ≥ 1.2 µs; DTIME 850 ns as today; 0.5 A continuous motor rating enforced by an I²t model | S0 (D-027), S2 (D-022); SLVSC40 p.7, p.11 |
| Flash | JEDEC ID EFh 4015h; wait 5 ms after power-up before writes | W25Q16JV s9.1, s10.3 |
| Battery | VBAT = ADC(PC1) / 0.2126, sampled at ≤ 100 Hz; per-board calibration stored in flash (needed for ±50 mV/cell); arm only above 9.9 V; undervoltage fault and disarm below ~9.5 V under load (hardware cut-off at 8.47 V) | `docs/design-calcs.md`; S3, S5 |
| Power switch | Switching off takes ~100 ms (soft gate); stop the motors before the switch is turned off | S1 (D-021) |
| Encoders | MG310 Hall A/B only: **no index**, so REQ-ODOM-005 can't be met with this motor. r2 does not wire the index lines: PC5 and PC3 are free (D-073). Gear 20; CPR = 4 × 13 × 20 = **1040** counts per wheel revolution (13 PPR ASSUMED, count at bring-up); LPTIM1 clocked from PCLK/HSI16 | S0; D-027, D-028 |
| UI | Green status LED PB0 (active high, unchanged). **18 × WS2812B-2020-V6 RGB LEDs on PA7 (`LED_DATA`, TIM17_CH1 PWM + DMA)**, two 3 × 3 eyes (D-081): WS2812 protocol, GRB order, MSB first, 1.25 µs bit, reset ≥ 280 µs; one frame is 18 × 24 bits; PA7 idles low (10k pull-down). Chain order: D802–D813 as before (each eye's 2 × 3), then the eyes' top row D814 → D819 (right eye's outer LED first, from the component side). The hardware is sized for all 18 at full white (648 mA on +5V, 3.24 W); brightness is a firmware choice. **Cap the average brightness** (e.g. ≤ 25 %, ≈ 0.8 W) and track the gyro bias against TEMP_OUT: the LEDs heat the board round U701 (review 2026-12-07 #4, open). No buttons, no buzzer (D-035); PD0 and PB1 unused. BOOT0: no button, use the boot option bytes over SWD or bridge TP302 to +3V3 at reset | `docs/pinmap.md`; WS2812B-2020-V6 datasheet p.4–5; D-035, D-081 |
| Expansion | Qwiic on I2C3 (PB10 SCL, PB11 SDA), 3V3 through F801 (100 mA PTC, r2) | `docs/pinmap.md`; D-068 |
| EXTI | PA2 (NFC GPO) owns EXTI line 2. r2 does not wire the DRV8711's nSTALL (unused in PWM mode): PB2 is free (D-073) | DS11929 (EXTI line = pin number); review #19, D-068, D-073 |
| Model | m 0.387 kg, ℓ 28.6 mm, J 4.36e-04 kg·m² about the CoM, τ 83 ms; **pitch setpoint about 18° toward the front**; fall limit measured from the setpoint; wheel r **0.0325 m**; track width about 0.15 m; include the reflected rotor inertia (≈ 8e-4 kg·m²) | `docs/mechanical.md`; S0 |
| Motor voltage | Cap the **average motor voltage at 7.4 V** (duty ≤ 7.4 / VBAT): the MG310 is a 7.4 V motor on a 3S bus | S0 (D-027) |
| IMU position and axes | **U701 on the centre line, 78 mm above the axle** (x 0, z 78; D-043): subtract the tangential acceleration r·θ̈ (r = 78 mm) from the accelerometer (θ̈ from the gyro) or keep the complementary-filter crossover low. **Axis map:** the MPU-6500 sits at rotation 0, pin 1 top-left as seen from the component side, so chip +X points across the plate to the right (+x), +Y up the plate (+z) and +Z out of the component side. With forward = the component side, **body (x, y, z) = chip (+Z, +X, +Y)** (a right-handed cyclic permutation); with forward = the back, body x and y both change sign. Set it in the board implementation's signed permutation and verify by tilting (`imu-sensing.md` Part C) | D-043; PS-MPU-6500A-01 §9.1; `docs/mechanical.md` |
| I2C3 devices | Qwiic expansion plus **M24C64 EEPROM at 0x50** (E2..E0 = 0, WC low: writes enabled; 32-byte pages, 5 ms write cycle) and **M24SR64-Y NFC tag at 0x56** (device select 1010110x); keep external Qwiic devices off these addresses | D-031, D-039; M24C64 DocID16891, M24SR64-Y DocID023790 Rev 20 Table 80 |
| NFC tag | **M24SR64-Y, NFC Forum Type 4 (ISO 14443-A)**: the host talks to it over I2C with the Type 4 command set (session open, select NDEF / system / CC file, read / update binary), not as a plain memory. **GPO on PA2 (EXTI2)**, open drain with a 20k pull-up, configured in the system file (session open on delivery). **RF disable on PA3** (output; high = RF off, 30k pull-down keeps RF on while the MCU is in reset) | D-039; DocID023790 Rev 20 s2.6, s2.7 |

## Open items

1. Firmware repo: set the IMU's signed permutation (body = chip Z, X, Y for forward = the component side) and r = 78 mm,
   and verify both by tilting the robot (D-043).
2. Firmware repo: `documentation/design/motion-actuation.md` Part A says "the left motor hangs on the first bridge".
   Since D-042 the left motor is on bridge B (pins and timer channels unchanged); update that sentence there.
3. **ASSUMPTION** (D-074): the 500 µs bound on other SPI1 transfers while the loop runs. It is a proposal, not a
   measured value. A 256-byte flash page with its four header bytes takes 0.26 ms on the bus at 8 MHz. Firmware
   repo: measure the IMU read's delay with flash writes and DRV8711 status reads in progress.
4. Firmware repo: the target for this board puts the IMU on SPI1 (PB3 / PB4 / PB5) and shares the bus between three
   drivers. `InertialSensorStm.hpp:31-37` names SPI2 on PB13 to PB15.
