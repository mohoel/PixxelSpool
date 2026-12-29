"""A print that was not finished: PixxelSpool asks once what happened, unless the printer said it. The answer changes no
amounts, "nothing wrong" does not count as a failed print, and the statistics add the reasons up."""
from helper import Client, begin, clear, done, new_spool, notes, ok, printer, prints, step, tray, unit, watcher

begin()
from filament_tool import db, hms, live, misprints, push, stats  # noqa: E402
from filament_tool import watcher as watcher_mod  # noqa: E402
from filament_tool.api import machines  # noqa: E402
from filament_tool.main import app  # noqa: E402

web = Client(app)
ONE = unit(tray(0, material="PLA"))


def run(n: int, *looks, end="FAILED", local=False, name="", **last):
    """A print up to these reports, then its end."""
    p, w = printer(weights={"AMS 1 Slot 1": 100}), watcher()
    live.printers[p.pid] = p
    machines._job_done.clear()
    job = {"subtask_name": name or f"Vase {n}", "gcode_file": f"/data/Metadata/plate_{n}.gcode", "task_id": "0" if local else str(9000 + n), "subtask_id": "0" if local else str(9000 + n)}
    step(p, w, gcode_state="PREPARE", mc_percent=0, layer_num=0, total_layer_num=100, ams=ONE, print_error=0, hms=[], **job)
    step(p, w, gcode_state="RUNNING", mc_percent=1, layer_num=1)
    for x in looks:
        step(p, w, **x)
    step(p, w, gcode_state=end, **last)
    return p, w


def card(p) -> dict:
    return machines._printer_card(p.pid, p).get("over") or {}


FAR = {"mc_percent": 62, "layer_num": 60}
CANCEL = int("0300400C", 16)

# ------------------------------------------------------------ the codes
for code, why in (("03008003", "spaghetti"), ("0C00030000030008", "spaghetti"), ("03008014", "loose"), ("03008016", "clog"), ("07008007", "clog"), ("0701210000020009", "clog"), ("07028010", "stuck"),
                  ("1200120000020002", "stuck"), ("07018011", "empty"), ("0700230000020001", "empty"), ("03008007", "power"),
                  ("0300400C", ""), ("0500400E", ""), ("07FF8007", ""), ("1807240000020009", ""), ("0701250000020001", ""), ("", "")):
    ok(f"code {code or 'none'}", hms.cause(code) == why, hms.cause(code))

# ------------------------------------------------------------ cancelled by the user: asked
clear()
s = new_spool()
p, w = run(1, FAR, print_error=CANCEL)
o = card(p)
ok("asked in the card: how far it got, no reason yet", (o.get("reached"), o.get("reason"), o.get("by_printer")) == (62, None, False), o)
ok("and in the bell", notes()[-1] == ("Print not finished: {0}. What happened?", ["Vase 1", ""]), notes())
before = prints()[0]
r = web.request("PATCH", f"/api/prints/{o['id']}", {"reason": "loose"})
o = card(p)
ok("answered", r.status_code == 200 and (o["reason"], o["by_printer"]) == ("loose", False), (r.text, o))
now = prints()[0]
ok("the amounts stay", (now["grams"], now["cost"], now["detail"]) == (before["grams"], before["cost"], before["detail"]))
with db.session() as c:
    ok("the question in the bell is gone", not c.execute("SELECT 1 FROM notices WHERE key LIKE 'failed:%' AND hidden = 0").fetchone())
ok("something else is refused", web.request("PATCH", f"/api/prints/{o['id']}", {"reason": "bad"}).status_code == 409)
ok("a print that is not there", web.request("PATCH", "/api/prints/999999", {"reason": "loose"}).status_code == 409)
machines._job_done[p.pid] = {**machines._job_done[p.pid]}
w._booked.clear()
ok("after a restart as well", card(p).get("id") == o["id"], card(p))

# ------------------------------------------------------------ started on the printer: no id of its own
clear()
p, w = run(2, FAR, local=True, print_error=CANCEL)
n = card(p).get("id")
w._booked.clear()
ok("a print without an id is found, also after a restart", n and card(p).get("id") == n, card(p))

