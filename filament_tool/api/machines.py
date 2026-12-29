"""Printers: connection, what they report, their cards and pictures."""
from __future__ import annotations

import json
import logging
import re
import os
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse

from .. import (actions, amsmatch, archive, bambu, db, firmware, fwfile, habuttons, hms, jobnames, jsonfile, kvalues, layernote, live, logic, misprints, notices, printqueue, push, scales, settings,
                spareparts, stats, taps, timelapse, wireless_reader)
from ..live import MOCK, broadcast, printer_id, printer_label, printers
from ..web import Body, Router
from . import ams, control, printfiles, signin, virtualprinter

router = Router()

# printer id -> {"key": [state, task, file], "since": when it ended, "hidden": hidden with its ×} of the finished or
# failed print the printer still shows. Kept in data/job_done.json: a restart (every update) no longer starts the
# hours of "Show finished prints" again.
_JOB_DONE = db.DATA_DIR / "job_done.json"
_job_done_lock = threading.Lock()


def _job_done_load() -> dict:
    return {k: v for k, v in jsonfile.load(_JOB_DONE).items() if isinstance(v, dict)}


def _job_done_save() -> None:
    try:
        jsonfile.save(_JOB_DONE, _job_done)
    except OSError as e:
        logging.getLogger("printer").warning("Finished print not saved: %s", e)


_job_done: dict = _job_done_load()


def sync_printers(reload: str = "") -> None:
    """Start threads for new printers, stop removed ones; reload one printer after its settings changed."""
    ids = [p["id"] for p in bambu.printers()]
    for pid in list(printers):
        if pid not in ids:
            printers.pop(pid).stop()
            control.cameras.pop(pid, None)
            if live.watch:
                live.watch.forget(pid)
            for r in wireless_reader.entries():     # a PixxelScale at its holder stands alone now; the same printer added again gets the same id
                if (r.get("at") or {}).get("printer") == pid:
                    scales.place(r["id"], None)
    for pid in ids:
        if pid not in printers:
            t = (bambu.MockPrinter if MOCK else bambu.BambuThread)(pid, _bambu_changed)
            t.start()
            printers[pid] = t
        elif pid == reload:
            printers[pid].reload()


ACTIVE_JOB = {"prepare", "running", "pause", "slicing", "init"}


def direct(pid: str) -> bool:
    """Is this printer connected directly and are AMS data available? A printer without an AMS counts once its
    full report has arrived (only the external holder), so its prints are checked and recorded as well."""
    t = printers.get(pid)
    trays = (t.state.get("trays") or []) if t else []
    return bool(t and t.state.get("status") == "connected" and trays
                and (t.state.get("ams_known") or any(x["name"].startswith("AMS") for x in trays)))


def _bambu_changed(pid: str, res: dict) -> None:
    # DRU-2: the next print runs: the last finished one is forgotten now, not only when someone looks at the card
    # (the same file again from the printer has the same task "local::<file>" and would count as long finished)
    t = printers.get(pid)
    if live.watch and live.watch.look(pid, t):      # a print began or ended: booked right away, not at the next look
        live.watch.wake()
    if pid in _job_done and t is not None and ((getattr(t, "state", None) or {}).get("job") or {}).get("state") in bambu.BUSY:
        with _job_done_lock:
            _job_done.pop(pid, None)
            _job_done_save()
    if res.get("trays") and direct(pid):
        from ..homeassistant import apply as apply_trays
        try:
            with db.session(write=True) as conn:        # a spool weighed at this moment keeps its weight
                r = apply_trays(conn, printers[pid].state["trays"], pid, printer_label(pid))
            if r["removed"]:
                t = threading.Timer(REMOVED_PUSH_DELAY, _push_removed, args=(r["removed"],))
                t.daemon = True
                t.start()
            _push_new_spools(pid)
            _auto_assign(pid)
            kvalues.look(pid, printers.get(pid), give=signin.adv_allowed())
        except Exception as e:
            logging.getLogger("bambu").warning("Stock sync (%s): %s", pid, e)
            if isinstance(e, sqlite3.OperationalError) and pid in printers:
                printers[pid]._sig = None       # locked: again with the next report
    global _arc_now
    now = printfiles.archive_printing()      # the archive shows which file is printing: a print started or ended
    try:
        dyed = _remember_colors(pid)
    except Exception as e:
        dyed = False
        logging.getLogger("bambu").warning("Colours of the print (%s): %s", pid, e)
    if now != _arc_now or dyed:
        _arc_now = now
        broadcast({"type": "archive"})
    broadcast({"type": "changed"})


