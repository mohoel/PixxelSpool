"""What to put into the AMS for the next prints of the queue: what fits stays, free slots first, then what is needed last, as many
prints per trip as the slots hold. Compared with trying everything on random queues, and what the window says when a spool is in."""
import itertools
import random
import time

from helper import Client, begin, clear, done, new_spool, ok, printer, put_in, report, spool, tray, unit, watcher

begin()
from filament_tool import db, live, queueload  # noqa: E402
from filament_tool.api import ams, machines  # noqa: E402
from filament_tool.main import app  # noqa: E402

web = Client(app)
watcher()
C = {"red": "FF0000", "blue": "0000FF", "green": "00C000", "white": "FFFFFF", "black": "000000", "yellow": "FFE000", "pink": "FF60C0"}
with db.session(write=True) as c:
    line = c.execute("SELECT id FROM lines WHERE name = 'PLA Basic'").fetchone()[0]
    petg = c.execute("SELECT id FROM lines WHERE name = 'PETG HF'").fetchone()[0]
    P = {k: c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, ?, ?, 'single')", (line, "T-" + k, "#" + v)).lastrowid for k, v in C.items()}
    G = c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, 'T-petg', '#FF0000', 'single')", (petg,)).lastrowid
EMPTY = {"tray_type": "", "tray_color": "", "remain": -1}


def setup(*inside, units: int = 1, **k):
    """A printer with these colors in its AMS (None: free)."""
    clear()
    for m in (machines._untagged_seen, machines._had, machines._left, machines._undone, machines._expected):
        m.clear()
    machines.expect([])
    p = printer()
    inside = [*inside, *[None] * (4 * units - len(inside))]
    us = [unit(*[tray(j, color=C[x] + "FF") if x else {"id": str(j)} for j, x in enumerate(inside[u * 4:u * 4 + 4])], uid=u)["ams"][0] for u in range(units)]
    bits = f"{sum(1 << i for i, x in enumerate(inside) if x):x}"
    report(p, gcode_state=k.pop("state", "IDLE"), ams={"ams": us, "tray_exist_bits": bits, "tray_now": "255"}, **k)
    return p


def stock(*colors, **k) -> dict:
    return {x: new_spool(P[x], **k) for x in colors}


N = itertools.count(1)


def pr(*colors, g: float = 50, copies: int = 1, prefer=None, mat: str = "PLA") -> dict:
    fils = [{"id": i + 1, "type": mat, "color": "#" + C[x], "grams": g} for i, x in enumerate(colors)]
    return {"id": next(N), "sha": "x", "plate": 1, "copies": copies, "done": 0, "prefer": prefer or {}, "start_at": None, "meta": {"plates": [{"plate": 1, "filaments": fils}]}}


def plan(*es):
    return queueload.of_printer("t1", list(es), queueload._spools(), set())


def puts(x) -> dict:
    with db.session() as c:
        name = {r["id"]: r["color_name"][2:] for r in c.execute("SELECT s.id, p.color_name FROM spools s JOIN products p ON p.id = s.product_id")}
    return {y["gid"]: name[y["spool"]] for y in x["put"]} if x else {}


# ------------------------------------------------------------ the rules, one by one
setup("red", "blue")
s = stock("green", "white")
x = plan(pr("red", "green"), pr("white"))
ok("what fits stays, the rest goes into the free slots, for both prints", puts(x) == {2: "green", 3: "white"} and x["prints"] == 2, x)
ok("everything there: nothing to do", plan(pr("red"), pr("blue", "red")) is None)
setup("red", "blue", "green", "white")
s = stock("black")
x = plan(pr("black", "red"), pr("green"))
ok("full: the spool nobody needs makes room", set(puts(x)) <= {1, 3} and x["prints"] == 2, x)
ok("... and that a print needs later only after it", puts(plan(pr("black", "red"), pr("green"), pr("blue"))) == {3: "black"})
x = plan(pr("red"), pr("green"), pr("black"))
ok("enough for now, but loading it now costs no trip more", puts(x) in ({1: "black"}, {3: "black"}), x)
setup("red", "blue", "green", "white")
s = stock("black", "yellow", "pink")
x = plan(pr("red", "blue", "green", "white"), pr("black", "yellow", "pink", "red"))
ok("every slot is needed for the next one: nothing yet, it would not save a trip", x is None, x)
setup("red")
stock("green")
x = plan(pr("black"), pr("green"))
ok("a color that is not in the storage takes no slot, the next print is planned", puts(x) == {1: "green"} and x["prints"] == 1, x)
ok("nothing in the storage for it: nothing", plan(pr("black")) is None)
setup("red")
stock("green")
ok("another material is not it", plan(pr("green", mat="PETG")) is None)
setup()
s = new_spool(G)
ok("PETG in the storage for a PETG print", [y["spool"] for y in plan(pr("red", mat="PETG"))["put"]] == [s])

