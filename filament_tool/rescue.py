"""The database is damaged (a power cut, a dying memory card): PixxelSpool offers the newest backup that is whole. It never
restores one by itself: what came after the backup would be gone without a word.

found: the app runs, but the file is damaged. The page asks (js/backup.js, rescueAsk). stopped: the app could not even begin with it.
Then there is only the page static/rescue.html, everything else answers 503 until a backup is in place, and main.begin goes on.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from html import escape
from typing import Optional

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse

from . import db

log = logging.getLogger("rescue")
found = stopped = False
resume = None               # main.begin: what the start left out
FIRST_S, EVERY_S = 90, 24 * 3600        # the file is looked over a little after the start, then once a day
_look = threading.Lock()
_sound: dict = {}           # (name, changed) -> _worth()

RESCUE_TEXTS = ["The database is damaged", "This can happen after a power cut.", "The newest healthy backup is from {0}. What came after it will be missing.",
                "The damaged file is kept.", "Restore backup", "There is no healthy backup on this device. Do you have a backup file you downloaded?",
                "Choose file …", "Please sign in first", "Password", "Sign in", "Restoring …", "PixxelSpool is starting …", "Password of the backup",
                "PixxelSpool is not reachable. Is it running, and is this device in the same network?",
                "Wrong password", "This backup is protected with a password.", "The database in the backup is incomplete or damaged",
                "The backup can't be used. Your data is unchanged.", "This is not a PixxelSpool backup (inventory.db missing)"]


def is_damage(e: BaseException) -> bool:
    """SQLite says so with this very class; locked, full or not allowed are kinds of it."""
    return type(e) is sqlite3.DatabaseError


def emptied() -> bool:
    """A file of 0 bytes with backups beside it: a new storage would begin in it, as if there had never been one."""
    return db.DB_PATH.exists() and not db.DB_PATH.stat().st_size and bool(db.list_backups())


def _worth(path) -> int:
    """0: damaged. 1: whole, but with nothing in it, as the copy of a storage just begun anew. 2: whole."""
    if db.damaged(path):
        return 0
    conn = sqlite3.connect(str(path))
    try:
        return 2 if any(conn.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone() for t in ("spools", "prints")) else 1
    except sqlite3.DatabaseError:       # not a table of PixxelSpool in it
        return 0
    finally:
        conn.close()


def newest() -> Optional[dict]:
    """The newest backup that can be restored: {name, kind, detail, time, size}. An empty one only when there is no other."""
    empty = None
    for b in db.list_backups():
        path = db.DATA_DIR / b["name"]
        try:
            key = (b["name"], path.stat().st_mtime)
            if key not in _sound:
                _sound[key] = _worth(path)
        except OSError:
            continue
        if _sound[key] == 2:
            return b
        empty = empty or (b if _sound[key] else None)
    return empty


def look() -> bool:
    """Is the database in use damaged? Tells the open pages the first time."""
    global found
    from .live import broadcast
    if stopped or not _look.acquire(blocking=False):
        return stopped or found
    try:
        if db.DB_PATH.exists() and not found and db.damaged(db.DB_PATH):
            found = True
            log.error("The database is damaged: %s", db.DB_PATH)
            broadcast({"type": "damaged"})
    except OSError as e:
        log.warning("Database not looked over: %s", e)
    finally:
        _look.release()
    return found


def look_soon() -> None:
    threading.Thread(target=look, daemon=True, name="rescue-look").start()


def watch() -> None:
    def run():
        time.sleep(FIRST_S)
        while True:
            look()
            time.sleep(EVERY_S)
    threading.Thread(target=run, daemon=True, name="rescue").start()


def stop(e) -> None:
    """The app cannot begin with this database."""
    global stopped
    stopped = True
    log.error("The database is damaged, PixxelSpool only offers to restore a backup: %s", e)


def restored() -> None:
    """A backup is in place (api/backups._restore)."""
    global found, stopped
    found, was, stopped = False, stopped, False
    if was and resume:
        try:
            resume()
        except Exception:
            log.exception("Not begun after the backup was restored")
            from . import host
            if host.can_restart():
                threading.Timer(1.0, host.restart, kwargs={"must": True}).start()


def state() -> dict:
    return {"damaged": found or stopped, "stopped": stopped, "backup": newest() if found or stopped else None}


def _page() -> str:
    from . import bundles, push, settings
    b = newest()
    words = json.dumps({"T": {k: push._tr(k) for k in RESCUE_TEXTS}, "backup": b, "lang": settings.lang()}, ensure_ascii=False).replace("<", "\\u003c")
    html = (bundles.STATIC / "rescue.html").read_text(encoding="utf-8")
    return html.replace("__LANG__", settings.lang()).replace("__TITLE__", escape(push._tr("The database is damaged"))).replace("__DATA__", words)


_THROUGH = ("/static/", "/api/auth", "/api/backups/restore", "/api/backup/restore", "/api/rescue")


async def gate(request: Request, call_next):
    """The last check before the app itself (api/access.install): who has no login does not get here with /api."""
    path = request.url.path
    if not stopped or path.startswith(_THROUGH):
        return await call_next(request)
    if path == "/":
        return HTMLResponse(_page(), headers={"Cache-Control": "no-store"})
    return JSONResponse({"error": "The database is damaged", "damaged": True, "stopped": True}, status_code=503)
