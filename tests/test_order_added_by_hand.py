"""An order gets spools that were never on the shopping list: bought ones and ones the shop gave away, also the same color twice."""
from helper import Client, begin, done, ok
from filament_tool import db, invoice, main, orderbook, scanning, settings, shoplist

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None
invoice.text_of = lambda data: data.split(b"%%", 1)[1].decode()
with db.session(write=True) as conn:
    rows = conn.execute("SELECT p.id, p.variant_id FROM products p JOIN lines l ON l.id = p.line_id WHERE p.sold_as IS NULL AND p.variant_id <> '' AND l.brand IS NULL LIMIT 4").fetchall()
    a, b, d, e = (r["id"] for r in rows)
    var = {r["id"]: r["variant_id"] for r in rows}
SINCE = "2026-01-01 10:00:00"


def order(oid=None):
    return next(o for o in reversed(settings.load()["orders"]) if oid in (None, o["id"]))


def note(*ids, qty=1):
    settings.save({"orders": [], "shop_list": [{"id": i, "qty": qty, "since": SINCE} for i in ids], "credits": 100})


def empty(conn):
    for t in [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND sql LIKE '%REFERENCES spools%'")] + ["spools"]:
        conn.execute(f"DELETE FROM {t}")


def on(state="ordered"):
    return sorted((x["id"], x["qty"]) for x in settings.load()["shop_list"] if (x.get("state") == "ordered") == (state == "ordered"))


def store(pid, oid):
    n = store.n = getattr(store, "n", 0) + 1
    with db.session(write=True) as conn:
        s, _ = scanning.store_auto(conn, {"tray_uid": f"{n:032X}", "uid": f"{n:08X}"}, pid, prefer=oid)
        return bool(conn.execute("SELECT is_refill FROM spools WHERE id = ?", (s["id"],)).fetchone()[0]), s["price"]


post = lambda items, **k: c.post("/api/orders", json={"items": items, "shipping": k.get("shipping", "0"), "credits_used": "0", "credits_earned": "0", "gift": "0"})
lines = lambda o: [(i["id"], i["qty"], i["total"], i["refill"], bool(i.get("free"))) for i in o["items"]]

# an empty shopping list
note()
r = post([{"id": a, "qty": 2, "total": "40", "added": True}, {"id": b, "qty": 1, "total": "0", "refill": True, "free": True, "added": True}], shipping="4")
o = order()
ok("recorded without a shopping list", r.status_code == 200 and lines(o) == [(a, 2, 40, False, False), (b, 1, 0, True, True)], r.text[:200])
ok("the gift costs nothing and takes no share of the shipping", [i["paid"] for i in o["items"]] == [22, 0] and o["total"] == 44, o)
ok("both are on their way", on() == sorted([(a, 2), (b, 1)]), settings.load()["shop_list"])
ok("a color that is not on the list still needs to be added on purpose", post([{"id": d, "qty": 1, "total": "5"}]).status_code >= 400 and len(settings.load()["orders"]) == 1)
ok("not one that does not exist", post([{"id": 999999, "qty": 1, "total": "5", "added": True}]).status_code >= 400)

# the color is bought and given away: a refill as a gift next to a spool
note(a)
post([{"id": a, "qty": 1, "total": "20"}, {"id": a, "qty": 1, "total": "0", "refill": True, "free": True, "added": True}])
o = order()
ok("two lines of one color", lines(o) == [(a, 1, 20, False, False), (a, 1, 0, True, True)], o["items"])
ok("one entry on the way for both", on() == [(a, 2)] and not on("list"), settings.load()["shop_list"])
ok("... which share the price", [store(a, o["id"]), store(a, o["id"])] == [(False, 10), (True, 10)])
with db.session() as conn:
    ok("nothing is missing any more", orderbook.next_order(conn, a, o["id"]) is None)
    ok("... nor on the shopping list", not [x for x in shoplist.noted(conn, settings.load()) if x["id"] == a])

# noted for more than was added by hand
note(b, qty=3)
post([{"id": b, "qty": 1, "total": "0", "free": True, "added": True}])
ok("the rest stays on the shopping list", (on(), on("list")) == ([(b, 1)], [(b, 2)]), settings.load()["shop_list"])
note(b)
post([{"id": b, "qty": 1, "total": "0", "free": True, "added": True}])
ok("nothing left to buy", (on(), on("list")) == ([(b, 1)], []), settings.load()["shop_list"])

# into an order recorded before
note(d)
post([{"id": d, "qty": 1, "total": "20"}])
oid = order()["id"]
get = lambda: c.get(f"/api/orders/{oid}/lines").json()["lines"]
keep = lambda ls: [{k: x.get(k) for k in ("id", "qty", "total", "refill", "free")} for x in ls]
was = keep(get())
r = c.patch(f"/api/orders/{oid}", json={"items": was + [{"id": d, "qty": 1, "total": "0", "refill": True, "free": True}, {"id": e, "qty": 1, "total": "15"}], "was": was})
ok("a gift and a bought one added later", r.status_code == 200 and lines(order(oid)) == [(d, 1, 20, False, False), (d, 1, 0, True, True), (e, 1, 15, False, False)], r.text[:300])
ok("... all on their way", on() == sorted([(d, 2), (e, 1)]), settings.load()["shop_list"])
was = keep(get())
r = c.patch(f"/api/orders/{oid}", json={"items": [x for x in was if not x["free"]], "was": was})
ok("the gift taken out again", r.status_code == 200 and lines(order(oid)) == [(d, 1, 20, False, False), (e, 1, 15, False, False)] and (d, 1) in on(), (r.text[:200], on()))
r = c.patch(f"/api/orders/{oid}", json={"items": [{"id": d, "qty": 1, "total": "0", "refill": False, "free": True}, {"id": e, "qty": 1, "total": "15", "free": False}], "was": keep(get())})
ok("a free one is only what is said to be free", [i.get("free") for i in order(oid)["items"]] == [True, None], order(oid)["items"])


# the invoice comes later: which line is which
def pdf(no, ls):
    m = lambda v: f"€{v:.2f}"
    total = sum(q * p for _, _, q, p in ls)
    text = [x for pid, way, q, p in ls for x in ("PLA", f"SKU: {var[pid]}-1.75-1000-{way}", f"Variant: Color / {'Refill' if way == 'RFL' else 'Filament with spool'} / 1 kg", f"{q} {m(p)} {m(p * q)}")]
    return ("%PDF-1.4%%" + "\n".join(["Bambulab GmbH", f"Order Number: {no}", f"Invoice Number: I{no}", "Payment Date: 2026-12-29", "Items Qty Price Total", *text,
                                      f"Items Subtotal {m(total)}", f"Grand total {m(total)}"])).encode()


def add_invoice(no, ls):
    r = c.post(f"/api/invoice/read?order={order()['id']}", data=pdf(no, ls), headers={"Content-Type": "application/pdf"}).json()
    a_ = c.post("/api/invoice/apply", json={"token": r.get("token"), "order": order()["id"]})
    return r, a_


note(e)
post([{"id": e, "qty": 1, "total": "0", "refill": True, "free": True, "added": True}, {"id": e, "qty": 1, "total": "16", "refill": True}])
r, x = add_invoice("DE1", [(e, "RFL", 1, 15.5)])
ok("a gift that is not on the invoice stays one", x.status_code == 200 and lines(order()) == [(e, 1, 0, True, True), (e, 1, 15.5, True, False)], (r, x.text[:300], order()["items"]))
ok("... and what was paid is right", order()["total"] == 15.5 and on() == [(e, 2)], (order(), on()))
note(b)
post([{"id": b, "qty": 1, "total": "0", "refill": True, "free": True, "added": True}, {"id": b, "qty": 2, "total": "40"}])
r, x = add_invoice("DE2", [(b, "SPL", 2, 19), (b, "RFL", 1, 0)])
ok("a gift that is on the invoice as well", x.status_code == 200 and [t[:4] for t in lines(order())] == [(b, 1, 0, True), (b, 2, 38, False)] and order()["total"] == 38, (r, x.text[:300], order()["items"]))

# the suggested price of a color put in by hand
r = c.get(f"/api/orders/color/{a}").json()
ok("a line for the window", r["id"] == a and r["qty"] == 1 and {"price_hint", "price_hint_refill", "uvp", "uvp_refill", "line"} <= set(r), r)
ok("no color, no line", c.get("/api/orders/color/999999").status_code >= 400)

# the invoice read while recording: a gift and a refill are lines of their own
d_ = c.post("/api/invoice/read?order=draft", data=pdf("DE3", [(a, "SPL", 1, 20), (a, "RFL", 2, 17), (a, "RFL", 1, 0), (b, "RFL", 1, 0)]), headers={"Content-Type": "application/pdf"}).json()
ok("the window gets each of them", [(i["id"], i["qty"], i["total"], i["refill"], bool(i.get("free"))) for i in d_["items"]]
   in ([(a, 1, 20, False, False), (a, 3, 34, True, False), (b, 1, 0, True, False)], [(a, 1, 20, False, False), (a, 2, 34, True, False), (a, 1, 0, True, True), (b, 1, 0, True, True)]), d_)

# with a spool and as a refill: what has arrived, and how many refills are still to come
with db.session(write=True) as conn:
    empty(conn)
note()
post([{"id": d, "qty": 1, "total": "20", "added": True}, {"id": d, "qty": 3, "total": "45", "refill": True, "added": True}])
oid = order()["id"]
way = lambda: [(x["qty"], x.get("refills")) for x in shoplist.noted(conn, settings.load()) if x["id"] == d]
with db.session() as conn:
    ok("three of four are refills", way() == [(4, 3)], way())
first = store(d, oid)
with db.session() as conn:
    now = settings.load()
    here = [(x["qty"], x["refill"]) for x in shoplist.arrived(conn, now, shoplist.noted(conn, now)) if x["id"] == d]
    ok("the one with a spool is here, the refills are not", first[0] is False and here == [(1, False)] and way() == [(3, 3)], (first, here, way()))

# recorded only after the spool was put away: the day of the order corrected
with db.session(write=True) as conn:
    empty(conn)
note()
store(e, "")
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET created_at = datetime('now', 'localtime', '-2 days'), received_at = date('now', 'localtime', '-2 days'), price = NULL, not_ordered = 0, order_id = NULL")
    day = conn.execute("SELECT date('now', 'localtime', '-5 days')").fetchone()[0]
post([{"id": e, "qty": 1, "total": "18", "added": True}], shipping="2")
oid = order()["id"]
ok("at first it is on its way", on() == [(e, 1)], on())
r = c.patch(f"/api/orders/{oid}", json={"date": day})
with db.session() as conn:
    sp = dict(conn.execute("SELECT price, order_id FROM spools").fetchone())
ok("its spool is here already", r.status_code == 200 and not on() and sp == {"price": 20, "order_id": oid}, (r.text[:200], on(), sp))

# an invoice named a color before the catalog knew it
with db.session(write=True) as conn:
    empty(conn)
    p_ = conn.execute("SELECT l.name || ' ' || p.name_en FROM products p JOIN lines l ON l.id = p.line_id WHERE p.id = ?", (e,)).fetchone()[0]
note(a)
post([{"id": a, "qty": 1, "total": "20"}])
oid = order()["id"]
o = order()
o["items"].append({"id": "u1", "name": p_, "qty": 1, "total": 22.0, "price": 22.0, "refill": False})
settings.save({"orders": [o]})
r = c.patch(f"/api/orders/{oid}", json={"items": [{"id": a, "qty": 1, "total": "20"}, {"id": e, "qty": 1, "total": "22"}]})
ok("the color stands for that line, it is not paid twice", r.status_code == 200 and [i["id"] for i in order()["items"]] == [a, e] and order()["total"] == 42, (r.text[:200], order()))

# ---- the day of the order, and what else was ordered
from datetime import date, timedelta       # noqa: E402
with db.session(write=True) as conn:
    empty(conn)
past = (date.today() - timedelta(days=40)).isoformat()
new = lambda **k: c.post("/api/orders", json={"items": [], "shipping": "0", "credits_used": "0", "credits_earned": "0", "gift": "0", **k})
note(a)
r = new(items=[{"id": a, "qty": 1, "total": "20"}], date=past)
ok("ordered on that day", r.status_code == 200 and order()["date"] == past and on() == [(a, 1)], r.text[:200])
ok("not in the future, not nonsense", all(new(items=[{"id": b, "qty": 1, "added": True}], date=x).status_code >= 400 for x in ("2999-01-01", "abc")))
note(a)
r = new(goods=[{"name": "Hardened nozzle", "qty": 2, "total": "30"}, {"name": "", "qty": 1}], shipping="4", credits_used="100", date=past)
o = order()
ok("only a nozzle", r.status_code == 200 and (o["kind"], o["name"], o["total"], o["date"], o["items"]) == ("other", "2× Hardened nozzle", 33.0, past, []), o)
ok("its credits are taken", settings.load()["credits"] == 0, settings.load()["credits"])
ok("it can be edited", c.patch(f"/api/orders/{o['id']}", json={"credits_used": "0", "shipping": "5"}).status_code == 200 and order()["total"] == 35.0, order())
ok("nothing at all is refused", new().status_code >= 400)
note(a)
r = new(items=[{"id": a, "qty": 1, "total": "20"}], goods=[{"name": "Plate", "qty": 1, "total": "60"}], shipping="8", date=date.today().isoformat())
fil, oth = settings.load()["orders"][-2:]
ok("a spool and a plate: two orders, shipping by price", (fil["total"], oth["total"], fil["items"][0]["paid"], r.json()["order"]["total"]) == (22.0, 66.0, 22.0, 88.0), (fil, oth))
ok("the plate is on its way", oth["id"] in [x["id"] for x in orderbook.running_goods(settings.load())])
done()
