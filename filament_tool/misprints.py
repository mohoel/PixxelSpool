"""What went wrong with a print: the reason of a print that was not finished, or of a finished one that came out badly.

The user says it with one tap (printer card, the print's own card), or the printer already did (hms.cause). The amounts
booked for a print do not change by it. A print stopped for no fault ("fine") counts neither as successful nor as failed, nor
does one that was over before anything was printed, unless there is a reason for it.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Optional

# "fine" is only kept for a print that was not finished: for a finished one it is the normal case (NULL)
REASONS = ("spaghetti", "loose", "warp", "clog", "stuck", "ugly", "empty", "power", "other", "fine")
WORDS = {"spaghetti": "Spaghetti", "loose": "Came loose", "warp": "Warping", "clog": "Nozzle clogged", "stuck": "Filament got stuck", "ugly": "Poor quality", "empty": "Filament ran out",
         "power": "Power outage", "other": "Something else", "fine": "Nothing wrong"}
BAD = "(CASE WHEN state = 'failed' THEN COALESCE(reason, CASE WHEN reached < 1 THEN 'fine' END, '') <> 'fine' ELSE reason IS NOT NULL END)"       # SQL: a failed print
GOOD = "(state <> 'failed' AND reason IS NULL)"


def bad(r) -> bool:
    if r["state"] != "failed":
        return bool(r["reason"])
    return r["reason"] != "fine" if r["reason"] else r["reached"] is None or r["reached"] >= 1


def _lines(conn: sqlite3.Connection) -> tuple:
    """(line of each product, product of each spool)"""
    return ({r[0]: r[1] for r in conn.execute("SELECT p.id, l.name FROM products p JOIN lines l ON l.id = p.line_id")},
            dict(conn.execute("SELECT id, product_id FROM spools").fetchall()))


def line_of(detail: str, names: tuple) -> str:
    """The filament line a print used most of, "" when not known."""
    per: dict = {}
    try:
        for d in json.loads(detail or "[]"):
            line = names[0].get(names[1].get(d.get("spool_id")) or d.get("product_id"))
            if line:
                per[line] = per.get(line, 0) + (d.get("grams") or 0)
    except (ValueError, AttributeError, TypeError):
        return ""
    return max(per, key=per.get) if per else ""


def about(conn: sqlite3.Connection, r) -> dict:
    """What the cards say of a print: its reason, whether the printer said it, how far it got, and how often this happened with
    this filament within a year ("line", "nth", this one included)."""
    out = {"reason": r["reason"], "by_printer": bool(r["reason"] and r["reason_code"]), "code": r["reason_code"], "reached": r["reached"]}
    if r["reason"] and r["reason"] != "fine":
        names = _lines(conn)
        if line := line_of(r["detail"], names):
            same = conn.execute("SELECT detail FROM prints WHERE reason = ? AND ts > datetime(?, '-1 year') AND (ts < ? OR ts = ? AND id <= ?)",
                                (r["reason"], r["ts"], r["ts"], r["ts"], r["id"])).fetchall()
            out.update(line=line, nth=sum(1 for x in same if line_of(x["detail"], names) == line))
    return out


def set_reason(conn: sqlite3.Connection, print_id: int, reason: Optional[str], code: str = "") -> bool:
    """code: the printer's message it follows from, "" when the user said it."""
    if reason and reason not in REASONS:
        raise ValueError(reason)
    r = conn.execute("SELECT state FROM prints WHERE id = ?", (print_id,)).fetchone()
    if not r:
        return False
    if reason == "fine" and r["state"] != "failed":
        reason = None
    conn.execute("UPDATE prints SET reason = ?, reason_code = ? WHERE id = ?", (reason or None, code or None if reason else None, print_id))
    return True


def overview(conn: sqlite3.Connection, lo: str, hi: str, w: str = "", a: tuple = ()) -> Optional[dict]:
    """The failed prints of a time by their reasons, the most frequent first, those without one last ("none"). None as long as no
    reason is known. line: a filament that stands out, at least two of them, more than half, and clearly more than its share
    of all prints."""
    names = _lines(conn)
    every, per, grams, cost, unpriced = {}, {}, 0.0, 0.0, 0
    n = 0
    for r in conn.execute("SELECT state, reason, reached, grams, cost, detail FROM prints WHERE ts >= ? AND ts <= ?" + w, (lo, hi, *a)):
        line = line_of(r["detail"], names)
        n += 1
        every[line] = every.get(line, 0) + 1
        if bad(r):
            per.setdefault(r["reason"] or "none", []).append(line)
            grams, cost = grams + (r["grams"] or 0), cost + (r["cost"] or 0)
            unpriced += r["cost"] is None and (r["grams"] or 0) > 0
    if not set(per) - {"none"}:
        return None
    rows = []
    for why, ls in per.items():
        top = max(set(ls) - {""}, key=ls.count, default="")
        k = ls.count(top) if top else 0
        rows.append({"reason": why, "count": len(ls), "line": top if why != "none" and k >= 2 and 2 * k > len(ls) and k / len(ls) >= 1.5 * every[top] / n else ""})
    return {"count": sum(x["count"] for x in rows), "grams": round(grams), "cost": round(cost, 2), "unpriced": unpriced,
            "rows": sorted(rows, key=lambda x: (x["reason"] == "none", -x["count"], REASONS.index(x["reason"]) if x["reason"] != "none" else 0))}
