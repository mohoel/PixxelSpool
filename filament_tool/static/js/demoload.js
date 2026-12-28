// "Preview" of "Loading spools made easy" in the news: the real window of the queue (queueload.js) with made-up data (demostage.js).
// It opens at once and is over with it: the queue itself is not shown. The AMS is played, and only after a tap: nothing goes in or out by itself, that confused.
async function openDemoLoad() {
  if (openDemoLoad.on) return; openDemoLoad.on = true; const there = await loadPart("loading"); openDemoLoad.on = false; if (!there) return;
  const world = demoPrinter({ load: true, file: { name: "PixxelSpool", plates: [{ plate: 1, grams: 84, minutes: 215 }, { plate: 2, grams: 31, minutes: 70, prod: -4 }, { plate: 3, grams: 46, minutes: 95, prod: -5 }] }, pics: {} });
  const end = demoStage({ ...world, tag: L("Example, nothing is printed") }); if (!end) return;
  const page = $("#pqueue"); page.id = "pqueue-page";      // the card of the page behind stays as it is
  const goes = () => loadGoes().find((y) => y.spool === loadWin.at && !y.in), out = (e) => { const x = loadWin && e.target.closest?.('.loadqueue [data-ld="out"]') && goes(); if (x) world.takeOut(x.entity); };      // before the window asks the AMS
  document.addEventListener("click", out, true);
  let since = 0, last = "";
  const tick = setInterval(() => {
    const c = loadWin, x = c?.begun && !c.flash && goes(), reads = x && loadStage(x) === "reading" ? x.spool : "";      // "Swapped" was tapped: a moment later the AMS has read the new one
    if (reads !== last) { last = reads; since = Date.now(); }
    if (reads && Date.now() - since > 1800) { world.putIn([x]); loadDraw(); }
  }, 300);
  const over = () => { clearInterval(tick); document.removeEventListener("click", out, true); page.id = "pqueue"; end(); };
  await loadQueue(); await openLoad(); if (loadWin) loadWin.win.then(over); else over();
}
(window.NEWS_DEMOS ||= {}).load = openDemoLoad;
