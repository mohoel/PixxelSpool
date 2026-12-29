"""Right after a plug was switched, Home Assistant still says its old state for a moment. The button jumped back, and the next tap
switched the wrong way. And the i signs are drawn, at one height everywhere; an AMS lite has no desiccant."""
import re
import time
from helper import ROOT, begin, done, ok
from filament_tool import db, homeassistant, settings

begin()
db.init()
settings.save({"ha_on": True, "plugs": {"p1": "switch.a", "p2": "switch.b"}})
clock = [1000.0]
homeassistant.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0]), "time": staticmethod(time.time)})
ha = homeassistant.HAThread(lambda m: None)
is_ = {"switch.a": "on", "switch.b": "on"}


def look():
    by = {e: {"entity_id": e, "state": s, "attributes": {}} for e, s in is_.items()}
    ha._settle(by)
    ha.state["plugs"] = ha._awaited(homeassistant.plugs(by, settings.load()["plugs"]))
    return tuple(ha.state["plugs"][p]["state"] for p in ("p1", "p2"))


ok("both on", look() == ("on", "on"))
ha.switched("switch.a", False)
ok("off at once", ha.state["plugs"]["p1"]["state"] == "off" and ha._wake.is_set(), ha.state["plugs"])
ok("Home Assistant still says on: it stays off, the other plug is as reported", look() == ("off", "on"), look())
clock[0] += 3
is_["switch.a"] = "off"
ok("Home Assistant has it: nothing is waited for any more", look() == ("off", "on") and not ha._switched, ha._switched)
is_["switch.a"] = "on"
ok("switched elsewhere afterwards: shown", look() == ("on", "on"))
ha.switched("switch.a", False)
ha.switched("switch.a", True)
is_["switch.a"] = "off"
ok("off and on again right away: the last one counts", look()[0] == "on")
clock[0] += homeassistant.SWITCH_S + 1
ok("it did not do it: what it really is", look()[0] == "off" and not ha._switched, ha._switched)
ha.switched("switch.a", True)
is_["switch.a"] = "unavailable"
ok("not reachable is said at once", look()[0] == "unavailable")

told = []
ha.on_power = lambda pid, on: told.append((pid, on))
settings.save({"plugs": {"p1": "switch.a", "p2": "switch.b"}})
plug = lambda **k: {p: {"entity": f"switch.{p}", "state": s} for p, s in k.items()}
for was, is_now, want, name in ((plug(a="on", b="on"), plug(a="off", b="on"), [("a", False)], "switched off in Home Assistant: the printer is told"),
                                (plug(a="off"), plug(a="on"), [("a", True)], "switched on there: too"),
                                (plug(a="unavailable"), plug(a="on"), [], "it answers again: that is not switching"), ({}, plug(a="off"), [], "the first look: neither"),
                                ({"a": {"entity": "switch.x", "state": "on"}}, plug(a="off"), [], "another plug was chosen: neither")):
    told.clear()
    ha.state["plugs"] = is_now
    ha._power(was)
    ok(name, told == want, told)

card = (ROOT / "filament_tool" / "static" / "js" / "printercard.js").read_text(encoding="utf-8")
ok("no button while it prints or installs its firmware", "const pg = p.connected && PACTIVE.includes(p.state) || fwRuns(p) ? null : p.plug" in card)

static = ROOT / "filament_tool" / "static"
files = {f.name: f.read_text(encoding="utf-8") for f in [static / "index.html", *static.glob("js/*.js")]}
code = {n: re.sub(r"(?m)//.*$|/\*.*?\*/", "", s) for n, s in files.items()}
ok("no i sign as a character: each browser sets it at another height", not [n for n, s in code.items() if "ⓘ" in s], [n for n, s in code.items() if "ⓘ" in s])
css = "\n".join(f.read_text(encoding="utf-8") for f in static.glob("css/*.css"))
own = [r for r in re.findall(r"[^{}]*\.ihelp\s*\{[^}]*\}", css) if "vertical-align" in r]
ok("one place sets its height", len(own) == 1, own)
ok("an AMS lite and the holder have no key for a desiccant, and no key finds nothing",
   't.kind !== "lite" ?' in files["ams.js"] and "const beadTray = (key) => key ?" in files["ams.js"])
done()
