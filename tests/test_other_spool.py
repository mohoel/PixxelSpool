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
# swapping two spools is two steps, out and then in, with one button each. The AMS moves the window on as soon as the slot is empty: where the old one goes has to stay there
queue = (JS / "queueload.js").read_text(encoding="utf-8")
for n, text in (("before a print", src), ("of the queue", queue)):
    ok(f"window {n}: one button for each step", 'go("out", L("It is out"))' in text and 'go("swap"' not in text and '"swap"' in text.replace("'", '"'), n)
ok("the place of the old spool is still said while the new one goes in", "both(sp, home, true)" in src and "both(sp, home)}" in src and "olds[at.gid] = { o, to" in src and "c.olds[loadGid(x)]" in queue)
ok("out and in while nobody looked: what lies there now is not the old one", "lain[g] && !t.spool" in src and "c.lain[g] && !t.spool" in queue)
# a spool held to the reader: its card opens on the page, under a window nobody sees it and only the sound was left
scan, live = (JS / "spool.js").read_text(encoding="utf-8"), (JS / "live.js").read_text(encoding="utf-8")
handle = re.search(r"\nfunction handleScan\(r\) \{(.*?)\n\}", scan, re.S).group(1)
ok("both windows answer a scan themselves", "window.Loading?.on" in handle and "loadScanned" in handle and "function loadScanned(r)" in queue and "changed: paint, scanned," in src)
ok("needed: its step comes up; in already or not needed: that is said", all(w in src and w in queue for w in ('"This is the right one for {0}."', '"{0} is in {1} already."')) and '"{0} is not needed for this print."' in src and '"{0} is not needed for the next prints."' in queue)
ok("under any other window it is said, with the way to the card", "const over = winTop(); showScan(r);" in handle and "closeWins(); closeSpoolPage(); revealPanel();" in handle)
ok("its weight is not counted on a card nobody sees", "if (r.scale && !winTop() &&" in scan)
ok("a tag that could not be read says so", "else toast(connectLive.bad = tr(msg.detail))" in live)
ok("a spool nobody asked for is mentioned, in every slot, and again when it moves", "strangers[gidOf(lies)] = lies.spool.id" in src and "came[g] = 0; delete strangers[g];" in src)
done()
