"""What a second look at the changes since 1.5.0 found: a corrected order in two parcels, a slot kept for an order taken back, a spool dragged
out of a storage without a reserve, a preparation reported twice, a locked database, a plug during a firmware update, pictures for Home Assistant."""
import json
import sqlite3
import struct
import zlib
from pathlib import Path
from urllib.parse import quote

from helper import (DATA, ROOT, Client, begin, clear, done, mock_printer, new_spool, ok, printer, prints, put_in, step, tray, unit, watcher)
from filament_tool import db, homeassistant, main, orderbook, settings, shelves
from filament_tool.api import hass, machines

begin()
c = Client(main.app)
one = lambda sql, *a: db.connect().execute(sql, a).fetchone()


def run(sql, *a):
    with db.session(write=True) as conn:
        return conn.execute(sql, a).lastrowid


# two parcels: A came on the 5th, on the 20th C instead of B. The order is corrected: B out, C in
A, B, C = [r[0] for r in db.connect().execute("SELECT id FROM products WHERE bambu_no IS NOT NULL ORDER BY id LIMIT 3")]
here = lambda p, day, order=None: run("INSERT INTO spools (product_id, status, weight_g, order_id, created_at, received_at) VALUES (?, 'stored', 1000, ?, ?, ?)", p, order, f"{day} 10:00:00", day)
item = lambda p, n=1: {"id": p, "name": "P", "qty": n, "total": 19.99, "price": 19.99, "paid": 19.99, "refill": False}
here(A, "2026-12-05", "o1")
x = here(C, "2026-12-20")
settings.save({"shop_list": [{"id": B, "since": "2026-12-01 10:00:00", "qty": 1, "state": "ordered", "order": "o1"}],
               "orders": [{"id": "o1", "date": "2026-12-01", "items": [item(A), item(B)], "total": 39.98, "subtotal": 39.98, "shipping": 0}]})
with db.session(write=True) as conn:
    orderbook.edit_order(conn, "o1", lines=[{"id": A, "qty": 1, "total": 19.99}, {"id": C, "qty": 1, "total": 19.99}])
ok("the color that came instead belongs to the order", one("SELECT order_id FROM spools WHERE id = ?", x)[0] == "o1")
ok("... and is not on its way", not [e for e in settings.load()["shop_list"] if e["id"] == C and e.get("state") == "ordered"], settings.load()["shop_list"])

# months later the same order is corrected: what was bought elsewhere since is not of it
run("DELETE FROM spools")
here(A, "2026-06-05", "o1")
x = here(B, "2026-11-20")
settings.save({"shop_list": [], "orders": [{"id": "o1", "date": "2026-06-01", "items": [item(A)], "total": 19.99, "subtotal": 19.99, "shipping": 0}]})
with db.session(write=True) as conn:
    orderbook.edit_order(conn, "o1", lines=[{"id": A, "qty": 1, "total": 19.99}, {"id": B, "qty": 1, "total": 19.99}])
ok("a color added months later: a spool from elsewhere stays without this order", one("SELECT order_id FROM spools WHERE id = ?", x)[0] is None)

# a slot kept for a color on its way, an older spool of it lies elsewhere
slot = one("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos LIMIT 1")[0]
kept = lambda: [s["id"] for s in c.get("/api/overview").json()["slots"] if s.get("keep")]
for came in (False, True):
    run("DELETE FROM spools")
    run("INSERT INTO spools (product_id, status, in_cabinet, ams_slot, created_at) VALUES (?, 'in_use', 0, 'AMS 1 · Slot 1', '2026-01-01 10:00:00')", A)
    settings.save({"orders": [], "shop_list": [{"id": A, "state": "ordered", "order": "o1", "qty": 1, "since": "2026-12-27 10:00:00"}]})
    with db.session(write=True) as conn:
        shelves.keep_ordered(conn, {slot: A})
    ok("kept while it is on its way", kept() == [slot], kept())
    if came:
        run("INSERT INTO spools (product_id, status, in_cabinet, created_at) VALUES (?, 'stored', 0, '2026-12-28 10:00:00')", A)
    settings.save({"shop_list": []})
    ok("it came and has no slot yet: still kept" if came else "the order is taken back: free again, whatever else is there", kept() == ([slot] if came else []), kept())
run("DELETE FROM spools")
gone = run("INSERT INTO spools (product_id, status) VALUES (?, 'stored')", B)
settings.save({"shop_list": [{"id": A, "state": "ordered", "order": "o1", "qty": 1, "since": "2026-12-27 10:00:00"}]})
with db.session(write=True) as conn:
    shelves.keep_ordered(conn, {slot: A})
run("DELETE FROM spools WHERE id = ?", gone)
new = run("INSERT INTO spools (product_id, status, in_cabinet, created_at) VALUES (?, 'stored', 0, '2026-12-28 10:00:00')", A)
settings.save({"shop_list": []})
ok("the new spool gets the number of a deleted one: the slot is still kept", new == gone and kept() == [slot], (new, gone, kept()))
run("DELETE FROM spools")

