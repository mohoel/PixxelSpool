// Changing an entry of the queue ("Edit job", in the window of prints.js): the filament it prints from and where that lies, its time and
// how it prints. The choice is a product, not a spool: which of its spools is fetched stays open until the print starts.
// the spool to fetch: loaded in the printer of the entry, the one "Load spools" names, then as queueload.py: opened and enough, the storage before the reserve
function qSpool(e, x) {
  const pr = e.ready || e.held || e.printer_now || e.printer, put = (queueData?.load || []).filter((l) => l.printer === pr).flatMap((l) => l.put.map((y) => y.spool));
  const rank = (s) => { const g = gramsLeft(s), here = s.ams_slot && (s.printer_id || "p1") === pr;
    return [here ? 0 : put.includes(s.id) ? 1 : s.ams_slot ? 4 : s.slot_id ? 2 : 3, g != null && g < x.need ? 1 : 0, s.opened_at ? 0 : 1, s.in_cabinet ? 0 : 1, g ?? 0, s.id]; };
  const lies = x.at && allSpools().find((s) => s.ams_slot === x.at.name && (s.printer_id || "p1") === pr); if (x.at) return lies || null;
  return (x.near ? [x.near] : x.sps || []).map((s) => [rank(s), s]).sort(([a], [b]) => a.map((v, i) => v - b[i]).find((d) => d) || 0)[0]?.[1] || null;
}
// where it lies: "S-1-2", "AMS 1 · Slot 2", in the AMS of another printer with its name
const qPlace = (e, s) => !s ? "" : s.ams_slot ? (s.printer_id || "p1") === (e.ready || e.held || e.printer_now || e.printer) ? traySlot(s.ams_slot, s.printer_id) : amsWhere(s) : unbroken(s.slot_id || "");
// both for one filament, and what is left there: as the printer has it loaded now, else from the storage
const qWhere = (e, x) => { const s = qSpool(e, x); return { s, at: x.at ? traySlot(x.at.name, e.ready || e.held || e.printer_now || e.printer) : qPlace(e, s), left: x.at?.have ?? (s && gramsLeft(s)) }; };
// the filaments of an entry in the list: the color, its name while there is room for it, the place
const qFils = (e, fs) => fs.map((x) => {
  const { at } = qWhere(e, x), name = x.near ? cname(x.near) : x.prod ? cname(x.prod) : x.fe.type;
  const tip = [x.name, gkg(x.need), at, x.state === "none" ? L("not in storage") : x.state === "low" ? L("may not be enough") : ""].filter(Boolean).join(" · ");
  return `<span class="qfil" title="${esc(tip)}"><span class="qdot ${x.state}">${sw(x.prod?.hex || x.fe.color)}</span><span>${[fs.length < 3 ? esc(name) : "", at ? `<b>${esc(at)}</b>` : ""].filter(Boolean).join(" · ")}</span></span>`;
}).join("");
// the same material, as the server takes it (archive._same_type): PLA fits PLA Matte, not PETG. A line of another brand starts with its name: "eSun PLA+"
const qMat = (l) => { const w = String(l || "").toUpperCase().replace(/[+-]/g, " ").split(/\s+/).filter(Boolean); return w.slice(Math.max(0, w.findIndex((x) => tidyMat(x)))); };
const qSame = (type, line) => { const a = qMat(type), b = qMat(line); return !!(a.length && b.length && a[0] === b[0] && (a.length === 1 || b.length === 1 || a.join() === b.join())) && (matOf(line) === "SUP") === (matOf(type) === "SUP"); };
const qHue = (c) => { const h = /^#?([0-9a-f]{6})/i.exec(c || ""); return h ? famName(tidyFam(tidyHue("#" + h[1], ""))) : ""; };
const qFileName = (fe) => { const p = qFileProduct(fe); return p ? `${p.line} ${cname(p)}` : `${fe.type} ${qHue(fe.color)}`.trim(); };
// another filament for one of the file: what of its material is there, loaded ones first, then by color. Resolves the product, 0: the one of the file, null: nothing chosen
function qPickFil(en, x, now) {
  const { fe, need } = x, pr = en.ready || en.held || en.printer_now || en.printer, own = qFileProduct(fe), lab = /^#?[0-9a-f]{6}/i.test(fe.color || "") ? rgb2lab(hex2rgb(fe.color)) : null, by = new Map();
  for (const s of allSpools()) if (s.status !== "empty" && qSame(fe.type, s.line)) by.set(s.product_id, [...(by.get(s.product_id) || []), s]);
  const all = [...by].map(([id, sps]) => { const p = (products || []).find((y) => y.id === id), s = p && qSpool(en, { sps, need }); return p && { p, s, n: sps.length, here: !!s.ams_slot && (s.printer_id || "p1") === pr, d: lab && p.hex ? dE00(lab, rgb2lab(hex2rgb(p.hex))) : 99 }; })
    .filter(Boolean).sort((a, b) => a.d - b.d);
  const own1 = !now && x.at && qWhere(en, x);      // it is loaded already
  const mine = all.find((o) => o.p.id === own?.id), rest = all.filter((o) => o !== mine), g = (s) => gramsLeft(s);
  const sub = (o) => [unbroken(qPlace(en, o.s)), g(o.s) != null ? L("{0} left", gkg(g(o.s))) : L("Remaining amount unknown"), o.n > 1 ? Lp(o.n - 1, "{0} more spool", "{0} more spools") : ""].filter(Boolean).join(" · ");
  const row = (id, swatch, name, line, bad) => `<button type="button" class="qpick" data-qpick="${id}"${id === (now || 0) ? ' aria-current="true"' : ""} data-find="${esc(name.toLowerCase())}">${swatch}<span class="grow"><b>${esc(name)}</b><small>${line}${bad ? ` · <span class="warnc">${esc(L("may not be enough"))}</span>` : ""}</small></span>${id === (now || 0) ? `<svg class="qtick" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>` : ""}</button>`;
  const low = (o) => g(o.s) != null && g(o.s) < need && o.n < 2, list = (t, os) => os.length ? `<h4 class="rsec">${esc(t)}</h4><div class="optcard qpicks">${os.map((o) => row(o.p.id, sw(o.p), `${o.p.line} ${cname(o.p)}`, esc(sub(o)), low(o))).join("")}</div>` : "";
  const sh = ordSheet(L("Choose the filament"), esc(L("This print needs {0} of {1}.", gkg(need), fe.type)),
    `${rest.length > 8 ? `<label class="arcsearch">${icon("search")}<input type="search" class="qfind1" placeholder="${esc(L("Search"))}" aria-label="${esc(L("Search"))}" autocomplete="off"></label>` : ""}
     <h4 class="rsec">${esc(L("In the file"))}</h4><div class="optcard qpicks">${row(0, sw(own || fe.color), qFileName(fe), own1 ? esc([own1.at, own1.left != null ? L("{0} left", gkg(own1.left)) : ""].filter(Boolean).join(" · ")) : mine ? esc(sub(mine)) : esc(L("not in storage")), own1 ? x.state === "low" : mine && low(mine))}</div>
     ${list(L("In the AMS"), rest.filter((o) => o.here))}${list(L("In storage"), rest.filter((o) => !o.here))}
     ${rest.length ? "" : `<p class="sub">${esc(L("No other filament of this material is there. Another material needs slicing again."))}</p>`}`,
    `<span class="grow"></span><button data-ox>${L("Cancel")}</button>`, "ordsmall qpickdlg");
  sh.wrap.addEventListener("click", (e) => { const b = e.target.closest("[data-qpick]"); if (b) sh.close(+b.dataset.qpick); });
  sh.wrap.querySelector(".qfind1")?.addEventListener("input", (e) => { const t = e.target.value.trim().toLowerCase().split(/\s+/);
    for (const c of [...sh.wrap.querySelectorAll(".qpicks")].slice(1)) { for (const b of c.children) b.hidden = !t.every((x) => b.dataset.find.includes(x)); c.hidden = c.previousElementSibling.hidden = [...c.children].every((b) => b.hidden); } });
  return new Promise((done) => sh.then((v) => done(v ?? null)));
}
// the entry as it is once another printer is chosen ("": the next free one): its time goes with the old one (printqueue.change)
const qAs = (en, printer) => (printer === (en.printer || "") ? en : { ...en, ready: null, held: null, start_at: null, at: null, printer: printer || null, printer_now: printer || en.printer_now });
// the parts of the window "Edit job": st.prefer and st.opts are what was chosen, saved with the rest
const qEditFils = (en, st, copies) => (queueFilament((queueData?.entries || []).map((x) => (x.id === en.id ? { ...en, prefer: st.prefer, copies, done: 0, at: Object.fromEntries(Object.entries(en.at || {}).filter(([k]) => st.prefer[k] === (en.prefer || {})[k])) } : x)))[en.id] || []);
const qEditRows = (en, st, xs) => !xs.length ? "" : `<h4 class="rsec">${L("Filaments")}</h4><dl class="dlist rpfils">${xs.map((x) => {
  const { s, at, left } = qWhere(en, x), one = (swatch, name, label, cls) => `<span class="rpone ${cls}">${swatch}<span class="rpname">${label ? `<small>${esc(label)}</small>` : ""}<b>${esc(name)}</b></span></span>`;
  const other = st.prefer[x.fe.id] && x.prod?.id !== qFileProduct(x.fe)?.id, where = [at && !x.at && !s.ams_slot ? L("Slot {0}", at) : at, left != null ? L("{0} left", gkg(left)) : ""].filter(Boolean).map((t) => `<span class="nobr">${esc(t)}</span>`).join(" · ");
  return `<div class="drow rpfil qefil${x.state === "none" ? " rpmiss" : ""}"><dt>${other ? one(sw(x.fe.color), qFileName(x.fe), L("In the file"), "rpfrom") + `<span class="rparrow" aria-hidden="true">→</span>` + one(sw(x.prod), x.name, L("Replaced by"), "rpto") : one(sw(x.prod?.hex || x.fe.color), x.name, "", "")}<span class="sub rpg">${esc(gkg(x.need))}</span></dt>
    <dd><span class="qeat">${x.near ? `${esc(L("{0} instead of {1}", cname(x.near), x.prod ? cname(x.prod) : x.fe.type))}<br>` : ""}${x.state === "none" ? `<span class="warnc">${esc(L("Not in stock."))}</span>` : where}${x.state === "low" ? ` <span class="warnc nobr">${inIcon("alert")} ${esc(L("may not be enough"))}</span>` : ""}</span><button type="button" class="small" data-qswap="${x.fe.id}" aria-label="${esc(`${L("Change")}${COLON}${x.name}`)}">${L("Change")}</button></dd></div>`; }).join("")}</dl>`;
// how it prints: with the same choice as the window that starts a print; "auto" only where the printer decides itself
function qEditOpts(st, auto) {
  const mode = (k, label) => `<div class="drow rpsel"><dt>${esc(label)}</dt><dd><select data-qopt="${k}" aria-label="${esc(label)}">${[["auto", L("Auto")], ["on", L("On")], ["off", L("Off")]].map(([v, t]) => `<option value="${v}"${(st.opts[k] || "auto") === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></dd></div>`;
  const tgl = (k, label, on) => `<div class="drow tglrow"><label class="tgl"><input type="checkbox" role="switch" data-qopt="${k}"${on ? " checked" : ""}><span class="tglui" aria-hidden="true"></span>${esc(label)}</label></div>`;
  return `<h4 class="rsec">${L("Print options")}</h4>${detList([...(auto ? [mode("level", L("Bed leveling")), mode("flow", L("Flow dynamics"))] : [tgl("level", L("Bed leveling"), st.opts.level !== "off")]), tgl("lapse", L("Timelapse"), !!st.opts.lapse)])}`;
}
function qOptSet(st, t) {
  const k = t.dataset.qopt, v = t.type !== "checkbox" ? t.value : k === "lapse" ? t.checked : t.checked ? "auto" : "off";
  if (!v || v === "auto") delete st.opts[k]; else st.opts[k] = v;
}
