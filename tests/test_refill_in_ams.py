"""A refill turns up in the AMS: "did you take an empty spool from your stock?" is only asked when there is one to count down, and a refill that
was in use before gets "No" as the answer at hand (it has been on a spool for long). askRefillAms (ams.js) runs with its own code."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, Client, begin, clear, done, new_spool, ok, printer, step, tray, unit, watcher
from filament_tool import main, settings

begin()
api = Client(main.app)


def web() -> list:
    o = api.get("/api/overview").json()
    return [s for sl in o["slots"] for s in sl["spools"]] + o["loose"]


clear()
p, w = printer(), watcher()
p.state["detail"] = "Printer"
step(p, w, gcode_state="IDLE", ams=unit({"id": "0"}, {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="0"))
new, used = new_spool(is_refill=1, tray_uid="A" * 32), new_spool(is_refill=1, tray_uid="B" * 32, opened_at="2026-11-30", remain_pct=60)
step(p, w, ams=unit(tray(0, tray_uuid="A" * 32), tray(1, tray_uuid="B" * 32), {"id": "2"}, {"id": "3"}, bits="3"))
page = {s["id"]: s for s in web()}
got = {n: (page[i]["ams_slot"], page[i]["refill_ask"]) for n, i in (("new", new), ("used", used))}
ok("put into the AMS: asked, and known which one was in use before", got == {"new": ("AMS 1 · Slot 1", 1), "used": ("AMS 1 · Slot 2", 2)}, got)
settings.save({"empty_spools": 3})
for i, took, left in ((used, False, 3), (new, True, 2)):
    r = api.post(f"/api/spools/{i}/refill-on-spool", json={"used_empty_spool": took})
    s = {x["id"]: x for x in web()}[i]
    ok(f"answered {'yes' if took else 'no'}", r.status_code == 200 and (s["is_refill"], s["refill_ask"]) == (0, 0) and settings.load()["empty_spools"] == left, (r.status_code, s["is_refill"], settings.load()["empty_spools"]))

js = (ROOT / "filament_tool" / "static" / "js" / "ams.js").read_text(encoding="utf-8")
code = js[js.index("async function askRefillAms("):]
code = re.sub(r"\bawait |\basync ", "", code[:code.index("\n}\n") + 3])
CODE = """var out = [], stock, one, says, seen, sent, told, refillAsking = false, amsAsking = false, document = {body: {classList: {contains: () => false}}};
var busyForAsk = () => false, askSoon = () => 0, SET = () => ({empty_spools: stock}), allSpools = () => [one], L = (t) => t, esc = (t) => t, cname = () => "", amsWhere = () => "";
var ask = (t, o) => { seen = o; return says(o); }, api = (u, o) => { sent = o.body.used_empty_spool; }, refresh = () => 0, toast = (t) => { told = 1; };
""" + code + """
[[0, 1], [0, 2], [2, 1], [2, 2]].forEach((x) => [["ok", () => true], ["other", (o) => o.extra ? o.extra[0].value : null], ["closed", () => null]].forEach((a) => {
  stock = x[0]; one = {id: 1, is_refill: 1, refill_ask: x[1], ams_slot: "A", line: ""}; says = a[1]; seen = sent = undefined; told = 0; askRefillAms();
  out.push([stock, x[1], a[0], seen ? seen.ok : "", sent, told]); }));
"""
node = shutil.which("node")
run, text = ([node], CODE + "\nconsole.log(JSON.stringify(out));") if node else (["/usr/bin/osascript", "-l", "JavaScript"], CODE + "\nJSON.stringify(out)") if sys.platform == "darwin" else (None, "")
if run:
    file = f"{DATA}/refill.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "[]")
    yes = "Yes, an empty spool"
    ok("none in stock: entered without a question, and told", got[:6] == [[0, a, b, "", False, 1] for a in (1, 2) for b in ("ok", "other", "closed")], got or r.stderr)
    ok("a new refill: yes first", got[6:9] == [[2, 1, "ok", yes, True, 0], [2, 1, "other", yes, False, 0], [2, 1, "closed", yes, False, 0]], got or r.stderr)
    ok("in use before: no first, closing it is a no", got[9:] == [[2, 2, "ok", "No", False, 0], [2, 2, "other", "No", True, 0], [2, 2, "closed", "No", False, 0]], got or r.stderr)
done()
