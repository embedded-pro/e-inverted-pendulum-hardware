"""Sheet 1: battery input, fuse, back-to-back P-FET switch with soft start (D-011, D-021), TVS, VBAT sense, and the
push button that turns the board on, the MCU's hold and the NFC power-on (D-100).

Sources: docs/design-calcs.md (Power path, Power button, VBAT sense); Littelfuse SMBJ p.2; HL3407A datasheet (C28646269,
Hongjiacheng Rev 2.0) p.1-2; S1;
C&K KMR2 (KMR231NGLFS, C221679; datasheet as C99271); AOS AO3400A (C20917); 1N4148WS (C2128); M24SR64-Y DocID023790 Rev 20.
"""

from parts import HAND, HAND_D103, C, R, active, test_points
from sch import Sheet

PFET = "Transistor_FET:AO3401A"  # P-MOSFET, SOT-23 1 G, 2 S, 3 D: the HL3407A's pinout (datasheet p.1)
SOT23 = "Package_TO_SOT_SMD:SOT-23"


def build(project, values):
    sh = Sheet(project, 1, "power_entry", "Battery input and protection")
    sh.desc = ["XT30 3S LiPo input, 4 A fuse", "4 x HL3407A back-to-back P-FET switch (2 per side):", "reverse polarity, soft start",
               "SMBJ15A clamp, VBAT sense divider", "SW101 push button + MCU hold, NFC power-on (D-100)"]

    sh.box(15.24, 20.32, 182.88, 129.54, "Input, fuse and power path (D-011, D-021)")
    j = sh.part("Connector_Generic:Conn_01x02", "J101", "XT30 battery", (25.4, 50.8), mirror="y",
                fp="e-inverted-pendulum:AMASS_XT30UPB-F_1x02_P5.00mm_Vertical", lcsc="C108769",
                mpn="XT30UPB-F30.G.Y", Purpose="3S LiPo input, pad 1 = +", **HAND)
    j.fpos = (-5.08, 8.89, "left")
    f = active(sh, "F101", "1206FA-4A", "Device:Fuse", "Fuse:Fuse_1206_3216Metric", 40.64, 50.8, 90,
               value="4A fast", purpose="300 A @ 24 V breaking capacity", **HAND_D103)
    qa = active(sh, "Q101", "HL3407A", PFET, SOT23, 60.96, 53.34, 90,
                purpose="drain to the battery: blocks a reversed pack (D-011, D-104)")
    qb = active(sh, "Q104", "HL3407A", PFET, SOT23, 119.38, 53.34, 90, mirror="y",
                purpose="drain to VBAT: switches the load (D-011, D-104)")
    qa.fpos = (-3.81, -10.16, "left")
    qb.fpos = (-3.81, -10.16, "left")
    # D-104: a second HL3407A in parallel with each (S3: the pair's 2 x 46 mOhm sagged VBAT 0.2 V more on a 4 A step)
    qc = active(sh, "Q105", "HL3407A", PFET, SOT23, 48.26, 86.36, 90,
                purpose="in parallel with Q101: halves the battery side's R_DS(on) and heat (D-104)")
    qd = active(sh, "Q106", "HL3407A", PFET, SOT23, 116.84, 86.36, 90, mirror="y",
                purpose="in parallel with Q104: halves the load side's R_DS(on) and heat (D-104)")
    qc.fpos = (-3.81, -10.16, "left")
    qd.fpos = (-3.81, -10.16, "left")
    sh.nets(qc, {"1": "PP_G", "2": "PP_S", "3": "BAT_F"})
    sh.nets(qd, {"1": "PP_G", "2": "PP_S", "3": "VBAT"})
    r101 = R(sh, "R101", "100k", 73.66, 58.42, "PP_G", "PP_S", rot=180, purpose="gate off while SW_ON is released")
    d101 = active(sh, "D101", "BZT52C15", "Device:D_Zener", "Diode_SMD:D_SOD-123", 83.82, 58.42, 270,
                  purpose="V_GS clamp 14.25-15.75 V < 20 V (BZT52C15, C19077412 datasheet)")
    sh.nets(d101, {"1": "PP_S", "2": "PP_G"})
    c102 = C(sh, "C102", "1u_0603_50V_X5R", 99.06, 58.42, "PP_G", "PP_S", rot=180,
             purpose="holds V_GS ~ -0.5 V on hot plug with the switch off (S1)")
    r102 = R(sh, "R102", "100k", 68.58, 73.66, "PP_G", "SW_ON",
             purpose="SW_ON low: V_GS = -VBAT/2 (-4.5 V at 9 V); 0.08 mA Miller current (S1)")
    r103 = R(sh, "R103", "1k", 129.54, 66.04, "PP_G", "PP_SS", rot=90, purpose="Miller soft start series R")
    c101 = C(sh, "C101", "47n_0603_50V_X7R", 137.16, 58.42, "PP_SS", "VBAT", rot=180,
             purpose="Miller soft start: ~1.7 V/ms, ~0.7 A inrush (S1)")
    d102 = active(sh, "D102", "SMBJ15A", "Device:D_Zener", "Diode_SMD:D_SMB", 152.4, 58.42, 270, value="SMBJ15A",
                  purpose="TVS after the FETs: V_RWM 15 V, V_C 24.4 V")
    fv = sh.flag("VBAT", (165.1, 50.8), label=False)
    fg = sh.flag("GND", (165.1, 99.06), label=False)

    sh.link(j["1"], f["1"], "BAT_P")
    sh.link(f["2"], qa["3"], "BAT_F")
    sh.rail("PP_S", 50.8, [qa["2"], r101["2"], d101["1"], c102["2"], qb["2"]])
    sh.rail("PP_G", 66.04, [qa["1"], r101["1"], r102["1"], d101["2"], c102["1"], qb["1"], r103["1"]])
    sh.net(r102["2"], "SW_ON")
    sh.link(r103["2"], c101["1"], "PP_SS")
    sh.rail("VBAT", 50.8, [qb["3"], c101["2"], d102["1"], fv["1"]], tap=(172.72, (0, -1)))
    sh.path("GND", [j["2"], (33.02, 53.34), (33.02, 99.06)])
    sh.rail("GND", 99.06, [(33.02, 99.06), d102["2"], fg["1"]], tap=(172.72, (0, 1)))
    sh.note(20.32, 104.14, [
        "J101 XT30: 3S LiPo, 9.0-12.6 V, pad 1 = +.  F101 4 A fast, 300 A at 24 V breaking capacity.",
        "Q101 + Q105 / Q104 + Q106 HL3407A, two in parallel per side (D-011, D-104): Q101 / Q105 (drain to the battery)",
        "block a reversed pack; Q104 / Q106 switch the load.  ~23 mOhm per side at -6.3 V; 0.37 W per FET at the 4.2 A peak.",
        "SW_ON low (Q102 or the NFC power-on, box right): R102 pulls PP_G low, V_GS = -VBAT/2 (-4.5 V at 9.0 V,",
        "-6.8 V at 13.5 V); D101 keeps |V_GS| < 20 V.  SW_ON released: R101 holds the gates off; C102 limits the",
        "hot-plug V_GS step to -0.57 V (< |V_th| 1.0 V) (S1).",
        "Soft start (D-021): R103 + C101 Miller integrator, ~1.7 V/ms, inrush ~0.7 A for ~7 ms (S1); turn-off tau 105 ms.",
        "D102 SMBJ15A after the FETs: V_RWM 15 V > 13.5 V, V_C 24.4 V < 30 V (HL3407A) and 32 V (TPS62933).",
        "It must never sit before the FETs: a reversed pack would forward-bias it through the fuse."])

    sh.box(187.96, 20.32, 279.4, 129.54, "VBAT sense (ADC PC3)")
    r104 = R(sh, "R104", "100k", 205.74, 58.42, "VBAT", "VBAT_SENSE", purpose="VBAT divider top (ratio 0.2126)")
    r105 = R(sh, "R105", "27k", 205.74, 73.66, "VBAT_SENSE", "GND", purpose="VBAT divider bottom")
    c103 = C(sh, "C103", "100n_0603_50V_X7R", 218.44, 73.66, "VBAT_SENSE", "GND",
             purpose="ADC charge bucket (>> 20 x 5 pF)")
    sh.net(r104["1"], "VBAT")
    sh.rail("VBAT_SENSE", 66.04, [r104["2"], r105["1"], c103["1"]], label="right", ext=10.16)
    sh.rail("GND", 82.55, [r105["2"], c103["2"]], tap=(212.09, (0, 1)))
    sh.note(193.04, 99.06, [
        "VBAT_SENSE = VBAT x 27k / 127k = 0.2126 VBAT",
        "(12.6 V -> 2.68 V, 13.5 V -> 2.87 V < VDDA).",
        "Source 21.3 kOhm < 50 kOhm R_AIN max; C103 100 nF",
        ">> 20 x 5 pF C_ADC, tau 2.1 ms (DS11929 Table 73).",
        "+/-1.57 % ratio error with 1 % parts:",
        "calibrate per board against VREFINT."])

    power_button(sh)

    sh.box(15.24, 134.62, 182.88, 175.26, "Test points")
    test_points(sh, 25.4, 162.56, [("TP101", "VBAT"), ("TP102", "BAT_F"), ("TP103", "PP_G"), ("TP104", "VBAT_SENSE"),
                                   ("TP106", "SW_ON"), ("TP107", "PWR_HOLD"), ("TP108", "BTN_SENSE"),
                                   ("TP109", "NFC_ON_G"), ("TP105", "GND")], pitch=17.78)
    return sh