clear()
p, w = run(2, FAR, local=True, print_error=CANCEL)
n = card(p).get("id")
step(p, w, gcode_state="PREPARE", mc_percent=0, layer_num=0)
p.raw["print"].update(gcode_state="FAILED")
ok("the same file again, over at once: not taken for the print before", w.booked_as(p.pid, "local::Vase 2") == 0 and n)
for name in ("Vase @0.4", "A|B"):
    for local in (True, False):
        clear()
        p, w = run(5, FAR, {"gcode_state": "PAUSE", "print_error": int("03008003", 16)}, local=local, name=name, print_error=CANCEL)
        o = card(p)
        ok(f"a name like {name}, {'without' if local else 'with'} an id: found, with the printer's reason", o.get("id") == prints()[-1]["id"] and o.get("reason") == "spaghetti", (o, prints()[-1]))
        clear()
        p, w = run(6, FAR, local=local, name=name, print_error=CANCEL)
        web.request("PATCH", f"/api/prints/{prints()[-1]['id']}", {"reason": "loose"})
        with db.session() as c:
            ok("... and answered in the bell, too", not c.execute("SELECT 1 FROM notices WHERE key LIKE 'failed:%' AND hidden = 0").fetchone())

# ------------------------------------------------------------ it went on after the stop
for secs, why in ((0, "empty"), (watcher_mod.WENT_ON + 5, None)):
    clear()
    p, w = run(7, FAR, {"gcode_state": "PAUSE", "print_error": int("07008011", 16)}, {"gcode_state": "RUNNING", "print_error": 0}, end="RUNNING")
    w._ran_on[p.pid] -= secs
    step(p, w, gcode_state="FAILED", print_error=CANCEL)
    ok(f"stopped, printed on for {secs} s in the same percent, then over", card(p).get("reason") == why, card(p))

# ------------------------------------------------------------ over before anything was printed
clear()
p, w = run(3)
p, w = printer(weights={"AMS 1 Slot 1": 100}), watcher()
step(p, w, gcode_state="PREPARE", mc_percent=0, layer_num=0, total_layer_num=100, ams=ONE, subtask_name="Box", task_id="77", subtask_id="77")
step(p, w, gcode_state="FAILED")
ok("nothing printed: no question", card(p) == {} and notes()[-1][0] == "Print failed: {0}", (card(p), notes()))

# ------------------------------------------------------------ the printer said it
SPAGHETTI = int("03008003", 16)
clear()
p, w = run(4, FAR, {"gcode_state": "PAUSE", "print_error": SPAGHETTI}, print_error=CANCEL)
o = card(p)
ok("stopped with a message, then cancelled: that is the reason", (o.get("reason"), o.get("by_printer"), o.get("code")) == ("spaghetti", True, "03008003"), (o, notes()))
ok("the bell says it", notes()[-1] == ("Print not finished: {0}. {2}.", ["Vase 4", "", "Spaghetti"]), notes()[-1])
clear()
p, w = run(5, FAR, print_error=int("03008016", 16))
ok("the error it ended with", card(p).get("reason") == "clog", card(p))
clear()
p, w = run(6, {"mc_percent": 20, "layer_num": 20}, {"gcode_state": "PAUSE", "print_error": SPAGHETTI}, {"gcode_state": "RUNNING", "print_error": 0}, FAR, print_error=CANCEL)
ok("dealt with, it went on for long: not the reason", card(p).get("reason") is None and card(p).get("id"), card(p))

sent = []
push._load = lambda: {"subs": [1]}
push.send = lambda *a, **k: sent.append(a)
push.threading = __import__("types").SimpleNamespace(Thread=lambda target, args=(), **k: __import__("types").SimpleNamespace(start=lambda: target(*args)))
push._tr = lambda t: {"Came loose": "Hat sich gelöst", "Print on {1} not finished: {0}. {2}.": "Druck auf {1} nicht abgeschlossen: {0}. {2}.", "Box": "Kiste"}.get(t, t)
push.notify("print", "Print on {1} not finished: {0}. {2}.", ["Box", "Box", "Came loose"], "bad", "", "failed:1")
ok("push: the reason is translated, the names are not", sent and sent[0][0].endswith("Druck auf Box nicht abgeschlossen") and sent[0][1] == "Box. Hat sich gelöst.", sent)