_arc_now: dict = {}
_ran_key: dict = {}      # printer -> the running print and its slots, as last looked at


_tint: dict = {}         # printer -> (print, its colors), see tint()


def _print_colors(pid: str, t) -> list:
    """The colors of the running print (stats.recolor), from the spools in its slots."""
    here = {x.get("name"): x.get("color") for x in t.state.get("trays") or []}
    hx = lambda c: "#" + str(c or "").lstrip("#")[:6].upper()
    rows = [{"grams": r["need_g"] + r["used_g"], "hex": (r.get("spool") or {}).get("hex") or hx(here.get(r["slot"])), "fils": r["fils"], **{k: (r.get("spool") or {}).get(k) for k in ("line", "colors")}} for r in (ams.job_view(pid) or {}).get("rows") or []]
    return stats.recolor(rows)


def tint(pid: str) -> list:
    """[[filament, color of the file, color printed]] of the print that runs on this printer or ran last, [] when they are those of the file."""
    t = printers.get(pid)
    jb = bambu.job(t.snapshot()) if t else {}
    task = jb.get("task")
    if not task:
        return []
    if jb["state"] in ACTIVE_JOB:
        job = ams.current_job(pid)
        _tint[pid] = (task, _print_colors(pid, t) if job and job["fils"] else [])
    elif _tint.get(pid, ("",))[0] != task:       # PixxelSpool was started since: as it was recorded
        with db.session() as conn:
            r = conn.execute("SELECT * FROM prints WHERE substr(task, 1, ?) IN (?, ?) ORDER BY id DESC LIMIT 1", (len(task) + 1, task + "|", task + "@")).fetchone()
            if not r:           # not booked yet: asked again
                return []
            _tint[pid] = (task, stats._recolored(dict(r), stats._named(conn, json.loads(r["detail"] or "[]"))).get("recolor") or [])
    return _tint[pid][1]


def _remember_colors(pid: str) -> bool:
    """The running print's file keeps the colours it is really printed in (archive.ran). Only looked at again when
    the print, its slots or what lies in them changed."""
    from .. import archive
    t = printers.get(pid)
    arc = getattr(t, "archived", None) or {}
    job = ams.current_job(pid) if arc.get("sha") else None
    if not job or not job["fils"] or job["status"] not in ACTIVE_JOB or job["task"] != arc.get("task"):
        return False
    key = (arc["sha"], arc.get("plate"), json.dumps(job["fils"], sort_keys=True), json.dumps([(x.get("name"), x.get("color")) for x in t.state.get("trays") or []]),
           json.dumps(sorted(job["weights"])))
    if _ran_key.get(pid) == key:
        return False
    cols = _print_colors(pid, t)
    _ran_key[pid] = key
    return archive.ran(arc["sha"], arc.get("plate"), cols)


REMOVED_PUSH_DELAY = 30   # seconds: a spool only moved to another AMS slot is back (and its tag read) before that


_new_seen: set = set()   # Bambu tags already announced as "new spool in the AMS" since the start

# a spool with a sticker tag, scanned on the reader or taken off a PixxelScale shortly before an AMS slot without a Bambu
# tag fills up: it is the one put in there. PixxelSpool assigns it by itself (and, with advanced control, tells the printer); the note has an undo.
SCAN_FOR_AMS = 300   # seconds
# until, day: by time.monotonic() and by the clock. The clock may be set meanwhile, and a computer that sleeps stops the other one
recent_plain: dict = {"spool_id": None, "until": 0.0, "day": 0.0}
_untagged_look: dict = {}   # (printer, AMS slot) -> [type and color of such a spool, whether it is being read again since]
_untagged_seen: dict = {}   # printer -> AMS slots holding a spool without a Bambu tag, seen last time


def may_go_in(spool_id: int, secs: float = SCAN_FOR_AMS) -> None:
    recent_plain.update(spool_id=spool_id, until=time.monotonic() + secs, day=time.time() + secs)


def _wait_left() -> float:
    return min(recent_plain["until"] - time.monotonic(), recent_plain["day"] - time.time())


def waits_for(spool_id: int) -> int:
    """Seconds left in which the next AMS slot that fills up gets this spool, 0 = not waiting for it."""
    return max(0, round(_wait_left())) if recent_plain["spool_id"] == spool_id else 0


def not_waiting(spool_id: int) -> None:
    if recent_plain["spool_id"] == spool_id:
        recent_plain.update(spool_id=None)


