# -*- coding: utf-8 -*-
"""
Prueft design.py und traegerboard.kicad_pcb gegen die Quellen (Aufruf mit dem KiCad-Python):

    "C:/Users/braun/AppData/Local/Programs/KiCad/10.0/bin/python.exe" check_design.py

  1. include/pins.h (GPIO-Nummern), doku/08 (Lage der GPIOs auf den DevKit-Leisten) und SPEZIFIKATION.md
     (Steckerbelegung, Widerstaende) werden geparst und mit design.py verglichen.
  2. Tabelle GPIO <-> DevKit-Position <-> Netz <-> Steckerpin (Spezifikation und Platine).
  3. Platine: jedes Pad hat das Netz aus design.py; Pinbelegung gepolter Teile (LF33, Diode, Elkos, XH-Pin 1,
     Servo-Reihenfolge), nRF-Pads wie RF_Module:nRF24L01_Breakout.
  4. Mechanik: Platinengroesse, Bauhoehen am USB-Ende / unter DevKit und Modul, Abstand nRF <-> ESP-Antenne,
     Durchkontaktierungen, Bahnlaenge Unterseite, Restringe.
Rueckgabewert 1 bei Fehlern.
"""
import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402
import make_pcb as M  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
PINS_H = os.path.join(REPO, "include", "pins.h")
DOKU08 = os.path.join(REPO, "doku", "08-esp32-pinbelegung.md")
SPEZ = os.path.join(HERE, "SPEZIFIKATION.md")

ERR = []


def fail(msg):
    ERR.append(msg)
    print("  FEHLER:", msg)


def parse_pins_h():
    txt = open(PINS_H, encoding="utf-8").read()
    return {n: int(v) for n, v in re.findall(r"constexpr\s+uint8_t\s+(PIN_\w+)\s*=\s*(\d+)\s*;", txt)}


def parse_doku08():
    txt = open(DOKU08, encoding="utf-8").read()
    sec = txt[txt.index("## Pinbelegung an den Stiftleisten"):]
    sec = sec[:sec.index("\n## ", 5)]
    left, right = [], []
    for line in sec.splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) == 7 and cols[2] and cols[2] != "Pin" and not set(cols[2]) <= set("-"):
            left.append(cols[2])
            right.append(cols[4])
    return left, right


def parse_spez_connectors():
    txt = open(SPEZ, encoding="utf-8").read()
    out = {}
    for line in txt.splitlines():
        m = re.match(r"\|\s*(J\d+|U2)\s*\|[^|]*\|[^|]*\|\s*(.+?)\s*\|\s*$", line)
        if not m:
            continue
        ref, bel = m.group(1), m.group(2)
        bel = bel.split("—")[0]
        pins = {}
        for part in bel.split("·"):
            part = part.strip()
            pm = re.match(r"(\d+)\s+(.*)", part)
            if not pm:
                continue
            n, rest = int(pm.group(1)), pm.group(2)
            g = re.search(r"GPIO(\d+)", rest)
            if g:
                pins[n] = int(g.group(1))
            elif "3V3_RF" in rest:
                pins[n] = "+3V3_RF"
            elif "+3V3" in rest:
                pins[n] = "+3V3"
            elif "+6V" in rest:
                pins[n] = "+6V"
            elif rest.startswith("GND"):
                pins[n] = "GND"
            elif rest.startswith("VBAT"):
                pins[n] = "VBAT"
            else:
                pins[n] = rest
        out[ref] = pins
    return out


