# -*- coding: utf-8 -*-
"""
paffee Traegerboard ESP32 Rev B - Bauteile und Netze (einzige Datenquelle).

Reines Python ohne KiCad-Importe. Alle anderen Skripte lesen nur dieses Modul.

Quellen:
  SPEZIFIKATION.md (Rev B, 04.12.2026)          -> Bauteile, Stecker, Widerstaende
  include/pins.h                                -> GPIO-Nummern (check_design.py parst die Datei)
  doku/08-esp32-pinbelegung.md, Kopfleisten-Tabelle -> Lage der GPIOs auf dem DevKit (wird geparst)

Inhalt:
  PARTS        Liste von dicts {ref, value, footprint, symbol, description, order}
  NETS         dict Netzname -> Liste (ref, pad)
  NC           bewusst unbeschaltete Pads (DevKit-Pins 1, 3, 6-11, EN)
  NETCLASSES   Bahnbreiten je Netzklasse
  GPIO_MAP     GPIO -> (pins.h-Name, DevKit-Pad, Ziel (ref, pad), Funktion)
  CONNECTORS   Steckerbelegung laut Spezifikation, unabhaengig von NETS getippt (Gegenprobe)
  PIN_FUNCTIONS Datenblatt-Pinbelegung gepolter Bauteile (Gegenprobe)
  EXPECTED_PULLS Pull-ups/-downs laut Spezifikation (Gegenprobe)

Pad-Namen des DevKit-Sockels (traegerboard:ESP32_DevKit_38pin_25.4mm):
  L1..L19 = linke Leiste laut doku/08, R1..R19 = rechte Leiste, Position 1 am Antennenende.
  Auf der Platine liegt das DevKit wie in doku/08: Antenne oben (Nordkante), USB unten (Suedkante),
  linke Leiste links (Westen), rechte Leiste rechts (Osten).
nRF-Buchse (traegerboard:nRF24L01_PA_LNA_Buchse_2x04): Pads 1..8 = Modulpins GND, VCC, CE, CSN, SCK, MOSI,
  MISO, IRQ, Lage wie RF_Module:nRF24L01_Breakout (Pad 2 rechts neben Pad 1, Modul nach rechts).
"""

TITLE = "paffee Traegerboard ESP32"
REV = "B"
DATE = "2026-12-04"

# ---------------------------------------------------------------------------
# ESP32-DevKit: Leisten laut doku/08 (Ansicht oben, Antenne oben), Position 1 = Antennenende
# ---------------------------------------------------------------------------
DEVKIT_LEFT = ["3V3", "EN", "36", "39", "34", "35", "32", "33", "25", "26",
               "27", "14", "12", "GND", "13", "9", "10", "11", "5V"]
DEVKIT_RIGHT = ["GND", "23", "22", "1", "3", "21", "GND", "19", "18", "5",
                "17", "16", "4", "0", "2", "15", "8", "7", "6"]
DEVKIT_ROW_SPACING_MM = 25.4    # vom Nutzer gemessen (Spezifikation)
DEVKIT_PITCH_MM = 2.54

# nRF24L01+PA+LNA: Modulpins 1..8
NRF_PINS = ["GND", "VCC", "CE", "CSN", "SCK", "MOSI", "MISO", "IRQ"]

# ---------------------------------------------------------------------------
# Footprints
# ---------------------------------------------------------------------------
FP_DEVKIT = "traegerboard:ESP32_DevKit_38pin_25.4mm"
FP_NRF = "traegerboard:nRF24L01_PA_LNA_Buchse_2x04"
FP_R10 = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_R7 = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
FP_R15 = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P15.24mm_Horizontal"
FP_C100N = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
FP_CP5 = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"        # 10 uF / 16 V (5 x 11)
FP_CP6 = "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm"        # 100 uF / 16 V (6,3 x 11)
FP_CP8 = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"        # 470 uF / 16 V (8 x 11,5)
FP_CP10 = "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm"      # 1000 uF / 16 V (10 x 16..20)
FP_DO41 = "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal"
FP_TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
FP_TB2 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
FP_HDR3 = "traegerboard:PinHeader_1x03_P2.54mm_Vertical"
FP_HOLE = "MountingHole:MountingHole_3.2mm_M3"


def FP_XH(n):
    # Kopie der KiCad-Footprints mit Pads 1,75 x 2,0 mm (Restring >= 0,4 mm), siehe make_footprints.py
    return "traegerboard:JST_XH_B%dB-XH-A_1x%02d_P2.50mm_Vertical" % (n, n)


