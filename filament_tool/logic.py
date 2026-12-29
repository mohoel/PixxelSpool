"""What everything about spools shares: the query for a spool, its history, the error the interface shows."""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Optional

from . import db

# which of several spools of a color is used next: one that is open already (with something on it) before a new one, wherever it lies
OPEN_FIRST = "(s.opened_at IS NOT NULL AND COALESCE(s.remain_pct, 1) > 0) DESC"

SPOOL_SELECT = """
SELECT s.*, p.color_name, p.name_en, p.name_de, p.colors, p.kind, p.bambu_no, p.hex, p.swatch, p.look AS look_p, l.look AS look_l, l.count_empty,
       p.line_id, l.name AS line, l.brand, l.spool_g, l.net_g, l.price AS line_price, l.shop_url,
       l.dry_temp, l.dry_hours, p.sku,
       sl.kind AS slot_kind, sl.cabinet AS slot_cab,
       (SELECT 1 FROM stickers t WHERE t.uid = substr(s.tray_uid, 5) AND s.tray_uid LIKE 'NFC-%' AND t.url != '-' AND t.url NOT LIKE '%#spool=' || s.id) AS link_missing
FROM spools s
JOIN products p ON p.id = s.product_id
JOIN lines l ON l.id = p.line_id
LEFT JOIN slots sl ON sl.id = s.slot_id
"""


class InventoryError(Exception):
    """Domain error shown to the user (English text, translated in the browser). Mapped to HTTP 409."""


def row(r: Optional[sqlite3.Row]) -> Optional[dict]:
    return dict(r) if r is not None else None


def log(conn: sqlite3.Connection, spool_id: Optional[int], action: str, detail: str = "") -> None:
    conn.execute("INSERT INTO events (spool_id, action, detail) VALUES (?, ?, ?)",
                 (spool_id, action, detail))


def variant_key(variant_id: Optional[str]) -> str:
    """The color code of a Bambu Lab tag without leading zeros: the same color is "A01-W2" on one spool and "A01-W02" on another."""
    return re.sub(r"(-[A-Z]+)0+(?=\d)", r"\1", str(variant_id or "").strip().upper())


TWO_COLORS = {"A06-D00"}       # PLA Silk+ Titan Gray and Silver: only the color on the tag says which


def product_of_variant(conn: sqlite3.Connection, variant_id: Optional[str], rgba: Optional[str] = None) -> Optional[int]:
    """The color a tag's code stands for: as assigned by hand, else as in the catalog, else the same without leading zeros.
    rgba: the color on the tag, for the code that Bambu Lab wrote on two colors (TWO_COLORS)."""
    if not variant_id:
        return None
    m = (conn.execute("SELECT product_id AS id FROM tag_map WHERE variant_id = ?", (variant_id,)).fetchone()
         or conn.execute("SELECT id FROM products WHERE variant_id = ?", (variant_id,)).fetchone())
    if m:
        return m["id"]
    key = variant_key(variant_id)
    stem = re.match(r".*-[A-Z]+", key)
    if not stem:
        return None
    near = conn.execute("SELECT id, variant_id, colors FROM products WHERE substr(variant_id, 1, ?) = ? ORDER BY id", (len(stem[0]), stem[0])).fetchall()
    hit = next((r for r in near if variant_key(r["variant_id"]) == key), None)
    if hit:
        if variant_id in TWO_COLORS:
            want = "#" + str(rgba or "")[:6].upper()
            hit = next((r for r in near if json.loads(r["colors"] or "[]")[:1] == [want]), hit)
        return hit["id"]
    m = next((r for r in conn.execute("SELECT variant_id, product_id FROM tag_map ORDER BY variant_id") if variant_key(r["variant_id"]) == key), None)
    return m["product_id"] if m else None


def get_spool(conn: sqlite3.Connection, spool_id: int) -> dict:
    r = conn.execute(SPOOL_SELECT + " WHERE s.id = ?", (spool_id,)).fetchone()
    if r is None:
        raise InventoryError("Spool not found")
    sp = {**dict(r), "last_used": last_used(conn, spool_id).get(spool_id), "dry_clock": None}     # said, too: an open card keeps what is left out
    if sp.get("order_id"):
        sp["order_day"] = order_days().get(sp["order_id"])
    if sp.get("opened_at") and sp.get("status") != "empty":
        from . import drying, settings
        st = settings.load()
        rate, why = drying.dry_rate(sp, st, drying.humidity_now(conn), drying.storage_places(st))
        weeks = st["dry_weeks_dry"] if db.is_dry(sp["line"]) else st["dry_weeks_other"]
        sp["dry_clock"] = {"rate": rate, "why": why, "days": sp.get("exposure"), "limit": weeks * 7}
    return sp


def order_days() -> dict:
    """The day of every recorded order."""
    from . import settings
    return {o.get("id"): str(o.get("date") or "")[:10] for o in settings.load().get("orders") or [] if isinstance(o, dict)}


def last_used(conn: sqlite3.Connection, spool_id: Optional[int] = None) -> dict:
    """When a spool was last used: the last time its remaining filament went down (reported by the AMS
    or found by weighing). {spool_id: "YYYY-MM-DD HH:MM:SS"}; spools never used are missing."""
    rows = conn.execute(        # from the newest entry back to the first drop: does not get slower with the years
        "SELECT s.id, (SELECT u.ts FROM usage u WHERE u.spool_id = s.id AND u.remain_pct < (SELECT p.remain_pct FROM usage p "
        "WHERE p.spool_id = u.spool_id AND p.id < u.id ORDER BY p.id DESC LIMIT 1) ORDER BY u.id DESC LIMIT 1) FROM spools s"
        + (" WHERE s.id = ?" if spool_id is not None else ""), (spool_id,) if spool_id is not None else ()).fetchall()
    return {r[0]: r[1] for r in rows if r[1]}
