# -*- coding: utf-8 -*-
"""
Erzeugt das Layout (traegerboard.kicad_pcb + traegerboard.kicad_pro) aus design.py. Alle Leiterbahnen sind
hier von Hand als Wegpunkte festgelegt (kein Autorouter), damit das Layout aufgeraeumt und nachvollziehbar
bleibt. Aufruf mit dem KiCad-Python:

    "C:/Users/braun/AppData/Local/Programs/KiCad/10.0/bin/python.exe" make_pcb.py

Koordinaten: Platinenkoordinaten in mm, Ursprung = linke obere Ecke, x nach rechts, y nach unten
(wie im KiCad-Editor, Platine liegt bei (OX, OY) auf dem Blatt). Rotation in Grad gegen den Uhrzeigersinn.

Aufbau (Draufsicht, Antenne oben):
  - DevKit in der Mitte-links wie in doku/08: Antenne an der Oberkante (darunter Sperrflaeche ohne Kupfer),
    USB an der Unterkante.
  - Linke Kante: Getriebe links (J2 ENC_L, J3 LB_L) und Getriebe rechts (J4 ENC_R, J5 LB_R), oben links J8 AKKU,
    unten links J6 MDD10A; H1 an der Oberkante neben J2.
  - Rechts: Turm J7 oben, Hoehenservo J10, nRF-Modul (SMA ueber die rechte Kante), unten Einspeisung J1,
    Regler U3, Diode D1, Schaltservo J9.
  - Unter dem DevKit: alle Pull-Widerstaende und die 3,3-V-Schiene (Bauhoehe < 6 mm).
  - Unterseite: durchgehende Massefläche; nur wenige kurze Bahnen (3,3 V zum Turmstecker, MDD-Signale
    GPIO32/33, 5 V zu C3, nRF-SPI), Oberseite: Signale, Versorgung und Massefuellung.
"""
import json
import math
import os
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402

KICAD_SHARE = os.path.normpath(os.path.join(os.path.dirname(sys.executable), "..", "share", "kicad"))
FP_DIR = os.path.join(KICAD_SHARE, "footprints")
LOCAL_FP = os.path.join(HERE, "traegerboard.pretty")
PCB_FILE = os.path.join(HERE, "traegerboard.kicad_pcb")
KICAD_CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
WORK = os.path.join(os.environ.get("TEMP", HERE), "traegerboard_pcb")

OX, OY = 50.0, 40.0           # Lage der Platine auf dem Blatt (nur kosmetisch)
EDGE_W = 0.1

# ---------------------------------------------------------------------------
# Grundmasse
# ---------------------------------------------------------------------------
P = 2.54
X0, Y0 = 44.0, 29.66          # DevKit: Mitte zwischen den Leisten auf Hoehe Pin 10
XL, XR = X0 - 12.7, X0 + 12.7  # linke / rechte Leiste
Y1 = Y0 - 9 * P               # Pin 1 (Antennenende) = 6.8
ANT_OVERHANG = 6.8            # Pin-1-Mitte bis Antennenende (Schaetzung, make_footprints.py)
USB_EDGE = 3.0                # Pin-19-Mitte bis Platinenkante (DevKit-Platine 0,5 mm innen, USB-Buchse ~buendig)
BOARD_W = 100.0
BOARD_H = round(Y1 + 18 * P + USB_EDGE, 3)   # 55.52


def ypin(i):
    return round(Y1 + (i - 1) * P, 3)


def gap(i):
    """y-Mitte der Luecke zwischen Pin i und i+1 (unter Beruecksichtigung ovaler NC-Pads)."""
    return round(Y1 + (i - 0.5) * P, 3)


# nRF-Buchse (Pad 1), Modul nach rechts
NRF_X, NRF_Y = X0 + 18.0, ypin(7)           # 62.0 / 22.04
NA, NB = NRF_X, NRF_X + P                   # Spalten (A: Pins 1,3,5,7; B: 2,4,6,8)


def nrow(k):
    return round(NRF_Y + (k - 1) * P, 3)


