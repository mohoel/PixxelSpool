"""How many metres of filament a weight is, estimated from the density of the material and the diameter of the filament.

The densities are Bambu Lab's own: "filament_density" of the profiles in Bambu Studio 02.09.02.65 (resources/profiles/BBL/filament), with
which it turns the length in a print file into grams. So the metres here are those of the slicer. Where the profiles of one line name two
values, the one of most printers is taken (PETG Matte, TPU 90A), or that of the line's base profile (PLA Lite, TPU 85A).
"""
from __future__ import annotations

import json
import math
import sqlite3
from typing import Iterator, Optional

from . import db

# lines of Bambu Lab (g/cm³)
LINES = {
    "PLA Basic": 1.26, "PLA Basic Gradient": 1.26, "PLA Matte": 1.32, "PLA Silk": 1.32, "PLA Silk Multi-Color": 1.32, "PLA Silk+": 1.27,
    "PLA Marble": 1.22, "PLA Sparkle": 1.26, "PLA Tough": 1.26, "PLA Tough+": 1.21, "PLA Aero": 1.21, "PLA Glow": 1.26, "PLA Dynamic": 1.26,
    "PLA Galaxy": 1.19, "PLA Wood": 1.21, "PLA-CF": 1.22, "PLA Lite": 1.40, "PLA Translucent": 1.22, "PLA Metal": 1.25, "PLA Pure": 1.24,
    "PLA Palette": 1.26, "PETG Basic": 1.25, "PETG HF": 1.28, "PETG Matte": 1.37, "PETG Translucent": 1.25, "PETG-CF": 1.25, "ABS": 1.04,
    "ABS-GF": 1.08, "ASA": 1.05, "ASA Aero": 0.99, "ASA-CF": 1.02, "PC": 1.185, "PC FR": 1.19, "PA6-CF": 1.10, "PA6-GF": 1.14, "PAHT-CF": 1.06,
    "PET-CF": 1.29, "PPA-CF": 1.17, "PPS-CF": 1.26, "PVA": 1.27, "Support for ABS": 1.16, "Support for PA/PET": 1.22, "Support for PLA": 1.30,
    "Support for PLA/PETG": 1.19, "TPU 75A (2.85mm)": 1.18, "TPU 85A": 1.18, "TPU 90A": 1.22, "TPU 95A": 1.22, "TPU 95A HF": 1.22, "TPU for AMS": 1.26,
}
# other brands and lines not listed, by material: the "Generic" profiles. PC and PET: Bambu Lab's own, the generic PC has the value of ABS
MATERIALS = {"PLA": 1.24, "PETG": 1.27, "PET": 1.29, "TPU": 1.24, "TPE": 1.24, "ABS": 1.04, "ASA": 1.04, "HIPS": 1.06, "PAHT": 1.06, "PA": 1.04,
             "PC": 1.185, "PPA": 1.17, "PPS": 1.36, "PVA": 1.24, "BVOH": 1.13}
UNKNOWN = MATERIALS["PLA"]      # no spool known, or a material nobody knows


def per_gram(line: Optional[str], brand: Optional[str] = None) -> float:
    """Metres of filament in one gram of this line."""
    line = line or ""
    mat = db.material(line)
    dens = None if brand else LINES.get(line)
    dens = dens or MATERIALS.get("PA" if mat.startswith("PA") and mat != "PAHT" else mat, UNKNOWN)
    d = 2.85 if "2.85" in line else 1.75
    return 1 / (dens * math.pi * d * d / 4)


def printed(conn: sqlite3.Connection) -> Iterator[tuple]:
    """(when, printer, metres) of every print with an amount. A deleted spool counts by its color, an amount without a spool as PLA."""
    line = {r[0]: per_gram(r[1], r[2]) for r in conn.execute("SELECT p.id, l.name, l.brand FROM products p JOIN lines l ON l.id = p.line_id")}
    of = {r[0]: line.get(r[1]) for r in conn.execute("SELECT id, product_id FROM spools")}
    plain = per_gram("")
    for r in conn.execute("SELECT ts, printer, grams, detail FROM prints"):
        try:
            detail = json.loads(r["detail"] or "[]")
        except ValueError:
            detail = []
        rows = [(d.get("grams") or 0, of.get(d.get("spool_id")) or line.get(d.get("product_id")) or plain) for d in detail]
        rest = max(0.0, (r["grams"] or 0) - sum(g for g, _ in rows))
        m = sum(g * k for g, k in rows) + rest * plain
        if m > 0:
            yield str(r["ts"]), r["printer"], m


def total(conn: sqlite3.Connection) -> float:
    """Everything printed so far, in metres."""
    return sum(m for _, _, m in printed(conn))
