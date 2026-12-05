# -*- coding: utf-8 -*-
"""
Erzeugt das komplette Projekt in der richtigen Reihenfolge neu. Aufruf mit dem KiCad-Python:

    "C:/Users/braun/AppData/Local/Programs/KiCad/10.0/bin/python.exe" alles_erzeugen.py

  1. make_footprints.py   eigene Footprints, DevKit-Symbol, Bibliothekstabellen
  2. make_sch.py          Schaltplan traegerboard.kicad_sch
  3. check_sch.py         ERC, Netzliste == design.py, traegerboard_schaltplan.pdf
  4. make_pcb.py          Platine traegerboard.kicad_pcb (+ .kicad_pro), Bahnen aus routes.py, Druck aus silk.py
  5. check_design.py      Vergleich mit pins.h, doku/08, SPEZIFIKATION.md; Pinbelegungen; Mechanik
  6. make_fertigung.py    DRC-Bericht, Gerber-ZIP, Bohrdaten, Stueckliste, Positionen, Druckvorlage, Bilder
Bricht beim ersten Fehler ab. Alle Schritte sind deterministisch (gleiche Eingaben -> gleiche Dateien).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = ["make_footprints.py", "make_sch.py", "check_sch.py", "make_pcb.py", "check_design.py", "make_fertigung.py"]


def main():
    for step in STEPS:
        print("=" * 70)
        print(step)
        print("=" * 70, flush=True)
        r = subprocess.run([sys.executable, os.path.join(HERE, step)], cwd=HERE)
        if r.returncode != 0:
            sys.exit("Abbruch: %s meldet Fehler (Rueckgabewert %d)" % (step, r.returncode))
    print("\nFertig. Ergebnisse: traegerboard.kicad_pro, fertigung/, render/")


if __name__ == "__main__":
    main()
