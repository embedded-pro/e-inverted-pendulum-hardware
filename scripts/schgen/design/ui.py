"""Sheet 8: status LED, addressable RGB LED chain, Qwiic I2C, I2C EEPROM, NFC tag, test points.

No buttons and no buzzer (D-035): the robot doubles as a toy and the RGB chain is its display.
Sources: docs/design-calcs.md (Status LED, RGB LEDs, Qwiic); WS2812B-2020-V6 datasheet; BSS138 (C7420339) level shifter (D-104);
SLVA689A; M24C64 DocID16891 Rev 33 (Fig. 2, s2.3-2.4); M24SR64-Y DocID023790 Rev 20 (Table 1, s2.6, Table 80);
NFC block copied from ST X-NUCLEO-NFC01A1 (MB1163 rev C-01, D-039); docs/nfc.md.
"""

from parts import HAND, HAND_D103, C, R, active, nobom, test_points
from sch import Sheet

LED = "LED_SMD:LED_0603_1608Metric"
RGB = "LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm"
SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
NFC = "e-inverted-pendulum:MB1163_"
RGB_COUNT = 18
RGB_PER_ROW = 6
RGB_ROW_Y = (43.18, 76.2, 109.22)
RGB_CAPS = [f"C{806 + i}" for i in range(12)] + [f"C{825 + i}" for i in range(6)]  # C818-C824 are taken
DY = 27.94


def status_led(sh):
    sh.box(15.24, 20.32, 81.28, 124.46, "Status LED (PB0)")
    r = R(sh, "R801", "1k", 43.18, 45.72, "LED_GREEN", "LED_G_A", rot=90, purpose="red ~1.5 mA (D-102)")
    d = active(sh, "D801", "KT-0603R", "Device:LED", LED, 63.5, 45.72, 180, value="red",
               purpose="status (PB0); red: the basic 0603 LED (D-102)")
    sh.nets(d, {"1": "GND", "2": "LED_G_A"})
    sh.rail("LED_GREEN", 45.72, [r["1"]], label="left", ext=2.54)
    sh.link(r["2"], d["2"], "LED_G_A")
    sh.vrail("GND", 73.66, [d["1"]], tap=(50.8, (0, 1)))
    sh.note(20.32, 66.04, [
        "The firmware's statusLed",
        "(PlatformImpl, PB0) drives it:",
        "it stays 1:1 with the",
        "NUCLEO pin map.",
        "",
        "Red, 1k: ~1.5 mA",
        "(V_F ~1.8 V, KT-0603R;",
        "net name kept, D-102)."])


