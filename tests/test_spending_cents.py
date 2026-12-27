"""Three spools for 100: each is 33.33 in the storage. The statistics show what was paid, like the order, not 99.99."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main

begin()
web = Client(main.app)
a = db.connect().execute("SELECT id FROM products WHERE sold_as IS NULL OR sold_as = '' ORDER BY id LIMIT 1").fetchone()[0]
web.post("/api/shoplist", json={"product_id": a, "on": True, "qty": 3})
oid = web.post("/api/orders", json={"items": [{"id": a, "qty": 3, "total": 100}]}).json()["order"]["id"]
total = lambda: (lambda s: (s["total"], sum(m["total"] for m in s["months"])))(web.get("/api/spending").json())


def came(price=33.33, **k):
    i = new_spool(product_id=a, **k)
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET order_id = ?, price = ?, created_at = datetime('now', 'localtime'), received_at = date('now', 'localtime') WHERE id = ?", (oid, price, i))
    return i


came(), came()
ok("two of three: what they cost", total() == (66.66, 66.66), total())
last = came()
ok("all here: the sum of the order", total() == (100, 100), total())
with db.session(write=True) as c:
    c.execute("UPDATE spools SET price = 20, price_own = 1 WHERE id = ?", (last,))
ok("a price of its own counts as it is", total() == (86.66, 86.66), total())
done()
