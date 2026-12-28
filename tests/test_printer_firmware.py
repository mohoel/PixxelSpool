"""Newer firmware for a printer: from the printer itself, else from the list in the repository."""
import json, os, time
from helper import begin, done, ok
from filament_tool import bambu, db, firmware as F, notices, settings, updater
from filament_tool.watcher import Watcher

state = lambda v, u=None: {"info": {"module": [{"name": "mc", "sw_ver": "00.00.01.00"}, {"name": "ota", "sw_ver": v}]},
                           "print": {"upgrade_state": u} if u is not None else {}}
begin()
F._list = F._clean({"asof": "2026-01-01", "versions": {**dict.fromkeys(bambu.MODELS.values(), "01.03.00.00")}})
SHIPPED = F._clean(json.loads(F.FILE.read_text(encoding="utf-8")))
ok("list has every model", set(SHIPPED["versions"]) == set(bambu.MODELS.values()),
   set(bambu.MODELS.values()) ^ set(SHIPPED["versions"]))
ok("unknown before the answer", F.check({}, "H2C") is None and F.check({"info": {"module": []}}, "H2C") is None
   and F.check({"info": {"module": "x"}}, "H2C") is None)
ok("older", F.check(state("01.02.00.00"), "H2C")["new"] == "01.03.00.00")
ok("same", F.check(state("01.03.00.00"), "H2C")["new"] == "")
ok("newer than the list", F.check(state("01.10.00.00"), "H2C")["new"] == "")
ok("list says so itself", F.check(state("01.02.00.00"), "H2C")["asof"] == "2026-01-01")
ok("printer itself", F.check(state("01.03.00.00", {"new_ver_list": [{"name": "ota", "new_ver": "01.04.00.00"}]}),
                             "H2C") == {"now": "01.03.00.00", "new": "01.04.00.00", "asof": ""})
ok("older field", F.check(state("01.03.00.00", {"ota_new_version_number": "01.05.00.00", "new_ver_list": None}),
                          "H2C")["new"] == "01.05.00.00")
ok("nonsense", F.check(state("01.03.00.00", {"new_ver_list": ["x", {"name": "ota", "new_ver": 7}]}), "H2C")["new"] == ""
   and F.check(state("abc"), "H2C") is None)
ok("unknown model", F.check(state("01.00.00.00"), "")["new"] == "")
ok("a bad list", F._clean({"asof": "x", "versions": {}}) == {} and F._clean([]) == {}
   and F._clean({"asof": "2027-01-01", "versions": {"H2C": "<b>", "Foo": "01.01.01.01",
                                                    "A1": "01.10.00.00"}})["versions"] == {"A1": "01.10.00.00"})

# reading the list
os.environ.pop("FILAMENT_MOCK", None)
asked = []


def get(url, limit=0):
    asked.append(url)
    return json.dumps(LIST).encode()


updater._get = get
LIST = {"asof": "2027-01-05", "versions": {"H2C": "01.04.00.00"}}
F.refresh()
ok("list from the repository", F.check(state("01.03.00.00"), "H2C")["new"] == "01.04.00.00"
   and asked[0].endswith("/main/filament_tool/firmware.json"))
F.refresh()
ok("once a day", len(asked) == 1)
F._next = 0
LIST = {"asof": "2026-01-05", "versions": {}}
F.refresh()
ok("an older list does not count", F.newest()["asof"] == "2027-01-05")
F._next = 0
updater._get = lambda *a, **k: (_ for _ in ()).throw(ValueError("no net"))
F.refresh()
ok("no internet", F.newest()["asof"] == "2027-01-05")
settings.save({"update_check": False})
ok("switched off", F.check(state("01.03.00.00"), "H2C")["new"] == "")
settings.save({"update_check": True})


class Printer:
    def __init__(s, v):
        s.v = v
    def snapshot(s):
        return state(s.v)


bambu.get = lambda pid: {"serial": "31B0"}
bambu.name_of = lambda pid: "P-" + pid
w = Watcher.__new__(Watcher)
w.get_printers = lambda: {"a": Printer("01.03.00.00"), "b": Printer("01.02.00.00"), "c": Printer("01.04.00.00")}
ok("one entry for both", w._firmware() is True and w._firmware() is False)
with db.session() as c:
    r = [dict(x) for x in c.execute("SELECT * FROM notices WHERE key LIKE 'fw:%'")]
ok("text", len(r) == 1 and json.loads(r[0]["args"]) == ["P-a, P-b", "01.04.00.00", "01.02.00.00, 01.03.00.00"]
   and r[0]["level"] == "info", r)