def rgb_chain(sh):
    sh.box(86.36, 20.32, 405.13, 124.46,
           f"RGB LEDs: {RGB_COUNT} x WS2812B-2020-V6 on +5V (PB9 TIM17_CH1 + DMA, D-035, D-087)")
    shift = active(sh, "Q801", "BSS138", "Transistor_FET:BSS138", "Package_TO_SOT_SMD:SOT-23", 132.08, 48.26, 270,
                   purpose="3.3 V -> 5 V LED data shift: gate +3V3, source PB9, drain pulled to +5V (D-104)")
    shift.fpos = (5.08, -5.08, "left")
    pull = R(sh, "R812", "2.2k", 144.78, 40.64, "+5V", "LED_BUF",
             purpose="drain pull-up: 2.3 mA when low; tau 77 ns with 35 pF, V_IH reached <= 30 ns late (D-104)")
    term = R(sh, "R802", "33", 157.48, 50.8, "LED_BUF", "LED_D1", rot=90,
             purpose="series damping at the shifter output (mcu-circuit-design s9)")
    low = R(sh, "R803", "10k", 109.22, 57.15, "LED_DATA", "GND",
            purpose="holds PB9 low while it floats in reset: Q801 conducts and the LED data stays low (D-104)")
    sh.rail("LED_DATA", 50.8, [low["1"], shift["2"]], label="left", ext=7.62)
    sh.net(low["2"], "GND")
    sh.net(shift["1"], "+3V3")
    sh.rail("LED_BUF", 50.8, [shift["3"], pull["2"], term["1"]])

    leds = []
    for i in range(RGB_COUNT):
        row, col = divmod(i, RGB_PER_ROW)
        led = active(sh, f"D{802 + i}", "WS2812B-2020-V6", "LED:WS2812B-2020", RGB, 177.8 + 26.67 * col,
                     RGB_ROW_Y[row], value="WS2812B-2020", purpose=f"RGB LED {i + 1} of {RGB_COUNT} (D-035, D-081)")
        led.fpos = (6.35, -6.35, "left")
        sh.net(led["4"], "+5V")
        sh.net(led["2"], "GND")
        leds.append(led)
    sh.link(term["2"], leds[0]["3"], "LED_D1")
    for i in range(1, RGB_COUNT):
        net = f"LED_D{i + 1}"
        prev, nxt = leds[i - 1]["1"], leds[i]["3"]
        if i % RGB_PER_ROW:
            sh.link(prev, nxt, net)
        else:
            sh.path(net, [prev, (prev.x + 5.08, prev.y), (prev.x + 5.08, prev.y + 16.51), (nxt.x - 5.08, prev.y + 16.51),
                          (nxt.x - 5.08, nxt.y), nxt])
    sh.nc(leds[-1]["1"])

    caps = []
    for i, ref in enumerate(RGB_CAPS):
        row, col = divmod(i, 4)
        caps.append(C(sh, ref, "100n_0402_16V_X7R", 345.44 + 15.24 * col, 35.56 + 17.78 * row, "+5V", "GND",
                      purpose=f"LED {i + 1} VDD decoupling, at its pin (WS2812B-2020-V6 C_n)"))
    for row in range(5):
        y = 35.56 + 17.78 * row
        group = caps[4 * row:4 * row + 4]
        sh.rail("+5V", y - 5.08, [c["1"] for c in group], tap=(337.82, (0, -1)))
        sh.rail("GND", y + 5.08, [c["2"] for c in group], tap=(397.51, (0, 1)))
    c805 = C(sh, "C805", "10u_0805_25V_X5R", 116.84, 88.9, "+5V", "GND", purpose="LED chain local bulk (ASSUMPTION)")
    sh.rail("+5V", 81.28, [c805["1"]], tap=(106.68, (0, -1)))
    sh.rail("GND", 96.52, [c805["2"]], tap=(106.68, (0, 1)))
    sh.note(91.44, 104.14, [
        "12 mA per colour, 36 mA per LED at full white:",
        "648 mA for 18 (D-081); +5V budget ~806 mA, inside",
        "the TPS62933F (3 A) and L201 (I_sat 3.2 A).",
        "LED V_IH 0.55 VDD = 2.79 V at 5.08 V, V_IL 0.7 V: Q801",
        "lifts PB9 to 5 V (D-104); R803 keeps it low in reset.",
        "WS2812, GRB, 800 kHz from TIM17 + DMA, reset >= 280 us.",
        "100 nF per LED at its VDD pin (C806-C817, C825-C830).",
        "Two 3 x 3 eyes (D-081).  Brightness: firmware."])


