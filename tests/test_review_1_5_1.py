"""What reading the changes of 1.5.1 once more brought up: one spool for two filaments, prints without filament, a quick swap, costs in the trash."""
import json
from helper import Client, begin, clear, done, new_spool, ok, print_file, printer, put_in, report, tray, watcher

begin()
from filament_tool import archive, bambu, brands, db, queueload  # noqa: E402
from filament_tool.api import machines  # noqa: E402
from filament_tool.main import app  # noqa: E402

web = Client(app)
watcher()
with db.session(write=True) as c:
    line = c.execute("SELECT id FROM lines WHERE name='PLA Basic'").fetchone()[0]
    WHITE, RED = [c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?,?,?,'single')", (line, n, h)).lastrowid for n, h in (("T-white", "#FFFFFF"), ("T-red", "#C12E1F"))]
sha = archive.keep(print_file(((1, "PLA", "000000", 20), (2, "PLA", "C12E1F", 20))).getvalue(), "Two.gcode.3mf")
EMPTY = {"ams": [{"id": "0", "tray": [{"id": str(i)} for i in range(4)]}], "tray_exist_bits": "0", "tray_now": "255"}


def ask():
    want = {str(i): {"product_id": WHITE, "spool_id": None} for i in (1, 2)}
    r = web.post(f"/api/archive/{sha}/load", json={"printer": "t1", "plate": 1, "slots": {"1": "", "2": ""}, "want": want}).json()
    return [(s["id"], s.get("also"), s["spool"]["product_id"]) for s in r["steps"]], r["missing"]


clear()
p = printer()
new_spool(WHITE)
new_spool(RED)
report(p, gcode_state="IDLE", ams=EMPTY)
ok("black and red replaced by white: one white spool to fetch, never the red one", ask() == ([(1, [2], WHITE)], []), ask())
clear()
p = printer()
new_spool(RED)
report(p, gcode_state="IDLE", ams=EMPTY)
ok("no white there: nothing of another color is fetched for it", ask()[0] == [] and {m["id"] for m in ask()[1]} == {1, 2}, ask())

slot = lambda gid, color, pid: {"gid": gid, "type": "PLA", "color": color, "fid": "", "product_id": pid}
fils = [{"id": 1, "type": "PLA", "color": "#000000"}, {"id": 2, "type": "PLA", "color": "#FFFFFF"}]
ok("black replaced by the white that is in the file as well: one slot for both", archive.auto_pick(fils, [slot(0, "#FFFFFF", WHITE)], {"1": WHITE}) == {1: 0, 2: 0})
fils[1]["color"] = "#C12E1F"
ok("... but not for another color of the file", archive.auto_pick(fils, [slot(0, "#FFFFFF", WHITE)], {"1": WHITE}) is None)

# a spool swapped so quickly that the AMS never said the slot was empty
occ = lambda color, reading=False: {"name": "AMS 1 · Slot 1", "entity": "bambu:0", "type": "PLA", "color": color, "reading": reading, "assignable": True, "spool": None, "tray_uuid": "", "occupied": True}
was = machines.ams.view, machines.amsmatch.no_tag_tray, machines._awaited, machines.lies_there
asked = []
machines.amsmatch.no_tag_tray = lambda t: True
machines._awaited = lambda pid, t: asked.append(t["color"]) or []
for name, seen, want in (("read once more, the same spool: not a new one", ("#111111", "#111111"), []), ("another color after reading: a new one", ("#111111", "#22AA33"), ["#22AA33"])):
    for m in (machines._untagged_seen, machines._untagged_look):
        m.clear()
    for view in ([occ(seen[0])], [occ(seen[0])], [occ(seen[0], True)], [occ(seen[1])], [occ(seen[1])]):
        machines.ams.view = lambda pid, v=view: v
        machines._auto_assign("t1")
    ok(name, asked == want, asked)
    asked.clear()
machines.ams.view, machines.amsmatch.no_tag_tray, machines._awaited, machines.lies_there = was

# a laser job may still carry the slots of the print before
real = bambu.job
for kind, busy in (({}, {0, 1}), ({"two_d": True}, set()), ({"calibration": "flow"}, set())):
    clear()
    p = printer()
    report(p, gcode_state="IDLE", ams={"ams": [{"id": "0", "tray": [tray(i, color="C12E1FFF") for i in range(4)]}], "tray_exist_bits": "f", "tray_now": "255"})
    bambu.job = lambda snap, *a, **k: {**real(snap, *a, **k), "state": "running", "slots": ["AMS 1 · Slot 1", "AMS 1 · Slot 2"], **kind}
    cls = next(v for v in vars(queueload).values() if isinstance(v, type) and v.__module__ == queueload.__name__ and "side" in vars(v))
    with db.session() as conn:
        got = web_got = None
        try:
            got = cls(conn, "t1").printing
        except TypeError:
            got = cls("t1").printing
    ok(f"slots a print needs: {kind or 'a print'}", got == busy, got)
bambu.job = real

# back to the euro: a removed print whose name starts like the mark of the old cost
with db.session(write=True) as c:
    row = lambda **d: json.dumps({"name": "eurobox", "cost": 3.5, "detail": json.dumps([{"spool_id": 1, "cost": 3.5, **d}])})
    a = c.execute("INSERT INTO prints_trash (row) VALUES (?)", (row(),)).lastrowid
    b = c.execute("INSERT INTO prints_trash (row) VALUES (?)", (row(cost=None, eur=2.25),)).lastrowid
    brands.currency_changed(c, "CHF", "€")
    cost = lambda i: json.loads(c.execute("SELECT row FROM prints_trash WHERE id = ?", (i,)).fetchone()[0])["cost"]
    ok("its cost stays", cost(a) == 3.5, cost(a))
    ok("the one with a cost from before gets it back", cost(b) == 2.25, cost(b))
done()
