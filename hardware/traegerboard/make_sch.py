# -*- coding: utf-8 -*-
"""
paffee Traegerboard ESP32 Rev B - Schaltplan-Generator.

Erzeugt traegerboard.kicad_sch (KiCad 10, ein Blatt A3) aus design.py:
  - lib_symbols: alle verwendeten Symbole, eingebettet aus den KiCad-10-Bibliotheken bzw. traegerboard.kicad_sym
  - je Bauteil aus design.PARTS eine Symbolinstanz (Reference, Value, Footprint wie in design.py)
  - jeder Pin bekommt einen kurzen Draht und ein globales Netzlabel (Name = Netzname aus design.NETS)
    bzw. ein GND-Symbol; unbeschaltete DevKit-Pins (design.NC) ein No-Connect-Kreuz
  - PWR_FLAG an den Netzen aus design.ERC_PWR_FLAG_NETS
  - Bloecke mit Rahmen, Titel und kurzen Hinweisen; GPIO-Tabelle

Aufruf mit beliebigem Python 3:  python make_sch.py
Pruefung (ERC, Netzliste gegen design.py, PDF): python check_sch.py
Deterministisch: UUIDs per uuid5 aus festen Schluesseln, keine Zeitstempel.
"""
import math
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402

OUT_SCH = os.path.join(HERE, "traegerboard.kicad_sch")
OUT_PRO = os.path.join(HERE, "traegerboard.kicad_pro")
LOCAL_SYM = os.path.join(HERE, "traegerboard.kicad_sym")
PROJECT = "traegerboard"

TITLE = design.TITLE
REV = design.REV
DATE = design.DATE
PAPER = "A3"
PAPER_MM = (420.0, 297.0)


