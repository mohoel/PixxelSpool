"""The window "Load 3 spools" of the print queue (js/queueload.js): what it asks for each spool, from what the AMS says."""
import json
import shutil
import subprocess
import sys

from helper import DATA, ROOT, done, ok

SRC = (ROOT / "filament_tool/static/js/queueload.js").read_text(encoding="utf-8")
CODE = """var clearTimeout = () => {}, printerData = { printers: [{ id: "a", state: "finish" }] }, out = {}, stock = [{ id: 1 }, { id: 2 }, { id: 3 }], allSpools = () => stock, isExt = (t) => !/^AMS /.test(t.name), unitOf = (t) => t.name.split(" · ")[0], traySlot = (n) => n;
var isEmptyTray = (t) => !t.spool && !t.occupied, tray = (p, n, more) => ({ printer: p, entity: "bambu:" + n, name: "AMS 1 · Slot " + (n + 1), kind: "pro", printer_name: p.toUpperCase(), ...more });
var overview = { ams: [tray("a", 0, { spool: { id: 9 }, occupied: true }), tray("a", 1, {}), tray("b", 0, {}), { printer: "b", entity: "bambu:254", name: "External spool", spool: { id: 8 } }] };
""" + SRC + """
loadWin = { pids: ["a", "b"], out: {}, came: {}, lain: {}, fresh: {}, strangers: {}, olds: {}, swap: {}, unload: {}, put: [{ spool: 1, printer: "a", entity: "bambu:0", out: 9, until: 0 }, { spool: 2, printer: "a", entity: "bambu:1", side: 1, until: 0 }, { spool: 3, printer: "b", entity: "bambu:0", until: 0 }] };
var T = overview.ams, one = () => loadGoes()[0], two = () => loadGoes()[1];
out.gids = loadGoes().map(loadGid); out.full = loadStage(one()); out.empty = loadStage(two());
var P = printerData.printers[0], W = loadWin.put[0]; out.busy = [];
for (const [state, printing, until, more] of [["running", true, 6e5, {}], ["prepare", true, 0, {}], ["running", true, -1, {}], ["pause", true, 6e5, { active: false }], ["running", false, 0, { active: true }], ["running", true, 0, { spool: null, out: null }]]) {
  P.state = state; Object.assign(W, { printing, until: until && Date.now() + until, out: 9 }, "out" in more ? { out: null } : {}); const was = { ...T[0] }; Object.assign(T[0], more); out.busy.push(loadStage(one())); T[0] = overview.ams[0] = was;
}
P.state = "finish"; Object.assign(W, { printing: true, until: Date.now() + 6e5, out: 9 }); out.over = loadStage(one()); Object.assign(W, { printing: false, until: 0 });
loadWin.out[0] = true; out.said = loadStage(one()); loadWin.swap[1] = Date.now(); out.swap = loadStage(one()); loadWin.swap = {}; delete loadWin.out[0];
T[1].occupied = true; loadWin.came[1] = Date.now(); out.just = loadStage(two()); loadWin.came[1] = Date.now() - 20000; out.long = loadStage(two()); T[1].reading = true; out.read = loadStage(two()); T[1].reading = T[1].occupied = false;
T[0].loaded = true; out.held = [loadStage(one())]; P.state = "running"; out.held.push(loadStage(one())); P.state = "finish";
P.feeding = { load: false, step: "The nozzle heats up" }; out.held.push(loadStage(one())); T[0].loaded = false; out.held.push(loadStage(one())); P.feeding = null; out.held.push(loadStage(one()));
T[0].loaded = true; loadWin.unload[0].seen = Date.now() - 9000; out.held.push(loadStage(one())); loadWin.unload[0].past = true; out.held.push(loadStage(one())); T[0].loaded = false; loadWin.unload = {};
stock[0].ams_slot = "AMS 1 · Slot 2"; stock[0].printer_id = "a"; out.other = loadGoes().map((x) => [x.entity, x.in]); delete stock[0].ams_slot;
out.units = loadUnits().map((u) => [u.p, u.name, u.side, u.slots.map((s) => s.gid)]);
var L = (t) => t, cname = (x) => "c" + x.id, restOf = () => ({ pct: 50 }), bars = () => { var o; loadWin.flat = { draw: (l) => { o = l; } }; loadWin.units = loadUnits(); const g = loadGoes(), x = g.find((y) => y.spool === loadWin.at); loadBars(g, x, x && !x.in ? loadStage(x) : ""); return o.flatMap((u) => u.slots).map((b) => [b.gid, b.state, b.roll?.id || 0, b.on, b.pick, b.dim]); };
loadWin.begun = false; loadWin.at = null; out.barsAll = bars(); loadWin.begun = true; loadWin.at = 2; out.barsStep = bars(); loadWin.at = 1; loadWin.out[0] = true; out.barsOut = bars(); loadWin.out = {};
stock[0].ams_slot = "AMS 1 · Slot 1"; stock[0].printer_id = "a"; T[0].spool = { id: 1 };
Object.assign(loadWin, { win: { box: { isConnected: true } }, done: new Set([1]), told: {}, later: [], begun: true, at: 2 }); loadWin.out[0] = loadWin.out[1] = true;
// another spool than the one asked for went in: another filament, another one of the same, one in a slot nobody named
var beeps = 0, beep = () => { beeps++; }; var api = () => Promise.resolve(); L = (t, ...a) => a.reduce((r, x, i) => r.replace("{" + i + "}", x), t); var keepT = T.map((t) => ({ ...t })), keepP = loadWin.put, keepS = stock;
stock = [{ id: 1, product_id: 10 }, { id: 2, product_id: 20 }, { id: 5, product_id: 50, line: "PLA" }, { id: 6, product_id: 10 }, { id: 7, product_id: 20 }];
var lay = (n, id) => { for (const x of stock) if (x.ams_slot === T[n].name) x.ams_slot = null; T[n].spool = stock.find((x) => x.id === id) || null; T[n].occupied = !!id; if (id) { T[n].spool.ams_slot = T[n].name; T[n].spool.printer_id = "a"; loadWin.fresh[n] = id; } };
var fresh = () => { Object.assign(loadWin, { fresh: {}, strangers: {}, later: [], at: 1, pick: null, out: {}, put: [{ spool: 1, printer: "a", entity: "bambu:0" }] }); for (const n of [0, 1]) lay(n, 0); beeps = 0; };
fresh(); lay(0, 5); out.wrong = [loadOther(), loadWin.put[0].spool, beeps]; loadOther(); out.wrong.push(beeps);
fresh(); lay(1, 5); out.stray = [loadOther(), loadOther(), beeps];
fresh(); lay(0, 5); loadOther(); lay(0, 0); lay(1, 5); out.moved = [loadOther(), beeps];
fresh(); lay(0, 6); out.same = [loadOther(), loadWin.put[0].spool, loadWin.at, loadGoes()[0].in, beeps];
fresh(); lay(1, 6); out.sameElse = [loadOther(), loadGoes()[0].in, loadGoes()[0].entity]; fresh(); loadWin.put[0].side = 1; lay(1, 6); out.sameNozzle = [loadOther(), loadWin.put[0].spool];
fresh(); loadWin.put.push({ spool: 6, printer: "a", entity: "bambu:1" }); lay(0, 6); out.own = [loadOther(), loadWin.put.map((x) => x.spool), beeps];
loadWin.put = keepP; stock = keepS; loadWin.fresh = {}; loadWin.out = { 0: true, 1: true }; keepT.forEach((t, i) => { T[i] = t; }); Object.assign(loadWin, { later: [], at: 2, pick: null });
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
    ok("2D: at first all that is to be done is marked", got.get("barsAll") == [[0, "out", 9, False, False, False], [1, "in", 2, False, False, False], [1000, "in", 3, False, False, False]], got.get("barsAll"))
    ok("2D: then one at a time, the others can be tapped", got.get("barsStep") == [[0, "", 9, False, True, False], [1, "in", 2, True, True, False], [1000, "", 0, False, True, False]], got.get("barsStep"))
    ok("2D: the old one is out, the new one goes in", (got.get("barsOut") or [[]])[0] == [0, "in", 1, True, True, False], got.get("barsOut"))
    ok("the wrong spool in the slot: a sound, once, and the plan stays", got.get("wrong") == ["", 1, 1, 1], got.get("wrong"))
    ok("a spool nobody asked for in another slot: said once", got.get("stray") == ["PLA c5 is not needed for the next prints.", "", 1], got.get("stray"))
    ok("the wrong one moved to another slot: said there, too", got.get("moved") == ["PLA c5 is not needed for the next prints.", 2], got.get("moved"))
    ok("another one of the same filament is as good, without a sound", got.get("same") == ["", 6, 6, True, 0], got.get("same"))
    ok("also in another slot, but not at another nozzle", got.get("sameElse") == ["", True, "bambu:1"] and got.get("sameNozzle", [0, 0])[1] == 1, [got.get("sameElse"), got.get("sameNozzle")])
    ok("one of the other spools to do is no wrong one", got.get("own") == ["", [1, 6], 0], got.get("own"))
    ok("the slots of two printers never share a number", got.get("gids") == [0, 1, 1000], r.stdout + r.stderr)
    ok("another spool lies there: take it out first", got.get("full") == "out" and got.get("empty") == "in", got)
    ok("not while a print still uses it: also while it heats up, takes longer, is at another of its colors, or prints from a spool nobody named", got.get("busy") == ["busy"] * 6, got.get("busy"))
    ok("but as soon as it is over", got.get("over") == "out", got.get("over"))
    ok("said to be out: the next one may go in", got.get("said") == "in", got)
    ok("swapped in one go: wait until the AMS sees the new one", got.get("swap") == "reading", got)
    ok("its filament is still in the nozzle: unload it first, not while it prints; out when the printer is done, asked again when it did not work", got.get("held") == ["stuck", "out", "feeding", "feeding", "out", "stuck", "out"], got)
    ok("something went in: it is read, after a while asked, never while the printer reads", (got.get("just"), got.get("long"), got.get("read")) == ("reading", "ask", "reading"), got)
    ok("put into the slot of another one: that one takes the slot left free", got.get("other") == [["bambu:1", True], ["bambu:0", False], ["bambu:0", False]], got)
    ok("swapped, and the AMS never said empty: the new spool stays in the picture", got.get("left") == [], got)
    ok("in the picture: the AMS of both printers, named as on the card, no holder nobody needs", got.get("units") == [[0, "A · AMS 1", 1, [0, 1]], [1, "B · AMS 1", 0, [1000]]], got)
js, de = SRC, (ROOT / "filament_tool/locales/de.json").read_text(encoding="utf-8")
ok("the old spool: first what to do with it, once ticked where it is", js.count("loadBack(s, !s.needs_return)") == 1 and js.count("loadBack(s, true)") == 1
   and '"Put {0} back on slot {1}": "Leg {0} zurück auf Platz {1}"' in de and '"{0} is back on slot {1}": "{0} liegt wieder auf Platz {1}"' in de)
ok("Later for all of them: the window says what is missing and does not begin again with the first one", js.count("c.rest = loadGoes().every(") == 1 and "(!open.length || c.rest) && !c.flash" in js
   and ': c.rest ? null : next)' in js and 'if (b.dataset.ld === "on") { c.rest = false; c.later = []; }' in js and "c.rest = c.early = false" in js)
done()
