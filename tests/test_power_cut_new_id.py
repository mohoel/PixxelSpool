"""A print of the cloud, switched off in the middle: the A1 goes on with it as one started on its screen, without its id. Still the same print:
the spools changed before are still known, also when PixxelSpool was switched off as well."""
import time
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import db

begin()
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
FILE = "x.gcode.3mf"
CLOUD, NONE = dict(subtask_id="673094909", task_id="673094909"), dict(subtask_id="0", task_id="0")


def begun():
    """100 g; at 50 % the first spool is taken out and another one put in."""
    clear()
    p, w = printer(weights={"AMS 1 · Slot 1": 100}), watcher()
    a, b = new_spool(remain_pct=100), new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", a)
    p._map_at = time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, ams_mapping=[0, -1], subtask_name="x", **CLOUD)
    step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=30, layer_num=1, total_layer_num=27)
    step(p, w, mc_percent=50, layer_num=12)
    with db.session() as c:
        c.execute("UPDATE spools SET ams_slot = NULL WHERE id = ?", (a,))
        c.execute("INSERT OR REPLACE INTO energy (printer, task, entity, last, used, at) VALUES ('t1', '673094909', 'sensor.x', 5, 0.4, 0)")
    step(p, w, gcode_state="PAUSE")
    put_in("AMS 1 · Slot 1", b)
    step(p, w, gcode_state="RUNNING")
    return p, w, a, b


def on(p, w, **k):
    step(p, w, **{**dict(gcode_state="PAUSE", mc_percent=50, layer_num=12, print_error=50364423, subtask_name=FILE, gcode_file=FILE), **NONE, **k})


def end(name, p, w, a, b):
    step(p, w, gcode_state="RUNNING", print_error=0)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    got = prints()
    ok(name + ": each spool its half", len(got) == 1 and used(got[0]) == [(a, 50), (b, 50)], got and [used(x) for x in got])
    ok(name + ": both weigh it", (spool(a)["remain_pct"], spool(b)["remain_pct"]) == (95, 95), (spool(a), spool(b)))
    with db.session() as c:
        told = [r[0] for r in c.execute("SELECT title FROM notices")]
    ok(name + ": nobody is told it ended unseen", not [t for t in told if "did not see" in t], told)


p, w, a, b = begun()
start = w._job_start["t1"]
p._heard -= 200
w._last["t1"]["at"] -= 200
on(p, w)
ok("the same print", w._job_start["t1"] == start and w._task["t1"].startswith("local:"), w._task)
with db.session() as c:
    ok("its electricity goes on", c.execute("SELECT task, used FROM energy").fetchone()[:] == (w._task["t1"], 0.4), [tuple(r) for r in c.execute("SELECT * FROM energy")])
end("switched off", p, w, a, b)

p, w, a, b = begun()
p = printer(weights={"AMS 1 · Slot 1": 100})
w = watcher()
on(p, w, ams=AMS, total_layer_num=27)
with db.session() as c:
    ok("... its electricity goes on", c.execute("SELECT task, used FROM energy").fetchone()[:] == (w._task["t1"], 0.4), [tuple(r) for r in c.execute("SELECT * FROM energy")])
end("PixxelSpool as well", p, w, a, b)

# another file, or the same one from the start: a print of its own
for name, k in (("another file", dict(subtask_name="y.gcode.3mf", gcode_file="y.gcode.3mf")), ("from the start", dict(mc_percent=2, layer_num=1))):
    p, w, a, b = begun()
    p._heard -= 200
    w._last["t1"]["at"] -= 200
    on(p, w, gcode_state="RUNNING", print_error=0, **k)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    got = prints()
    ok(name + ": nothing from the spool of the one before", [used(x) for x in got if x["name"].startswith("y") or x is got[-1]][-1] == [(b, 100)], [used(x) for x in got])

# PixxelSpool was off, the print of the cloud ended, and the same file, started on the screen, was cancelled earlier than that: neither is booked
p, w, a, b = begun()
p = printer(weights={"AMS 1 · Slot 1": 100})
w = watcher()
on(p, w, ams=AMS, gcode_state="FAILED", mc_percent=30, layer_num=7, print_error=0)
step(p, w)
with db.session() as c:
    told = [r[0] for r in c.execute("SELECT title FROM notices")]
ok("started once more meanwhile: nothing booked", not prints(), [used(x) for x in prints()])
ok("... and that is told", any("did not see" in t for t in told), told)
done()