def _find_sym_dir():
    cands = [os.environ.get("KICAD10_SYMBOL_DIR", "")]
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        cands.append(os.path.join(la, "Programs", "KiCad", "10.0", "share", "kicad", "symbols"))
    cands += [r"C:\Program Files\KiCad\10.0\share\kicad\symbols", "/usr/share/kicad/symbols",
              "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "Device.kicad_sym")):
            return c
    sys.exit("KiCad-10-Symbolbibliothek nicht gefunden; KICAD10_SYMBOL_DIR setzen")


SYM_DIR = _find_sym_dir()

IN_BOM_FORCE = set()

_NS = uuid.UUID("6b1d3f0e-2f4c-4d7a-9a51-7472616567b2")


def uid(*key):
    return str(uuid.uuid5(_NS, "/".join(str(k) for k in key)))


ROOT_UUID = uid("root")

# ---------------------------------------------------------------------------
# S-Ausdruecke
# ---------------------------------------------------------------------------


class Q(str):
    """String, der in Anfuehrungszeichen geschrieben wird (Inhalt bereits escaped)."""


def q(s):
    return Q(s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n"))


_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()"]+')


def parse(txt):
    stack = [[]]
    for t in _TOK.findall(txt):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        elif t.startswith('"'):
            stack[-1].append(Q(t[1:-1]))
        else:
            stack[-1].append(t)
    return stack[0][0]


def num(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _atom(v):
    if isinstance(v, Q):
        return '"' + v + '"'
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return num(v)
    return str(v)


def flat(node):
    if not isinstance(node, list):
        return _atom(node)
    return "(" + " ".join(flat(c) for c in node) + ")"


def ser(node, ind=0):
    f = flat(node)
    if len(f) <= 72 or node[0] == "pts" or not any(isinstance(c, list) for c in node):
        return "\t" * ind + f
    i = 0
    head = []
    while i < len(node) and not isinstance(node[i], list):
        head.append(_atom(node[i]))
        i += 1
    lines = ["\t" * ind + "(" + " ".join(head)]
    for c in node[i:]:
        lines.append(ser(c, ind + 1) if isinstance(c, list) else "\t" * (ind + 1) + _atom(c))
    lines.append("\t" * ind + ")")
    return "\n".join(lines)


def child(node, head):
    for c in node:
        if isinstance(c, list) and c and c[0] == head:
            return c
    return None


def children(node, head):
    return [c for c in node if isinstance(c, list) and c and c[0] == head]


# ---------------------------------------------------------------------------
# Symbolbibliotheken
# ---------------------------------------------------------------------------
_LIBS = {}


def lib_syms(lib):
    if lib not in _LIBS:
        path = LOCAL_SYM if lib == "traegerboard" else os.path.join(SYM_DIR, lib + ".kicad_sym")
        with open(path, encoding="utf-8") as fh:
            root = parse(fh.read())
        _LIBS[lib] = {str(e[1]): e for e in root[1:] if isinstance(e, list) and e and e[0] == "symbol"}
    return _LIBS[lib]


def flatten(lib, name):
    """Symbol wie im Schaltplan-Cache: Name 'lib:name', 'extends' aufgeloest."""
    s = lib_syms(lib)[name]
    ext = child(s, "extends")
    if not ext:
        return ["symbol", Q("%s:%s" % (lib, name))] + s[2:]
    pname = str(ext[1])
    pnode = flatten(lib, pname)
    header = [x for x in pnode[2:]
              if not (isinstance(x, list) and x and x[0] in ("property", "symbol", "embedded_fonts"))]
    dprops = children(s, "property")
    dnames = {str(p[1]) for p in dprops}
    pprops = [p for p in children(pnode, "property") if str(p[1]) not in dnames]
    units = []
    for un in children(pnode, "symbol"):
        uname = str(un[1])
        assert uname.startswith(pname + "_"), uname
        units.append(["symbol", Q(name + uname[len(pname):])] + un[2:])
    return ["symbol", Q("%s:%s" % (lib, name))] + header + dprops + pprops + units + [["embedded_fonts", "no"]]


def _f(x):
    return float(x)


def sym_geometry(node):
    """Pins und Grafikpunkte (Einheit 0/1, Koerperstil 0/1) eines aufgeloesten Symbols, Bibliothekskoordinaten (y nach oben)."""
    pins, pts = [], []
    for un in children(node, "symbol"):
        m = re.match(r".*_(\d+)_(\d+)$", str(un[1]))
        if not m or int(m.group(1)) not in (0, 1) or int(m.group(2)) not in (0, 1):
            continue
        for gr in un[2:]:
            if not isinstance(gr, list):
                continue
            h = gr[0]
            if h == "pin":
                at = child(gr, "at")
                ln = _f(child(gr, "length")[1])
                pins.append({
                    "type": gr[1], "num": str(child(gr, "number")[1]), "name": str(child(gr, "name")[1]),
                    "x": _f(at[1]), "y": _f(at[2]), "a": int(round(_f(at[3]))) % 360, "len": ln})
            elif h == "rectangle":
                for k in ("start", "end"):
                    c = child(gr, k)
                    pts.append((_f(c[1]), _f(c[2])))
            elif h in ("polyline", "bezier"):
                for c in children(child(gr, "pts"), "xy"):
                    pts.append((_f(c[1]), _f(c[2])))
            elif h == "circle":
                c = child(gr, "center")
                r = _f(child(gr, "radius")[1])
                pts += [(_f(c[1]) - r, _f(c[2]) - r), (_f(c[1]) + r, _f(c[2]) + r)]
            elif h == "arc":
                for k in ("start", "mid", "end"):
                    c = child(gr, k)
                    if c:
                        pts.append((_f(c[1]), _f(c[2])))
    return pins, pts


def lib_flags(node):
    """exclude_from_sim/in_bom/on_board/in_pos_files des Bibliothekssymbols (Vorgabe fuer die Instanz)."""
    out = {}
    for k, dflt in (("exclude_from_sim", "no"), ("in_bom", "yes"), ("on_board", "yes"), ("in_pos_files", "yes")):
        c = child(node, k)
        out[k] = str(c[1]) if c else dflt
    return out


def lib_prop(node, name):
    for p in children(node, "property"):
        if str(p[1]) == name:
            return str(p[2])
    return ""


# ---------------------------------------------------------------------------
# Geometrie: Raster 1,27 mm, Bibliothek y nach oben, Blatt y nach unten
# ---------------------------------------------------------------------------
G = 1.27
STUB = 2            # Drahtstummel in Rastereinheiten (2,54 mm)
FONT = 1.27
CHAR_W = 0.87       # mittlere Zeichenbreite / Schrifthoehe (KiCad-Strichschrift, geschaetzt)

# (x1, y1, x2, y2): sx = x1*px + y1*py, sy = x2*px + y2*py (wie KiCad TRANSFORM)
ROT = {0: (1, 0, 0, -1), 90: (0, -1, -1, 0), 180: (-1, 0, 0, 1), 270: (0, 1, 1, 0)}
MIRROR = {"x": (1, 0, 0, 1), "y": (-1, 0, 0, -1)}   # nur zusammen mit Drehung 0 verwendet
DIRS = {(1, 0): "R", (-1, 0): "L", (0, -1): "U", (0, 1): "D"}
DVEC = {v: k for k, v in DIRS.items()}


def tmat(rot, mirror):
    if mirror:
        assert rot == 0
        return MIRROR[mirror]
    return ROT[rot]


def tr(m, px, py):
    return (m[0] * px + m[1] * py, m[2] * px + m[3] * py)


def gu(v):
    """mm -> Rastereinheiten, muss exakt auf dem 1,27-mm-Raster liegen."""
    r = int(round(v / G))
    if abs(r * G - v) > 1e-6:
        raise ValueError("nicht auf Raster: %r" % v)
    return r


def mm(n):
    return n * G


def tw(s, size=FONT):
    return len(s) * size * CHAR_W


def fw(s, size=FONT):
    """Breite von Feldtexten (Werte mit Ziffern/Kleinbuchstaben sind breiter als Labeltexte)."""
    return len(s) * size * 1.0


def label_len(s):
    return tw(s) + 2.0


def rot_for_dir(d):
    """Drehung des GND-Symbols (Spitze in Bibliothek nach -y), damit es in Richtung d zeigt."""
    for r in (0, 90, 180, 270):
        v = tr(ROT[r], 0, -1)
        if DIRS[(int(round(v[0])), int(round(v[1])))] == d:
            return r
    raise ValueError(d)


PADNET = design.pad_net_map()
NCSET = set(design.NC)
FLAG_NETS = list(design.ERC_PWR_FLAG_NETS)


class BBox:
    def __init__(self):
        self.x0 = self.y0 = math.inf
        self.x1 = self.y1 = -math.inf

    def add(self, x0, y0, x1=None, y1=None):
        if x1 is None:
            x1, y1 = x0, y0
        self.x0 = min(self.x0, x0, x1)
        self.y0 = min(self.y0, y0, y1)
        self.x1 = max(self.x1, x0, x1)
        self.y1 = max(self.y1, y0, y1)

    def text(self, cx, cy, s, size=FONT):
        w = fw(s, size)
        self.add(cx - w / 2, cy - size * 0.6, cx + w / 2, cy + size * 0.6)


# ---------------------------------------------------------------------------
# Layout-Elemente
# ---------------------------------------------------------------------------
class Item:
    """Basisklasse: relative Geometrie in mm (Ursprung des Elements), Platzierung auf dem Raster."""
    ox = oy = 0   # Ursprung in Rastereinheiten nach place()

    def size(self):
        b = self.bbox
        return (b.x1 - b.x0 + G, b.y1 - b.y0 + G)

    def place(self, x, y):
        self.ox = int(math.ceil((x - self.bbox.x0) / G - 1e-9))
        self.oy = int(math.ceil((y - self.bbox.y0) / G - 1e-9))


class Conn:
    """Sammelt die Anschlussgrafik (Draehte, Labels, GND, NC, Junctions, PWR_FLAG) relativ zum Ursprung."""

    def __init__(self, key):
        self.key = key
        self.wires, self.labels, self.gnds, self.ncs, self.juncs, self.flags = [], [], [], [], [], []
        self.bbox = BBox()

    def wire(self, a, b):
        self.wires.append((a, b))
        self.bbox.add(mm(a[0]), mm(a[1]), mm(b[0]), mm(b[1]))

    def label(self, net, p, d):
        ang = {"R": 0, "L": 180}.get(d, 0)
        self.labels.append((net, p, ang))
        x, y = mm(p[0]), mm(p[1])
        ln = label_len(net)
        if ang == 0:
            self.bbox.add(x, y - 1.4, x + ln, y + 1.4)
        else:
            self.bbox.add(x - ln, y - 1.4, x, y + 1.4)

    def gnd(self, p, d):
        self.gnds.append((p, d))
        x, y = mm(p[0]), mm(p[1])
        if d == "D":
            self.bbox.add(x - 1.8, y, x + 1.8, y + 4.6)
        elif d == "U":
            self.bbox.add(x - 1.8, y - 4.6, x + 1.8, y)
        elif d == "L":
            self.bbox.add(x - 3.2 - tw("GND"), y - 1.4, x, y + 1.4)
        else:
            self.bbox.add(x, y - 1.4, x + 3.2 + tw("GND"), y + 1.4)

    def flag(self, p):
        self.flags.append(p)
        x, y = mm(p[0]), mm(p[1])
        self.bbox.add(x - 1.3, y - 3.0, x + 1.3, y)
        self.bbox.text(x, y - 3.81, "PWR_FLAG")

    def connect(self, net, p, d, multi):
        """Netzanschluss am Stummelende p (Richtung d vom Bauteil weg)."""
        if net == "GND":
            if multi and d in ("L", "R"):
                self.gnd(p, d)
            else:
                self.gnd(p, "U" if d == "U" else "D")
        else:
            self.label(net, p, d)


class Part(Item):
    def __init__(self, ref, want=None, rot=None, mirror=None, fields="tb"):
        self.ref = ref
        self.p = design.PARTS_BY_REF[ref]
        self.lib_id = self.p["symbol"]
        lib, name = self.lib_id.split(":", 1)
        self.node = flatten(lib, name)
        self.lpins, self.lpts = sym_geometry(self.node)
        self.mirror = mirror
        if mirror:
            rot = 0
        elif rot is None:
            rot = self._choose_rot(want or {})
        self.rot = rot
        self.m = tmat(rot, mirror)
        self.fields = fields
        self.c = Conn(ref)
        self._build()

    def _pin_dir(self, lp, m):
        a = math.radians(lp["a"])
        dx, dy = int(round(math.cos(a))), int(round(math.sin(a)))
        v = tr(m, -dx, -dy)
        return DIRS[(int(round(v[0])), int(round(v[1])))]

    def _choose_rot(self, want):
        for r in (0, 90, 180, 270):
            m = tmat(r, None)
            if all(self._pin_dir(lp, m) == want[lp["num"]] for lp in self.lpins if lp["num"] in want):
                return r
        raise ValueError("keine Drehung fuer %s %s" % (self.ref, want))

    def _build(self):
        m, c = self.m, self.c
        self.pins = []
        for lp in self.lpins:
            sx, sy = tr(m, lp["x"], lp["y"])
            self.pins.append({"num": lp["num"], "name": lp["name"], "type": lp["type"],
                              "pos": (gu(sx), gu(sy)), "dir": self._pin_dir(lp, m)})
        # Koerper
        body = BBox()
        for (px, py) in self.lpts:
            sx, sy = tr(m, px, py)
            body.add(sx, sy)
        for lp in self.lpins:
            a = math.radians(lp["a"])
            ex, ey = lp["x"] + lp["len"] * math.cos(a), lp["y"] + lp["len"] * math.sin(a)
            for (px, py) in ((lp["x"], lp["y"]), (ex, ey)):
                sx, sy = tr(m, px, py)
                c.bbox.add(sx, sy)
                if not self.lpts:
                    body.add(sx, sy)
        if body.x0 == math.inf:
            body.add(-1.27, -1.27, 1.27, 1.27)
        self.body = body
        c.bbox.add(body.x0, body.y0, body.x1, body.y1)

        # Stecker/Module: GND seitlich, gleiche Nachbarnetze zusammenfassen
        multi = len(self.pins) > 3 or self.lib_id.startswith("Connector_Generic:")
        byside = {}
        for pin in self.pins:
            key = (self.ref, pin["num"])
            if key in NCSET:
                c.ncs.append(pin["pos"])
                continue
            pin["net"] = PADNET[key]
            byside.setdefault(pin["dir"], []).append(pin)
        for d, plist in sorted(byside.items()):
            dv = DVEC[d]
            if d in ("L", "R"):
                plist.sort(key=lambda p: p["pos"][1])
            else:
                plist.sort(key=lambda p: p["pos"][0])
            groups = []
            for pin in plist:
                if (multi and groups and d in ("L", "R") and groups[-1][-1]["net"] == pin["net"]
                        and pin["pos"][1] - groups[-1][-1]["pos"][1] == 2
                        and pin["pos"][0] == groups[-1][-1]["pos"][0]):
                    groups[-1].append(pin)
                else:
                    groups.append([pin])
            for grp in groups:
                ends = []
                stub = STUB
                if not multi and len(self.pins) == 2 and grp[0]["net"] == "GND" and d in ("L", "R"):
                    # GND-Symbol haengt unter dem Stummelende: nicht in den Value-Text darunter ragen
                    cx = (self.body.x0 + self.body.x1) / 2
                    need = fw(self.p["value"]) / 2 + 2.8 - abs(mm(grp[0]["pos"][0]) - cx)
                    stub = max(STUB, int(math.ceil(need / G)))
                for pin in grp:
                    px, py = pin["pos"]
                    e = (px + dv[0] * stub, py + dv[1] * stub)
                    c.wire((px, py), e)
                    ends.append(e)
                for a, b in zip(ends, ends[1:]):
                    c.wire(a, b)
                for e in ends[1:-1]:
                    c.juncs.append(e)
                c.connect(grp[0]["net"], ends[0], d, multi)
        self._place_fields()

    def _place_fields(self):
        b, c = self.body, self.c
        ref, val = self.ref, self.p["value"]
        off = 0.45 + FONT * 0.6
        cx = (b.x0 + b.x1) / 2
        if self.fields == "tb":
            pr = (cx, b.y0 - off)
            pv = (cx, b.y1 + off)
        elif self.fields == "top":   # beide ueber dem Koerper (Pinnummern der Seitenpins frei lassen)
            pv = (cx, b.y0 - off - 0.9)
            pr = (cx, b.y0 - off - 0.9 - FONT * 1.5)
        elif self.fields == "right":
            pr = (b.x1 + 1.0 + fw(ref) / 2, (b.y0 + b.y1) / 2 - FONT * 0.75)
            pv = (b.x1 + 1.0 + fw(val) / 2, (b.y0 + b.y1) / 2 + FONT * 0.75)
        elif self.fields == "right_top":   # beide rechts oberhalb des Koerpers (z. B. FET)
            pr = (b.x1 + 1.0 + fw(ref) / 2, b.y0 + FONT * 0.6)
            pv = (b.x1 + 1.0 + fw(val) / 2, b.y0 + FONT * 2.1)
        else:
            raise ValueError(self.fields)
        self.fpos = {"Reference": pr, "Value": pv}
        c.bbox.text(pr[0], pr[1], ref)
        c.bbox.text(pv[0], pv[1], val)
        self.bbox = c.bbox

    def emit(self, S):
        S.part(self)
        S.conn(self.c, self.ox, self.oy)


class Flag(Item):
    """PWR_FLAG mit Stummel und Netzlabel bzw. GND-Symbol."""

    def __init__(self, net):
        self.net = net
        self.c = Conn("FLAG_" + net)
        self.c.flag((0, 0))
        self.c.wire((0, 0), (0, STUB))
        if net == "GND":
            self.c.gnd((0, STUB), "D")
        else:
            self.c.label(net, (0, STUB), "R")
        self.bbox = self.c.bbox

    def emit(self, S):
        S.conn(self.c, self.ox, self.oy)


class Text(Item):
    def __init__(self, lines, size=FONT, bold=False, width=None):
        if isinstance(lines, str):
            lines = [lines]
        out = []
        for ln in lines:
            out += self._wrap(ln, size, width) if width else [ln]
        self.lines, self.fsize, self.bold = out, size, bold
        self.bbox = BBox()
        w = max(tw(s, size) for s in out) if out else 0
        self.bbox.add(0, 0, w, len(out) * size * 1.62)

    @staticmethod
    def _wrap(s, size, width):
        maxc = max(10, int(width / (size * CHAR_W)))
        words, lines, cur = s.split(" "), [], ""
        indent = "   " if s.startswith("- ") else ""
        for wd in words:
            cand = (cur + " " + wd) if cur else wd
            if len(cand) > maxc and cur:
                lines.append(cur)
                cur = indent + wd
            else:
                cur = cand
        lines.append(cur)
        return lines

    def size(self):
        return (self.bbox.x1, self.bbox.y1)

    def place(self, x, y):
        self.x, self.y = x, y

    def emit(self, S):
        S.text("\n".join(self.lines), self.x, self.y, self.fsize, self.bold)


class HBox(Item):
    def __init__(self, items, gap=5.08, align="origin"):
        self.items, self.gap = items, gap
        self.align = align if all(isinstance(i, (Part, Flag)) for i in items) else "top"

    def size(self):
        ws = [i.size()[0] for i in self.items]
        w = sum(ws) + self.gap * (len(ws) - 1)
        if self.align == "origin":
            asc = max(-i.bbox.y0 for i in self.items)
            desc = max(i.bbox.y1 for i in self.items)
            return (w, asc + desc + 2 * G)
        return (w, max(i.size()[1] for i in self.items))

    def place(self, x, y):
        if self.align == "origin":
            asc = max(-i.bbox.y0 for i in self.items)
            oy = int(math.ceil((y + asc) / G - 1e-9))
        for i in self.items:
            if self.align == "origin":
                i.ox = int(math.ceil((x - i.bbox.x0) / G - 1e-9))
                i.oy = oy
            else:
                i.place(x, y)
            x += i.size()[0] + self.gap

    def emit(self, S):
        for i in self.items:
            i.emit(S)


class VBox(Item):
    def __init__(self, items, gap=1.27):
        self.items, self.gap = items, gap

    def size(self):
        ss = [i.size() for i in self.items]
        return (max(s[0] for s in ss), sum(s[1] for s in ss) + self.gap * (len(ss) - 1))

    def place(self, x, y):
        for i in self.items:
            i.place(x, y)
            y += i.size()[1] + self.gap

    def emit(self, S):
        for i in self.items:
            i.emit(S)


class Block(Item):
    PAD = 2.54

    def __init__(self, title, content, notes=(), min_w=0):
        self.title = Text(title, size=1.8, bold=True)
        self.content = content
        cw = max(content.size()[0], self.title.size()[0], min_w)
        self.notes = Text(list(notes), width=cw) if notes else None
        parts = [self.title, content] + ([self.notes] if self.notes else [])
        self.box = VBox(parts, gap=2.54)

    def size(self):
        w, h = self.box.size()
        return (w + 2 * self.PAD, h + 2 * self.PAD)

    def place(self, x, y):
        self.x, self.y = x, y
        self.box.place(x + self.PAD, y + self.PAD)

    def emit(self, S, w=None):
        bw, bh = self.size()
        S.rect(self.x, self.y, self.x + (w or bw), self.y + bh)
        self.box.emit(S)


class Column(Item):
    def __init__(self, blocks, gap=5.08):
        self.blocks, self.gap = blocks, gap

    def size(self):
        ss = [b.size() for b in self.blocks]
        return (max(s[0] for s in ss), sum(s[1] for s in ss) + self.gap * (len(ss) - 1))

    def place(self, x, y):
        for b in self.blocks:
            b.place(x, y)
            y += b.size()[1] + self.gap

    def emit(self, S):
        w = self.size()[0]
        for b in self.blocks:
            b.emit(S, w)


# ---------------------------------------------------------------------------
# Ausgabe
# ---------------------------------------------------------------------------
def _font(size=FONT, bold=False):
    f = ["font", ["size", float(size), float(size)]]
    if bold:
        f.append(["bold", "yes"])
    return f


def _prop(name, value, x, y, ang=0, hide=False, size=FONT):
    p = ["property", q(name), q(value), ["at", float(x), float(y), ang]]
    if hide:
        p.append(["hide", "yes"])
    p.append(["effects", _font(size)])
    return p


class Sheet:
    def __init__(self):
        self.lib_ids = []
        self.syms, self.wires, self.labels, self.juncs, self.ncs = [], [], [], [], []
        self.texts, self.rects = [], []
        self.npwr = self.nflg = 0
        self.uid_count = {}

    def _uid(self, *key):
        k = "/".join(str(x) for x in key)
        n = self.uid_count.get(k, 0)
        self.uid_count[k] = n + 1
        return uid(k, n)

    def _need(self, lib_id):
        if lib_id not in self.lib_ids:
            self.lib_ids.append(lib_id)

    def _instance(self, lib_id, ref, x, y, rot, mirror, flags, dnp, props, pins, key):
        self._need(lib_id)
        n = ["symbol", ["lib_id", q(lib_id)], ["at", float(x), float(y), rot]]
        if mirror:
            n.append(["mirror", mirror])
        n += [["unit", 1], ["body_style", 1]]
        for k in ("exclude_from_sim", "in_bom", "on_board", "in_pos_files"):
            n.append([k, flags[k]])
        n.append(["dnp", "yes" if dnp else "no"])
        n.append(["uuid", q(uid("sym", key))])
        n += props
        for pn in pins:
            n.append(["pin", q(pn), ["uuid", q(uid("pin", key, pn))]])
        n.append(["instances", ["project", q(PROJECT),
                                ["path", q("/" + ROOT_UUID), ["reference", q(ref)], ["unit", 1]]]])
        self.syms.append(n)

    def part(self, P):
        X, Y = mm(P.ox), mm(P.oy)
        fang = 90 if P.rot in (90, 270) else 0
        props = []
        for fname in ("Reference", "Value"):
            fx, fy = P.fpos[fname]
            props.append(_prop(fname, P.ref if fname == "Reference" else P.p["value"], X + fx, Y + fy, fang))
        props.append(_prop("Footprint", P.p["footprint"], X, Y, fang, hide=True))
        props.append(_prop("Datasheet", lib_prop(P.node, "Datasheet"), X, Y, fang, hide=True))
        props.append(_prop("Description", P.p["description"], X, Y, fang, hide=True))
        flags = lib_flags(P.node)
        if P.ref in IN_BOM_FORCE:
            flags["in_bom"] = "yes"
        self._instance(P.lib_id, P.ref, X, Y, P.rot, P.mirror, flags, False, props,
                       sorted({pn["num"] for pn in P.pins}), P.ref)

    def power(self, lib_id, ref_prefix, value, x, y, rot, vpos, vang, key):
        if ref_prefix == "#PWR":
            self.npwr += 1
            ref = "#PWR%03d" % self.npwr
        else:
            self.nflg += 1
            ref = "#FLG%02d" % self.nflg
        node = flatten(*lib_id.split(":"))
        props = [_prop("Reference", ref, x, y, vang, hide=True),
                 _prop("Value", value, vpos[0], vpos[1], vang),
                 _prop("Footprint", "", x, y, 0, hide=True),
                 _prop("Datasheet", "", x, y, 0, hide=True),
                 _prop("Description", lib_prop(node, "Description").replace('\\"', '"'), x, y, 0, hide=True)]
        self._instance(lib_id, ref, x, y, rot, None, lib_flags(node), False, props, ["1"], key)

    def conn(self, c, ox, oy):
        def A(p):
            return (mm(ox + p[0]), mm(oy + p[1]))
        for a, b in c.wires:
            (x1, y1), (x2, y2) = A(a), A(b)
            self.wires.append(["wire", ["pts", ["xy", x1, y1], ["xy", x2, y2]],
                               ["stroke", ["width", 0], ["type", "default"]],
                               ["uuid", q(self._uid("w", c.key, a, b))]])
        for net, p, ang in c.labels:
            x, y = A(p)
            self.labels.append(["global_label", q(net), ["shape", "passive"], ["at", x, y, ang],
                                ["fields_autoplaced", "yes"],
                                ["effects", _font(), ["justify", "left" if ang == 0 else "right"]],
                                ["uuid", q(self._uid("l", c.key, net, p))]])
        for p, d in c.gnds:
            x, y = A(p)
            r = rot_for_dir(d)
            if d == "D":
                vpos, vang = (x, y + 3.81), 0
            elif d == "U":
                vpos, vang = (x, y - 3.81), 0
            elif d == "L":
                vpos, vang = (x - 2.54 - 0.6 - tw("GND") / 2, y), 90
            else:
                vpos, vang = (x + 2.54 + 0.6 + tw("GND") / 2, y), 90
            self.power("power:GND", "#PWR", "GND", x, y, r, vpos, vang, "gnd/%s/%s" % (c.key, p))
        for p in c.flags:
            x, y = A(p)
            self.power("power:PWR_FLAG", "#FLG", "PWR_FLAG", x, y, 0, (x, y - 3.81), 0, "flg/%s" % c.key)
        for p in c.juncs:
            x, y = A(p)
            self.juncs.append(["junction", ["at", x, y], ["diameter", 0], ["color", 0, 0, 0, 0],
                               ["uuid", q(self._uid("j", c.key, p))]])
        for p in c.ncs:
            x, y = A(p)
            self.ncs.append(["no_connect", ["at", x, y], ["uuid", q(self._uid("nc", c.key, p))]])

    def text(self, s, x, y, size, bold):
        self.texts.append(["text", q(s), ["exclude_from_sim", "no"], ["at", float(x), float(y), 0],
                           ["effects", _font(size, bold), ["justify", "left", "top"]],
                           ["uuid", q(self._uid("t", s[:40]))]])

    def rect(self, x0, y0, x1, y1):
        self.rects.append(["rectangle", ["start", float(x0), float(y0)], ["end", float(x1), float(y1)],
                           ["stroke", ["width", 0.254], ["type", "dash"]], ["fill", ["type", "none"]],
                           ["uuid", q(self._uid("r", round(x0, 2), round(y0, 2)))]])

    def write(self, path):
        libs = ["lib_symbols"] + [flatten(*lid.split(":", 1)) for lid in sorted(self.lib_ids)]
        tb = ["title_block", ["title", q(TITLE)], ["date", q(DATE)], ["rev", q(REV)],
              ["company", q("paffee - RC-Panzer")],
              ["comment", 1, q("Generiert aus design.py mit make_sch.py - Aenderungen nur in design.py")],
              ["comment", 2, q("Grundlage: SPEZIFIKATION.md Rev B, include/pins.h, doku/08-esp32-pinbelegung.md")],
              ["comment", 3, q("Netzlabel-Schaltplan: gleicher Labelname = gleiches Netz (globale Labels)")]]
        root = ["kicad_sch", ["version", 20260306], ["generator", q("eeschema")],
                ["generator_version", q("10.0")], ["uuid", q(ROOT_UUID)], ["paper", q(PAPER)], tb, libs]
        root += self.juncs + self.ncs + self.wires + self.rects + self.texts + self.labels + self.syms
        root += [["sheet_instances", ["path", q("/"), ["page", q("1")]]], ["embedded_fonts", "no"]]
        txt = ser(root) + "\n"
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt)


# ---------------------------------------------------------------------------
# Inhalt: Bloecke nach Spezifikation
# ---------------------------------------------------------------------------
L1 = {"1": "L"}        # Pin 1 links (Fluss links -> rechts, GND rechts)
A_LEFT = {"2": "L"}    # Diode/LED: Anode links


def P(ref, **kw):
    sym = design.PARTS_BY_REF[ref]["symbol"]
    if "want" not in kw and "rot" not in kw and "mirror" not in kw:
        if sym in ("Device:R", "Device:C", "Device:C_Polarized"):
            kw["want"] = L1
        elif sym in ("Diode:1N5817",):
            kw["want"] = A_LEFT
        else:
            kw["rot"] = 0
    if sym == "Connector:TestPoint" or sym == "Mechanical:MountingHole":
        kw.setdefault("fields", "right")
    return Part(ref, **kw)


def H(*refs, gap=5.08):
    return HBox([r if isinstance(r, Item) else P(r) for r in refs], gap=gap)


def build():
    blocks = {}
    blocks["PWR"] = Block("1  Einspeisung +6 V und 5 V fuer das DevKit", HBox([
        P("J1"),
        VBox([H("C1", "C2"), H("D1"), H("C3", "C4"),
              H(Flag("GND"), Flag("+6V"), Flag("+5V"), gap=12.7)]),
    ], gap=6.35), notes=[
        "- J1 Schraubklemme: 1 = +6 V vom UBEC, 2 = GND. +6 V geht direkt an beide Servo-Stiftleisten.",
        "- C1 1000 uF + C2 100 nF nahe J1 puffern die Servostroeme.",
        "- D1 1N5817: +6 V -> 5V-Pin des DevKit (ca. 5,6 V), schuetzt gegen Verpolung. C3 470 uF + C4 100 nF am "
        "5V-Pin ueberbruecken kurze Einbrueche der 6-V-Schiene, wenn ein Servo blockiert.",
        "- Vor USB + 6 V gleichzeitig: pruefen, ob das DevKit eine Diode zwischen USB-5V und 5V-Pin hat.",
    ])
    blocks["RF"] = Block("2  Funkmodul nRF24L01+PA+LNA mit eigenem 3,3-V-Regler", VBox([
        HBox([VBox([P("C5")]), P("U3", fields="top"), VBox([P("C6"), P("C7"), P("C8")])], gap=5.08),
        HBox([P("U2", fields="right"), VBox([P("R8"), P("R9"), P("R10")])], gap=7.62),
    ], gap=2.54), notes=[
        "- U3 LF33CV (TO-220: 1 IN, 2 GND, 3 OUT) aus +6 V. C6 10 uF am Ausgang muss ein Elko sein (Stabilitaet).",
        "- C7 100 uF + C8 100 nF direkt am Modul. Nur 3,3 V an VCC!",
        "- Buchse 2x4 mit Pad-Lage wie das Modul (KiCad PinSocket_2x04 waere gespiegelt).",
        "- R8 CSN-Pull-up und R9 CE-Pull-down: Modul beim Start abgewaehlt und im Standby. R10 IRQ-Pull-up.",
    ])
    blocks["ESP"] = Block("3  ESP32-DevKit 38 Pin (gesteckt)", VBox([P("U1")]), notes=[
        "- L = linke Leiste, R = rechte Leiste laut doku/08 (Antenne oben), Position 1 am Antennenende.",
        "- Offen (No-Connect): EN, IO1/IO3 (USB-Seriell), IO6-IO11 (Flash).",
        "- 3V3 (L1) ist der Ausgang des DevKit-Reglers: versorgt Sensoren, Turmtreiber-Logik und Pull-ups.",
    ])
    blocks["AKKU"] = Block("4  Akkumessung (GPIO36)", VBox([H("J8", "R14"), H("R15", "C9")]), notes=[
        "- Teiler 47k / 10k (1 %): 12,6 V (3S voll) -> 2,2 V am GPIO36. C9 glaettet den Messwert.",
        "- J8 nur fuer die Messung (kein Strom), Akku 3S.",
    ])
    blocks["LINKS"] = Block("5  Getriebe links: Encoder J2, Lichtschranke J3", VBox([
        H("J2", "J3"), H("R11", "R12", "R13"), H("C10")]), notes=[
        "- GPIO39/34/35 haben keine internen Pull-ups: R11-R13 legen den Pegel auch bei Kabelbruch fest.",
        "- Encoder und Lichtschranken laufen an 3,3 V (die ESP-Eingaenge vertragen keine 5 V).",
    ])
    blocks["RECHTS"] = Block("6  Getriebe rechts: Encoder J4, Lichtschranke J5", VBox([H("J4", "J5"), H("C11")]),
                             notes=["- GPIO25/26/27 nutzen die internen Pull-ups des ESP32."])
    blocks["MDD"] = Block("7  Motortreiber Cytron MDD10A (J6)", HBox([VBox([P("R1"), P("R2")]), P("J6")], gap=7.62),
                          notes=[
        "- J6 1:1 zur Steuerleiste des MDD10A: 1 GND, 2 PWM2, 3 DIR2, 4 PWM1, 5 DIR1.",
        "- R1 an GPIO12 ist Pflicht (Strapping-Pin: beim Start low, sonst bootet der ESP nicht). R2: Motor links aus.",
    ])
    blocks["SERVO"] = Block("8  Servos (Stiftleisten GND / +6 V / Signal)", VBox([H("J9", "R3"), H("J10", "R4")]),
                            notes=["- R3/R4 halten die Servosignale beim Start low (keine Stoerpulse)."])
    blocks["TURM"] = Block("9  Turm: Schrittmotortreiber und BB-Einheit (J7)", VBox([
        HBox([P("J7"), VBox([P("R7"), P("R6"), P("R5"), P("C12")])], gap=7.62)]), notes=[
        "- R7 4,7k: EN high = Turmtreiber aus; GPIO0 muss beim Start high sein.",
        "- R6: STEP low (auch zum Flashen noetig). R5: BB-Gate low, die BB-Einheit schiesst nie von allein.",
        "- GPIO23 (BB_SW) nutzt den internen Pull-up.",
    ])
    blocks["MECH"] = Block("10  Befestigung", VBox([H("H1", "H2", "H3", "H4")]))
    cols = [Column([blocks["PWR"], blocks["RF"], blocks["MECH"]]),
            Column([blocks["ESP"], blocks["AKKU"]]),
            Column([blocks["LINKS"], blocks["RECHTS"], blocks["MDD"], blocks["SERVO"]]),
            Column([blocks["TURM"]])]
    return cols, general_block()


def general_block():
    """Allgemeine Hinweise und GPIO-Tabelle (aus design.py erzeugt)."""
    ncl = ", ".join("%s %s" % (n, ("%g" % c["width"]).replace(".", ",")) for n, c in design.NETCLASSES.items())
    notes = Text([
        "- Netzlabel-Schaltplan: Pins mit gleichnamigen Labels sind verbunden. Netznamen = Netze der Platine.",
        "- Polaritaet: Elko Pad 1 = Plus (eckiges Pad), D1 Pad 1 = Kathode (Ring). XH-Stecker Pin 1 = eckiges Pad.",
        "- Bahnbreiten (mm): %s." % ncl,
    ], width=150)
    rows = [("GPIO", "DevKit", "pins.h", "Netz", "Ziel")]
    for gpio in sorted(design.GPIO_MAP):
        name, pad, (tref, tpad), desc = design.GPIO_MAP[gpio]
        rows.append(("IO%d" % gpio, "U1." + pad, name, PADNET[("U1", pad)], "%s.%s  %s" % (tref, tpad, desc)))
    return Block("11  Hinweise und GPIO-Belegung (aus include/pins.h, doku/08)",
                 VBox([notes, Table(rows)], gap=2.54))


class Table(Item):
    """Tabelle als ein Textobjekt je Spalte (Kopfzeile fett)."""

    def __init__(self, rows, size=FONT, colgap=2.54):
        self.rows, self.fsize = rows, size
        ncol = len(rows[0])
        self.colw = [max(tw(r[i], size) for r in rows) + colgap for i in range(ncol)]
        self.lh = size * 1.62
        self.bbox = BBox()
        self.bbox.add(0, 0, sum(self.colw), len(rows) * self.lh + 1.0)

    def size(self):
        return (self.bbox.x1, self.bbox.y1)

    def place(self, x, y):
        self.x, self.y = x, y

    def emit(self, S):
        x = self.x
        for i, w in enumerate(self.colw):
            S.text(self.rows[0][i], x, self.y, self.fsize, True)
            body = [r[i] for r in self.rows[1:]]
            S.text(chr(10).join(body), x, self.y + self.lh + 1.0, self.fsize, False)
            x += w


def ensure_lib_table(path, kind, needed):
    """Traegt fehlende Bibliotheken in die Projekt-Bibliothekstabelle ein (vorhandene Eintraege bleiben).

    Hintergrund: Ohne globale sym-lib-table/fp-lib-table (KiCad 10 nie im GUI eingerichtet) meldet
    das ERC jede Standardbibliothek als 'nicht konfiguriert' und kann eingebettete Symbole nicht
    gegen die Bibliothek pruefen. Die Projekttabelle macht das Projekt davon unabhaengig.
    """
    head = "sym_lib_table" if kind == "sym" else "fp_lib_table"
    have, txt = [], "(%s\n\t(version 7)\n)\n" % head
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            txt = fh.read()
        have = re.findall(r'\(lib\s+\(name\s+"([^"]+)"\)', txt)
    add = [(n, u) for n, u in sorted(needed.items()) if n not in have]
    if not add:
        return []
    lines = ['\t(lib (name "%s")(type "KiCad")(uri "%s")(options "")(descr "KiCad-10-Standardbibliothek"))' % nu
             for nu in add]
    pos = txt.rstrip().rfind(")")
    txt = txt[:pos].rstrip("\n") + "\n" + "\n".join(lines) + "\n)\n"
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)
    return [n for n, _ in add]


def update_lib_tables():
    syms = {p["symbol"].split(":")[0] for p in design.PARTS} | {"power"}
    fps = {p["footprint"].split(":")[0] for p in design.PARTS}
    added = ensure_lib_table(os.path.join(HERE, "sym-lib-table"), "sym",
                             {s: "${KICAD10_SYMBOL_DIR}/%s.kicad_sym" % s for s in syms if s != "traegerboard"})
    added += ensure_lib_table(os.path.join(HERE, "fp-lib-table"), "fp",
                              {f: "${KICAD10_FOOTPRINT_DIR}/%s.pretty" % f for f in fps if f != "traegerboard"})
    if added:
        print("Bibliothekstabellen ergaenzt: %s" % ", ".join(added))


def main():
    update_lib_tables()
    cols, gen = build()
    x0, y0 = 10.16, 10.16
    widths = [c.size()[0] for c in cols]
    heights = [c.size()[1] for c in cols]
    avail = PAPER_MM[0] - 2 * x0
    gap = min(7.62, (avail - sum(widths)) / (len(cols) - 1))
    x = x0
    xs = []
    for c in cols:
        c.place(x, y0)
        xs.append(x)
        x += c.size()[0] + gap
    total = x - gap - x0
    # Hinweisblock unter der zweiten Spalte
    gx = xs[1]
    gy = y0 + heights[1] + gap
    gen.place(gx, gy)
    gw, gh = gen.size()
    S = Sheet()
    for c in cols:
        c.emit(S)
    gen.emit(S)
    placed = [s_ for s_ in S.syms if not str(child(s_, "lib_id")[1]).startswith("power:")]
    refs = sorted(str(child(child(child(s_, "instances"), "project"), "path")[2][1]) for s_ in placed)
    want = sorted(p["ref"] for p in design.PARTS)
    if refs != want:
        sys.exit("Bauteile fehlen %s / doppelt %s" % (sorted(set(want) - set(refs)),
                                                     sorted({r for r in refs if refs.count(r) > 1})))
    S.write(OUT_SCH)
    if not os.path.exists(OUT_PRO):
        with open(OUT_PRO, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('{\n  "meta": {\n    "filename": "traegerboard.kicad_pro",\n    "version": 3\n  },\n'
                     '  "sheets": [\n    [\n      "%s",\n      "Root"\n    ]\n  ]\n}\n' % ROOT_UUID)
    print("Schaltplan: %s" % OUT_SCH)
    print("  Bauteile %d, Power-Symbole %d, Labels %d, Draehte %d, NC %d"
          % (len(placed), len(S.syms) - len(placed), len(S.labels), len(S.wires), len(S.ncs)))
    print("  Spalten B x H (mm): %s; Breite %.0f von %.0f; Hinweisblock x %.0f-%.0f y %.0f-%.0f"
          % (", ".join("%.0fx%.0f" % (w_, h_) for w_, h_ in zip(widths, heights)), total, avail,
             gx, gx + gw, gy, gy + gh))
    if total > avail + 0.01 or max(heights) > PAPER_MM[1] - 2 * y0 or gy + gh > PAPER_MM[1] - 10:
        print("  WARNUNG: Layout passt evtl. nicht auf das Blatt")


if __name__ == "__main__":
    main()