NRF_BODY = (NRF_X - 1.6, NRF_Y - 2.1, NRF_X - 1.6 + 41.0, NRF_Y + 13.35)
DK_BODY = (X0 - 14.0, Y1 - ANT_OVERHANG, X0 + 14.0, ypin(19) + 2.5)
ANT_KEEPOUT = (X0 - 11.0, 0.0, X0 + 11.0, Y1 - 1.2)   # unter der PCB-Antenne (beide Lagen kupferfrei)
USB_CENTER = (X0, BOARD_H)
# H1 sitzt an der Oberkante rechts neben J2 (die linke Kante ist mit den vier Sensorsteckern belegt),
# H3 in der Ecke unten links (etwas tiefer als H4, damit J5 darueber passt).
HOLES = {"H1": (13.5, 4.4), "H2": (BOARD_W - 3.5, 3.5), "H3": (3.5, 52.3), "H4": (BOARD_W - 3.5, BOARD_H - 3.5)}
HOLE_KEEPOUT_R = 3.2          # Kupfer- und Bauteilfreiheit um M3 (Schraubenkopf 5,5 mm)

# ---------------------------------------------------------------------------
# PLACEMENT: ref -> (x, y, rot). Ursprung der Bibliotheks-Footprints = Pad 1.
# ---------------------------------------------------------------------------
PE = 3.8                      # Abstand Stiftreihe XH zur Platinenkante
LX = 34.2                     # linke Widerstaende unter dem DevKit: Pad 1 (am GPIO)
RAIL_X = X0 - 0.8             # 3,3-V-Schiene unter dem DevKit (43.2)
BUS_X = (44.65, 45.25, 45.85)  # Kanal unter dem DevKit fuer GPIO15, GPIO2, GPIO0 (zum Turmstecker)
RX_PU = X0 + 9.36             # rechte Pull-ups P10.16: Pad 1 (53.36), Pad 2 auf der 3,3-V-Schiene
RX_PD = X0 + 9.85             # rechte Pull-downs P15.24: Pad 1 (53.85), Pad 2 (38.61)