def SYM_CONN(n):
    return "Connector_Generic:Conn_01x%02d" % n


# ---------------------------------------------------------------------------
# PARTS: description = deutsche Beschreibung (Stueckliste), order = Bestellhinweis
# ---------------------------------------------------------------------------
PARTS = []


def _p(ref, value, footprint, symbol, description, order):
    PARTS.append({"ref": ref, "value": value, "footprint": footprint, "symbol": symbol,
                  "description": description, "order": order})


_p("U1", "ESP32-DevKit 38 Pin", FP_DEVKIT, "traegerboard:ESP32_DevKit_38pin",
   "Steckplatz NodeMCU-ESP32 (DevKitC, 38 Pin, Reihenabstand 25,4 mm): 2 Buchsenleisten 1x19",
   "2x Buchsenleiste 1x19, RM 2,54, gerade (oder 1x40 auf 19 kuerzen); DevKit selbst ist vorhanden")
_p("U2", "nRF24L01+PA+LNA", FP_NRF, "RF:NRF24L01_Breakout",
   "Steckplatz Funkmodul nRF24L01+PA+LNA (SMA): Buchsenleiste 2x4",
   "1x Buchsenleiste 2x4, RM 2,54, gerade; Modul vorhanden")
_p("U3", "LF33CV", FP_TO220, "Regulator_Linear:LF33_TO220",
   "Spannungsregler 3,3 V / 500 mA fuer das Funkmodul (TO-220: 1 IN, 2 GND, 3 OUT)",
   "ST LF33CV (z. B. Reichelt LF 33 CV)")
_p("D1", "1N5817", FP_DO41, "Diode:1N5817",
   "Schottky-Diode 1 A / 20 V: +6 V -> 5V-Pin des DevKit, Verpolschutz (Ring = Kathode)",
   "1N5817 (DO-41)")

_p("J1", "PWR", FP_TB2, "Connector:Screw_Terminal_01x02",
   "Schraubklemme 2-pol. RM 5,08: 1 = +6 V vom UBEC, 2 = GND",
   "Phoenix MKDS 1,5/2-5,08 oder kompatibel (z. B. AKL 101-02), mind. 10 A")
_p("J2", "ENC_L", FP_XH(4), SYM_CONN(4), "Stecker Encoder links, JST XH 4-pol.",
   "JST B4B-XH-A (stehend)")
_p("J3", "LB_L", FP_XH(3), SYM_CONN(3), "Stecker Lichtschranke links, JST XH 3-pol.",
   "JST B3B-XH-A (stehend)")
_p("J4", "ENC_R", FP_XH(4), SYM_CONN(4), "Stecker Encoder rechts, JST XH 4-pol.",
   "JST B4B-XH-A (stehend)")
_p("J5", "LB_R", FP_XH(3), SYM_CONN(3), "Stecker Lichtschranke rechts, JST XH 3-pol.",
   "JST B3B-XH-A (stehend)")
_p("J6", "MDD10A", FP_XH(5), SYM_CONN(5), "Stecker Motortreiber Cytron MDD10A, JST XH 5-pol., 1:1 zur MDD-Leiste",
   "JST B5B-XH-A (stehend)")
_p("J7", "TURM", FP_XH(7), SYM_CONN(7), "Stecker Turm (Schrittmotortreiber + BB-Einheit), JST XH 7-pol.",
   "JST B7B-XH-A (stehend)")
_p("J8", "AKKU", FP_XH(2), SYM_CONN(2), "Stecker Akkuspannung (nur Messung, 3S), JST XH 2-pol.",
   "JST B2B-XH-A (stehend)")
_p("J9", "SERVO_SCHALT", FP_HDR3, SYM_CONN(3), "Stiftleiste Schaltservo 1x3: GND, +6 V, Signal",
   "Stiftleiste 1x3, RM 2,54, gerade (von 1x40 abbrechen)")
_p("J10", "SERVO_HOEHE", FP_HDR3, SYM_CONN(3), "Stiftleiste Hoehenservo 1x3: GND, +6 V, Signal",
   "Stiftleiste 1x3, RM 2,54, gerade (von 1x40 abbrechen)")

