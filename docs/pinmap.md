# Pin map: STM32WB55REV6 (VFQFPN68)

- **Source of truth:** `pin-data/pinmap.csv`.
- **Validation:** `scripts/check_pinmap.py --firmware ../e-inverted-pendulum`.
- **Package data:** `pin-data/stm32wb55rgvx_vfqfpn68.csv`, extracted by
  `scripts/extract_pin_data.py` from KiCad 10's `MCU_ST_STM32WB:STM32WB55RGVx` symbol (identical to KiCad 9's), which is
  generated from ST's STM32_open_pin_data. Spot-checked against DS11929 Rev 11 Tables 16 and 18.

The plan called for a CubeMX `.ioc`. STM32CubeMX can't run in this environment, so the script
replaces it for bonding, alternate functions, EXTI uniqueness and firmware parity. Generating the
`.ioc` (clock tree, SMPS; no LSE, D-082) is left for someone with CubeMX installed. It doesn't block the
schematic.

## What the check enforces

1. Every pin is bonded on VFQFPN68.
2. Every alternate function or ADC channel exists on its pin.
3. One signal per pin, and no net on two MCU pins. `DRV_NFAULT` reaches only PB12 (TIM1_BKIN) since D-108. From D-087
   to D-108 it also reached PC10 (EXTI10); before D-087, PA6 and PC4.
4. Unique EXTI lines. In use: 2 (NFC GPO), 6 (IMU data-ready), 14 (button, D-100). Lines 3 and 5 (the encoder
   index) are free since D-073, line 4 since D-087, line 10 since D-108.
5. Firmware parity (`--firmware`): each pin declared in `targets/platform_implementations/st/*.hpp` sits on the same
   pin. Since D-073 the check reports `leftIndex` (PC5) and `rightIndex` (PC3) as declared pins with no row: the board does
   not wire the index lines, and the firmware's target for this board leaves them out (owner, 2026-11-30). Since
   D-074 it also reports the IMU's `clock`, `miso` and `mosi` (PB13, PB14, PB15): the board has the IMU on SPI1. CI runs
   the check without `--firmware`. Since D-087 it also reports the nine symbols the remap moves (`leftInput1/2`,
   `faultBreak`, `faultInterrupt`, `spiSelect`, `resetPin`, `chipSelect`, `leftPhaseA`, `spiMosi`): the firmware's
   target for this board follows the table below. Since D-108 `faultInterrupt` has no row: the board takes the fault
   from TIM1's break.

## Firmware-visible changes

D-074: the IMU's bus moves from SPI2 (PB13 / PB14 / PB15) to SPI1 (PB3 / PB4 / PB5). Its data-ready line (PC6) stays.

D-087: no signal on U301's antenna side. VFQFPN68 pins 18–34 face the RF path and ST's RF-strip ground; the owner
(2026-12-09): "WE have i2c, nfc, drv and LED pins between pins 34 and 18, but that sucks, because is close to the
antenna. So move if possible to the rest of pins". Every signal there moved to a pin on the other three sides with the
peripheral it needs (`scripts/check_pinmap.py`: bonding, alternate function, EXTI lines). Pins 18–34 now carry only
the supply (VDD, VDDRF, VSSRF), RF1 and OSC_OUT.

| Signal | Before | Since D-087 | Firmware change |
|---|---|---|---|
| BRIDGE_B_IN1 / IN2 (`leftInput1/2`) | PA8 / PA9, TIM1_CH1 / CH2 | PB13 / PB14, TIM1_CH1N / CH2N | Channels 1 and 2 on their complementary pins alone: CCxE = 0, CCxNE = 1, so OCxN = OCxREF xor CCxNP (RM0434 Rev 16 Table 177). Same timer, same channels, same break. |
| DRV_FAULT_BREAK (`faultBreak`) | PA6, TIM1_BKIN | PB12, TIM1_BKIN | Pin and AF only |
| DRV_FAULT_IRQ (`faultInterrupt`) | PC4, EXTI4 | PC10, EXTI10; none since D-108 | D-108: the TIM1_BRK interrupt replaces it |
| DRV_CS (`spiSelect`) | PA4 | PD1 | GPIO port |
| DRV_RESET (`resetPin`) | PB9 | PD0 | GPIO port |
| IMU_CS (`chipSelect`) | PB12 | PC12 | GPIO port |
| ENC_L_A (`leftPhaseA`) | PC0, LPTIM1_IN1 | PB5, LPTIM1_IN1 | Pin and AF only |
| SPI1_MOSI (`spiMosi`) | PB5 | PA12 | Pin and AF only (USB is not used, D-009) |
| VBAT_SENSE | PC1, ADC1_IN2 | PC3, ADC1_IN4 | ADC channel |

