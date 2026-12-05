# paffee Trägerboard ESP32 – Rev B

Ein einfaches Board für den RC-Panzer: Das ESP32-DevKit und das Funkmodul werden gesteckt, alle
Motortreiber, Servos, Sensoren und der Turm werden mit fertigen Kabeln angesteckt. Grundlage ist
[SPEZIFIKATION.md](SPEZIFIKATION.md), die Pinbelegung stammt aus `include/pins.h` und
`doku/08-esp32-pinbelegung.md`.

![Bestückungsplan](render/bestueckungsplan.png)

## Was ist drauf?

- **Platine 100 × 55,5 mm**, 2 Lagen, nur bedrahtete Bauteile, 4 Löcher M3.
- **U1 DevKit** (Antenne oben, USB unten an der Kante) in zwei Buchsenleisten 1×19.
- **U2 Funkmodul** nRF24L01+PA+LNA in einer Buchse 2×4, liegt flach über dem Board, SMA zeigt nach rechts.
- **U3 LF33CV**: eigener 3,3-V-Regler fürs Funkmodul (C5, C6, C7, C8).
- **J1 PWR**: Schraubklemme für +6 V vom UBEC. C1/C2 puffern. **D1** führt +6 V zum 5V-Pin des
  DevKit (C3/C4 am 5V-Pin).
- **Stecker** (JST XH): an der linken Kante von oben nach unten **Getriebe links** (J2 ENC_L, J3 LB_L)
  und **Getriebe rechts** (J4 ENC_R, J5 LB_R). Encoder und Lichtschranke eines Getriebes sitzen also
  direkt nebeneinander, alle vier gleich herum (Pin 1 oben); die Gruppen trennt im Druck eine Linie mit
  „GETRIEBE LINKS" / „GETRIEBE RECHTS". Oben links J8 AKKU, unten links J6 MDD10A, rechts oben J7 TURM.
  **Servos** an Stiftleisten: J9 Schaltservo (unten), J10 Höhenservo (rechts). Name und Signal
  jedes Pins stehen im Bestückungsdruck, Pin 1 ist das eckige Pad.
- **Löcher**: drei in den Ecken, das vierte (H1) sitzt oben rechts neben J2, weil die linke Kante
  ganz mit Steckern belegt ist.
- **R1–R15, C9**: Pull-ups/-downs und der Akkuteiler, fast alle unter dem DevKit (flach).
- Unterseite: fast durchgehende Massefläche, nur 3 Durchkontaktierungen.

Ansichten: [render/3d_oben.png](render/3d_oben.png), [render/3d_unten.png](render/3d_unten.png),
[render/bestueckungsplan.png](render/bestueckungsplan.png), Schaltplan
[traegerboard_schaltplan.pdf](traegerboard_schaltplan.pdf).

## In KiCad öffnen

KiCad 10 → *Datei → Projekt öffnen* → `traegerboard.kicad_pro`. Im Projektfenster:

- **Schaltplan-Editor**: Schaltplan ansehen (gleiche Labelnamen = verbunden).
- **Leiterplatten-Editor**: Platine ansehen. `Strg+H` schaltet den Hochkontrast-Modus (nur die aktive
  Lage hell) ein und aus, `Alt+3` öffnet die 3D-Ansicht. Mit der Taste `B` füllt man die Kupferflächen neu.

**Wichtig:** Alle KiCad-Dateien werden von Skripten erzeugt. Änderungen von Hand in KiCad werden beim
nächsten Lauf der Skripte **überschrieben**. Dauerhafte Änderungen gehören in `design.py`
(Bauteile/Netze), `make_pcb.py` (Platzierung), `routes.py` (Leiterbahnen) oder `silk.py` (Druck).

## Papiertest vor dem Bestellen

1. `fertigung/druckvorlage_1zu1.pdf` in **Originalgröße (100 %, „Tatsächliche Größe", keine
   Seitenanpassung)** auf A4 drucken.
2. Mit dem Lineal das **Kontrollmaß 50 mm** unter der Platine nachmessen. Stimmt es nicht, war die
   Druckskalierung falsch.
3. Echte Teile auflegen: Die kleinen Kreise und Rechtecke mit Nummer sind die Lötpads, die Beine
   gehören in ihre Mitte. Dazu Bauteilumrisse und Beschriftung. Kupferflächen sind bewusst nicht
   gedruckt, das spart Tinte.

Vor dem Bestellen messen und prüfen:

- **DevKit**: Reihenabstand 25,4 mm (Mitte zu Mitte). Angenommen sind 6,8 mm von Pin 1 bis zum
  Antennenende und 2,5 mm von Pin 19 bis zum USB-Ende der DevKit-Platine. Auf dem Papier muss die
  USB-Buchse ungefähr an der Unterkante liegen (bündig bis 1,5 mm darüber) und die Antenne an der
  Oberkante. Die Tasten EN/BOOT neben der USB-Buchse müssen frei bleiben.
- **Funkmodul**: Platine ca. 41 × 15,5 mm angenommen, Lage der 2×4-Stiftleiste wie beim kleinen
  nRF24L01-Modul. Modul mit den Pins auf die Buchse legen: **GND und VCC** (auf dem Modul beschriftet)
  müssen auf den Pads liegen, die im Druck mit dem Dreieck (GND) und daneben (VCC) markiert sind; die
  SMA-Buchse zeigt nach rechts über die Kante. Steht das Modul anders, nicht bestellen.