PLACEMENT = {
    "U1": (X0, Y0, 0),
    "U2": (NRF_X, NRF_Y, 0),
    # --- Oberkante links: J8 AKKU; Pins steigen nach links ---
    "J8": (26.1, PE, 180),
    # --- linke Kante, oben -> unten: Getriebe links (J2 ENC_L, J3 LB_L), Getriebe rechts (J4 ENC_R, J5 LB_R) ---
    # alle gleich ausgerichtet (Pin 1 = 3V3 oben); zwischen den Gruppen Trennlinie und Gruppenname im Druck
    "J2": (PE, 3.2, 270),             # Pin-1-Marke im Druck 0,35 mm von der Oberkante
    "J3": (PE, 16.6, 270),
    "J4": (PE, 27.5, 270),
    "J5": (PE, 40.9, 270),
    # --- Unterkante links: J6 MDD10A, Pin 1 (GND) rechts, Pin 5 (DIR1) links ---
    "J6": (20.3, 52.45, 180),
    # --- rechts oben: J7 TURM (Nordkante), J10 Hoehenservo (rechte Kante) ---
    "J7": (81.0, PE, 180),            # Pin 1 rechts (3V3), Pin 7 links (BB_SW)
    "J10": (BOARD_W - 3.8, 11.0, 0),  # Pin 1 GND oben, 2 +6V, 3 SIG unten
    "R4": (88.0, 20.6, 90),
    "C12": (76.5, 11.5, 0),
    # --- rechts unten: Regler, Diode, Schaltservo, Einspeisung ---
    "U3": (61.5, 39.5, 0),            # LF33CV: 1 IN links, 2 GND, 3 OUT rechts, Lasche oben (zum Modul)
    "C5": (61.5, 43.5, 270),
    "C6": (67.5, 43.5, 270),
    "C7": (74.75, 39.6, 0),
    "C8": (67.6, 26.5, 0),
    "J9": (66.58, BOARD_H - 3.0, 270),  # Pin 1 GND rechts, 2 +6V, 3 SIG links
    "D1": (73.0, 52.6, 90),           # Kathode unten (5V), Anode oben
    "C1": (80.0, 50.0, 90),           # Plus unten
    "C2": (96.0, 35.2, 180),
    "J1": (94.0, 45.0, 90),           # Draht von rechts, Pin 1 (+6V) unten, Pin 2 (GND) oben
    # --- 5V-Pin: C4 links neben dem 5V-Pin, Elko C3 zwischen den Leitungen zu J4 und J5 ---
    "C3": (21.8, 39.5, 180),          # Plus rechts; 5 V kommt unten von C4
    "C4": (25.0, 53.0, 90),
    # --- Akkuteiler ---
    "R14": (20.6, 12.0, 0),
    "R15": (LX, ypin(3), 0),
    "C9": (LX, 8.8, 0),
    # --- unter dem DevKit links (Pad 1 am GPIO, Pad 2 an 3V3-Schiene bzw. GND) ---
    "R11": (LX, 14.88, 0),
    "R12": (LX, 17.88, 0),
    "R13": (LX, 20.88, 0),
    "R2": (LX, ypin(8), 0),
    "R3": (LX, 44.66, 0),
    "R1": (35.5, ypin(13), 90),       # Pull-down GPIO12, senkrecht, Pad 1 4,2 mm vom Pin
    # --- unter dem DevKit rechts (Pull-ups ueberbruecken den Kanal BUS_X bis zur 3V3-Schiene) ---
    "R5": (X0 + 9.8, ypin(3), 180),
    "R8": (RX_PU, ypin(10), 180),
    "R9": (RX_PD, 32.66, 180),
    "R10": (RX_PU, 35.66, 180),
    "R7": (RX_PU, 38.66, 180),
    "R6": (RX_PD, 41.66, 180),
    # --- links neben dem DevKit ---
    "C10": (8.5, 13.65, 0),            # zwischen J2 und J3
    "C11": (8.5, 37.95, 0),           # zwischen J4 und J5
    # --- Befestigung ---
    "H1": HOLES["H1"] + (0,), "H2": HOLES["H2"] + (0,), "H3": HOLES["H3"] + (0,), "H4": HOLES["H4"] + (0,),
}

# Bauhoehen (mm) fuer die Hoehenpruefungen
HEIGHT = {"Resistor_THT": 2.5, "C_Disc": 5.0, "CP_Radial_D5": 11.0, "CP_Radial_D6": 11.0, "CP_Radial_D8": 12.0,
          "CP_Radial_D10": 20.0, "TO-220": 16.0, "D_DO-41": 2.7, "JST_XH": 9.8, "PinHeader": 8.5,
          "TerminalBlock": 10.0, "MountingHole": 0.0, "ESP32_DevKit": 9.0, "nRF24L01": 9.0}


def part_height(fpid):
    for k, h in HEIGHT.items():
        if k in fpid:
            return h
    return 20.0


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------
def mm(v):
    return int(round(v * 1e6))