# the window with what to put into the AMS (queueload.py) is open: {(printer, slot): (spool, until)}
_expected: dict = {}      # window -> {(printer, slot): (spool, until)}
_had: dict = {}           # printer -> {slot: its spool}, seen last time
_left: dict = {}          # (printer, slot) -> when a spool was taken out of it
_undone: dict = {}        # spool -> when somebody said that it is not in there after all
EXPECT_S = 180
NOT_AGAIN_S = 600


def expect(slots: list, win: str = "") -> None:
    """These slots wait for these spools, [(printer, entity, spool id)], none: no more. win: which window says so, another device may have one, too."""
    now = time.monotonic()
    for k in [k for k, w in _expected.items() if k == win or all(until < now for _, until in w.values())]:
        del _expected[k]
    if slots:
        _expected[win] = {(pid, ent): (sid, now + EXPECT_S) for pid, ent, sid in slots}


def undone(spool_id: int) -> None:
    """An assignment was taken back: this spool is not assumed again by itself for a while."""
    _undone[spool_id] = time.monotonic()


def _awaited(pid: str, tray: dict) -> list:
    """The spools that may be the one that just went into this slot: the one planned for it, then the others still to come, when the
    printer names the filament (lies_there compares) or only one is left. Not that one where a spool was just taken out: it may be back."""
    now, k = time.monotonic(), (pid, tray["entity"])
    open_ = {x: sid for w in _expected.values() for x, (sid, until) in w.items() if x[0] == pid and until > now and now - _undone.get(sid, -NOT_AGAIN_S) >= NOT_AGAIN_S}
    own = open_.pop(k, None)
    rest = [sid for sid in dict.fromkeys(open_.values()) if sid != own]
    named = str(tray.get("type") or "").lower() not in ("", "empty", "?")
    back = now - _left.get(k, -NOT_AGAIN_S) < NOT_AGAIN_S
    return ([own] if own else []) + (rest if named or not own and len(rest) == 1 and not back else [])


def _put_in(pid: str, tray: dict, sp: dict) -> None:
    """PixxelSpool assumed that this spool went into the slot: said on the page and in the bell, both can undo it."""
    broadcast({"type": "changed"})
    pname, sid = printer_label(pid), sp["id"]     # DRU-5: with several printers the toast and the bell say which one
    broadcast({"type": "autoassign", "spool": sp, "slot": tray["name"], "printer": pid, "printer_name": pname})
    # also in the bell (and as push): the note goes after a few seconds; the spool's sheet can undo it
    what, key = f"{sp.get('line') or ''} {sp.get('color_name') or ''}".strip(), f"autoassign:{sid}:{int(time.time())}"
    if pname:
        notices.add("newspool", key, "{0} assigned to {1} ({2}).", [what, tray["name"], pname], link=f"spool:{sid}")
    else:
        notices.add("newspool", key, "{0} assigned to {1}.", [what, tray["name"]], link=f"spool:{sid}")
    control.send_slot(tray)


def lies_there(tray: dict, sid: int, sure: bool = True) -> Optional[dict]:
    """A spool is said to lie in this slot, assign it there. sure: somebody said so just now; else only one without a chip and not when the
    printer names another filament. None: nothing (known) is in there, another spool is, or the AMS names this one itself."""
    ext = not str(tray["name"]).startswith("AMS ")
    if not amsmatch.no_tag_tray(tray) or tray.get("reading") or tray.get("spool") and not ext:
        return None
    # the AMS says itself which Bambu spool is in, during a print only after it; an external holder never
    later = ext or ((printers[tray["printer"]].state.get("job") or {}).get("state") or "") in ACTIVE_JOB
    try:
        with db.session(write=True) as conn:
            sp = logic.get_spool(conn, sid)
            if sp["status"] == "empty" or sp["ams_slot"] or ams._chip(sp) and not (sure and later):
                return None
            named = tray.get("type") if str(tray.get("type") or "").lower() not in ("", "empty", "?") else ""
            if not sure and named and (not archive._same_type(db.material(sp["line"]), named) or archive.de00(sp["hex"], tray.get("color")) > archive.COLOR_TOL):
                return None
            if tray.get("spool"):       # an external holder has no sensor: what hung there goes back into the storage
                actions.put_back(conn, tray["spool"]["id"])
                tray = {**tray, "spool": None}
            sp = amsmatch.assign_ams(conn, tray, sid)
            if not sure:
                conn.execute("UPDATE spools SET ams_auto = 1 WHERE id = ?", (sid,))
    except logic.InventoryError:
        return None
    for w in _expected.values():
        for k in [k for k, (s, _) in w.items() if s == sid]:
            del w[k]
    if sure:
        broadcast({"type": "changed"})
        control.send_slot(tray)
    else:
        _put_in(tray["printer"], tray, sp)
    return sp


