// Spools to put into the AMS for the next prints of the queue, all in one go (queueload.py)
// The row in the queue card and its window: first all of them to fetch, then the AMS in 3D, one spool after the other (the look and
// the picture are those of js/loadscene.js and css/loading.css, loaded with the first opening). It ticks itself off as soon as the
// AMS sees a spool. What the window asked for when it was opened stays until it is closed, also when the queue changes meanwhile.
const loadSpool = (id) => allSpools().find((s) => s.id === id);
const loadColor = (o) => { const cs = colsOf(o).map(cssCol); return cs.length ? `linear-gradient(90deg, ${cs.join(", ")})` : srBg(o) || "#c9c9c4"; };
const loadFor = (n) => Lp(n, "For the next print", "For the next {0} prints");
const loadTitle = (n) => Lp(n, "Load {0} spool", "Load {0} spools");
function loadRow() {
  const ls = queueData?.load || [], ids = ls.flatMap((l) => l.put.map((x) => x.spool)), sps = ids.map(loadSpool).filter(Boolean);
  if (!sps.length || sps.length < ids.length) return "";       // the storage is not loaded yet
  return `<button type="button" class="loadrow" data-loadopen><span class="ldrolls" aria-hidden="true">${sps.slice(0, 4).map((s) => `<i style="--c:${loadColor(s)}"></i>`).join("")}</span>
    <span class="grow"><b>${esc(loadTitle(sps.length))}</b><span class="sub">${esc(loadFor(ls.reduce((n, l) => n + l.prints, 0)))}</span></span>${CHEV}</button>`;
}
let loadWin = null;
const loadMe = Math.random().toString(36).slice(2);      // this page: closing its window leaves that of another device alone
const loadIn = (x) => { const s = loadSpool(x.spool); return !!s?.ams_slot && (s.printer_id || "p1") === x.printer; };
const loadBody = (xs) => xs.map(({ printer, entity, spool }) => ({ printer, entity, spool }));
const loadTell = () => api("api/queue/load", { method: "POST", body: { slots: loadBody(loadGoes().filter((x) => !x.in)), win: loadMe } }).catch(() => 0);
const loadTrays = () => { const ps = loadWin.pids; return (overview?.ams || []).filter((t) => ps.includes(t.printer) && /^bambu:\d+$/.test(t.entity)).sort((a, b) => ps.indexOf(a.printer) - ps.indexOf(b.printer)); };
const loadGid = (x) => loadWin.pids.indexOf(x.printer) * 1000 + +String(x.entity).split(":")[1];      // the picture numbers the slots of all printers
const loadTray = (x) => loadTrays().find((t) => t.printer === x.printer && t.entity === x.entity);
const loadName = (s) => (s ? `${s.line} ${cname(s)}` : "");
// another color than in the file, the closest there is: said, else one looks for the mistake
const loadInstead = (x) => { const s = loadSpool(x.spool), p = s && x.for && qFileProduct(x.for); return p && p.id !== s.product_id ? L("instead of {0}", `${p.line} ${cname(p)}`) : ""; };
const loadNb = (s) => unbroken(s).replace(/ /g, "\u00a0");
// where each one goes: one that went into another slot than planned stands there, the one planned for that slot takes its place
function loadGoes() {
  const ts = overview?.ams || [], out = loadWin.put.map((x) => {
    const s = loadIn(x) && loadSpool(x.spool), t = s && ts.find((y) => y.printer === x.printer && y.name === s.ams_slot); return { ...x, ...(t ? { entity: t.entity, was: x.entity } : {}), in: !!s };
  });
  for (const x of out.filter((y) => y.in && y.was !== y.entity)) {
    const y = out.find((z) => !z.in && z.printer === x.printer && z.entity === x.entity); if (y) y.entity = x.was;
  }
  return out;
}
// the spool that is to go still has its filament in the nozzle, the AMS holds on to it: unload it first ("stuck"), the printer is at it ("feeding"). As in the window before a print (loading.js)
const LOAD_FEED = ["The nozzle heats up", "The filament is cut", "The filament is pulled back"];
const loadMachine = (x) => (printerData?.printers || []).find((p) => p.id === x.printer), loadPrints = (p) => ["prepare", "slicing", "running", "pause"].includes(p?.state);
const loadAsks = (p) => (p?.messages || []).find((m) => m.answers?.length) || null;      // what the printer wants to know meanwhile
function loadHeld(x, t) {
  const c = loadWin, g = loadGid(x), p = loadMachine(x), f = p?.feeding || null, u = c.unload[g]; if (loadPrints(p) || u?.past || !(t.loaded || u && f && !f.load)) return "";
  if (f && !f.load) (c.unload[g] ||= { at: Date.now() }).seen = Date.now();      // also started at the printer
  const v = c.unload[g]; if (f) return "feeding"; if (v && !v.failed && loadAsks(p)) { v.seen = Date.now(); return "feeding"; } if (!v || v.failed) return "stuck";
  if (Date.now() - (v.seen || v.at) < (v.seen ? 8000 : 25000)) return "feeding"; v.failed = true; return "stuck";      // the printer did not react, or it is over and the filament is still there
}
// what is to be done for this one: the slot still prints ("busy"), another spool is to go ("out"; before that: loadHeld), it goes "in", the printer reads it, or does not know it ("ask")
function loadStage(x) {
  const c = loadWin, t = loadTray(x), g = loadGid(x); if (!t || isEmptyTray(t)) return t && Date.now() - (c.swap[x.spool] || 0) < 45000 ? "reading" : "in";
  if (!loadPrints(loadMachine(x))) x.printing = false;      // that print is over: the next one may take other slots
  if ((x.printing || t.active) && loadPrints(loadMachine(x)) && !c.out[g] && (t.spool?.id ?? null) === (x.out ?? null)) return "busy";      // of several colors also one that is not in the nozzle just now
  if (Date.now() - (c.swap[x.spool] || 0) < 45000) return "reading";      // out and in at once: the AMS takes a moment to see it
  if (c.out[g]) return "in";
  return t.spool || !c.came[g] ? t.reading ? "reading" : loadHeld(x, t) || "out" : t.reading || Date.now() - c.came[g] < 12000 ? "reading" : "ask";
}
async function openLoad() {
  if (loadWin || !queueData?.load?.length || !await loadPart("loading") || loadWin) return;
  const ls = queueData?.load || []; if (!ls.length) return;
  const c = loadWin = { prints: ls.reduce((n, l) => n + l.prints, 0), pids: ls.map((l) => l.printer), out: {}, came: {}, swap: {}, told: {}, unload: {}, lain: {}, fresh: {}, strangers: {}, olds: {}, later: [], tall: [0, 0], back: new Set(), at: null, flash: null, note: "", shown: "",
    put: ls.flatMap((l) => l.put.map((x) => ({ ...x, printer: l.printer, until: x.printing && l.until ? (queueData.at || Date.now()) + l.until * 6e4 : 0 }))) };
  c.begun = c.put.length < 2; c.done = new Set(loadGoes().filter((x) => x.in).map((x) => x.spool));
  const name = L("Put in the spools"), w = c.win = winFrame("loaddlg loadqueue", `<div class="ldhalo" aria-hidden="true"></div><canvas aria-hidden="true"></canvas><div class="ldtags" aria-hidden="true"></div><div class="ldflat"></div>
    <div class="ldtop"><button type="button" class="ldpill srglass" data-ox aria-label="${esc(L("Close"))}">${icoSvg("x")}<span>${esc(name)}</span></button></div>
    <div class="ldmode srglass" role="group" aria-label="${esc(L("View"))}"><i></i><button type="button" data-ldview="3d">3D</button><button type="button" data-ldview="2d">2D</button></div>
    <div class="ldcard srglass"><div class="lddots"></div><div class="ldbody" aria-live="polite"></div></div>`, { layer: "loadwrap", back: true, name });
  const cv = w.box.querySelector("canvas"), card = w.box.querySelector(".ldcard");
  c.outs = [...new Set(c.put.map((x) => x.out).filter(Boolean))];
  // two views as in the window before a print (loading.js), with the same choice kept on this device. The 3D is built only when it is shown
  c.flat = Loading.flat(w.box.querySelector(".ldflat")); c.two = pref("loadView", "3d") === "2d";
  const build = () => { try { c.scene = Loading.scene(cv); } catch (e) { console.warn(e); } if (c.scene) { c.scene.tags = loadPlace; c.scene.day(!isDark(), true); } else { c.two = true; cv.remove(); w.box.querySelector(".ldmode").remove(); } };
  const face = () => { w.box.classList.toggle("flat", c.two); c.scene?.sleep(c.two); for (const b of w.box.querySelectorAll("[data-ldview]")) b.setAttribute("aria-pressed", String((b.dataset.ldview === "2d") === c.two)); };
  const view = (v) => { if (c.two === (v === "2d")) return; c.two = v === "2d"; if (!document.body.classList.contains("demoing")) setPref("loadView", v); if (!c.two && !c.scene) build(); face(); w.box.style.cursor = ""; loadRoom(); loadDraw(); };
  if (!c.two) build(); face();
  const sized = new ResizeObserver(loadRoom), theme = new MutationObserver(() => c.scene?.day(!isDark())), seen = () => { if (!document.hidden) { c.scene?.wake(); loadDraw(); } };
  sized.observe(w.box); sized.observe(card); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); document.addEventListener("visibilitychange", seen);
  loadDraw(); loadTell();
  c.tick = [setInterval(loadTell, 60000), setInterval(loadDraw, 4000)];       // the slots go on waiting while it is open, and a print that ends frees one
  w.gone = () => c.scene?.stop();
  w.then(() => { c.tick.forEach(clearInterval); clearTimeout(c.next); clearTimeout(c.look); sized.disconnect(); theme.disconnect(); document.removeEventListener("visibilitychange", seen); loadWin = null;
    api("api/queue/load", { method: "POST", body: { slots: [], win: loadMe } }).catch(() => 0); loadQueue(); });
  // the slot of another one tapped in the picture: that one comes first
  const under = (e) => { if (!c.begun || !c.at && !c.rest || c.flash || e.target.closest(".ldcard, .ldtop, .ldmode")) return null; const r = w.box.getBoundingClientRect(), bar = e.target.closest(".ldbar"), g = c.two ? bar && +bar.dataset.gid : c.scene.hit(e.clientX - r.left, e.clientY - r.top); return g == null ? null : loadGoes().find((x) => !x.in && loadGid(x) === g && x.spool !== c.at) || null; };
  w.box.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse" && !c.two) { const x = under(e); w.box.style.cursor = x ? "pointer" : ""; c.scene?.hover(x ? loadGid(x) : null); } });
  // the second tap of a double tap meets the buttons of the next step, which nobody has read yet (c.drawn)
  w.box.addEventListener("click", (e) => {
    const v = e.target.closest("[data-ldview]"); if (v) return view(v.dataset.ldview);
    const x = under(e); if (x) { c.rest = false; c.at = c.pick = x.spool; c.note = ""; return loadDraw(); }
    const back = e.target.closest("[data-ldback]"), b = e.target.closest("[data-ld]");
    if (back) { const s = loadSpool(+back.dataset.ldback); back.disabled = true; back.classList.add("on"); if (s) back.querySelector(".grow").innerHTML = loadBack(s, true); return orSay(api(`api/spools/${back.dataset.ldback}/return`, { method: "POST" }).then(refresh, (err) => { back.disabled = false; back.classList.remove("on"); if (s) back.querySelector(".grow").innerHTML = loadBack(s); throw err; })); }
    if (!b || b.disabled || e.detail && performance.now() - c.drawn < 350) return; const now = loadGoes().find((y) => y.spool === c.at), t = now && loadTray(now);
    if (b.dataset.ld === "close") return w.close();
    if (b.dataset.ld === "in") { delete c.swap[c.at]; return loadSay([c.at]); }
    if (b.dataset.ld === "swap" && t) { c.out[loadGid(t)] = true; c.told[c.at] = 1; c.note = ""; if (isExt(t)) return loadSay([c.at]); c.swap[c.at] = Date.now(); }
    if (b.dataset.ld === "unload" && t) {
      const g = loadGid(t); if (c.unload[g] && !c.unload[g].failed) return; const u = c.unload[g] = { at: Date.now() }; c.note = "";
      ctl(t.printer, "unload", { entity: t.entity }).catch((err) => { Object.assign(u, { failed: true, why: tr(err.message) }); if (loadWin === c) loadDraw(); });
    }
    if (b.dataset.ld === "past" && t && c.unload[loadGid(t)]) c.unload[loadGid(t)].past = true;
    if (b.dataset.ld === "go") c.begun = true;
    if (b.dataset.ld === "later") { c.later = [...c.later.filter((id) => id !== c.at), c.at]; c.at = c.pick = null; c.note = ""; c.rest = loadGoes().every((y) => y.in || c.later.includes(y.spool) || !loadSpool(y.spool) || loadStage(y) === "busy"); }
    if (b.dataset.ld === "on") { c.rest = false; c.later = []; }
    if (b.dataset.ld === "out" && t) { if (!isExt(t) && t.occupied === true) { c.note = L("The AMS still sees a spool there. Pull it all the way out."); c.early = true; } else { c.out[loadGid(t)] = true; c.note = ""; } }
    loadDraw();
  });
}
// a spool held to the reader while the window is open: it answers and goes to that spool, its card would open behind it
function loadScanned(r) {
  const c = loadWin, sp = r.spool; if (!sp) { toast(L("PixxelSpool does not know this spool yet. Close this window to add it.")); return false; }
  const goes = loadGoes().filter((y) => loadSpool(y.spool)), same = (y) => loadSpool(y.spool).product_id === sp.product_id, x = goes.find((y) => y.spool === sp.id) || goes.find((y) => !y.in && same(y)) || goes.find(same), t = x && loadTray(x), at = t ? traySlot(t.name, t.printer) : "";
  if (!x || x.in || c.flash || c.busy) { if (!c.busy) { c.note = ""; loadDraw(); } beep(!!x); toast(!x ? L("{0} is not needed for the next prints.", loadName(sp)) : x.in ? L("{0} is in {1} already.", loadName(sp), at) : L("This is the right one for {0}.", at)); return true; }
  $("#toast").hidden = true; c.begun = true; c.rest = c.early = false; c.at = c.pick = x.spool; c.now = `${x.spool} ${loadStage(x)}`; c.note = L("This is the right one for {0}.", at); loadDraw(); return true;
}
async function loadSay(ids) {
  const c = loadWin; if (!c || c.busy) return;
  c.busy = true; c.win.box.querySelectorAll("[data-ld]").forEach((b) => { b.disabled = true; });
  try {
    const all = loadGoes().filter((x) => !x.in), d = await api("api/queue/load", { method: "POST", body: { slots: loadBody(all.filter((x) => ids.includes(x.spool))), in: true, win: loadMe } });
    await refresh(); if (loadWin !== c) return;
    const miss = d.waiting.length && loadGoes().find((x) => !x.in && d.waiting.includes(x.spool)); c.note = miss ? loadMiss(miss) : ""; if (miss) { beep(false); c.told[miss.spool] = 1; }
    loadTell();
  } catch (e) { toast(tr(e.message)); }
  finally { if (loadWin === c) { c.busy = false; c.win.box.querySelectorAll("[data-ld]").forEach((b) => { b.disabled = false; }); loadDraw(); } }
}
// said to be in, but it is not: what the AMS says about that slot
function loadMiss(x) {
  const t = loadTray(x), o = t && srRoll(t), at = t && traySlot(t.name, t.printer);
  if (!t || t.spool?.id === x.spool) return L("Not detected yet: {0}", cname(loadSpool(x.spool)));
  return o ? L("{0} holds another spool: {1}", at, t.spool ? cname(t.spool) : t.match ? cname(t.match) : t.type || "?") : L("The printer says {0} is still empty.", at);
}