# ------------------------------------------------------------ seen in the random runs
with db.session(write=True) as c:
    P["brick"] = c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, 'T-brick', '#E03030', 'single')", (line,)).lastrowid
    P["signal"] = c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, 'T-signal', '#F01010', 'single')", (line,)).lastrowid
C["brick"], C["signal"] = "E03030", "F01010"
setup("brick")
s = {"signal": new_spool(P["signal"], remain_pct=6, status="in_use", opened_at="2026-01-01")}
two = [pr("signal", g=150), pr("signal", "brick", g=10)]
ok("a spool for the second print would be the closer color for the first, and too little for it: not yet", plan(*two) is None, plan(*two))
setup("red", "blue", "green", "white")
s = stock("black")
x = plan(pr("black", "green", "white", g=20), pr("blue", "pink", g=20), pr("red", g=20))
ok("a print with a color that is nowhere keeps no slot", puts(x) == {1: "black"} and x["prints"] == 2, x)
setup("red", "red", "blue", "white")
s = stock("green")
job = ams.job_view
ams.job_view = lambda pid: {"active": True, "rows": [{"slot": "AMS 1 · Slot 1", "backup": ["AMS 1 · Slot 2"]}]}
try:
    pt = queueload.Printer("t1")
    ok("the slot a running print goes on with counts as printing", pt.printing == {0, 1}, (pt.printing, [v["name"] for v in pt.trays.values()]))
finally:
    ams.job_view = job
for name, state, more in (("while it heats up", "PREPARE", {"mapping": [1]}), ("when its file cannot be read", "RUNNING", {"mapping": [1], "mc_percent": 20})):
    setup("red", "blue", "green", "white", state=state, **more)
    ok(f"the slot it prints from counts {name}", queueload.Printer("t1").printing == {1}, queueload.Printer("t1").printing)
setup("red", "blue", "green", "white", state="FINISH", mapping=[1])
ok("a print that is over holds none", not queueload.Printer("t1").printing)
for k in ("brick", "signal"):       # too close to each other for the random queues below
    del C[k], P[k]

# ------------------------------------------------------------ which spool
setup()
full, half, little = new_spool(P["green"]), new_spool(P["green"], remain_pct=40, status="in_use", opened_at="2026-01-01"), new_spool(P["green"], remain_pct=3, status="in_use", opened_at="2026-01-01")
ok("the opened one that is enough", plan(pr("green", g=100))["put"][0]["spool"] == half)
ok("... for more the new one", plan(pr("green", g=500))["put"][0]["spool"] == full)
ok("... for a little the rest", plan(pr("green", g=20))["put"][0]["spool"] == little)
x = plan(pr("green", g=300, copies=2))
ok("all copies count", x["put"][0]["spool"] == full and x["prints"] == 2, x)
x = plan(pr("green", g=1200))
ok("one is not enough: a second one of the same, the AMS goes on with it", len(x["put"]) == 2, x)
clear()
new_spool(P["green"], remain_pct=3, status="in_use")
ok("not enough of it anywhere: the queue says that, nothing to load", plan(pr("green", g=100)) is None)
setup("red")
put_in("AMS 1 · Slot 1", new_spool(P["red"], remain_pct=2, status="in_use", weighed=1))
full = new_spool(P["red"])
x = plan(pr("red", g=200))
ok("loaded, but not enough: another one next to it", [y["spool"] for y in x["put"]] == [full] and puts(x) == {1: "red"}, x)
setup("red")
other = new_spool(P["blue"])
ok("a replacement color chosen in the queue", [y["spool"] for y in plan(pr("red", prefer={"1": P["blue"]}))["put"]] == [other])

setup()
with db.session(write=True) as c:
    def product(line: str, hexc: str, **k) -> int:
        lid = c.execute("SELECT id FROM lines WHERE name = ?", (line,)).fetchone()[0]
        return c.execute("INSERT INTO products (line_id, color_name, hex, kind, material_id) VALUES (?, 'T-odd', ?, 'single', ?)", (lid, hexc, k.get("mid"))).lastrowid
    CF, SILK, MATTE = product("PLA-CF", "#00C000"), product("PLA Silk+", "#00C000"), product("PLA Matte", "#08B808", mid="GFA01")
