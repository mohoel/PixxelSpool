"""Deleted spools come back for 30 days; one that is replaced is on its way again; an order said later than when the spool was stored."""
import json
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, settings, shelves

begin(lang="en")
c = Client(main.app)
db.backup = lambda *a, **k: None


def q(sql, *a):
    with db.session(write=True) as conn:
        r = conn.execute(sql, a).fetchall()
        return [tuple(x) for x in r]


def way():
    return [(e["id"], e["qty"], e.get("order")) for e in settings.load().get("shop_list") or [] if e.get("state") == "ordered"]


pid = q("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' ORDER BY p.id LIMIT 1")[0][0]
with db.session(write=True) as conn:
    slot = shelves.propose_slot(conn, pid)[0]
a = new_spool(pid, slot_id=slot, in_cabinet=1, tray_uid="AA" * 16, tag_uid="1234", price=17.5, price_own=1, opened_at="2026-12-01", remain_pct=60)
q("INSERT INTO usage (spool_id, remain_pct) VALUES (?, 60)", a)
q("INSERT INTO weighings (spool_id, grams, prints) VALUES (?, 700, 0)", a) if "prints" in [r[1] for r in q("PRAGMA table_info(weighings)")] else None
q("INSERT INTO events (spool_id, action, detail) VALUES (?, 'opened', '')", a)
q("INSERT INTO prints (task, name, state, detail) VALUES ('t', 'Vase', 'finish', ?)", json.dumps([{"slot": "A1", "grams": 5, "spool_id": a}]))
was = c.get(f"/api/spools/{a}").json()
t = c.delete(f"/api/spools/{a}").json()["trash"]
ok("gone, and in the bin", c.get(f"/api/spools/{a}").status_code >= 400 and [x["spool"] for x in c.get("/api/trash/spools").json()] == [a] and c.get("/api/overview").json()["spools_deleted"] == 1)
ok("the print keeps it as text", json.loads(q("SELECT detail FROM prints")[0][0])[0]["spool_id"] is None)
r = c.post(f"/api/trash/spools/{t}/restore")
now = r.json()
same = [k for k in was if was[k] != now.get(k) and k not in ("updated_at", "dry_clock")]
ok("back as it was", r.status_code == 200 and not same, (same, r.text[:200]))
ok("with its print, readings and history", (json.loads(q("SELECT detail FROM prints")[0][0]), q("SELECT COUNT(*) FROM usage WHERE spool_id = ?", a), q("SELECT COUNT(*) FROM events WHERE spool_id = ? AND action = 'opened'", a))
   == ([{"slot": "A1", "grams": 5, "spool_id": a}], [(1,)], [(2,)]), (q("SELECT detail FROM prints"), q("SELECT * FROM events"), q("SELECT * FROM usage")))
ok("only once", c.post(f"/api/trash/spools/{t}/restore").status_code >= 400 and c.get("/api/trash/spools").json() == [])

# its number, its slot and its tag were given to another one meanwhile
t = c.delete(f"/api/spools/{a}").json()["trash"]
b = new_spool(pid, slot_id=slot, in_cabinet=1, tray_uid="AA" * 16)
sp = c.post(f"/api/trash/spools/{t}/restore").json()
ok("a new number, no tag, another slot", a == b and sp["id"] != a and sp["tray_uid"] is None and sp["slot_id"] != slot, sp)
ok("the print is that of the old one", json.loads(q("SELECT detail FROM prints")[0][0])[0]["spool_id"] == sp["id"])
r = c.post("/api/spools/bulk", json={"ids": [b, sp["id"]], "action": "delete"}).json()
ok("several at once", r["done"] == 2 and len(r["trash"]) == 2 and all(c.post(f"/api/trash/spools/{x}/restore").status_code == 200 for x in r["trash"]))
c.delete(f"/api/spools/{b}")
q("UPDATE spools_trash SET ts = datetime('now', 'localtime', '-31 days')")
ok("after 30 days it is gone for good", c.get("/api/trash/spools").json() == [])

# ---- another one comes for it
for i in q("SELECT id FROM spools WHERE product_id = ?", pid):
    c.delete(f"/api/spools/{i[0]}")
settings.save({"orders": [], "shop_list": [{"id": pid, "qty": 1, "since": "2026-01-01 10:00:00"}]})
c.post("/api/orders", json={"items": [{"id": pid, "qty": 1, "total": "20"}], "shipping": "0", "date": "2026-12-01"})
oid = settings.load()["orders"][-1]["id"]
d = new_spool(pid, not_ordered=1, created_at="2026-12-10 10:00:00")
x = c.get(f"/api/spools/{d}/order").json()
ok("stored with a wrong No: the order still waits and can be chosen", x["now"] is None and [f["id"] for f in x["fits"]] == [oid], x)
r = c.post(f"/api/spools/{d}/order", json={"order": oid}).json()
ok("it is from that order, with its price", (r["order_id"], r["price"], r["order_day"], r["not_ordered"] if "not_ordered" in r else 0) == (oid, 20.0, "2026-12-01", 0), r)
c.get("/api/insights")
ok("nothing is on the way any more", way() == [] or c.get("/api/insights").json()["shopping"]["noted"] == [], way())
ok("an unknown order is refused", c.post(f"/api/spools/{d}/order", json={"order": "nope"}).status_code >= 400)
c.delete(f"/api/spools/{d}?replace=false")
ok("not replaced: nothing is on the way", not [n for n in c.get("/api/insights").json()["shopping"]["noted"] if n["state"] == "ordered"])
e = new_spool(pid, order_id=oid, created_at="2026-12-10 10:00:00", opened_at="2026-12-11")
c.delete(f"/api/spools/{e}?replace=true")
ok("replaced: its order waits for one again", [(n["id"], n["qty"], n["order"]) for n in c.get("/api/insights").json()["shopping"]["noted"] if n["state"] == "ordered"] == [(pid, 1, oid)], way())
f = new_spool(pid, order_id=oid)
c.post(f"/api/spools/{f}/order", json={"order": ""})
ok("not from there after all: the order waits again", c.get(f"/api/spools/{f}/order").json()["now"] is None and way() == [(pid, 1, oid)], way())
done()
