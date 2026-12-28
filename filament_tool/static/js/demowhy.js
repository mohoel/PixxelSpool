// "Preview" of "What happened?" in the news: the part of the printer's card that asks after a print that was not finished
// (whyfailed.js), with a made-up print (demostage.js). A tap answers it, a tap on the answer changes it; nothing is saved.
function openDemoWhy() {
  const over = { id: -1, reached: 62, grams: 38, cost: .76, reason: null, by_printer: false, nth: 0, line: "PLA" }, ASK = L("Tap what went wrong. Your statistics then show you what happens most often.");
  let w = null;
  const draw = () => {
    w.box.querySelector(".dwbox").innerHTML = whyBox({ id: "demo", over });
    w.box.querySelector(".demohint").textContent = !over.reason ? ASK : over.reason === "fine" ? L("This print does not count as failed.") : L("The reason then shows up in your statistics, too. Tap it to choose another one.");
  };
  const end = demoStage({ answer: (p, method, body) => { if (p !== "api/prints/-1" || method !== "PATCH") return undefined; over.reason = body.reason || null; setTimeout(() => w.box.isConnected && draw()); return {}; } }); if (!end) return;
  w = winFrame("orderdlg demowhy", `<div class="dwhead"><img src="static/news/part2.webp" alt=""><span class="grow"><b>${esc(L("Broom holder"))}</b><span class="sub">P2S · ${esc(L("Print cancelled"))}</span></span></div><div class="dwbox"></div><p class="sub demohint" role="status"></p>`, { x: true, name: L("What happened?") });
  // the taps end here: outside of an example the whole page listens for them, with the prints of the real printers
  w.box.addEventListener("click", (e) => {
    const one = e.target.closest("[data-why]"), all = e.target.closest("[data-whyall]"); if (!one && !all) return; e.stopPropagation(); e.preventDefault();
    if (one) whySave(-1, one.dataset.why); else whyPick({ state: "failed", ...over });
  });
  draw(); w.then(end);
}
(window.NEWS_DEMOS ||= {}).why = openDemoWhy;
