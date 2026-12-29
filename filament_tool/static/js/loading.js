// Putting in the spools before a print: one step after the other, opened from the window that starts a print (printagain.js)
// Which spool goes where is worked out by PixxelSpool (loadplan.py). What was done is not asked but seen: the AMS says when a
// slot is empty, when a spool is in, and which one it is by its Bambu tag. A spool without one is announced beforehand, so it is
// assigned and named to the printer as soon as its slot fills up (machines.may_go_in). The buttons are for what no sensor sees.
"use strict";
((M) => {
  const TICK = `<svg class="ldtick" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 13l4.5 4.5L19 7.5"/></svg>`, ARROW = `<svg class="ldarrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 6l6 6-6 6"/></svg>`;
  const MIX = () => `<p class="ldwarn">${inIcon("alert")} ${esc(L("At one nozzle a print can’t change between the AMS and the external spool by itself."))}</p>`;
  const HERE = `<svg class="ldarrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v13M6.5 12.5 12 18l5.5-5.5"/></svg>`;      // a holder has only one place, so no number
  const WAIT_FEED = 25000, FEED = ["The nozzle heats up", "The filament is cut", "The filament is pulled back"];
  const LOADS = [["The nozzle heats up", "The filament is cut", "The filament is pulled back"], ["The filament is pushed in"], ["The nozzle is flushed"]];
  const WAIT_READ = 45000, WAIT_TOLD = 14000, ANNOUNCE = 200000;
  const OPEN = ["in", "out", "stuck"];      // another slot can be chosen now
  const gidOf = (t) => +String(t.entity).split(":")[1], name = (sp) => `${sp.line} ${cname(sp)}`, title = (sp) => unbroken(name(sp)), whole = (s) => String(s).replace(/ /g, "\u00a0");
  M.on = null;      // the open window

  // c: what the window that starts the print shares: state() {pid, printer, why, plate, slots, plan}, prefer(filament, product), sync(), left(filament), called(filament), empty(on), isEmpty(), can(), start()
  M.open = (c) => {
    if (M.on) return M.on;
    // slots chosen by hand, slots said to be empty, spools said to be in, spools whose slot was needed, spools taken off a holder, slots whose filament was told to come out of the nozzle, holders whose filament was told to go in, spools announced or assigned, and since when something lies in a slot that was seen empty (0: still empty)
    const own = {}, out = {}, tapped = {}, moved = new Set(), off = new Set(), unload = {}, load = {}, given = new Set(), came = {}, declined = new Set(), olds = {}, lain = {}, strangers = {};      // strangers: by slot the spool nobody asked for that was mentioned; olds: what came out of a slot and where it goes, still said while the new one goes in; lain: who lay in each slot
    let at = null, flash = null, picking = false, shown = "", closed = false, timer = 0, told = null, first = true, note = "", early = false, before = "", busy = false, keep = false, feeding = false, tall = [0, 0];
    const lay = {};      // where each spool lay when it was its turn: in the AMS of another printer since then, it went into the wrong one
    const w = winFrame("loaddlg", `<div class="ldhalo" aria-hidden="true"></div><canvas role="img" aria-label="${esc(L("Put in the spools"))}"></canvas><div class="ldtags"></div><div class="ldflat"></div>
      <div class="ldtop"><button type="button" class="ldpill srglass" data-ox aria-label="${esc(L("Close"))}">${icoSvg("x")}<span>${esc(L("Put in the spools"))}</span></button></div>
      <div class="ldmode srglass" role="group" aria-label="${esc(L("View"))}"><i></i><button type="button" data-ldview="3d">3D</button><button type="button" data-ldview="2d">2D</button></div>
      <div class="ldcard srglass"><div class="lddots"></div><div class="ldbody" aria-live="polite"></div></div>`, { layer: "loadwrap", name: L("Put in the spools"), esc: () => picking ? pick(false) : w.close() });
    const $w = (q) => w.box.querySelector(q), cv = $w("canvas"), card = $w(".ldcard"), body = $w(".ldbody"), tags = $w(".ldtags"), halo = $w(".ldhalo");
    // two views, the last one chosen on this device comes again: in 3D, or quiet as bars. The 3D is built only when it is shown
    const flat = M.flat($w(".ldflat")); let scene = null, two = pref("loadView", "3d") === "2d";
    const build = () => { try { scene = M.scene(cv); } catch (e) { console.warn(e); } if (scene) { scene.tags = place; scene.landed = () => {}; scene.day(!isDark(), true); } else { two = true; cv.remove(); $w(".ldmode").remove(); } };
    const face = () => { w.box.classList.toggle("flat", two); scene?.sleep(two); for (const b of w.box.querySelectorAll("[data-ldview]")) b.setAttribute("aria-pressed", String((b.dataset.ldview === "2d") === two)); };
    const view = (v) => { if (two === (v === "2d")) return; two = v === "2d"; setPref("loadView", v); if (!two && !scene) build(); face(); room(); paint(); };

    // ------------------------------------------------------------ what is there
    const trays = () => { const s = c.state(); return (overview?.ams || []).filter((t) => t.printer === s.pid && /^bambu:\d+$/.test(t.entity)); };
    const trayAt = (gid) => trays().find((t) => gidOf(t) === +gid), where = (gid) => { const t = trayAt(gid); return t ? traySlot(t.name, t.printer) : ""; };
    const items = () => { const s = c.state(), plan = s.plan || {};
      return (s.plate?.filaments || []).map((fe) => { const gid = s.slots[fe.id], step = (plan.steps || []).find((x) => x.id === fe.id || x.also?.includes(fe.id));
        return gid !== "" && gid != null ? { fe, id: fe.id, ok: true, gid: +gid, sp: trayAt(gid)?.spool || null } : step && step.id !== fe.id ? null : step ? { fe, id: fe.id, gid: own[fe.id] ?? step.gid, sp: step.spool, step } : { fe, id: fe.id, miss: true }; }).filter(Boolean); };      // (two filaments from one spool: it is put in once)
    // a slot chosen by hand, and the one of a step once it was shown (else it would jump when another slot becomes free): whoever was to go there takes the place that became free
    const settle = () => { const l = items().filter((x) => x.step); const full = items().filter((x) => x.ok).map((x) => x.gid); for (const k of Object.keys(own)) if (full.includes(own[k]) || !l.some((x) => String(x.id) === k && x.step.may.includes(own[k]))) delete own[k];
      for (const a of l) for (const b of l) if (a !== b && a.gid === b.gid && own[a.id] != null && own[b.id] == null && b.step.may.includes(a.step.gid)) own[b.id] = a.step.gid; };
    const ext = (t) => !!t && isExt(t), bare = (t) => !t || isEmptyTray(t), alike = (t, sp) => !!t?.spool && !!sp && (t.spool.id === sp.id || t.spool.product_id === sp.product_id);
    const watch = () => { for (const t of trays()) { const g = gidOf(t); if (!t.loaded && !feed()) delete unload[g]; if (bare(t)) { came[g] = 0; delete strangers[g]; } else if (came[g] === 0 || lain[g] && !t.spool && !ext(t)) came[g] = Date.now(); lain[g] = t.spool?.id || 0; } };      // out and in while nobody looked: the one that was known there is gone, and something lies there
    const strange = (g) => { const t = trayAt(g); return !!came[g] && !!t && !t.spool && !t.reading && t.assignable && !ext(t); };      // put in while this window is open, and nobody knows what it is
    // the filament of a spool that is to come out, or to go into another slot, still sits in the nozzle: the AMS holds on to it
    const machine = () => (printerData?.printers || []).find((p) => p.id === c.state().pid), feed = () => machine()?.feeding || null;
    const asks = () => (machine()?.messages || []).find((m) => m.answers?.length) || null;      // what the printer wants to know while filament is fed by hand
    const held = (x) => { const t = trayAt(x.gid), from = x.sp.here && x.sp.ams_slot ? trays().find((y) => y.name === x.sp.ams_slot) : null; return [bare(t) ? null : t, from === t ? null : from].find((y) => y && (y.loaded || unload[gidOf(y)] && feed() && !feed().load) && !out[gidOf(y)] && !unload[gidOf(y)]?.past) || null; };
    const holds = (x) => {
      const t = held(x), f = feed(); if (!t) return ""; if (f && !f.load) (unload[gidOf(t)] ||= { at: Date.now() }).seen = Date.now();      // also started at the printer; it is over when the printer is done, not when the nozzle is empty
      const u = unload[gidOf(t)]; if (f) return "feeding"; if (u && !u.failed && asks()) { u.seen = Date.now(); return "feeding"; } if (!u || u.failed) return "stuck";
      if (Date.now() - (u.seen || u.at) < (u.seen ? 8000 : WAIT_FEED)) return "feeding"; u.failed = true; return "stuck";      // the printer did not react, or it is over and the filament is still there
    };
    // a spool on a holder has to be fed by hand. With another filament of this print at the same nozzle the printer asks for it when it is its turn
    const lone = (x) => { const s = c.state().plan?.sides || {}; return !items().some((y) => y.gid != null && y.gid !== x.gid && (!s[y.gid] || !s[x.gid] || s[y.gid] === s[x.gid])); };
    const unfed = (x) => { const t = trayAt(x.gid); return x.ok && ext(t) && !!t.spool && (!t.loaded || !!load[x.gid] && !load[x.gid].done) && !load[x.gid]?.past && lone(x); };
    const fed = (x) => {
      const t = trayAt(x.gid), f = feed(), u = load[x.gid]; if (f || u && !u.failed && asks()) { if (u) u.seen = Date.now(); return "filling"; } if (t.loaded) return "ok"; if (!u || u.failed) return "load";
      if (Date.now() - (u.seen || u.at) < (u.seen ? 8000 : WAIT_FEED)) return "filling"; u.failed = true; return "load";
    };
    // put in while this window is open: not the suggested spool, but one this filament can print from. Asked whether it is to be that one
    const instead = (x) => (!c.fits || x.ok ? null : trays().find((t) => came[gidOf(t)] && t.spool && !t.reading && !alike(t, x.sp) && !declined.has(t.spool.id) && c.fits(x.fe, t) && !items().some((y) => y.id !== x.id && (y.ok ? y.gid === gidOf(t) : alike(t, y.sp)))) || null);
    const stage = (x) => {      // what is to be done for this one
      if (x.ok) return fed(x);
      if (instead(x)) return "other";
      const t = trayAt(x.gid); if (!t) return "gone";
      if (alike(t, x.sp)) return Date.now() - (told ||= Date.now()) > WAIT_TOLD ? "untold" : "telling"; told = null;
      if (!bare(t) && !out[x.gid] && (t.spool || !came[x.gid] && !t.reading && !(tapped[x.id] || given.has(x.sp.id)))) return holds(x) || "out";
      if (!x.sp.chip && strange(x.gid) && Date.now() - came[x.gid] > 5000) return "slow";      // it could be this one, put in before its turn: asked
      const since = tapped[x.id] || came[x.gid]; return !since ? holds(x) || (t.reading ? "reading" : "in") : Date.now() - since > WAIT_READ ? "slow" : "reading";
    };

    // ------------------------------------------------------------ the picture
    const look = (sp, t) => sp ? { key: "s" + sp.id, dark: pageHeat(sp), hex: colsOf(sp)[0] || sp.hex, hex2: colsOf(sp)[1], fill: (sp.remain_pct ?? 100) / 100 } : { key: `t${t.entity}${t.color}${t.tray_uuid || ""}`, dark: pageHeat(t), hex: (t.color || "").slice(0, 7), fill: t.remain >= 0 ? t.remain / 100 : 1 };
    const astray = (sp) => { const s = sp && !sp.here && allSpools().find((x) => x.id === sp.id); if (!s) return ""; const is = amsWhere(s); lay[s.id] ??= is; if (!is) lay[s.id] = ""; return is && is !== lay[s.id] ? wrongPrn(s, c.state().pid) : ""; };
    const units = () => {      // the ones at the left nozzle to the left, holders outside; a holder without a spool only when it is needed or can be chosen
      const sides = c.state().plan?.sides || {}, need = new Set(items().map((x) => x.gid)), by = new Map(), place = (u) => u.ext ? u.side === 1 ? 0 : 3 : u.side || 1.5;
      for (const t of trays()) if (!ext(t) || t.spool || need.has(gidOf(t)) || picking && at?.step?.may.includes(gidOf(t))) { const k = ext(t) ? t.name : unitOf(t); by.set(k, [...(by.get(k) || []), t]); }
      const own = by.size === 1 && prnName(c.state().pid);
      return [...by].map(([k, ts]) => ({ name: (own ? `${own} · ` : "") + (ext(ts[0]) ? traySlot(ts[0].name, ts[0].printer) : traySlot(ts[0].name, ts[0].printer).split(" · ")[0]), k, side: sides[gidOf(ts[0])] || 0, open: ext(ts[0]) || ts[0].kind === "lite", ext: ext(ts[0]), slots: ts.map((t) => ({ gid: gidOf(t) })) }))
        .sort((a, b) => place(a) - place(b));
    };
    let us = [];
    // to choose a slot in the picture each needs room for a finger, else they are listed on the card
    const tight = () => !two && w.box.clientWidth / us.reduce((n, u) => n + u.slots.length * 7.9 + 9, 0) * 7.9 < 52;
    const slotBtn = (s, n) => { const no = !at.step.may.includes(s.gid); return `<button type="button" class="ldslot${s.gid === at.gid ? " on" : ""}${no ? " no" : ""}" data-gid="${s.gid}" aria-pressed="${s.gid === at.gid}"${no ? ' aria-disabled="true"' : ""} aria-label="${esc(where(s.gid))}">${n || HERE}</button>`; };
    const list = () => `<div class="ldpick">${us.map((u) => `<div><small>${esc(u.name)}</small>${u.slots.map((s, i) => slotBtn(s, !u.ext && i + 1)).join("")}</div>`).join("")}</div>`;
    // why a slot can't be taken: a grayed one with no word about it would look like a fault
    const whyNot = (g) => { const u = us.find((x) => x.slots.some((s) => s.gid === g)), k = at?.step?.no?.[g], sp = name(at.sp); return !u ? "" : k === "nozzle" ? u.side === 1 ? L("{0} feeds the left nozzle. {1} was sliced for the right one.", u.name, sp) : L("{0} feeds the right nozzle. {1} was sliced for the left one.", u.name, sp)
      : k === "used" || !k ? L("This print uses the spool in {0} already.", where(g)) : L("{0} must not go into {1}.", sp, u.name); };
    const shutUnit = () => { const u = us.find((x) => !x.ext && x.slots.every((s) => at.step.no?.[s.gid] === "nozzle")); return u ? whyNot(u.slots[0].gid) : ""; };
    const choose = (g) => {
      if (!at?.step || flash) return; if (!at.step.may.includes(g)) { note = whyNot(g); beep(false); return paint(); }
      if (g === at.gid) return picking ? pick(false) : null;
      own[at.id] = g; for (const k of Object.keys(own)) if (+k !== at.id && own[k] === g) delete own[k]; delete tapped[at.id]; said.id = 0; note = ""; pick(false);
    };
    const side = (u) => u.side && !u.ext ? L(u.side === 1 ? "left nozzle" : "right nozzle") : "";
    const drawTags = () => {      // the buttons to choose a slot, lying on the housing; what is printed there draws the scene
      us = units(); if (two) return; scene.units(us);
      const html = us.map((u) => `<span class="ldsign" data-unit="${u.slots[0].gid}">${esc(u.name)}${side(u) ? `<i>${esc(side(u))}</i>` : ""}</span>`).join("") + (picking && at?.step && !tight() ? us.map((u) => u.slots.map((s, i) => slotBtn(s, !u.ext && i + 1)).join("")).join("") : "");
      if (tags.dataset.sig !== html) { tags.dataset.sig = html; const had = tags.contains(document.activeElement) && document.activeElement.dataset.gid; tags.innerHTML = html; if (had) tags.querySelector(`button[data-gid="${had}"]`)?.focus(); for (const e of tags.querySelectorAll(".ldsign")) { e.full = e.offsetWidth; e.classList.add("short"); e.slim = e.offsetWidth; } }
      place();
    };
    const place = () => {      // a sign says the nozzle only when there is room for it on all of them
      const short = [...tags.querySelectorAll(".ldsign")].some((e) => (scene.at(e.dataset.unit, "unit")?.wide ?? 1e4) < e.full);
      const W = w.box.clientWidth, inside = (x, wide) => Math.min(Math.max(x, wide / 2 + 8), W - wide / 2 - 8), signs = [];
      for (const e of tags.children) {
        const u = e.dataset.unit, q = scene.at(u ?? e.dataset.gid, u ? "unit" : "slot"); if (!q) continue;
        if (u) { e.classList.toggle("short", short); signs.push({ e, q, u: us.find((x) => String(x.slots[0].gid) === u) }); } else e.style.transform = `translate(${q.x.toFixed(1)}px,${q.y.toFixed(1)}px) translate(-50%,-50%)`;
      }
      for (const { e, q, u } of signs) {      // the sign of a holder is wider than the holder: it stays in the picture, on two lines where it would touch the next one
        const wide = short ? e.slim : e.full, x = inside(q.x, wide), slim = !!u?.ext && signs.some((o) => o.e !== e && Math.abs(o.q.x - x) < ((short ? o.e.slim : o.e.full) + wide) / 2 + 6);
        e.classList.toggle("slim", slim); e.classList.toggle("away", q.x < 0 || q.x > W);
        e.style.transform = `translate(${(u?.ext ? inside(q.x, slim ? Math.min(104, W * 0.27) : wide) : q.x).toFixed(1)}px,${q.y.toFixed(1)}px) translate(-50%,-50%)`;
      }
      const h = scene.halo(); halo.classList.toggle("on", !!h); if (h) halo.style.transform = `translate(${h.x.toFixed(1)}px,${h.y.toFixed(1)}px) scale(${Math.min(1.3, h.cm / 9.5).toFixed(3)})`;
    };
    const spot = (what) => (what === "stuck" || what === "feeding" ? gidOf(held(at)) : what === "other" ? gidOf(instead(at)) : at.gid);      // the slot it is about now
    // the quiet view: the same as bars in the colors of the spools
    const drawFlat = (what) => { const l = items(), free = picking && at?.step && !flash, from = at?.sp?.here && at.sp.ams_slot ? trays().find((t) => t.name === at.sp.ams_slot) : null;
      flat.draw(us.map((u) => ({ name: u.name, at: side(u), slots: u.slots.map((s, i) => {
        const t = trayAt(s.gid), x = l.find((y) => y.gid === s.gid && (y.ok || y.id === (flash || at)?.id)), now = !flash && !!at && spot(what) === s.gid, stays = at?.ok || ["out", "stuck", "feeding", "other"].includes(what), there = !bare(t) && !out[s.gid] ? t.spool || t : null;
        const state = now && at.ok ? what === "load" ? "stuck" : "read" : x?.ok || flash && flash.gid === s.gid ? "ok" : now ? OPEN.includes(what) ? what : what === "other" ? "stuck" : what === "gone" ? "" : "read" : "", roll = now && !stays ? at.sp : there || (state === "ok" ? flash?.sp : null) || null;
        const rest = !roll ? null : roll === t ? (t.remain >= 0 ? t.remain : null) : restOf(roll).pct ?? null, called = !roll ? L("free") : roll === t ? t.type || "?" : cname(roll);
        return { gid: s.gid, no: u.slots.length > 1 ? String(i + 1) : "", roll, pct: rest, state, name: called, label: `${where(s.gid)}: ${called}${rest == null ? "" : `, ${Math.round(rest)} %`}`, on: now, pick: free && at.step.may.includes(s.gid), not: free && !at.step.may.includes(s.gid), dim: !!at && !free && !state && t !== from };
      }) }))); };
    const drawScene = (what) => {
      drawTags(); if (two) return drawFlat(what); const l = items(), slots = {}, mark = {}, bright = [];
      for (const t of trays()) { const g = gidOf(t); if (!bare(t) && !out[g]) slots[g] = look(t.spool, t); }
      for (const x of l) if (x.ok && (flash || x.id !== at?.id) || flash?.id === x.id) mark[x.gid] = "ok"; else if (x.id === at?.id) mark[spot(what)] = "now";
      let air = null;
      if (at && !flash && !at.ok && at.sp) { const mine = look(at.sp); if (what === "in") air = { gid: at.gid, look: mine }; else if (["reading", "telling", "slow", "untold"].includes(what)) slots[at.gid] = mine; if (at.sp.here && at.sp.ams_slot) { const from = trays().find((t) => t.name === at.sp.ams_slot); if (from) bright.push(gidOf(from)); } }
      if (flash?.sp && slots[flash.gid]) slots[flash.gid] = { ...slots[flash.gid], key: "s" + flash.sp.id };      // another spool of the same color: it stays where it is
      scene.show({ slots, air, lift: at && what === "out" ? at.gid : null, mark, eye: at ? spot(what) : undefined, all: !at, dark: isDark(), bright, fit: picking && at?.step && !tight() ? us.flatMap((u) => u.slots.map((s) => s.gid)) : null, picks: picking && at?.step && !tight() });
    };
    // the picture fills what the card leaves free: beside it when the window is low
    const room = () => { const W = w.box.clientWidth, H = w.box.clientHeight, r = card.getBoundingClientRect(), b = w.box.getBoundingClientRect(), beside = r.left - b.left > W * 0.4;
      tall = [W + H, Math.max(tall[0] === W + H && at ? tall[1] : 0, H - (r.top - b.top))];      // of all steps the highest card counts: the picture stays where it is while they change
      Object.assign(flat.pad, beside ? { l: 0, r: W - (r.left - b.left), t: 76, b: 14 } : { l: 0, r: 0, t: 76 + demoTop(), b: (picking && W < 600 ? H - (r.top - b.top) : tall[1]) + 16 }); flat.fit(); if (!scene) return;
      Object.assign(scene.pad, beside ? { l: 0, r: W - (r.left - b.left), t: 48, b: 26 } : { l: 0, r: 0, t: 72 + demoTop(), b: tall[1] + 28 }); scene.wake(); };

    // ------------------------------------------------------------ the card
    const way = (a, b, first) => `<div class="ldway"><span${first ? ' class="to"' : ""}>${esc(whole(a))}</span>${ARROW}<span${first ? "" : ' class="to"'}>${esc(whole(b))}</span></div>`;
    const go = (act, label, more = "") => `<button type="button" class="ldgo" data-ld="${act}"${more}>${esc(label)}</button>`, link = (act, label) => `<button type="button" class="ldlink" data-ld="${act}">${esc(label)}</button>`;
    const spin = (t) => `<div class="ldread" role="status"><i class="ldspin"></i><span>${esc(t)}</span></div>`;
    const shelf = (id) => !id ? "" : w.box.clientWidth < 430 && LANG !== "de" ? unbroken(id) : L("Slot {0}", unbroken(id));      // on a small phone the long word would not fit beside the other
    const homeOf = (sp) => !sp ? "" : sp.here && sp.ams_slot ? traySlot(sp.ams_slot, c.state().pid) : sp.ams_slot ? amsWhere(sp) : shelf(sp.slot_id);
    const row = (tag, color, what, sub, on) => `<li${on ? ' class="on"' : ""}>${tag ? `<i>${esc(tag)}</i>` : ""}${sw(color)}<span>${esc(unbroken(what))}${sub ? `<small>${esc(sub)}</small>` : ""}</span></li>`;
    // the ways out of what is suggested, each with a word about what it does. here: the tray that is to be emptied: when the print can use what lies there, that is one tap
    const alt = (act, pic, label, sub) => `<button type="button" class="ldalt" data-ld="${act}">${pic}<span>${esc(label)}<small>${esc(sub)}</small></span></button>`;
    const alts = (here) => { const l = [c.pick && alt("other", icon("spool"), L("Another spool"), L("in any color")), us.reduce((k, u) => k + u.slots.length, 0) > 1 && alt("pick", icon("ams"), L("Another slot"), L("put it in elsewhere"))].filter(Boolean);
      const stays = here?.spool && c.fits?.(at.fe, here) && !items().some((y) => y.id !== at.id && (y.ok ? y.gid === gidOf(here) : alike(here, y.sp)));
      return `${stays ? `<div class="ldalts one">${alt("stay", sw({ ...here.spool, is_refill: 0 }), L("Print with {0}", name(here.spool)), L("It is in already, nothing to swap"))}</div>` : ""}${l.length ? `<div class="ldalts${l.length < 2 ? " one" : ""}">${l.join("")}</div>` : ""}`; };
    // a swap is two steps, first out, then in, with the same two lines: one way to the shelf, so where the old one goes is still there when the AMS has noticed that it is out
    const both = (sp, home, first) => { const { o, to, color } = olds[at.gid]; return `<ul class="ldmiss ldswap">${row(L("Goes out"), o ? { ...o, is_refill: 0 } : (color || "").slice(0, 7), o ? name(o) : L("Unknown spool"), to, first)}${row(L("Goes in"), { ...sp, is_refill: 0 }, name(sp), home ? L("From: {0}", whole(home)) : "", !first)}</ul>`; };
    const swapFor = (x, over) => { const t = instead(x), sp = t.spool, g = gramsLeft(sp), low = g != null && g < (x.fe.grams || 0);
      return `${over}<h2>${esc(L("Print with this spool?"))}</h2><ul class="ldmiss ldswap">${row("", { ...sp, is_refill: 0 }, name(sp), [where(gidOf(t)), g != null ? L("{0} left", gkg(g)) : ""].filter(Boolean).join(" · "))}</ul><p class="sub">${esc(L("The file names {0}. This spool has the right material, too.", c.called(x.fe)))}</p>${low ? `<p class="ldwarn">${inIcon("alert")} ${esc(L("Only {0} on it, this print needs {1}.", gkg(g), gkg(x.fe.grams)))}</p>` : ""}${go("use", L("Take this one"))}${link("keep", L(x.sp ? "No, the suggested one" : "No, another one"))}`; };
    const html = (l, what) => {
      const s = c.state(), n = l.findIndex((x) => x.id === (flash || at)?.id) + 1, over = `<div class="ldover">${esc(L("Spool {0} of {1}", n, l.length))}</div>`;
      if (flash) return `${over}<h2>${esc(unbroken(flash.name))}</h2><p class="sub">${esc(where(flash.gid))}</p><div class="ldread done">${TICK}<span>${esc(flash.fed ? L("The filament is in the nozzle") : flash.chip ? L("Recognized") : L("The printer knows it now"))}</span></div>`;
      if (!s.printer) return `<h2>${esc(L("Not right now"))}</h2><p class="sub">${esc(tr(s.why || "Printer is not connected"))}</p>${go("close", L("Close"))}`;
      if (at) {
        const sp = at.sp, t = trayAt(at.gid), slot = where(at.gid), head = `${over}<h2>${esc(title(sp))}</h2>`, home = homeOf(sp), to = [prnName(s.pid), slot].filter(Boolean).join(" · "), path = home ? way(home, to) : `<div class="ldway"><span class="to">${esc(whole(to))}</span></div>`, wrong = astray(sp);
        if (picking) return `${over}<h2>${esc(L("Which slot?"))}</h2><p class="sub" role="status">${esc(note || L("Tap the slot for {0}.", name(sp)))}</p>${!note && shutUnit() ? `<p class="sub">${esc(shutUnit())}</p>` : ""}${tight() ? list() : ""}${go("nopick", L("Cancel"))}`;
        if (what === "other") return swapFor(at, over);
        if (what === "out") { const o = t.spool || t.match, next = o && l.find((x) => !x.ok && x.sp?.id === o.id && x.gid !== at.gid), hm = shelf(o?.slot_id); if (t.spool) moved.add(t.spool.id);
          const to = !o ? L("PixxelSpool does not know it.") : next ? L("Goes into {0} next", where(next.gid)) : hm ? L("Back to: {0}", whole(hm)) : L("Back into the storage"); olds[at.gid] = { o, to, color: t.color };
          return `<div class="ldover">${esc(L("Spool {0} of {1}", n, l.length))} · ${esc(whole(slot))}</div><h2>${esc(L(came[at.gid] && t.spool && !next && !declined.has(t.spool.id) ? "Wrong spool" : "Take out the spool"))}</h2>${both(sp, home, true)}<p class="sub" role="status">${esc(note || (ext(t) ? L("The holder has no sensor: tap when it is out.") : L("Once it is out, it goes on here by itself.")))}</p>${go("out", L("It is out"))}${note && early ? link("swap", L("The new one is in already")) : alts(t)}`; }
        const steps = (n) => `<div class="ldsteps" aria-hidden="true">${[0, 1, 2].map((i) => `<i class="${n > i ? "ok" : n === i || n < 0 && !i ? "now" : ""}"></i>`).join("")}</div>`;
        // the printer asks for something: what it says and its buttons, else where it is
        const does = (f, hint) => { const m = asks(); return m ? `<p class="sub ldasks" role="status">${esc(m.text || m.code)}</p>${pmAnswers(machine(), m)}` : `${spin(f?.step ? tr(f.step) : L("One moment …"))}<p class="sub">${esc(hint)}</p>`; };
        if (what === "load" || what === "filling") { const f = feed(), u = load[at.gid], can = lanCtl(s.pid), over = `<div class="ldover">${esc(L("Spool {0} of {1}", n, l.length))} · ${esc(whole(slot))}</div>`;
          if (what === "filling") return `${over}<h2>${esc(L(f && !f.load ? "Unloading filament" : "Loading filament"))}</h2>${steps(LOADS.findIndex((x) => x.includes(f?.step)))}${does(f, L(f && !f.load ? "This takes a few minutes. Then it goes on here by itself." : "The printer heats up. Push the filament in when it asks for it."))}`;
          return `${over}<h2>${esc(L("Load the filament"))}</h2><p class="sub"${u ? ' role="status"' : ""}>${esc(u ? u.why || L("The filament is not in the nozzle yet. Look at the printer, then try again.") : can ? L("{0} hangs there. The printer heats up and says when to push the filament in.", name(sp)) : `${L("{0} hangs there.", name(sp))} ${L("Load it at the printer, then it goes on here by itself.")}`)}</p>${can ? go("load", L("Load")) : ""}${link("skip", L(u ? "It is loaded already" : "Not now"))}`; }
        if (what === "stuck" || what === "feeding") { const h = held(at), f = feed(), u = unload[gidOf(h)], step = FEED.indexOf(f?.step), can = lanCtl(h.printer), who = h.spool || h.match, over = `<div class="ldover">${esc(L("Spool {0} of {1}", n, l.length))} · ${esc(whole(traySlot(h.name, h.printer)))}</div>`;
          if (what === "feeding") return `${over}<h2>${esc(L(f?.load ? "Loading filament" : "Unloading filament"))}</h2>${f?.load ? "" : `${steps(step)}`}${does(f, ext(h) ? L("The printer heats up. Pull the filament out when it asks for it.") : L("This takes a few minutes. Then it goes on here by itself."))}`;
          return `${over}<h2>${esc(L("Unload first"))}</h2><p class="sub"${u ? ' role="status"' : ""}>${esc(note || (u ? u.why || L("The filament is still in the nozzle. Look at the printer, then try again.") : `${L("{0} is still in the nozzle. Once it is unloaded, the spool can come out.", who ? name(who) : L("The filament"))}${can ? "" : ` ${L("Unload it at the printer, then it goes on here by itself.")}`}`))}</p>${can ? go("unload", L("Unload")) : ""}${u && !u.why ? link("past", L("It is unloaded already")) : alts()}`; }
        if (what === "in") return `${olds[at.gid] && olds[at.gid].o?.id !== sp.id && !trays().some((y) => y.spool && y.spool.id === olds[at.gid].o?.id) ? `<div class="ldover">${esc(L("Spool {0} of {1}", n, l.length))} · ${esc(whole(slot))}</div><h2>${esc(L("Put in the spool"))}</h2>${both(sp, home)}` : `${head}${path}`}${wrong ? `<p class="ldwarn" role="alert">${inIcon("alert")} ${esc(wrong)}</p>` : `<p class="sub">${esc(note || (ext(t) ? L("The holder has no sensor: tap when it hangs there.") : sp.chip ? L("It ticks itself off as soon as the printer recognizes it.") : L("It has no Bambu tag. PixxelSpool tells the printer what it is.")))}</p>`}${sp.left_g != null && sp.left_g < (at.fe.grams || 0) ? `<p class="ldwarn">${inIcon("alert")} ${esc(L("Only {0} on it, this print needs {1}.", gkg(sp.left_g), gkg(at.fe.grams)))}</p>` : ""}${ext(t) && at.step.mix ? MIX() : ""}${go("in", ext(t) ? L("It hangs there") : L("It is in"))}${alts()}`;
        if (what === "slow") return `${head}${bare(t) ? "" : `<div class="ldway"><span class="to">${esc(whole(slot))}</span></div>`}<p class="sub">${esc(bare(t) ? L("The AMS does not see a spool in {0} yet. Push the filament in until the AMS pulls it.", slot) : L("The printer does not recognize this spool. Is it the right one?"))}</p>${bare(t) ? go("again", L("Back")) : go("hand", L("Yes, take it over"))}${bare(t) ? "" : us.reduce((k, u) => k + u.slots.length, 0) > 1 ? alts() : link("again", L("Back"))}`;
        if (what === "untold") return `${head}<p class="sub">${esc(L("The printer has not taken over the spool yet. Set its material at the printer."))}</p>${go("close", L("Close"))}`;
        if (what === "gone") return `<h2>${esc(L("Not right now"))}</h2><p class="sub">${esc(L("This AMS is not there any more."))}</p>${go("close", L("Close"))}`;
        return `${head}<p class="sub">${esc(slot)}</p>${spin(what === "telling" ? L("Telling the printer what it is …") : bare(t) ? L("Waiting for the AMS …") : L("The printer is reading the spool …"))}`;
      }
      if (!s.plan) return spin(L("One moment …"));
      const miss = l.filter((x) => x.miss);
      const could = miss.find(instead); if (could) return swapFor(could, "");
      if (miss.length) { return `<h2>${esc(Lp(miss.length, "One filament is still missing", "{0} filaments are still missing"))}</h2><ul class="ldmiss">${miss.map((x) => `<li>${sw(x.fe.color)}<span>${esc(c.called(x.fe))}<small>${esc(s.plan.missing?.find((m) => m.id === x.id)?.why === "slot" ? L("No slot is free for it.") : L("Not in stock."))}</small></span></li>`).join("")}</ul>${c.pick ? `${go("other", L("Another spool"))}${link("close", L("Back to the print"))}` : go("close", L("Back to the print"))}`; }
      const back = [...toPutBack().filter((x) => moved.has(x.id)), ...allSpools().filter((x) => off.has(x.id) && !x.ams_slot && !x.needs_return)], min = s.plate?.minutes, warn = l.map((x) => c.left(x.fe)).filter((h) => /warnc/.test(h)).join("");
      return `<h2>${esc(L("Everything is in place"))}</h2><div class="ldfigs">${min ? `<div><b>${esc(whole(fmtMin(min)))}</b><small>${esc(L("Print time"))}</small></div>` : ""}<div><b>${esc(whole(gkg(s.plate?.grams)))}</b><small>${esc(L("Filament"))}</small></div>${min ? `<div><b>${esc(whole(fmtTime(new Date(Date.now() + min * 60000))))}</b><small>${esc(L("Done at about"))}</small></div>` : ""}</div>
        ${back.length ? `<div class="ldback"><h3>${esc(L("Back into the storage"))}</h3><ul class="ldmiss">${back.map((x) => row("", { ...x, is_refill: 0 }, name(x), shelf(x.slot_id))).join("")}</ul></div>` : ""}${warn ? `<div class="ldleft">${warn}</div>` : ""}${l.some((x) => ext(trayAt(x.gid)) && !lone(x)) ? MIX() : ""}<label class="check ldempty"><input type="checkbox" data-ldempty${c.isEmpty() ? " checked" : ""}> ${esc(L("The build plate is empty"))}</label>${go("start", L("Start print"), c.can() ? "" : " disabled")}`;
    };
    const dots = (l) => { $w(".lddots").innerHTML = c.state().printer && (l.length > 1 || !at) ? l.map((x) => `<span class="lddot${x.ok ? " ok" : x.miss ? " miss" : ""}${!x.ok && (flash || at)?.id === x.id ? " now" : ""}" title="${esc(x.sp ? name(x.sp) : x.fe.type)}">${sw(x.sp ? { ...x.sp, is_refill: 0 } : x.fe.color)}${TICK}</span>`).join("") : ""; };
    async function paint() {
      if (closed) return; watch(); settle(); const l = items(); for (const x of l) if (x.ok) { delete out[x.gid]; delete olds[x.gid]; } const begin = first, todo = l.filter((x) => !x.ok && !x.miss), feeds = l.some((x) => x.miss) ? [] : l.filter(unfed);
      // the one that was in question has its slot now: said for a moment, then the next one
      const just = !begin && at && l.find((x) => x.id === at.id && x.ok && (!at.ok || fed(x) === "ok"));
      if (just && !flash) { flash = { id: at.id, gid: just.gid, sp: at.sp, name: name(at.sp), chip: at.sp.chip && !ext(trayAt(at.gid)), fed: at.ok }; if (at.ok) (load[at.gid] ||= {}).done = true; note = ""; beep("place"); setTimeout(() => { flash = at = told = null; paint(); }, 1500); }
      const next = flash ? null : todo.find((x) => x.id === at?.id) || todo[0] || feeds.find((x) => x.id === at?.id) || feeds[0] || null; if (next?.id !== at?.id && !flash) { note = ""; picking = false; }
      if (!flash) { at = next; if (at?.step) own[at.id] ??= (at.sp.chip ? null : at.step.may.find(strange)) ?? at.gid; if (at) at = items().find((x) => x.id === at.id);
        // a spool nobody asked for went in: heard, and in another slot than the one in question it is said, else it would seem to be right there
        const lies = at && !at.ok && trays().find((t) => { const g = gidOf(t), sp = t.spool; return came[g] && sp && !t.reading && strangers[g] !== sp.id && !items().some((x) => alike(t, x.sp)); });
        if (lies && !instead(at)) { strangers[gidOf(lies)] = lies.spool.id; if (gidOf(lies) !== at.gid) { note = L("{0} is not needed for this print.", name(lies.spool)); keep = true; } beep(false); } } first = false; const what = at && !flash && c.state().printer ? stage(at) : flash ? "ok" : null;
      if (at?.sp && !flash && astray(at.sp)) { if (said.lost !== at.sp.id) { said.lost = at.sp.id; beep(false); } } else said.lost = 0;
      const now = `${at?.id} ${what}`; if (now !== before) { if (before && !keep) note = ""; before = now; } keep = false;      // what was said about the step before is over
      if (at && !flash && !busy && tapped[at.id] && !at.sp.chip) { const t = trayAt(at.gid); if (t && !ext(t) && !bare(t) && !t.spool && t.assignable && !t.reading) return take(at); }      // said to lie there before the AMS saw it: told now, not asked again
      if (at?.step && !flash) announce(at, what);
      if (["feeding", "filling"].includes(what)) feeding = true; else if (feeding) { feeding = false; if (!flash) beep(["stuck", "load"].includes(what) ? false : "place"); }      // done: heard also when nobody looks
      drawScene(what); dots(l);
      const h = html(l, what), key = h.replace(/ disabled(?=>)| checked/g, "");
      if (key !== shown) {      // in one movement: the old text goes, the card finds its new height, the new text comes
        const old = shown, from = card.offsetHeight, had = body.contains(document.activeElement); shown = key; if (old && !calmOn()) { body.classList.add("swap"); await new Promise((r) => setTimeout(r, 130)); if (closed || shown !== key) return; }
        body.innerHTML = h; body.classList.remove("swap"); const to = card.offsetHeight; if (old && !calmOn() && Math.abs(to - from) > 2) motion.run(card, [{ height: `${from}px` }, { height: `${to}px` }], motion.S.open);
        room(); if (had || begin) body.querySelector(".ldgo:not(:disabled)")?.focus({ preventScroll: true, focusVisible: false });
      } else { const b = body.querySelector('[data-ld="start"]'); if (b) b.disabled = !c.can(); }
      clearTimeout(timer); if (at && !flash) timer = setTimeout(async () => { if (["feeding", "filling"].includes(what)) await loadPrinter(); if (["reading", "telling", "feeding", "filling"].includes(what)) await c.sync(); paint(); }, ["reading", "telling", "feeding", "filling"].includes(what) ? 1500 : 5000);
    }
    M.paint = paint;

    // ------------------------------------------------------------ what is told to PixxelSpool
    const send = (sp, gid) => api(`api/spools/${sp.id}/ams`, { method: "POST", body: { entity: `bambu:${gid}`, printer: c.state().pid } });
    // the slot that fills up next gets this spool. Only with an empty slot: one that is full already would be taken for it at once
    let said = { id: 0, at: 0 };
    const announce = (x, what) => {
      if (x.sp.chip || ext(trayAt(x.gid)) || !["in", "reading"].includes(what) || !bare(trayAt(x.gid)) || said.id === x.sp.id && Date.now() - said.at < ANNOUNCE) return;
      said = { id: x.sp.id, at: Date.now() }; c.prefer(x.id, x.sp.product_id); given.add(x.sp.id); send(x.sp, x.gid).catch(() => {});
    };
    const asked = () => (at?.step ? at : items().find((x) => x.miss && instead(x)) || items().find((x) => x.miss));
    const change = async (x, product) => {      // printed from another filament: what was announced for the one before is taken back
      if (said.id) { api(`api/spools/${said.id}/ams`, { method: "DELETE" }).catch(() => {}); given.delete(said.id); said = { id: 0, at: 0 }; }
      delete tapped[x.id]; delete own[x.id]; at = null; note = ""; picking = false; clearTimeout(timer); await c.choose([x.id, ...(x.step?.also || [])], product); paint();
    };
    const act = {
      other: async () => { const x = asked(), v = x && await c.pick(x.fe); if (v != null && !closed) await change(x, v); },
      stay: () => { const sp = trayAt(at.gid)?.spool; return sp ? change(at, sp.product_id) : paint(); },
      use: () => { const x = asked(), t = x && instead(x); return t ? change(x, t.spool.product_id) : paint(); }, keep: () => { const x = asked(), t = x && instead(x); if (t) { declined.add(t.spool.id); strangers[gidOf(t)] = t.spool.id; } paint(); },
      close: () => w.close(), pick: () => pick(true), nopick: () => pick(false), again: () => { delete tapped[at.id]; if (came[at.gid]) came[at.gid] = Date.now(); note = ""; paint(); },
      out: () => { const t = trayAt(at.gid); if (!ext(t) && t.occupied === true) { note = L("The AMS still sees a spool there. Pull it all the way out."); early = true; return paint(); } out[at.gid] = true; note = ""; paint(); },
      swap: () => { const x = at, t = trayAt(x.gid);      // the AMS never saw the slot empty
        c.prefer(x.id, x.sp.product_id); out[x.gid] = true; note = "";      // out and in at once: one with a tag reads the printer, of another it is told what lies there now
        if (ext(t) || !x.sp.chip && !bare(t) && t.assignable && !t.reading) return take(x); tapped[x.id] = Date.now(); paint(); },
      in: async () => { const x = at, t = trayAt(x.gid); c.prefer(x.id, x.sp.product_id); tapped[x.id] = Date.now(); note = "";
        if (ext(t)) return take(x); if (!x.sp.chip && !bare(t) && t.assignable && !t.reading) return take(x); paint(); },
      unload: async () => { const t = held(at); if (!t) return paint(); const g = gidOf(t); unload[g] = { at: Date.now() }; note = ""; paint();
        try { await ctl(t.printer, "unload", { entity: t.entity }); } catch (e) { Object.assign(unload[g], { failed: true, why: tr(e.message) }); paint(); } },
      past: () => { const t = held(at); if (t) unload[gidOf(t)].past = true; note = ""; paint(); },
      load: async () => { const x = at, t = trayAt(x.gid); load[x.gid] = { at: Date.now() }; note = ""; paint();      // a Filament Track Switch wants to know the nozzle
        try { await ctl(t.printer, "load", { entity: t.entity, ...(machine()?.switch && x.fe.side ? { extruder: x.fe.side === 1 ? 1 : 0 } : {}) }); } catch (e) { Object.assign(load[x.gid], { failed: true, why: tr(e.message) }); paint(); } },
      skip: () => { load[at.gid] = { past: true }; note = ""; paint(); },
      hand: () => take(at), start: () => { if (!c.can()) return; w.close(); c.start(); },
    };
    async function take(x) {      // this spool is the one in that slot
      if (busy) return; busy = true; tapped[x.id] = Date.now(); given.add(x.sp.id); paint();
      try { const t = trayAt(x.gid); if (ext(t) && t.spool) off.add(t.spool.id); if (x.sp.chip && !ext(t)) await api("api/ams/assign", { method: "POST", body: { entity: t.entity, printer: t.printer, spool_id: x.sp.id } }); else await send(x.sp, x.gid);      // on a holder no sensor sees that the other one is gone: this says it, too
        delete out[x.gid]; await refresh(); await c.sync(); }
      catch (e) { delete tapped[x.id]; note = tr(e.message); keep = true; beep(false); }
      busy = false; paint();
    }
    // a spool held to the reader: its card would open behind this window, so this window answers, and goes to its step
    const scanned = (r) => {
      const sp = r.spool; if (!sp) { toast(L("PixxelSpool does not know this spool yet. Close this window to add it.")); return false; }
      const l = items(), same = (x) => x.sp?.product_id === sp.product_id, x = l.find((y) => y.sp?.id === sp.id) || l.find((y) => !y.ok && same(y)) || l.find(same);
      const free = !flash && !busy && (!at || at.ok || OPEN.includes(stage(at)));
      if (!x || x.ok || !free) { if (free) { note = ""; paint(); } beep(!!x); toast(!x ? L("{0} is not needed for this print.", name(sp)) : x.ok ? L("{0} is in {1} already.", name(sp), where(x.gid)) : L("This is the right one for {0}.", where(x.gid))); return true; }
      if (said.id && said.id !== x.sp.id) { api(`api/spools/${said.id}/ams`, { method: "DELETE" }).catch(() => {}); given.delete(said.id); said = { id: 0, at: 0 }; }
      if (x.sp.id !== sp.id) { said = { id: x.sp.id, at: Date.now() }; given.add(sp.id); }      // another one of the same filament: the one that was scanned is the one that goes in
      $("#toast").hidden = true; at = x; own[x.id] ??= x.gid; picking = early = false; note = L("This is the right one for {0}.", where(own[x.id])); keep = true; paint(); return true;
    };
    const pick = (on) => { picking = on; if (on) note = ""; paint().then(() => { if (on) (w.box.querySelector(two ? ".ldbar.on" : ".ldslot.on") || w.box.querySelector(two ? ".ldbar" : ".ldslot"))?.focus({ preventScroll: true, focusVisible: false }); }); };
    w.box.addEventListener("click", (e) => {
      const g = e.target.closest("button[data-gid]"); if (g && at && (picking || OPEN.includes(stage(at)))) return choose(+g.dataset.gid); if (g) return;
      const v = e.target.closest("[data-ldview]"); if (v) return view(v.dataset.ldview);
      const b = e.target.closest("[data-ld]"); if (b && !b.disabled) return act[b.dataset.ld]?.();
      const s = under(e); if (s != null) choose(s);
    });
    // a slot can be tapped in the picture at any time
    const under = (e) => { if (two || !at?.step || flash || e.target.closest(".ldcard, .ldtop, button") || !OPEN.includes(stage(at))) return null; const r = w.box.getBoundingClientRect(); return scene.hit(e.clientX - r.left, e.clientY - r.top); };
    w.box.addEventListener("pointermove", (e) => { if (e.pointerType !== "mouse") return; const g = under(e), on = g != null && g !== at.gid; w.box.style.cursor = on ? "pointer" : ""; scene?.hover(on ? g : null); });
    w.box.addEventListener("change", (e) => { if (e.target.matches("[data-ldempty]")) { c.empty(e.target.checked); const b = body.querySelector('[data-ld="start"]'); if (b) b.disabled = !c.can(); } });

    // ------------------------------------------------------------ coming and going
    if (!two) build(); face();
    const sized = new ResizeObserver(room); sized.observe(w.box); sized.observe(card);
    const theme = new MutationObserver(() => scene?.day(!isDark())); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const seen = () => { if (!document.hidden) { scene?.wake(); c.sync().then(paint); } }; document.addEventListener("visibilitychange", seen);
    w.then(() => { closed = true; M.on = null; c.closed?.(); clearTimeout(timer); sized.disconnect(); theme.disconnect(); document.removeEventListener("visibilitychange", seen); if (said.id) api(`api/spools/${said.id}/ams`, { method: "DELETE" }).catch(() => {}); });
    w.gone = () => scene?.stop();
    M.on = { close: () => w.close(), changed: paint, scanned, mine: (sp) => items().some((x) => x.sp && (x.sp.id === sp.id || x.sp.product_id === sp.product_id)), get scene() { return scene; }, box: w.box, now: () => at && { step: stage(at), gid: spot(stage(at)), spool: at.sp?.id, printer: c.state().pid } }; room(); paint();
    return M.on;
  };
})(Loading);
