"""The spools of a reserve in an order of one's own: kept by the server, others follow by line and number, and a spool that left the
reserve is not missed."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, queries

begin()
c = Client(main.app)
with db.session(write=True) as conn:
    shelf = [r["id"] for r in conn.execute("SELECT id FROM slots WHERE kind = 'overflow' ORDER BY cabinet, row")]
    products = [r["id"] for r in conn.execute("SELECT id FROM products ORDER BY id LIMIT 5")]
ids = [new_spool(p) for p in products]
with db.session(write=True) as conn:
    conn.executemany("UPDATE spools SET slot_id = ?, in_cabinet = 0 WHERE id = ?", [(shelf[0], i) for i in ids[:4]])


def lie(slot=None):
    with db.session() as conn:
        return [s["id"] for s in next(x for x in queries.overview(conn)["slots"] if x["id"] == (slot or shelf[0]))["spools"]]


def by_hand():
    with db.session() as conn:
        return {s["id"] for s in queries.overview(conn)["slots"] if s.get("ordered")}


put = lambda slot, order: c.post("/api/reserve/order", json={"slot": slot, "ids": order}).status_code
before = lie()
ok("no order of one's own yet", not by_hand(), by_hand())
want = [before[2], before[0], before[3], before[1]]
ok("in the order put by hand", put(shelf[0], want) == 200 and lie() == want, (before, want, lie()))
ok("the storage is told which reserve is in one", by_hand() == {shelf[0]}, by_hand())
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET slot_id = ? WHERE id = ?", (shelf[0], ids[4]))
ok("one that comes later goes last", lie() == want + [ids[4]], lie())
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET slot_id = NULL WHERE id = ?", (want[0],))
ok("one that is gone leaves the others as they are", lie() == want[1:] + [ids[4]], lie())
ok("put again, with one that is not there any more and one twice", put(shelf[0], [ids[4], want[0], want[1], want[1]]) == 200 and lie()[:2] == [ids[4], want[1]], lie())
cab = next(x for x in queries.overview(db.connect())["slots"] if x["kind"] == "cabinet")["id"]
bad = [put(cab, ids), put("nowhere", ids), put(None, ids), put(shelf[0], None), put(shelf[0], ["1"]), put(shelf[0], [True])]
ok("no reserve or no spools: refused", all(400 <= x < 500 for x in bad), bad)
done()
