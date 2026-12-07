# Pin map: STM32WB55RGV6 (VFQFPN68)

- **Source of truth:** `pin-data/pinmap.csv`.
- **Validation:** `scripts/check_pinmap.py --firmware ../e-inverted-pendulum`.
- **Package data:** `pin-data/stm32wb55rgvx_vfqfpn68.csv`, extracted by
  `scripts/extract_pin_data.py` from KiCad 10's `MCU_ST_STM32WB:STM32WB55RGVx` symbol (identical to KiCad 9's), which is
  generated from ST's STM32_open_pin_data. Spot-checked against DS11929 Rev 11 Tables 16 and 18.

The plan called for a CubeMX `.ioc`. STM32CubeMX can't run in this environment, so the script
replaces it for bonding, alternate functions, EXTI uniqueness and firmware parity. Generating the
`.ioc` (clock tree, SMPS; no LSE on r2, D-082) is left for someone with CubeMX installed. It doesn't block the
schematic.

## What the check enforces

1. Every pin is bonded on VFQFPN68.
2. Every alternate function or ADC channel exists on its pin.
3. One signal per pin. The only shared net is `DRV_NFAULT`, which reaches PA6 (TIM1_BKIN) and
   PC4 (EXTI4), as the firmware expects.
4. Unique EXTI lines. In use: 0 (button), 2 (NFC GPO), 4 (driver fault), 6 (IMU data-ready). Lines 3 and 5 (the
   encoder index) are free since D-073.
5. Firmware parity (`--firmware`): each pin declared in `targets/platform_implementations/st/*.hpp` sits on the same
   pin. Since D-073 the check reports `leftIndex` (PC5) and `rightIndex` (PC3) as declared pins with no row: r2 does
   not wire the index lines, and the firmware's target for this board leaves them out (owner, 2026-11-30). Since
   D-074 it also reports the IMU's `clock`, `miso` and `mosi` (PB13, PB14, PB15): r2 has the IMU on SPI1. CI runs
   the check without `--firmware`.

## Firmware-visible changes

One change to existing pins (D-074): the IMU's bus moves from SPI2 (PB13 / PB14 / PB15) to SPI1 (PB3 / PB4 / PB5).
Its chip select (PB12) and data-ready line (PC6) stay. PB13, PB14 and PB15 are free.

New signals for the firmware's board target:

| Signal | Pin | Use |
|---|---|---|
| FLASH_CS | PA15 | W25Q16 on SPI1 (shared with the DRV8711 and the IMU; mode 0 suits all three, D-074) |
| VBAT_SENSE | PC1 / ADC1_IN2 | battery voltage, 100 k/27 k divider |
| LED_RGB | PA7 / TIM17_CH1 | 18 × WS2812B-2020-V6 chain (two 3 × 3 eyes, D-081) through an SN74AHCT1G125 (D-035); green status LED stays on PB0 |
| I2C3 SCL/SDA | PB10 / PB11 | Qwiic expansion, M24C64 EEPROM (0x50), M24SR64-Y NFC tag (0x56) |
| NFC_GPO | PA2 / EXTI2 | M24SR64-Y GPO, open drain with a 20 k pull-up (MB1163 R8, D-039) |
| NFC_RF_DISABLE | PA3 | M24SR64-Y RF disable, output; high = RF off; 30 k pull-down (MB1163 R9, D-039) |

## Consequences

- **No index:** the MG310 encoders are A/B only (D-028). r2 does not wire the index lines: PC5 and PC3 are free (D-073).
- **No nSTALL:** r2 leaves the DRV8711's nSTALL open; PB2 is free (D-073). The firmware never used it.
- **One SPI bus (D-074):** the DRV8711, the flash and the IMU share SPI1. The firmware bounds each transfer
  (`docs/firmware-interface.md`).
- **No SWO:** PB3 is SPI1_SCK.
- **No USB:** PA11 is TIM1_CH4 (D-009).
- **SWD only:** PA15 (JTDI) is FLASH_CS, so firmware must not enable JTAG.
- **Bridge inputs (D-042):** PA8/PA9 (`leftInput1/2`, TIM1 CH1/CH2) drive bridge B, which feeds the left motor;
  PA10/PA11 (`rightInput1/2`, CH3/CH4) drive bridge A, the right motor. Pins and channels are unchanged for the firmware;
  only the nets (`DRV_BIN1/2`, `DRV_AIN1/2`) and the DRV8711 bridge behind them changed.
- **Reset-safe bridge:** PA8–PA11 and PB8 get pull-downs so the bridge stays tri-stated and the
  driver asleep while the MCU is in reset (HW-DRV-005).