cf = new_spool(CF)
ok("carbon fiber is not for a file with plain PLA", plan(pr("green")) is None)
ok("... for one made for it it is", [y["spool"] for y in plan(pr("green", mat="PLA-CF"))["put"]] == [cf])
silk = new_spool(SILK)
ok("nothing but a silk one", [y["spool"] for y in plan(pr("green"))["put"]] == [silk])
matte = new_spool(MATTE)
ok("an ordinary one before it", [y["spool"] for y in plan(pr("green"))["put"]] == [matte])
plain = new_spool(P["green"])
e = pr("green")
ok("the closest color", [y["spool"] for y in plan(e)["put"]] == [plain])
e["meta"]["plates"][0]["filaments"][0]["fid"] = "GFA01"
ok("the line the file was made for comes first", [y["spool"] for y in plan(e)["put"]] == [matte])

# ------------------------------------------------------------ the running print
p = setup("red", "blue", "green", "white", state="RUNNING", mc_percent=10, subtask_name="x", task_id="5", subtask_id="5")
p.state.update(weights={"AMS 1 · Slot 2": 100}, weights_task="5", weights_name="x")
stock("black", "pink", "yellow")
x = plan(pr("black", "pink", "yellow"))
ok("slots that print now come last", set(puts(x)) == {0, 2, 3}, (x, ams.job_view("t1")))
x = plan(pr("black", "pink", "yellow", "red"))
ok("... and say so", [y["gid"] for y in x["put"] if y["printing"]] == [1], x)

# ------------------------------------------------------------ against trying everything
random.seed(7)


def fewest(have: tuple, es: list) -> int:
    """The least number of trips: before any print, any set of four slots."""
    want, best = [frozenset(e) for e in es], {frozenset(have): 0}
    for i, w in enumerate(want):
        nxt: dict = {}
        for h, n in best.items():
            if w <= h:
                nxt[h] = min(n, nxt.get(h, 99))
        low = min(best.values()) + 1
        for more in itertools.combinations(sorted(set(C) - w), 4 - len(w)):
            h = w | frozenset(more)
            nxt[h] = min(low, nxt.get(h, 99))
        best = nxt
    return min(best.values())


bad, more_than, took = [], 0, 0.0       # took: the planning alone, not the 120 storages made for it (a slow disk is no slow plan)
for n in range(120):
    start = random.sample(sorted(C), 4)
    setup(*start)
    stock(*C)
    stock(*C)
    es = [random.sample(sorted(C), random.randint(1, 3)) for _ in range(random.randint(2, 6))]
    entries = [pr(*e) for e in es]
    P1 = queueload.Printer("t1")
    items = [{"id": e["id"], "n": 1, "prefer": {}, "sides": {}, "one": e["meta"]["plates"][0]["filaments"], "fils": e["meta"]["plates"][0]["filaments"]} for e in entries]
    t0 = time.perf_counter()
    got = queueload._trips(P1, queueload.State(P1.have, P1.used), items, 0, queueload._spools(), set())
    x = plan(*entries)
    took += time.perf_counter() - t0
    least = fewest(tuple(start), es)
    if got != least:
        bad.append((start, es, got, least))
    if x:       # what the plan says is enough for the prints it names
        now = {i: c for i, c in enumerate(start)} | puts(x)
        cover = 0
        for e in es:
            if set(e) <= set(now.values()):
                cover += 1
            else:
                break
        if cover < x["prints"]:
            more_than += 1
ok("random queues: as few trips as possible", len(bad) <= 2, (len(bad), bad[:2]))
ok("random queues: after loading, all the prints it names can print", more_than == 0, more_than)
ok("fast enough", took < 10, took)

# ------------------------------------------------------------ the window: it ticks off
p = setup("red", None, None, "white")
s = stock("green", "blue")
x = plan(pr("green", "blue"))
want = [{"printer": "t1", "entity": y["entity"], "spool": y["spool"]} for y in x["put"]]
r = web.post("/api/queue/load", json={"slots": want}).json()
ok("open: both are still to come", sorted(r["waiting"]) == sorted(s.values()), r)
machines._auto_assign("t1")


def body(x, **k) -> dict:
    return {"slots": [{"printer": "t1", "entity": y["entity"], "spool": y["spool"]} for y in x["put"]], **k}


