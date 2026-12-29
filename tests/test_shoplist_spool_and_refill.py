"""One color on the shopping list with a spool and as a refill: each its own number, only one of them ordered, ordered again."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, orderbook, settings

begin(lang="en")
c = Client(main.app)
with db.session(write=True) as conn:
    pid = conn.execute("SELECT id FROM products WHERE sold_as IS NULL ORDER BY id LIMIT 1").fetchone()[0]


def put(**kw):
    return c.post("/api/shoplist", json={"product_id": pid, **kw})


def open_():
    e = next((n for n in c.get("/api/insights").json()["shopping"]["noted"] if n["id"] == pid and n["state"] != "ordered"), None)
    return e and (e["qty"], e.get("refills"), e["refill"])


put(on=True)
ok("one with a spool", open_() == (1, None, False), open_())
put(on=True, qty=2, refills=1)
ok("and one as a refill", open_() == (2, 1, False), open_())
put(on=True, qty=4)
ok("more of it: the refill stays one", open_() == (4, 1, False), open_())
put(state="cart")
ok("another status keeps both", open_() == (4, 1, False), open_())
put(on=True, qty=1, refills=1)
ok("only the refill is left: one row", open_() == (1, None, True), open_())
put(on=True, qty=3, refills=1)
put(refill=True)
ok("all as a refill", open_() == (3, None, True), open_())
put(on=True, qty=3, refills=1)
c.post("/api/orders", json={"items": [{"id": pid, "qty": 1, "total": "10", "refill": True}], "shipping": "0"})
ok("only the refill ordered: those with a spool stay noted", open_() == (2, None, False), open_())
oid = settings.load()["orders"][-1]["id"]
c.delete(f"/api/orders/{oid}?keep=true")
ok("cancelled: noted again, as a refill", open_() == (3, 1, False), open_())
put(on=False)
put(on=True, qty=3, refills=1)
c.post("/api/orders", json={"items": [{"id": pid, "qty": 2, "total": "30"}, {"id": pid, "qty": 1, "total": "10", "refill": True}], "shipping": "0"})
ok("both ordered: nothing left", open_() is None, open_())
oid = settings.load()["orders"][-1]["id"]
ok("ordered again: both kinds", c.post(f"/api/orders/{oid}/again").status_code == 200 and open_() == (3, 1, False), open_())
put(state="ordered")
m = [n for n in c.get("/api/insights").json()["shopping"]["noted"] if n["state"] == "ordered" and n["order"].startswith("m")][0]
ok("marked as ordered by hand keeps both", (m["qty"], m.get("refills")) == (3, 1), m)
kinds = []
for i in range(3):
    with db.session(write=True) as conn:
        o = orderbook.next_order(conn, pid, m["order"])
    kinds.append(o["refill"])
    new_spool(pid, order_id=m["order"], bought_refill=int(o["refill"]))
ok("first the ones with a spool, then the refill", kinds == [False, False, True], kinds)
done()
