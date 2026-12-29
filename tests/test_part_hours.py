"""The print hours of a part: they go along when it is taken off and mounted again, and count from the moment it is mounted."""
from datetime import datetime, timedelta

from helper import begin, done, ok

begin()
from filament_tool import db, spareparts  # noqa: E402

now = datetime.now()


def printed(ago_min: int, hours: float) -> None:
    with db.session(write=True) as conn:
        conn.execute("INSERT INTO prints (ts, printer, state, minutes, task) VALUES (?, 'A1', 'finish', ?, ?)",
                     ((now - timedelta(minutes=ago_min)).strftime("%Y-%m-%d %H:%M:%S"), hours * 60, f"t{ago_min}"))


def part() -> dict:
    with db.session() as conn:
        return spareparts.parts_view(conn)[0]


p = spareparts.save_part({"name": "Nozzle 0.4", "qty": 2, "life": 500})
printed(60 * 24 * 3, 100)
printed(1, 5)
spareparts.mount_part(p["id"], "A1", (now - timedelta(days=5)).strftime("%Y-%m-%d"))
m = part()["mounted"][0]
ok("since its day", m["hours"] == 105, m)
spareparts.unmount_part(p["id"], m["id"], back=True)
ok("back in stock with its hours", (part()["qty"], part()["used"]) == (2, [105]), part())
spareparts.mount_part(p["id"], "A1")
m = part()["mounted"][0]
ok("mounted again: goes on, what it printed is not counted twice", m["hours"] == 105, m)
spareparts.unmount_part(p["id"], m["id"], back=True)
spareparts.mount_part(p["id"], "A1", new=True)
m = part()["mounted"][0]
ok("a new one: from zero, not with the prints of this morning", m["hours"] == 0 and part()["used"] == [105], part())
spareparts.unmount_part(p["id"], m["id"], back=False)
ok("thrown away: gone", part()["mounted"] == [] and part()["qty"] == 1, part())
spareparts.mount_part(p["id"], "A1", new=True)
ok("only the used one is left: that one", part()["mounted"][0]["hours"] == 105 and part()["used"] == [], part())
spareparts.unmount_part(p["id"], part()["mounted"][0]["id"], back=True)
spareparts.save_part({"id": p["id"], "name": "Nozzle 0.4", "qty": 0})
ok("none in stock any more", part()["used"] == [])
done()
