"""An entry of the print queue is changed ("Edit job"): how it prints goes with it to the printer, a filament chosen for it is never
replaced by the one of the file without a word, and the queue says which slot of the printer each filament prints from as it is loaded now."""
import json
from helper import clear, done, new_spool, ok, print_file, put_in, refused, tray
from filament_tool import archive, db, planned_check, printqueue
from filament_tool.api import queue
from plans import add, fresh, machine, row

with db.session() as c:
    GREEN, RED = (c.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name='PLA Basic' AND p.hex LIKE ?", (h,)).fetchone()[0]
                  for h in ("#00AE42%", "#C12E1F%"))
entry = lambda: queue.view()["entries"][0]
how = lambda t: t.sent[-1][5:8]      # bed leveling, timelapse, flow dynamics


def one(*trays, **k) -> tuple:
    fresh()
    t = machine("p1", {"ams": [{"id": "0", "info": "1003", "tray": list(trays)}], "tray_exist_bits": "f", "ams_exist_bits": "1"} if trays else None, **k)
    return t, add(k.get("copies", 1))


t, q = one()
ok("nothing chosen: nothing said", entry()["opts"] == {}, entry()["opts"])
queue.start_next("p1")
ok("... and it prints as usual", how(t) == ("auto", False, "auto"), t.sent)

t, q = one()
queue.queue_change(q, {"opts": {"level": "off", "flow": "on", "lapse": True, "x": 1}})
ok("what was chosen stays with the entry, nothing else", entry()["opts"] == {"level": "off", "flow": "on", "lapse": True}, entry()["opts"])
queue.queue_change(q, {"copies": 1})
queue.start_next("p1")
ok("the printer gets it", how(t) == ("off", True, "on"), t.sent)

t, q = one()
for bad in ({"level": "maybe", "flow": 1, "lapse": "yes"}, None, [], "x", {"level": "auto", "flow": "auto", "lapse": False}):
    queue.queue_change(q, {"opts": bad})
    ok(f"the usual, or nonsense: {bad}", entry()["opts"] == {}, entry()["opts"])

with db.session(write=True) as c:
    c.execute("UPDATE queue SET opts = ? WHERE id = ?", ("{broken", q))
ok("a broken value in the database is the usual", entry()["opts"] == {})

t, q = one()
queue.queue_change(q, {"opts": {"lapse": True}, "copies": 1})
r = row(q)
with db.session(write=True) as c:
    was = printqueue.started(c, q, r["sha"], 1, "p1")
    ok("the last copy went to the printer", c.execute("SELECT COUNT(*) FROM queue").fetchone()[0] == 0)
    printqueue.back(c, was)
ok("the start failed: it waits again with its options", entry()["opts"] == {"lapse": True}, entry())

new = queue.queue_add({"sha": r["sha"], "plate": 1, "opts": {"flow": "off"}})
ok("from the window that starts a print", [e["opts"] for e in new["entries"]][-1] == {"flow": "off"}, new["entries"])

# ---- the filament
t, q = one()
ok("the slot it prints from", [(k, v["gid"], v["name"]) for k, v in entry()["at"].items()] == [(1, 0, "AMS 1 · Slot 1")], entry()["at"])
ok("ready", entry()["ready"] == "p1", entry())
queue.queue_change(q, {"prefer": {"1": RED}})
ok("a filament that is not loaded: no slot is named", entry()["at"] == {}, entry()["at"])
ok("... and it is not ready, with the reason", entry()["ready"] is None and entry()["held"] == "p1" and entry()["why"] == queue.HOLD[3], entry())
ok("... nothing starts by a button with the color of the file", refused(queue.start_next, "p1") and not t.sent, t.sent)
queue.queue_change(q, {"prefer": {}})
ok("back to the one of the file", entry()["ready"] == "p1" and entry()["at"])
queue.queue_change(q, {"prefer": {"1": GREEN}})
ok("chosen, and something nobody named that looks the same is loaded: that is it", entry()["ready"] == "p1", entry())

t, q = one(tray("0", color="FF0000FF"))
ok("another color is loaded: no slot", entry()["at"] == {}, entry()["at"])
t.state["status"] = "disconnected"
ok("the printer is off: nothing is said about its slots", entry()["at"] == {}, entry()["at"])
json.dumps(queue.view())

# two colors of a file become the same filament: they share its slot, and the original of the second one beside it stays out of it
with db.session() as c:
    WHITE = c.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name='PLA Basic' AND p.hex LIKE '#FFFFFF%'").fetchone()[0]
two = archive.keep(print_file(((1, "PLA", "000000", 20), (2, "PLA", "C12E1F", 20))).getvalue(), "Two.gcode.3mf")
fresh()
clear()
t = machine("p1", {"ams": [{"id": "0", "info": "1003", "tray": [tray("0", color="FFFFFFFF", remain=80), tray("1", color="C12E1FFF", remain=80)]}], "tray_exist_bits": "3", "ams_exist_bits": "1"})
put_in("AMS 1 · Slot 1", new_spool(WHITE, remain_pct=80)), put_in("AMS 1 · Slot 2", new_spool(RED, remain_pct=80))
with db.session(write=True) as c:
    q = printqueue.add(c, two, 1, None, 1)
queue.queue_change(q, {"prefer": {"1": WHITE, "2": WHITE}})
ok("both are said to print from the white one", {k: v["gid"] for k, v in entry()["at"].items()} == {1: 0, 2: 0} and entry()["ready"] == "p1", entry())
queue.start_next("p1")
ok("and the printer gets it so", t.sent[-1][3] == [0, 0], t.sent)
S = [{"gid": 0, "type": "PLA", "color": "#C12E1F", "product_id": RED}]
ok("a slot with the original color is not the chosen one", planned_check._away([{"id": 1, "type": "PLA", "color": "#C12E1F"}], S + [{"gid": 1, "type": "PLA", "color": "#FFFFFF", "product_id": WHITE}], {}, {"1": WHITE}, {1: 0}))
done()