D-108: one MCU pin per net. `DRV_NFAULT` keeps PB12 (TIM1_BKIN) and leaves PC10 (EXTI10). The break does all three
parts of REQ-DRIVE-004 with one pin. It clears MOE, so the four bridge inputs tri-state in hardware. With AOE = 0, MOE
stays clear until the firmware sets it again: the latch. BIF in TIM1_SR records the break, and BIE in TIM1_DIER raises
the TIM1_BRK interrupt, IRQ 24 (`stm32wb55xx.h` lines 105, 11297, 11344, 11754, 11757): the report. The firmware reads
the line level from PB12's input data register, which works in alternate-function mode. Firmware change:
`MotorDriverStm` drops `faultInterrupt` (PC10) and enables the break interrupt; hal-st's `PwmStm` configures the
break (`PwmStm.cpp:341-344`, `:380`) but has no break callback yet.
| LED_RGB | PA7, TIM17_CH1 | PB9, TIM17_CH1 | Pin and AF only; same timer and DMA request |
| I2C3_SCL / SDA | PB10 / PB11 | PC0 / PC1 | Pin and AF only |
| NFC_RF_DISABLE | PA3 | PC13 | GPIO port. PC13 is supplied through the backup switch: ≤ 3 mA sink, ≤ 2 MHz, ≤ 30 pF, not a current source (DS11929 Rev 18 Table 16 note 1). A static level into the tag's CMOS input suits it. |

Free since D-087: PA3–PA9, PB10, PB11, PC4. Free before: PB1, PB2, PB15, PC5, PC11, PC14, PC15 (no LSE, D-082), PE4.

Every pin on the board, top view, with its net and port (run `python3 scripts/pcb/pinout.py`).

New signals for the firmware's board target:

| Signal | Pin | Use |
|---|---|---|
| FLASH_CS | PA15 | SPI flash (ZD25WQ80C, D-103) on SPI1 (shared with the DRV8711 and the IMU; mode 0 suits all three, D-074) |
| VBAT_SENSE | PC3 / ADC1_IN4 | battery voltage, 100 k/27 k divider |
| LED_RGB | PB9 / TIM17_CH1 | 18 × WS2812B-2020-V6 chain (two 3 × 3 eyes, D-081) through a BSS138 level shifter (D-035, D-104); the status LED stays on PB0 (red since D-102) |
| I2C3 SCL/SDA | PC0 / PC1 | Qwiic expansion, M24C64 EEPROM (0x50), M24SR64-Y NFC tag (0x56) |
| NFC_GPO | PA2 / EXTI2 | M24SR64-Y GPO, open drain with a 20 k pull-up (MB1163 R8, D-039) |
| NFC_RF_DISABLE | PC13 | M24SR64-Y RF disable, output; high = RF off; 30 k pull-down (MB1163 R9, D-039) |

## Consequences

- **No index:** the MG310 encoders are A/B only (D-028). The board does not wire the index lines: PC5 is free, PC3 is
  VBAT_SENSE since D-087 (D-073).
- **No nSTALL:** the board leaves the DRV8711's nSTALL open; PB2 is free (D-073). The firmware never used it.
- **One SPI bus (D-074):** the DRV8711, the flash and the IMU share SPI1. The firmware bounds each transfer
  (`docs/firmware-interface.md`).
- **No SWO:** PB3 is SPI1_SCK.
- **No USB:** PA11 is TIM1_CH4 and PA12 is SPI1_MOSI (D-009, D-087).
- **SWD only:** PA15 (JTDI) is FLASH_CS, so firmware must not enable JTAG.
- **Bridge inputs (D-042, D-087):** PB13/PB14 (`leftInput1/2`, TIM1 CH1N/CH2N) drive bridge B, which feeds the left
  motor; PA10/PA11 (`rightInput1/2`, CH3/CH4) drive bridge A, the right motor. The break (BKIN, PB12) still disables all
  four: with MOE cleared and OSSI = 0 the outputs float and the pull-downs hold them low (RM0434 Rev 16 Table 177).
- **Reset-safe bridge:** PB13, PB14, PA10, PA11 and PB8 get pull-downs so the bridge stays tri-stated and the
  driver asleep while the MCU is in reset (HW-DRV-005).
