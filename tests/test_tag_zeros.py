"""Bambu Lab writes the same color code on its tags with and without a leading zero ("A01-W2", "A01-W02"): both are the color of the
catalog, for a scan, a list of several spools, a stock check and an invoice."""
from helper import Client, begin, done, ok

begin()
from filament_tool import billing, db, logic
from filament_tool.api import audit
from filament_tool.main import app

c = Client(app)
of = lambda v: db.connect().execute("SELECT id FROM products WHERE variant_id = ?", (v,)).fetchone()["id"]
IVORY = of("A01-W2")
n = [0]


def tag(v, rgba="FFFFFFFF"):
    n[0] += 1
    return {"uid": f"AABB{n[0]:04X}", "tray_uid": f"{n[0]:032X}", "variant_id": v, "material_id": "GFA01", "detailed_type": "PLA Matte", "color_rgba": rgba}


scan = lambda t: c.post("/api/simulate", json=t).json()
r = scan(tag("A01-W02"))
ok("with a zero: the color of the catalog", r["kind"] == "new" and r["product"]["id"] == IVORY, r.get("kind"))
ok("without one as before", scan(tag("A01-W2"))["product"]["id"] == IVORY)
ok("nothing is assigned by that", not db.connect().execute("SELECT 1 FROM tag_map").fetchone())
ok("another number stays another color", scan(tag("A01-W03"))["product"]["id"] == of("A01-W3"))
ok("a code nobody knows is still asked about", scan(tag("A01-W77"))["kind"] == "unmapped" and scan(tag("XYZ"))["kind"] == "unmapped")

with db.session() as conn:
    f = lambda v, rgba=None: logic.product_of_variant(conn, v, rgba)
    ok("A06-D00 is on two colors: the color on the tag says which", (f("A06-D00", "5F6367FF"), f("A06-D00", "C8C8C8FF")) == (of("A06-D0"), of("A06-D1")))
    ok("... a color that fits none: the number counts", f("A06-D00", "123456FF") == of("A06-D0") and f("A06-D00") == of("A06-D0"))
    ok("written exactly as in the catalog: its color does not matter", f("A06-D0", "C8C8C8FF") == of("A06-D0"))
    ok("no code", f("") is None and f(None) is None)
    ok("every code of the catalog is found with a zero more", all(f(v[:5] + "0" + v[5:]) == i for i, v in conn.execute("SELECT id, variant_id FROM products WHERE variant_id IS NOT NULL").fetchall()))
    ok("invoice", billing._inv_product(conn, {"variant": "A01-W02"})["id"] == IVORY)

c.post("/api/map", json={"tag": tag("A01-W02"), "product_id": of("A01-W3")})
ok("assigned by hand comes first", scan(tag("A01-W02"))["product"]["id"] == of("A01-W3"))
c.post("/api/map", json={"tag": tag("Z09-X1"), "product_id": IVORY})
ok("... and counts for both ways to write it", scan(tag("Z09-X01"))["product"]["id"] == IVORY)
with db.session(write=True) as conn:
    conn.execute("DELETE FROM tag_map")
    seed = conn.execute("INSERT INTO spools (product_id, status, slot_id) VALUES (?, 'stored', (SELECT id FROM slots LIMIT 1))", (IVORY,)).lastrowid
    ok("stock check: the spool without a tag on this slot", [x["id"] for x in audit._audit_seeds(conn, tag("A01-W02"))] == [seed])

c.post("/api/batch/start")
for v in ("A01-W2", "A01-W02"):
    c.post("/api/simulate", json=tag(v))
kinds = [x["kind"] for x in c.get("/api/batch").json()["items"]]
ok("several at once: the second one is not the same unscanned spool again", kinds == ["linked", "new"], kinds)
done()
