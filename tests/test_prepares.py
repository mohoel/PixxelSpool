"""The printer says "running" while it still measures its bed or heats: the card, Home Assistant and the 3D view said "Printing" for
minutes. Until the first layer it prepares, and nothing else changes: the print has begun."""
import time

from helper import Client, done, ok
from plans import fresh, machine
from filament_tool import bambu, main

base = {"gcode_state": "RUNNING", "subtask_name": "Vase", "gcode_file": "Vase.gcode", "task_id": "7", "mc_percent": 67, "mc_remaining_time": 9,
        "layer_num": 0, "total_layer_num": 120, "stg_cur": 1}
is_ = lambda **k: bambu.prepares({**base, **k})
ok("it measures its bed", is_() and is_(stg_cur="14") and is_(layer_num=None))
ok("no step named", not is_(stg_cur=0) and not is_(stg_cur=255) and not is_(stg_cur=-1) and not is_(stg_cur=None))
ok("a step later in the print, such as a new filament", not is_(layer_num=1, stg_cur=4))
ok("a file that does not count its layers", not is_(total_layer_num=0, stg_cur=4) and not is_(total_layer_num=None, stg_cur=4))
ok("paused, finished, ready", not any(is_(gcode_state=s) for s in ("PAUSE", "FINISH", "IDLE", "PREPARE", "")))
ok("a calibration is one", not is_(gcode_file="/usr/etc/print/auto_cali_for_user.gcode"))
jb = bambu.job({"print": base})
ok("the print has begun all the same", jb["state"] == "running" and jb["prepares"] and jb["progress"] == 67 and jb["remaining_min"] == 9, jb)
view = lambda **k: bambu.printer_view({"print": {**base, **k}})
ok("in words", view()["state_text"] == "Preparing" and view()["state"] == "running" and view(layer_num=1)["state_text"] == "Printing", view()["state_text"])

now = time.time()
ok("just begun, no step named yet, the layer of the print before: it prepares", is_(stg_cur=-1, begun_at=now - 5) and is_(stg_cur=0, layer_num=252, total_layer_num=None, begun_at=now - 5))
ok("half a minute later that alone says nothing", not is_(stg_cur=0, begun_at=now - 31) and not is_(layer_num=1, stg_cur=0, begun_at=now - 31))
ok("a laser job or a calibration that has just begun is none", not is_(gcode_file="/usr/etc/print/auto_cali_for_user.gcode", begun_at=now) and not is_(gcode_file="/Metadata2D/plate_1.gcode", begun_at=now))
fresh()
t = machine()
t.state["detail"] = "connected"
told = lambda: next(p for p in Client(main.app).get("/api/ha/state").json()["printers"] if p["id"] == "p2")
t.raw["print"].update(base)
ok("Home Assistant: the same, with the time left", (told()["state"], told()["remaining_min"]) == ("prepare", 9), told())
t.raw["print"].update(layer_num=1, stg_cur=0)
ok("from the first layer on it prints", told()["state"] == "running", told()["state"])

# as the thread hears it: idle, "running" without a step, a step, the first layer
t.raw["print"].update(gcode_state="FINISH", stg_cur=-1, layer_num=252); t._changed()
seen = []
for k in ({"gcode_state": "RUNNING"}, {"stg_cur": 2, "layer_num": 0}, {"stg_cur": 0, "layer_num": 1}):
    if k.get("layer_num") == 1:
        t.raw["print"]["begun_at"] -= 60
    t.raw["print"].update(k); t._changed(); seen.append(told()["state"])
ok("never prints first and prepares then", seen == ["prepare", "prepare", "running"], seen)
t.raw["print"].update(begun_at=time.time() + 86400, layer_num=5)
ok("the clock was set back since: it prints", not bambu.prepares(t.raw["print"]))
t.raw["print"].update(gcode_state="FINISH"); t._changed()
ok("over: nothing of it stays", "begun_at" not in t.raw["print"])
done()
