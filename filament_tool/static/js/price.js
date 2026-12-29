// "Selling price": what a print would cost somebody else, a tap on the costs away. One figure instead of a form: filament and
// electricity as measured, plus an amount per print hour for wear and your work. Changed once and "Always use this", it is set up.
// Kept is only the amount (prices.py), never for whom or whether it was paid
const PRICE_STEPS = [[10, .5], [50, 1], [100, 5], [500, 10], [5000, 50], [50000, 500]];
const priceStep = (v) => (PRICE_STEPS.find(([to]) => v < to) || [0, 5000])[1];
const cents = (v) => Math.round(v * 100) / 100;
// up to an amount one would say
const priceUp = (v) => { v = cents(v); const s = priceStep(v - .001); return cents(Math.ceil(v / s - 1e-9) * s); };
const priceMore = (v) => { const s = priceStep(v); return cents(Math.floor(v / s + 1e-9) * s + s); };
const priceLess = (v) => { const s = priceStep(v - .001); return Math.max(0, cents(Math.ceil(v / s - 1e-9) * s - s)); };
// where the amount per hour starts: as much as 50 g of your filament cost, so it fits every currency
function priceHour0() {
  const kg = allSpools().map((s) => spoolPrice(s) > 0 ? spoolPrice(s) / (s.weight_g || s.net_g || FULL_G) * 1000 : 0).filter(Boolean).sort((a, b) => a - b), mid = (kg[kg.length >> 1] || 20) / 20;
  return +mid.toPrecision(mid < 1 ? 1 : 2) || 1;
}
const priceHour = () => SET().price_hour ?? priceHour0();
const priceOwnHour = () => SET().price_hour != null && cents(SET().price_hour) !== cents(priceHour0());
// below the amount: the way back from one of your own, and from an amount per hour of your own
function priceSay(v, idea, always, said) {
  const text = (t) => `<span class="sub">${esc(t)}</span>`, link = (a, t) => `<button type="button" class="link" data-pr="${a}">${esc(t)}</button>`;
  const reset = priceOwnHour() ? link("reset", L("Reset")) : ""; if (said) return text(said) + reset;
  if (v !== idea) return (always ? link("always", L("Always use this")) : "") + link("idea", L("Suggestion {0}", money(idea)));
  return text(reset ? L("{0} per print hour", money(priceHour())) : L("Suggestion")) + reset;
}
// a print of long ago without its time: from the grams, as fast as the others were
function priceMin(x) {
  if (x.minutes > 0) return x.minutes;
  const r = (prnLog?.prints || []).filter((p) => p.minutes > 0 && p.grams > 5 && p.state !== "failed").map((p) => p.grams / p.minutes).sort((a, b) => a - b);
  return x.grams / (r[r.length >> 1] || .45);
}
const priceIdea = (x) => priceUp(x.cost + (x.power_cost || 0) + priceHour() * priceMin(x) / 60);
const priceFor = (x) => x.price ?? priceIdea(x);
// x: {id | sha, plate; name, grams, cost, power_cost, minutes, price, pic, license}; what the tile "Costs" shows below, and its tap
const priceFoot = (x) => SET().price_hour != null || x.price != null ? L("Selling price {0}", `\u0001${money(priceFor(x))}\u0002`).replace("\u0001", "<b>").replace("\u0002", "</b>") : esc(L("Selling price"));
const priceable = (p) => p.state !== "failed" && p.grams > 0 && p.cost != null;

