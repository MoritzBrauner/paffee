# Trägerboard ESP32 (paffee), Spezifikation Rev B

Stand 04.12.2026. Ersetzt den verworfenen, deutlich größeren Entwurf Rev A.

## Idee

Ein einfaches Board, auf das der ESP32 gesteckt wird. Es führt die Pins in handlichen Gruppen
nach außen, damit Motortreiber, Servos, Lichtschranken, Encoder und der Turm mit fertigen
Flachkabeln angesteckt werden können. Auf dem Board sitzen nur die Teile, die dafür nötig sind:
Buchsen, Stecker, ein paar Widerstände, der Regler für das Funkmodul und Kondensatoren.

**Nicht** auf dem Board: Motortreiber (Cytron MDD10A, eigenes Modul), Schrittmotortreiber und
BB-MOSFET (eigene Module im Turm bzw. in der Wanne), alle Hochstromleitungen.

## Grundregeln

- Nur bedrahtete Bauteile (THT), von Hand lötbar, 2 Lagen, FR4 1,6 mm, 1 oz.
- Peripherie über **JST-XH** (2,5 mm, stehend, B#B-XH-A). Servos über normale **Servo-Stiftleisten**
  (2,54 mm, 1×3), damit der Originalstecker passt.
- Pinbelegung exakt nach `include/pins.h` und `doku/08-esp32-pinbelegung.md`. Die Firmware ändert sich nicht.
- So klein wie sinnvoll, höchstens 100 × 100 mm (günstigste Preisstufe bei JLCPCB). Vier M3-Löcher.
- **USB des DevKit muss zugänglich bleiben:** USB-Ende an einer Platinenkante, bündig oder knapp
  darüber. Vor dem USB-Ende keine Stecker, im Umkreis von ~15 mm nur flache Bauteile (< 5 mm),
  damit Stecker und Kabel sowie die Tasten EN/BOOT erreichbar bleiben.
- **ESP-Antenne:** Antennenende an der gegenüberliegenden Kante, darunter und davor kein Kupfer
  (Sperrfläche). WLAN wird für Updates (OTA) genutzt.
- Unterseite durchgehende Massefläche. Aufgeräumtes Layout mit möglichst wenigen Durchkontaktierungen.

## ESP32-DevKit

- NodeMCU-ESP32, 38 Pins, **Reihenabstand 25,4 mm** (vom Nutzer gemessen), Raster 2,54 mm.
- Zwei Buchsenleisten 1×19 (komplett, alle 38 Positionen; ungenutzte Pins bleiben offen).
- Pinfolge (Antenne oben, USB unten, Draufsicht) laut doku/08:
  - linke Leiste: 3V3, EN, 36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, GND, 13, 9, 10, 11, 5V
  - rechte Leiste: GND, 23, 22, 1, 3, 21, GND, 19, 18, 5, 17, 16, 4, 0, 2, 15, 8, 7, 6
- Nicht anschließen: 1, 3 (USB-Seriell), 6–11 (Flash), EN.

## Versorgung

- **J1 PWR:** 2-polige Schraubklemme RM 5,08 (bis ~10 A): 1 = +6 V, 2 = GND. Kommt vom 6-V-UBEC.
- **+6 V direkt** an beide Servo-Stiftleisten. Puffer: Elko 1000 µF/16 V + 100 nF nahe J1.
- **ESP:** +6 V → Schottky-Diode D1 (1N5817) → 5V-Pin des DevKit. Dahinter Elko 470 µF/16 V +
  100 nF nahe am 5V-Pin. Die Diode schützt gegen Verpolung, und der Elko überbrückt kurze
  Einbrüche der 6-V-Schiene, wenn ein Servo blockiert. Der Regler des DevKit macht daraus 3,3 V.
- **3V3 für Sensoren und Turmtreiber-Logik:** vom 3V3-Pin des DevKit, 100 nF an den Steckern.
- **Funkmodul:** eigener Regler U3 LF33CV (TO-220, 3,3 V) aus +6 V. Eingang 10 µF, Ausgang 10 µF
  (Elko, der LF33 braucht ihn für Stabilität), am Modul 100 µF + 100 nF.

## Stecker (Pin 1 → n)

| Ref | Name | Typ | Belegung |
|---|---|---|---|
| J1 | PWR | Schraubklemme 2-pol. | 1 +6V · 2 GND |
| J2 | ENC_L | XH-4 | 1 +3V3 · 2 GND · 3 A (GPIO39) · 4 B (GPIO34) |
| J3 | LB_L | XH-3 | 1 +3V3 · 2 GND · 3 SIG (GPIO35) |
| J4 | ENC_R | XH-4 | 1 +3V3 · 2 GND · 3 A (GPIO25) · 4 B (GPIO26) |
| J5 | LB_R | XH-3 | 1 +3V3 · 2 GND · 3 SIG (GPIO27) |
| J6 | MDD10A | XH-5 | 1 GND · 2 PWM2 (GPIO12) · 3 DIR2 (GPIO14) · 4 PWM1 (GPIO33) · 5 DIR1 (GPIO32) — 1:1 zur Steuerleiste des MDD10A |
| J7 | TURM | XH-7 | 1 +3V3 · 2 GND · 3 EN (GPIO0) · 4 STEP (GPIO2) · 5 DIR (GPIO15) · 6 BB_GATE (GPIO22) · 7 BB_SW (GPIO23) |
| J8 | AKKU | XH-2 | 1 VBAT (Akku, nur Messung) · 2 GND |
| J9 | SERVO_SCHALT | Servo-Stiftleiste 1×3 | 1 GND · 2 +6V · 3 SIG (GPIO13) |
| J10 | SERVO_HOEHE | Servo-Stiftleiste 1×3 | 1 GND · 2 +6V · 3 SIG (GPIO21) |
| U2 | nRF24L01+PA+LNA | Buchse 2×4 | 1 GND · 2 VCC (3V3_RF) · 3 CE (GPIO16) · 4 CSN (GPIO5) · 5 SCK (GPIO18) · 6 MOSI (GPIO17) · 7 MISO (GPIO19) · 8 IRQ (GPIO4) |

Verwechslungsschutz: Gleich große XH-Buchsen gibt es nur paarweise mit identischer Belegung
(ENC links/rechts, LB links/rechts). TURM (7), MDD10A (5) und AKKU (2) sind einmalig, die Servos
haben ein anderes Steckersystem. Encoder und Lichtschranken laufen an **3,3 V**: Die ESP-Eingänge
vertragen keine 5 V.

nRF-Buchse: KiCads `PinSocket_2x04` ist gegenüber dem Modul gespiegelt nummeriert. Die Pad-Lage
muss der des Moduls entsprechen (wie `RF_Module:nRF24L01_Breakout`), sonst liegt GND auf VCC.
Das Modul liegt flach über dem Board, die SMA-Buchse ragt über eine Kante; die Antenne sitzt per
Koaxkabel abgesetzt. Abstand zur ESP-Antenne möglichst ≥ 40 mm.

## Widerstände und Kondensatoren (alle nötig)

Alle Widerstände 1/4 W, Metallschicht. Begründungen aus doku/08:

| Ref | Wert | Wo | Warum |
|---|---|---|---|
| R1 | 10 kΩ | GPIO12 → GND, ≤ 10 mm vom Pin | Strapping-Pin: muss beim Start low sein, sonst bootet der ESP nicht. Hält zugleich den rechten Motor aus |
| R2 | 10 kΩ | GPIO33 → GND | linker Motor aus, solange die Firmware noch nicht läuft |
| R3 | 10 kΩ | GPIO13 → GND | Schaltservo bekommt beim Start keine Störpulse |
| R4 | 10 kΩ | GPIO21 → GND | Höhenservo dito |
| R5 | 10 kΩ | GPIO22 → GND | BB-Gate low: die BB-Einheit schießt nie von allein |
| R6 | 10 kΩ | GPIO2 → GND | STEP low (auch zum Flashen nötig) |
| R7 | 4,7 kΩ | GPIO0 → 3V3 | EN des Turmtreibers high = Treiber aus; GPIO0 muss beim Start high sein. 4,7 statt 10 kΩ (doku/08), damit ein Pull-down auf dem Treibermodul den Pin nicht unter die Schaltschwelle zieht |
| R8 | 10 kΩ | GPIO5 → 3V3 | nRF CSN: Funkmodul beim Start abgewählt |
| R9 | 10 kΩ | GPIO16 → GND | nRF CE: Funkmodul beim Start im Standby |
| R10 | 10 kΩ | GPIO4 → 3V3 | nRF IRQ |
| R11–R13 | 10 kΩ | GPIO39, 34, 35 → 3V3 | diese Pins haben keine internen Pull-ups; legt den Pegel auch bei Kabelbruch fest |
| R14 | 47 kΩ 1 % | VBAT → GPIO36 | Spannungsteiler Akku: 12,6 V → 2,2 V |
| R15 | 10 kΩ 1 % | GPIO36 → GND | dito |
| C | 100 nF | GPIO36 → GND | glättet den Messwert |

GPIO25/26/27 und 23 nutzen die internen Pull-ups des ESP, dort ist nichts nötig.

## Aufdruck

An jedem Stecker Name, Pin-1-Markierung und Signal je Pin; „+6 V“ an J1, „Akku 3S, nur Messung“
an J8, Polarität aller Elkos und der Diode; Lage des DevKit mit Antenne und USB; nRF „3,3 V“;
Board „paffee Trägerboard ESP32 Rev B“ und Datum.

## Vor dem ersten Einschalten

- Mit dem Multimeter (Diodentest) prüfen, ob das DevKit eine Diode zwischen USB-5V und dem 5V-Pin
  hat. Erst dann USB und 6 V gleichzeitig anschließen.
- Platine ohne ESP und Modul an 6 V: 5V-Pin-Position ~5,6 V, nRF-Versorgung 3,3 V messen.
