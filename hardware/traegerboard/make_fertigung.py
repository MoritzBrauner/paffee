# -*- coding: utf-8 -*-
"""
Fertigungs- und Ansichtsdaten aus traegerboard.kicad_pcb (nach make_pcb.py). Aufruf mit dem KiCad-Python:

    "C:/Users/braun/AppData/Local/Programs/KiCad/10.0/bin/python.exe" make_fertigung.py

Erzeugt:
  fertigung/drc_bericht.json            DRC aller Schweregrade inkl. Schaltplan-Paritaet (kicad-cli)
  fertigung/gerber/                     Gerber (Protel-Endungen) + Excellon-Bohrdaten (PTH/NPTH getrennt)
  fertigung/traegerboard_gerber.zip     dieselben Dateien zum Hochladen bei JLCPCB
  fertigung/stueckliste.csv             Stueckliste (deutsch, mit Bestellhinweisen, ";"-getrennt, UTF-8)
  fertigung/positionen.csv              Bauteilpositionen (mm, Oberseite)
  fertigung/druckvorlage_1zu1.pdf       Platinenkante, Pad-Umrisse, Bauteilumrisse und Beschriftung 1:1 auf A4
                                        (nur Linien, keine Kupferflaechen -> wenig Tinte) fuer den Papiertest
  render/3d_oben.png, render/3d_unten.png   3D-Ansichten
  render/bestueckungsplan.png           Bestueckungsplan mit Referenzen, Pin 1 und Polaritaet
Datums- und Zeitstempel in Gerber-, Bohr- und Job-Dateien werden auf das Revisionsdatum gesetzt, damit ein
erneuter Lauf byte-gleiche Dateien liefert.
"""
import collections
import csv
import json
import os
import re
import subprocess
import sys
import zipfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402

PCB = os.path.join(HERE, "traegerboard.kicad_pcb")
FERT = os.path.join(HERE, "fertigung")
GERBER = os.path.join(FERT, "gerber")
RENDER = os.path.join(HERE, "render")
KICAD_CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
OX, OY = 50.0, 40.0
FIX_DATE = design.DATE                       # 2026-12-04

GERBER_LAGEN = ["F.Cu", "B.Cu", "F.Mask", "B.Mask", "F.Silkscreen", "B.Silkscreen", "Edge.Cuts"]


def cli(*args, ok=(0,)):
    r = subprocess.run([KICAD_CLI] + list(args), capture_output=True, text=True)
    if r.returncode not in ok:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("kicad-cli fehlgeschlagen: " + " ".join(args[:3]))
    return r


def clean_dir(path):
    os.makedirs(path, exist_ok=True)
    for f in os.listdir(path):
        fp = os.path.join(path, f)
        if os.path.isfile(fp):
            os.remove(fp)


# ---------------------------------------------------------------------------
def drc():
    out = os.path.join(FERT, "drc_bericht.json")
    cli("pcb", "drc", "--severity-all", "--schematic-parity", "--exit-code-violations", "--format", "json",
        "-o", out, PCB, ok=(0, 5))
    with open(out, encoding="utf-8") as fh:
        d = json.load(fh)
    # Zeitstempel im Bericht festsetzen (byte-gleiche Wiederholung)
    d["date"] = FIX_DATE
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    par = d.get("schematic_parity", [])
    cnt = collections.Counter(v["severity"] for v in d["violations"] + par)
    print("DRC: %d Fehler, %d Warnungen, %d nicht verbunden, %d Paritaetsmeldungen"
          % (cnt.get("error", 0), cnt.get("warning", 0), len(d["unconnected_items"]), len(par)))
    for v in d["violations"] + par:
        print("   %s %s: %s" % (v["severity"], v["type"], v["description"]))
    return cnt.get("error", 0), len(d["unconnected_items"]), len(par)


def normalize_dates(path):
    """Erzeugungsdatum in Gerber/Bohr/Job-Dateien durch das Revisionsdatum ersetzen."""
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as fh:
        txt = fh.read()
    txt = re.sub(r"(%TF\.CreationDate,)[^*]*\*%", r"\g<1>" + FIX_DATE + "T00:00:00+00:00*%", txt)
    txt = re.sub(r"(G04 Created by KiCad \([^)]*\) date )[^*\r\n]*", r"\g<1>" + FIX_DATE + " 00:00:00", txt)
    txt = re.sub(r"(; DRILL file .*? date )[^\r\n]*", r"\g<1>" + FIX_DATE + "T00:00:00", txt)
    txt = re.sub(r'("CreationDate":\s*")[^"]*(")', r"\g<1>" + FIX_DATE + r"T00:00:00+00:00\g<2>", txt)
    txt = re.sub(r"(;FORMAT=.*\n)?(; #@! TF\.CreationDate,)[^\r\n]*", lambda m: (m.group(1) or "") + m.group(2)
                 + FIX_DATE + "T00:00:00+00:00", txt)
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as fh:
        fh.write(txt)