def V(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def unV(v):
    return (round(v.x / 1e6 - OX, 4), round(v.y / 1e6 - OY, 4))


def load_fp(fpid):
    lib, name = fpid.split(":", 1)
    path = LOCAL_FP if lib == "traegerboard" else os.path.join(FP_DIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("Footprint fehlt: " + fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def chain(pts):
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        ch.Append(V(x, y))
    ch.SetClosed(True)
    return ch


def rect_pts(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def circle_pts(cx, cy, r, n=32):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def symbol_info():
    """Datasheet-Feld und Pinnamen der Schaltplansymbole (Feldgleichheit Schaltplan/Platine, NC-Netznamen)."""
    import make_sch
    info = {}
    for part in design.PARTS:
        lib, name = part["symbol"].split(":", 1)
        node = make_sch.flatten(lib, name)
        pins, _ = make_sch.sym_geometry(node)
        info[part["ref"]] = (make_sch.lib_prop(node, "Datasheet"), {pn["num"]: pn["name"] for pn in pins})
    return info


def nc_netname(ref, padnum, pinname):
    return "unconnected-(%s-%s-Pad%s)" % (ref, pinname, padnum)


# ---------------------------------------------------------------------------
# Platine
# ---------------------------------------------------------------------------
def build_board():
    board = pcbnew.NewBoard(PCB_FILE)
    board.SetCopperLayerCount(2)
    netmap = {}
    syminfo = symbol_info()
    for name in sorted(design.NETS):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netmap[name] = ni
    padnet = design.pad_net_map()
    for ref, num in design.NC:
        name = nc_netname(ref, num, syminfo[ref][1][num])
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netmap[name] = ni
        padnet[(ref, num)] = name
    for part in design.PARTS:
        ref = part["ref"]
        fp = load_fp(part["footprint"])
        fp.SetReference(ref)
        fp.SetValue(part["value"])
        for fld in fp.GetFields():
            if fld.GetName() == "Datasheet":
                fld.SetText(syminfo[ref][0])
            elif fld.GetName() == "Description":
                fld.SetText(part["description"])
        board.Add(fp)
        x, y, rot = PLACEMENT[ref]
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            net = padnet.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(netmap[net])
        # Referenz und Wert nur auf F.Fab (eigener Bestueckungsdruck in silkscreen())
        fp.Reference().SetLayer(pcbnew.F_Fab)
        fp.Value().SetLayer(pcbnew.F_Fab)
        fp.Value().SetVisible(False)
    tb = board.GetTitleBlock()
    tb.SetTitle(design.TITLE)
    tb.SetRevision(design.REV)
    tb.SetDate(design.DATE)
    tb.SetCompany("paffee - RC-Panzer")
    tb.SetComment(0, "Erzeugt mit make_pcb.py aus design.py - Aenderungen von Hand werden ueberschrieben")
    tb.SetComment(1, "Druckvorlage: in Originalgroesse (100 %) drucken, Kontrollmass 50 mm nachmessen")
    # Kontrollmass 50 mm auf F.Fab unter der Platine (nur fuer die 1:1-Druckvorlage, nicht in den Gerbern)
    yb = BOARD_H + 4.0
    for (x1, y1, x2, y2) in ((0, yb, 50, yb), (0, yb - 1, 0, yb + 1), (50, yb - 1, 50, yb + 1)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x1, y1))
        s.SetEnd(V(x2, y2))
        s.SetLayer(pcbnew.F_Fab)
        s.SetWidth(mm(0.2))
        board.Add(s)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("Kontrollmass 50 mm - Ausdruck in 100 % (ohne Seitenanpassung)")
    t.SetLayer(pcbnew.F_Fab)
    t.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
    t.SetTextThickness(mm(0.2))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetPosition(V(52.0, yb))
    board.Add(t)
    e = EDGE_W / 2.0
    corners = [(e, e), (BOARD_W - e, e), (BOARD_W - e, BOARD_H - e), (e, BOARD_H - e)]
    for i in range(4):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*corners[i]))
        s.SetEnd(V(*corners[(i + 1) % 4]))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(EDGE_W))
        board.Add(s)
    return board, netmap


