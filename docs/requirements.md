# Hardware requirements

Every requirement traces to a firmware requirement (`REQ-*`, in
`e-inverted-pendulum/documentation/requirements/*.yaml`), a firmware design fact (file:line in
that repo), or a decision in `docs/decisions.md`.

Verification methods:
- **R**: design review against the schematic or layout;
- **S**: simulation in `simulation/` (S0–S5, see `docs/plan.md`);
- **B**: bring-up test in `docs/bringup.md`.

## Power

| ID | Requirement | Source | Verify |
|---|---|---|---|
| HW-PWR-001 | The board shall start from a 3S LiPo at 9.11 V typical (9.8 V worst case: the TPS62933F EN rising threshold through R201 / R202, ZHCSO99D §8.5), keep running down to 8.47 V, and survive 13.5 V (a pack charged with a mis-set charger) without damage. | D-003, D-019, D-068 | R, S1 |
| HW-PWR-002 | The motor bus (VM) shall stay ≥ 8.0 V, the DRV8711 VM minimum (TI SLVSC40), at the lowest battery voltage under peak motor current. | D-003 | S1, S3 |
| HW-PWR-003 | Reverse battery connection shall neither damage the board nor apply more than 1 mA to any load. | `mcu-circuit-design` §11 | S1, B |
| HW-PWR-004 | When the board is switched off while the wheels turn, regenerated energy shall not raise VM above 24 V. The TVS clamp must stay under the lowest absolute maximum on the bus: 30 V (HL3407A V_DS, D-104; the AO4805's too); the TPS62933 VIN is 32 V abs max, 30 V recommended (SLUSEA4 s8.1, s8.3). | D-011 | S1 |
| HW-PWR-005 | 3V3 ripple at VDDRF shall stay within ST AN5165 limits. | `rf-layout` §5 | S4, B |
| HW-PWR-006 | Battery voltage shall be measurable by the MCU ADC with ±50 mV/cell accuracy (3σ). This closes the open undervoltage item in the firmware's `safety-supervisor.md`. | firmware `safety-supervisor.md` "Open items" | S5, B |
| HW-PWR-007 | A push button shall turn the board on with a press of ≤ 100 ms, the MCU shall hold it on, and releasing the hold shall disconnect every load from the battery (one back-to-back P-FET pair). Off-state drain ≤ 10 µA. | D-011, D-100 | R, S1, B |
| HW-PWR-008 | An open NFC session (the M24SR64-Y's GPO low) shall turn the board on, as a fitted option (R114) that can be taken off without other rework. Unverified until D-100's bench test. | D-100 | B |

## Motor drive

| ID | Requirement | Source | Verify |
|---|---|---|---|
| HW-DRV-001 | One DRV8711 shall drive two brushed DC motors, bridge B = left and bridge A = right (D-042), through its xIN inputs with the indexer bypassed. | REQ-DRIVE-002, `motion-actuation.md` Part A | R |
| HW-DRV-002 | The four bridge inputs shall connect to TIM1: BIN1/BIN2 (bridge B, left motor) to PB13/PB14 (CH1N/CH2N, D-087) and AIN1/AIN2 (bridge A, right motor) to PA10/PA11 (CH3/CH4). | `MotorDriverStm.cpp:19-28`, D-042, D-087 | R (`check_pinmap.py`) |
| HW-DRV-003 | DRV8711 nFAULT shall connect to PB12 (TIM1_BKIN) and to no other MCU pin, so a fault tri-states all four inputs in hardware. The firmware latches and reports the fault from the TIM1 break flag and interrupt. | REQ-DRIVE-004, REQ-SAFE-006, `MotorDriverStm.hpp:34-35`, D-087, D-108 | R, B |
| HW-DRV-004 | The DRV8711 shall be configurable and readable over SPI1 (PB3/PB4/PA12, CS PD1 active-high). SLEEPn = PB8, RESET = PD0. | REQ-DRIVE-001, REQ-SYS-003, D-087 | R, B |
| HW-DRV-005 | With the MCU in reset or unpowered, the bridges shall be tri-stated: every xIN low and SLEEPn asserted, using pull-downs. | REQ-SYS-002, REQ-SAFE-009 | R, B |
| HW-DRV-006 | Rsense shall let the configured trip current span from below the motor's rated current up to its stall current, with TORQUE ≤ 255 at the chosen ISGAIN (`Drv8711DriverConfiguration.cpp:10-19`). | REQ-DRIVE-005 | S0, S2 |
| HW-DRV-007 | The bridges shall switch at 25 kHz centre-aligned. Current ripple shall be within the S0 bound for the motor's electrical time constant. | REQ-DRIVE-007, `MotionActuationImpl.hpp:18` | S0, S2 |
| HW-DRV-008 | FET junction temperature shall stay < 100 °C at the worst-case continuous current and 40 °C ambient. | `power-pcb-layout` §3.7 | S2, B |
| HW-DRV-009 | Motor connectors shall carry the trip current continuously. | D-002 | R |

## Sensing

| ID | Requirement | Source | Verify |
|---|---|---|---|
| HW-SNS-001 | The IMU (MPU-6500) shall be on SPI1 (PB3/PB4/PA12), shared with the DRV8711 and the flash, with CS on PC12 and data-ready on PC6 (EXTI6). The earlier layout had it alone on SPI2 (PB13/PB14/PB15). | REQ-IMU-001, D-074, D-087, `InertialSensorStm.hpp:34-35` (CS, data-ready) | R (`check_pinmap.py`) |
| HW-SNS-002 | The IMU shall be mounted rigidly on the plate, on the centre line about 66 mm above the axle (D-043, D-101). Its position and the mounting-to-body axis map (body x, y, z = chip Z, X, Y for forward = the component side) are published for the firmware in `docs/firmware-interface.md`. | REQ-IMU-007, `imu-sensing.md`, D-029 | R |
| HW-SNS-003 | Left encoder A/B = PB5 (LPTIM1_IN1, D-087) / PC2 (LPTIM1_IN2). Right encoder A/B = PA0 (TIM2_CH1) / PA1 (TIM2_CH2). The MG310 has no index (D-028). The index lines are not wired: the buffers' third outputs are open, PC5 is free (D-073). | REQ-ODOM-001, REQ-ODOM-005, `WheelEncodersStm.hpp:23-29`, D-028, D-073, D-087 | R (`check_pinmap.py`) |
| HW-SNS-004 | Encoder inputs shall carry clean edges up to the maximum edge rate from S0 with ≥ 2× margin. They shall not back-power the MCU while 3V3 is off. | REQ-ODOM-001, D-012 | S5, B |
| HW-SNS-005 | Not met, by decision: the index (Z) lines are dropped (D-073). The MG310 gives no index (D-028), and a routing trial without them closed four more of the MCU's signals (`docs/relayout.md` §6). REQ-ODOM-005 is reported to the firmware as unsupported by this motor. A motor with an index needs the lines back on EXTI-capable pins with unique line numbers. | REQ-ODOM-005, `imu-sensing.md` (EXTI uniqueness), D-028, D-073 | R (`check_pinmap.py`) |

## Radio, clocks, storage, interfaces

| ID | Requirement | Source | Verify |
|---|---|---|---|
| HW-RF-001 | The BLE link shall work through an on-board antenna with the battery and motors fitted. | REQ-LINK-001 | B (VNA, RSSI) |
| HW-RF-002 | HSE 32 MHz with total error ≤ ±50 ppm after trim. The BLE sleep clock (±500 ppm) is HSE / 1024: no LSE (D-082). | `rf-layout` §6, `PlatformImpl.cpp:3`, `PlatformImpl.hpp:88`, AN5289 Rev 18 p. 47, D-082 | R, B |
| HW-MEM-001 | Non-volatile storage for parameters and bonds: the ZD25WQ80C SPI NOR flash (1 MB; the W25Q16JV before D-103) on SPI1 with CS on PA15. | REQ-TUNE-007, D-005, D-103 | R, B |
| HW-MEM-002 | An I2C EEPROM (M24C64, 64 Kbit) on I2C3 at address 0x50 for calibration and configuration. | D-031 | R, B |
| HW-IF-001 | USART1 (PB6 TX / PB7 RX) console, SWD and NRST on an STDC14 connector. | `PlatformImpl.hpp:61-65`, D-009 | R, B |
| HW-IF-002 | Local status for a robot that doubles as a toy: a chain of 18 addressable RGB LEDs (two 3 × 3 eyes, D-081) on PB9 (TIM17_CH1 + DMA, 5 V through a level shifter; D-087), the status LED on PB0 (red since D-102), and test pads on the rails and key signals. No buttons but the power button (D-100), no buzzer, no power LED. | firmware statusLed (PB0); D-035 (supersedes the D-009 review addition), D-081, D-102 | R |
| HW-IF-003 | Every off-board signal shall have ESD protection at its connector, except the STDC14 service port J301 (internal, used with the robot open) and the motor outputs (the bridge FETs' body diodes and the SMBJ15A), waived by D-068; no SS34 clamps since D-080. The first build leaves the arrays U601 / U603 / U801 off (D-103, a study build): J601, J602 and J801 have no ESD until they are fitted. | `mcu-circuit-design` §6, `interface-layout` §2, D-068, D-080, D-103 | R |
| HW-IF-004 | An NFC Forum Type 4 tag (M24SR64-Y) on I2C3 (0x56), with its GPO interrupt on PA2 (EXTI2; it also turns the board on, HW-PWR-008), RF disable from PC13 (D-087), and ST's ANT14 PCB coil (X-NUCLEO-NFC01A1 copy) readable by a phone at the top-right corner of the front. | D-030, D-039 | R, B (phone read) |

## Mechanical

| ID | Requirement | Source | Verify |
|---|---|---|---|
| HW-MEC-001 | The PCB carries every electronic part. It bolts to the WHEELTEC U-bracket (which holds both motors) in its bottom 25 mm strip, and carries the battery on its back. | D-006, D-025, D-026 | R |
| HW-MEC-002 | Wheel radius 0.0325 m (65 mm wheels) and track width about 0.15 m (102 mm bracket plus hubs). Final values are measured and fed back to the firmware (placeholders 0.034 m / 0.145 m). | `WheelOdometryImpl.hpp:19-20`, D-026 | R |
| HW-MEC-003 | Mass, CoM height ℓ and inertia J shall be computed from the CAD/mass budget and published for the firmware model. | `pendulum-dynamics.md` | S0 |
| HW-MEC-004 | A fall shall not strike the antenna edge: bumpers on both faces near the top. | D-007 | R |