# while it installs one
for u, pct in (({"dis_state": 2, "status": "FLASHING", "progress": "42"}, 42), ({"dis_state": 2}, None), ({"dis_state": 2, "progress": "0"}, None),
               ({"status": "DOWNLOADING", "progress": "7"}, 7), ({"dis_state": 2, "progress": "abc"}, None)):
    ok(f"installs: {u}", bambu.updating({"print": {"upgrade_state": u}}) == {"pct": pct}, bambu.updating({"print": {"upgrade_state": u}}))
for u in (None, "x", [], {}, {"dis_state": 0, "status": "IDLE"}, {"dis_state": 1, "status": "IDLE"}, {"dis_state": 3, "status": "UPGRADE_SUCCESS", "progress": "100"},
          {"dis_state": 0, "status": "FLASHING"}, {"status": "UPGRADE_FAIL"}, {"dis_state": "x"}):
    ok(f"does not: {u}", bambu.updating({"print": {"upgrade_state": u}}) is None)


class Live:
    pid, fresh = "a", True

    def __init__(s):
        s.state, s.v, s.u = {"status": "connected"}, "01.02.00.00", {"dis_state": 0}

    def snapshot(s):
        return {**state(s.v), "print": {"gcode_state": "IDLE", "upgrade_state": s.u}}


t = Live()
ok("free: a print may start", bambu.startable(t) and F.run("a", t) is None)
t.u = {"dis_state": 2, "progress": "12"}
ok("while it installs nothing starts", not bambu.startable(t) and bambu.not_startable(t) == bambu.UPDATING and F.run("a", t) == {"pct": 12})
t.state = {"status": "error", "offline": True}
ok("gone: it restarts", F.run("a", t) == {"restart": True} and not F.landed("a", t))
t.state, t.u = {"status": "connected"}, {"dis_state": 0}
ok("back, its version is not known yet", F.run("a", t) is None and not F.landed("a", t))
t.v = "01.03.00.00"
w.get_printers = lambda: {"a": t}
ok("the new version is there: said once", w._landed("a", t) and not w._landed("a", t))
with db.session() as c:
    r = [dict(x) for x in c.execute("SELECT * FROM notices WHERE key LIKE 'fwin:%'")]
notices.add("update", "fw:01.03.00.00:a", "Newer firmware for {0}: {1} (installed: {2})", ["P-a", "01.03.00.00", "01.02.00.00"])
notices.add("update", "fw:01.09.00.00:a+b", "Newer firmware for {0}: {1} (installed: {2})", ["P-a, P-b", "01.09.00.00", "01.02.00.00"])
F._runs["a"] = {"from": "01.02.00.00", "at": time.monotonic()}
w._landed("a", t)
with db.session() as c:
    left = {x["key"] for x in c.execute("SELECT key FROM notices WHERE key LIKE 'fw:%' AND hidden = 0")}
    ok("what said that there is a newer one is gone, not the one about others as well", "fw:01.03.00.00:a" not in left and "fw:01.09.00.00:a+b" in left, left)
ok("... with its name, a tap opens this printer", len(r) == 1 and json.loads(r[0]["args"]) == ["P-a", "01.03.00.00"] and r[0]["link"] == "prn:a", r)
t.state = {"status": "error"}
ok("not reachable later: that is no update", F.run("a", t) is None)
t.state, t.u = {"status": "connected"}, {"dis_state": 2}
F.run("a", t)
F._runs["a"]["at"] -= F.AWAY + 1
t.state = {"status": "error"}
ok("gone for too long: not reachable", F.run("a", t) is None)
t.state, t.u, t.v = {"status": "connected"}, {"dis_state": 0}, "01.02.00.00"
F._runs["a"]["from"] = "01.02.00.00"
early, t.v = F.landed("a", t), "01.03.00.00"
ok("back only after that, its version a moment later: still said", not early and F.landed("a", t) == "01.03.00.00")
F._runs.clear()
t.state, t.u, t.v = {"status": "connected"}, {"dis_state": 2, "progress": "50"}, "01.03.00.00"
ok("nobody has the page open: the watcher sees it itself", not w._landed("a", t) and "a" in F._runs)
t.v, t.u = "01.04.00.00", {"dis_state": 0}
ok("... and says so", w._landed("a", t))
t.u = {"dis_state": 2}
F.run("a", t)
t.u = {"dis_state": 3}
F.run("a", t)
F._runs["a"]["back"] -= F.BACK + 1
F.run("a", t)
t.state = {"status": "error"}
ok("it did not install it and was switched off later: not a restart", F.run("a", t) is None)
t.state = {"status": "off"}
ok("switched off in PixxelSpool", F.run("a", t) is None and "a" not in F._runs)

done()