def out_of(gid: int) -> None:
    with p._lock:
        a = p.raw["print"]["ams"]
        a["ams"][0]["tray"][gid] = {"id": str(gid)}
        a["tray_exist_bits"] = f"{int(a['tray_exist_bits'], 16) & ~(1 << gid):x}"
    p._changed()
    machines._auto_assign("t1")


def fill(gid: int, **k):
    """A spool without a tag goes into a slot."""
    with p._lock:
        a = p.raw["print"]["ams"]
        a["ams"][0]["tray"][gid] = tray(gid, **k)
        a["tray_exist_bits"] = f"{int(a['tray_exist_bits'], 16) | 1 << gid:x}"
    p._changed()
    machines._auto_assign("t1")


a, b = x["put"]
name = {v: k for k, v in s.items()}
fill(a["gid"], color=C[name[a["spool"]]] + "FF")
ok("the slot fills up: that is the spool", spool(a["spool"])["ams_slot"] == a["slot"], spool(a["spool"]))
fill(b["gid"], color="123456FF", material="PETG")
ok("the printer names another filament: not assumed", spool(b["spool"])["ams_slot"] is None)
r = web.post("/api/queue/load", json={"slots": want, "in": True}).json()
ok("said to be in: it is", r["waiting"] == [] and spool(b["spool"])["ams_slot"] == b["slot"], (r, spool(b["spool"])))
p = setup("red")
s = stock("green")
x = plan(pr("green"))
want = [{"printer": "t1", "entity": y["entity"], "spool": y["spool"]} for y in x["put"]]
r = web.post("/api/queue/load", json={"slots": want, "in": True}).json()
ok("said to be in, but the slot is empty: not yet", r["waiting"] == [s["green"]] and not spool(s["green"])["ams_slot"], r)
machines._auto_assign("t1")
fill(3, color=C["green"] + "FF")
ok("... in another slot than planned: it is the only one to come", spool(s["green"])["ams_slot"] == "AMS 1 · Slot 4", spool(s["green"]))
p = setup("red")
s = stock("green")
web.post("/api/queue/load", json={"slots": [{"printer": "t1", "entity": x["put"][0]["entity"], "spool": s["green"]}]})
web.post("/api/queue/load", json={"slots": []})      # closed
machines._auto_assign("t1")
fill(1, color=C["green"] + "FF")
ok("closed: nothing is assumed any more", not spool(s["green"])["ams_slot"])
p = setup("red", None, "blue", "white")
s = stock("green")
p._changed()
p.raw["print"]["ams"].update(tray_exist_bits="f", tray_reading_bits="0")       # slot 2: something the printer does not know
p._changed()
x = plan(pr("green"))
web.post("/api/queue/load", json={"slots": [{"printer": "t1", "entity": y["entity"], "spool": y["spool"]} for y in x["put"]]})
for bits in ("2", "0"):
    p.raw["print"]["ams"]["tray_reading_bits"] = bits
    p._changed()
ok("the AMS only read a slot once more: nothing was put in", puts(x) == {1: "green"} and not spool(s["green"])["ams_slot"], (x, spool(s["green"])))
p = setup("white")
s = stock("green", "blue")
x = plan(pr("green", "blue"))
web.post("/api/queue/load", json={"slots": [{"printer": "t1", "entity": y["entity"], "spool": y["spool"]} for y in x["put"]]})
machines._auto_assign("t1")
swap = {y["spool"]: y for y in x["put"]}
fill(swap[s["blue"]]["gid"], color=C["green"] + "FF")
fill(swap[s["green"]]["gid"], color=C["blue"] + "FF")
ok("swapped: each is taken for what the printer says", (spool(s["green"])["ams_slot"], spool(s["blue"])["ams_slot"]) == (swap[s["blue"]]["slot"], swap[s["green"]]["slot"]), (spool(s["green"]), spool(s["blue"])))
p = setup("white")
chip = new_spool(P["green"])
with db.session(write=True) as c:
    c.execute("UPDATE spools SET tray_uid = '000000000000000000000000000000AB' WHERE id = ?", (chip,))
