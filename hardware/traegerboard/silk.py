# -*- coding: utf-8 -*-
"""
Bestueckungsdruck (Siebdruck oben) des Traegerboards, wird von make_pcb.py aufgerufen.

- Referenzen (R1, C1, ...) mittig auf den Bauteilumrissen, Schrift 1,0 mm
- an jedem Stecker: Name und Signal je Pin (Pin 1 ist das eckige Pad und hat ein Dreieck im Footprint)
- Spannungshinweise ("+6 V", "Akku 3S, nur Messung", "nRF 3,3 V"), Lage des DevKit (Antenne, USB)
- Titel und Datum
check() meldet Texte, die Pads, Bohrungen oder den Platinenrand beruehren (Ziel: keine).
"""
import pcbnew

TXT = 1.0          # Schrifthoehe mm (Spezifikation: >= 1,0 mm)
TH = 0.15          # Strichstaerke

# Signalnamen je Pin (kurz, damit sie zwischen die Pins passen)
PIN_LABELS = {
    "J1": {1: "+6V", 2: "GND"},
    "J2": {1: "3V3", 2: "GND", 3: "A", 4: "B"},
    "J3": {1: "3V3", 2: "GND", 3: "SIG"},
    "J4": {1: "3V3", 2: "GND", 3: "A", 4: "B"},
    "J5": {1: "3V3", 2: "GND", 3: "SIG"},
    "J6": {1: "GND", 2: "PWM2", 3: "DIR2", 4: "PWM1", 5: "DIR1"},
    "J7": {1: "3V3", 2: "GND", 3: "EN", 4: "STEP", 5: "DIR", 6: "GATE", 7: "BBSW"},
    "J8": {1: "VBAT", 2: "GND"},
    "J9": {1: "GND", 2: "+6V", 3: "SIG"},
    "J10": {1: "GND", 2: "+6V", 3: "SIG"},
}


def add_text(board, m, txt, x, y, size=TXT, rot=0, justify="center", layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(m.mm(size), m.mm(size)))
    t.SetTextThickness(m.mm(TH if size <= 1.2 else size * 0.15))
    t.SetPosition(m.V(x, y))
    t.SetTextAngleDegrees(rot)
    t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
                       "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[justify])
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    board.Add(t)
    return t


def add_line(board, m, pts, w=0.15, layer=pcbnew.F_SilkS):
    for a, b in zip(pts, pts[1:]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(m.V(*a))
        s.SetEnd(m.V(*b))
        s.SetLayer(layer)
        s.SetWidth(m.mm(w))
        board.Add(s)


def add_poly(board, m, pts, layer=pcbnew.F_SilkS):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_POLY)
    s.SetPolyPoints([m.V(x, y) for x, y in pts])
    s.SetFilled(True)
    s.SetLayer(layer)
    s.SetWidth(m.mm(0.1))
    board.Add(s)


def pin_labels(board, m, ref, side, offset, rot=0, justify=None):
    """Signalnamen neben den Pins eines Steckers. side: Richtung vom Pin weg (L, R, U, D)."""
    for num, lab in PIN_LABELS[ref].items():
        x, y = m.pad_pos(board, ref, str(num))
        dx, dy = {"L": (-offset, 0), "R": (offset, 0), "U": (0, -offset), "D": (0, offset)}[side]
        j = justify or {"L": "right", "R": "left", "U": "center", "D": "center"}[side]
        if rot == 90:
            j = justify or {"U": "left", "D": "right", "L": "center", "R": "center"}[side]
        add_text(board, m, lab, x + dx, y + dy, rot=rot, justify=j)


def references(board, m):
    """Referenz jedes Bauteils mittig auf den Courtyard (Steckverbinder: siehe connectors())."""
    skip = {"U1", "U2", "H1", "H2", "H3", "H4"}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        f = fp.Reference()
        if ref in skip:
            f.SetVisible(False)
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
        c = bb.Centre()
        f.SetLayer(pcbnew.F_SilkS)
        f.SetVisible(True)
        f.SetTextSize(pcbnew.VECTOR2I(m.mm(TXT), m.mm(TXT)))
        f.SetTextThickness(m.mm(TH))
        f.SetPosition(c)
        tall = bb.GetHeight() > bb.GetWidth() * 1.2
        f.SetTextAngleDegrees(90 if tall else 0)
        f.SetKeepUpright(True)
    # Ausnahmen: Referenz neben das Bauteil (Elkos: Minus-Haelfte ist bedruckt)
    for ref, (x, y, rot) in OFFSETS.items():
        fp = board.FindFootprintByReference(ref)
        f = fp.Reference()
        f.SetPosition(m.V(x, y))
        f.SetTextAngleDegrees(rot)


# Referenzen mit fester Lage (x, y, Drehung); alle anderen mittig auf dem Bauteil.
# Steckverbinder: Referenz steht im Namen (connectors()), das Feld wird ausgeblendet.
OFFSETS = {
    "C1": (80.0, 54.0, 0),
    "C3": (20.05, 33.75, 0),
    "C10": (11.5, 15.85, 0),
    "C11": (11.5, 40.25, 0),
    "C5": (59.1, 41.65, 0),
    "C6": (70.5, 41.65, 0),
    "C7": (80.3, 39.6, 90),
    "C12": (79.0, 13.9, 0),
    "U3": (70.4, 38.0, 0),
}
CONN_REFS = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9", "J10"}


