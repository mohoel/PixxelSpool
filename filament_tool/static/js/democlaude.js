// "Preview" of "Text for Claude" in the news: the real window (textclaude.js) with the spools and the printer of the examples
// (demostage.js). A wish is typed by itself, the text below follows. Nothing is copied.
function openDemoClaude() {
  const world = demoPrinter({ file: { name: "PixxelSpool", plates: [{ plate: 1, grams: 46, minutes: 95 }] }, pics: {}, queued: true }), pr = { id: "demo", name: "P2S", printer_name: "P2S", model: "P2S", status: "connected", mounted: [{ diameter: .4 }] };
  const end = demoStage({ ...world, tag: L("Example. You find it under Jobs › Plan a project"), data: { ...world.data, printerData: { printers: [pr] } }, answer: async (p, method, body) => {
    if (p === "api/printer") throw new Error("");      // as if it got lost: the cards of the real printers stay, and nobody takes this one for a new printer
    if (p === "api/stats") return { months: [] }; if (p.startsWith("api/prints/list")) return { prints: [] };      // his own prints have no place in it
    return world.answer(p, method, body); } }); if (!end) return;
  const mine = { ...TC, picked: new Set(TC.picked), on: { model: new Set(TC.on.model), ask: new Set(TC.on.ask) } };
  Object.assign(TC, { kind: "model", wish: "", printer: "", from: "all", picked: new Set(), size: "", fit: "", on: { model: new Set(["colors", "printer"]), ask: new Set(["colors"]) } });
  openTextClaude(); const w = tcWin; if (!w) { Object.assign(TC, mine); return end(); }
  const wish = L("A holder for my headphones, to screw under the desk"); let n = 0, t = 0;
  const type = () => { const ta = w.box.querySelector(".tcwish"); if (!ta || n >= wish.length) return; n = calmOn() ? wish.length : n + 1; ta.value = wish.slice(0, n); ta.dispatchEvent(new Event("input", { bubbles: true })); t = setTimeout(type, 34); };
  t = setTimeout(type, 900); for (const e of ["pointerdown", "keydown"]) w.box.addEventListener(e, () => clearTimeout(t), true);
  w.gone = () => { clearTimeout(t); Object.assign(TC, mine); end(); };
}
(window.NEWS_DEMOS ||= {}).claude = openDemoClaude;