machines._auto_assign("t1")
one = {"slots": [{"printer": "t1", "entity": plan(pr("green"))["put"][0]["entity"], "spool": chip}]}
web.post("/api/queue/load", json=one)
fill(1, color="808080FF")
ok("a Bambu spool is not assumed, the AMS reads it", web.post("/api/queue/load", json={**one, "in": True}).json()["waiting"] == [chip] and not spool(chip)["ams_slot"])
report(p, gcode_state="RUNNING", mc_percent=5, task_id="9", subtask_id="9", subtask_name="y")
ok("during a print it reads it only afterwards: said to be in counts", web.post("/api/queue/load", json={**one, "in": True}).json()["waiting"] == [] and spool(chip)["ams_slot"], spool(chip))
# ------------------------------------------------------------ what the printer does not name: only what is sure
p = setup("red", None, "white", "white")
s, blue = stock("green"), new_spool(P["blue"])
x = plan(pr("green"))
web.post("/api/queue/load", json=body(x))
machines._auto_assign("t1")
machines.may_go_in(blue)
fill(x["put"][0]["gid"], **EMPTY)
ok("one that was just scanned comes before the one planned", spool(blue)["ams_slot"] == x["put"][0]["slot"] and not spool(s["green"])["ams_slot"] and not machines.waits_for(blue),
   (spool(blue)["ams_slot"], spool(s["green"])["ams_slot"]))
p = setup(None, None, "white", "white")
fill(0, **EMPTY)
red, s = new_spool(P["red"]), stock("green")
machines.lies_there(next(t for t in ams.view("t1") if t["entity"] == "bambu:0"), red)
ok("red lies in slot 1", spool(red)["ams_slot"] == "AMS 1 · Slot 1")
x = plan(pr("green"))
ok("green goes into slot 2", x["put"][0]["gid"] == 1, x)
web.post("/api/queue/load", json=body(x))
machines._auto_assign("t1")
out_of(0)
fill(0, **EMPTY)
ok("taken out and put back: not taken for the last one to come", not spool(s["green"])["ams_slot"], spool(s["green"]))
fill(1, **EMPTY)
ok("the planned slot fills up: that is it", spool(s["green"])["ams_slot"] == "AMS 1 · Slot 2")
ok("... and then there is nothing more to load, a second one stays in the storage", (new_spool(P["green"]), plan(pr("green")))[1] is None, plan(pr("green")))
web.post(f"/api/spools/{s['green']}/unassign")
web.post("/api/queue/load", json=body(x))
out_of(1)
fill(1, **EMPTY)
ok("taken back by hand: not assumed again", not spool(s["green"])["ams_slot"], spool(s["green"]))
p = setup("white")
s = stock("green")
x = plan(pr("green"))
for win in ("one", "two"):
    web.post("/api/queue/load", json=body(x, win=win))
web.post("/api/queue/load", json={"slots": [], "win": "two"})
machines._auto_assign("t1")
fill(x["put"][0]["gid"], **EMPTY)
ok("closed on one device, still open on the other", spool(s["green"])["ams_slot"] == x["put"][0]["slot"])

# ------------------------------------------------------------ two of about the same color in the AMS: one makes room
with db.session(write=True) as c:
    gold = c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, 'T-gold', '#FFD800', 'single')", (line,)).lastrowid
P["gold"], C["gold"] = gold, "FFD800"
p = setup("yellow", "gold", "green", None)
s = stock("red", "blue")
x = plan(pr("yellow", "green", "red", "blue"))
ok("four colors, the AMS holds yellow twice: the second one goes", x and {y["spool"] for y in x["put"]} == {s["red"], s["blue"]} and {y["gid"] for y in x["put"]} - {0, 1} == {3}, x)

# ------------------------------------------------------------ copies
p = setup()
stock("green")
ok("five copies, filament for three: said so", plan(pr("green", g=300, copies=5))["prints"] == 3, plan(pr("green", g=300, copies=5)))
p = setup()
for _ in range(3):
    new_spool(P["green"])
two = {**pr("green"), "copies": 2}
prs = [{"id": i, "name": i, "model": "", "nozzles": [], "online": True, "state": "IDLE", "left_min": 0} for i in ("t1", "t2")]
got = queueload.for_queue([two], {"entries": {two["id"]: {"runs": {"t1": (1, 0), "t2": (1, 0)}}}}, prs)
ok("two copies on two printers: one of them here", [(x["printer"], x["prints"]) for x in got] == [("t1", 1)], got)

for bad_one in ({"slots": [1, "x", None]}, {"slots": [{"spool": 10 ** 9, "printer": "zz", "entity": "q"}], "in": True}, {}):
    ok(f"odd: {bad_one}", web.post("/api/queue/load", json=bad_one).status_code == 200)
q = web.get("/api/queue").json()
ok("the queue brings it along", q["load"] == [], q.get("load"))
live.printers.clear()
done()
