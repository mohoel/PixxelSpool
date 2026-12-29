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

# ---- unpacking a delivery
from filament_tool import shoplist, settings  # noqa: E402
with db.session() as conn:
    P, Q = [r[0] for r in conn.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Matte' AND p.sold_as IS NULL LIMIT 2")]
N = iter(range(1, 99))


def order(items, **k):
    settings.save({"shop_list": [], "orders": [], "parcels": []})
    r = c.post("/api/orders", json={"items": [{"added": True, **i} for i in items], "shipping": "0", "credits_used": "0", "credits_earned": "0", "gift": "0"})
    assert r.status_code == 200, r.text
    return r.json()["order"]["id"]


def scan(p, **k):
    n = next(N)
    r = c.post("/api/spools", json={"tag": {"tray_uid": f"{n:032X}", "uid": f"{n:08X}"}, "product_id": p, "auto": "slot", **k})
    assert r.status_code == 200, r.text
    return r.json()


def way():
    with db.session() as conn:
        return sorted((x["id"], (x.get("parcel") or {}).get("id"), x["qty"]) for x in shoplist.noted(conn, settings.load()) if x["state"] == "ordered")


clear()
o = order([{"id": P, "qty": 1, "total": "20"}, {"id": Q, "qty": 2, "total": "40"}])
s = scan(P, prefer=o)
c.delete(f"/api/spools/{s['id']}")
ok("stored by mistake and deleted: on its way again", way() == [(P, None, 1), (Q, None, 2)], way())
s = scan(P, prefer=o)
ok("scanned again: with its price and order", (s["price"], s["order_id"]) == (20, o), (s["price"], s["order_id"]))
c.post("/api/spools/bulk", json={"ids": [s["id"]], "action": "delete"})
ok("the same with several at once", (P, None, 1) in way(), way())
s = scan(P, prefer=o)
way()           # (a page looks at the list: the color is complete)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET created_at = '2026-11-01 10:00:00' WHERE id = ?", (s["id"],))
c.delete(f"/api/spools/{s['id']}")
ok("given away later: not waited for", way() == [(Q, None, 2)], way())

clear()
o = order([{"id": P, "qty": 2, "total": "40"}])
settings.save({"parcels": [{"id": "a", "order": o, "date": "2026-12-20", "carrier": "dhl", "no": "1"}, {"id": "b", "order": o, "date": "2026-12-21", "carrier": "dpd", "no": "2"}],
               "shop_list": [{**settings.load()["shop_list"][0], "parcels": {"a": 1, "b": 1}}]})
scan(P, prefer=o, parcel="b")
ok("the second parcel comes first: the first is still on its way", way() == [(P, "a", 1)], way())
with db.session() as conn:
    now = settings.load()
    got = [(x.get("parcel") or {}).get("id") for x in shoplist.arrived(conn, now, shoplist.noted(conn, now))]
ok("and the second one has arrived", got == ["b"], got)
scan(P, prefer=o, parcel="a")
ok("both are in", way() == [], way())

clear()
o = order([{"id": P, "qty": 1, "total": "20"}, {"id": P, "qty": 1, "total": "17", "refill": True}])
s = scan(P, prefer=o)
c.patch(f"/api/spools/{s['id']}", json={"is_refill": True})
s2 = scan(P, prefer=o)
ok("the refill scanned first and corrected: the other one comes with a spool", not s2["is_refill"], s2["is_refill"])

# ---- without an AMS a refill sits on a spool as well
c.post(f"/api/spools/{s['id']}/take")
with db.session() as conn:
    ask = conn.execute("SELECT refill_ask FROM spools WHERE id = ?", (s["id"],)).fetchone()[0]
c.post(f"/api/spools/{s2['id']}/take")
with db.session() as conn:
    ask2 = conn.execute("SELECT refill_ask FROM spools WHERE id = ?", (s2["id"],)).fetchone()[0]
ok("taken out: asked which spool, only for the refill", (ask, ask2) == (1, 0), (ask, ask2))

# ---- from the statistics into the history: the same period; the export says what failed
clear()
for n, (day, st, why) in enumerate((("2026-11-05", "failed", None), ("2026-12-05", "finish", "warp"), ("2026-12-06", "failed", "fine"))):
    i = a_print(state=st, task=f"s{n}")
    with db.session(write=True) as conn:
        conn.execute("UPDATE prints SET ts = ?, reason = ? WHERE id = ?", (day + " 10:00:00", why, i))
g = lambda q: c.get("/api/prints/list" + q).json()
ok("the history of a period", (g("")["count"], g("?from=2026-12-01&to=2026-12-31")["count"], g("?from=2026-12-06")["count"]) == (3, 2, 1))
rows = [r.split(",") for r in c.get("/api/export/prints.csv").text.lstrip("\ufeff").splitlines()]
ok("failed prints in the export as the statistics count them", [r[-1] for r in rows] == ["failure", "unknown", "warp", ""], rows)

# ---- Spoolman: a file saved again by Excel, the price of the filament, a table that is something else
from filament_tool import spoolman                 # noqa: E402
CSV_ = "id,remaining_weight,price,filament.name,filament.material,filament.price,filament.vendor.name\n1,500,,Grün,PLA,19.5,Acme\n2,400,12.5,Grün,PLA,19.5,Acme\n"
for how, blob in (("comma", CSV_.encode()), ("semicolon", CSV_.replace(",", ";").encode("utf-8-sig")), ("Windows", CSV_.replace(",", ";").encode("cp1252")),
                  ("tabs", CSV_.replace(",", "\t").encode("utf-16"))):
    got = spoolman.parse_file(blob)
    ok(f"Spoolman file with {how}", [(x["id"], x["filament"]["name"]) for x in got] == [("1", "Grün"), ("2", "Grün")], got)
try:
    spoolman.parse_file(c.get("/api/export/spools.csv").content); ok("an own export is not from Spoolman", False)
except spoolman.InventoryError as e:
    ok("an own export is not from Spoolman", "Spoolman" in str(e))

# ---- a backup unpacked on a Mac and packed again
import io                                          # noqa: E402
import zipfile                                     # noqa: E402
raw = c.get("/api/backup/download")
src, out = zipfile.ZipFile(io.BytesIO(raw.content)), io.BytesIO()
with zipfile.ZipFile(out, "w") as z:
    for n in src.namelist():
        z.writestr("pixxelspool-backup/" + n, src.read(n))
        z.writestr("__MACOSX/pixxelspool-backup/._" + n, b"x")
r = c.post("/api/backup/restore", content=out.getvalue(), headers={"Content-Type": "application/zip"})
ok("a backup in a folder is restored", r.status_code == 200, r.text)

# ---- a printer gets another name: its prints, dryings and the hours of its parts go along
from filament_tool import spareparts               # noqa: E402
clear()
settings.save({"parts": [{"id": "p1", "name": "Nozzle", "qty": 0, "mounted": [{"id": "m1", "printer": "A1", "since": "2026-01-01"}]}]})
one = a_print(task="r1")
with db.session(write=True) as conn:
    conn.execute("UPDATE prints SET printer = 'A1', minutes = 120, ts = '2026-05-05 10:00:00' WHERE id = ?", (one,))
with db.session(write=True) as conn:
    spareparts.printer_renamed(conn, "A1", "Workshop")
with db.session() as conn:
    m = settings.load()["parts"][0]["mounted"][0]
    ok("the prints of a renamed printer", conn.execute("SELECT printer FROM prints WHERE id = ?", (one,)).fetchone()[0] == "Workshop")
    ok("its parts keep their hours", (m["printer"], spareparts._part_hours(conn, m)) == ("Workshop", 2.0), m)
ok("a limit with a comma", (settings._clamp("2,5", 0, 50, 5), settings._clamp("7.6", 0, 50, 5), settings._clamp("x", 0, 50, 5), settings._clamp("inf", 0, 50, 5)) == (2, 8, 5, 5))

# ---- one project, written in two ways
clear()
a, b = a_print(task="j1"), a_print(task="j2")
proj = lambda: [x["project"] for x in sorted(c.get("/api/prints/list").json()["prints"], key=lambda x: x["id"])]
c.patch(f"/api/prints/{a}", json={"project": "Kunde Müller"}); c.patch(f"/api/prints/{b}", json={"project": "kunde müller"})
ok("the same project", proj() == ["Kunde Müller"] * 2, proj())
c.patch(f"/api/prints/{b}", json={"project": "KUNDE Müller"})
ok("another spelling is for all its prints", proj() == ["KUNDE Müller"] * 2, proj())

# ---- the queue: files that wait stay when the archive is emptied, what runs now takes its part first
from filament_tool import archive, planned_check   # noqa: E402
gone, real = [], (archive._files, archive.remove)
archive._files, archive.remove = lambda: [(__import__("pathlib").Path(x + ".3mf"), {}) for x in "ab"], lambda sha: gone.append(sha) or 1
ok("a file that waits stays", (archive.clear({"a"}), gone) == (1, ["b"]), gone)
archive._files, archive.remove = real
was, planned_check._running = planned_check._running, lambda pid, slots: {0: 300, 1: 20, 2: 5}
ok("what the running print still takes, by product", planned_check.running("p1", [{"gid": 0, "product_id": 7}, {"gid": 1, "product_id": 7}, {"gid": 2, "product_id": None}]) == {7: 320})
planned_check._running = was

# ---- a spool almost empty, for a moment not, and again: the message is back, without being news
notices.add("stock", "low:77", "Spool almost empty: {0} ({1} %), no spare in storage", ["x", 4], "warn")


def seen():
    with db.session() as conn:
        return [tuple(r) for r in conn.execute("SELECT hidden, read FROM notices WHERE key = 'low:77'")]


notices.hide_done("low:", set()); a = seen()
notices.hide_done("low:", {"low:77"}); b = seen()
ok("it goes and comes back", (a, b) == ([(1, 2)], [(0, 1)]), (a, b))
notices.clear(); notices.hide_done("low:", {"low:77"})
ok("hidden by hand it stays hidden", seen()[0][0] == 1, seen())

# ---- the refill switch by mistake; a deleted spool of an old invoice
sw = new_spool()
c.patch(f"/api/spools/{sw}", json={"is_refill": 1}); on = c.get(f"/api/spools/{sw}").json()["bought_refill"]
c.patch(f"/api/spools/{sw}", json={"is_refill": 0})
ok("on and off again: not bought as a refill", (on, c.get(f"/api/spools/{sw}").json()["bought_refill"]) == (1, 0), on)
settings.save({"orders": [{"id": "old1", "date": "2026-03-01", "imported": True}], "shop_list": []})
gone_ = new_spool(order_id="old1")
c.delete(f"/api/spools/{gone_}")
ok("nothing of an old invoice is on the way", not settings.load().get("shop_list"), settings.load().get("shop_list"))
done()
