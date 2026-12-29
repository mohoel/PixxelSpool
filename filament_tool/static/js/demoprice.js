// "Preview" of "Selling price" in the news: the real window (price.js) with a made-up print (demostage.js). A finger goes
// up two steps, so one sees what changes, then it is over by itself; nothing is saved, copied or shared.
function openDemoPrice() {
  const end = demoStage({ data: { overview: { ...overview, settings: { ...SET(), price_hour: null } } },
    answer: (p, method, body) => method === "GET" ? undefined : p === "api/settings" ? { ...overview.settings, ...body } : p === "api/prints/-1" ? {} : undefined }); if (!end) return;
  const w = openPrice({ id: -1, name: L("Key tag"), grams: 84, cost: 1.68, power_cost: .14, minutes: 215, price: null, pic: "static/news/part3.webp" }), was = w.gone, more = w.box.querySelector('[data-pr="more"]');
  const finger = demoFinger(() => demoShut(w)); (async () => { await finger.wait(1500); await finger.tap(() => more); await finger.wait(900); await finger.tap(() => more); finger.end(() => demoShut(w)); })();
  w.box.addEventListener("click", (e) => { if (!e.target.closest('[data-pr="go"]')) return; e.stopImmediatePropagation(); toast(L("Only a preview.")); w.close(); }, true);
  w.gone = () => { finger.off(); was?.(); setTimeout(end); };      // after its last save, which ends in the example
}
(window.NEWS_DEMOS ||= {}).price = openDemoPrice;
