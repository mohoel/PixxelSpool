// The examples in "What's new" (NEWS_DEMOS): what they share
// An example shows the real windows with made-up data. While one is open, nothing it does leaves this page: what would change
// something is answered here or ends here, whichever window sent it. Only reading still goes to the server. Afterwards all is as it was.
// o.answer(path, method, body): what the server would say, undefined: not a question of this example. o.data: what the pages know meanwhile
// o.tag: what stands above the windows. Returns the function that ends it, or null when another example is open
function demoStage({ answer = () => undefined, data = {}, tag = L("Example, nothing is saved") } = {}) {
  if (demoStage.on) return null; demoStage.on = true; let over = false;
  const real = { api, refresh, qUpload, overview, insights, products, queueData, queueUps, vpData, authSt, reprintAms, printerData, bbCfg, copyText, fetch: window.fetch }, reads = (o) => /^(GET|HEAD)$/i.test(o?.method || "GET");
  const put = (v) => { ({ api, refresh, qUpload, overview, insights, products, queueData, queueUps, vpData, authSt, reprintAms, printerData, bbCfg, copyText } = v); window.fetch = v.fetch; };
  const no = () => Promise.reject(Object.assign(new Error(L("Only a preview.")), { api: true }));
  for (const f of [refresh, loadQueue, loadInsights, ...(data.printerData ? [loadPrinter] : [])]) inTurn(f)();      // what is still on its way for the pages behind comes too late now
  put({ ...real, ...data, qUpload: () => {}, copyText: async (text, said) => { if (said !== null) toast(L("Only a preview.")); return true; },      // what lies in the clipboard stays there
    // an answer that comes after the end stays away: what waited for it would tell the real pages about it ("Print started")
    api: async (path, o = {}) => { const a = await answer(path, o.method || "GET", o.body || {}); return a === undefined ? reads(o) ? real.api(path, o) : no() : over ? new Promise(() => {}) : a; },
    fetch: (url, o) => (reads(o) ? real.fetch.call(window, url, o) : no()),
    refresh: Object.assign(async () => {}, real.refresh) });
  document.body.classList.add("demoing");
  document.body.insertAdjacentHTML("beforeend", `<div class="demobar" role="note"><span>${esc(tag)}</span></div>`);
  return () => {
    if (over) return; over = true; put(real); demoStage.on = false; plateImg.own = null;
    document.body.classList.remove("demoing"); document.querySelector(".demobar")?.remove(); $("#toast").hidden = true;
    real.refresh().catch(() => {}); if (queueData || view === "print") loadQueue();      // what came meanwhile
  };
}
// The finger of an example that shows something by itself: it shows up beside the place, goes there at a pace one can follow, presses and is away until the next one. Meanwhile nothing
// else can be tapped, typed or scrolled: the example runs through and is over by itself. Only the x and Escape still work, they end all of it (quit). When it is gone, whatever it still
// had to do never comes: its promises stay open.
function demoFinger(quit) {
  const dot = document.createElement("i"), HELD = ["pointerdown", "pointerup", "mousedown", "mouseup", "click", "dblclick", "contextmenu", "touchstart", "touchmove", "touchend", "wheel", "keydown"]; let on = true, run = null; dot.className = "demofinger"; dot.setAttribute("aria-hidden", "true");
  const wait = (ms) => new Promise((r) => setTimeout(() => on && r(), ms)), mid = (el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }, put = ([x, y]) => `translate(${x}px, ${y}px)`;
  const off = () => { if (!on) return; on = false; HELD.forEach((e) => removeEventListener(e, hold, true)); document.body.classList.remove("fingering"); dot.classList.add("out"); setTimeout(() => dot.remove(), 300); };
  const stop = () => { off(); quit?.(); };
  const hold = (e) => {
    if (!e.isTrusted || e.metaKey || e.ctrlKey) return;      // what the finger does itself, and the keys of the browser
    const x = !!e.target.closest?.("[data-ox]"), leave = x ? e.type === "click" : e.key === "Escape"; if (x && !leave || leave && !quit) return leave ? off() : undefined;
    if (e.cancelable) e.preventDefault(); e.stopImmediatePropagation(); if (leave) stop();
  };
  HELD.forEach((e) => addEventListener(e, hold, { capture: true, passive: false })); document.body.classList.add("fingering");
  // find: gives the element, it may be drawn anew on the way. act: what the tap does there, else it is clicked. swipe: how far the finger then goes up (-) or down
  async function tap(find, act = (el) => el.click(), swipe = 0) {
    let el = find(); if (!el) { stop(); return wait(0); }
    if (!el.contains(document.elementFromPoint(...mid(el)))) { el.scrollIntoView({ block: "center", behavior: calmOn() ? "auto" : "smooth" }); await wait(650); }
    let to = mid(find() || el); const from = [Math.min(innerWidth - 30, to[0] + 90), Math.min(innerHeight - 30, to[1] + 150)], way = Math.hypot(to[0] - from[0], to[1] - from[1]);
    run?.cancel(); dot.style.transform = put(from); if (!dot.isConnected) document.body.append(dot); dot.classList.remove("out");
    if (!calmOn()) { const ms = Math.min(1200, 650 + way); run = dot.animate([{ transform: put(from) }, { transform: put(to) }], { duration: ms, easing: "cubic-bezier(.45, 0, .2, 1)", fill: "forwards" }); await wait(ms); }
    el = find(); if (!el) { stop(); return wait(0); }
    to = mid(el); dot.style.transform = put(to); run?.cancel();
    await wait(450); dot.classList.add("down"); await wait(320); act(el);
    if (swipe && !calmOn()) { run = dot.animate([{ transform: put(to) }, { transform: put([to[0], to[1] + swipe]) }], { duration: 420, easing: "cubic-bezier(.3, 0, .3, 1)", fill: "forwards" }); await wait(260); }
    await wait(330); dot.classList.add("out"); await wait(250); dot.classList.remove("down");
  }
  // all is shown: long enough to see what has changed, then the example is over by itself
  const end = async (close) => { await wait(3200); off(); close(); };
  return { wait, tap, off, stop, end };
}
// The window of an example with all that stands above it, the top one first
const demoShut = (win) => { const all = [...document.querySelectorAll(".dlgwrap")], at = all.indexOf(win.wrap); if (at >= 0) all.slice(at).reverse().forEach((w) => w._win.close(null)); };
// a real file on its way meanwhile (qupRun) waits with its window: in the example it would only go into the queue of the example
const demoOver = async () => { while (demoStage.on) await new Promise((r) => setTimeout(r, 400)); };

