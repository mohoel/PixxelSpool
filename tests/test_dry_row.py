"""The card of a spool says when to dry it. While the drying clock stands there are no days to wait for, so it names none; only
what was due before the spool was stored dry stays due. Every reason the server gives has its words, in all languages."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

from helper import Client, begin, done, new_spool, ok

CONTS = [{"id": "c01", "name": "", "kind": "vacuum", "count": 1, "per": 4}, {"id": "c02", "name": "", "kind": "box", "desiccant": True, "count": 1, "per": 4},
         {"id": "c03", "name": "", "kind": "box", "desiccant": False, "count": 1, "per": 4}]
begin(containers=CONTS)
from filament_tool import db, drying, settings
from filament_tool.main import app

ROOT = Path(__file__).resolve().parent.parent / "filament_tool"
js = (ROOT / "static/js/details.js").read_text(encoding="utf-8")
c = Client(app)


def clock(opened: str, **k) -> dict:
    i = new_spool()
    c.request("PATCH", f"/api/spools/{i}", {"opened_at": opened})
    with db.connect() as conn:
        for f, v in k.items():
            conn.execute(f"UPDATE spools SET {f} = ? WHERE id = ?", (v, i))
        drying.tick_exposure(conn, settings.load())
    return c.get(f"/api/spools/{i}").json()["dry_clock"]


today, long_ago = date.today().isoformat(), (date.today() - timedelta(days=400)).isoformat()
for cont, why in (("c01", "vacuum"), ("c02", "desiccant")):
    d = clock(today, container=cont)
    ok(f"{why}: the clock stands, nothing due", d["rate"] == 0 and d["why"] == why and d["days"] < d["limit"], d)
    d = clock(long_ago, container=cont)
    ok(f"{why}: due before, still due", d["rate"] == 0 and d["days"] >= d["limit"], d)
d = clock(today, container="c03")
ok("without desiccant it goes on at half the speed", d["rate"] == 0.5 and d["why"] == "container", d)
d = clock(long_ago, dryer_until="2099-01-01 00:00:00")
ok("in the dryer: said so, however long it was open", d["why"] == "dryer", d)

# the card
text = re.search(r"^const dryText = .*$", js, re.M).group(0)
ok("in the dryer comes first", text.index('d.why === "dryer"') < text.index("!d.rate") < text.index("dryDue(d)"), text)
ok("standing and not due yet: no days", '!d.rate && Math.floor(d.days) < d.limit ? L("Not needed, stored dry")' in text, text)
words = dict(re.findall(r'(\w+): "([^"]+)"', re.search(r"const DRY_WHY = \{(.*?)\};", js, re.S).group(1)))
rate = re.search(r"def dry_rate.*?(?=\ndef )", Path(drying.__file__).read_text(encoding="utf-8"), re.S).group(0)
reasons = {w for w in ("dryer", "open", "vacuum", "desiccant", "sensor", "container", "humid", "dry_place") if f'"{w}"' in rate}
ok("every reason has its words", reasons - {"dryer", "open"} <= set(words), (reasons, words))
for lang in ("de", "es", "fr", "nl"):
    t = json.loads((ROOT / f"locales/{lang}.json").read_text(encoding="utf-8"))
    ok(f"{lang}: all said", all(t.get(x) for x in [*words.values(), "Dry the filament", "Being dried right now", "Not needed, stored dry"]))

# out of the vacuum bag into the AMS: nobody knows that it is sealed again afterwards; a box is only opened and closed
for cont, left in (("c01", None), ("c02", "c02")):
    i = new_spool()
    c.request("PATCH", f"/api/spools/{i}", {"opened_at": today})
    with db.connect() as conn:
        conn.execute("UPDATE spools SET container = ?, ams_slot = 'AMS 1 · Slot 1', status = 'in_use' WHERE id = ?", (cont, i))
        drying.drying(conn, settings.load())
        conn.execute("UPDATE spools SET ams_slot = NULL, status = 'stored' WHERE id = ?", (i,))
        drying.drying(conn, settings.load())
        ok(f"{cont} after the AMS", conn.execute("SELECT container FROM spools WHERE id = ?", (i,)).fetchone()[0] == left)
ok("at half the speed twice the days are left", 'n = left > 0 && d.rate ? Math.ceil(left / d.rate) : left' in js)

# ------------------------------------------------------------ the desiccant in the AMS (wish of mohoel)
from filament_tool import notices, push, watcher  # noqa: E402
w = watcher.Watcher(lambda: {}, lambda p: "", lambda: None, lambda p: {}, lambda: None, lambda: None)
watcher.MORNING = 0
put = lambda d, k="p1:0": c.request("PUT", "/api/settings", {"into": {"ams_desiccant": {k: d}}}).json().get("ams_desiccant")
bell = lambda: [x["title"] for x in notices.listing()["items"] if x["key"].startswith("desiccant:")]
ok("kept, only what makes sense", put({"weeks": 2, "at": today}) == {"p1:0": {"weeks": 2, "at": today}} and put({"weeks": 2, "at": "soon"}) == {} and put({"weeks": 2, "at": today}, "p1") == {})
put({"weeks": 2, "at": (date.today() - timedelta(days=13)).isoformat()})
w._stock()
ok("not before its time", bell() == [])
put({"weeks": 2, "at": (date.today() - timedelta(days=14)).isoformat()})
w._stock(); w._stock()
ok("then once", bell() == ["Change the desiccant: {0}"], bell())
put({"weeks": 4, "at": (date.today() - timedelta(days=40)).isoformat()}, "p1:1")
w._stock()
args = sorted((x["args"], x["link"]) for x in notices.listing()["items"] if x["key"].startswith("desiccant:"))
ok("each AMS by its name, the tap leads to it", args == [(["AMS 1"], "ams:p1:0"), (["AMS 2"], "ams:p1:1")], args)
put(None, "p1:1")
put({"weeks": 2, "at": today})
w._stock()
ok("checked: gone from the bell", bell() == [], bell())
put(None)
ok("switched off", settings.load()["ams_desiccant"] == {})
ok("no push", "care" not in push.KINDS)
done()
