// "Preview" of "Prints at the time you want" in the news: the real window to plan a print (planAsk) and the real queue, with made-up data
// (demostage.js). A finger shows it: the clock is tapped, the wheels turn to a morning, the AMS dries before, planned. Then it is
// over by itself. Whoever taps meanwhile goes on alone; nothing is planned.
function openDemoPlan() {
  const world = demoPrinter({ file: { name: L("Key tag"), plates: [{ plate: 1, grams: 84, minutes: 215 }] }, pics: { 1: "static/news/part3.webp" }, queued: true }), HINT = L("Tap the clock and choose when it starts."), finger = demoFinger();
  const q = demoQueue(world, { hint: HINT, closed: finger.off }); if (!q) return finger.off();
  // the queue is drawn anew after every change: what it says now
  new MutationObserver(() => { const e = world.entries()[0]; q.say(!e ? "" : e.start_at ? L("It starts by itself, while you sleep or are out. Tap the clock to change it.") : HINT); }).observe(q.box, { childList: true });
  (async () => {
    await finger.wait(1800); await finger.tap(() => q.box.querySelector('[data-qa="plan"]'));
    const w = document.querySelector(".plandlg")?.closest(".dlgwrap"), part = (sel) => () => winTop() === w && w.querySelector(sel); if (!w) return finger.off();
    // half past six on the first morning that leaves the AMS its hours
    const d = new Date(); d.setHours(6, 30, 0, 0); while (d - Date.now() < 10 * 36e5) d.setDate(d.getDate() + 1);
    const days = Math.round((new Date(d).setHours(12) - new Date().setHours(12, 0, 0, 0)) / 864e5);
    await finger.wait(900);
    // the line of the value, the nearest one in a wheel that goes round, and how far it is
    for (const [i, k, n] of [[0, days, 99], [1, 6, 24], [2, 6, 12]]) {
      const el = w.querySelectorAll(".wheel")[i], lines = [...el.firstElementChild.children], now = Math.round(el.scrollTop / WHEEL_H), j = lines.map((x, at) => at).filter((at) => at % n === k).sort((a, b) => Math.abs(a - now) - Math.abs(b - now))[0];
      if (j == null || j === now) continue;
      await finger.wait(500); await finger.tap(() => winTop() === w && el, () => lines[j].click(), j > now ? -46 : 46);
    }
    await finger.wait(1300); const s = w.querySelector("[data-pdry]");
    if (s.querySelector('[value="8"]')) await finger.tap(part("[data-pdry]"), (x) => { x.value = "8"; x.dispatchEvent(new Event("input", { bubbles: true })); });
    await finger.wait(2300); await finger.tap(part("[data-pok]"));
    if (SET().plan_ask !== false) { await finger.wait(2300); await finger.tap(() => winTop() !== w && winTop()?.querySelector("[data-dok]")); }      // is the build plate empty?
    finger.end(() => q.win.close(null));
  })();
}
(window.NEWS_DEMOS ||= {}).plan = openDemoPlan;
