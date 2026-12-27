"""A printer does not answer and begins only after PixxelSpool gave up waiting: the copy from the queue waited again and counts after all."""
from helper import done, ok, watcher
from plans import add, by_hand, control, db, fresh, machine, printfiles, row


def given_up(copies=2):
    fresh()
    control.given_back.clear()
    t, q = machine(), add(copies)
    w = watcher()
    w._printer("p2", t)
    by_hand(q)
    t._sent = ("Flowerpot", 1, control.time.time(), t.print_no, "/x.gcode.3mf")
    control.start_pending["p2"]["at"] -= 100
    ok("never begun: it waits again", not control.starting("p2") and row(q)["done"] == 0, row(q))
    return t, q, w


def report(t, w, **k):
    t.raw["print"].update(k)
    w._printer("p2", t)


NEW = dict(gcode_state="RUNNING", mc_percent=0, task_id="101", subtask_id="101")
t, q, w = given_up()
report(t, w, subtask_name="Flowerpot.gcode.3mf", **NEW)
ok("it begins after all: counted", row(q)["done"] == 1, row(q))
report(t, w, gcode_state="FAILED")
ok("failed before the first layer: back again", row(q)["done"] == 0, row(q))

t, q, w = given_up(1)
report(t, w, subtask_name="Flowerpot", **NEW)
ok("the only copy: gone from the queue", row(q) is None, row(q))
report(t, w, gcode_state="FINISH", mc_percent=100)
ok("... and it stays gone", row(q) is None)

t, q, w = given_up()
report(t, w, subtask_name="Vase", **NEW)
ok("another print begins: still waiting", row(q)["done"] == 0, row(q))

t, q, w = given_up()
control.given_back["p2"] = (control.given_back["p2"][0] - 700, *control.given_back["p2"][1:])
report(t, w, subtask_name="Flowerpot", **NEW)
ok("much later: started by somebody else", row(q)["done"] == 0, row(q))

t, q, w = given_up(3)
by_hand(q)
ok("sent once more", len(t.sent) == 2 and row(q)["done"] == 1)
report(t, w, subtask_name="Flowerpot", **NEW)
ok("... counted once", row(q)["done"] == 1, row(q))
done()
