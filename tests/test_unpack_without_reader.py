"""A delivery unpacked without a reader: ticked off per color, all at once, undone; a later scan links the tag. Several added by hand."""
from helper import Client, begin, done, ok
from filament_tool import db, main, scanning, settings

begin(lang="en")
c = Client(main.app)


def q(sql, *a):
    with db.session(write=True) as conn:
        return [tuple(x) for x in conn.execute(sql, a).fetchall()]


def way():
    return {(n["id"], n.get("order")): n["qty"] for n in c.get("/api/insights").json()["shopping"]["noted"] if n["state"] == "ordered"}


a, b = [r[0] for r in q("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' ORDER BY p.id LIMIT 2")]
settings.save({"orders": [], "shop_list": [{"id": a, "qty": 3, "since": "2026-01-01 10:00:00"}, {"id": b, "qty": 1, "since": "2026-01-01 10:00:00"}]})
c.post("/api/orders", json={"items": [{"id": a, "qty": 3, "total": "45"}, {"id": b, "qty": 1, "total": "20"}], "shipping": "0", "date": "2026-12-20"})
oid = settings.load()["orders"][-1]["id"]
ok("four on the way", way() == {(a, oid): 3, (b, oid): 1}, way())
r = c.post(f"/api/orders/{oid}/unpack", json={"items": [{"id": a}]}).json()
ok("one is here, with price and order", [(s["product_id"], s["price"], s["order_id"], s["tray_uid"]) for s in r["spools"]] == [(a, 15.0, oid, None)] and way()[(a, oid)] == 2, r)
u = c.post(f"/api/orders/{oid}/unpack", json={"undo": [r["spools"][0]["id"]]}).json()
ok("a mistake: on its way again, nothing in the bin", u == {"undone": 1} and way()[(a, oid)] == 3 and c.get("/api/trash/spools").json() == [], (u, way()))
r = c.post(f"/api/orders/{oid}/unpack", json={"items": [{"id": a, "qty": 9}, {"id": b, "qty": 1}]}).json()
ok("all at once, never more than ordered", sorted(s["product_id"] for s in r["spools"]) == [a, a, a, b] and way() == {}, (way(), r))
ok("ticked off twice: nothing", c.post(f"/api/orders/{oid}/unpack", json={"items": [{"id": a}]}).json()["spools"] == [])
u = c.post(f"/api/orders/{oid}/unpack", json={"undo": [s["id"] for s in r["spools"]]}).json()
ok("undone after the order was complete", u == {"undone": 4} and way() == {(a, oid): 3, (b, oid): 1}, (u, way()))
r = c.post(f"/api/orders/{oid}/unpack", json={"items": [{"id": b}]}).json()
tag = {"tray_uid": "AB" * 16, "uid": "01020304", "variant_id": "V-1", "material_id": "GFA00", "filament_type": "PLA", "color_rgba": "FF0000FF"}
with db.session(write=True) as conn:
    scanning.map_variant(conn, "V-1", b)
    s = scanning.handle_scan(conn, tag, ask_order=True)
ok("scanned later: the same spool", s["kind"] == "linked" and s["spool"]["id"] == r["spools"][0]["id"], s["kind"])
ok("with a tag it is not undone", c.post(f"/api/orders/{oid}/unpack", json={"undo": [r["spools"][0]["id"]]}).json() == {"undone": 0})
n = q("SELECT COUNT(*) FROM spools")[0][0]
r = c.post("/api/spools/manual", json={"product_id": a, "count": 5, "from_order": True, "order": oid}).json()
ok("five by hand, three of them from the order", len(r["all"]) == 5 and q("SELECT COUNT(*), SUM(order_id = ?), SUM(not_ordered) FROM spools WHERE product_id = ?", oid, a) == [(5, 3, 2)] and way() == {}, r)
ok("one without a number", len(c.post("/api/spools/manual", json={"product_id": b, "from_order": False}).json()["all"]) == 1 and q("SELECT COUNT(*) FROM spools")[0][0] == n + 6)
done()