// ------------------------------------------------------------ the picture
function loadUnits() {      // printer by printer, the ones at the left nozzle to the left; a holder beside the printer only when it is needed
  const c = loadWin, goes = loadGoes(), by = new Map();
  for (const t of loadTrays()) if (!isExt(t) || goes.some((x) => loadGid(x) === loadGid(t))) { const k = `${t.printer} ${isExt(t) ? t.name : unitOf(t)}`; by.set(k, [...(by.get(k) || []), t]); }
  return [...by.values()].map((ts) => { const t = ts[0], ext = isExt(t), gids = ts.map(loadGid);
    return { p: c.pids.indexOf(t.printer), ext, open: ext || t.kind === "lite", side: goes.find((x) => gids.includes(loadGid(x)) && x.side)?.side || 0, slots: gids.map((gid) => ({ gid })),
      name: [c.pids.length > 1 ? t.printer_name : by.size === 1 ? prnName(t.printer) : "", ext ? traySlot(t.name, t.printer) : traySlot(t.name, t.printer).split(" · ")[0]].filter(Boolean).join(" · ") }; })
    .sort((a, b) => a.p - b.p || (a.side || 1.5) - (b.side || 1.5) || a.ext - b.ext);
}
const loadLook = (s, t) => s ? { key: "s" + s.id, dark: pageHeat(s), hex: colsOf(s)[0] || s.hex, hex2: colsOf(s)[1], fill: (restOf(s)?.pct ?? 100) / 100 } : { key: `t${t.printer}${t.entity}${t.color}${t.tray_uuid || ""}`, dark: pageHeat(t), hex: (t.color || "").slice(0, 7), fill: t.remain >= 0 ? t.remain / 100 : 1 };
function loadPlace() {      // the signs with the names float before the housings
  const c = loadWin; if (!c?.scene) return;
  for (const e of c.win.box.querySelector(".ldtags").children) { const q = c.scene.at(e.dataset.unit, "unit"); if (!q) continue; e.full ||= e.offsetWidth; e.classList.toggle("short", q.wide < e.full); e.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px) translate(-50%,-50%)`; }
  const h = c.scene.halo(), el = c.win.box.querySelector(".ldhalo"); el.classList.toggle("on", !!h); if (h) el.style.transform = `translate(${h.x.toFixed(1)}px,${h.y.toFixed(1)}px) scale(${Math.min(1.3, h.cm / 9.5).toFixed(3)})`;
}
// the picture fills what the card leaves free: beside it when the window is low. While the steps change it stays where it is, the highest card counts
function loadRoom() {
  const c = loadWin; if (!c) return;
  const W = c.win.box.clientWidth, H = c.win.box.clientHeight, card = c.win.box.querySelector(".ldcard"), r = card.getBoundingClientRect(), b = c.win.box.getBoundingClientRect(), k = `${W}x${H}${!!c.step}`;
  const beside = r.left - b.left > W * 0.4, top = 76 + demoTop();
  c.tall = [k, Math.max(c.tall[0] === k ? c.tall[1] : 0, Math.min(c.step ? H - top - 90 : H * 0.62, b.bottom - r.bottom + (c.high && card.getAnimations().length ? c.high : r.height)))];      // while it finds its new height, that one counts
  Object.assign(c.flat.pad, beside ? { l: 0, r: W - (r.left - b.left), t: 76, b: 14 } : { l: 0, r: 0, t: top, b: c.tall[1] + 16 }); c.flat.fit(); if (!c.scene) return;
  Object.assign(c.scene.pad, beside ? { l: 0, r: W - (r.left - b.left), t: 48, b: 26 } : { l: 0, r: 0, t: top - 4, b: c.tall[1] + 28 }); c.scene.wake();
}
function loadScene(goes, x, what) {
  const c = loadWin, slots = {}, mark = {}, box = c.win.box, all = !x || !c.begun, no = (u, i) => (u.slots.length > 1 ? i + 1 : "");
  c.units = loadUnits();
  for (const t of loadTrays()) { const g = loadGid(t); if (!isEmptyTray(t) && !c.out[g]) slots[g] = loadLook(t.spool, t); }
  for (const y of goes) { const g = loadGid(y); if (y.in) mark[g] = "ok"; else if (!c.begun || y.spool === x?.spool) mark[g] = "now"; }
  const g = x && loadGid(x), s = x && loadSpool(x.spool), there = x && loadTray(x), nozzle = (u) => (u.side ? ` · ${esc(L(u.side === 1 ? "left nozzle" : "right nozzle"))}` : "");
  if (!all && !x.in && s && ["reading", "ask"].includes(what)) slots[g] = loadLook(s);
  if (c.two) return loadBars(goes, x, what);
  c.scene.units(c.units);
  const tags = box.querySelector(".ldtags"), html = c.units.map((u) => `<span class="ldsign" data-unit="${u.slots[0].gid}">${esc(u.name)}${u.side ? `<i>${esc(L(u.side === 1 ? "left nozzle" : "right nozzle"))}</i>` : ""}</span>`).join(""); if (c.signs !== html) { c.signs = html; tags.innerHTML = html; }
  c.scene.show({ slots, air: !all && what === "in" && there && s ? { gid: g, look: loadLook(s) } : null, lift: !all && what === "out" ? g : null, mark, eye: x ? g : undefined, all, dark: isDark() });
  loadPlace();
}

// the quiet view (loadflat.js): the slots as bars in the colors of their spools. Those still to do can be tapped, as in the picture
function loadBars(goes, x, what) {
  const c = loadWin, ts = loadTrays();
  c.flat.draw(c.units.map((u) => ({ name: u.name, at: u.side ? L(u.side === 1 ? "left nozzle" : "right nozzle") : "", slots: u.slots.map(({ gid }, i) => {
    const t = ts.find((y) => loadGid(y) === gid), y = goes.find((z) => loadGid(z) === gid), on = c.begun && !!y && y.spool === x?.spool, there = !isEmptyTray(t) && !c.out[gid] ? t.spool || t : null;
    const now = !y || y.in ? "" : on ? what : c.begun ? "" : loadStage(y), state = y?.in ? "ok" : { in: "in", out: "out", stuck: "stuck", feeding: "read", reading: "read" }[now] || "", roll = y && ["in", "reading", "ask"].includes(now) ? loadSpool(y.spool) : there;
    const rest = !roll ? null : roll === t ? (t.remain >= 0 ? t.remain : null) : restOf(roll)?.pct ?? null, name = !roll ? L("free") : roll === t ? t.type || "?" : cname(roll);
    return { gid, no: u.slots.length > 1 ? String(i + 1) : "", roll, pct: rest, state, name, label: `${traySlot(t.name, t.printer)}: ${name}${rest == null ? "" : `, ${Math.round(rest)} %`}`, on, pick: c.begun && !c.flash && !!y && !y.in, dim: c.begun && !!x && !y };
  }) })));
}

// ------------------------------------------------------------ the card
const loadWay = (a, b, first) => `<div class="ldway">${a ? `<span${first ? ' class="to"' : ""}>${esc(loadNb(a))}</span>` : ""}${a && b ? '<svg class="ldarrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 6l6 6-6 6"/></svg>' : ""}${b ? `<span${first ? "" : ' class="to"'}>${esc(loadNb(b))}</span>` : ""}</div>`;
// What to do with the spool that came out, and once it is ticked, where it is
const loadBack = (s, done) => { const at = s.slot_id && `<b>${esc(unbroken(s.slot_id))}</b>`; return at ? L(done ? "{0} is back on slot {1}" : "Put {0} back on slot {1}", esc(cname(s)), at) : esc(L(done ? "{0} is back in the storage" : "Put {0} back into the storage", cname(s))); };
const LOAD_TICK = '<svg class="ldtick" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 13l4.5 4.5L19 7.5"/></svg>';
function loadCard(goes, open, x, what) {
  const c = loadWin, go = (act, label) => `<button type="button" class="ldgo" data-ld="${act}">${esc(label)}</button>`, at = (y) => { const t = loadTray(y); return t ? traySlot(t.name, t.printer) : tr(y.slot); }, of = (y) => (c.pids.length > 1 ? loadTray(y)?.printer_name || "" : "");
  const to = (y) => [prnName(y.printer), at(y)].filter(Boolean).join(" · "), shelf = (s) => (!s?.slot_id ? "" : c.win.box.clientWidth < 430 && LANG !== "de" ? unbroken(s.slot_id) : L("Slot {0}", unbroken(s.slot_id))), when = (y) => fmtTime(new Date(y.until));
  const list = () => `<ul class="ldlist">${open.map((y) => { const s = loadSpool(y.spool), from = shelf(s); return `<li>${sw(s)}<span class="grow"><b>${esc(loadName(s))}</b><small>${esc(`${from ? from + " → " : ""}${to(y)}`)}</small>${loadInstead(y) ? `<small>${esc(loadInstead(y))}</small>` : ""}</span></li>`; }).join("")}</ul>`;
  if ((!open.length || c.rest) && !c.flash) {      // all in, or all that is left was put off: what is missing, not the first one again
    const back = c.outs.map(loadSpool).filter((s) => s && !s.ams_slot && !usedUp(s) && (s.needs_return || c.back.has(s.id))); c.back = new Set(back.map((s) => s.id));
    return `<h2>${esc(open.length ? Lp(open.length, "One filament is still missing", "{0} filaments are still missing") : L("All loaded"))}</h2><p class="sub">${esc(loadFor(c.prints))}</p>${open.length ? list() : ""}${back.length ? `<div class="ldlist">${back.map((s) => `<button type="button" class="ldback${s.needs_return ? "" : " on"}" data-ldback="${s.id}"${s.needs_return ? "" : " disabled"}>${sw(s)}<span class="grow">${loadBack(s, !s.needs_return)}</span><i class="ldcheck" aria-hidden="true">${icoSvg("tick")}</i></button>`).join("")}</div>` : ""}${go("close", L("Done"))}${open.length ? `<button type="button" class="ldlink" data-ld="on">${esc(L("Go on"))}</button>` : ""}`;
  }
  if (!c.begun) return `<h2>${esc(loadTitle(open.length))}</h2><p class="sub">${esc(loadFor(c.prints))}</p>${list()}${go("go", L("Let's go"))}`;
  const s = loadSpool(x.spool), t = loadTray(x), over = goes.length > 1 ? `<div class="ldover">${esc([L("Spool {0} of {1}", goes.filter((y) => y.spool !== x.spool && (y.in || c.later.includes(y.spool))).length + 1, goes.length), of(x)].filter(Boolean).join(" · "))}</div>` : "", head = `${over}<h2>${esc(loadName(s))}</h2>${loadInstead(x) ? `<p class="sub" style="margin:-6px 0 14px">${esc(loadInstead(x))}</p>` : ""}`;
  if (c.flash) return `${head}<p class="sub">${esc(at(x))}</p><div class="ldread done">${LOAD_TICK}<span>${esc(L("Recognized"))}</span></div>`;
  const later = open.some((y) => y.spool !== x.spool && loadStage(y) !== "busy") ? `<button type="button" class="ldlink" data-ld="later">${esc(L("Later"))}</button>` : "", say = (text) => `<p class="sub" role="status">${esc(c.note || text)}</p>`;
  if (what === "busy") return `${head}${loadWay(shelf(s), at(x))}<p class="sub">${esc(x.until > Date.now() ? L("The print still needs this slot, until about {0}.", when(x)) : L("The print still needs this slot."))}</p>${go("close", L("Close"))}`;
  if (what === "out") { const o = t.spool || t.match, n = loadName(o), wrong = t.spool && c.fresh[loadGid(x)] === t.spool.id; if (t.spool) c.olds[loadGid(x)] = t.spool; return `${over}<h2>${esc(wrong ? L("Wrong spool") : o ? L("Take out {0}", n.length < 24 ? loadNb(n) : n) : L("Take out the spool"))}</h2>${loadWay(at(x), shelf(t.spool), true)}${wrong && !c.note ? `<p class="ldwarn" role="alert">${inIcon("alert")} <span>${esc(L("This is {0}.", n))}<br>${esc(shelf(s) ? L("{0} from {1} goes in here.", loadName(s), loadNb(shelf(s))) : L("{0} goes in here.", loadName(s)))}</span></p>` : say(shelf(s) ? L("It makes room for {0} from {1}.", loadName(s), loadNb(shelf(s))) : L("It makes room for {0}.", loadName(s)))}${go("out", L("It is out"))}${c.note && c.early ? `<button type="button" class="ldlink" data-ld="swap">${esc(L("The new one is in already"))}</button>` : later}`; }
  if (what === "feeding") {
    const p = loadMachine(x), f = p?.feeding, m = loadAsks(p), n = LOAD_FEED.indexOf(f?.step), spot = `<div class="ldover">${esc([goes.length > 1 ? L("Spool {0} of {1}", goes.filter((y) => y.in).length + 1, goes.length) : "", at(x)].filter(Boolean).join(" · "))}</div>`;
    return `${spot}<h2>${esc(L(f?.load ? "Loading filament" : "Unloading filament"))}</h2>${f?.load ? "" : `<div class="ldsteps" aria-hidden="true">${[0, 1, 2].map((i) => `<i class="${n > i ? "ok" : n === i || n < 0 && !i ? "now" : ""}"></i>`).join("")}</div>`}${m ? `<p class="sub ldasks" role="status">${esc(m.text || m.code)}</p>${pmAnswers(p, m)}`
      : `<div class="ldread" role="status"><i class="ldspin"></i><span>${esc(f?.step ? tr(f.step) : L("One moment …"))}</span></div><p class="sub">${esc(L(isExt(t) ? "The printer heats up. Pull the filament out when it asks for it." : "This takes a few minutes. Then it goes on here by itself."))}</p>`}`;
  }
  if (what === "stuck") {
    const u = c.unload[loadGid(x)], can = lanCtl(x.printer), o = t.spool || t.match;
    return `${over}<h2>${esc(L("Unload first"))}</h2>${say(u ? u.why || L("The filament is still in the nozzle. Look at the printer, then try again.") : `${L("{0} is still in the nozzle. Once it is unloaded, the spool can come out.", o ? loadName(o) : L("The filament"))}${can ? "" : ` ${L("Unload it at the printer, then it goes on here by itself.")}`}`)}${can ? go("unload", L("Unload")) : ""}${u && !u.why ? `<button type="button" class="ldlink" data-ld="past">${esc(L("It is unloaded already"))}</button>` : later}`;
  }
  if (what === "reading") return `${head}<p class="sub">${esc(at(x))}</p><div class="ldread" role="status"><i class="ldspin"></i><span>${esc(L("The printer is reading the spool …"))}</span></div>`;
  if (what === "ask") return `${head}${loadWay("", at(x))}${say(L("The printer does not recognize this spool. Is it the right one?"))}${go("in", L("Yes, take it over"))}${later}`;
  const wrong = wrongPrn(s, x.printer);
  const old = c.olds[loadGid(x)], back = old && old.id !== s.id && !loadSpool(old.id)?.ams_slot && !goes.some((y) => y.spool === old.id) ? `<p class="sub">${loadBack(old)}</p>` : "";      // one way to the shelf
  return `${head}${loadWay(s.ams_slot ? amsWhere(s) : shelf(s), to(x))}${back}${wrong ? `<p class="ldwarn" role="alert">${inIcon("alert")} ${esc(wrong)}</p>` : say(t && isExt(t) ? L("The holder has no sensor: tap when it hangs there.") : L("It ticks itself off as soon as the printer recognizes it."))}${go("in", L("It is in"))}${later}`;
}
// a spool put in while the window is open that is not the one it asks for. Another one of the same filament is as good: from then on it is the one
function loadOther() {
  const c = loadWin;
  for (const t of loadTrays()) {
    const id = c.fresh[loadGid(t)]; if (!id || t.spool?.id !== id || t.reading || c.put.some((x) => x.spool === id)) continue;
    const p = t.spool.product_id, x = p && c.put.filter((y) => !loadIn(y) && y.printer === t.printer && loadSpool(y.spool)?.product_id === p && (!y.side || y.entity === t.entity)).sort((a, b) => (b.entity === t.entity) - (a.entity === t.entity))[0];
    if (x) { if (c.at === x.spool) c.at = id; if (c.pick === x.spool) c.pick = id; c.later = c.later.filter((y) => y !== x.spool); x.spool = id; loadTell(); }
    else if (c.strangers[loadGid(t)] !== id) { c.strangers[loadGid(t)] = id; beep(false); return loadGoes().some((y) => !y.in && loadGid(y) === loadGid(t)) ? "" : L("{0} is not needed for the next prints.", loadName(t.spool)); }
  }
  return "";
}
async function loadDraw() {
  const c = loadWin; if (!c?.win.box.isConnected) return;
  for (const t of loadTrays()) { const g = loadGid(t); if (!t.loaded && !loadMachine(t)?.feeding) delete c.unload[g]; if (isEmptyTray(t)) { c.came[g] = 0; delete c.out[g]; delete c.strangers[g]; } else if (c.came[g] === 0 || c.lain[g] && !t.spool && !isExt(t)) c.came[g] = Date.now(); if (!t.spool) delete c.fresh[g]; else if (c.came[g] || c.lain[g] && c.lain[g] !== t.spool.id) c.fresh[g] = t.spool.id; c.lain[g] = t.spool?.id || 0; }      // out and in while nobody looked: who was known there is gone
  const stray = loadOther(), goes = loadGoes().filter((x) => loadSpool(x.spool)), open = goes.filter((x) => !x.in), news = goes.filter((x) => x.in && !c.done.has(x.spool));
  for (const x of goes) if (x.in) delete c.out[loadGid(x)];      // swapped so quickly that the AMS never said the slot was empty: what lies there now is the new one
  for (const x of news) c.done.add(x.spool); if (news.length) beep("place");
  if (!c.flash && c.begun && news.some((x) => x.spool === c.at)) { c.flash = c.at; c.note = ""; c.next = setTimeout(() => { c.flash = c.at = c.pick = null; loadDraw(); }, 1500); }      // said for a moment, then the next one
  if (!c.flash) {      // the one in question stays; those whose slot still prints come last
    const last = (x) => (loadStage(x) === "busy" ? 1000 : 0) + c.later.indexOf(x.spool) + 1, next = open.slice().sort((a, b) => last(a) - last(b))[0], was = open.find((x) => x.spool === c.at);
    const at = (was && (c.pick === was.spool || loadStage(was) !== "busy") ? was : c.rest ? null : next)?.spool ?? null; if (at !== c.at) c.note = ""; c.at = at;
  }
  // said to lie there before the AMS saw it: told now, not asked again
  const said = !c.busy && open.find((y) => { const t = c.told[y.spool] && !amsTag(loadSpool(y.spool)) && loadTray(y); return t && !isExt(t) && !isEmptyTray(t) && !t.spool && !t.reading; }); if (said) { delete c.told[said.spool]; return loadSay([said.spool]); }
  const x = goes.find((y) => y.spool === c.at), what = x && !x.in ? loadStage(x) : "", now = `${c.at} ${what}`; if (now !== c.now) { if (c.now && c.now.split(" ")[1] !== "ask") c.note = ""; c.now = now; }
  if (stray) c.note = stray;
  clearTimeout(c.look); if (what === "feeding") c.look = setTimeout(async () => { await loadPrinter(); await refresh(); if (loadWin === c) loadDraw(); }, 1500);      // where the printer is, sooner than the usual look
  if (what === "feeding") c.fed = true; else if (c.fed) { c.fed = false; beep(what === "stuck" ? false : "place"); }      // done: heard also when nobody looks
  loadScene(goes, x, what);
  const box = c.win.box, card = box.querySelector(".ldcard"), body = box.querySelector(".ldbody"), h = loadCard(goes, open, x, what);
  patchHtml(box.querySelector(".lddots"), c.begun && goes.length > 1 ? goes.map((y) => `<span class="lddot${y.in ? " ok" : y.spool === c.at ? " now" : ""}" data-k="${y.spool}" title="${esc(loadName(loadSpool(y.spool)))}">${sw(loadSpool(y.spool))}${LOAD_TICK}</span>`).join("") : "");
  if (h === c.shown) return;
  // in one movement: the old text goes, the card finds its new height, the new text comes
  const old = c.shown, from = card.offsetHeight, had = body.contains(document.activeElement); c.shown = h;
  if (old && !calmOn()) { body.classList.add("swap"); await new Promise((r) => setTimeout(r, 130)); if (loadWin !== c || c.shown !== h) return; }
  body.innerHTML = h; c.drawn = performance.now(); c.step = !!c.at && c.begun; body.classList.remove("swap"); card.scrollTop = 0; const to = c.high = card.offsetHeight; if (old && !calmOn() && Math.abs(to - from) > 2) motion.run(card, [{ height: `${from}px` }, { height: `${to}px` }], motion.S.open);
  loadRoom(); if (had || !old) body.querySelector(".ldgo")?.focus({ preventScroll: true, focusVisible: false });
}