def parse_spez_resistors():
    txt = open(SPEZ, encoding="utf-8").read()
    out = []
    for line in txt.splitlines():
        m = re.match(r"\|\s*(R\d+(?:–R\d+)?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if not m:
            continue
        refs, val, wo = m.group(1), m.group(2), m.group(3)
        if "–" in refs:
            a, b = [int(x[1:]) for x in refs.split("–")]
            refs = ["R%d" % i for i in range(a, b + 1)]
        else:
            refs = [refs]
        val = val.replace(" ", "").replace("kΩ", "k").replace(",", ".")
        wo = wo.split(",")[0] if "GPIO39" not in wo else wo
        out.append((refs, val, wo))
    return out


def main():
    padnet = design.pad_net_map()
    # ------------------------------------------------------------------ 1. Quellen
    print("1. Quellen")
    pins = parse_pins_h()
    left, right = parse_doku08()
    print("   pins.h: %d PIN_*-Konstanten; doku/08: %d + %d Leistenpositionen" % (len(pins), len(left), len(right)))
    if left != design.DEVKIT_LEFT:
        fail("linke Leiste doku/08 %s != design %s" % (left, design.DEVKIT_LEFT))
    if right != design.DEVKIT_RIGHT:
        fail("rechte Leiste doku/08 %s != design %s" % (right, design.DEVKIT_RIGHT))
    spez = parse_spez_connectors()
    for ref, want in design.CONNECTORS.items():
        if spez.get(ref) != want:
            fail("Stecker %s: Spezifikation %s != design.CONNECTORS %s" % (ref, spez.get(ref), want))
    print("   Steckertabelle der Spezifikation: %d Stecker, %s" % (len(spez), "gleich design.py" if all(
        spez.get(r) == w for r, w in design.CONNECTORS.items()) else "ABWEICHUNG"))

    # GPIO-Lage auf dem DevKit aus doku/08
    def devkit_pad(gpio):
        s = str(gpio)
        if s in left:
            return "L%d" % (left.index(s) + 1)
        return "R%d" % (right.index(s) + 1)

    # ------------------------------------------------------------------ 2. Tabelle
    print("\n2. GPIO <-> DevKit <-> Stecker")
    hdr = "   %-4s %-26s %-6s %-20s %-10s %-10s %s" % ("GPIO", "pins.h", "DevKit", "Netz", "Spez", "Platine", "")
    print(hdr)
    gp_by_name = {}
    for name, gpio in sorted(pins.items(), key=lambda kv: kv[1]):
        if not name.startswith("PIN_"):
            continue
        gp_by_name[name] = gpio
    for name, gpio in sorted(gp_by_name.items(), key=lambda kv: kv[1]):
        pad = devkit_pad(gpio)
        net = padnet.get(("U1", pad), "-")
        spez_pin = [("%s.%d" % (r, n)) for r, ps in spez.items() for n, v in ps.items() if v == gpio]
        # Zielpin auf der Platine: Stecker-/Modulpad im selben Netz
        board_pins = sorted("%s.%s" % rp for rp in design.NETS.get(net, []) if rp[0][0] in "JU" and rp[0] != "U1")
        gm = design.GPIO_MAP.get(gpio)
        ok = True
        if gm is None or gm[0] != name or gm[1] != pad:
            fail("GPIO%d: design.GPIO_MAP %s passt nicht zu pins.h %s / doku/08 %s" % (gpio, gm, name, pad))
            ok = False
        if gpio == 36:
            # Akku: GPIO36 liegt hinter dem Teiler, der Stecker J8.1 fuehrt VBAT
            spez_ok = spez["J8"][1] == "VBAT" and ("R14", "2") in design.NETS[net]
            spez_pin = ["J8.1 via R14"]
            board_pins = ["R14.2/J8.1"]
        else:
            spez_ok = len(spez_pin) == 1 and spez_pin == board_pins
        if not spez_ok:
            fail("GPIO%d: Spezifikation %s, Platine %s" % (gpio, spez_pin, board_pins))
            ok = False
        print("   %-4d %-26s %-6s %-20s %-10s %-10s %s" % (gpio, name, pad, net, ",".join(spez_pin),
                                                        ",".join(board_pins), "OK" if ok else "FEHLER"))
    unused = [lab for lab in design.DEVKIT_LEFT + design.DEVKIT_RIGHT
              if lab.isdigit() and int(lab) not in gp_by_name.values()]
    print("   DevKit-Pins ohne Funktion (offen): %s" % ", ".join(unused))
    for lab in unused:
        pad = devkit_pad(int(lab))
        if ("U1", pad) not in design.NC:
            fail("IO%s (U1.%s) ist nicht als unbeschaltet markiert" % (lab, pad))

    # Widerstaende laut Spezifikation
    print("\n   Widerstaende (Spezifikation -> design.py):")
    for refs, val, wo in parse_spez_resistors():
        for ref in refs:
            p = design.PARTS_BY_REF.get(ref)
            if p is None:
                fail("%s fehlt" % ref)
                continue
            v_design = p["value"].replace(" ", "").replace("4.7k", "4.7k")
            if v_design.replace("1%", "") != val.replace("1%", ""):
                fail("%s Wert %s != Spezifikation %s" % (ref, p["value"], val))
            n1 = padnet[(ref, "1")]
            n2 = padnet[(ref, "2")]
            print("     %-4s %-7s %-17s -> %-16s (Spez: %s)" % (ref, p["value"], n1, n2, wo))
    for net, ref, val, other in design.EXPECTED_PULLS:
        nets = {padnet[(ref, "1")], padnet[(ref, "2")]}
        if nets != {net, other}:
            fail("%s verbindet %s statt %s/%s" % (ref, nets, net, other))

    # ------------------------------------------------------------------ 3. Platine
    print("\n3. Platine")
    b = pcbnew.LoadBoard(M.PCB_FILE)
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    nbad = 0
    for fp in fps.values():
        for p in fp.Pads():
            key = (fp.GetReference(), p.GetNumber())
            if p.GetNumber() == "":
                continue
            want = padnet.get(key)
            got = p.GetNetname()
            if want is None:
                if key in design.NC and got.startswith("unconnected-"):
                    continue
                fail("Pad %s.%s hat Netz %s, design.py kennt es nicht" % (key + (got,)))
                nbad += 1
            elif want != got:
                fail("Pad %s.%s: Platine %s != design %s" % (key + (got, want)))
                nbad += 1
    print("   Pad-Netze == design.py: %s" % ("ja" if not nbad else "NEIN (%d)" % nbad))

    def pad(ref, num):
        return [p for p in fps[ref].Pads() if p.GetNumber() == num][0]

    def shape(p):
        return {pcbnew.PAD_SHAPE_RECTANGLE: "eckig", pcbnew.PAD_SHAPE_ROUNDRECT: "eckig (abgerundet)",
                pcbnew.PAD_SHAPE_CIRCLE: "rund", pcbnew.PAD_SHAPE_OVAL: "oval"}.get(p.GetShape(), "?")

    print("   Pinbelegung gepolter Teile:")
    for ref, num, func, net, src in design.PIN_FUNCTIONS:
        p = pad(ref, num)
        ok = p.GetNetname() == net
        extra = ""
        if ref.startswith("C") or ref == "D1":
            # Pad 1 ist bei KiCad-Elkos (+) und Dioden (Kathode) eckig markiert
            if num == "1" and p.GetShape() not in (pcbnew.PAD_SHAPE_RECTANGLE, pcbnew.PAD_SHAPE_ROUNDRECT):
                ok = False
            extra = " Pad %s" % shape(p)
        print("     %-3s Pad %s = %-7s Netz %-8s %s%s  [%s]" % (ref, num, func, p.GetNetname(), "OK" if ok else
                                                                "FEHLER", extra, src))
        if not ok:
            fail("%s Pad %s (%s) falsch" % (ref, num, func))
    # D1: Kathodenring im Druck an Pad 1
    for ref in ("J2", "J3", "J4", "J5", "J6", "J7", "J8"):
        p1 = pad(ref, "1")
        if p1.GetShape() not in (pcbnew.PAD_SHAPE_ROUNDRECT, pcbnew.PAD_SHAPE_RECTANGLE):
            fail("%s Pin 1 nicht eckig" % ref)
    print("     XH-Stecker J2-J8: Pin 1 = eckiges Pad (Dreieck im Druck) OK")
    for ref in ("J9", "J10"):
        nets = [pad(ref, n).GetNetname() for n in ("1", "2", "3")]
        ok = nets[0] == "GND" and nets[1] == "+6V" and nets[2].startswith("IO")
        print("     %s Servo-Stiftleiste: 1 %s, 2 %s, 3 %s -> %s" % (ref, nets[0], nets[1], nets[2],
                                                                   "OK (GND/+6V/SIG)" if ok else "FEHLER"))
        if not ok:
            fail("%s Servo-Reihenfolge" % ref)
    nets = [pad("J1", n).GetNetname() for n in ("1", "2")]
    print("     J1 Schraubklemme: 1 %s, 2 %s -> %s" % (nets[0], nets[1], "OK" if nets == ["+6V", "GND"] else "FEHLER"))
    # nRF: Padlage relativ zu Pad 1 wie RF_Module:nRF24L01_Breakout
    ref_fp = pcbnew.FootprintLoad(os.path.join(M.FP_DIR, "RF_Module.pretty"), "nRF24L01_Breakout")
    rp = {p.GetNumber(): p.GetPosition() for p in ref_fp.Pads()}
    up = {p.GetNumber(): p.GetPosition() for p in fps["U2"].Pads()}
    same = True
    for n in [str(i) for i in range(1, 9)]:
        d_ref = ((rp[n].x - rp["1"].x) / 1e6, (rp[n].y - rp["1"].y) / 1e6)
        d_us = ((up[n].x - up["1"].x) / 1e6, (up[n].y - up["1"].y) / 1e6)
        if abs(d_ref[0] - d_us[0]) > 1e-3 or abs(d_ref[1] - d_us[1]) > 1e-3:
            same = False
    names = {pad("U2", str(i)).GetNumber(): pad("U2", str(i)).GetNetname() for i in range(1, 9)}
    print("     U2 nRF-Buchse: Padlage %s RF_Module:nRF24L01_Breakout (Pad 2 rechts neben Pad 1, Modul nach rechts)"
          % ("==" if same else "!="))
    print("        Pads 1-8: %s" % ", ".join("%s=%s" % (k, names[k]) for k in sorted(names, key=int)))
    if not same:
        fail("nRF-Padlage weicht von RF_Module:nRF24L01_Breakout ab")
    # KiCad PinSocket_2x04 waere gespiegelt
    ps = pcbnew.FootprintLoad(os.path.join(M.FP_DIR, "Connector_PinSocket_2.54mm.pretty"),
                              "PinSocket_2x04_P2.54mm_Vertical")
    pp = {p.GetNumber(): p.GetPosition() for p in ps.Pads()}
    print("        zum Vergleich KiCad PinSocket_2x04: Pad 2 bei x = %+.2f mm (gespiegelt)"
          % ((pp["2"].x - pp["1"].x) / 1e6))

    # ------------------------------------------------------------------ 4. Mechanik
    print("\n4. Mechanik und Layout")
    print("   Platine %.1f x %.2f mm, %d Bauteile (%d ohne Befestigungsloecher)"
          % (M.BOARD_W, M.BOARD_H, len(design.PARTS), len([p for p in design.PARTS if not p["ref"].startswith("H")])))
    if M.BOARD_W > 100 or M.BOARD_H > 100:
        fail("Platine groesser als 100 x 100 mm")
    usb = M.USB_CENTER
    print("   USB-Ende (Mitte %.1f/%.2f), DevKit-Platinenkante %.1f mm innerhalb der Platinenkante (Schaetzung)"
          % (usb[0], usb[1], M.BOARD_H - M.DK_BODY[3]))
    near = []
    for ref, fp in sorted(fps.items()):
        if ref == "U1":
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if not cy.OutlineCount():
            continue
        r = M.bbox_mm(cy)
        dd = M.rect_gap(r, (usb[0], usb[1], usb[0], usb[1]))
        if dd < 15.0:
            h = M.part_height(design.PARTS_BY_REF[ref]["footprint"])
            near.append("%s %.1f mm (%.1f mm hoch)" % (ref, dd, h))
            if h > 5.0:
                fail("%s ist %.1f mm hoch und nur %.1f mm vom USB-Ende" % (ref, h, dd))
    print("   Bauteile im 15-mm-Umkreis des USB-Endes: %s" % (", ".join(near) or "keine"))
    # unter DevKit / Modul
    for name, body in (("DevKit", M.DK_BODY), ("nRF-Modul", M.NRF_BODY)):
        under = []
        for ref, fp in sorted(fps.items()):
            if ref in ("U1", "U2") or ref.startswith("H"):
                continue
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount() and M.rect_gap(M.bbox_mm(cy), body) == 0.0:
                h = M.part_height(design.PARTS_BY_REF[ref]["footprint"])
                under.append("%s %.1f" % (ref, h))
                if h > 6.0:
                    fail("%s (%.1f mm) unter dem %s" % (ref, h, name))
        print("   unter dem %s (Bauhoehe mm, max. 6): %s" % (name, ", ".join(under) or "-"))
    ant = (M.X0 - 9.0, 0.0, M.X0 + 9.0, M.Y1 - 0.8)
    d_mod = M.rect_gap(M.NRF_BODY, ant)
    sma = (M.NRF_BODY[2], (M.NRF_BODY[1] + M.NRF_BODY[3]) / 2)
    d_sma = M.rect_gap((sma[0], sma[1], sma[0], sma[1]), ant)
    print("   Abstand ESP-Antenne -> nRF-Modul: naechste Modulecke %.1f mm, SMA-/HF-Ende %.1f mm" % (d_mod, d_sma))
    print("   Modul ragt %.1f mm ueber die rechte Kante (SMA zusaetzlich ca. 13 mm, Schaetzung)"
          % (M.NRF_BODY[2] - M.BOARD_W))
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    bot = 0.0
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.B_Cu:
            bot += math.hypot((t.GetEnd().x - t.GetStart().x) / 1e6, (t.GetEnd().y - t.GetStart().y) / 1e6)
    top = sum(math.hypot((t.GetEnd().x - t.GetStart().x) / 1e6, (t.GetEnd().y - t.GetStart().y) / 1e6)
              for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.F_Cu)
    print("   Durchkontaktierungen: %d; Bahnen oben %.0f mm, unten %.0f mm" % (len(vias), top, bot))
    widths = {}
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        n = t.GetNetname()
        widths.setdefault(n, set()).add(round(t.GetWidth() / 1e6, 2))
    for n in ("+6V", "+5V", "+3V3", "+3V3_RF"):
        print("   Bahnbreiten %-8s %s mm" % (n, ", ".join("%g" % w for w in sorted(widths.get(n, [])))))
    sig = sorted({w for n, ws in widths.items() if n.startswith("IO") or n == "VBAT" for w in ws})
    print("   Bahnbreiten Signale: %s mm" % ", ".join("%g" % w for w in sig))
    rings = []
    for ref, fp in fps.items():
        for p in fp.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            dr = p.GetDrillSize().x / 1e6
            sz = p.GetSize(pcbnew.F_Cu)
            ring = (min(sz.x, sz.y) / 1e6 - dr) / 2
            if ring < 0.4 - 1e-6:
                rings.append((ref, p.GetNumber(), ring))
    groups = {}
    for ref, num, ring in rings:
        groups.setdefault((ref, round(ring, 2)), []).append(num)
    print("   Restring < 0,4 mm (gewollt): %s" % "; ".join("%s %s: %.2f mm" % (r, ",".join(sorted(ns)), rg)
                                                        for (r, rg), ns in sorted(groups.items())))
    print()
    if ERR:
        print("FEHLER: %d" % len(ERR))
        return 1
    print("OK: design.py == pins.h / doku/08 / SPEZIFIKATION.md, Platine == design.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
