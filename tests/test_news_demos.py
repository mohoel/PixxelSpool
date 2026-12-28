"""The examples in "What's new" (demostage.js) show the real windows. Nothing done in one leaves the page: no print, no plan, no
booking, no view on a real clock, no device paired. Only reading goes to the server, and afterwards all is as it was (node, or what
macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})|^const {name} = [^\n]*$", (JS / file).read_text(encoding="utf-8"), re.M | re.S)
    return m.group(0) if m else ""


CODE = """
var out = {}, sent = [], told = [], window = { fetch: async (u, o) => { sent.push(((o || {}).method || "GET") + " " + u); return { ok: true, status: 200, json: async () => ({}) }; } };
var fetch = (u, o) => window.fetch(u, o), URLSearchParams = globalThis.URLSearchParams || class { constructor(s) { this.s = s; } get(k) { const m = new RegExp("(?:^|&)" + k + "=([^&]*)").exec(this.s); return m ? decodeURIComponent(m[1]) : null; } };
var notThere = (e) => { throw e; };
var L = (t, ...a) => t.replace(/\\{(\\d)\\}/g, (_, i) => a[i]), tr = (t) => t, esc = (t) => t, isoDay = () => "2026-12-26", SET = () => overview.settings, toast = (t) => told.push(t), failText = () => "", showLogin = () => {};
var view = "storage", held = null, queueUpRuns = false, drawUps = () => {}, loadArchive = () => {}, dropUpload = async () => {}, queueAdd, qupSend;
var setTimeout = (f, ms) => { if (ms === 400) held = f; else f(); return 0; }, part = { hidden: false, remove() {}, classList: { add() {}, remove() {} }, insertAdjacentHTML() {} }, $ = () => part, document = { body: part, querySelector: () => part };
var overview = { settings: { mine: 1 }, slots: ["mine"], ams: ["mine"] }, insights = { mine: 1 }, products = ["mine"], queueData = { entries: ["mine"] }, queueUps = [], vpData = 1, authSt = 2, reprintAms = null, printerData = 3, bbCfg = 4, copyText = 5, plateImg = () => "";
var inTurn = () => () => true, refresh = async () => { sent.push("refresh"); }, loadInsights = () => {}, qUpload = () => { sent.push("a file"); };
var loadQueue = () => { sent.push("queue"); };
%s
var all = () => [api, refresh, qUpload, overview, insights, products, queueUps, vpData, authSt, reprintAms, printerData, bbCfg, copyText, window.fetch];
var refused = async (f) => { try { await f(); return "went"; } catch (e) { return e.message; } }, send = (path, method, body) => api(path, { method, body });
(async () => {
  const before = all(), world = demoPrinter({ file: { name: "Tag", plates: [{ plate: 1, grams: 10, minutes: 30 }, { plate: 2, grams: 20, minutes: 60 }] }, pics: {}, queued: true });
  let end = demoStage(world); out.second = demoStage() === null;
  const q = await api("api/queue"), id = q.entries[0].id; out.ready = q.entries[0].ready;
  out.planned = (await send(`api/queue/${id}`, "PATCH", { start_at: 2e9, on: "demo", clear: true, dry: 8 })).entries[0].dry.from;
  out.unplanned = (await send(`api/queue/${id}`, "PATCH", { start_at: null })).entries[0].start_at;
  out.added = (await send("api/queue", "POST", { sha: "demo", plates: [1, 2] })).entries.length;
  const sp = await send("api/ams/assign", "POST", { entity: "demo:1", printer: "demo", spool_id: -4 }), plan = await api("api/archive/demo/plan");
  out.assigned = [sp.ams_slot, plan.printers[0].slots.find((s) => s.gid === 1).product_id === sp.product_id, overview.ams[1].spool.id].join();
  await send("api/archive/demo/print", "POST", { plate: 1, queue: id }); const after = await api("api/queue"); out.printed = after.entries.length + " " + after.printers[0].busy;
  out.quiet = sent.join();
  // whatever else a window might send, by api or by fetch
  const more = [["api/queue/order2", "POST"], ["api/archive/abc/print", "POST"], ["api/wreader/find/pair", "POST"], ["api/wreader/new/close", "POST"], ["api/settings", "PUT"], ["api/spools/1/weigh", "POST"], ["api/control/p1", "POST"], ["api/queue/77", "DELETE"]], said = [];
  for (const [p, m] of more) said.push(await refused(() => send(p, m, {})), await refused(() => fetch(p, { method: m })));
  out.stopped = said.every((t) => t !== "went"); qUpload(); await testClock("clock1", "scan"); await testClock("clock1"); await refresh(); out.nothing = sent.join(); out.clock = told.join();
  await api("api/printer"); out.reads = sent.join(); sent = [];
  end(); end(); out.after = sent.join(); out.same = all().every((x, i) => x === before[i]) && JSON.stringify([overview, products]) === '[{"settings":{"mine":1},"slots":["mine"],"ams":["mine"]},["mine"]]'; sent = [];
  await testClock("clock1", "scan"); out.real = sent.join();
  end = demoStage(); out.again = typeof end; end();
  // "Edit job": another spool and its options stay with the entry, and it says where its filament lies
  const job = demoPrinter({ file: { name: "Tag", plates: [{ plate: 1, grams: 10, minutes: 30 }] }, pics: {}, queued: true }); end = demoStage(job); const was = (await api("api/queue")).entries[0], now = (await send(`api/queue/${was.id}`, "PATCH", { prefer: { 1: -2 }, opts: { lapse: true } })).entries[0]; end();
  out.edited = [was.at[1].gid, now.at[1].gid, now.prefer[1], now.opts.lapse].join();
  // "Load spools": three are missing, the last one takes the slot of the black spool, which has to go back; then every print can start
  const trip = demoPrinter({ load: true, file: { name: "Tag", plates: [{ plate: 1, grams: 10, minutes: 30 }, { plate: 2, grams: 10, minutes: 30, prod: -4 }, { plate: 3, grams: 10, minutes: 30, prod: -5 }] }, pics: {} }); end = demoStage(trip); sent = [];
  const l0 = await api("api/queue"), put = l0.load[0].put; await send("api/queue/load", "POST", { slots: put.slice(0, 1) }); const l1 = await api("api/queue"); await send("api/queue/load", "POST", { slots: put, in: true }); const l2 = await api("api/queue"), black = overview.slots.flatMap((s) => s.spools).find((s) => s.id === -3);
  out.load = [put.map((x) => x.entity + "/" + (x.out || "")).join("|"), l0.entries[0].ready, l1.load[0].put.length, l2.load.length, l2.entries[0].ready, black.needs_return, !!black.ams_slot].join(); await send("api/spools/-3/return", "POST", {}); out.back = black.needs_return; out.tripquiet = sent.join(); end(); sent = [];
  // closed while an answer was on its way: nobody hears it any more, the real pages would say "Print started"
  const late = demoPrinter({ file: { name: "Tag", plates: [{ plate: 1, grams: 10, minutes: 30 }] }, pics: {}, queued: true }); end = demoStage(late); let heard = 0;
  const gone = send("api/queue/1", "PATCH", { copies: 2 }); gone.then(() => heard++, () => heard++); end(); for (let i = 0; i < 40; i++) await null; out.late = heard;
  // closed on the page "Print" that was opened meanwhile: its queue is asked for, also when it was not there before
  queueData = null; sent = []; end = demoStage(); view = "print"; end(); out.page = sent.join(); view = "storage"; queueData = { entries: [] };
  // a real file that arrives during an example waits with its window, then it goes into the real queue
  end = demoStage(late); sent = []; queueUps = []; const mine = [{ id: 9, step: "wait", file: {} }]; end(); queueUps = mine; end = demoStage(late);
  const all9 = mine[0]; qupSend = async () => ({ sha: "real" }); queueAdd = async (m) => { sent.push("window " + m.sha + " " + demoStage.on); return true; };
  end(); const run = qupRun(); end = demoStage(late); for (let i = 0; i < 40; i++) await null; out.waits = sent.filter((x) => x.startsWith("window")).join(); end(); const go = held; held = null; go?.();
  await run; out.file = sent.filter((x) => x.startsWith("window")).join() + " " + queueUps.length + " " + all9.step;
  out.end = "yes";
})().catch((e) => (out.error = String(e) + e.stack));
"""
code = CODE % "\n".join([function("region.js", "api"), function("clock.js", "testClock"), (JS / "demostage.js").read_text(encoding="utf-8"), function("queueup.js", "qupRun")])


def play(js: str) -> dict:
    """What the script left in out; {} where there is nothing to run it."""
    node = shutil.which("node")
    if node:
        run, text = [node], "const later = setTimeout;\n(() => {" + js + "\nlater(() => console.log(JSON.stringify(out)), 50); })();"
    elif sys.platform == "darwin":
        run = ["/usr/bin/osascript", "-l", "JavaScript"]
        text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(js)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
    else:
        return {}
    file = f"{DATA}/examples.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "{}") or {"error": r.stderr}


got = play(code)
if got:
    ok("the script ran to its end", got.get("end") == "yes", got)
    for name, key, want in (("one example at a time", "second", True), ("a free printer", "ready", "demo"), ("planned: the AMS begins ten minutes and its hours before", "planned", 2e9 - 8 * 3600 - 600),
                            ("and the time taken away again", "unplanned", None), ("two plates more", "added", 3), ("the spool without a tag has its slot", "assigned", "AMS 1 · Slot 2,true,-4"),
                            ("started: its entry is gone, the printer prints", "printed", "2 True"), ("the server heard nothing of all this", "quiet", ""),
                            ("everything else is turned down", "stopped", True), ("no clock, no file, no refresh", "nothing", ""), ("the clock says why", "clock", "Only a preview.,Only a preview."),
                            ("reading goes on", "reads", "GET api/printer"), ("closed: the pages catch up, once", "after", "refresh,queue"), ("all as it was", "same", True),
                            ("a real clock hears it again", "real", "POST api/wreader/clock1/test"), ("and it opens again", "again", "function"),
                            ("an entry edited: its spool, its slot, its options", "edited", "1,0,-2,true"), ("spools to put in, told and put in", "load", "bambu:1/|bambu:2/|bambu:3/-3,,3,0,demo,true,false"), ("the black one goes back", "back", False), ("nothing of it left the page", "tripquiet", ""),
                            ("closed before the answer: it stays away", "late", 0), ("closed on the page Print: its queue comes", "page", "refresh,queue"),
                            ("a real file waits for the end", "waits", ""), ("then its window opens for the real queue", "file", "window real false 0 ask")):
        have = got.get(key)
        ok(name, have == want or key == "printed" and str(have).lower() == str(want).lower(), (have, got.get("error")))
# the demos of 1.5.1: a file is never sent (it goes by XMLHttpRequest, past the stage), nothing is shared, and what the user typed for Claude is back afterwards
fw, claude, price = ((JS / f"demo{n}.js").read_text(encoding="utf-8") for n in ("fw", "claude", "price"))
ok("the firmware file is played", "fwSend(" not in fw and ".fwpick" in fw and "preventDefault" in fw)
ok("the wish of the user comes back", "Object.assign(TC, mine); end();" in claude)
ok("the printers of the user keep their cards", re.search(r'"api/printer"\) throw', claude))
ok("the price is not shared or copied", "stopImmediatePropagation" in price)
clock = (JS / "democlock.js").read_text(encoding="utf-8")
code_only = re.sub(r"//.*", "", clock)
PAIR = """
var out = {}, sent = [], told = [], clicks, over, any = new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => "" : k === "then" ? undefined : k === "length" ? 0 : any, apply: () => any, construct: () => any, set: () => true });
var box = new Proxy({}, { get: (t, k) => k === "addEventListener" ? (e, f) => { if (e === "click") clicks = f; } : any, set: () => true });
var winFrame = () => ({ box, wrap: any, then(f) { over = f; }, close() { const f = over; over = null; if (f) f(); } });
var api = async (p, o) => { sent.push(((o || {}).method || "GET") + " " + p); return p.endsWith("new/close") ? { devices: [] } : { id: "r1", name: "Reader", devices: [] }; };
var location = { search: "" }, URLSearchParams = class { get() { return null; } }, L = (t) => t, tr = (t) => t, esc = (t) => t, overview = { settings: {} }, SET = () => ({}), wiz = {}, pref = () => 0, view = "", toast = (t) => told.push(t), beep = async () => {};
var document = any, addEventListener = () => {}, matchMedia = () => any, getComputedStyle = () => any, requestAnimationFrame = () => 0, performance = { now: () => 0 }, ResizeObserver = any, DOMMatrix = any, motion = any, Film = any, calmOn = () => true, icon = () => "", $ = () => any, setHtml = () => {}, say = () => {}, closeWins = () => {}, scaleOf = () => null, clockPixels = async () => null;
var timers = [], setTimeout = (f) => { timers.push(f); return 0; }, clearTimeout = () => {}, drawDevs = () => told.push("list"), drawWreaders = async () => told.push("list"), refresh = async () => { sent.push("refresh"); };
var ticks = async () => { for (let k = 0; k < 6; k++) { const t = timers; timers = []; t.forEach((f) => f()); for (let i = 0; i < 20; i++) await null; } }, press = async (pc) => { clicks({ target: { closest: () => ({ dataset: { pc } }) } }); };
%s
(async () => {
  timers = []; let ended = 0; const open = () => pairCard.example(() => ended++);
  out.opens = open() + " " + open(); await press("close"); await ticks(); out.closed = ended;      // sent away unpaired: the server was told about a device that is not there
  open(); await press("pair"); await ticks(); await press("test"); await press("setup"); await press("done"); await press("pair"); await ticks(); await press("done"); await ticks(); out.paired = ended;
  open(); await press("pair"); await press("close"); await ticks(); out.halfway = ended;
  out.quiet = sent.join(); out.told = told.join(); out.left = pairCard.found().length; told = [];
  pairCard.take([{ name: "real", kind: "reader", title: "R x1", card: true }]); pairCard.open("real"); await press("close"); await ticks(); out.real = sent.join();
  out.end = "yes";
})().catch((e) => (out.error = String(e) + e.stack));
"""
got = play(PAIR % (JS / "paircard.js").read_text(encoding="utf-8"))
if got:
    for name, key, want in (("the card opens, once", "opens", "true false"), ("closed", "closed", 1), ("both devices paired", "paired", 2), ("closed while it connects", "halfway", 3), ("the server heard nothing", "quiet", ""),
                            ("the user only that it is a preview", "told", "Only a preview.,Only a preview."), ("no sample device stays in the list", "left", 0), ("a real one sent away: the server is told", "real", "POST api/wreader/new/close"), ("to the end", "end", "yes")):
        ok(name, got.get(key) == want or str(got.get(key)).lower() == str(want), (got.get(key), got.get("error")))
ok("the clock in the news has no way to a real one", not re.search(r"\b(testClock|setupClock|clockOf|api|fetch)\(", code_only))
done()