def sticker_moved(uid: str, was: Optional[int], now: Optional[int] = None) -> None:
    """A sticker on the reader was taken off one spool (was) and is on another now (now: one the AMS can't read; None: it can,
    or it is a color sample): the next AMS slot and the scale it hangs on go by the new one."""
    if now:
        may_go_in(now)
    elif was:
        not_waiting(was)
    scales.sticker_moved(uid)


def _auto_assign(pid: str) -> None:
    view = [t for t in ams.view(pid) if str(t.get("name", "")).startswith("AMS ")]
    occ = {t["entity"] for t in view if amsmatch.no_tag_tray(t) and not t.get("reading")}    # DRU-3: tag still being read
    before = _untagged_seen.get(pid)
    for t in view:      # read once more: another type or color says that somebody swapped it, too quickly for the AMS to see the slot empty
        k = (pid, t["entity"])
        if t.get("reading"):
            if t["entity"] in (before or ()):
                occ.add(t["entity"])
                _untagged_look.get(k, [None, True])[1] = True
        elif t["entity"] in occ:
            look, was = (t.get("type"), str(t.get("color") or "")[:7].lower()), _untagged_look.get(k)
            if was and was[1] and was[0] != look and t["entity"] in (before or ()):
                before = before - {t["entity"]}
            _untagged_look[k] = [look, False]
    _untagged_seen[pid] = occ
    had, _had[pid] = _had.get(pid) or {}, {t["entity"]: t["spool"]["id"] for t in view if t.get("spool")}
    _left.update({(pid, e): time.monotonic() for e in had if e not in _had[pid]})
    # only a slot that just filled up (not one whose spool was unassigned by hand)
    new = [t for t in view if before is not None and t["entity"] in occ - before and t.get("assignable")]
    if len(new) == 1:
        scales.look_off()
    scan = recent_plain["spool_id"] if len(new) == 1 and _wait_left() >= 0 else None      # what was in somebody's hand a moment ago comes first
    for t in list(new):
        got = next((sid for sid in dict.fromkeys(([scan] if scan else []) + _awaited(pid, t)) if lies_there(t, sid, sure=False)), None)
        if got:
            new.remove(t)
            if got == scan:
                recent_plain.update(spool_id=None)
    sid = recent_plain["spool_id"]
    if len(new) != 1 or not sid or _wait_left() < 0:
        return
    recent_plain.update(spool_id=None)
    try:
        with db.session(write=True) as conn:
            sp = amsmatch.assign_ams(conn, new[0], sid)
            conn.execute("UPDATE spools SET ams_auto = 1 WHERE id = ?", (sid,))      # shown as "assigned by PixxelSpool"
    except logic.InventoryError:
        return
    _put_in(pid, new[0], sp)


def _push_new_spools(pid: str) -> None:
    """Push "new spool in the AMS" once per unknown Bambu tag (the app shows its own dialog)."""
    for t in ams.view(pid):
        uuid = t.get("tray_uuid")
        if not uuid or t.get("spool") or uuid in _new_seen:
            continue
        _new_seen.add(uuid)
        m = t.get("match")
        name = f"{m['line']} {m['color']}".strip() if m else t.get("label") or t.get("type") or ""
        title, args = "New spool in the AMS: {0} in {1}. Add it to storage?", [name, t["name"]]
        if notices.remember("newspool", f"newspool:{uuid}", title, args):     # DRU-9: once, also over a restart
            push.notify("newspool", title, args, key=f"newspool:{uuid}")


def _push_removed(ids: list) -> None:
    """Push "taken out of the AMS" with the storage slot the spool belongs to (push kind "removed", off by default)."""
    if "removed" not in push.kinds():
        return
    de = settings.lang() == "de"
    with db.session() as conn:
        for sid in ids:
            r = conn.execute(logic.SPOOL_SELECT + " WHERE s.id = ?", (sid,)).fetchone()
            if not r or r["ams_slot"] or not r["needs_return"]:
                continue   # back in the AMS (moved to another slot) or already put back
            color = (r["name_de"] if de else r["name_en"]) or r["color_name"] or ""
            name = " ".join(x for x in (r["line"], color) if x)
            if r["slot_id"]:
                push.notify("removed", "Taken out of the AMS: {0} goes back to slot {1}", [name, r["slot_id"]],
                            link="slot:" + r["slot_id"], key=f"removed:{sid}", buttons=lambda: taps.for_spool(sid, f"removed:{sid}"))
            else:
                push.notify("removed", "Taken out of the AMS: {0} has no storage slot yet", [name], key=f"removed:{sid}")


