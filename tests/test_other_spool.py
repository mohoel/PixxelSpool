"""Put in the spools: another spool of the same material, put in while the window is open, is offered instead of the suggested one."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from helper import done, ok

JS = Path(__file__).resolve().parent.parent / "filament_tool/static/js"
src = (JS / "loading.js").read_text(encoding="utf-8")
rule = re.search(r"const instead = .*;\n", src)
ok("the rule is there", rule)
CODE = """
const gidOf = (t) => t.g, alike = (t, sp) => !!t.spool && !!sp && t.spool.id === sp.id, isEmptyTray = (t) => !t.spool;
let tr = [], its = [], came = {}, declined = new Set(), c = { fits: (fe, t) => fe.type === t.type };
const trays = () => tr, items = () => its;
""" + (rule[0] if rule else "") + """
const black = { id: 7 }, green = { id: 8 }, x = { id: 1, fe: { type: "PETG" }, gid: 1, sp: green, step: {} }, T = (g, type, spool, more) => ({ g, type, spool, ...more });
const ask = (trs, cm, o = {}) => { tr = trs; came = cm; its = [x, ...(o.more || [])]; declined = new Set(o.no || []); return instead({ ...x, ...o.x })?.g ?? null; };
const out = {
  put: ask([T(0, "PLA", { id: 1 }), T(1, "PETG", black)], { 1: 5 }), elsewhere: ask([T(3, "PETG", black)], { 3: 5 }), before: ask([T(1, "PETG", black)], {}), pla: ask([T(1, "PLA", black)], { 1: 5 }),
  right: ask([T(1, "PETG", green)], { 1: 5 }), no: ask([T(1, "PETG", black)], { 1: 5 }, { no: [7] }), reading: ask([T(1, "PETG", black, { reading: true })], { 1: 5 }),
  used: ask([T(2, "PETG", black)], { 2: 5 }, { more: [{ id: 2, ok: true, gid: 2 }] }), next: ask([T(2, "PETG", black)], { 2: 5 }, { more: [{ id: 2, gid: 2, sp: black }] }), missing: ask([T(1, "PETG", black)], { 1: 5 }, { x: { sp: undefined, step: undefined } }) };
"""
node = shutil.which("node")
run = [node, "-e", CODE + "\nconsole.log(JSON.stringify(out));"] if node else ["/usr/bin/osascript", "-l", "JavaScript", "-e", CODE + "\nJSON.stringify(out);"]
if node or Path(run[0]).exists():
    r = subprocess.run(run, capture_output=True, text=True, timeout=30)
    got = json.loads(r.stdout) if r.stdout.strip() else r.stderr
    ok("another color of the material is offered, also in another slot and when none of the file is in stock", isinstance(got, dict) and (got["put"], got["elsewhere"], got["missing"]) == (1, 3, 1), got)
    ok("not another material, not the right one, not one declined or still being read, not one there before, not one this print uses",
       isinstance(got, dict) and not [k for k in ("before", "pla", "right", "no", "reading", "used", "next") if got[k] is not None], got)
again = (JS / "printagain.js").read_text(encoding="utf-8")
ok("the start of a print lets choose", all(w in again for w in ("fits: (fe, t)", "pick: (fe) => qPickFil(", "choose: (ids, product)")))
ok("and the window offers it", src.count("alts(") >= 4 and 'go("other"' in src and 'alt("stay"' in src)
done()
