"""A slot kept free for a color on the way stays kept while its spool waits in the reserve or in the AMS, until it has its slot."""
from helper import Client, begin, done, ok

begin()
from filament_tool import db, settings, shelves
from filament_tool.main import app

c = Client(app)
A, B = [r[0] for r in db.connect().execute("SELECT id FROM products WHERE variant_id IS NOT NULL ORDER BY id LIMIT 2")]
with db.session(write=True) as conn:
    s1, s2 = [r[0] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos LIMIT 2")]
    res = conn.execute("SELECT id FROM slots WHERE kind = 'overflow' LIMIT 1").fetchone()[0]
    shelves.keep_ordered(conn, {s2: A, s1: B})
order = lambda *ids: settings.save({"shop_list": [{"id": i, "state": "ordered", "order": "o1", "qty": 1, "since": "2026-12-27 10:00:00"} for i in ids]})
slots = lambda: {s["id"]: s["keep"] for s in c.get("/api/overview").json()["slots"] if s.get("keep")}


def run(sql, *a):
    with db.session(write=True) as conn:
        return conn.execute(sql, a).lastrowid


order(A, B)
k = slots()
ok("on the way: both are kept", set(k) == {s1, s2} and not k[s2]["here"], k)
i = run("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 0)", A, res)
order(B)
k = slots()
ok("it came and is in the reserve: still kept, and the slot says where it is", s2 in k and k[s2]["here"] and k[s2]["at"] == res, k.get(s2))
run("UPDATE spools SET slot_id = NULL, ams_slot = 'AMS 1 · Slot 1' WHERE id = ?", i)
k = slots()
ok("in the AMS without a slot: still kept", s2 in k and k[s2]["here"] and k[s2]["at"] is None, k.get(s2))
with db.session() as conn:
    ok("the slot proposed for it is the one kept", shelves.propose_slot(conn, A) == (s2, 1), shelves.propose_slot(conn, A))
run("UPDATE spools SET slot_id = ?, in_cabinet = 1, ams_slot = NULL WHERE id = ?", s2, i)
ok("on its slot: a normal slot again", set(slots()) == {s1}, slots())
order()
ok("the other one is no longer on order and never came: free again", not slots(), slots())
# kept with 1.5.0, which did not note when: a spool from long ago is not the one the slot waits for
run("UPDATE spools SET slot_id = NULL, in_cabinet = 0, ams_slot = 'AMS 1 · Slot 1' WHERE id = ?", i)
with db.session(write=True) as conn:
    shelves.keep_ordered(conn, {s2: A})
    conn.execute("DELETE FROM slot_keep_from")
db.init()
order(A)
ok("from 1.5.0: kept as long as it is on order", set(slots()) == {s2}, slots())
order()
ok("and free once it is not", not slots(), slots())
done()