# a color twice in a storage with one spool per color, no reserve: one of them goes into a storage that takes several
cab = {**settings.load()["cabinets"][0], "rows": 3, "per_row": 4, "multi": False}
c.post("/api/layout", json={"cabinets": [cab, {**cab, "key": "", "code": "ZZ", "name": "Second", "rows": 1, "per_row": 4, "multi": True}], "reserves": []})
a, b, free = [r[0] for r in db.connect().execute("SELECT id FROM slots WHERE kind = 'cabinet' AND id NOT LIKE 'ZZ%' ORDER BY row, pos LIMIT 3")]
z = one("SELECT id FROM slots WHERE id LIKE 'ZZ%' ORDER BY row, pos LIMIT 1")[0]
two = [run("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 1)", A, s) for s in (a, b)]
plan = lambda to: [(s["spool"]["id"], s["to"]) for s in c.get("/api/tidy?by=line&pin=" + quote(json.dumps({two[1]: to}))).json()["steps"]]
ok("dragged into a storage that takes several of a color", plan(z) == [(two[1], z)], plan(z))
ok("... not within the one that takes one of each", not plan(free), plan(free))


# the last percent of the preparation comes twice (a printer reports every second): it is no filament
AMS, ID = unit(tray(0)), dict(subtask_id="5", task_id="5")
for restart in (True, False):
    clear()
    p, w = printer(weights={"AMS 1 · Slot 1": 110}), watcher()
    s = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", s)
    step(p, w, gcode_state="PREPARE", mc_percent=0, ams_mapping=[0], subtask_name="x", layer_num=0, total_layer_num=27, **ID)
    for pct in (0, 10, 30, 30, 30):
        step(p, w, mc_percent=pct)
    if restart:
        p, w = printer(weights={"AMS 1 · Slot 1": 110}), watcher()
    step(p, w, gcode_state="RUNNING", mc_percent=31, layer_num=2, total_layer_num=27, mc_remaining_time=9, subtask_name="x", ams=AMS, ams_mapping=[0], **ID)
    step(p, w, gcode_state="FAILED")
    got = [x["grams"] for x in prints()]
    ok("one percent printed" + (", PixxelSpool was started again" if restart else ""), len(got) == 1 and got[0] < 3, got)

# the reason the printer said is not lost when the database is locked just then
clear()
w = watcher()
w._stop_err["t1"], w._ran_on["t1"] = ("7", 50, "03008003"), 0
real = db.session


def locked(*a, **k):
    raise sqlite3.OperationalError("database is locked")


db.session = locked
try:
    w._why("t1", "7", 50, 1, False)
except sqlite3.OperationalError:
    pass
db.session = real
ok("locked: the stop is still known at the next look", w._stop_err.get("t1") == ("7", 50, "03008003") and "t1" in w._ran_on, w._stop_err)

# the plug while the printer installs its firmware: the page asks
mock_printer("p1", {"print": {"gcode_state": "IDLE", "upgrade_state": {"status": "FLASHING", "dis_state": 2, "progress": "40"}}})
settings.save({"plugs": {"p1": "switch.p1"}, "ha_url": "http://127.0.0.1:1", "ha_token": "x"})
off = []
homeassistant.switch = lambda ent, on: off.append((ent, on))
r = c.post("/api/printer/plug", json={"printer": "p1", "on": False})
said = r.json().get("error") or r.json().get("detail") or r.text
js = (ROOT / "filament_tool/static/js/printercard.js").read_text(encoding="utf-8")
ok("the page asks back for what the server says", r.status_code == 409 and not off and f'tr("{said}")' in js, (r.status_code, said))
r = c.post("/api/printer/plug", json={"printer": "p1", "on": False, "force": True})
ok("... and after a yes it is off", r.status_code == 200 and off == [("switch.p1", False)], (r.text, off))

# the picture for Home Assistant: asked for before the print is booked, and a damaged one
mock_printer("p1", {"print": {"gcode_state": "FINISH", "subtask_id": "77", "task_id": "77", "subtask_name": "Vase", "mc_percent": 100}})
machines._tint.clear()
ok("not booked yet: nothing kept", machines.tint("p1") == [] and "p1" not in machines._tint, machines._tint)
part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
z = zlib.compress(b"".join(b"\0" + bytes([0, 174, 66, 255] * 8) for _ in range(8)))
f = Path(DATA) / "pic.png"
hass._ha_picture = lambda pid: f
machines.tint = lambda pid: [[1, "#00AE42", "#FF0000"]]
for n, data in (("damaged", z[:6] + b"\xff\xff\xff" + z[9:]), ("whole", z)):
    data = b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 6, 0, 0, 0)) + part(b"IDAT", data) + part(b"IEND", b"")
    f.write_bytes(data)
    hass._dyed.clear()
    r = c.get("/api/ha/picture?printer=p1")
    ok(f"a {n} picture is sent" + (" as it is" if n == "damaged" else " in its colors"), r.status_code == 200 and (r.content == data) == (n == "damaged"), r.status_code)
done()
