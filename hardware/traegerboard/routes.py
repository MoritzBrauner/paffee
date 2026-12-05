# -*- coding: utf-8 -*-
"""
Leiterbahnen des Traegerboards als Wegpunkte (von Hand festgelegt, kein Autorouter).
Wird von make_pcb.py geladen: define(m) ruft m.route(netz, punkt, punkt, ..., w=breite, layer="F"/"B").
Punkte: (x, y) in mm (Platinenkoordinaten) oder "Ref.Pad". "V" = Durchkontaktierung (Lagenwechsel).

Lagen: F = Oberseite (Standard), B = Unterseite. Auf der Unterseite liegen nur:
  - GPIO32/GPIO33 (MDD10A DIR1/PWM1): direkt vom DevKit-Pad zu J6 (kreuzen die Leitungen zum Getriebe rechts)
  - 5 V von C4 zum Elko C3 (C3 sitzt zwischen den Leitungen zu J4 und J5)
  - nRF CSN, MOSI, IRQ und ein Stueck CE (die Pins der Buchse liegen gegenueber dem DevKit verdreht)
  - 3,3 V zum Turmstecker J7 (unter dem Signalkanal und durch die Luecke zwischen den DevKit-Pins IO3/IO21)
"""


def define(m):
    r = m.route
    yp = m.ypin
    XL, XR = m.XL, m.XR                      # 31.3 / 56.7
    RAIL = m.RAIL_X                          # 43.2
    B15, B2, B0 = m.BUS_X                    # 44.65 / 45.25 / 45.85
    G34, G45, G56 = 13.275, 15.69, 18.105    # Luecken R3/R4, R4/R5, R5/R6 der rechten Leiste
    G1617 = 46.295                           # Luecke R16/R17
    NA, NB = m.NA, m.NB                      # 62.0 / 64.54 (Spalten der nRF-Buchse)
    CH = (NA + NB) / 2.0                     # Kanal zwischen den Spalten
    nr = m.nrow

    # =====================================================================
    # Versorgung
    # =====================================================================
    # 3,3 V vom DevKit (L1) an der Ober- und linken Kante entlang zu den vier Sensorsteckern
    # (Oberseite, unter den Gehaeusen; oberhalb von H1 vorbei), Stiche zu Pin 1 und zu C10/C11
    r("+3V3", "U1.L1", (29.8, 5.3), (29.8, 0.8), (1.9, 0.8), (0.9, 1.8), (0.9, 40.9), "J5.1")
    r("+3V3", (0.9, 3.2), "J2.1")
    r("+3V3", (0.9, 13.65), "C10.1")
    r("+3V3", (0.9, 16.6), "J3.1")
    r("+3V3", (0.9, 27.5), "J4.1")
    r("+3V3", (0.9, 37.95), "C11.1")
    # 3,3-V-Schiene unter dem DevKit fuer die Pull-ups
    r("+3V3", "U1.L1", (RAIL, yp(1)), (RAIL, 38.66))
    for ref in ("R11", "R12", "R13"):
        r("+3V3", ref + ".2", (RAIL, m.PLACEMENT[ref][1]))
    # 3,3 V zum Turmstecker J7: Durchkontaktierung auf der Schiene, unten durch die Luecke IO3/IO21,
    # oben ueber C12 zu J7.1 (0,4 mm in der Luecke)
    r("+3V3", (RAIL, 19.38), "V", (53.9, 19.38), (55.175, G56), (58.3, G56), (58.995, 18.8), (66.5, 18.8), "V",
      w=0.4)
    r("+3V3", (66.5, 18.8), (69.2, 18.8), "C12.1", (81.0, 7.0), "J7.1")
    # 5 V: D1-Kathode an der Unterkante entlang (unter J9) zum 5V-Pin L19, dann zu C4 und (unten) zu C3
    r("+5V", "D1.1", (71.25, 54.35), (33.4, 54.35), (31.58, 52.52), "U1.L19")
    r("+5V", "U1.L19", (29.4, 52.52), (28.92, 53.0), "C4.1")
    r("+5V", "C4.1", (22.9, 53.0), (22.9, 40.6), "C3.1", layer="B")
    # +6 V: J1 -> C1 -> Schaltservo J9, Diode D1, Regler U3; rechts an der Kante hoch zum Hoehenservo J10
    r("+6V", "J1.1", (89.0, 50.0), "C1.1", (64.04, 50.0), "J9.2")
    r("+6V", (75.5, 50.0), (75.5, 46.0), (74.48, 44.98), "D1.2", w=0.8)
    r("+6V", (64.04, 50.0), (63.0, 50.0), (63.0, 43.5), "C5.1", "U3.1", w=0.8)
    r("+6V", "J1.1", (98.6, 45.0), (98.6, 13.54), "J10.2")
    r("+6V", "C2.1", (98.6, 35.2), w=0.8)
    # 3,3 V RF: LF33-Ausgang -> C6, C7, unter dem Modul hoch zu C8 und VCC (U2.2)
    r("+3V3_RF", "U3.3", (66.58, 23.5), (65.12, 22.04), "U2.2")
    r("+3V3_RF", (66.58, 26.5), "C8.1")
    r("+3V3_RF", "U3.3", (66.58, 42.58), "C6.1")
    r("+3V3_RF", "U3.3", (74.65, 39.5), "C7.1")

    # =====================================================================
    # Links: Akku (J8), Getriebe links (J2/J3), Getriebe rechts (J4/J5), MDD10A (J6)
    # =====================================================================
    r("IO36_AKKU", "U1.L3", "R15.1", "C9.1")
    r("IO36_AKKU", "U1.L3", "R14.2")
    r("VBAT", "R14.1", (20.6, 6.5), (21.2, 5.9), (26.1, 5.9), "J8.1")
    # Getriebe links: GPIO39/34 zu J2 (unter H1 vorbei), GPIO35 zu J3
    r("IO39_ENC_L_A", "U1.L4", "R11.1")
    r("IO39_ENC_L_A", "U1.L4", (18.5, yp(4)), (18.5, 8.7), (18.0, 8.2), "J2.3")
    r("IO34_ENC_L_B", "U1.L5", "R12.1")
    r("IO34_ENC_L_B", "U1.L5", (17.4, yp(5)), (17.4, 11.3), (16.8, 10.7), "J2.4")
    r("IO35_LB_L", "U1.L6", "R13.1")
    r("IO35_LB_L", "U1.L6", (29.2, 21.6), "J3.3")
    # Getriebe rechts: GPIO25/26 zu J4, GPIO27 zu J5 (45-Grad-Schraegen, parallel)
    r("IO25_ENC_R_A", "U1.L9", (25.92, 32.5), "J4.3")
    r("IO26_ENC_R_B", "U1.L10", (25.96, 35.0), "J4.4")
    r("IO27_LB_R", "U1.L11", (17.6, 45.9), "J5.3")
    # MDD10A: GPIO14/12 oben zu J6.3/J6.2; Pull-down R1 sitzt unter dem DevKit
    r("IO14_DIR_R", "U1.L12", (15.3, 50.74), "J6.3")
    r("IO12_PWM_R", "U1.L13", (17.8, 50.78), "J6.2")
    r("IO12_PWM_R", "U1.L13", "R1.1")
    # GPIO32/33 unten direkt vom DevKit-Pad zu J6.5/J6.4 (unter den Leitungen zum Getriebe rechts hindurch)
    r("IO32_DIR_L", "U1.L7", (10.3, 43.04), "J6.5", layer="B")
    r("IO33_PWM_L", "U1.L8", "R2.1")
    r("IO33_PWM_L", "U1.L8", (12.8, 43.08), "J6.4", layer="B")

    # =====================================================================
    # Unter dem DevKit: Pull-downs links, Schaltservo GPIO13
    # =====================================================================
    r("IO13_SERVO_SCHALT", "U1.L15", (31.9, yp(15)), "R3.1", (35.835, G1617), (59.7, G1617), (61.5, 48.095),
      "J9.3")

    # =====================================================================
    # Rechte Leiste: Turm (J7), Hoehenservo (J10), Pull-Widerstaende
    # =====================================================================
    r("IO23_BB_SW", "U1.R2", (63.66, yp(2)), (66.0, 7.0), "J7.7")
    r("IO22_BB_GATE", "U1.R3", "R5.1")
    r("IO22_BB_GATE", "U1.R3", (63.62, yp(3)), (68.5, 7.0), "J7.6")
    # GPIO15/2/0 laufen unter dem DevKit nach oben und durch die Luecken IO22/IO1, IO1/IO3, IO3/IO21
    r("IO15_TURM_DIR", "U1.R16", (B15, yp(16)), (B15, G34), (64.725, G34), (71.0, 7.0), "J7.5")
    r("IO2_TURM_STEP", "U1.R15", (54.55, yp(15)), "R6.1", (B2, 41.66), (B2, G45), (64.81, G45), (73.5, 7.0), "J7.4")
    r("IO0_TURM_EN", "U1.R14", (54.52, yp(14)), "R7.1", (B0, 38.66), (B0, G56), (64.895, G56), (76.0, 7.0), "J7.3")
    r("IO21_SERVO_HOEHE", "U1.R6", (63.6, yp(6)), (64.7, 20.6), "R4.1", (91.0, 20.6), (95.52, 16.08), "J10.3")
    r("IO5_NRF_CSN", "U1.R10", "R8.1")
    r("IO16_NRF_CE", "U1.R12", (55.93, yp(12)), "R9.1")
    r("IO4_NRF_IRQ", "U1.R13", (55.08, yp(13)), (53.46, 35.66), "R10.1")

    # =====================================================================
    # nRF24: MISO, SCK, CE (Rest) oben; CSN, MOSI, IRQ, CE (Anfang) unten
    # =====================================================================
    r("IO19_NRF_MISO", "U1.R8", (58.05, yp(8)), (58.05, 20.4), (CH, 20.4), (CH, nr(4) - 1.27), "U2.7")
    r("IO18_NRF_SCK", "U1.R9", (58.2, yp(9)), (59.2, yp(9) + 1.0), (61.0, yp(9) + 1.0), "U2.5")
    r("IO5_NRF_CSN", "U1.R10", (58.05, yp(10)), (58.05, 23.31), (CH, 23.31), "U2.4", layer="B")
    r("IO17_NRF_MOSI", "U1.R11", (58.65, yp(11)), (58.65, 25.85), (CH, 25.85), "U2.6", layer="B")
    r("IO4_NRF_IRQ", "U1.R13", (59.85, yp(13)), (59.85, 28.39), (CH, 28.39), "U2.8", layer="B")
    r("IO16_NRF_CE", "U1.R12", (59.25, yp(12)), (59.25, 27.6), (59.85, 27.0), (60.5, 27.0), "V", (60.5, 26.08),
      "U2.3", layer="B")
