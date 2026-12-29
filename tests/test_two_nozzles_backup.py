"""Two nozzles: when a spool runs short, the same filament in an AMS at the other nozzle does not take over. The window and the
running print said there was enough."""
from helper import begin, clear, done, new_spool, ok, printer, put_in, report, tray, watcher
from filament_tool.api import ams, printfiles

begin()


def run(first, second, two=True):
    """20 g left in AMS 1, a full spool of the same in AMS 2, the print needs 100 g: what the window and the running print say."""
    p = printer(weights={"AMS 1 · Slot 1": 100})
    watcher()
    units = [{"id": str(u), "info": i, "tray": [tray(0, color="000000FF")]} for u, i in enumerate((first, second))]
    report(p, gcode_state="IDLE", ams={"ams": units, "tray_exist_bits": "11", "ams_exist_bits": "3", "tray_now": "255"},
           device={"nozzle": {"info": [{"id": n, "diameter": 0.4, "type": "HS01"} for n in ((0, 1) if two else (0,))]}})
    for name, left in (("AMS 1 · Slot 1", 2), ("AMS 2 · Slot 1", 100)):
        put_in(name, new_spool(remain_pct=left))
    same = [s["same"] for s in printfiles.loaded("t1")]
    report(p, gcode_state="RUNNING", mc_percent=1, subtask_id="5", subtask_name="x")
    r = ams.job_view("t1")["rows"][0]
    return same, r["state"], r["backup"]


for name, args, want in (("at two nozzles", ("1103", "1003"), ([[], []], "short", [])),
                         ("at the same nozzle", ("1103", "1103"), ([[4], [0]], "ok", ["AMS 2 · Slot 1"])),
                         ("both feed either nozzle", ("1E03", "1E03"), ([[4], [0]], "ok", ["AMS 2 · Slot 1"])),
                         ("not said yet", ("", "1003"), ([[4], [0]], "ok", ["AMS 2 · Slot 1"])),
                         ("one nozzle", ("1003", "1103", False), ([[4], [0]], "ok", ["AMS 2 · Slot 1"]))):
    got = run(*args)
    ok(name, got == want, got)
    clear()

# the printer said that the spool ran out and has switched: that slot is empty, whatever was counted, the other one goes on
from filament_tool import db  # noqa: E402
run("1003", "1103", False)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET remain_pct = 100, ran_out = datetime('now', 'localtime') WHERE ams_slot = 'AMS 1 · Slot 1'")
r = ams.job_view("t1")["rows"][0]
ok("ran out: nothing left there, the other slot takes over", (r["have_g"], r["state"], r["backup"]) == (0, "ok", ["AMS 2 · Slot 1"]), r)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET ams_slot = NULL, status = 'stored' WHERE ams_slot = 'AMS 2 · Slot 1'")
    conn.execute("UPDATE spools SET status = 'empty' WHERE ams_slot IS NULL")
done()
