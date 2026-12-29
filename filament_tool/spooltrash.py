"""Deleted spools: kept for 30 days as they were, with their history, weighings and prints, so that one deleted by mistake can come back
(as removed prints do, stats.trash)."""
import json
import sqlite3

from . import actions, logic, scanning, shelves
from .logic import InventoryError

DAYS = "-30 days"
_WITH = ("usage", "weighings", "yields", "stickers")       # what belongs to the spool alone and goes with it


def _clean(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM spools_trash WHERE ts < datetime('now', 'localtime', ?)", (DAYS,))


def put(conn: sqlite3.Connection, ids: list) -> list:
    """Spools about to be deleted: what they are, and which prints they are in. All in one go, the prints are looked
    through once. Returns the numbers they can be brought back with."""
    _clean(conn)
    ids = {int(i) for i in ids}
    prints: dict = {i: [] for i in ids}
    for r in conn.execute("SELECT id, detail FROM prints WHERE detail GLOB '*\"spool_id\": [0-9]*'"):
        try:
            detail = json.loads(r["detail"] or "[]")
        except ValueError:
            continue
        for n, d in enumerate(detail if isinstance(detail, list) else []):
            if isinstance(d, dict) and d.get("spool_id") in ids:
                prints[d["spool_id"]].append([r["id"], n])
    out = []
    for i in ids:
        r = conn.execute("SELECT * FROM spools WHERE id = ?", (i,)).fetchone()
        if r is None:
            continue
        data = {"spool": dict(r), "prints": prints[i], "events": [e[0] for e in conn.execute("SELECT id FROM events WHERE spool_id = ?", (i,))],
                **{t: [dict(x) for x in conn.execute(f"SELECT * FROM {t} WHERE spool_id = ?", (i,))] for t in _WITH}}
        out.append(conn.execute("INSERT INTO spools_trash (spool_id, data) VALUES (?, ?)", (i, json.dumps(data))).lastrowid)
    return out


def count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM spools_trash WHERE ts >= datetime('now', 'localtime', ?)", (DAYS,)).fetchone()[0]


def listing(conn: sqlite3.Connection) -> list:
    """The deleted spools of the last 30 days, the last one first."""
    _clean(conn)
    out = []
    for r in conn.execute("SELECT id, spool_id, ts, data FROM spools_trash ORDER BY ts DESC, id DESC").fetchall():
        s = json.loads(r["data"])["spool"]
        p = conn.execute("SELECT p.*, l.name AS line, l.brand FROM products p JOIN lines l ON l.id = p.line_id WHERE p.id = ?", (s["product_id"],)).fetchone()
        out.append({**(dict(p) if p else {}), "id": r["id"], "spool": r["spool_id"], "deleted": r["ts"], "gone": p is None,
                    "slot_id": s.get("slot_id"), "remain_pct": s.get("remain_pct"), "status": s.get("status"), "is_refill": s.get("is_refill")})
    return out


def _insert(conn: sqlite3.Connection, table: str, row: dict) -> int:
    cols = [c["name"] for c in conn.execute(f"PRAGMA table_info({table})") if c["name"] in row]
    return conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [row[c] for c in cols]).lastrowid


def _home(conn: sqlite3.Connection, s: dict) -> tuple:
    """Its old slot when it is still there and free, else the one a new spool of the color would get."""
    if s["status"] == "empty" or not s.get("slot_id"):
        return None, 0
    slot = conn.execute("SELECT id, kind FROM slots WHERE id = ?", (s["slot_id"],)).fetchone()
    if slot and slot["kind"] == "overflow":
        return s["slot_id"], 0
    if slot and s["slot_id"] in shelves.fitting_free_slots(conn, shelves.line_of(conn, s["product_id"]), s["product_id"]):
        return s["slot_id"], 1
    try:
        home, inside = shelves.propose_slot(conn, s["product_id"])
        return home, 1 if inside else 0
    except InventoryError:
        return None, 0


def restore(conn: sqlite3.Connection, trash_id: int) -> dict:
    """The spool back in the stock. Its number stays unless a new spool has it by now, its tag unless it is on another one."""
    r = conn.execute("SELECT * FROM spools_trash WHERE id = ?", (trash_id,)).fetchone()
    if not r:
        raise InventoryError("Spool not found")
    d = json.loads(r["data"])
    s, old = d["spool"], r["spool_id"]
    if not conn.execute("SELECT 1 FROM products WHERE id = ?", (s["product_id"],)).fetchone():
        raise InventoryError("Color not found")
    if s.get("tray_uid") and conn.execute("SELECT 1 FROM spools WHERE tray_uid = ?", (s["tray_uid"],)).fetchone():
        s.update({k: None for k in scanning.TAG_ONLY})         # scanned again since: that one keeps the tag
    if conn.execute("SELECT 1 FROM spools WHERE id = ?", (old,)).fetchone():
        s.pop("id")
    s["slot_id"], s["in_cabinet"] = _home(conn, s)
    if s["status"] == "in_use" and s.get("ams_slot"):           # what is in the AMS now says the AMS
        s.update(status="stored" if s["slot_id"] else "in_use")
    s.update(ams_slot=None, ams_bound=0, printer_id=None)
    new = _insert(conn, "spools", s)
    for t in _WITH:
        for x in d.get(t) or []:
            x["spool_id"] = new
            if t in ("usage", "weighings"):
                x.pop("id", None)
            if t == "stickers" and conn.execute("SELECT 1 FROM stickers WHERE uid = ?", (x["uid"],)).fetchone():
                continue
            _insert(conn, t, x)
    conn.executemany("UPDATE events SET spool_id = ? WHERE id = ? AND spool_id IS NULL", [(new, e) for e in d.get("events") or []])
    for pid, n in d.get("prints") or []:
        p = conn.execute("SELECT detail FROM prints WHERE id = ?", (pid,)).fetchone()
        try:
            detail = json.loads(p["detail"] or "[]") if p else []
        except ValueError:
            continue
        if n < len(detail) and isinstance(detail[n], dict) and detail[n].get("spool_id") is None and detail[n].get("product_id") == s["product_id"]:
            detail[n] = {**{k: v for k, v in detail[n].items() if k not in actions.KEEP_IN_PRINT and k != "by_line"}, "spool_id": new}
            conn.execute("UPDATE prints SET detail = ? WHERE id = ?", (json.dumps(detail), pid))
    conn.execute("DELETE FROM spools_trash WHERE id = ?", (trash_id,))
    logic.log(conn, new, "undeleted", s["slot_id"] or "")
    return logic.get_spool(conn, new)