# --- Widerstaende (Spezifikation, Tabelle "Widerstaende und Kondensatoren") ---
_R = [
    ("R1", "10k", FP_R7, "Pull-down GPIO12 (Strapping-Pin, Motor rechts aus)"),
    ("R2", "10k", FP_R7, "Pull-down GPIO33 (Motor links aus)"),
    ("R3", "10k", FP_R7, "Pull-down GPIO13 (Schaltservo ruhig beim Start)"),
    ("R4", "10k", FP_R7, "Pull-down GPIO21 (Hoehenservo ruhig beim Start)"),
    ("R5", "10k", FP_R7, "Pull-down GPIO22 (BB-Gate low)"),
    ("R6", "10k", FP_R15, "Pull-down GPIO2 (STEP low, auch zum Flashen)"),
    ("R7", "4.7k", FP_R10, "Pull-up GPIO0 nach 3,3 V (Turmtreiber aus, GPIO0 beim Start high)"),
    ("R8", "10k", FP_R10, "Pull-up GPIO5 nach 3,3 V (nRF CSN abgewaehlt)"),
    ("R9", "10k", FP_R15, "Pull-down GPIO16 (nRF CE Standby)"),
    ("R10", "10k", FP_R10, "Pull-up GPIO4 nach 3,3 V (nRF IRQ)"),
    ("R11", "10k", FP_R7, "Pull-up GPIO39 nach 3,3 V (Encoder links A)"),
    ("R12", "10k", FP_R7, "Pull-up GPIO34 nach 3,3 V (Encoder links B)"),
    ("R13", "10k", FP_R7, "Pull-up GPIO35 nach 3,3 V (Lichtschranke links)"),
    ("R14", "47k 1%", FP_R7, "Spannungsteiler Akku oben (VBAT -> GPIO36)"),
    ("R15", "10k 1%", FP_R7, "Spannungsteiler Akku unten (GPIO36 -> GND)"),
]
for _ref, _val, _fp, _desc in _R:
    _tol = "1 %" if "1%" in _val else "1 % oder 5 %"
    _p(_ref, _val, _fp, "Device:R", "Widerstand " + _val.replace(" 1%", "") + ", " + _desc,
       "Metallschicht 1/4 W (0207), %s" % _tol)

# --- Kondensatoren ---
_C = [
    ("C1", "1000uF/16V", FP_CP10, "Device:C_Polarized", "Elko Puffer +6 V an J1 (Servos)",
     "Elko 1000 uF / 16 V radial, D 10 mm, RM 5 (low-ESR), Hoehe egal"),
    ("C2", "100nF", FP_C100N, "Device:C", "Keramik +6 V an J1", "Keramik 100 nF / 50 V, RM 5"),
    ("C3", "470uF/16V", FP_CP8, "Device:C_Polarized", "Elko 5V-Pin DevKit (ueberbrueckt 6-V-Einbrueche)",
     "Elko 470 uF / 16 V radial, D 8 mm, RM 3,5"),
    ("C4", "100nF", FP_C100N, "Device:C", "Keramik 5V-Pin DevKit", "Keramik 100 nF / 50 V, RM 5"),
    ("C5", "10uF/16V", FP_CP5, "Device:C_Polarized", "Elko Eingang LF33", "Elko 10 uF / 16 V radial, D 5 mm, RM 2"),
    ("C6", "10uF/16V", FP_CP5, "Device:C_Polarized", "Elko Ausgang LF33 (noetig fuer Stabilitaet)",
     "Elko 10 uF / 16 V radial, D 5 mm, RM 2 (Elko, keine Keramik!)"),
    ("C7", "100uF/16V", FP_CP6, "Device:C_Polarized", "Elko am Funkmodul (3,3 V RF)",
     "Elko 100 uF / 16 V radial, D 6,3 mm, RM 2,5"),
    ("C8", "100nF", FP_C100N, "Device:C", "Keramik am Funkmodul (3,3 V RF)", "Keramik 100 nF / 50 V, RM 5"),
    ("C9", "100nF", FP_C100N, "Device:C", "Keramik GPIO36 -> GND, glaettet die Akkumessung",
     "Keramik 100 nF / 50 V, RM 5"),
    ("C10", "100nF", FP_C100N, "Device:C", "Keramik 3,3 V an J2/J3 (Getriebe links)", "Keramik 100 nF / 50 V, RM 5"),
    ("C11", "100nF", FP_C100N, "Device:C", "Keramik 3,3 V an J4/J5 (Getriebe rechts)", "Keramik 100 nF / 50 V, RM 5"),
    ("C12", "100nF", FP_C100N, "Device:C", "Keramik 3,3 V an J7 (Turm)", "Keramik 100 nF / 50 V, RM 5"),
]
for _ref, _val, _fp, _sym, _desc, _ord in _C:
    _p(_ref, _val, _fp, _sym, _desc, _ord)