def qwiic_eeprom(sh):
    sh.box(15.24, 101.6 + DY, 205.74, 198.12 + DY, "Qwiic I2C3 expansion and EEPROM (PC0 SCL, PC1 SDA)")
    j = sh.part("Connector_Generic_MountingPin:Conn_01x04_MountingPin", "J801", "Qwiic", (27.94, 129.54 + DY),
                mirror="y", fp="Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", lcsc="C160404",
                mpn="SM04B-SRSS-TB(LF)(SN)", Purpose="I2C3 expansion (Qwiic pinout)", **HAND)
    j.fpos = (-5.08, -7.62, "left")
    sh.nets(j, {"1": "GND", "2": "QWIIC_3V3", "MP": "GND"})
    ptc = active(sh, "F801", "SMD0805P010TF", "Device:Polyfuse_Small", "Fuse:Fuse_0805_2012Metric", 96.52,
                 162.56 + DY, 90, value="PTC 100mA", purpose="Qwiic 3V3 current limit: a shorted module can't pull +3V3 down (D-068)",
                 **HAND_D103)
    c824 = C(sh, "C824", "1u_0603_50V_X5R", 114.3, 166.37 + DY, "QWIIC_3V3", "GND", purpose="Qwiic supply at the connector (D-068)")
    sh.net(ptc["1"], "+3V3")
    sh.rail("QWIIC_3V3", 162.56 + DY, [ptc["2"], c824["1"]], label="right", ext=7.62)
    r808 = R(sh, "R808", "2.2k", 55.88, 123.19 + DY, "QWIIC_SDA", "+3V3", rot=180,
             purpose="I2C pull-up (SLVA689A window 967-3541 ohm)")
    r809 = R(sh, "R809", "2.2k", 68.58, 123.19 + DY, "QWIIC_SCL", "+3V3", rot=180, purpose="I2C pull-up")
    sh.rail("+3V3", 116.84 + DY, [r808["2"], r809["2"]], tap=(76.2, (0, -1)))
    sh.rail("QWIIC_SDA", 132.08 + DY, [j["3"], r808["1"]], label="right", ext=25.4)
    sh.rail("QWIIC_SCL", 134.62 + DY, [j["4"], r809["1"]], label="right", ext=12.7)
    esd = active(sh, "U801", "TPD4E05U06QDQARQ1", "Power_Protection:TPD4E05U06DQA", "Package_SON:USON-10_2.5x1.0mm_P0.5mm",
                 53.34, 157.48 + DY, dnp=True, purpose="Qwiic ESD; not fitted on the first build (D-103)")
    esd.fpos = (-12.7, -13.97, "left")
    sh.nets(esd, {"1": "QWIIC_SDA", "2": "QWIIC_SCL", "4": "QWIIC_3V3", "5": None, "3": "GND", "8": "GND",
                  "6": None, "7": None, "9": None, "10": None})

    ee = active(sh, "U802", "M24C64-RMN6TP", "Memory_EEPROM:24LC64", SOIC8, 147.32, 137.16 + DY,
                value="M24C64-RMN6TP", purpose="I2C EEPROM 64 Kbit at 0x50: E2..E0 low, WC low = writes enabled (D-031)")
    ee.fpos = (-10.16, -12.7, "left")
    c802 = C(sh, "C802", "100n_0402_16V_X7R", 185.42, 137.16 + DY, "+3V3", "GND", purpose="EEPROM bypass")
    sh.nets(ee, {"5": "QWIIC_SDA", "6": "QWIIC_SCL"})
    sh.rail("+3V3", 124.46 + DY, [ee["8"], c802["1"]], tap=(172.72, (0, -1)))
    sh.vrail("GND", 134.62, [ee["1"], ee["2"], ee["3"], (134.62, 152.4 + DY)])
    sh.path("GND", [ee["7"], (162.56, 139.7 + DY), (162.56, 152.4 + DY)])
    sh.rail("GND", 152.4 + DY, [(134.62, 152.4 + DY), ee["4"], (162.56, 152.4 + DY), c802["2"]], tap=(172.72, (0, 1)))
    sh.note(20.32, 182.88 + DY, [
        "Qwiic pinout: 1 GND, 2 3V3, 3 SDA, 4 SCL.  2.2k pull-ups: window 967-3541 Ohm, Fast mode, C_b 100 pF (SLVA689A).",
        "Pin 2 through F801 100 mA PTC + C824 1 uF: a shorted module can't brown out the MCU (D-068).",
        "U801 ESD at the connector (SDA, SCL, 3V3).  U802 M24C64-R at 0x50: E2..E0 low, WC low = writes enabled (D-031)."])


