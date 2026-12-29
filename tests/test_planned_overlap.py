"""Planned prints one after the other on a printer: one that is not done by the time of the next one is named, the next one says so."""
import re
import time
from pathlib import Path

from helper import done, ok
from plans import fresh, machine, plan, queue

fresh()
machine()
at = time.time()
a, b, c = (plan(now=False, start_at=at + h * 3600) for h in (2, 3, 3.6))       # 90 minutes each
late = lambda: {e["id"]: e["late"] for e in queue.view()["entries"]}
ok("the second one comes too early, the third one does not", late() == {a: False, b: True, c: False}, late())
queue.queue_remove(a)
ok("without the first one it is the third one", late() == {b: False, c: True}, late())
js = Path(__file__).resolve().parent.parent / "filament_tool/static/js"
q = (js / "queue.js").read_text(encoding="utf-8")
ok("said while choosing the time", "clash.before" in q and "clash.after" in q)
ok("and before a start by hand", re.search(r"planClash\(p\.id, Date\.now\(\)", (js / "printagain.js").read_text(encoding="utf-8")) is not None)
ok("a paused print is not named as printing", 'p.state === "pause" ? L("paused")' in q)
done()