for _i in range(1, 5):
    _p("H%d" % _i, "M3", FP_HOLE, "Mechanical:MountingHole",
       "Befestigungsloch M3 (3,2 mm, ohne Kupfer)", "M3-Schraube + Abstandshalter >= 10 mm (nicht bestellen bei JLC)")

PARTS_BY_REF = {p["ref"]: p for p in PARTS}

# ---------------------------------------------------------------------------
# NETS
# ---------------------------------------------------------------------------
NETS = {}


def _c(net, *pins):
    lst = NETS.setdefault(net, [])
    for p in pins:
        ref, pad = p.split(".", 1)
        lst.append((ref, pad))


# Versorgung
_c("GND",
   "J1.2", "J2.2", "J3.2", "J4.2", "J5.2", "J6.1", "J7.2", "J8.2", "J9.1", "J10.1",
   "U1.L14", "U1.R1", "U1.R7", "U2.1", "U3.2",
   "R1.2", "R2.2", "R3.2", "R4.2", "R5.2", "R6.2", "R9.2", "R15.2",
   "C1.2", "C2.2", "C3.2", "C4.2", "C5.2", "C6.2", "C7.2", "C8.2", "C9.2", "C10.2", "C11.2", "C12.2")
_c("+6V", "J1.1", "C1.1", "C2.1", "J9.2", "J10.2", "D1.2", "U3.1", "C5.1")
_c("+5V", "D1.1", "U1.L19", "C3.1", "C4.1")
_c("+3V3", "U1.L1", "J2.1", "J3.1", "J4.1", "J5.1", "J7.1",
   "R7.2", "R8.2", "R10.2", "R11.2", "R12.2", "R13.2", "C10.1", "C11.1", "C12.1")
_c("+3V3_RF", "U3.3", "C6.1", "C7.1", "C8.1", "U2.2")
_c("VBAT", "J8.1", "R14.1")

# Akku
_c("IO36_AKKU", "U1.L3", "R14.2", "R15.1", "C9.1")
# Getriebe links
_c("IO39_ENC_L_A", "U1.L4", "J2.3", "R11.1")
_c("IO34_ENC_L_B", "U1.L5", "J2.4", "R12.1")
_c("IO35_LB_L", "U1.L6", "J3.3", "R13.1")
_c("IO32_DIR_L", "U1.L7", "J6.5")
_c("IO33_PWM_L", "U1.L8", "J6.4", "R2.1")
# Getriebe rechts
_c("IO25_ENC_R_A", "U1.L9", "J4.3")
_c("IO26_ENC_R_B", "U1.L10", "J4.4")
_c("IO27_LB_R", "U1.L11", "J5.3")
_c("IO14_DIR_R", "U1.L12", "J6.3")
_c("IO12_PWM_R", "U1.L13", "J6.2", "R1.1")
# Servos
_c("IO13_SERVO_SCHALT", "U1.L15", "J9.3", "R3.1")
_c("IO21_SERVO_HOEHE", "U1.R6", "J10.3", "R4.1")
# Turm
_c("IO23_BB_SW", "U1.R2", "J7.7")
_c("IO22_BB_GATE", "U1.R3", "J7.6", "R5.1")
_c("IO0_TURM_EN", "U1.R14", "J7.3", "R7.1")
_c("IO2_TURM_STEP", "U1.R15", "J7.4", "R6.1")
_c("IO15_TURM_DIR", "U1.R16", "J7.5")
# Funk nRF24
_c("IO19_NRF_MISO", "U1.R8", "U2.7")
_c("IO18_NRF_SCK", "U1.R9", "U2.5")
_c("IO5_NRF_CSN", "U1.R10", "U2.4", "R8.1")
_c("IO17_NRF_MOSI", "U1.R11", "U2.6")
_c("IO16_NRF_CE", "U1.R12", "U2.3", "R9.1")
_c("IO4_NRF_IRQ", "U1.R13", "U2.8", "R10.1")

# Bewusst unbeschaltet (Spezifikation: 1, 3 USB-Seriell; 6-11 Flash; EN)
NC = [("U1", "L2"), ("U1", "L16"), ("U1", "L17"), ("U1", "L18"),
      ("U1", "R4"), ("U1", "R5"), ("U1", "R17"), ("U1", "R18"), ("U1", "R19")]

