"""The window before a print (js/printagain.js): a spool that lies in a slot and is not assigned yet is offered once, and only with a
filament it could be: not a brown one with the missing gold and again with the missing black."""
import json
import shutil
import subprocess
import sys

from helper import DATA, ROOT, done, ok

SRC = (ROOT / "filament_tool/static/js/printagain.js").read_text(encoding="utf-8")
PART = SRC[SRC.index("  const rpUnknown = "):SRC.index("  const rpHint = ")]
CODE = """var out = {}, fils = [{ id: 1, type: "PLA", color: "gold" }, { id: 2, type: "PLA", color: "black" }], st = { slots: { 1: "", 2: "" }, printer: "p" }, P = { id: "p", slots: [{ gid: 254, name: "External spool" }, { gid: 0, name: "AMS 1 · Slot 1" }] };
var prn = () => P, pl = () => ({ filaments: fils }), slotOf = (p, g) => g === "" ? null : p.slots.find((s) => s.gid === g), isExt = (t) => !/^AMS /.test(t.name), sameType = (a, b) => a === b, RP_TOL = 10, dist = (a, b) => a === b ? 0 : 50;
var esc = (t) => t, L = (t, ...a) => t, traySlot = (n) => n, overview = { ams: [] };
""" + PART + """
var lie = (...ts) => { overview.ams = ts.map(([name, type, color]) => ({ printer: "p", name, entity: name, assignable: true, type, color, occupied: true })); }, at = () => fils.map((fe) => (rpUnknown(fe).match(/data-rpassign="(.*?)"/g) || []).length);
lie(["External spool", "PLA", "brown"]); out.other = at(); lie(["External spool", "PLA", "black"]); out.same = at(); lie(["External spool", "PETG", "black"]); out.type = at();
lie(["AMS 1 · Slot 1", "", ""]); out.none = at(); st.slots[1] = 0; out.taken = at(); st.slots[1] = 254; lie(["External spool", "PLA", "brown"]); out.chosen = at();
"""
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
ObjC.deepUnwrap(c.evaluateScript("({{ all: JSON.stringify(out) }})").toDictionary).all"""
else:
    run = None
if run:
    file = f"{DATA}/unknownhint.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("another color than any that is missing: nothing", got.get("other") == [0, 0], r.stdout + r.stderr)
    ok("the color of one of them: with that one", got.get("same") == [0, 1], got.get("same"))
    ok("another material: nothing", got.get("type") == [0, 0], got.get("type"))
    ok("the printer does not know what it is: once", got.get("none") == [1, 0], got.get("none"))
    ok("chosen for the first one: said there", got.get("taken") == [1, 0], got.get("taken"))
    ok("chosen by hand: also when the color is another one", got.get("chosen") == [1, 0], got.get("chosen"))
done()