@router.get("/api/bambu/config")
def bambu_config_get():
    """Configured printers (without access codes) with their connection state."""
    cfg = bambu.public_config()
    for p in cfg["printers"]:
        st = printers[p["id"]].state if p["id"] in printers else {}
        p["state"] = {k: v for k, v in st.items() if k in ("status", "detail", "offline", "seen", "starting")}
        t = printers.get(p["id"])
        p["firmware"] = firmware.check(t.snapshot(), p["model"]) if t else None
        if p["firmware"]:
            p["firmware"]["file"] = fwfile.about(p["id"])
        p["updating"] = firmware.run(p["id"], t)
    return cfg


# ------------------------------------------------------------ the update file for a printer without the cloud (fwfile.py)

def _fw_printer(pid: str):
    t = printers.get(pid)
    if not t or t.state.get("status") != "connected":
        raise logic.InventoryError("Printer is not connected")
    if pid in fwfile._going:
        raise logic.InventoryError("The update file is being copied already")
    return t


@router.get("/api/printer/{pid}/firmware")
def printer_firmware(pid: str):
    """The update file on the printer and how far it is while it is copied."""
    return {"file": fwfile.about(pid)}


@router.post("/api/printer/{pid}/firmware")
async def printer_firmware_send(pid: str, request: Request, name: str = ""):
    """Copy the update file (the body, unchanged) onto the printer's SD card or USB stick. It answers when the file is here, the copying goes on."""
    fwfile.ready(_fw_printer(pid))
    fd, tmp = tempfile.mkstemp(prefix="firmware-", suffix=".upload", dir=db.DATA_DIR)
    kept = False
    try:
        size = 0
        with os.fdopen(fd, "wb") as fh:
            async for chunk in request.stream():
                size += len(chunk)
                if size > fwfile.MOST:
                    raise logic.InventoryError("File too large")
                fh.write(chunk)
        if not size:
            raise logic.InventoryError("No file received")
        await run_in_threadpool(_fw_send, pid, tmp, name)
        kept = True
    finally:
        if not kept:
            os.unlink(tmp)
    return {"file": fwfile.about(pid)}


def _fw_send(pid: str, tmp: str, name: str) -> None:
    cfg = bambu.get(pid) or {}
    name = fwfile.checked(tmp, name, bambu.model_name(cfg.get("serial") or ""), firmware.installed(_fw_printer(pid).snapshot()))
    with printfiles._reprint_lock:      # nothing is started on it meanwhile
        t = _fw_printer(pid)
        fwfile.ready(t)
        if pid in printfiles.reprinting or control.starting(pid):
            raise logic.InventoryError("A print file is on its way to this printer already")
        printfiles.reprinting.add(pid)
        fwfile._going[pid] = 0.0

    def done():
        with printfiles._reprint_lock:
            printfiles.reprinting.discard(pid)
        Path(tmp).unlink(missing_ok=True)
        broadcast({"type": "queue"})
    threading.Thread(target=fwfile.send, args=(pid, cfg, tmp, name, done), name=f"firmware-{pid}", daemon=True).start()


@router.delete("/api/printer/{pid}/firmware")
def printer_firmware_delete(pid: str):
    """Delete the update file from the printer again."""
    t = _fw_printer(pid)
    if bambu.updating(t.snapshot()):
        raise logic.InventoryError(bambu.UPDATING)
    fwfile.drop(pid, bambu.get(pid) or {})
    return {"file": fwfile.about(pid)}


@router.put("/api/bambu/config")
def bambu_config_put(payload: dict = Body()):
    """Add a printer (no "id") or change one: {"id"?, "name", "ip", "serial", "code"}. The connection is tested first."""
    before = bambu.name_of(payload["id"]) if payload.get("id") else None
    was = (bambu.get(payload["id"]) or {}).get("serial") if before else None
    try:
        res = bambu.save_printer(payload.get("id") or None, payload.get("name") or "", payload.get("ip"),
                                 payload.get("serial"), payload.get("code"), test=not MOCK)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    if before and was == (bambu.get(res["id"]) or {}).get("serial"):       # not when another printer was entered in its place
        with db.session(write=True) as conn:
            spareparts.printer_renamed(conn, before, bambu.name_of(res["id"]))
    if was and was != (bambu.get(res["id"]) or {}).get("serial"):       # another printer: its build plate was never said to be empty
        with db.session(write=True) as conn:
            printqueue.ensure(conn)
            printqueue.unclear(conn, res["id"])
    control.cameras.pop(res["id"], None)
    sync_printers(reload=res["id"])
    virtualprinter.refresh()
    broadcast({"type": "changed"})
    return {"ok": True, **res, **bambu.public_config()}


