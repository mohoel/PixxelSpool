"""The window "Load 3 spools" of the print queue (js/queueload.js): what it asks for each spool, from what the AMS says."""
import json
import shutil
import subprocess
import sys

from helper import DATA, ROOT, done, ok

SRC = (ROOT / "filament_tool/static/js/queueload.js").read_text(encoding="utf-8")
CODE = """var out = {}, stock = [{ id: 1 }, { id: 2 }, { id: 3 }], allSpools = () => stock, isExt = (t) => !/^AMS /.test(t.name), unitOf = (t) => t.name.split(" · ")[0], traySlot = (n) => n;
var isEmptyTray = (t) => !t.spool && !t.occupied, tray = (p, n, more) => ({ printer: p, entity: "bambu:" + n, name: "AMS 1 · Slot " + (n + 1), kind: "pro", printer_name: p.toUpperCase(), ...more });
var overview = { ams: [tray("a", 0, { spool: { id: 9 }, occupied: true }), tray("a", 1, {}), tray("b", 0, {}), { printer: "b", entity: "bambu:254", name: "External spool", spool: { id: 8 } }] };
""" + SRC + """
loadWin = { pids: ["a", "b"], out: {}, came: {}, swap: {}, put: [{ spool: 1, printer: "a", entity: "bambu:0", out: 9, until: 0 }, { spool: 2, printer: "a", entity: "bambu:1", side: 1, until: 0 }, { spool: 3, printer: "b", entity: "bambu:0", until: 0 }] };
var T = overview.ams, one = () => loadGoes()[0], two = () => loadGoes()[1];
out.gids = loadGoes().map(loadGid); out.full = loadStage(one()); out.empty = loadStage(two());
loadWin.put[0].until = Date.now() + 6e5; out.busy = loadStage(one()); loadWin.put[0].until = Date.now() - 1; out.over = loadStage(one());
loadWin.out[0] = true; out.said = loadStage(one()); loadWin.swap[1] = Date.now(); out.swap = loadStage(one()); loadWin.swap = {}; delete loadWin.out[0];
T[1].occupied = true; loadWin.came[1] = Date.now(); out.just = loadStage(two()); loadWin.came[1] = Date.now() - 20000; out.long = loadStage(two()); T[1].reading = true; out.read = loadStage(two()); T[1].reading = T[1].occupied = false;
stock[0].ams_slot = "AMS 1 · Slot 2"; stock[0].printer_id = "a"; out.other = loadGoes().map((x) => [x.entity, x.in]); delete stock[0].ams_slot;
out.units = loadUnits().map((u) => [u.p, u.name, u.side, u.slots.map((s) => s.gid)]);
stock[0].ams_slot = "AMS 1 · Slot 1"; stock[0].printer_id = "a"; T[0].spool = { id: 1 };
Object.assign(loadWin, { win: { box: { isConnected: true } }, done: new Set([1]), told: {}, later: [], begun: true, at: 2 }); loadWin.out[0] = loadWin.out[1] = true;
loadScene = () => { out.left = Object.keys(loadWin.out); throw 0; }; loadDraw().catch(() => 0);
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
    file = f"{DATA}/loadwin.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    try:
        got = json.loads(r.stdout or "{}")
    except ValueError:
        got = {}
    ok("the slots of two printers never share a number", got.get("gids") == [0, 1, 1000], r.stdout + r.stderr)
    ok("another spool lies there: take it out first", got.get("full") == "out" and got.get("empty") == "in", got)
    ok("not while a print still uses it, but as soon as it is over", got.get("busy") == "busy" and got.get("over") == "out", got)
    ok("said to be out: the next one may go in", got.get("said") == "in", got)
    ok("swapped in one go: wait until the AMS sees the new one", got.get("swap") == "reading", got)
    ok("something went in: it is read, after a while asked, never while the printer reads", (got.get("just"), got.get("long"), got.get("read")) == ("reading", "ask", "reading"), got)
    ok("put into the slot of another one: that one takes the slot left free", got.get("other") == [["bambu:1", True], ["bambu:0", False], ["bambu:0", False]], got)
    ok("swapped, and the AMS never said empty: the new spool stays in the picture", got.get("left") == [], got)
    ok("in the picture: the AMS of both printers, named as on the card, no holder nobody needs", got.get("units") == [[0, "A · AMS 1", 1, [0, 1]], [1, "B · AMS 1", 0, [1000]]], got)
done()
