"""What a print costs others: the chosen amount stays with the print, one said before printing counts for the prints of that file
and plate, a broken amount is refused, and nothing of it changes the costs."""
from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool import archive, db, prices, settings, stats  # noqa: E402
from filament_tool.main import app  # noqa: E402

web = Client(app)
SHA = "ab" * 32
s = new_spool(price=20)
with db.session(write=True) as c:
    for i, plate in enumerate((1, 1, 2)):
        stats.record_print(c, f"t{i}", f"P{i}", "finish", [{"slot": "x", "spool_id": s, "grams": 100}], 100, "A", minutes=90 if i else None)
        c.execute("UPDATE prints SET archive = ?, plate = ? WHERE task = ?", (SHA, plate, f"t{i}"))
    ids = [r[0] for r in c.execute("SELECT id FROM prints ORDER BY id")]
archive.path = lambda sha: None
archive.meta = lambda sha: {"plates": [{"plate": 1, "minutes": 75}, {"plate": 2, "minutes": 5}]} if sha == SHA else None
archive.rename = lambda *a: "x"
from filament_tool.api import printfiles  # noqa: E402
printfiles._archived = lambda sha: {}


def look(n: int) -> dict:
    return next(p for p in web.get("/api/prints/list").json()["prints"] if p["id"] == ids[n])


ok("no amount yet, the suggestion is worked out by the page", [look(i)["price"] for i in range(3)] == [None] * 3)
ok("the time: as recorded, else as the file says", (look(0)["minutes"], look(1)["minutes"]) == (75, 90), (look(0)["minutes"], look(1)["minutes"]))
cost = look(0)["cost"]
r = web.request("PATCH", f"/api/archive/{SHA}", {"price": 8.5, "plate": 1})
ok("said before printing: for the prints of this plate", r.status_code == 200 and [look(i)["price"] for i in range(3)] == [8.5, 8.5, None], r.text)
web.request("PATCH", f"/api/prints/{ids[0]}", {"price": 5})
ok("a price of its own wins", [look(i)["price"] for i in range(2)] == [5, 8.5])
web.request("PATCH", f"/api/prints/{ids[0]}", {"price": 0})
ok("a gift: 0 is an amount", look(0)["price"] == 0)
web.request("PATCH", f"/api/prints/{ids[0]}", {"price": None})
ok("back to that of the file", look(0)["price"] == 8.5)
ok("the window knows that the file has one: its suggestion is kept as an amount then", look(0)["file_price"] == 8.5)
web.request("PATCH", f"/api/archive/{SHA}", {"price": None, "plate": 1})
ok("back to the suggestion", look(0)["price"] is None)
for bad in (-1, "x", "nan", "inf", 1e9, [1], {}):
    ok(f"refused: {bad!r}", web.request("PATCH", f"/api/prints/{ids[0]}", {"price": bad}).status_code == 409 and
       web.request("PATCH", f"/api/archive/{SHA}", {"price": bad, "plate": 1}).status_code == 409 and look(0)["price"] is None)
ok("a print that is not there", web.request("PATCH", "/api/prints/99999", {"price": 5}).status_code == 409)
ok("the costs stay", look(0)["cost"] == cost)
ok("per print hour: not used yet", settings.load()["price_hour"] is None)
web.put("/api/settings", json={"price_hour": 1.248077})
ok("kept exactly", settings.load()["price_hour"] == 1.248077, settings.load()["price_hour"])
ok("no number", web.put("/api/settings", json={"price_hour": "a"}).status_code == 409 and settings.load()["price_hour"] == 1.248077)
web.put("/api/settings", json={"price_hour": None})
ok("taken out again", settings.load()["price_hour"] is None)
ok("removed and undone: the amount comes back", web.request("PATCH", f"/api/prints/{ids[1]}", {"price": 7}).status_code == 200 and web.request("DELETE", f"/api/prints/{ids[1]}").status_code == 200)
with db.session(write=True) as c:
    stats.restore_print(c, ids[1])
ok("... also from the trash", look(1)["price"] == 7, look(1))
with db.session() as c:
    ok("the CSV says nothing of it", prices.of_files(c) == {})
done()