# ------------------------------------------------------------ the statistics
clear()
with db.session(write=True) as c:
    a, b = [r[0] for r in c.execute("SELECT MIN(p.id) FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name IN ('PLA Basic', 'PETG HF') GROUP BY l.name ORDER BY l.name DESC")]
pla, petg = new_spool(a), new_spool(b)
with db.session(write=True) as c:
    for i, (sp, state, why) in enumerate([(pla, "finish", None)] * 8 + [(petg, "finish", None)] * 2 + [(petg, "failed", None)] * 3 + [(pla, "failed", None)] * 2):
        stats.record_print(c, f"t{i}", f"P{i}", state, [{"slot": "x", "spool_id": sp, "grams": 10}], 50, "A")
    ids = [r[0] for r in c.execute("SELECT id FROM prints ORDER BY id")]


def look() -> tuple:
    with db.session() as c:
        d = stats.overview(c)
    return d["misprints"], d["prints_total"]["ok"], d["prints_total"]["failed"]


ok("no reason known: no card, counted as before", look() == (None, 10, 5), look())
for i in ids[10:13]:
    web.request("PATCH", f"/api/prints/{i}", {"reason": "loose"})
web.request("PATCH", f"/api/prints/{ids[13]}", {"reason": "fine"})
m, good, bad = look()
ok("the reasons, those without one last, and what stands out", [(x["reason"], x["count"], x["line"]) for x in m["rows"]] == [("loose", 3, "PETG HF"), ("none", 1, "")], m)
ok("nothing wrong: neither successful nor failed", (good, bad, m["count"], m["grams"]) == (10, 4, 4, 20), (good, bad, m))
web.request("PATCH", f"/api/prints/{ids[0]}", {"reason": "ugly"})
m, good, bad = look()
ok("finished, but it came out badly", (good, bad) == (9, 5) and ("ugly", 1, "") in [(x["reason"], x["count"], x["line"]) for x in m["rows"]], (good, bad, m))
web.request("PATCH", f"/api/prints/{ids[0]}", {"reason": "fine"})
ok("finished and nothing wrong: as if never said", look()[1:] == (10, 4) and [x for x in prints() if x["id"] == ids[0]][0]["reason"] is None)
h = web.get("/api/prints/list?why=loose").json()
ok("the prints behind it", [x["id"] for x in h["prints"]] == ids[12:9:-1] and h["count"] == 3, h["count"])
ok("the third time with this filament", (h["prints"][0]["nth"], h["prints"][0]["line"], h["prints"][2]["nth"]) == (3, "PETG HF", 1), h["prints"][0])
ok("those without a reason", [x["id"] for x in web.get("/api/prints/list?why=none").json()["prints"]] == [ids[14]])
h = web.get("/api/prints/list").json()
ok("the list counts like the statistics", (h["ok"], h["failed"], h["count"]) == (10, 4, 15), (h["ok"], h["failed"], h["count"]))
with db.session(write=True) as c:
    c.execute("DELETE FROM prints WHERE id = ?", (ids[12],))
    ok("a spool deleted since: its filament is still known", misprints.line_of('[{"product_id": %d, "grams": 5}]' % b, misprints._lines(c)) == "PETG HF")
# ------------------------------------------------------------ cancelled before anything was printed: in the history, but no failed print
clear()
new_spool()
p, w = run(1, end="FAILED", mc_percent=0, layer_num=0)
with db.session(write=True) as c:
    c.execute("UPDATE prints SET reached = 0, reason = NULL")
    r = c.execute("SELECT * FROM prints").fetchall()
    sql = lambda: c.execute(f"SELECT SUM({misprints.BAD}), SUM({misprints.GOOD}) FROM prints").fetchone()[:]
    ok("neither good nor bad", len(r) == 1 and not misprints.bad(r[0]) and tuple(sql()) == (0, 0), tuple(sql()))
    for change, bad in (("reason = 'clog'", 1), ("reason = NULL, reached = 1", 1), ("reached = NULL", 1), ("reason = 'fine'", 0)):
        c.execute("UPDATE prints SET " + change)
        ok(f"{change}: {bad}", misprints.bad(c.execute("SELECT * FROM prints").fetchone()) == bool(bad) and tuple(sql())[0] == bad)
done()
