"""Several spools of a color: the one that is open already is used first, also when it lies in the reserve and the new ones in the storage."""
import re
from pathlib import Path

from helper import begin, clear, done, new_spool, ok, printer, put_in, report, tray, watcher

begin()
from filament_tool import actions, db, loadplan, queueload, scanning  # noqa: E402
from filament_tool.api import ams  # noqa: E402

with db.session() as conn:
    slot = lambda kind: conn.execute("SELECT id FROM slots WHERE kind = ? ORDER BY id LIMIT 1", (kind,)).fetchone()[0]
    CAB, RES = slot("cabinet"), slot("overflow")


def lies(i: int, where: str, opened: str = None, pct=None, refill: int = 0) -> int:
    with db.session(write=True) as conn:
        conn.execute("UPDATE spools SET status = 'stored', ams_slot = NULL, slot_id = ?, in_cabinet = ?, opened_at = ?, remain_pct = ?, is_refill = ? WHERE id = ?",
                     (where, int(where == CAB), opened, pct, refill, i))
    return i


# the one in the AMS runs short: a new one lies in the storage, an opened one in the reserve
p = printer(weights={"AMS 1 · Slot 1": 100})
watcher()
report(p, gcode_state="IDLE", ams={"ams": [{"id": "0", "info": "1003", "tray": [tray(0)]}], "tray_exist_bits": "1", "ams_exist_bits": "1", "tray_now": "255"})
used = new_spool(remain_pct=2)
new, opened = lies(new_spool(), CAB), lies(new_spool(), RES, "2026-11-01", 40)
put_in("AMS 1 · Slot 1", used)
report(p, gcode_state="RUNNING", mc_percent=1, subtask_id="5", subtask_name="x")
spare = lambda: ams.job_view("t1")["rows"][0]["spare"]["id"]
ok("the spare during a print is the opened one", spare() == opened, spare())
lies(opened, RES, "2026-11-01", 0)
ok("nothing left on it: the new one", spare() == new, spare())

# empty: what moves up from the reserve
lies(new, RES)
lies(opened, RES, "2026-11-01", 40, 1)
with db.session(write=True) as conn:
    got = actions.mark_empty(conn, used)
ok("empty: the opened one moves up, not the new one", got["successor"]["id"] == opened, got)

# a delivery: a new one is scanned for the free slot, the opened one waits in the reserve
with db.session() as conn:
    prod = conn.execute("SELECT s.product_id, l.name FROM spools s JOIN products p ON p.id = s.product_id JOIN lines l ON l.id = p.line_id WHERE s.id = ?", (opened,)).fetchone()
    ok("a new one scanned: told that one waits", scanning.proposal(conn, prod[0], prod[1])["older"] == RES)

# putting in for a print: opened first as long as it is enough
base = {"product_id": 1, "line": "PLA Basic", "material_id": "GFA00", "hex": "#000000", "kind": "single", "weight_g": 1000, "net_g": 1000}
fe = {"id": 1, "product_id": 1, "type": "PLA", "color": "#000000", "grams": 100}
a, b = {**base, "id": 1, "opened_at": None, "remain_pct": None}, {**base, "id": 2, "opened_at": "2026-11-01", "remain_pct": 40}
ok("for a print by hand", loadplan.pick_spool(fe, [a, b], set())["id"] == 2)
ok("... not enough for it: the new one", loadplan.pick_spool({**fe, "grams": 600}, [a, b], set())["id"] == 1)
ok("for the queue the same", 's["opened_at"] is None' in Path(queueload.__file__).read_text(encoding="utf-8"))

js = Path(queueload.__file__).parent / "static/js"
ok("the pages choose by the same rule", all("nextOf(" in (js / f).read_text(encoding="utf-8") for f in ("projects.js", "check3mf.js", "photo.js"))
   and re.search(r"ams_slot.*opened_at.*in_cabinet", (js / "projects.js").read_text(encoding="utf-8")))
ok("empty: it is said that an opened one waits", "nextText(res.successor)" in (js / "spool.js").read_text(encoding="utf-8"))
clear()
done()