def normalize_pdf(path):
    """Erzeugungszeit im PDF auf das Revisionsdatum setzen. Gleiche Laenge: Querverweise bleiben gueltig."""
    with open(path, "rb") as fh:
        b = fh.read()
    stamp = ("/CreationDate (D:" + FIX_DATE.replace("-", ":") + ":00:00:00)").encode()
    b = re.sub(rb"/CreationDate \(D:\d{4}:\d\d:\d\d:\d\d:\d\d:\d\d\)", stamp, b)
    with open(path, "wb") as fh:
        fh.write(b)


def gerber():
    clean_dir(GERBER)
    cli("pcb", "export", "gerbers", "--layers", ",".join(GERBER_LAGEN), "--subtract-soldermask",
        "-o", GERBER + os.sep, PCB)
    cli("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--excellon-units", "mm",
        "--generate-map", "--map-format", "pdf", "-o", GERBER + os.sep, PCB)
    for f in os.listdir(GERBER):
        if f.endswith(".pdf"):
            normalize_pdf(os.path.join(GERBER, f))
        else:
            normalize_dates(os.path.join(GERBER, f))
    z = os.path.join(FERT, "traegerboard_gerber.zip")
    files = sorted(f for f in os.listdir(GERBER) if not f.endswith(".pdf"))
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zi = zipfile.ZipInfo(f, date_time=tuple(int(x) for x in FIX_DATE.split("-")) + (0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            with open(os.path.join(GERBER, f), "rb") as fh:
                zf.writestr(zi, fh.read())
    print("Gerber/Bohrdaten: %d Dateien -> fertigung/traegerboard_gerber.zip" % len(files))


def positions():
    out = os.path.join(FERT, "positionen.csv")
    # Ursprung = linke untere Platinenecke (Hilfsursprung aus make_pcb.py), y nach oben
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "--use-drill-file-origin",
        "-o", out, PCB)
    print("Positionen -> fertigung/positionen.csv")


def bom():
    """Stueckliste aus design.py, gleiche Werte + Footprints zusammengefasst."""
    out = os.path.join(FERT, "stueckliste.csv")

    def rkey(p):
        pre = "".join(c for c in p["ref"] if c.isalpha())
        return ("UJDCRH".find(pre[0]) if pre[0] in "UJDCRH" else 9, pre, int("".join(c for c in p["ref"] if c.isdigit())))

    def bauform(fp):
        name = fp.split(":")[1]
        m = re.match(r"R_Axial_DIN0207_.*_P([\d.]+)mm_Horizontal", name)
        return ("0207 liegend, Lochabstand %s mm" % m.group(1).replace(".", ",")) if m else name

    # gleiche Werte und gleicher Bestellhinweis = gleiches Kaufteil (Widerstaende auch bei anderem Lochabstand)
    groups = collections.OrderedDict()
    for p in sorted(design.PARTS, key=rkey):
        key = (p["value"], p["order"])
        groups.setdefault(key, []).append(p)
    rows = []
    for (val, order), parts in groups.items():
        descs = []
        for p in parts:
            if p["description"] not in descs:
                descs.append(p["description"])
        desc = descs[0] if len(descs) == 1 else " | ".join("%s: %s" % (p["ref"], p["description"]) for p in parts)
        forms = []
        for p in parts:
            if bauform(p["footprint"]) not in forms:
                forms.append(bauform(p["footprint"]))
        if len(forms) > 1:
            forms = ["%s (%s)" % (f_, " ".join(p["ref"] for p in parts if bauform(p["footprint"]) == f_))
                     for f_ in forms]
        rows.append([len(parts), " ".join(p["ref"] for p in parts), val.replace("uF", " µF").replace("nF", " nF"),
                     desc, " / ".join(forms), order])
    extra = [
        ["7", "-", "JST XH Gegenstecker", "Kabelseite: Gehaeuse XHP-2/3/4/5/7 + Crimpkontakte SXH-001T-P0.6 "
         "(oder fertig konfektionierte XH-Kabel)", "-", "je Stecker J2-J8 passend zur Polzahl"],
        ["4", "-", "Abstandshalter M3", "Befestigung H1-H4, mind. 10 mm hoch (Loetstellen unten)", "-",
         "M3-Abstandsbolzen + Schrauben, Kopf max. 6 mm (oder Nylon)"],
    ]
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";", lineterminator="\n")
        w.writerow(["Pos", "Menge", "Referenzen", "Wert", "Beschreibung", "Bauform", "Bestellhinweis"])
        for i, r in enumerate(rows, 1):
            w.writerow([i] + r)
        for r in extra:
            w.writerow(["+"] + r)
    # Gegenprobe: jede Referenz genau einmal
    seen = []
    for r in rows:
        seen += r[1].split()
    if sorted(seen) != sorted(p["ref"] for p in design.PARTS):
        raise SystemExit("Stueckliste unvollstaendig")
    print("Stueckliste: %d Positionen, %d Teile -> fertigung/stueckliste.csv" % (len(rows), len(seen)))


