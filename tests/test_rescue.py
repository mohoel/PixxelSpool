"""The database is damaged: PixxelSpool offers the newest backup that is whole, also when it could not begin with it. Nothing
is restored without a yes."""
import asyncio
import re


from helper import Client, begin, done, new_spool, ok
from filament_tool import auth, daily_backup, db, live, main, rescue

begin(update_check=False)
for _ in range(5):
    new_spool()
good = "backups/" + daily_backup.run(30)
with db.session() as c:
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
whole = db.DB_PATH.read_bytes()
torn = db.DATA_DIR / "backups" / "inventory-2099-01-01-120000-before-delete.db"      # newer, but made from the damaged file
torn.write_bytes(whole[:4096] + b"\xff" * (len(whole) - 4096))
web, said, begun = Client(main.app), [], []
live.broadcast, was = said.append, live.broadcast


def spools() -> int:
    with db.session() as c:
        return c.execute("SELECT COUNT(*) FROM spools").fetchone()[0]


ok("nothing wrong", rescue.look() is False and web.get("/api/rescue").json() == {"damaged": False, "stopped": False, "backup": None})
db.DB_PATH.write_bytes(whole[:8192] + b"\xff" * (len(whole) - 8192))
ok("found while it runs, the pages are told once", rescue.look() and rescue.look() and [x["type"] for x in said] == ["damaged"], said)
d = web.get("/api/rescue").json()
ok("the newest whole one is offered, not the damaged one after it", d["damaged"] and not d["stopped"] and d["backup"]["name"] == good, d)
r = web.request("POST", "/api/backups/restore", {"name": good})
ok("restored", r.status_code == 200 and spools() == 5 and web.get("/api/rescue").json()["damaged"] is False, r.text[:200])

# ------------------------------------------------------------ it could not even begin
real = main.begin
for what, blob in (("unreadable", b"\xff" * 4096 + whole[4096:]), ("0 bytes", b"")):
    begun.clear()

    def first():
        begun.append(1)
        db.init()
    main.begin = first
    db.DB_PATH.write_bytes(blob)
    asyncio.run(main.startup())
    ok(f"{what}: it waits", rescue.stopped and db.DB_PATH.read_bytes() == blob)
    page = web.get("/")
    ok(f"{what}: only the page that offers the backup", page.status_code == 200 and good.rsplit("/", 1)[-1] in page.text and not re.search(r"__[A-Z]+__", page.text), re.findall(r"__[A-Z]+__", page.text))
    r = web.get("/api/overview")
    ok(f"{what}: everything else says why", r.status_code == 503 and r.json()["stopped"] is True, r.text[:200])
    auth.set_password("secret123")
    ok(f"{what}: not without the password", web.request("POST", "/api/backups/restore", {"name": good}).status_code == 401 and rescue.stopped)
    auth.disable()
    begun.clear()
    r = web.request("POST", "/api/backups/restore", {"name": good})
    ok(f"{what}: restored, and it goes on where it stopped", r.status_code == 200 and begun == [1] and not rescue.stopped and spools() == 5 and "rescue" not in web.get("/").text[:300], r.text[:200])
main.begin = real
db.DB_PATH.write_bytes(b"\xff" * 4096)
for f in (db.DATA_DIR / "backups").glob("*.db"):
    f.unlink()
rescue._sound.clear()
rescue.stop("test")
ok("no whole backup: a file can be chosen", web.get("/api/rescue").json()["backup"] is None and '"backup": null' in web.get("/").text)
r = web.request("GET", "/api/backups")
ok("(the list is not among what still answers)", r.status_code == 503)
db.DB_PATH.write_bytes(b"")
rescue.stopped = False
ok("a new storage may begin with an empty file", rescue.emptied() is False)
done()