def connectors(board, m):
    for ref in CONN_REFS:
        board.FindFootprintByReference(ref).Reference().SetVisible(False)
    # --- linke Kante: je Getriebe Encoder + Lichtschranke nebeneinander, Gruppen durch Linie getrennt ---
    for ref in ("J2", "J3", "J4", "J5"):
        pin_labels(board, m, ref, "R", 2.8)
    add_text(board, m, "J2 ENC_L", 10.5, 9.45, justify="left")
    add_text(board, m, "J3 LB_L", 10.5, 19.1, justify="left")
    add_text(board, m, "J4 ENC_R", 10.5, 30.0, justify="left")
    add_text(board, m, "J5 LB_R", 10.5, 43.3, justify="left")
    add_text(board, m, "GETRIEBE LINKS", 6.6, 23.35, justify="left")
    add_line(board, m, [(0.4, 24.4), (22.0, 24.4)])
    add_text(board, m, "GETRIEBE RECHTS", 6.6, 25.7, justify="left")
    # --- Oberkante links: J8, Signalnamen senkrecht unter den Pins, Hinweis rechts unterhalb ---
    pin_labels(board, m, "J8", "D", 3.0, rot=90)
    add_text(board, m, "J8 AKKU", 25.2, 15.7)
    add_text(board, m, "Akku 3S,", 25.2, 18.3)
    add_text(board, m, "nur Messung", 24.7, 20.0)
    # --- Unterkante links: J6, Signalnamen senkrecht ueber den Pins ---
    pin_labels(board, m, "J6", "U", 3.75, rot=90)
    add_text(board, m, "J6 MDD10A", 25.5, 45.6)
    # --- Turm J7 (Oberkante rechts) ---
    pin_labels(board, m, "J7", "D", 2.8, rot=90)
    add_text(board, m, "J7 TURM", 71.5, 12.0)
    # --- Hoehenservo J10 ---
    pin_labels(board, m, "J10", "L", 1.6)
    add_text(board, m, "J10", 92.6, 5.0)
    add_text(board, m, "HOEHENSERVO", 90.4, 6.7)
    # --- Schaltservo J9 (Unterkante): S / + / - wie auf dem Servostecker ---
    for num, lab in ((3, "S"), (2, "+"), (1, "-")):
        x, y = m.pad_pos(board, "J9", str(num))
        add_text(board, m, lab, x, y - 2.17)
    add_text(board, m, "J9 SCHALTSERVO", 65.0, 48.55)
    # --- Einspeisung J1 ---
    pin_labels(board, m, "J1", "L", 5.8)
    add_text(board, m, "J1 PWR", 90.0, 49.6)
    add_text(board, m, "+6 V UBEC", 90.0, 51.4)


def devkit_and_misc(board, m):
    X0, Y1 = m.X0, m.Y1
    # Antenne (in der kupferfreien Sperrflaeche) und USB-Pfeil
    add_text(board, m, "ESP32 ANTENNE", X0, 1.8)
    add_text(board, m, "kein Kupfer", X0, 3.6)
    add_text(board, m, "ESP32-DevKit", X0 + 4.0, 27.1)
    add_text(board, m, "USB", X0, m.BOARD_H - 3.4)
    add_poly(board, m, [(X0 - 0.8, m.BOARD_H - 2.2), (X0 + 0.8, m.BOARD_H - 2.2), (X0, m.BOARD_H - 1.0)])
    add_text(board, m, "3V3", m.XL + 1.7, Y1 - 1.6, justify="left")
    add_text(board, m, "5V", m.XL + 1.7, m.ypin(19), justify="left")
    # nRF-Modul
    add_text(board, m, "nRF 3,3 V", 74.0, 30.6, size=1.2)
    add_text(board, m, "Modul: SMA nach rechts", 82.0, 32.6)
    add_poly(board, m, [(97.0, 31.8), (97.0, 33.4), (98.4, 32.6)])
    # Titel
    add_text(board, m, "paffee Traegerboard ESP32 Rev B", 82.5, 23.6, size=1.2)
    add_text(board, m, "2026-12-04", 82.5, 25.6)


def check(board, m, margin=0.15):
    """Druck darf keine Pads/Bohrungen beruehren und muss im Platinenumriss bleiben."""
    probs = []
    pads = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            pads.append((fp.GetReference() + "." + p.GetNumber(), bb))
    items = []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.F_SilkS and d.GetClass() == "PCB_TEXT":
            items.append((d.GetText(), d.GetBoundingBox()))
    for fp in board.GetFootprints():
        f = fp.Reference()
        if f.IsVisible() and f.GetLayer() == pcbnew.F_SilkS:
            items.append(("Ref " + fp.GetReference(), f.GetBoundingBox()))
    mg = m.mm(margin)
    for name, bb in items:
        x1, y1 = bb.GetLeft() - mg, bb.GetTop() - mg
        x2, y2 = bb.GetRight() + mg, bb.GetBottom() + mg
        for pname, pb in pads:
            if pb.GetLeft() < x2 and pb.GetRight() > x1 and pb.GetTop() < y2 and pb.GetBottom() > y1:
                probs.append("Druck '%s' beruehrt Pad %s" % (name, pname))
        bx1, by1 = m.unV(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
        bx2, by2 = m.unV(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
        if bx1 < 0.3 or by1 < 0.3 or bx2 > m.BOARD_W - 0.3 or by2 > m.BOARD_H - 0.3:
            probs.append("Druck '%s' zu nah am Rand" % name)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i][1], items[j][1]
            if a.Intersects(b):
                probs.append("Druck '%s' ueberlappt '%s'" % (items[i][0], items[j][0]))
    return probs


def add_silkscreen(board, m):
    references(board, m)
    connectors(board, m)
    devkit_and_misc(board, m)
    return check(board, m)
