# -*- coding: utf-8 -*-
"""
Prueft traegerboard.kicad_sch mit kicad-cli und gegen design.py:

  1. ERC:  kicad-cli sch erc --severity-all --exit-code-violations (JSON-Bericht)
           -> 0 Fehler Pflicht; jede Warnung wird ausgegeben
  2. Netzliste: kicad-cli sch export netlist (kicadsexpr) und Vergleich mit design.py
           - gleiche Bauteile (Reference), gleicher Value, Footprint und DNP-Status
           - gleiche Netze mit gleichen Namen und gleichen Pins (exakt)
           - unbeschaltete Pins nur aus design.NC
  3. PDF:  kicad-cli sch export pdf -> traegerboard_schaltplan.pdf
           (optional --svg DIR: zusaetzlich SVG zum Ansehen)

Aufruf:  python check_sch.py [--kicad-cli PFAD] [--work DIR] [--svg DIR] [--no-pdf]
Rueckgabewert 1 bei Fehlern.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import design  # noqa: E402

SCH = os.path.join(HERE, "traegerboard.kicad_sch")
PDF = os.path.join(HERE, "traegerboard_schaltplan.pdf")


def find_cli(arg):
    cands = [arg, os.environ.get("KICAD_CLI", "")]
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        cands.append(os.path.join(la, "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe"))
    cands += [r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe", "/usr/bin/kicad-cli",
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    sys.exit("kicad-cli nicht gefunden (--kicad-cli oder KICAD_CLI setzen)")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()"]+')


def parse(txt):
    stack = [[]]
    for t in _TOK.findall(txt):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\") if t.startswith('"') else t)
    return stack[0][0]


def kids(node, head):
    return [c for c in node if isinstance(c, list) and c and c[0] == head]


def val(node, head, default=None):
    k = kids(node, head)
    return k[0][1] if k else default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kicad-cli", default="")
    ap.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "traegerboard_check"))
    ap.add_argument("--svg", default="")
    ap.add_argument("--no-pdf", action="store_true")
    ap.add_argument("--sch", default=SCH, help="anderer Schaltplan (z. B. fuer Mutationstests)")
    a = ap.parse_args()
    sch = a.sch
    cli = find_cli(a.kicad_cli)
    os.makedirs(a.work, exist_ok=True)
    errors = []

    # ---------------- 1. ERC ----------------
    erc_json = os.path.join(a.work, "erc.json")
    rc, out = run([cli, "sch", "erc", "--severity-all", "--exit-code-violations", "--format", "json",
                   "-o", erc_json, sch])
    with open(erc_json, encoding="utf-8") as fh:
        erc = json.load(fh)
    viol = [v for sh in erc.get("sheets", []) for v in sh.get("violations", [])]
    n_err = sum(1 for v in viol if v.get("severity") == "error")
    n_warn = sum(1 for v in viol if v.get("severity") == "warning")
    print("ERC (kicad-cli exit %d): %d Fehler, %d Warnungen, %d sonstige" % (rc, n_err, n_warn, len(viol) - n_err - n_warn))
    for v in viol:
        items = "; ".join(i.get("description", "") for i in v.get("items", []))
        print("  [%s] %s: %s | %s" % (v.get("severity"), v.get("type"), v.get("description"), items))
    if n_err:
        errors.append("ERC: %d Fehler" % n_err)

    # ---------------- 2. Netzliste ----------------
    net_file = os.path.join(a.work, "traegerboard.net")
    rc, out = run([cli, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net_file, sch])
    if rc != 0:
        errors.append("Netzlisten-Export fehlgeschlagen: " + out.strip())
    else:
        with open(net_file, encoding="utf-8") as fh:
            nl = parse(fh.read())
        comps = {}
        for c in kids(kids(nl, "components")[0], "comp"):
            ref = val(c, "ref")
            props = {val(p, "name"): val(p, "value", "") for p in kids(c, "property")}
            comps[ref] = {"value": val(c, "value"), "footprint": val(c, "footprint", ""),
                          "dnp": "dnp" in props, "props": props}
        want = {p["ref"]: p for p in design.PARTS}
        if set(comps) != set(want):
            errors.append("Bauteile: fehlen %s, zu viel %s" % (sorted(set(want) - set(comps)), sorted(set(comps) - set(want))))
        for ref in sorted(set(comps) & set(want)):
            c, p = comps[ref], want[ref]
            if c["value"] != p["value"]:
                errors.append("%s Value %r != design %r" % (ref, c["value"], p["value"]))
            if c["footprint"] != p["footprint"]:
                errors.append("%s Footprint %r != design %r" % (ref, c["footprint"], p["footprint"]))
            if c["dnp"] != bool(p.get("dnp", False)):
                errors.append("%s DNP %s != design %s" % (ref, c["dnp"], p.get("dnp", False)))
        nets = {}
        for n in kids(kids(nl, "nets")[0], "net"):
            nets[val(n, "name")] = sorted((val(nd, "ref"), val(nd, "pin")) for nd in kids(n, "node"))
        dnets = {k: sorted(v) for k, v in design.NETS.items()}
        nc = set(design.NC)
        matched = 0
        for name, pins in sorted(dnets.items()):
            if name not in nets:
                errors.append("Netz %s fehlt im Schaltplan" % name)
            elif nets[name] != pins:
                errors.append("Netz %s: Schaltplan %s != design %s" % (name, nets[name], pins))
            else:
                matched += 1
        for name, pins in sorted(nets.items()):
            if name in dnets:
                continue
            if name.startswith("unconnected-") and all(p in nc for p in pins):
                continue
            errors.append("Zusaetzliches Netz im Schaltplan: %s %s" % (name, pins))
        seen = {p for v in nets.values() for p in v}
        for p in sorted(nc):
            if any(p in v for k, v in nets.items() if not k.startswith("unconnected-")):
                errors.append("NC-Pin %s.%s ist beschaltet" % p)
        print("Netzliste: %d Bauteile, %d Netze im Schaltplan; %d von %d design.py-Netzen exakt gleich (Name + Pins); "
              "%d Pins in Netzen" % (len(comps), len(nets), matched, len(dnets), len(seen)))

    # ---------------- 3. PDF / SVG ----------------
    if not a.no_pdf:
        rc, out = run([cli, "sch", "export", "pdf", "-o", PDF, sch])
        print("PDF: %s (exit %d)" % (PDF, rc))
        if rc != 0:
            errors.append("PDF-Export fehlgeschlagen: " + out.strip())
        else:
            # Erzeugungszeit auf das Revisionsdatum setzen (gleiche Laenge): byte-gleiche Wiederholung
            with open(PDF, "rb") as fh:
                b = fh.read()
            stamp = ("/CreationDate (D:" + design.DATE.replace("-", ":") + ":00:00:00)").encode()
            b = re.sub(rb"/CreationDate \(D:\d{4}:\d\d:\d\d:\d\d:\d\d:\d\d\)", stamp, b)
            with open(PDF, "wb") as fh:
                fh.write(b)
    if a.svg:
        os.makedirs(a.svg, exist_ok=True)
        rc, out = run([cli, "sch", "export", "svg", "-o", a.svg, sch])
        print("SVG: %s (exit %d)" % (a.svg, rc))

    print()
    if errors:
        print("FEHLER (%d):" % len(errors))
        for e in errors:
            print("  " + e)
        return 1
    print("OK: ERC 0 Fehler, Netzliste == design.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
