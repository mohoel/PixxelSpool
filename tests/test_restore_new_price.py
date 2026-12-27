"""A removed print is brought back after the price of its spool was taken away: it costs what it costs now, not the old price."""
from helper import begin, done, new_spool, ok, prints
from filament_tool import db, stats

begin()
a = new_spool(price=20, price_own=1)
with db.session(write=True) as c:
    c.execute("UPDATE lines SET price = NULL")
    stats.record_print(c, "k1", "Tower", "finish", [{"spool_id": a, "slot": "AMS 1 · Slot 1", "grams": 100}])
    stats.record_print(c, "k2", "Vase", "finish", [{"spool_id": a, "slot": "AMS 1 · Slot 1", "grams": 50}])
ids = {p["name"]: p["id"] for p in prints()}
ok("booked at the price", [p["cost"] for p in prints()] == [2, 1], prints())
with db.session(write=True) as c:
    stats.delete_print(c, ids["Tower"])
    c.execute("UPDATE spools SET price = NULL WHERE id = ?", (a,))
    stats.price_gone(c, [a])
    stats.restore_print(c, ids["Tower"])
ok("back without a price, like the other one", [p["cost"] for p in prints()] == [None, None], prints())
with db.session(write=True) as c:
    c.execute("UPDATE lines SET price = 10")
    stats.delete_print(c, ids["Tower"])
    stats.price_gone(c, [a])
    stats.restore_print(c, ids["Tower"])
ok("... and at the price of its line", sorted(p["cost"] for p in prints()) == [.5, 1], prints())
done()