def nfc(sh):
    """MB1163 rev C-01 (ST X-NUCLEO-NFC01A1) sheet 1, as ST drew it, plus our I2C3 / PA2 / PC13 (D-039, D-087)."""
    sh.box(210.82, 101.6 + DY, 405.13, 198.12 + DY,
           "NFC tag: M24SR64-Y, copy of ST X-NUCLEO-NFC01A1 MB1163 rev C-01 (D-039); round coil, ours (D-079)")
    tag = active(sh, "U803", "M24SR64-YMN6T/2", "e-inverted-pendulum:M24SR64-Y", NFC + "SO8", 325.12, 175.26,
                 purpose="MB1163 U1: NFC Type 4 tag on I2C3 (0x56); GPO to PA2, RF disable from PC13 (D-039, D-087)")
    tag.fpos = (2.54, -13.97, "left")
    coil = nobom(sh, "AE801", "e-inverted-pendulum:NFC_Coil", "NFC_Coil_26.6mm",
                 "e-inverted-pendulum:NFC_Coil_Round_26.6mm", 233.68, 175.26, 270,
                 purpose="Printed round coil in the right ear, 4 turns on F.Cu + 4 on B.Cu (D-079, docs/nfc.md)")
    coil.fpos = (-3.81, -1.27, "right")
    fb = active(sh, "FB801", "GZ2012D601TF", "Device:FerriteBead_Small", NFC + "L_0805", 251.46, 142.24, 90,
                purpose="MB1163 L1: VCC ferrite; Wurth 742792042 on MB1163, the basic GZ2012D601TF here (D-103)")
    fb.fpos = (-3.81, -7.62, "left")
    c803 = C(sh, "C803", "1u_1206_50V_X7R", 266.7, 147.32, "NFC_VCC", "GND", fp=NFC + "CP_293D_A",
             purpose="MB1163 C3: VCC 1 uF; ST's 293D-A tantalum is a 1206 X7R on its land here (D-102)")
    c804 = C(sh, "C804", "100n_0603_50V_X7R", 279.4, 147.32, "NFC_VCC", "GND", fp=NFC + "C_0603",
             purpose="MB1163 C4: VCC 100 nF")
    c818 = C(sh, "C818", "100p_0603_50V_C0G", 292.1, 147.32, "NFC_VCC", "GND", fp=NFC + "C_0603",
             purpose="MB1163 C5: VCC 100 pF")
    flag = sh.flag("NFC_VCC", (299.72, 142.24), label=False)
    c820 = C(sh, "C820", "47p_0603_50V_C0G", 241.3, 167.64, "NFC_AC0", "GND", fp=NFC + "C_0603",
             purpose="MB1163 C8: AC0 tuning 47 pF")
    c822 = not_fitted(sh, "C822", 259.08, 167.64, "NFC_AC0", "GND", "MB1163 C9: AC0 tuning, not fitted (as on MB1163)")
    c823 = not_fitted(sh, "C823", 289.56, 175.26, "NFC_AC0", "NFC_AC1",
                      "MB1163 C2: across the coil, not fitted (as on MB1163)")
    c819 = C(sh, "C819", "47p_0603_50V_C0G", 271.78, 193.04, "NFC_AC1", "GND", fp=NFC + "C_0603",
             purpose="MB1163 C6: AC1 tuning 47 pF")
    c821 = not_fitted(sh, "C821", 292.1, 193.04, "NFC_AC1", "GND", "MB1163 C7: AC1 tuning, not fitted (as on MB1163)")
    gpo = R(sh, "R810", "20k", 365.76, 160.02, "NFC_GPO_PU", "+3V3", rot=180, fp=NFC + "R_0603",
            purpose="MB1163 R8: GPO pull-up (open drain, > 4.7k: DocID023790 Table 1), through D820 (D-100)")
    gpo_d = active(sh, "D820", "1N4148WS", "Diode:1N4148WS", "Diode_SMD:D_SOD-323", 360.68, 171.45, 90,
                   purpose="GPO pull-up diode (D-100): with +3V3 off, R810 can't pull NFC_GPO low")
    gpo_link = R(sh, "R811", "0", 370.84, 167.64, "NFC_GPO_PU", "NFC_GPO", dnp=True,
                 purpose="not fitted: fit to bypass D820 (ST's direct pull-up) without the NFC power-on")
    rf_off = R(sh, "R804", "30k", 355.6, 185.42, "NFC_RF_DIS", "GND", fp=NFC + "R_0603",
               purpose="MB1163 R9: RF disable pull-down (DocID023790 s2.6)")
    R(sh, "R805", "4.7k", 381.0, 152.4, "QWIIC_SDA", "+3V3", rot=180, dnp=True, fp=NFC + "R_0603",
      purpose="MB1163 R6: SDA pull-up, not fitted (the bus has its 2.2k pull-ups)")
    R(sh, "R806", "4.7k", 391.16, 152.4, "QWIIC_SCL", "+3V3", rot=180, dnp=True, fp=NFC + "R_0603",
      purpose="MB1163 R7: SCL pull-up, not fitted (the bus has its 2.2k pull-ups)")

    sh.rail("+3V3", 142.24, [fb["1"]], label="left", ext=5.08)
    sh.rail("NFC_VCC", 142.24, [fb["2"], c803["1"], c804["1"], c818["1"], flag["1"], (307.34, 142.24)])
    sh.path("NFC_VCC", [tag["8"], (307.34, 167.64), (307.34, 142.24)])
    sh.rail("NFC_AC0", 162.56, [coil["1"], c820["1"], c822["1"], c823["1"], (302.26, 162.56)])
    sh.path("NFC_AC0", [tag["2"], (302.26, 175.26), (302.26, 162.56)])
    sh.rail("NFC_AC1", 187.96, [coil["2"], c823["2"], c819["1"], c821["1"], (299.72, 187.96)])
    sh.path("NFC_AC1", [tag["3"], (299.72, 177.8), (299.72, 187.96)])
    sh.path("GND", [tag["4"], (309.88, 182.88), (309.88, 193.04)])
    sh.rail("GND", 193.04, [(309.88, 193.04)], tap=(309.88, (0, 1)))
    sh.nets(tag, {"5": "QWIIC_SDA", "6": "QWIIC_SCL"})
    sh.rail("NFC_GPO_PU", 163.83, [(345.44, 163.83), gpo_d["2"], gpo["1"], gpo_link["1"]])
    sh.rail("NFC_GPO", 175.26, [tag["7"], gpo_d["1"], gpo_link["2"]], label="right", ext=5.08)
    sh.rail("NFC_RF_DIS", 180.34, [tag["1"], rf_off["1"]], label="right", ext=5.08)
    sh.note(215.9, 203.2, [
        "Copy of ST X-NUCLEO-NFC01A1 (MB1163 rev C-01): values, lands and copper as ST's (scripts/pcb/mb1163_nfc.json, D-039).",
        "The coil is ours (D-079): round, 26.6 mm, 4 + 4 turns of 0.4 mm, 2.31 uH against 2.30 uH for ST's ANT14.",
        "M24SR64-Y: NFC Forum Type 4 (ISO 14443-A) on I2C3 at 0x56; GPO open drain -> PA2; RF disable <- PC13 (high = RF off).",
        "GPO also turns the board on (D-100, power sheet): R810 pulls up through D820, so the dead +3V3 can't hold NFC_GPO",
        "low while the board is off; R811 (not fitted) restores ST's direct pull-up.",
        "Coil + C_TUN 25 pF + C819 / C820 (47 pF each to GND): f0 about 14.9 MHz by calculation (scripts/nfc_round_coil.py).",
        "C821 / C822 / C823 not fitted, as on MB1163: tuning spares.  R805 / R806 not fitted: I2C3 has its 2.2k pull-ups.",
        "Derived from STMicroelectronics MB1163 rev C-01, Open Platform License (www.st.com/opla).  Keep metal off the coil."])


def not_fitted(sh, ref, x, y, n1, n2, purpose):
    part = sh.part("Device:C", ref, "NF", (x, y), fp=NFC + "C_0603", dnp=True, Purpose=purpose)
    sh.net(part["1"], n1)
    sh.net(part["2"], n2)
    return part


def build(project, values):
    sh = Sheet(project, 8, "ui", "User interface, expansion, test points")
    sh.desc = ["Status LED (PB0) + 18 RGB LEDs (PB9)", "Qwiic I2C3 + ESD, M24C64 EEPROM",
               "M24SR64-Y NFC tag (D-039) + round coil (D-079)", "No buttons, no buzzer (D-035)"]
    status_led(sh)
    rgb_chain(sh)
    qwiic_eeprom(sh)
    nfc(sh)
    sh.box(15.24, 231.14, 205.74, 271.78, "Test points")
    test_points(sh, 30.48, 259.08, [("TP801", "LED_DATA"), ("TP802", "QWIIC_SDA"), ("TP803", "QWIIC_SCL"),
                                    ("TP804", "GND")], pitch=25.4)
    return sh