# Netze mit PWR_FLAG im Schaltplan (power_in-Pins ohne treibenden power_out)
ERC_PWR_FLAG_NETS = ["GND", "+6V", "+5V"]

# ---------------------------------------------------------------------------
# Netzklassen (Bahnbreite mm). Abstaende: 0,25 mm (JLCPCB kann 0,13)
# ---------------------------------------------------------------------------
NETCLASSES = {
    "Servo_6V": {"width": 1.5, "clearance": 0.3, "nets": ["+6V"], "note": "+6 V vom UBEC zu Servos, Diode, Regler"},
    "5V": {"width": 0.8, "clearance": 0.25, "nets": ["+5V"], "note": "5 V hinter D1 zum 5V-Pin"},
    "3V3": {"width": 0.5, "clearance": 0.25, "nets": ["+3V3", "+3V3_RF"], "note": "3,3 V (DevKit) und 3,3 V RF (LF33)"},
    "GND": {"width": 0.5, "clearance": 0.3, "nets": ["GND"], "note": "Masseflaechen oben und unten"},
}
_assigned = set(n for c in NETCLASSES.values() for n in c["nets"])
NETCLASSES["Signal"] = {"width": 0.3, "clearance": 0.25,
                        "nets": sorted(n for n in NETS if n not in _assigned),
                        "note": "GPIO-Signale, SPI, VBAT-Messleitung"}

BOARD_RULES = {"layers": 2, "thickness_mm": 1.6, "copper_oz": 1, "min_annular_ring_mm": 0.4,
               "copper_to_edge_mm": 0.5, "silk_text_min_mm": 1.0}

# ---------------------------------------------------------------------------
# GPIO_MAP: GPIO -> (pins.h-Name, DevKit-Pad, Ziel (ref, pad), Funktion laut Spezifikation)
# ---------------------------------------------------------------------------
GPIO_MAP = {
    36: ("PIN_BATTERY_VOLTAGE", "L3", ("R14", "2"), "Akkuteiler 47k/10k von J8.1 VBAT"),
    39: ("PIN_HALLSENSOR_1_LEFT", "L4", ("J2", "3"), "ENC_L A"),
    34: ("PIN_HALLSENSOR_2_LEFT", "L5", ("J2", "4"), "ENC_L B"),
    35: ("PIN_PHOTOSENSOR_LEFT", "L6", ("J3", "3"), "LB_L SIG"),
    32: ("PIN_MOTOR_DIRECTION_LEFT", "L7", ("J6", "5"), "MDD10A DIR1"),
    33: ("PIN_MOTOR_PWM_LEFT", "L8", ("J6", "4"), "MDD10A PWM1"),
    25: ("PIN_HALLSENSOR_1_RIGHT", "L9", ("J4", "3"), "ENC_R A"),
    26: ("PIN_HALLSENSOR_2_RIGHT", "L10", ("J4", "4"), "ENC_R B"),
    27: ("PIN_PHOTOSENSOR_RIGHT", "L11", ("J5", "3"), "LB_R SIG"),
    14: ("PIN_MOTOR_DIRECTION_RIGHT", "L12", ("J6", "3"), "MDD10A DIR2"),
    12: ("PIN_MOTOR_PWM_RIGHT", "L13", ("J6", "2"), "MDD10A PWM2"),
    13: ("PIN_SHIFT_SERVO", "L15", ("J9", "3"), "SERVO_SCHALT SIG"),
    23: ("PIN_BB_SWITCH", "R2", ("J7", "7"), "TURM BB_SW"),
    22: ("PIN_BB_GATE", "R3", ("J7", "6"), "TURM BB_GATE"),
    21: ("PIN_ELEVATION_SERVO", "R6", ("J10", "3"), "SERVO_HOEHE SIG"),
    19: ("PIN_NRF_MISO", "R8", ("U2", "7"), "nRF MISO"),
    18: ("PIN_NRF_SCK", "R9", ("U2", "5"), "nRF SCK"),
    5: ("PIN_NRF_CSN", "R10", ("U2", "4"), "nRF CSN"),
    17: ("PIN_NRF_MOSI", "R11", ("U2", "6"), "nRF MOSI"),
    16: ("PIN_NRF_CE", "R12", ("U2", "3"), "nRF CE"),
    4: ("PIN_NRF_IRQ", "R13", ("U2", "8"), "nRF IRQ"),
    0: ("PIN_TURRET_ENN", "R14", ("J7", "3"), "TURM EN"),
    2: ("PIN_TURRET_STEP", "R15", ("J7", "4"), "TURM STEP"),
    15: ("PIN_TURRET_DIRECTION", "R16", ("J7", "5"), "TURM DIR"),
}