@router.post("/api/bambu/printers/{pid}/on")
def bambu_printer_on(pid: str, payload: dict = Body()):
    """Switch the connection to one printer on or off; credentials are kept."""
    bambu.set_on(pid, bool(payload.get("on")))
    sync_printers(reload=pid)
    broadcast({"type": "changed"})
    return bambu.public_config()


@router.delete("/api/bambu/config")
def bambu_config_delete(printer: str = ""):
    """Remove a printer (default: the only one). Spools in its AMS are marked 'to be put back'."""
    pid = printer or next(iter(printers), "")
    bambu.delete_printer(pid)
    virtualprinter.refresh()
    _pimg_path(pid).unlink(missing_ok=True)     # #169: the same printer added again gets the same id
    timelapse.forget(pid)
    fwfile.forget(pid)
    # Q8: its button, its plug and queue entries fixed to it go with it (the same printer added again gets the same id)
    habuttons.remove(pid)
    with settings._lock:
        plugs = dict(settings.load().get("plugs") or {})
        if plugs.pop(pid, None):
            settings.save({"plugs": plugs})
        meters = dict(settings.load().get("meters") or {})
        if meters.pop(pid, None):
            settings.save({"meters": meters})
        own = dict(settings.load().get("ams_meters") or {})
        if any(k.startswith(pid + ":") for k in own):
            settings.save({"ams_meters": {k: v for k, v in own.items() if not k.startswith(pid + ":")}})
        beads = dict(settings.load().get("ams_desiccant") or {})
        if any(k.startswith(pid + ":") for k in beads):
            settings.save({"ams_desiccant": {k: v for k, v in beads.items() if not k.startswith(pid + ":")}})
    control.start_pending.pop(pid, None)
    control.sent_entry.pop(pid, None)
    sync_printers()
    with db.session() as conn:
        for r in conn.execute("SELECT id FROM spools WHERE printer_id = ? AND ams_slot IS NOT NULL", (pid,)).fetchall():
            amsmatch.taken_out(conn, r["id"])
        printqueue.printer_gone(conn, pid)
    broadcast({"type": "changed"})
    return {"ok": True, **bambu.public_config()}


