"""An unopened spool had no weight in Home Assistant ("unknown"), so "is my black enough for 200 g?" had no answer. It is full. One
that was opened and never weighed stays unknown, and the percentage stays empty: the list "almost empty" goes by it."""
from helper import Client, begin, done, new_spool, ok

begin(setup_done=True)
from filament_tool import main
from filament_tool.api import hass

ids = {"new": new_spool(), "opened": new_spool(opened_at="2026-12-01"), "measured": new_spool(opened_at="2026-12-01", remain_pct=40),
       "in the AMS": new_spool(ams_slot="AMS 1 · Slot 1"), "half a kilo": new_spool(weight_g=500), "new, measured": new_spool(remain_pct=99)}
spools = {s["id"]: s for s in Client(main.app).get("/api/ha/state").json()["storage"]}
got = {k: (spools[i]["remain_g"], spools[i]["remain_pct"]) for k, i in ids.items()}
for name, want in (("new", (1000, None)), ("opened", (None, None)), ("measured", (400, 40)), ("in the AMS", (None, None)),
                   ("half a kilo", (500, None)), ("new, measured", (990, 99))):
    ok(name, got[name] == want, got[name])
ok("no weight known: a kilo, as in the app", hass._ha_spool({"id": 1}, "en")["remain_g"] == 1000)
done()
