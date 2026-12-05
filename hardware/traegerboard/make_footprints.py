# -*- coding: utf-8 -*-
"""
Erzeugt die eigenen Footprints (traegerboard.pretty/), das DevKit-Symbol (traegerboard.kicad_sym)
und die Bibliothekstabellen des Projekts. Deterministisch (keine UUIDs, keine Zeitstempel).

    python make_footprints.py

Footprints:
  ESP32_DevKit_38pin_25.4mm        Steckplatz NodeMCU-ESP32 (DevKitC), 2 x 1x19, Reihen 25,4 mm, alle 38 Pads.
                                   Unbenutzte Pins (EN, 1, 3, 6-11) haben ovale Pads (2,2 x 1,3 mm), damit
                                   zwischen ihnen eine Leiterbahn durchpasst.
  nRF24L01_PA_LNA_Buchse_2x04      Buchse 2x4 fuer nRF24L01+PA+LNA, Pads wie RF_Module:nRF24L01_Breakout
                                   (Pad 2 rechts neben Pad 1, Modul nach rechts). KiCads PinSocket_2x04
                                   ist dazu gespiegelt nummeriert und darf nicht verwendet werden.
  JST_XH_B#B-XH-A_...              Kopien der KiCad-Footprints mit Pads 1,75 x 2,0 mm (Restring >= 0,4 mm)
  PinHeader_1x03_P2.54mm_Vertical  Kopie mit Pads 1,8 mm (Restring 0,4 mm)

Koordinaten in mm, x nach rechts, y nach unten (KiCad).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402

LIB_DIR = os.path.join(HERE, "traegerboard.pretty")
SYM_FILE = os.path.join(HERE, "traegerboard.kicad_sym")


def _kicad_share():
    cands = [os.environ.get("KICAD10_SHARE", "")]
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        cands.append(os.path.join(la, "Programs", "KiCad", "10.0", "share", "kicad"))
    cands += [r"C:\Program Files\KiCad\10.0\share\kicad", "/usr/share/kicad"]
    for c in cands:
        if c and os.path.isdir(os.path.join(c, "footprints")):
            return c
    sys.exit("KiCad-10-Bibliotheken nicht gefunden (KICAD10_SHARE setzen)")


KICAD_FP = os.path.join(_kicad_share(), "footprints")

PAD_CONN = 1.8       # Buchsenleiste DevKit, beschaltete Pins: Restring 0,4 mm
PAD_DRILL = 1.0
PAD_NC = (2.2, 1.3)  # unbeschaltete DevKit-Pins: oval, Restring quer 0,6 / laengs 0,15 mm
NRF_PAD = 1.6        # nRF-Buchse: Restring 0,3 mm, damit zwischen den Pins eine 0,3-mm-Bahn passt

SILK_W = 0.15
SILK_TXT = 1.0
SILK_TH = 0.15
FAB_W = 0.1
CRT_W = 0.05


def f(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _stroke(w):
    return "\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n" % f(w)


def fp_line(x1, y1, x2, y2, layer, w):
    return ("\t(fp_line\n\t\t(start %s %s)\n\t\t(end %s %s)\n" % (f(x1), f(y1), f(x2), f(y2))
            + _stroke(w) + '\t\t(layer "%s")\n\t)\n' % layer)


def fp_rect(x1, y1, x2, y2, layer, w):
    return ("\t(fp_rect\n\t\t(start %s %s)\n\t\t(end %s %s)\n" % (f(x1), f(y1), f(x2), f(y2))
            + _stroke(w) + "\t\t(fill no)\n" + '\t\t(layer "%s")\n\t)\n' % layer)


def fp_poly(pts, layer, w, fill=True):
    xy = " ".join("(xy %s %s)" % (f(x), f(y)) for x, y in pts)
    return ("\t(fp_poly\n\t\t(pts %s)\n" % xy + _stroke(w)
            + "\t\t(fill %s)\n" % ("yes" if fill else "no") + '\t\t(layer "%s")\n\t)\n' % layer)


def _effects(size, th, justify=None):
    s = "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t\t(thickness %s)\n\t\t\t)\n" % (f(size), f(size), f(th))
    if justify:
        s += "\t\t\t(justify %s)\n" % justify
    return s + "\t\t)\n"


def fp_text(txt, x, y, layer, size=SILK_TXT, th=SILK_TH, rot=0, justify=None):
    return ('\t(fp_text user "%s"\n\t\t(at %s %s %s)\n\t\t(layer "%s")\n' % (txt, f(x), f(y), f(rot), layer)
            + _effects(size, th, justify) + "\t)\n")


def prop(name, val, x, y, layer, size=1.0, th=0.15, hide=False):
    return ('\t(property "%s" "%s"\n\t\t(at %s %s 0)\n\t\t(layer "%s")\n' % (name, val, f(x), f(y), layer)
            + ("\t\t(hide yes)\n" if hide else "") + _effects(size, th) + "\t)\n")


def pad_tht(num, shape, x, y, sx, sy, drill):
    return ('\t(pad "%s" thru_hole %s\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(drill %s)\n'
            '\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n\t)\n'
            % (num, shape, f(x), f(y), f(sx), f(sy), f(drill)))


def model(path, ox, oy, rot=0):
    """3D-Modell; Versatz in Footprint-Koordinaten (y nach unten), KiCad erwartet y nach oben."""
    return ('\t(model "${KICAD10_3DMODEL_DIR}/%s"\n\t\t(offset\n\t\t\t(xyz %s %s 0)\n\t\t)\n'
            "\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n\t\t(rotate\n\t\t\t(xyz 0 0 %s)\n\t\t)\n\t)\n"
            % (path, f(ox), f(-oy), f(rot)))


def footprint(name, descr, tags, ref_xy, val_xy, body, ref_layer="F.Fab", models=""):
    s = '(footprint "%s"\n\t(version 20241229)\n\t(generator "traegerboard_make_footprints")\n' % name
    s += '\t(generator_version "1.0")\n\t(layer "F.Cu")\n'
    s += '\t(descr "%s")\n\t(tags "%s")\n' % (descr, tags)
    # Referenz nur auf F.Fab (der Bestueckungsdruck setzt eigene, gut lesbare Texte)
    s += prop("Reference", "REF**", ref_xy[0], ref_xy[1], ref_layer, 1.0, 0.15)
    s += prop("Value", name, val_xy[0], val_xy[1], "F.Fab", 1.0, 0.15)
    s += "\t(attr through_hole)\n\t(duplicate_pad_numbers_are_jumpers no)\n"
    s += body
    s += "\t(embedded_fonts no)\n"
    s += models
    s += ")\n"
    return s


def tri(x, y, d, size=0.8):
    """Gefuelltes Dreieck mit Spitze bei (x, y), zeigt in Richtung d (R, L, U, D)."""
    a, b = size, size * 0.6
    return {"R": [(x - a, y - b), (x - a, y + b), (x, y)], "L": [(x + a, y - b), (x + a, y + b), (x, y)],
            "D": [(x - b, y - a), (x + b, y - a), (x, y)], "U": [(x - b, y + a), (x + b, y + a), (x, y)]}[d]


# ---------------------------------------------------------------------------
# DevKit (Ursprung = Mitte zwischen den Leisten auf Hoehe von Pin 10)
# ---------------------------------------------------------------------------
# Koerpermasse NICHT gemessen (Schaetzung DevKitC V4, ca. 54,5 x 28 mm): vor dem Bestellen am Kaufteil
# messen und hier eintragen. make_pcb.py legt die Platinenkanten danach.
DK_BODY_W = 28.0
DK_ANT_OVERHANG = 6.8     # Mitte Pin 1 bis Antennenende
DK_USB_OVERHANG = 2.5     # Mitte Pin 19 bis USB-Ende der DevKit-Platine
DK_ANT_LEN = 6.0          # Laenge der PCB-Antenne des WROOM-Moduls (Sperrflaeche)
DK_MODULE_W = 18.0        # Breite WROOM-32


def dk_y(i):
    return (i - 10) * design.DEVKIT_PITCH_MM


def make_devkit():
    hx = design.DEVKIT_ROW_SPACING_MM / 2.0
    x_of = {"L": -hx, "R": hx}
    labels = {"L": design.DEVKIT_LEFT, "R": design.DEVKIT_RIGHT}
    nc = {pad for ref, pad in design.NC if ref == "U1"}
    y_ant = dk_y(1) - DK_ANT_OVERHANG
    y_usb = dk_y(19) + DK_USB_OVERHANG
    hw = DK_BODY_W / 2.0
    b = ""
    # --- Fab: Koerper, Modul, Antenne, USB, Pinbeschriftung ---
    b += fp_rect(-hw, y_ant, hw, y_usb, "F.Fab", FAB_W)
    b += fp_rect(-DK_MODULE_W / 2, y_ant, DK_MODULE_W / 2, y_ant + 25.5, "F.Fab", FAB_W)
    b += fp_rect(-DK_MODULE_W / 2, y_ant, DK_MODULE_W / 2, y_ant + DK_ANT_LEN, "F.Fab", FAB_W)
    b += fp_text("Antenne", 0, y_ant + 3.0, "F.Fab", 1.0, 0.15)
    b += fp_rect(-4.0, y_usb - 5.0, 4.0, y_usb + 1.0, "F.Fab", FAB_W)
    b += fp_text("USB", 0, y_usb - 2.5, "F.Fab", 1.0, 0.15)
    b += fp_text("${REFERENCE}", 0, 0, "F.Fab", 1.2, 0.18)
    for side in ("L", "R"):
        for i in range(1, 20):
            lab = labels[side][i - 1]
            txt = lab if lab.isalpha() or lab.startswith("3V") or lab.startswith("5V") else "IO" + lab
            if "%s%d" % (side, i) in nc:
                txt = "(" + txt + ")"
            dx = 2.0 if side == "L" else -2.0
            b += fp_text(txt, x_of[side] + dx, dk_y(i), "F.Fab", 0.7, 0.1,
                         justify="left" if side == "L" else "right")
    # --- Silk: Leistenumrisse, Pin-1-Dreiecke, Koerperumriss mit Antenne und USB ---
    for side in ("L", "R"):
        x = x_of[side]
        b += fp_rect(x - 1.35, dk_y(1) - 1.35, x + 1.35, dk_y(19) + 1.35, "F.SilkS", SILK_W)
    # Ecken des DevKit-Koerpers (0,6 mm innerhalb der Platinenkanten an Antenne/USB)
    for sx in (-1, 1):
        for y0, dy in ((y_ant + 0.6, 1), (y_usb - 0.6, -1)):
            b += fp_line(sx * hw, y0, sx * hw, y0 + dy * 6.0, "F.SilkS", SILK_W)
            b += fp_line(sx * hw, y0, sx * (hw - 4.0), y0, "F.SilkS", SILK_W)
    # Courtyard: nur die beiden Leisten (unter dem DevKit sind flache Bauteile erlaubt)
    for side in ("L", "R"):
        x = x_of[side]
        b += fp_rect(x - 1.77, dk_y(1) - 1.77, x + 1.77, dk_y(19) + 1.77, "F.CrtYd", CRT_W)
    # --- Pads ---
    for side in ("L", "R"):
        for i in range(1, 20):
            num = "%s%d" % (side, i)
            if num in nc:
                b += pad_tht(num, "oval", x_of[side], dk_y(i), PAD_NC[0], PAD_NC[1], PAD_DRILL)
            else:
                b += pad_tht(num, "rect" if i == 1 else "circle", x_of[side], dk_y(i), PAD_CONN, PAD_CONN,
                             PAD_DRILL)
    descr = ("Steckplatz NodeMCU-ESP32-DevKit 38 Pin (DevKitC), 2x Buchsenleiste 1x19, Reihen 25.4mm, RM 2.54. "
             "L1-L19 = linke Leiste doku/08, R1-R19 = rechte Leiste, Pos. 1 am Antennenende (oben). "
             "Unbenutzte Pins oval. Koerpermasse geschaetzt.")
    sock = "Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x19_P2.54mm_Vertical.step"
    models = model(sock, -hx, dk_y(1)) + model(sock, hx, dk_y(1))
    return footprint("ESP32_DevKit_38pin_25.4mm", descr, "ESP32 DevKit NodeMCU socket 38pin",
                     (0, 3.0), (0, -3.0), b, models=models)


# ---------------------------------------------------------------------------
# nRF24L01+PA+LNA (Ursprung = Pad 1)
# ---------------------------------------------------------------------------
# Lage der Pads und der Modulkanten um die Buchse wie RF_Module:nRF24L01_Breakout (kleines Modul):
# Modul x -1,6 .. +39,4 (Laenge 41 mm geschaetzt), y -2,1 .. 13,35. SMA ca. 13 mm ueber die rechte Kante.
NRF_X1, NRF_Y1, NRF_Y2 = -1.6, -2.1, 13.35
NRF_LEN = 41.0
NRF_SMA_L, NRF_SMA_W = 13.0, 8.0


def nrf_pos(n):
    return ((n - 1) % 2 * 2.54, (n - 1) // 2 * 2.54)


def make_nrf():
    x2 = NRF_X1 + NRF_LEN
    yc = (NRF_Y1 + NRF_Y2) / 2.0
    b = ""
    b += fp_rect(NRF_X1, NRF_Y1, x2, NRF_Y2, "F.Fab", FAB_W)
    b += fp_rect(x2, yc - NRF_SMA_W / 2, x2 + NRF_SMA_L, yc + NRF_SMA_W / 2, "F.Fab", FAB_W)
    b += fp_text("SMA", x2 + NRF_SMA_L / 2, yc, "F.Fab", 1.0, 0.15)
    b += fp_text("${REFERENCE}", 14.0, yc - 2.0, "F.Fab", 1.2, 0.18)
    b += fp_text("nRF24L01+PA+LNA (Draufsicht)", 20.0, yc + 1.0, "F.Fab", 1.0, 0.15)
    for n in range(1, 9):
        x, y = nrf_pos(n)
        b += fp_text(design.NRF_PINS[n - 1], x + (-1.2 if n % 2 else 1.2), y, "F.Fab", 0.6, 0.1,
                     justify="right" if n % 2 else "left")
    # Silk: Buchsenumriss und Pin-1-Dreieck (Modulumriss nur auf F.Fab, er wuerde Pads kreuzen)
    b += fp_rect(-1.35, -1.35, 2.54 + 1.35, 7.62 + 1.35, "F.SilkS", SILK_W)
    b += fp_poly(tri(-1.6, 0, "R", 0.7), "F.SilkS", SILK_W)
    b += fp_rect(-1.8, -1.8, 2.54 + 1.8, 7.62 + 1.8, "F.CrtYd", CRT_W)
    for n in range(1, 9):
        x, y = nrf_pos(n)
        b += pad_tht(str(n), "rect" if n == 1 else "circle", x, y, NRF_PAD, NRF_PAD, PAD_DRILL)
    descr = ("Buchse 2x4 RM 2.54 fuer nRF24L01+PA+LNA. Pads 1-8 = GND VCC CE CSN SCK MOSI MISO IRQ, "
             "Lage wie RF_Module:nRF24L01_Breakout (Pad 2 neben Pad 1 in +x, Modul in +x). "
             "Modullaenge 41 mm geschaetzt.")
    # KiCad-Modell der 2x4-Buchse hat Spalte 2 bei x = -2,54: um 2,54 mm verschoben passt es auf die Pads
    models = model("Connector_PinSocket_2.54mm.3dshapes/PinSocket_2x04_P2.54mm_Vertical.step", 2.54, 0)
    return footprint("nRF24L01_PA_LNA_Buchse_2x04", descr, "nRF24L01 PA LNA socket 2x04",
                     (1.27, -3.0), (14.0, 11.0), b, models=models)


# ---------------------------------------------------------------------------
# Kopien von KiCad-Footprints mit groesseren Pads
# ---------------------------------------------------------------------------
def copy_fp(lib, name, repl, new_descr_suffix):
    path = os.path.join(KICAD_FP, lib + ".pretty", name + ".kicad_mod")
    with open(path, encoding="utf-8") as fh:
        txt = fh.read()
    n_total = 0
    for old, new in repl:
        txt, n = re.subn(re.escape(old), new, txt)
        n_total += n
    if not n_total:
        raise SystemExit("Pad-Ersetzung ohne Treffer: " + name)
    txt = re.sub(r'\(descr "([^"]*)"\)', lambda m: '(descr "%s %s")' % (m.group(1), new_descr_suffix), txt, count=1)
    txt = re.sub(r'\(generator "[^"]*"\)', '(generator "traegerboard_make_footprints")', txt, count=1)
    return txt


def main():
    os.makedirs(LIB_DIR, exist_ok=True)
    out = {
        "ESP32_DevKit_38pin_25.4mm": make_devkit(),
        "nRF24L01_PA_LNA_Buchse_2x04": make_nrf(),
    }
    for n in (2, 3, 4, 5, 7):
        name = "JST_XH_B%dB-XH-A_1x%02d_P2.50mm_Vertical" % (n, n)
        out[name] = copy_fp("Connector_JST", name, [("(size 1.7 1.95)", "(size 1.75 2)"), ("(size 1.7 2)", "(size 1.8 2)")],
                            "- Kopie mit Pads 1.75x2.0 (Restring 0.4)")
    out["PinHeader_1x03_P2.54mm_Vertical"] = copy_fp(
        "Connector_PinHeader_2.54mm", "PinHeader_1x03_P2.54mm_Vertical", [("(size 1.7 1.7)", "(size 1.8 1.8)")],
        "- Kopie mit Pads 1.8 (Restring 0.4)")
    for f_ in os.listdir(LIB_DIR):
        if f_.endswith(".kicad_mod") and f_[:-10] not in out:
            os.remove(os.path.join(LIB_DIR, f_))
    for name, txt in sorted(out.items()):
        with open(os.path.join(LIB_DIR, name + ".kicad_mod"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt)
    print("Footprints:", ", ".join(sorted(out)))
    with open(SYM_FILE, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(make_symbols())
    print("Symbol: traegerboard.kicad_sym")
    write_lib_tables()


# ---------------------------------------------------------------------------
# DevKit-Symbol
# ---------------------------------------------------------------------------
def _sym_prop(name, val, x, y, hide=False):
    return ('\t\t(property "%s" "%s"\n\t\t\t(at %s %s 0)\n' % (name, val, f(x), f(y))
            + ("\t\t\t(hide yes)\n" if hide else "")
            + "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n")


def _sym_pin(etype, x, y, ang, name, number):
    return ("\t\t\t(pin %s line\n\t\t\t\t(at %s %s %d)\n\t\t\t\t(length 2.54)\n"
            '\t\t\t\t(name "%s"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            "\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n"
            '\t\t\t\t(number "%s"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            "\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)\n") % (etype, f(x), f(y), ang, name, number)


def devkit_pin_type(label):
    if label == "3V3":
        return "power_out"
    if label in ("5V", "GND"):
        return "power_in"
    if label in ("EN", "34", "35", "36", "39"):
        return "input"
    return "bidirectional"


def make_symbols():
    name = "ESP32_DevKit_38pin"
    hw, hh = 12.7, 25.4
    pins = []
    for side, x, ang in (("L", -hw - 2.54, 0), ("R", hw + 2.54, 180)):
        labels = design.DEVKIT_LEFT if side == "L" else design.DEVKIT_RIGHT
        for i in range(1, 20):
            lab = labels[i - 1]
            pname = lab if not lab.isdigit() else "IO" + lab
            pins.append((devkit_pin_type(lab), x, (10 - i) * 2.54, ang, pname, "%s%d" % (side, i)))
    s = '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "traegerboard_make_footprints")\n'
    s += '\t(generator_version "1.0")\n'
    s += '\t(symbol "%s"\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n' % name
    s += _sym_prop("Reference", "U", 0, hh + 1.27)
    s += _sym_prop("Value", name, 0, -hh - 1.27)
    s += _sym_prop("Footprint", design.FP_DEVKIT, 0, 0, hide=True)
    s += _sym_prop("Datasheet", "", 0, 0, hide=True)
    s += _sym_prop("Description", "NodeMCU-ESP32 DevKit 38 Pin, gesteckt. L/R = linke/rechte Leiste doku/08", 0, 0,
                   hide=True)
    s += '\t\t(symbol "%s_0_1"\n' % name
    s += ("\t\t\t(rectangle\n\t\t\t\t(start %s %s)\n\t\t\t\t(end %s %s)\n"
          "\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)\n"
          "\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)\n" % (f(-hw), f(hh), f(hw), f(-hh)))
    s += "\t\t)\n"
    s += '\t\t(symbol "%s_1_1"\n' % name
    for p in pins:
        s += _sym_pin(*p)
    s += "\t\t)\n\t\t(embedded_fonts no)\n\t)\n)\n"
    return s


def write_lib_tables():
    fp_libs = sorted({p["footprint"].split(":")[0] for p in design.PARTS} - {"traegerboard"})
    sym_libs = sorted(({p["symbol"].split(":")[0] for p in design.PARTS} | {"power"}) - {"traegerboard"})
    fp_rows = ['\t(lib (name "traegerboard")(type "KiCad")(uri "${KIPRJMOD}/traegerboard.pretty")'
               '(options "")(descr "Eigene Footprints Traegerboard"))']
    fp_rows += ['\t(lib (name "%s")(type "KiCad")(uri "${KICAD10_FOOTPRINT_DIR}/%s.pretty")(options "")(descr ""))'
                % (n, n) for n in fp_libs]
    sym_rows = ['\t(lib (name "traegerboard")(type "KiCad")(uri "${KIPRJMOD}/traegerboard.kicad_sym")'
                '(options "")(descr "Eigene Symbole Traegerboard"))']
    sym_rows += ['\t(lib (name "%s")(type "KiCad")(uri "${KICAD10_SYMBOL_DIR}/%s.kicad_sym")(options "")(descr ""))'
                 % (n, n) for n in sym_libs]
    for fn, head, rows in (("fp-lib-table", "fp_lib_table", fp_rows), ("sym-lib-table", "sym_lib_table", sym_rows)):
        with open(os.path.join(HERE, fn), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("(%s\n\t(version 7)\n" % head + "\n".join(rows) + "\n)\n")
    print("Bibliothekstabellen: fp-lib-table, sym-lib-table")


if __name__ == "__main__":
    main()