def setup_rules(board):
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(design.BOARD_RULES["thickness_mm"]))
    ds.m_MinClearance = mm(0.2)
    ds.m_TrackMinWidth = mm(0.25)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_ViasMinAnnularWidth = mm(0.15)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_HoleToHoleMin = mm(0.5)
    ds.m_HoleClearance = mm(0.25)
    ds.m_CopperEdgeClearance = mm(design.BOARD_RULES["copper_to_edge_mm"])
    ds.m_MinSilkTextHeight = mm(1.0)
    ds.m_MinSilkTextThickness = mm(0.15)
    ds.m_SilkClearance = mm(0.1)
    ds.m_SolderMaskExpansion = mm(0.05)
    ds.m_SolderMaskMinWidth = mm(0.0)
    ds.m_MinResolvedSpokes = 1
    ds.SetAuxOrigin(V(0.0, BOARD_H))          # Positionsdatei: Ursprung linke untere Platinenecke
    ns = ds.m_NetSettings
    default = ns.GetDefaultNetclass()
    default.SetTrackWidth(mm(0.3))
    default.SetClearance(mm(0.25))
    default.SetViaDiameter(mm(0.8))
    default.SetViaDrill(mm(0.4))
    for cname in sorted(design.NETCLASSES):
        c = design.NETCLASSES[cname]
        nc = pcbnew.NETCLASS(cname)
        nc.SetTrackWidth(mm(c["width"]))
        nc.SetClearance(mm(c["clearance"]))
        nc.SetViaDiameter(mm(0.8))
        nc.SetViaDrill(mm(0.4))
        nc.SetDescription(c["note"])
        ns.SetNetclass(cname, nc)
        for net in c["nets"]:
            ns.SetNetclassPatternAssignment(net, cname)
    ns.RecomputeEffectiveNetclasses()
    tw = ds.m_TrackWidthList
    tw.clear()
    tw.append(0)
    for w in (0.3, 0.5, 0.8, 1.5):
        tw.append(mm(w))


def add_rule_area(board, name, pts, layers=("F", "B"), tracks=True, vias=True, pads=False, pour=True,
                  footprints=False):
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for ly in layers:
        ls.AddLayer(pcbnew.F_Cu if ly == "F" else pcbnew.B_Cu)
    zone.SetLayerSet(ls)
    zone.SetZoneName(name)
    zone.SetDoNotAllowTracks(tracks)
    zone.SetDoNotAllowVias(vias)
    zone.SetDoNotAllowPads(pads)
    zone.SetDoNotAllowZoneFills(pour)
    zone.SetDoNotAllowFootprints(footprints)
    zone.Outline().RemoveAllContours()
    zone.Outline().AddOutline(chain(pts))
    board.Add(zone)
    return zone


def add_keepouts(board):
    for ref, (x, y) in sorted(HOLES.items()):
        add_rule_area(board, "Sperre " + ref, circle_pts(x, y, HOLE_KEEPOUT_R, 48))
    add_rule_area(board, "Antenne ESP32: kein Kupfer", rect_pts(*ANT_KEEPOUT), pads=True)


def add_gnd_zone(board, netmap, layer, prio=0):
    zone = pcbnew.ZONE(board)
    zone.SetLayer(layer)
    zone.SetNet(netmap["GND"])
    zone.SetZoneName("GND oben" if layer == pcbnew.F_Cu else "GND unten")
    zone.SetAssignedPriority(prio)
    zone.Outline().RemoveAllContours()
    zone.Outline().AddOutline(chain(rect_pts(0, 0, BOARD_W, BOARD_H)))
    zone.SetMinThickness(mm(0.3))
    zone.SetLocalClearance(mm(0.3))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    zone.SetThermalReliefGap(mm(0.4))
    zone.SetThermalReliefSpokeWidth(mm(0.5))
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(zone)
    return zone


def fill_zones(board):
    board.BuildConnectivity()
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.BuildConnectivity()


def pad_pos(board, ref, num):
    fp = board.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() == num:
            return unV(pad.GetPosition())
    raise KeyError("%s.%s" % (ref, num))


# ---------------------------------------------------------------------------
# Leiterbahnen: Wegpunkte. Punkte sind (x, y) oder "ref.pad"; "V" = Durchkontaktierung (Lagenwechsel).
# ---------------------------------------------------------------------------
def net_width(net):
    for c in design.NETCLASSES.values():
        if net in c["nets"]:
            return c["width"]
    return 0.3


ROUTES = []


def route(net, *pts, w=None, layer="F"):
    ROUTES.append((net, w or net_width(net), layer, list(pts)))


