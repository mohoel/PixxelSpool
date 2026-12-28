// "Preview" of "Selling price" in the news: the real window (price.js) with a made-up print (demostage.js). It goes up two steps by
// itself, so one sees what changes; nothing is saved, copied or shared.
function openDemoPrice() {
  const end = demoStage({ data: { overview: { ...overview, settings: { ...SET(), price_hour: null } } },
    answer: (p, method, body) => method === "GET" ? undefined : p === "api/settings" ? { ...overview.settings, ...body } : p === "api/prints/-1" ? {} : undefined }); if (!end) return;
  const w = openPrice({ id: -1, name: L("Key tag"), grams: 84, cost: 1.68, power_cost: .14, minutes: 215, price: null, pic: "static/news/part3.webp" }), was = w.gone, more = w.box.querySelector('[data-pr="more"]');
  let timers = [900, 1700].map((ms) => setTimeout(() => { more.click(); if (!calmOn()) more.animate([{ transform: "none" }, { transform: "scale(.9)" }, { transform: "none" }], 260); }, ms)); const stop = () => { timers.forEach(clearTimeout); };
  for (const e of ["pointerdown", "keydown"]) w.box.addEventListener(e, stop, true);
  w.box.addEventListener("click", (e) => { if (!e.target.closest('[data-pr="go"]')) return; e.stopImmediatePropagation(); toast(L("Only a preview.")); w.close(); }, true);
  w.gone = () => { stop(); was?.(); setTimeout(end); };      // after its last save, which ends in the example
}
(window.NEWS_DEMOS ||= {}).price = openDemoPrice;
