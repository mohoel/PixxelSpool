"""A spool put into an H2C a moment ago: the printer names its slot at the nozzle while it measures how much is left on it (seen
on 29 Dec: tag read after 11 s, slot named for 20 s more). "Unload first" was wrong there. Once filament is loaded or a print
runs, the slot counts as loaded."""
from helper import done, ok
from filament_tool import bambu

SLOT = 0      # AMS 1, slot 1: "snow" 0


def says(exist, snow=0xFFFF, status=0, state="IDLE", **ams):
    ext = [{"id": 0, "snow": snow, "star": snow, "temp": 0}, {"id": 1, "snow": 0xFFFF, "star": 0xFFFF, "temp": 0}]
    tray = lambda n: {"id": str(n), "tray_type": "PLA", "tray_uuid": "A" * 31 + str(n), "tray_color": "F5547CFF", "remain": -1}
    return {"gcode_state": state, "ams_status": status, "device": {"extruder": {"info": ext, "state": 2}},
            "ams": {"ams_exist_bits": "1", "tray_exist_bits": exist, "tray_now": "255", "ams": [{"id": "0", "tray": [tray(n) for n in range(4)]}], **ams}}


def run(*steps):
    """[(seconds, report)]: what each says about slot 1 -> [loaded]"""
    had, new, out = None, {}, []
    for at, p in steps:
        new = bambu.just_in(p, had, new, at)
        p["ams"]["new_slots"], had = sorted(new), p["ams"]["tray_exist_bits"]
        t = next(x for x in bambu.ha_trays({"print": p}, "Bambu Lab H2C") if x["entity"] == f"bambu:{SLOT}")
        ok("nozzle, active and loaded agree", (t["noz"] is not None) == t["loaded"] == t["active"], (t["noz"], t["loaded"], t["active"]))
        out.append(t["loaded"])
    return out


got = run((0, says("4")), (3, says("5", tray_reading_bits="1")), (14, says("5", 0)), (30, says("5", 0)), (36, says("5")))
ok("put in, read, measured: never loaded", got == [False] * 5, got)
got = run((0, says("4")), (3, says("5", 0)), (20, says("5", 0, status=0x105)), (40, says("5", 0)))
ok("then loaded without a print: loaded, also afterwards", got == [False, False, True, True], got)
got = run((0, says("4")), (3, says("5")), (20, says("5", 0, state="RUNNING")), (40, says("5", 0)))
ok("then a print with it: loaded", got == [False, False, True, True], got)
got = run((0, says("5", 0)), (5, says("5", 0)))
ok("there since before PixxelSpool started: loaded", got == [True, True], got)
got = run((0, says("4")), (3, says("5", 0)), (3 + bambu.NEW_FOR, says("5", 0)))
ok("the printer still names it after that time: it is believed", got == [False, False, True], got)
got = run((0, says("5", 0)), (5, says("4")), (9, says("5", 0)))
ok("swapped: the new one is not loaded", got == [True, False, False], got)
got = run((0, says("4")), (3, says("5", 0)), (-9999, says("5", 0)))
ok("the clock was set back meanwhile: the printer is believed", got == [False, False, True], got)
done()