def druckvorlage():
    out = os.path.join(FERT, "druckvorlage_1zu1.pdf")
    # Ohne F.Cu: Die Masseflaeche auf der Oberseite wuerde fast die ganze Platine schwarz drucken.
    # Pads erscheinen stattdessen als Umriss mit Pad-Nummer auf F.Fab, dazu Kante und Beschriftung.
    cli("pcb", "export", "pdf", "--layers", "Edge.Cuts,F.Fab,F.Silkscreen", "--black-and-white",
        "--mode-single", "--sketch-pads-on-fab-layers", "--scale", "1", "--include-border-title", "-o", out, PCB)
    normalize_pdf(out)
    print("Druckvorlage 1:1 -> fertigung/druckvorlage_1zu1.pdf")


def renders():
    os.makedirs(RENDER, exist_ok=True)
    for side, name in (("top", "3d_oben.png"), ("bottom", "3d_unten.png")):
        cli("pcb", "render", "--side", side, "--quality", "high", "-w", "2400", "-h", "1500", "--zoom", "1.25",
            "--background", "opaque", "-o", os.path.join(RENDER, name), PCB)
    print("3D-Ansichten -> render/3d_oben.png, render/3d_unten.png")


def bestueckungsplan():
    from PIL import Image, ImageDraw
    b = pcbnew.LoadBoard(PCB)
    S = 24.0
    W, H = 100.0, 55.52

    img = Image.new("RGB", (int((W + 4) * S), int((H + 4) * S)), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")

    def T(v):
        return ((v.x / 1e6 - OX + 2) * S, (v.y / 1e6 - OY + 2) * S)

    def polyset(ps, **kw):
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [T(o.CPoint(k)) for k in range(o.PointCount())]
            if len(pts) > 2:
                d.polygon(pts, **kw)
            for h in range(ps.HoleCount(i)):
                ho = ps.Hole(i, h)
                hp = [T(ho.CPoint(k)) for k in range(ho.PointCount())]
                if len(hp) > 2:
                    d.polygon(hp, fill=(255, 255, 255))

    def item_poly(it, layer):
        ps = pcbnew.SHAPE_POLY_SET()
        if it.GetClass() in ("PCB_TEXT", "PCB_FIELD"):
            it.TransformTextToPolySet(ps, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
        else:
            it.TransformShapeToPolygon(ps, layer, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
        return ps

    # Leiterbahnen blass (Orientierung), Pads, Bauteilumrisse (Fab), Siebdruck dunkelgrau
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        col = (235, 200, 200) if t.GetLayer() == pcbnew.F_Cu else (200, 210, 240)
        d.line([T(t.GetStart()), T(t.GetEnd())], fill=col, width=max(1, int(t.GetWidth() / 1e6 * S)))
    for fp in b.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_Fab and g.GetClass() == "PCB_SHAPE":
                polyset(item_poly(g, pcbnew.F_Fab), outline=(110, 110, 110, 255))
        for p in fp.Pads():
            col = (205, 160, 60, 255)
            polyset(item_poly(p, pcbnew.F_Cu), fill=col)
    for fp in b.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                polyset(item_poly(g, pcbnew.F_SilkS), fill=(60, 60, 60, 255))
    for g in b.GetDrawings():
        if g.GetLayer() == pcbnew.F_SilkS:
            polyset(item_poly(g, pcbnew.F_SilkS), fill=(60, 60, 60, 255))
        if g.GetLayer() == pcbnew.Edge_Cuts:
            d.line([T(g.GetStart()), T(g.GetEnd())], fill=(0, 0, 0), width=3)
    # Referenzen gross und rot, mittig auf dem Bauteil (auch Stecker, U1, U2)
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        f = pcbnew.PCB_TEXT(b)
        f.SetText(ref)
        f.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.6), pcbnew.FromMM(1.6)))
        f.SetTextThickness(pcbnew.FromMM(0.3))
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
        pos = bb.Centre()
        if ref == "U1":
            pos = pcbnew.VECTOR2I(pcbnew.FromMM(OX + 50.5), pcbnew.FromMM(OY + 22.6))
        if ref == "U2":
            pos = pcbnew.VECTOR2I(pcbnew.FromMM(OX + 63.3), pcbnew.FromMM(OY + 18.6))
        f.SetPosition(pos)
        if bb.GetHeight() > bb.GetWidth() * 1.3 and ref not in ("U1",):
            f.SetTextAngleDegrees(90)
        polyset(item_poly(f, pcbnew.F_Fab), fill=(210, 0, 0, 255))
    img.save(os.path.join(RENDER, "bestueckungsplan.png"))
    print("Bestueckungsplan -> render/bestueckungsplan.png")


def main():
    os.makedirs(FERT, exist_ok=True)
    err, unc, par = drc()
    if err or unc or par:
        print("ACHTUNG: DRC nicht sauber - vor dem Bestellen klaeren!")
    gerber()
    positions()
    bom()
    druckvorlage()
    renders()
    bestueckungsplan()


if __name__ == "__main__":
    main()
