"""What somebody does on a normal day and what did not work out in 1.5.1 before it was played through as a user."""
from helper import begin, clear, done, new_spool, ok, watcher
from filament_tool import db, jobnames, main, milestones, notices, stats
from starlette.testclient import TestClient

begin(lang="en", return_min=1)
c = TestClient(main.app)
open_ = lambda: [r["key"] for r in notices.listing()["items"]]


def a_print(name="Vase", state="finish", raw="vase.gcode.3mf", project="", grams=20, task="t1", spool_id=None):
    with db.session(write=True) as conn:
        stats.record_print(conn, f"{task}|2026-12-20", name, state, [{"slot": "A1", "spool_id": spool_id, "grams": grams}], 100, "A1", "", raw, project, 60, "")
        return conn.execute("SELECT id FROM prints WHERE task = ?", (f"{task}|2026-12-20",)).fetchone()[0]


# ---- the bell: what is done disappears
i = a_print(state="failed")
for k in ("failed:t1", "nofile:t1", "skip:t1"):
    notices.add("print", k, "x")
r = c.put(f"/api/prints/{i}/usage", json={"rows": [{"spool_id": new_spool(), "grams": 5}]})
ok("amounts entered: nobody asks for them any more", r.status_code == 200 and open_() == [], (r.text, open_()))
i = a_print(state="failed", task="t2")
for k in ("failed:t2", "nofile:t2", "failed:t20"):
    notices.add("print", k, "x")
c.delete(f"/api/prints/{i}")
ok("print deleted: nothing left to answer, the other print's message stays", open_() == ["failed:t20"], open_())
clear()
w = watcher()
a, b = new_spool(needs_return=1, status="in_use"), new_spool(needs_return=0)
for k in (f"ret:{a}:2026-12-20 10:00:00", f"ret:{b}:2026-12-20 10:00:00", "ret:99999:x"):
    notices.add("removed", k, "x")
w._returns()
ok("put back or gone: not reminded of it any more", open_() == [f"ret:{a}:2026-12-20 10:00:00"], open_())
clear()
notices.add("stock", f"low:{b}", "x")
notices.add("parts", "wear:abc", "x")
w._stock()
ok("not low any more", f"low:{b}" not in open_(), open_())

# ---- the last one taken out of the queue
from filament_tool.api import queue  # noqa: E402
notices.add("print", "queue:p1:t9", "x")
notices.add("print", "queue:p2:t9", "x")
real, queue.view = queue.view, lambda *a: {"printers": [{"id": "p1", "next": None}, {"id": "p2", "next": 5}], "entries": []}
c.delete("/api/queue/1")
queue.view = real
ok("nothing comes next on p1 any more", "queue:p1:t9" not in open_() and "queue:p2:t9" in open_(), open_())

# ---- medals: a print renamed or put on another spool counts at once
clear()
i = a_print(name="plate_1")
with db.session() as conn:
    s1 = milestones._live(conn)[1]
c.patch(f"/api/prints/{i}", json={"name": "3DBenchy"})
with db.session() as conn:
    live, s2 = milestones._live(conn)
ok("renamed: looked at again", s1 != s2)

# ---- a project taken off a print does not come back with the next print of the file
jobnames.put("vase.gcode.3mf", "Vase", "Anna")
i = a_print(project="Anna", task="t3")
c.patch(f"/api/prints/{i}", json={"project": ""})
ok("the project is gone, the name stays", jobnames.get("vase.gcode.3mf") == {"name": "Vase", "project": ""}, jobnames.get("vase.gcode.3mf"))
jobnames.put("vase.gcode.3mf", "Vase", "Ben")
c.patch(f"/api/prints/{i}", json={"project": "Clara"})
ok("one given to the file since then stays", jobnames.get("vase.gcode.3mf")["project"] == "Ben")
done()
