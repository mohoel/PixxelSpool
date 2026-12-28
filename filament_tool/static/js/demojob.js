// "Preview" of "Edit your print jobs" in the news: the real queue and its window "Edit job" with made-up data (demostage.js). A finger shows
// it: the print is tapped, another spool chosen, the picture gets its color, saved. Then it is over by itself. Whoever taps meanwhile goes on alone and closes it; nothing is printed.
function openDemoJob() {
  const world = demoPrinter({ file: { name: L("Key tag"), plates: [{ plate: 1, grams: 84, minutes: 215 }] }, pics: { 1: "static/news/part3.webp" }, queued: true }), HINT = L("Tap the print to change it."), finger = demoFinger();
  const q = demoQueue(world, { hint: HINT, closed: finger.off }); if (!q) return finger.off();
  new MutationObserver(() => { const e = world.entries()[0]; q.say(!e ? "" : e.prefer[1] || e.copies > 1 || Object.keys(e.opts).length || e.start_at ? L("Saved. Tap the print again if you change your mind.") : HINT); }).observe(q.box, { childList: true });
  const top = (sel) => () => winTop()?.querySelector(sel);
  (async () => {
    await finger.wait(1800); await finger.tap(top('[data-qa="edit"] .qname'));
    await finger.wait(1900); await finger.tap(top("[data-qswap]"));
    await finger.wait(1700); await finger.tap(top('[data-qpick="-2"]'));
    await finger.wait(2300); await finger.tap(top("[data-dok]"));
    await finger.wait(3200); if (winTop() === q.win.wrap) q.win.close(null); finger.off();      // long enough to see what has changed
  })();
}
(window.NEWS_DEMOS ||= {}).job = openDemoJob;
