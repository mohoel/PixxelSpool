"""What a print costs others: a suggestion the page works out (filament, electricity and an amount per print hour, js/price.js), or the
amount the user chose. Kept: the amount of a print (prints.price), the one said before printing (file_prices, per file and plate, it counts
for every print of it without an amount of its own) and the amount per print hour (settings: price_hour). Never kept: for whom, and
whether it was paid."""
from __future__ import annotations

import sqlite3
from typing import Optional

MOST = 1_000_000.0


def clean(value) -> Optional[float]:
    """The amount as entered, None: no own amount, the suggestion counts. ValueError when it is not one."""
    if value is None or value == "":
        return None
    v = float(value)
    if not 0 <= v <= MOST:      # also not a number (nan)
        raise ValueError(value)
    return round(v, 2)


def set_print(conn: sqlite3.Connection, print_id: int, value) -> bool:
    return conn.execute("UPDATE prints SET price = ? WHERE id = ?", (clean(value), print_id)).rowcount > 0


def set_file(conn: sqlite3.Connection, sha: str, plate: int, value) -> None:
    v = clean(value)
    if v is None:
        conn.execute("DELETE FROM file_prices WHERE sha = ? AND plate = ?", (sha, plate))
    else:
        conn.execute("INSERT INTO file_prices (sha, plate, price) VALUES (?, ?, ?) ON CONFLICT(sha, plate) DO UPDATE SET price = excluded.price", (sha, plate, v))


def of_files(conn: sqlite3.Connection) -> dict:
    return {(r["sha"], r["plate"]): r["price"] for r in conn.execute("SELECT sha, plate, price FROM file_prices")}


def about(conn: sqlite3.Connection, r) -> dict:
    """A recorded print: its amount for others, and how long the whole print takes (older ones: as their file says)."""
    from . import archive
    price, mins, sha, plate = r["price"], r["minutes"], r["archive"], r["plate"]
    f = conn.execute("SELECT price FROM file_prices WHERE sha = ? AND plate = ?", (sha, plate or 1)).fetchone() if sha else None
    said = f["price"] if f else None
    if not mins and sha:
        pls = (archive.meta(sha) or {}).get("plates") or []
        mins = next((p.get("minutes") for p in pls if p.get("plate") == plate or len(pls) == 1), None)
    return {"price": said if price is None else price, "minutes": mins, "file_price": said}