# ------------------------------------------------------------ #169: own picture per printer
# The browser scales the picture down to card size (about 160 px) before upload, so only small files arrive here.
PIMG_DIR = bambu.IMAGE_DIR
_PIMG_TYPES = {b"RIFF": "image/webp", b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg"}


def _pimg_path(pid: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", pid or ""):
        raise logic.InventoryError("Unknown printer")
    return PIMG_DIR / f"{pid}.img"


@router.get("/api/printer/{pid}/image")
def printer_image_get(pid: str):
    p = _pimg_path(pid)
    if not p.exists():
        return JSONResponse({"detail": "No picture"}, status_code=404)
    head = p.read_bytes()[:4]
    kind = next((v for k, v in _PIMG_TYPES.items() if head.startswith(k)), "application/octet-stream")
    return FileResponse(p, media_type=kind, headers={"Cache-Control": "private, max-age=31536000"})   # the URL carries ?v=<mtime>


@router.put("/api/printer/{pid}/image")
async def printer_image_put(pid: str, request: Request):
    if pid not in {p["id"] for p in bambu.public_config()["printers"]}:
        raise logic.InventoryError("Unknown printer")
    blob = await request.body()
    if not blob or not any(blob.startswith(k) for k in _PIMG_TYPES) or (blob.startswith(b"RIFF") and blob[8:12] != b"WEBP"):
        raise logic.InventoryError("Please choose a picture (PNG, JPEG or WebP)")
    if len(blob) > 512 * 1024:
        raise logic.InventoryError("The picture is too large")
    jsonfile.write(_pimg_path(pid), blob)
    broadcast({"type": "changed"})
    return {"ok": True, "image": bambu.image_version(pid)}


@router.delete("/api/printer/{pid}/image")
def printer_image_delete(pid: str):
    _pimg_path(pid).unlink(missing_ok=True)
    broadcast({"type": "changed"})
    return {"ok": True}


def _live3d(arc: dict) -> Optional[dict]:
    """The archived file of a running print, its plate and the colours it is printed in, for the live 3D view."""
    from .. import archive
    m = archive.meta(arc["sha"])
    p = next((x for x in (m or {}).get("plates") or [] if x.get("plate") == arc.get("plate")), None)
    return {"sha": arc["sha"], "plate": p["plate"], "colors": (p.get("ran") or {}).get("colors") or None} if p else None


UNCLEAR = "PixxelSpool does not understand what the printer reports"      # the page knows it (devices.js)


def _printer_card(pid: str, t) -> dict:
    head = {"id": pid, "printer_name": bambu.name_of(pid), "model": bambu.model_name(t._serial), "status": t.state.get("status", "off"), "detail": t.state.get("detail", ""),
            "offline": bool(t.state.get("offline")), "starting": bool(t.state.get("starting")), "seen": t.state.get("seen"),
            "image": bambu.image_version(pid), "updating": firmware.run(pid, t)}
    plug = ((live.ha.state.get("plugs") if live.ha else None) or {}).get(pid)
    if plug:        # its plug in Home Assistant: switchable also while the printer is off
        head["plug"] = plug
    if t.state.get("status") != "connected":
        return {**head, "connected": False}
    snap = t.snapshot()
    # refuses commands of others (Bambu's authorization control): said by the printer itself, or found out by a refusal
    head["locked"] = bool(t.state.get("locked")) or bambu.signed(snap.get("print") or {})
    pv = bambu.printer_view(snap, bambu.model_name(t._serial))
    t.held(pv["ctl"])
    pr = snap.get("print") or {}
    pv["messages"] = hms.decode(pr.get("hms"), pr.get("print_error"), t._serial, settings.lang(), bool(settings.load().get("hms_quiet")))
    if pv["messages"]:       # without those switched off under Options > Alerts, and a print cancelled by the user
        off = notices.silent(pid)
        pv["messages"] = [m for m in pv["messages"] if m["ecode"] not in off]
    if settings.load().get("lan_control"):
        hms._actions(hms._dev(t._serial))       # there before the first error comes
        if m := hms.asks(pv["messages"], pr.get("print_error")):
            m["answers"] = hms.answers(pr.get("print_error"), t._serial, pv["state"], pv["at_module"])
            m["error"] = int(pr["print_error"])
    ids = {n["filament_id"] for n in pv["mounted"] + pv["rack"] if n.get("filament_id")}
    if ids:
        with db.session() as conn:
            names = {}
            for fid in ids:
                r = conn.execute("SELECT l.name FROM products p JOIN lines l ON l.id = p.line_id WHERE p.material_id = ? LIMIT 1",
                                 (fid,)).fetchone()
                if r:
                    names[fid] = r["name"]
            for n in pv["mounted"] + pv["rack"]:        # the color last printed with it, when it is in the catalog: its swatch opens it
                if n.get("filament_id") and n.get("color"):
                    n["product"] = next(iter(amsmatch.ams_products(conn, n)), None)
        for n in pv["mounted"] + pv["rack"]:
            fid = n.get("filament_id") or ""
            n["filament"] = names.get(fid) or bambu.generic_name(fid) or fid
    # #192: readable name, or the one given while it ran; "file" is what the printer reports (renaming is keyed by it)
    pv["file"] = pv.get("name") or ""
    pv["task"] = bambu.job(snap)["task"]        # "Cancel print?" is about this one (api/control.py)
    pv["name"], pv["project"] = jobnames.shown(pv["file"]), jobnames.get(pv["file"]).get("project", "")
    if pv["calibration"]:       # no print: nothing to rename
        pv.update(name=jobnames.of_job(pv), project="", layer=None, layers=None)
    pv["layer_note"] = layernote.of(pid)
    arc = getattr(t, "archived", None) or {}
    if arc.get("sha") and pv["state"] in ACTIVE_JOB and not pv["calibration"] and arc.get("task") == bambu.job(snap)["task"]:
        pv["live3d"] = _live3d(arc)      # its paths are there: it can be watched growing in 3D
        if pv["live3d"] and live.watch and (cut := live.watch.cut(pid)):
            pv["live3d"]["cut"] = cut
    # a finished or cancelled print stays on the printer until the next one starts; hide it after a while (Options ›
    # Printer › Show finished prints) or at once with its × until the next print. Its end counts, not the moment
    # someone looked: the time the print was booked (prints.ts), else when it was first seen like this.
    st = pv.get("state")
    if st in ("finish", "failed"):
        jb = bambu.job(snap)
        key = [st, jb["task"] or jb["name"], pv["file"]]       # not the shown name: renaming the job keeps the time
        with _job_done_lock:
            seen = _job_done.get(pid)
            if not seen or seen.get("key") != key:
                seen = _job_done[pid] = {"key": key, "since": _job_booked(key[1])[0] or time.time(), "hidden": False}
                _job_done_save()
        if st == "failed" and not pv["calibration"]:
            pv["over"] = _over(pid, seen, key[1])
        hide_h = settings.load().get("job_done_h", 12)   # 0 = keep it until the next print
        pv["job_done_old"] = bool(seen.get("hidden")) or (bool(hide_h) and time.time() - float(seen.get("since") or 0) > hide_h * 3600)
    elif st in bambu.BUSY and pid in _job_done:   # the next print runs: forget the last one (not on a gap in the data)
        with _job_done_lock:
            _job_done.pop(pid, None)
            _job_done_save()
    return {**head, "connected": True, **pv}


def _over(pid: str, seen: dict, task: str) -> Optional[dict]:
    """The recorded print behind the one that was not finished: "What happened?" in the card asks and answers for it. Its id is
    kept with the end of the print: one started on the printer has no id of its own to find it by after a restart."""
    if not seen.get("print") and (n := (live.watch.booked_as(pid, task) if live.watch else 0) or _job_booked(task)[1]):
        with _job_done_lock:
            seen["print"] = n
            _job_done_save()
    if not seen.get("print"):
        return None
    with db.session() as conn:
        r = conn.execute("SELECT * FROM prints WHERE id = ?", (seen["print"],)).fetchone()
        if not r or r["state"] != "failed" or (r["reached"] or 0) < 1:      # removed, or nothing was printed yet
            return None
        file = stats._archived(dict(r))
        was = printqueue.came_from(conn, pid, file["archive"], file["plate"]) if file["archive"] else None
        return {"id": r["id"], "grams": r["grams"], "cost": r["cost"], **file, "queued": was and ("again" if was["again"] else "yes"), **misprints.about(conn, r)}


def _job_booked(task: str) -> tuple:
    """(when the print with this task id ended, its id among the recorded ones): the time it was booked for the statistics (watcher.Watcher books it
    when the printer reports the end, whether or not anyone looks at the card), 0 if unknown. Not for a print started
    on the printer without a job id ("local::<file>"): an earlier print of the same file would answer."""
    if not task or task.startswith("local::"):
        return 0, 0
    try:
        with db.session() as conn:
            like = re.sub(r"([\\%_])", r"\\\1", task)      # booked as "<task>|<day>" or "<task>@<start>|<day>"
            r = conn.execute("SELECT id, ts FROM prints WHERE task LIKE ? ESCAPE '\\' OR task LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 1",
                             (like + "|%", like + "@%")).fetchone()
        t = time.mktime(time.strptime(r["ts"], "%Y-%m-%d %H:%M:%S")) if r and r["ts"] else 0
        return (t, r["id"]) if 0 < t <= time.time() else (0, 0)
    except (sqlite3.Error, ValueError, OverflowError):
        return 0, 0


@router.post("/api/printer/{pid}/job_done/hide")
def printer_job_hide(pid: str):
    """The × on a finished or failed print in the printer card: hidden until the next print starts."""
    with _job_done_lock:
        seen = _job_done.get(pid)
        if not seen:
            raise logic.InventoryError("No finished print to hide")
        seen["hidden"] = True
        _job_done_save()
    broadcast({"type": "changed"})
    return {"ok": True}


@router.get("/api/printer")
def printer_status():
    """Printer cards: one entry per configured printer (details only while connected)."""
    def card(pid: str, t) -> dict:
        try:
            return _printer_card(pid, t)
        except (TypeError, ValueError, AttributeError, KeyError, IndexError, OverflowError) as e:      # one never takes the others away
            t._failed("card not drawn", e)
            return {"id": pid, "printer_name": bambu.name_of(pid), "connected": False, "status": "error", "detail": UNCLEAR, "offline": False, "seen": None, "image": None}
    return {"printers": [card(pid, t) for pid, t in list(printers.items())]}


@router.get("/api/bambu/raw")
def bambu_raw(printer: str = ""):
    """A printer's full state as reported (for debugging)."""
    t = printers.get(printer_id(printer))
    return t.snapshot() if t else {}
