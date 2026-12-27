"""A calibration takes half an hour: its end is told, once, and it is not booked as a print."""
from helper import begin, clear, done, notes, ok, printer, prints, step, watcher
from filament_tool import bambu

begin()


def run(end, **k):
    clear()
    p, w = printer(), watcher()
    bambu.calibrates = lambda pr: pr.get("subtask_name") == "auto_cali"
    step(p, w, gcode_state="IDLE")
    step(p, w, gcode_state="RUNNING", mc_percent=3, subtask_name="auto_cali", subtask_id="9", task_id="9", **k)
    step(p, w, mc_percent=97)
    step(p, w, gcode_state=end)
    step(p, w, gcode_state=end)
    return p, w


for end, want in (("FINISH", "Calibration finished"), ("IDLE", "Calibration finished"), ("FAILED", "Calibration failed")):
    p, w = run(end)
    ok(f"{end}: told once, not booked", [t for t, _ in notes()] == [want] and not prints(), (notes(), prints()))
step(p, w, gcode_state="RUNNING", mc_percent=1, subtask_name="Vase", subtask_id="10", task_id="10")
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("a print is told as one", "Print finished: {0}" in [t for t, _ in notes()] and len([t for t, _ in notes() if t.startswith("Calib")]) == 1, notes())
done()
