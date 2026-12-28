// Spools to put into the AMS for the next prints of the queue, all in one go (queueload.py)
// The row in the queue card and its window: the AMS as it is to look. What stays is pale, what goes in stands in its color with a
// ring, below it where it lies. It ticks itself off as soon as the AMS sees a spool. What the window asked for when it was opened
// stays until it is closed, also when the queue changes meanwhile.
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
function openLoad() {
  const ls = queueData?.load || []; if (!ls.length || loadWin) return;
  const c = loadWin = { prints: ls.reduce((n, l) => n + l.prints, 0), said: null, busy: false, was: null,
    put: ls.flatMap((l) => l.put.map((x) => ({ ...x, printer: l.printer, from: loadSpool(x.spool)?.slot_id || "", until: x.printing && l.until ? (queueData.at || Date.now()) + l.until * 6e4 : 0 }))) };
  const w = c.win = winFrame("loaddlg", '<div class="ldbody"></div>', { x: true, back: true, name: loadTitle(c.put.length) });
  c.outs = [...new Set(c.put.map((x) => x.out).filter(Boolean))];
  loadDraw(); loadTell();
  c.tick = setInterval(loadTell, 60000);       // the slots go on waiting while it is open
  w.gone = () => 0;
  w.then(() => { clearInterval(c.tick); loadWin = null; api("api/queue/load", { method: "POST", body: { slots: [], win: loadMe } }).catch(() => 0); loadQueue(); });
  w.box.onclick = (e) => {
    const slot = e.target.closest("[data-ldslot]"), back = e.target.closest("[data-ldback]");
    if (slot) return loadSay([+slot.dataset.ldslot]);
    if (back) { back.disabled = true; back.classList.add("on"); return orSay(api(`api/spools/${back.dataset.ldback}/return`, { method: "POST" }).then(refresh)); }
    if (e.target.closest("[data-ldgo]")) { const open = loadOpen(); return open.length ? loadSay(open.map((x) => x.spool)) : w.close(); }
  };
}
const loadIn = (x) => { const s = loadSpool(x.spool); return !!s?.ams_slot && (s.printer_id || "p1") === x.printer; };
const loadOpen = () => loadWin.put.filter((x) => !loadIn(x));
const loadBody = (xs) => xs.map(({ printer, entity, spool }) => ({ printer, entity, spool }));
const loadTell = () => api("api/queue/load", { method: "POST", body: { slots: loadBody(loadGoes().filter((x) => !x.in)), win: loadMe } }).catch(() => 0);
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
async function loadSay(ids) {
  const c = loadWin; if (!c || c.busy) return;
  c.busy = true; loadDraw();
  try {
    const all = loadGoes().filter((x) => !x.in), d = await api("api/queue/load", { method: "POST", body: { slots: loadBody(all.filter((x) => ids.includes(x.spool))), in: true, win: loadMe } });
    await refresh(); if (loadWin !== c) return;
    c.said = d.waiting.length ? d.waiting : null;
    loadTell();
  } catch (e) { toast(tr(e.message)); }
  finally { if (loadWin === c) { c.busy = false; loadDraw(); const m = c.win.box.querySelector(".ldmiss"); if (m && !calmOn()) m.animate([0, -5, 5, -3, 3, 0].map((x) => ({ translate: `${x}px 0` })), 340); } }
}
// said to be in, but it is not: what the AMS says about that slot
function loadMiss(x) {
  const t = (overview?.ams || []).find((y) => y.printer === x.printer && y.entity === x.entity), o = t && srRoll(t), at = t && traySlot(t.name, t.printer);
  if (!t || t.spool?.id === x.spool) return L("Not detected yet: {0}", cname(loadSpool(x.spool)));
  return o ? L("{0} holds another spool: {1}", at, t.spool ? cname(t.spool) : t.match ? cname(t.match) : t.type || "?") : L("The printer says {0} is still empty.", at);
}
function loadSlot(t, x, kind, many, all) {
  const s = x && loadSpool(x.spool), o = s || srRoll(t), rest = s || t.spool ? restOf(s || t.spool) : null, pct = !o ? 0 : rest ? rest.pct ?? 100 : t.remain >= 0 ? t.remain : 100;
  const now = x && !x.in && x.until > Date.now() && t.active !== false && srRoll(t) && t.spool?.id === x.out, no = kind === "lite" ? pageNo(t) : "";
  const name = !o ? L("free") : s || t.spool ? cname(s || t.spool) : t.match ? cname(t.match) : t.type || "?", solo = !many;
  const bar = `<span class="ldbar">${s ? `<i class="t" style="background:${loadColor(o)}"></i>` : ""}${o ? `<i style="height:${Math.max(5, Math.round(pct))}%;background:${loadColor(o)}"></i>` : ""}${no ? `<em${o && pct > 45 && (all || x && !now) ? ` style="${textOnSp(o.hex ? o : { hex: String(o.color || "#888888").slice(0, 7) })}"` : ""}>${no}</em>` : ""}${
    now ? `<span class="ldclock">${icoSvg("clock")}${esc(fmtTime(new Date(x.until)))}</span>` : ""}</span>${x?.in ? `<svg class="ldok" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="M5.5 10.2l3 3.2 6-6.4"/></svg>` : ""}`;
  const text = `<span class="ldtext"><b>${esc(solo && s ? `${s.line} ${name}` : name)}</b>${x && !x.in && x.from ? `<span class="ldfrom">${esc(L("from {0}", x.from))}</span>` : ""}</span>`;
  const cls = `ldslot${x ? x.in ? " in" : now ? " busy" : " open" : ""}`, say = `${traySlot(t.name, t.printer)}: ${name}${x && !x.in && x.from ? `, ${L("from {0}", x.from)}` : ""}`;
  return x && !x.in ? `<button type="button" class="${cls}" data-ldslot="${x.spool}" data-k="${esc(t.printer + t.entity)}" aria-label="${esc(`${say}. ${L("Loaded")}`)}"><span class="ldwrap">${bar}</span>${text}</button>`
    : `<div class="${cls}" data-k="${esc(t.printer + t.entity)}"><span class="ldwrap">${bar}</span>${text}</div>`;
}
function loadDraw() {
  const c = loadWin; if (!c?.win.box.isConnected) return;
  const goes = loadGoes(), open = goes.filter((x) => !x.in), ps = [...new Set(goes.map((x) => x.printer))], trays = (overview?.ams || []);
  const units = ps.flatMap((pid) => {
    const mine = trays.filter((t) => t.printer === pid), key = (t) => (isExt(t) ? t.name : unitOf(t)), many = new Set(mine.filter((t) => !isExt(t)).map(unitOf)).size > 1;
    return [...new Set(mine.filter((t) => goes.some((x) => x.printer === pid && (x.entity === t.entity || x.was === t.entity))).map(key))].map((u) => {
      const ts = mine.filter((t) => key(t) === u), ext = isExt(ts[0]), kind = ext ? "ext" : ts[0].kind || "ams", own = goes.find((x) => ts.some((t) => t.entity === x.entity && x.printer === pid));
      const name = [ps.length > 1 ? ts[0].printer_name || mine[0].printer_name : "", ext ? traySlot(u, pid) : many ? tr(u) : PAGE_KIND[kind] || tr(u), !ext && own?.side ? L(own.side === 1 ? "left nozzle" : "right nozzle") : ""].filter(Boolean).join(" · ");
      const at = (t) => loadSlot(t, goes.find((x) => x.printer === pid && x.entity === t.entity), kind, ts.length > 1, !open.length), list = kind === "lite" && ts.length === 4 ? [0, 3, 1, 2].map((i) => ts[i]) : ts;
      return `<section class="ldunit${ts.length === 1 ? " one" : ""}${kind === "lite" && ts.length === 4 ? " lite" : ""}" data-k="${esc(pid + u)}"><h4>${esc(name)}</h4><div class="ldbars">${list.map(at).join("")}</div></section>`;
    });
  });
  const back = c.outs.map(loadSpool).filter((s) => s && !s.ams_slot && !usedUp(s) && (s.needs_return || c.back?.has(s.id)));
  c.back = new Set(back.map((s) => s.id));
  if (c.said) c.said = c.said.filter((id) => open.some((x) => x.spool === id));
  const miss = (c.said || []).map((id) => loadMiss(open.find((x) => x.spool === id)));
  const title = !open.length ? L("All loaded") : open.length < goes.length ? Lp(open.length, "{0} more spool to load", "{0} more spools to load") : loadTitle(open.length);
  patchHtml(c.win.box.querySelector(".ldbody"), `<h3 aria-live="polite">${esc(title)}</h3><p class="sub">${esc(loadFor(c.prints))}</p>
    <div class="ldunits${open.length ? "" : " all"}">${units.join("")}</div>
    ${back.map((s) => `<button type="button" class="ldback${s.needs_return ? "" : " on"}" data-k="b${s.id}" data-ldback="${s.id}"${s.needs_return ? "" : " disabled"}>${sw(s)}<span class="grow">${s.slot_id ? L("{0} goes back to {1}", esc(cname(s)), `<b>${esc(s.slot_id)}</b>`) : esc(L("{0} goes back into the storage", cname(s)))}</span><i class="ldcheck" aria-hidden="true">${icoSvg("tick")}</i></button>`).join("")}
    ${miss.length ? `<p class="ldmiss" role="status">${miss.map(esc).join("<br>")}</p>` : ""}
    <div class="ldfoot"><button type="button" class="primary ldgo" data-ldgo${c.busy ? " disabled" : ""}>${esc(open.length ? L("Loaded") : L("Done"))}</button></div>`);
}