- **Elkos**: C1 Ø 10 mm (Raster 5), C3 Ø 8 mm (Raster 3,5), C7 Ø 6,3 mm (Raster 2,5), C5/C6 Ø 5 mm
  (Raster 2). Gekaufte Elkos auf die Kreise im Ausdruck stellen.
- Die übrigen Teile (Widerstände Raster 7,62/10,16/15,24 mm, Diode 7,62 mm, Stecker) auflegen.

## Bestellen (JLCPCB)

`fertigung/traegerboard_gerber.zip` hochladen. Einstellungen: **2 Lagen, 1,6 mm, HASL (mit Blei),
1 oz Kupfer, keine Bestückung** (kein „PCB Assembly"), Farbe nach Wunsch. Die Platine ist kleiner als
100 × 100 mm (günstigste Preisstufe). Die Bauteile laut `fertigung/stueckliste.csv` (Spalte
„Bestellhinweis") selbst besorgen. Eine fertige Reichelt-Liste mit Artikelnummern und Preisen (Stand
05.12.2026) steht in `fertigung/reichelt_bestellung.csv`; Artikelnummer und Menge lassen sich bei
Reichelt in die „Direktbestellung“ eintippen. Diese Datei wird nicht automatisch erzeugt.

## Löten

Reihenfolge von flach nach hoch, jeweils von der Oberseite stecken, unten löten:

1. Widerstände (R1–R15; R14/R15 sind 1 %), die meisten liegen unter dem DevKit.
2. Diode **D1**: Ring (Kathode) zum eckigen Pad / zum Ring im Druck.
3. Keramik-Kondensatoren 100 nF (C2, C4, C8, C9, C10, C11, C12) – ohne Polung.
4. Buchsenleisten für DevKit (2 × 1×19) und Funkmodul (2×4): gerade ausrichten, zuerst nur je einen Pin
   löten, prüfen, dann den Rest. Tipp: DevKit/Modul zum Ausrichten einstecken, aber nicht mit
   angelöteten Teilen heiß werden lassen.
5. Stiftleisten J9/J10, XH-Stecker J2–J8 (Pin 1 = eckiges Pad, Dreieck im Druck).
6. Elkos C1, C3, C5, C6, C7: **langes Bein = Plus** = eckiges Pad, Plus-Zeichen im Druck; die
   bedruckte Hälfte des Kreises ist Minus.
7. Regler **U3 LF33CV**: Metalllasche zum Funkmodul (oben), Pin 1 (IN) links.
8. Schraubklemme J1: Drahteinführung zeigt zur rechten Kante.

## Erstes Einschalten

1. Mit dem Multimeter (Diodentest) prüfen, ob das DevKit eine **Diode zwischen USB-5V und dem 5V-Pin**
   hat. Erst wenn ja, dürfen USB und 6 V gleichzeitig angeschlossen sein.
2. Board **ohne DevKit und ohne Funkmodul** an 6 V (J1, Polarität beachten) anschließen:
   - am 5V-Pin des DevKit-Steckplatzes (Druck „5V", unten links) ca. **5,6 V**,
   - am VCC-Pad der nRF-Buchse (neben dem Dreieck) **3,3 V**,
   - an der 3,3-V-Leiste (Druck „3V3", oben links) noch **0 V** (kommt erst vom DevKit).
3. Dann DevKit stecken, wieder einschalten: am „3V3"-Pin 3,3 V. Danach Funkmodul stecken (nur stromlos).
4. Vor dem Verdrahten die Hinweise in `doku/08` beachten (MDD10A-Eingang an PWM2 messen, Pull-ups der
   Sensoren).

## Neu erzeugen

Alles in einem Schritt (dauert ca. 3 Minuten):

```
"C:/Users/braun/AppData/Local/Programs/KiCad/10.0/bin/python.exe" alles_erzeugen.py
```

Einzelschritte: `make_footprints.py` (eigene Footprints), `make_sch.py` + `check_sch.py` (Schaltplan,
ERC, Netzliste, PDF), `make_pcb.py` (Platine), `check_design.py` (Vergleich mit pins.h, doku/08 und
Spezifikation, Pinbelegungen), `make_fertigung.py` (DRC-Bericht, Gerber, Stückliste, Druckvorlage, Bilder).
Gleiche Eingaben ergeben gleiche Dateien.

| Datei / Ordner | Inhalt |
|---|---|
| `design.py` | Bauteile, Netze, Steckerbelegung (einzige Datenquelle) |
| `routes.py`, `silk.py` | Leiterbahnen (Wegpunkte, von Hand gelegt) und Bestückungsdruck |
| `traegerboard.pretty/`, `traegerboard.kicad_sym` | eigene Footprints (DevKit, nRF-Buchse, Stecker) und DevKit-Symbol |
| `fertigung/` | Gerber-ZIP, Bohrdaten, Stückliste, Positionen, DRC-Bericht, Druckvorlage 1:1 |
| `render/` | 3D-Ansichten und Bestückungsplan |