def build_routes(board, netmap):
    n_via = 0
    for net, w, layer, pts in ROUTES:
        ly = pcbnew.F_Cu if layer == "F" else pcbnew.B_Cu
        prev = None
        for p in pts:
            if p == "V":
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(V(*prev))
                v.SetWidth(mm(0.8))
                v.SetDrill(mm(0.4))
                v.SetNet(netmap[net])
                board.Add(v)
                n_via += 1
                ly = pcbnew.B_Cu if ly == pcbnew.F_Cu else pcbnew.F_Cu
                continue
            q = pad_pos(board, *p.split(".")) if isinstance(p, str) else p
            if prev is not None and q != prev:
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(V(*prev))
                t.SetEnd(V(*q))
                t.SetWidth(mm(w))
                t.SetLayer(ly)
                t.SetNet(netmap[net])
                board.Add(t)
            prev = q
    return n_via


# ---------------------------------------------------------------------------
# Pruefungen der Platzierung
# ---------------------------------------------------------------------------
def bbox_mm(poly):
    bb = poly.BBox()
    return (bb.GetLeft() / 1e6 - OX, bb.GetTop() / 1e6 - OY, bb.GetRight() / 1e6 - OX, bb.GetBottom() / 1e6 - OY)


def rect_gap(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def check_placement(board):
    probs = []
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    polys = {r: fp.GetCourtyard(pcbnew.F_CrtYd) for r, fp in fps.items()}
    refs = sorted(polys)
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            pa, pb = polys[a], polys[b]
            if not pa.OutlineCount() or not pb.OutlineCount():
                continue
            t = pa.CloneDropTriangulation()
            t.BooleanIntersection(pb)
            if t.OutlineCount() and t.Area() > 1e10:
                probs.append("Courtyard-Ueberlappung %s / %s" % (a, b))
    for ref in refs:
        if ref.startswith("H") or not polys[ref].OutlineCount():
            continue
        r = bbox_mm(polys[ref])
        h = part_height(design.PARTS_BY_REF[ref]["footprint"])
        for name, body in (("DevKit", DK_BODY), ("nRF-Modul", NRF_BODY)):
            if ref in ("U1", "U2"):
                continue
            inside = rect_gap(r, body) == 0.0
            if inside and h > 6.0:
                probs.append("%s (%.0f mm hoch) liegt unter dem %s" % (ref, h, name))
        # USB-Ende: im Umkreis 15 mm nur Bauteile < 5 mm
        d = rect_gap(r, (USB_CENTER[0], USB_CENTER[1], USB_CENTER[0], USB_CENTER[1]))
        if d < 15.0 and h > 5.0 and ref != "U1":
            probs.append("%s (%.0f mm hoch) nur %.1f mm vom USB-Ende" % (ref, h, d))
        if rect_gap(r, ANT_KEEPOUT) == 0.0 and ref != "U1":
            probs.append("%s in der Antennen-Sperrflaeche" % ref)
        for hr, (hx, hy) in HOLES.items():
            if hr != ref and polys[ref].Collide(V(hx, hy), mm(HOLE_KEEPOUT_R)):
                probs.append("%s im Freiraum von %s" % (ref, hr))
    return probs


def run_drc(path_out, parity=False):
    args = [KICAD_CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", path_out]
    if parity:
        args.append("--schematic-parity")
    subprocess.run(args + [PCB_FILE], capture_output=True, text=True)
    with open(path_out, encoding="utf-8") as fh:
        return json.load(fh)


def debug_png(board, path):
    """Schnellansicht fuer die Entwicklung: Pads, Courtyards, Bahnen (oben rot, unten blau)."""
    from PIL import Image, ImageDraw
    S = 16.0
    img = Image.new("RGB", (int(BOARD_W * S) + 20, int(BOARD_H * S) + 20), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")

    def T(x, y):
        return (10 + x * S, 10 + y * S)

    def poly(ps, **kw):
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [T(*unV(o.CPoint(k))) for k in range(o.PointCount())]
            if len(pts) > 2:
                d.polygon(pts, **kw)
    d.rectangle([T(0, 0), T(BOARD_W, BOARD_H)], outline=(0, 0, 0))
    for r in (DK_BODY, NRF_BODY, ANT_KEEPOUT):
        d.rectangle([T(r[0], r[1]), T(r[2], r[3])], outline=(160, 160, 160))
    for fp in board.GetFootprints():
        poly(fp.GetCourtyard(pcbnew.F_CrtYd), outline=(0, 150, 0))
        for pad in fp.Pads():
            ps = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, mm(0.01), pcbnew.ERROR_INSIDE)
            poly(ps, fill=(200, 160, 60, 255))
        x, y = unV(fp.GetPosition())
        d.text(T(x + 0.5, y - 1.5), fp.GetReference(), fill=(0, 0, 0))
    def silk_item(it):
        ps = pcbnew.SHAPE_POLY_SET()
        if it.GetClass() in ("PCB_TEXT", "PCB_FIELD"):
            it.TransformTextToPolySet(ps, 0, mm(0.01), pcbnew.ERROR_INSIDE)
        else:
            it.TransformShapeToPolygon(ps, pcbnew.F_SilkS, 0, mm(0.01), pcbnew.ERROR_INSIDE)
        poly(ps, fill=(120, 0, 160, 255))
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                silk_item(g)
        if fp.Reference().IsVisible() and fp.Reference().GetLayer() == pcbnew.F_SilkS:
            silk_item(fp.Reference())
    for g in board.GetDrawings():
        if g.GetLayer() == pcbnew.F_SilkS:
            silk_item(g)
    for t in board.GetTracks():
        col = (220, 0, 0, 160) if t.GetLayer() == pcbnew.F_Cu else (0, 0, 220, 160)
        if t.GetClass() == "PCB_VIA":
            x, y = unV(t.GetPosition())
            d.ellipse([T(x - 0.4, y - 0.4), T(x + 0.4, y + 0.4)], fill=(0, 0, 0))
        else:
            d.line([T(*unV(t.GetStart())), T(*unV(t.GetEnd()))], fill=col, width=max(1, int(t.GetWidth() / 1e6 * S)))
    img.save(path)


def main():
    os.makedirs(WORK, exist_ok=True)
    pcbnew.KIID.SeedGenerator(20261204)
    board, netmap = build_board()
    setup_rules(board)
    add_keepouts(board)
    import routes  # noqa: F401  (fuellt ROUTES)
    routes.define(sys.modules[__name__])
    n_via = build_routes(board, netmap)
    add_gnd_zone(board, netmap, pcbnew.B_Cu)
    add_gnd_zone(board, netmap, pcbnew.F_Cu)
    for msg in check_placement(board):
        print("PLATZIERUNG:", msg)
    import silk
    for msg in silk.add_silkscreen(board, sys.modules[__name__]):
        print("DRUCK:", msg)
    pcbnew.SaveBoard(PCB_FILE, board)
    board = pcbnew.LoadBoard(PCB_FILE)
    fill_zones(board)
    pcbnew.SaveBoard(PCB_FILE, board)
    debug_png(board, os.path.join(WORK, "debug.png"))
    print("Vias (Signal/Versorgung):", n_via)
    if "--drc" in sys.argv:
        drc = run_drc(os.path.join(WORK, "drc.json"))
        for v in drc["violations"]:
            its = "; ".join("%s @(%.2f,%.2f)" % (i["description"][:60], i["pos"]["x"] - OX, i["pos"]["y"] - OY)
                            for i in v["items"])
            print("DRC %s %s: %s" % (v["severity"], v["type"], its))
        print("DRC: %d Verletzungen, %d nicht verbunden" % (len(drc["violations"]), len(drc["unconnected_items"])))
        for u in drc["unconnected_items"]:
            print("  offen:", "; ".join("%s @(%.2f,%.2f)" % (i["description"][:50], i["pos"]["x"] - OX,
                                                             i["pos"]["y"] - OY) for i in u["items"]))
    print("geschrieben:", PCB_FILE)


if __name__ == "__main__":
    main()