// ------------------------------------------------------------ a printer with its queue, for the examples that print
// A small world: one printer with an AMS, a few spools and the queue (numbers below zero: no real spool or color has one). It answers what the windows of the queue and of the start ask.
// file: { name, plates: [{ plate, grams, minutes, prod }] }, prod: its color, the orange one if not given. pics: { plate: picture }, queued: it waits in the queue already, and its filament is in the AMS
// load: all plates wait, and most of their spools still lie in the storage (demoload.js)
function demoPrinter({ file, pics, queued = false, load = false }) {
  const PR = "demo", SHA = "demo", HOUR = 3600, ORANGE = "#FF8A56", MODEL = "P2S", wait = (ms) => new Promise((r) => setTimeout(r, ms)), day = isoDay(new Date());
  const prod = (id, line, name, hex) => ({ id, line, name_de: name, name_en: name, hex, kind: "single", net_g: 1000, line_price: 19.99, material_id: "" });
  const PRODS = [prod(-1, "PLA", L("Orange"), ORANGE), prod(-2, "PLA", L("Sky blue"), "#4C9DFF"), prod(-3, "PETG", L("Black"), "#1D1D20"), prod(-4, "PLA", L("White"), "#F4F3EF"), ...(load ? [prod(-5, "PLA", L("Pink"), "#E72D72")] : [])];
  const roll = (id, p, pct, slot, more = {}) => ({ ...p, id, product_id: p.id, remain_pct: pct, weight_g: 1000, status: "stored", slot_id: slot, in_cabinet: 1, opened_at: day, ...more });
  const NAME = (i) => `AMS 1 · Slot ${i + 1}`, tray = (i, sp, type, hex) => ({ entity: `${load ? "bambu" : "demo"}:${i}`, name: NAME(i), printer: PR, printer_name: MODEL, kind: "pro", ams: 1, type: type || "Empty", label: type || "Empty", state: type ? "" : "Empty", color: `${hex || "#000000"}FF`, occupied: !!type, assignable: !sp, spool: sp, remain: -1, against: [], fit: [] });
  const inAms = (i, sp) => Object.assign(sp, { ams_slot: NAME(i), printer_id: PR, status: "in_use" });
  const store = [roll(-1, PRODS[0], 82, "B-2-3"), roll(-2, PRODS[1], 64, "B-1-1"), roll(-3, PRODS[2], 35, "B-1-2"), roll(-4, PRODS[3], 45, "B-2-4"), ...(load ? [roll(-5, PRODS[4], 71, "B-3-1")] : [])];
  // in slot 2 the orange spool without a tag: the printer knows only what somebody entered there
  const ams = [tray(0, inAms(0, store[1]), "PLA", "#4C9DFF"), tray(1, queued ? inAms(1, store[0]) : null, load ? "" : "PLA", ORANGE), tray(2, null), tray(3, inAms(3, store[2]), "PETG", "#1D1D20")];
  const plates = file.plates.map((p) => { const c = PRODS.find((x) => x.id === (p.prod || -1)); return { ...p, filaments: [{ id: 1, type: "PLA", color: c.hex, grams: p.grams, product_id: c.id, name: c }] }; });
  const meta = { sha: SHA, name: `${file.name}.gcode.3mf`, size: 18.4 * 2 ** 20, model: MODEL, nozzles: [0.4], plates };
  let entries = [], nextId = 1, busy = 0;      // busy: minutes the print started here still takes
  const add = (plate) => { const p = plates.find((x) => x.plate === plate); entries.push({ id: nextId++, sha: SHA, plate, printer: null, copies: 1, done: 0, prefer: {}, opts: {}, start_at: null, clear: null, dry_h: null, fits: [PR], why: "", held: null, name: meta.name, model: MODEL, nozzles: [0.4], plates: plates.length, grams: p.grams, minutes: p.minutes, filaments: p.filaments }); };
  if (load) plates.forEach((p) => add(p.plate)); else if (queued) add(plates[0].plate);
  // the slot an entry prints from: of the chosen filament, else of the one in the file
  const from = (e) => ams.findIndex((t) => t.spool && t.spool.product_id === (e.prefer[1] || e.filaments[0].product_id));
  // what is to be put in: into the empty slots, the last one takes the place of the black spool, which nobody needs now
  let trip = load ? plates.map((p, i) => ({ gid: i + 1, entity: `bambu:${i + 1}`, slot: NAME(i + 1), side: 0, spool: store.find((s) => s.product_id === p.filaments[0].product_id).id, out: i === 2 ? -3 : null, printing: false })) : [];
  // the AMS sees the spools: into their slots, what lay there comes out and waits to go back
  const putIn = (slots) => {
    for (const x of slots) {
      const i = +x.entity.split(":")[1], sp = store.find((s) => s.id === x.spool), out = ams[i].spool; if (!sp || sp.ams_slot) continue;
      if (out) Object.assign(out, { ams_slot: "", printer_id: "", status: "stored", needs_return: true }); ams[i] = tray(i, inAms(i, sp), sp.line, sp.hex);
    }
    Object.assign(overview, { slots: shelf(), ams: [...ams] });
  };
  // the AMS sees that this slot is empty now
  const takeOut = (entity) => {
    const i = +entity.split(":")[1], sp = ams[i].spool; if (!sp) return;
    Object.assign(sp, { ams_slot: "", printer_id: "", status: "stored", needs_return: true }); ams[i] = tray(i, null); Object.assign(overview, { slots: shelf(), ams: [...ams] });
  };
  const queue = () => {
    let at = busy;
    const es = entries.map((e) => { const n = Math.max(1, e.copies - e.done), v = { ...e, printer_now: PR, start_in: at, end_in: at + n * e.minutes, ready: null }, g = from(e); if (g >= 0) v.at = { 1: { gid: g, name: NAME(g), have: ams[g].spool.remain_pct * 10 } }; if (e.start_at) return v; if (!at && (g >= 0 || !load)) v.ready = PR; at += n * e.minutes; return v; });
    const put = trip.filter((x) => !store.find((s) => s.id === x.spool).ams_slot); return { entries: es, load: put.length ? [{ printer: PR, prints: put.length, put, until: 0 }] : [], printers: [{ id: PR, name: MODEL, model: MODEL, nozzles: [0.4], online: true, busy: busy > 0, idle_in: busy, sending: null, starting: false, module: false }] };
  };
  const slots = () => ams.filter((t) => t.occupied).map((t) => ({ gid: ams.indexOf(t), name: t.name, type: t.type, label: t.type, color: t.color, fid: "", product_id: t.spool?.product_id ?? null, have_g: t.spool ? t.spool.remain_pct * 10 : undefined, slack: 0, low: false, weighed: true, same: [] }));
  const plan = () => ({ ...meta, printers: [{ id: PR, name: MODEL, model: MODEL, why: busy ? "Not while the printer is printing" : "", mark: "1", auto: false, slots: slots() }], last: {} });
  // the hours a drying needs, and the AMS that does it (planned.dry_units)
  const dries = { can: true, units: [{ name: "AMS 1", temp: 45, hours: 8 }], why: "", problem: null };
  const change = (e, b) => {
    if ("start_at" in b) Object.assign(e, b.start_at == null ? { start_at: null, dry: null, dry_h: null, clear: null, printer: null }
      : { start_at: b.start_at, printer: PR, clear: !!b.clear, dry_h: b.dry || null, dry: b.dry ? { from: b.start_at - b.dry * HOUR - 600, hours: b.dry } : null });
    if (b.clear === true) e.clear = true; if (b.copies) e.copies = b.copies; if ("printer" in b) e.printer = b.printer; if (b.prefer) e.prefer = b.prefer; if (b.opts) e.opts = b.opts;
  };
  async function answer(path, method, body) {
    const [p, query] = path.split("?"), at = p.match(/^api\/queue\/(\d+)(\/drying)?$/), e = at && entries.find((x) => x.id === +at[1]);
    if (p === "api/queue" && method === "GET") return queue();
    if (p === `api/archive/${SHA}/plan`) return plan();
    if (p === "api/ams/assign" && method === "GET") { const t = ams.find((x) => x.entity === new URLSearchParams(query).get("entity")); return { tray: t, printing: false, spools: store.filter((s) => !s.ams_slot).map((s) => ({ ...s, same: true, chip: false, reserve: false })) }; }
    if (p === "api/insights") return insights;
    if (method === "GET" && !at) return undefined;
    await wait(180);
    if (at && !e) throw new Error(tr("No longer in the queue"));
    if (at?.[2]) return dries;
    if (e && method === "PATCH") { change(e, body); return queue(); }
    if (e && method === "DELETE") { entries = entries.filter((x) => x !== e); return queue(); }
    if (p === "api/queue/load") { if (body.in) putIn(body.slots); return { waiting: [] }; }
    const home = p.match(/^api\/spools\/(-\d+)\/return$/); if (home) { const sp = store.find((s) => s.id === +home[1]); sp.needs_return = false; Object.assign(overview, { slots: shelf() }); return sp; }
    if (p === "api/queue/order") { entries.sort((a, b) => body.ids.indexOf(a.id) - body.ids.indexOf(b.id)); return queue(); }
    if (p === "api/queue") { for (const n of body.plates || [body.plate]) add(n); return queue(); }
    if (p === `api/archive/${SHA}` && method === "PATCH") { meta.name = `${String(body.name).trim()}.gcode.3mf`; entries.forEach((x) => { x.name = meta.name; }); return { name: meta.name }; }
    if (p === "api/ams/assign") {      // the printer takes over what the spool is made of a moment later (rpAssign waits for it)
      const i = ams.findIndex((t) => t.entity === body.entity), sp = inAms(i, store.find((x) => x.id === body.spool_id)); await wait(500);
      ams[i] = tray(i, sp, sp.line, sp.hex); Object.assign(overview, { slots: shelf(), ams: [...ams] }); return sp;
    }
    if (p === `api/archive/${SHA}/print`) {      // no printer is told: the entry goes, and its time runs in the example
      await wait(1100); const x = entries.find((y) => y.id === body.queue), pl = plates.find((y) => y.plate === body.plate); busy = pl.minutes;
      if (x) { x.done++; if (x.done >= x.copies) entries = entries.filter((y) => y !== x); } return {};
    }
    return undefined;
  }
  const shelf = () => store.map((s) => ({ id: s.slot_id, kind: "cabinet", cabinet: "B", row: +s.slot_id[2], pos: +s.slot_id[4], spools: [s] }));
  const settings = { ...SET(), lan_control: true, archive: true, queue_hide: false, plan_ask: true };
  const data = { products: PRODS, insights: { shopping: { noted: [], below_min: [] } }, queueData: null, queueUps: [], vpData: { on: false }, authSt: { needed: false }, reprintAms: null,
    overview: { ...overview, settings, ams, slots: shelf(), loose: [], jobs: [], printers: [{ id: PR, name: MODEL, status: "connected" }] } };
  return { answer, data, meta, pics: { [SHA]: pics }, entries: () => entries, busy: () => busy > 0, putIn, takeOut };
}
// The window of these examples: the real card of the queue. It is drawn and tapped as on the print page: the card there gives its
// name away as long as the example is open. hint: the line below it, added: "Add print file" was tapped, closed: the window went
function demoQueue(world, { hint = "", added, closed } = {}) {
  const end = demoStage({ ...world, tag: L("Example, nothing is printed") }); if (!end) return null;
  const page = $("#pqueue"); page.id = "pqueue-page"; plateImg.own = world.pics; queueData = null;
  const win = winFrame(`orderdlg demoqueue${added ? "" : " noadd"}`, `<div id="pqueue" class="tool qcard"></div><p class="sub demohint" role="status"></p>`, { x: true, name: L("Print queue") });
  const box = win.box.querySelector("#pqueue"), say = (t) => { const el = win.box.querySelector(".demohint"); if (el.textContent !== t) { el.textContent = t; motion.run(el, [{ opacity: 0 }, { opacity: 1 }], motion.ease(300)); } };
  box.onclick = page.onclick;
  box.addEventListener("click", (e) => { if (e.target.closest(".filebtn")) { e.preventDefault(); added(); } }, true);      // no file is chosen, none is sent
  // a window above it that still fades out goes at once: its wheels may still turn, and ask a queue that is not there any more
  win.then(() => { document.querySelectorAll(".dlgwrap").forEach((w) => w._gone && w !== win.wrap && w._win.close(null, true)); closed?.(); box.id = ""; page.id = "pqueue"; end(); });
  say(hint); loadQueue();
  return { win, box, say };
}
// on a phone the sign of an example stands above the title of "Put in the spools" (demos.css): that much less room below it
const demoTop = () => (innerWidth <= 700 && document.body.classList.contains("demoing") ? 34 : 0);
