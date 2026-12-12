# Architecture

## Block diagram

```mermaid
graph LR
    BAT[3S LiPo 9.0-12.6 V] --> XT30[XT30] --> FUSE[Fuse 4 A] --> PP[Back-to-back PMOS 4x HL3407A<br/>on/off + reverse + soft-start]
    PP --> VM[VM bus<br/>SMBJ15A + 220 uF]
    VM --> DRV[DRV8711 + 4x CSD88537ND<br/>Rsense 2x 50 mOhm]
    DRV --> ML[Left MG310 + Hall A/B encoder]
    DRV --> MR[Right MG310 + Hall A/B encoder]
    VM --> DIV[VBAT divider] --> MCU
    VM --> BUCK[TPS62933 -> 5V0] --> LDO[AMS1117-3.3 -> 3V3]
    BUCK --> ENCP[Encoder VCC]
    ML -->|A B Z| BUF[ESD + SN74LVC3G17] --> MCU
    MR -->|A B Z| BUF
    LDO --> MCU[STM32WB55REV6<br/>SMPS 10 uH + 10 nH]
    MCU -->|TIM1 CH1-4, BKIN| DRV
    MCU -->|SPI1| DRV
    MCU -->|SPI1| FLASH[ZD25WQ80C flash]
    MCU -->|SPI1 + DRDY| IMU[MPU-6500]
    MCU -->|RF1| MLPF[MLPF-WB55-01E3] --> MATCH[0R + 3.6 nH / 1.2 pF, MB1355 copy] --> ANT[meander antenna on the tab]
    MCU --> DBG[STDC14: SWD + VCP]
    MCU -->|PB9 via BSS138 shifter| RGB[18 RGB LEDs on 5V0, two 3 x 3 eyes]
    MCU --> UI[Status LED, Qwiic, EEPROM, NFC tag]
```

Pins: `docs/pinmap.md`. Parts and stock: `bom/parts.csv`, checked by `.claude/skills/hardware-project/scripts/jlc_stock.py`.

## Power tree and budget

Numbers marked **A** are ASSUMPTIONS to replace with datasheet maxima during the schematic phase.

| Rail | Load | Current | Source |
|---|---|---|---|
| 3V3 | STM32WB55, CPU + radio (TX 0 dBm 8.8 mA, SMPS bypass) | 30 mA | DS11929 radio current table; CPU allowance **A** |
| 3V3 | MPU-6500 accel + gyro | 3.5 mA | **A**, check the MPU-6500 datasheet |
| 3V3 | SPI flash program/erase peak | 25 mA | allowance kept from the W25Q16JV; the ZD25WQ80C (D-103) draws 7 mA max (Table-20, I_CC3 / I_CC4) |
| 3V3 | Status LED at 2 mA, 2 × LVC3G17 | 5 mA | design choice |
| 3V3 | Qwiic allowance | 50 mA | design choice |
| **3V3 total** | | **≈ 115 mA** | AMS1117-3.3 (0.8 A, D-104): 0.29 W with its 11 mA I_Q and R205's 10 mA minimum load (`docs/design-calcs.md`) |
| 5V0 | 3V3 rail | 136 mA | 115 mA above + R205 10 mA + the AMS1117's I_Q 11 mA (p.3, D-104) |
| 5V0 | 2 MG310 Hall encoders | 20 mA | **ASSUMPTION**, about 10 mA each for a Hall encoder board |
| 5V0 | 18 × WS2812B-2020-V6 at full white (D-035, D-081) | 648 mA | 12 mA per colour (WS2812B-2020-V6 p.1) × 3 × 18 |
| 5V0 | R812, the LED data pull-up (D-104) | 2.3 mA | 5.08 V / 2.2 kΩ |
| **5V0 total** | | **≈ 806 mA** | TPS62933 (3 A), L201 peak 1.07 A at 12.6 V (`docs/design-calcs.md`) |
| VBAT | 5V0 buck input at 9.9 V, η ≈ 0.85 | ≈ 479 mA | 5 × 0.806 / 0.85 / 9.9 |
| VBAT | Two motors at I_trip (peak) | 2 × 2.0 A | S0 (D-027) |
| VBAT | Two motors, continuous (rated) | 2 × 0.5 A | MG310 listing |
| **VBAT peak** | | **≈ 4.5 A** | 4 A fuse (1206FA-4A): 1.5 A continuous is within 75 % derating; 4.5 A recovery bursts (≪ 1 s, LEDs at full white) are 112 % of rating (105 % with 12 LEDs), below the 250 % that opens it within 5 s (datasheet time-current table) |

## Safety chain (hardware part)

1. Power-on and reset (REQ-SYS-002, REQ-SAFE-009):
   - pull-downs on AIN1/AIN2/BIN1/BIN2 hold every bridge input low (tri-state);
   - a pull-down on SLEEPn keeps the DRV8711 asleep;
   - the DRV8711's SCS pull-down keeps SPI1 traffic from reaching it until firmware selects it.
2. A driver fault (nFAULT, open-drain) reaches TIM1_BKIN (PB12, D-087), which tri-states all four inputs in hardware with no firmware involved. The same break latches the fault (MOE stays clear) and raises the TIM1_BRK interrupt to report it (REQ-DRIVE-004). PB12 is nFAULT's only MCU pin (D-108).
3. Switching off the board while the wheels spin: the bridges' body diodes rectify the motor back-EMF onto VM, where the 220 µF and the SMBJ15A absorb it (HW-PWR-004, verified in S1).
4. The battery voltage is visible to the MCU (PC3, ADC1_IN4) for the undervoltage fault (HW-PWR-006).
