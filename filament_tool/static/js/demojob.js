// "Preview" of "Edit your print jobs" in the news: the real queue and its window "Edit job" with made-up data (demostage.js). It opens
// by itself and chooses another spool, the picture gets its color; every bit can be changed, nothing is printed.
function openDemoJob() {
  const world = demoPrinter({ file: { name: L("Key tag"), plates: [{ plate: 1, grams: 84, minutes: 215 }] }, pics: { 1: "static/news/part3.webp" }, queued: true });
  let first = 0, own = false; const HINT = L("Tap the print to change it.");
  const q = demoQueue(world, { hint: HINT, closed: () => { own = true; clearTimeout(first); } }); if (!q) return;
  new MutationObserver(() => { const e = world.entries()[0]; q.say(!e ? "" : e.prefer[1] || e.copies > 1 || Object.keys(e.opts).length || e.start_at ? L("Saved. Tap the print again if you change your mind.") : HINT); }).observe(q.box, { childList: true });
  const mine = () => { own = true; }; for (const e of ["pointerdown", "keydown"]) q.win.box.addEventListener(e, mine, { once: true });
  const step = (ms) => new Promise((r) => { first = setTimeout(r, ms); });
  (async () => {
    await step(1200); if (own || winTop() !== q.win.wrap || !queueData?.entries.length) return;
    qEditOpen(queueData.entries[0]); await step(300);
    const w = document.querySelector(".qadddlg")?.closest(".dlgwrap"); if (!w) return;
    for (const e of ["pointerdown", "wheel", "keydown"]) w.addEventListener(e, mine, { passive: true, capture: true });
    await step(1300); if (own || winTop() !== w) return; w.querySelector("[data-qswap]")?.click();
    await step(1500); const pick = winTop(); if (!own && pick?.querySelector(".qpicks")) pick.querySelector('[data-qpick="-2"]')?.click();
  })();
}
(window.NEWS_DEMOS ||= {}).job = openDemoJob;