function openPrice(x) {
  const costs = cents(x.cost + (x.power_cost || 0)), mins = priceMin(x), idea = () => priceIdea(x);
  const why = () => L(x.power_cost ? "Filament and electricity, plus {0} per print hour for wear and your work, rounded up. Only a suggestion, not an invoice." : "Filament, plus {0} per print hour for wear and your work, rounded up. Only a suggestion, not an invoice.", money(priceHour()));
  let v = priceFor(x), said = "", wait;
  const w = winFrame("pricedlg", `<div class="prhead">${x.pic ? `<img${recolAttr(x.recolor)} src="${esc(x.pic)}" alt="">` : ""}<div class="grow"><h3>${esc(L("Selling price"))} ${ihelp(why())}</h3>
      <div class="sub">${esc([x.name, gkg(x.grams).replace(/ /g, "\u00a0"), ((x.minutes > 0 ? "" : "≈ ") + fmtMin(Math.max(1, Math.round(mins)))).replace(/ /g, "\u00a0")].filter(Boolean).join(" · "))}</div></div></div>
    <div class="prpick"><button type="button" class="prstep" data-pr="less" aria-label="${esc(L("Decrease"))}">−</button><div class="prnum"><button type="button" class="prsum" data-pr="type" title="${esc(L("Enter price"))}"></button></div><button type="button" class="prstep" data-pr="more" aria-label="${esc(L("Increase"))}">+</button></div>
    <div class="prsay" role="status"></div>
    <div class="prbar" aria-hidden="true"><i class="f"></i><i class="e"></i><i class="k"></i></div><div class="prparts"></div>
    ${noSale(x.license) ? `<p class="prlic">${inIcon("alert")}<span>${esc(L("Not for sale, only for non-commercial use"))}</span></p>` : ""}
    <button type="button" class="primary prgo" data-pr="go">${esc(priceShare() ? L("Share") : L("Copy"))}</button>`, { x: true, back: true, name: L("Selling price") });
  const pic = w.box.querySelector(".prhead img"); if (pic) pic.onerror = () => pic.remove();
  const q = (s) => w.box.querySelector(s), sum = q(".prsum"), box = q(".prnum");
  const digits = (el, text) => {      // only the digits that changed roll
    const was = [...el.querySelectorAll("i")].map((i) => i.dataset.c), up = +el.dataset.v < v; el.dataset.v = v; el.setAttribute("aria-label", text);
    const next = [...text]; el.innerHTML = next.map((c, i) => { const old = was[was.length - next.length + i]; return `<i data-c="${esc(c)}" aria-hidden="true"${was.length && old !== c && /\d/.test(c) ? ` class="${up ? "up" : "down"}"` : ""}>${esc(c)}</i>`; }).join("");
  };
  const fit = () => { sum.style.fontSize = ""; const k = (box.clientWidth - 12) / [...sum.children].reduce((n, i) => n + i.getBoundingClientRect().width, 0); if (k < 1) sum.style.fontSize = `${Math.floor(46 * k)}px`; };      // a long amount gets smaller, never cut
  const draw = () => {
    const keep = cents(v - costs), all = Math.max(v, costs) || 1, less = keep < 0;
    digits(sum, money(v)); fit();
    const hint = q(".prhead .ihelp"); if (hint) hint.dataset.ihelp = why();
    q(".prsay").innerHTML = priceSay(v, idea(), !less && mins > 0, said);
    q(".prbar .f").style.flexGrow = x.cost / all; q(".prbar .e").style.flexGrow = (x.power_cost || 0) / all; q(".prbar .e").hidden = !(x.power_cost > 0); q(".prbar .k").style.flexGrow = Math.max(0, keep) / all; q(".prbar .k").hidden = keep <= 0;
    const part = (c, label, val) => `<span class="${c}"><small>${esc(label)}</small><b>${esc(money(val))}</b></span>`;
    q(".prparts").innerHTML = part("f", L("Filament"), x.cost) + (x.power_cost > 0 ? part("e", L("Electricity"), x.power_cost) : "") + (less ? part("k less", L("Loss"), -keep) : part("k", L("Profit"), keep));
  };
  // it counts at once; the suggestion itself is not kept, it goes on with the costs. Unless its file has a price, which would count instead
  let sent = x.price ?? null, line = Promise.resolve(true);
  const save = (own = v === idea() && x.file_price == null ? null : v) => {
    clearTimeout(wait); wait = 0;
    if (sent === own) return line;
    const before = line; sent = own; return line = before.then(() => sent === own ? send(own) : true);      // one after the other, on a slow line the last one counts
  };
  const send = async (own) => {
    try { await api(x.id ? `api/prints/${x.id}` : `api/archive/${x.sha}`, { method: "PATCH", body: x.id ? { price: own } : { price: own, plate: x.plate } }); } catch (e) { if (sent === own) sent = x.price ?? null; toast(tr(e.message)); return false; }
    x.price = own; x.done?.(own); return true;
  };
  const set = (n) => { v = Math.min(1e6, Math.max(0, cents(n))); said = ""; draw(); clearTimeout(wait); wait = setTimeout(save, 500); };
  const always = async (rate) => { if (!await saveSettingsQuiet({ price_hour: rate })) return false; x.done?.(x.price); return true; };
  const type = () => {
    const inp = document.createElement("input"); let over = false;
    Object.assign(inp, { className: "prin", value: v.toLocaleString(NUMLOC(), { useGrouping: false, minimumFractionDigits: 2, maximumFractionDigits: 2 }), inputMode: "decimal", autocomplete: "off" }); inp.setAttribute("aria-label", L("Selling price"));
    const end = (take) => { if (over) return; over = true; const n = parseFloat(plainNum(inp.value)); inp.remove(); sum.hidden = false; if (take && n >= 0 && cents(n) !== v) set(n); };
    inp.onblur = () => end(true);
    inp.onkeydown = (e) => { if (e.key === "Enter" || e.key === "Escape") { e.preventDefault(); e.stopPropagation(); end(e.key === "Enter"); sum.focus(); } };
    sum.hidden = true; box.append(inp); inp.focus(); inp.select();
  };
  // held down it goes on, faster and faster
  let turn; const stop = () => { clearTimeout(turn); turn = 0; };
  const step = (k) => set(k === "more" ? priceMore(v) : priceLess(v));
  w.box.querySelectorAll(".prstep").forEach((b) => {
    let held = false;
    b.onpointerdown = (e) => { if (e.button) return; held = false; let ms = 420; const go = () => { held = true; step(b.dataset.pr); ms = Math.max(55, ms * .72); turn = setTimeout(go, ms); }; stop(); turn = setTimeout(go, ms); };
    b.onpointerup = b.onpointerleave = b.onpointercancel = stop; b.oncontextmenu = (e) => e.preventDefault();
    b.onclick = () => { stop(); if (!held) step(b.dataset.pr); held = false; };
  });
  w.gone = stop; w.then(() => { stop(); if (wait) save(); });
  w.box.addEventListener("click", async (e) => {
    const a = e.target.closest("[data-pr]")?.dataset.pr;
    if (a === "type") type();
    if (a === "idea") set(idea());
    if (a === "reset") { if (await always(null)) set(idea()); }
    if (a === "always") {
      const rate = (v - costs) / (mins / 60); clearTimeout(wait); wait = 0;
      if (!await always(rate)) return;
      await save(); said = L("From now on {0} per print hour", money(rate)); draw();
    }
    if (a === "go") {
      const name = x.name || L("Print job"), text = L("{0}: {1} ({2} of filament, {3} print time)", name, money(v), gkg(x.grams), fmtMin(Math.max(1, Math.round(mins))));
      if (priceShare()) { try { await navigator.share({ text }); } catch (err) { if (err.name === "AbortError") return; copyText(text, L("Copied: {0}, {1}", name, money(v))); } } else copyText(text, L("Copied: {0}, {1}", name, money(v)));
      if (SET().price_hour == null) await always(priceHour());
      await save(v); w.close();      // named to somebody: it stays, whatever the costs do
    }
  });
  draw(); return w;
}
// the sheet to share with is for the finger, a computer copies
const priceShare = () => !!navigator.share && matchMedia("(pointer: coarse)").matches;
// the costs of a recorded print are not known: a spool without a price
async function askPrice(p) {
  const d = (p.detail || []).find((r) => r.grams > 0 && r.cost == null && r.spool_id), s = d && (allSpools().find((x) => x.id === d.spool_id) || await api(`api/spools/${d.spool_id}`).catch(() => null));      // used up by now
  if (!s) return false;
  await editPrice(s); return true;
}
