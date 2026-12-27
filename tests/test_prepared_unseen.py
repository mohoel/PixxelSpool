"""The H2 counts the preparation as percent, too: at 30 % the first layer begins. PixxelSpool is killed before it is reported and comes back when the
print has already failed: only what was printed is booked, not the part of the preparation."""
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, step, tray, unit, watcher

begin()
AMS = unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")
ID = dict(subtask_id="55", task_id="55")


def run(before: int = 0, killed: bool = True) -> list:
    clear()
    p, w = printer(weights={"AMS 1 · Slot 1": 110}), watcher()
    a = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", a)
    step(p, w, gcode_state="PREPARE", mc_percent=before, ams_mapping=[0], subtask_name="x", layer_num=0, total_layer_num=27, **ID)
    for pct in (0, 10, 30):
        step(p, w, mc_percent=pct)
    if killed:
        p = printer(weights={"AMS 1 · Slot 1": 110})
        w = watcher()
    step(p, w, gcode_state="RUNNING", mc_percent=31, layer_num=2, total_layer_num=27, mc_remaining_time=9, subtask_name="x", ams=AMS, ams_mapping=[0], **ID)
    step(p, w, gcode_state="FAILED")
    return [x["grams"] for x in prints()]


for name, k in (("killed: one percent of the rest, not a third of the file", {}), ("the same without", {"killed": False}),
                ("the percent of the print before does not count", {"before": 99})):
    got = run(**k)
    ok(name, got == [1.6], got)
done()
