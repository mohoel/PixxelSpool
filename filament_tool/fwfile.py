"""The update file of a printer's firmware, on its way to the printer's SD card or USB stick.

In LAN-only mode a printer installs an update from its card. The user downloads the file from Bambu Lab and gives it to PixxelSpool,
which puts it there over the network, unchanged and under its own name. The update itself is started on the printer. Afterwards the
file can be deleted again: only one that PixxelSpool put there. firmware_files.json remembers it, "part" while it is not complete.
"""
from __future__ import annotations

import ftplib
import logging
import os
import re
import threading
import zipfile
from typing import Optional

from . import bambu, db, jsonfile, logic, printerfiles

log = logging.getLogger("firmware")
PATH = db.DATA_DIR / "firmware_files.json"
MOST = 2 * 1024 ** 3
NOT_THERE = str(logic.InventoryError("The file did not get onto the printer. Is its SD card or USB stick in, with enough space?"))
_VER = re.compile(r"\d{2}(?:\.\d{2}){3}")
# "offline-ota-n2s_v01.09.00.00-…zip": the model in the name of a file. Only what is known for sure, others are not judged
CODES = {"c11": ("P1P", "P1S"), "c12": ("P1P", "P1S"), "c13": ("X1E",), "n1": ("A1 mini",), "n2s": ("A1",), "o1d": ("H2D", "H2D Pro")}
_lock = threading.Lock()
_going: dict = {}       # printer -> share of the file that is on the card (0 to 1), while it is copied
_failed: dict = {}      # printer -> why the last one did not arrive


def _put(pid: str, entry: Optional[dict]) -> None:
    with _lock:
        d = jsonfile.load(PATH)
        d.pop(pid, None)
        if entry:
            d[pid] = entry
        jsonfile.save(PATH, d)


def about(pid: str) -> Optional[dict]:
    """The update file on this printer: {"name", "version", "size", "part", "going": 0…1 while it is copied, "error"}; None: there is none."""
    e = jsonfile.load(PATH).get(pid)
    e = e if isinstance(e, dict) and isinstance(e.get("name"), str) else None
    if pid in _going:
        return {**(e or {}), "going": round(_going[pid], 3)}
    if pid in _failed:
        return {**(e or {}), "error": _failed[pid]}
    return e


def checked(path, name: str, model: str, now: str = "") -> str:
    """The name of the file, as Bambu Lab gave it, when it can be an update for this model that has the version now."""
    name = re.sub(r" ?\(\d+\)(?=\.zip$)", "", name.replace("\\", "/").rsplit("/", 1)[-1].strip(), flags=re.I)        # "… (1).zip": downloaded twice
    if not name.lower().endswith(".zip"):
        raise logic.InventoryError("Choose the ZIP file from Bambu Lab, not unpacked")
    ver = _VER.search(name)
    if not ver or not re.fullmatch(r"[\w.+ \-]{5,200}", name) or name.startswith("."):
        raise logic.InventoryError("The file must have the name Bambu Lab gave it")
    try:
        with zipfile.ZipFile(path) as z:
            if not z.namelist():
                raise zipfile.BadZipFile
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        raise logic.InventoryError("The file is damaged or incomplete. Download it again.")
    m = re.match(r"offline-ota-([a-z0-9]+)_", name, re.I)
    fits = CODES.get(m[1].lower()) if m else None
    if fits and model and model not in fits:
        raise logic.InventoryError("This file is for another printer model")
    if now and ver[0] <= now:
        raise logic.InventoryError(f"The file is for version {ver[0]}, the printer already has {now}")
    return name


def _remove(f, name: str, size: Optional[int]) -> None:
    """size: what it must have to be the file from here, None: an incomplete one of any size."""
    f.voidcmd("TYPE I")
    try:
        have = f.size("/" + name)
    except ftplib.error_perm:
        return          # gone already
    if size is None or have == size:
        f.delete("/" + name)


def _close(f) -> None:
    try:
        f.quit()
    except Exception:       # noqa: BLE001  (the connection may be gone)
        pass


def send(pid: str, cfg: dict, path, name: str, done=lambda: None) -> None:
    """Copy it onto the card; runs in the background. The one put there before goes first, an incomplete one does not stay."""
    size, before = os.path.getsize(path), about(pid)
    _failed.pop(pid, None)
    _going[pid] = 0.0
    try:
        f = printerfiles._ftp(cfg)
        try:
            if before and before.get("name") and before["name"] != name:
                _remove(f, before["name"], None if before.get("part") else before.get("size"))
            ver = _VER.search(name)
            entry = {"name": name, "version": ver[0] if ver else "", "size": size}
            _put(pid, {**entry, "part": True})
            f.voidcmd("TYPE I")
            printerfiles.store(f, path, "/" + name, lambda n: _going.__setitem__(pid, n / size))
            if f.size("/" + name) not in (None, size):
                raise EOFError
        finally:
            _close(f)
        _put(pid, entry)
    except Exception as e:      # noqa: BLE001  (every printer fails in its own way)
        log.warning("Update file %s not copied to the printer: %s", name, e or repr(e))
        _failed[pid] = NOT_THERE
        e = jsonfile.load(PATH).get(pid)
        if isinstance(e, dict) and e.get("part"):
            try:
                drop(pid, cfg, keep_error=True)
            except logic.InventoryError:
                pass            # it stays known as incomplete and can be deleted later
    finally:
        _going.pop(pid, None)
        done()


def drop(pid: str, cfg: dict, keep_error: bool = False) -> None:
    """Delete it from the card again."""
    e = jsonfile.load(PATH).get(pid)
    if isinstance(e, dict) and e.get("name"):
        try:
            f = printerfiles._ftp(cfg)
            try:
                _remove(f, e["name"], None if e.get("part") else e.get("size"))
            finally:
                _close(f)
        except Exception as err:        # noqa: BLE001
            log.warning("Update file %s not deleted from the printer: %s", e["name"], err or repr(err))
            raise logic.InventoryError("The file could not be deleted from the printer")
    _put(pid, None)
    if not keep_error:
        _failed.pop(pid, None)


def forget(pid: str) -> None:
    """The printer was removed from PixxelSpool."""
    _failed.pop(pid, None)
    if pid in jsonfile.load(PATH):
        _put(pid, None)


def ready(t) -> None:
    """Only a printer that does nothing gets the file."""
    if bambu.job(t.snapshot())["state"] in bambu.BUSY:
        raise logic.InventoryError("The printer is still printing")
    if not bambu.startable(t):
        raise logic.InventoryError(bambu.not_startable(t) if t.state.get("status") == "connected" else "Printer is not connected")