# ---------------------------------------------------------------------------
# CONNECTORS: Belegung laut Spezifikation (Tabelle "Stecker"), unabhaengig getippt.
# Werte: Netz bzw. GPIO-Nummer (int) -> wird ueber GPIO_MAP/DevKit aufgeloest
# ---------------------------------------------------------------------------
CONNECTORS = {
    "J1": {1: "+6V", 2: "GND"},
    "J2": {1: "+3V3", 2: "GND", 3: 39, 4: 34},
    "J3": {1: "+3V3", 2: "GND", 3: 35},
    "J4": {1: "+3V3", 2: "GND", 3: 25, 4: 26},
    "J5": {1: "+3V3", 2: "GND", 3: 27},
    "J6": {1: "GND", 2: 12, 3: 14, 4: 33, 5: 32},
    "J7": {1: "+3V3", 2: "GND", 3: 0, 4: 2, 5: 15, 6: 22, 7: 23},
    "J8": {1: "VBAT", 2: "GND"},
    "J9": {1: "GND", 2: "+6V", 3: 13},
    "J10": {1: "GND", 2: "+6V", 3: 21},
    "U2": {1: "GND", 2: "+3V3_RF", 3: 16, 4: 5, 5: 18, 6: 17, 7: 19, 8: 4},
}

# PIN_FUNCTIONS: (ref, pad, Funktion, erwartetes Netz, Quelle)
PIN_FUNCTIONS = [
    ("U3", "1", "IN", "+6V", "ST LF33CV Datenblatt, TO-220: Pin 1 = Input"),
    ("U3", "2", "GND", "GND", "ST LF33CV: Pin 2 = GND (Lasche)"),
    ("U3", "3", "OUT", "+3V3_RF", "ST LF33CV: Pin 3 = Output"),
    ("D1", "1", "Kathode", "+5V", "KiCad D_DO-41: Pad 1 = Kathode (Ring)"),
    ("D1", "2", "Anode", "+6V", "KiCad D_DO-41: Pad 2 = Anode"),
    ("C1", "1", "+", "+6V", "KiCad CP_Radial: Pad 1 = Plus"),
    ("C3", "1", "+", "+5V", "KiCad CP_Radial: Pad 1 = Plus"),
    ("C5", "1", "+", "+6V", "KiCad CP_Radial: Pad 1 = Plus"),
    ("C6", "1", "+", "+3V3_RF", "KiCad CP_Radial: Pad 1 = Plus"),
    ("C7", "1", "+", "+3V3_RF", "KiCad CP_Radial: Pad 1 = Plus"),
]

# EXPECTED_PULLS: (Netz, Widerstand, Wert, Gegennetz) laut Spezifikation
EXPECTED_PULLS = [
    ("IO12_PWM_R", "R1", "10k", "GND"),
    ("IO33_PWM_L", "R2", "10k", "GND"),
    ("IO13_SERVO_SCHALT", "R3", "10k", "GND"),
    ("IO21_SERVO_HOEHE", "R4", "10k", "GND"),
    ("IO22_BB_GATE", "R5", "10k", "GND"),
    ("IO2_TURM_STEP", "R6", "10k", "GND"),
    ("IO0_TURM_EN", "R7", "4.7k", "+3V3"),
    ("IO5_NRF_CSN", "R8", "10k", "+3V3"),
    ("IO16_NRF_CE", "R9", "10k", "GND"),
    ("IO4_NRF_IRQ", "R10", "10k", "+3V3"),
    ("IO39_ENC_L_A", "R11", "10k", "+3V3"),
    ("IO34_ENC_L_B", "R12", "10k", "+3V3"),
    ("IO35_LB_L", "R13", "10k", "+3V3"),
    ("VBAT", "R14", "47k 1%", "IO36_AKKU"),
    ("IO36_AKKU", "R15", "10k 1%", "GND"),
]


def pad_net_map():
    """(ref, pad) -> Netz. Bricht bei Doppelbelegung ab."""
    m = {}
    for net, pins in NETS.items():
        for rp in pins:
            if rp in m:
                raise ValueError("Pad %s.%s in zwei Netzen: %s und %s" % (rp[0], rp[1], m[rp], net))
            m[rp] = net
    return m
