"""Taking a spool off the external holder in the printer card: no sensor there notices it. It is back in the storage, the
printer is told that nothing hangs there any more (not while it prints), and another one can take its place."""
from helper import Client, begin, done, mock_printer, new_spool, ok, tray

begin()
from filament_tool import bambu
from filament_tool.api import ams, control
from filament_tool.main import app

c = Client(app)
t = mock_printer("p1", {"print": {"ams": {"ams": [{"id": "0", "info": "1003", "tray": [tray(0, None, color="000000FF")] + [{"id": str(i)} for i in (1, 2, 3)]}], "tray_exist_bits": "1"},
                                  "vir_slot": [{"id": "254", "tray_type": "PLA", "tray_color": "000000FF"}, {"id": "255", "tray_type": "PLA", "tray_color": "FF0000FF"}]}})
cleared, loaded = [], []
control.clear_slot, control.send_slot = lambda x: cleared.append(x["entity"]), lambda x: None
black, white = new_spool(15), new_spool(34)


def job(state):
    t.state.update(trays=[{**x, "loaded": x["name"] in loaded} for x in bambu.ha_trays(t.raw)], ams_known=True, job={"state": state})
    t.raw["print"]["gcode_state"] = {"running": "RUNNING"}.get(state, "IDLE")


hangs = lambda: {x["entity"]: (x.get("spool") or {}).get("id") for x in ams.view() if x["name"].startswith("External")}
put = lambda sid, gid: c.post(f"/api/spools/{sid}/ams", json={"entity": f"bambu:{gid}", "printer": "p1"}).status_code
off = lambda gid: c.post("/api/ams/off", json={"entity": f"bambu:{gid}", "printer": "p1"})

job("idle")
ok("both holders can get a spool", (put(black, 254), put(white, 255)) == (200, 200) and hangs() == {"bambu:254": black, "bambu:255": white}, hangs())
r = off(254)
ok("taken off: in the storage again", r.status_code == 200 and r.json()["spool"]["status"] == "stored" and r.json()["spool"]["ams_slot"] is None, r.text)
ok("the other holder keeps its own", hangs() == {"bambu:254": None, "bambu:255": white}, hangs())
ok("the printer is told", cleared == ["bambu:254"], cleared)
ok("nothing there: refused", off(254).status_code >= 400)
ok("an AMS slot: refused", off(0).status_code >= 400)
ok("another one instead", put(black, 255) == 200 and hangs() == {"bambu:254": None, "bambu:255": black}, hangs())
ok("the one before is in the storage", c.get(f"/api/spools/{white}").json()["status"] == "stored")
loaded.append("External spool 2"); job("idle")
ok("still in the nozzle: the printer keeps it", off(255).status_code == 200 and hangs()["bambu:255"] is None and cleared == ["bambu:254"], cleared)
put(black, 255); loaded.clear(); job("running")
ok("during a print the printer is left alone", off(255).status_code == 200 and hangs()["bambu:255"] is None and cleared == ["bambu:254"], cleared)
done()
