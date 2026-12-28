// "Preview" of "Loading spools made easy" in the news: the real queue, its row "Load 3 spools" and the real window behind it
// (queueload.js) with made-up data (demostage.js). The AMS is played: a moment after a slot is asked for, it sees the spool, or that the old one is out.
async function openDemoLoad() {
  if (openDemoLoad.on) return; openDemoLoad.on = true;
  const src = (n) => `static/news/part${n}.webp`;
  // the pictures of the file are orange, two of its plates print in another color
  const dyed = (n, to) => new Promise((done) => { const im = new Image(), end = () => done(im.src || src(n)); im.onerror = end; im.onload = () => { im.onload = null; im.dataset.recol = JSON.stringify([[1, "#FF8A56", to]]); dye(im); setTimeout(end, 60); }; im.src = src(n); });
  const [white, pink] = await Promise.all([dyed(2, "#F4F3EF"), dyed(1, "#E72D72")]); openDemoLoad.on = false;
  const world = demoPrinter({ load: true, file: { name: "PixxelSpool", plates: [{ plate: 1, grams: 84, minutes: 215 }, { plate: 2, grams: 31, minutes: 70, prod: -4 }, { plate: 3, grams: 46, minutes: 95, prod: -5 }] }, pics: { 1: src(3), 2: white, 3: pink } });
  const goes = () => loadGoes().find((y) => y.spool === loadWin.at && !y.in), out = (e) => { const x = loadWin && e.target.closest?.('.loadqueue [data-ld="out"]') && goes(); if (x) world.takeOut(x.entity); };      // before the window asks the AMS
  document.addEventListener("click", out, true);
  let first = 0, tick = 0, since = 0, last = "";
  const q = demoQueue(world, { hint: L("The queue tells you which spools it needs. Tap the row."), closed: () => { clearTimeout(first); clearInterval(tick); document.removeEventListener("click", out, true); loadWin?.win.close(null, true); } }); if (!q) return document.removeEventListener("click", out, true);
  new MutationObserver(() => { if (queueData && !queueData.load?.length) q.say(L("Everything is loaded. The prints can start.")); }).observe(q.box, { childList: true });
  q.win.box.addEventListener("pointerdown", () => clearTimeout(first)); q.win.box.addEventListener("keydown", () => clearTimeout(first));
  first = setTimeout(() => { if (!q.win.wrap._gone && winTop() === q.win.wrap) openLoad(); }, 1800);
  tick = setInterval(() => {
    const c = loadWin, x = c?.begun && !c.flash && goes(), what = x && loadStage(x), now = `${x?.spool} ${what}`;
    if (now !== last) { last = now; since = Date.now(); }
    if (x && what === "out" && Date.now() - since > 5200) { world.takeOut(x.entity); loadDraw(); }
    else if (x && (what === "in" && Date.now() - since > 4200 || what === "reading" && Date.now() - since > 1800)) { world.putIn([x]); loadDraw(); }
  }, 300);
}
(window.NEWS_DEMOS ||= {}).load = openDemoLoad;