def power_button(sh):
    """SW101 turns the board on, PC11 (PWR_HOLD) keeps it on, an NFC session can turn it on (D-100)."""
    sh.box(187.96, 134.62, 406.4, 248.92, "Power button, MCU hold and NFC power-on (D-100)")
    btn = active(sh, "SW101", "KMR231NGLFS", "Switch:SW_Push", "Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2",
                 205.74, 154.94, purpose="power button: 32 V, 1-50 mA contacts (KMR2 silver: 1 mA minimum)",
                 **HAND_D103)
    btn.fpos = (-5.08, -10.16, "left")
    r110 = R(sh, "R110", "27k", 220.98, 158.75, "BTN_V", "BTN_SENSE", purpose="button sense top: 0.270 x VBAT")
    r111 = R(sh, "R111", "10k", 220.98, 170.18, "BTN_SENSE", "GND", purpose="button sense bottom")
    c104 = C(sh, "C104", "100n_0603_50V_X7R", 231.14, 170.18, "BTN_SENSE", "GND",
             purpose="debounce, tau 0.73 ms with 27k || 10k")
    r108 = R(sh, "R108", "5.1k", 246.38, 158.75, "BTN_V", "BTN_G",
             purpose="button gate divider top: VBAT / 2; with R110 / R111 >= 1.1 mA through the contacts at 9 V")
    r109 = R(sh, "R109", "5.1k", 246.38, 170.18, "BTN_G", "GND", purpose="button gate divider bottom")
    d104 = active(sh, "D104", "1N4148WS", "Diode:1N4148WS", "Diode_SMD:D_SOD-323", 261.62, 149.86, 180,
                  purpose="PWR_HOLD into the hold gate; blocks BTN_G (up to 6.3 V) from PC11")
    d105 = active(sh, "D105", "1N4148WS", "Diode:1N4148WS", "Diode_SMD:D_SOD-323", 261.62, 165.1, 180,
                  purpose="button into the hold gate; blocks PWR_HOLD")
    r107 = R(sh, "R107", "100k", 269.24, 175.26, "HOLD_G", "GND",
             purpose="hold gate pull-down: a reset or an unpowered MCU releases the board")
    q102 = active(sh, "Q102", "AO3400A", "Transistor_FET:AO3400A", "Package_TO_SOT_SMD:SOT-23", 281.94, 165.1,
                  purpose="hold switch: pulls SW_ON low (V_th 0.65-1.45 V, I_DSS <= 1 uA at 30 V)")
    r115 = R(sh, "R115", "0", 294.64, 158.75, "SW_ON", "GND", dnp=True,
             purpose="not fitted: fit for always on (SW_ON tied low, as a closed switch)")
    r114 = R(sh, "R114", "0", 307.34, 152.4, "SW_ON", "NFC_ON_A", rot=90,
             purpose="NFC power-on link: take it off if the tag's GPO can't do this from the field alone")
    d103 = active(sh, "D103", "1N4148WS", "Diode:1N4148WS", "Diode_SMD:D_SOD-323", 322.58, 152.4, 180,
                  purpose="NFC power-on: blocks NFC_GPO from SW_ON while the hold is on")
    q103 = active(sh, "Q103", "AO3400A", "Transistor_FET:AO3400A", "Package_TO_SOT_SMD:SOT-23", 330.2, 172.72,
                  purpose="cascode: GPO pulls its source low and SW_ON follows; keeps NFC_GPO <= 3.4 V")
    r112 = R(sh, "R112", "10M", 314.96, 166.37, "PP_S", "NFC_ON_G", purpose="cascode gate bias top: 0.320 x VBAT")
    r113 = R(sh, "R113", "4.7M", 314.96, 177.8, "NFC_ON_G", "GND", purpose="cascode gate bias bottom")

    sh.rail("PP_S", 154.94, [btn["1"]], label="left", ext=5.08)
    sh.rail("BTN_V", 154.94, [btn["2"], r110["1"], r108["1"]])
    sh.rail("BTN_SENSE", 165.1, [r110["2"], r111["1"], c104["1"]], label="left", ext=5.08)
    sh.rail("BTN_G", 165.1, [r108["2"], r109["1"], d105["2"]])
    sh.rail("GND", 177.8, [r111["2"], c104["2"], r109["2"]], tap=(238.76, (0, 1)))
    sh.rail("PWR_HOLD", 149.86, [d104["2"]], label="left", ext=5.08)
    sh.vrail("HOLD_G", 269.24, [d104["1"], d105["1"], q102["1"], r107["1"]])
    sh.net(r107["2"], "GND")
    sh.net(q102["2"], "GND")
    sh.rail("SW_ON", 147.32, [q102["3"], r115["1"], r114["1"]], label="left", ext=5.08)
    sh.net(r115["2"], "GND")
    sh.link(r114["2"], d103["2"], "NFC_ON_A")
    sh.path("NFC_ON_D", [d103["1"], (332.74, 152.4), q103["3"]])
    sh.rail("NFC_ON_G", 172.72, [r112["2"], r113["1"], q103["1"]])
    sh.net(r112["1"], "PP_S")
    sh.net(r113["2"], "GND")
    sh.rail("NFC_GPO", 182.88, [q103["2"]], label="right", ext=7.62)
    sh.note(193.04, 190.5, [
        "On: SW101 drives BTN_G = VBAT / 2 into Q102 (D105), SW_ON goes low and the four FETs turn on with the soft start.",
        "The MCU sets PWR_HOLD (PC11) first thing after reset; Q102 then holds SW_ON low (D104) once the button is let go.",
        "Off: the firmware drops PWR_HOLD (long press, low battery); R107 releases the gate, R101 turns the FETs off (tau 105 ms).",
        "A reset releases PWR_HOLD too: the 105 ms turn-off rides through a normal reset, not a long hold in reset.",
        "Button: BTN_SENSE = 0.270 x VBAT, 2.40-3.46 V over 9.0-12.6 V with 1 % parts (V_IH 2.31 V; < 3.6 V with VDD",
        "off up to 13.1 V: DS11929 Table 72); PC14, EXTI14.  The contacts carry 1.0-1.5 mA (KMR2 silver: >= 1 mA).",
        "NFC power-on: an RF session drives the M24SR64-Y's GPO low (Session open, DocID023790 s2.7.1); with +3V3 off",
        "the tag runs from the phone's field (Table 2).  Q103's source follows GPO, SW_ON follows through D103 and R114.",
        "R112 / R113 bias its gate at 0.320 x VBAT (2.9-4.0 V): NFC_GPO stays <= 3.43 V (GPO 6.5 V, PA2 3.6 V, VDD off).",
        "UNVERIFIED: the datasheet gives GPO's V_OL only with VCC 2.7-5.5 V.  If the tag can't pull GPO low from the",
        "field alone, or the board turns itself on, take R114 off: the button and the hold still work.",
        "R115 (not fitted): fit to tie SW_ON low, always on as a closed switch.  D820 / R811 on the UI sheet: GPO's",
        "pull-up through a diode so the dead +3V3 can't pull NFC_GPO low; fit R811 to restore ST's direct pull-up.",
        "Off-state drain <= 6.1 uA at 25 C (docs/design-calcs.md; HW-PWR-007 <= 10 uA).  Press >= 100 ms (S1: VBAT up in 28 ms)."])
