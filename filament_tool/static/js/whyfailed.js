// "What happened?" after a print that was not finished: asked once in the printer's card, never by itself in a window. The answer,
// or what the printer said, stands there with one piece of advice; it can be changed there and in the print's own card (misprints.py)
const WHY_ICO = Object.fromEntries(Object.entries({
  spaghetti: '<path d="M2.5 20.6h19"/><path d="M12 2.5v4c0 3-7 1.5-7 5 0 3 9 3 11 .5s-1-5-3-3-1 7 3 7 4-4.5 1-5.5-9 1-10 4 3 4.5 6 3.5"/>',
  warp: '<path d="M2.5 20.6h19"/><path d="M3.4 9.2c2.6 2.5 5.4 3.7 8.6 3.7s6-1.2 8.6-3.7v4.4c-2.6 2.5-5.4 3.7-8.6 3.7s-6-1.2-8.6-3.7z"/>',
  loose: '<path d="M2.5 20.6h19"/><rect x="8.2" y="6.9" width="11" height="11" rx="1.8" transform="rotate(-17 8.2 17.9)"/>',
  clog: '<path d="M6.4 2.6h11.2v6l-3.7 5h-3.8l-3.7-5z"/><path d="m9.8 17.2 4.4 4.4M14.2 17.2l-4.4 4.4"/>',
  stuck: '<path d="M2 18.6c8 0 14.1-3.2 14.1-8.7a4.1 4.1 0 0 0-8.2 0c0 5.5 6.1 8.7 14.1 8.7"/>',
  ugly: '<path d="M3 7.5c1.5-1.6 3-1.6 4.5 0s3 1.6 4.5 0 3-1.6 4.5 0 3 1.6 4.5 0M3 12.5c1.5-1.6 3-1.6 4.5 0s3 1.6 4.5 0 3-1.6 4.5 0 3 1.6 4.5 0M3 17.5c1.5-1.6 3-1.6 4.5 0s3 1.6 4.5 0 3-1.6 4.5 0 3 1.6 4.5 0"/>',
  empty: '<circle cx="12" cy="12" r="8.8" stroke-dasharray="4 3.1"/><circle cx="12" cy="12" r="2.6"/>',
  power: '<path d="M13.2 2.8 6.2 13.3h5l-.7 7.9 7.3-10.7h-5.2z"/>',
  other: '<path d="M5.5 12h.01M12 12h.01M18.5 12h.01" stroke-width="2.6"/>',
  fine: '<circle cx="12" cy="12" r="8.8"/><path d="m8.2 12.3 2.6 2.6 5-5.4"/>',
  none: '<circle cx="12" cy="12" r="8.8"/><path d="M9.7 9.7a2.4 2.4 0 1 1 3.5 2.1c-.8.4-1.2.9-1.2 1.7M12 16.5v.01"/>',
}).map(([k, d]) => [k, `<svg class="whysvg" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`]));
const whyName = (k) => ({ spaghetti: L("Spaghetti"), loose: L("Came loose"), warp: L("Warping"), clog: L("Nozzle clogged"), stuck: L("Filament got stuck"), ugly: L("Poor quality"), empty: L("Filament ran out"),
  power: L("Power outage"), other: L("Something else"), fine: L("Nothing wrong"), none: L("Not specified") })[k] || L("Something else");
// from the third time with the same filament on another piece of advice
const whyTip = (o) => (o.nth > 2 ? { loose: L("Give the part a brim in Bambu Studio, then it holds better."), warp: L("Set the build plate 5 °C warmer in Bambu Studio."), clog: L("Clean the nozzle or fit a new one."),
  stuck: L("Hold the loose end when you take the spool out. Then nothing slips under it.") } : {})[o.reason] || ({ spaghetti: L("Look in Bambu Studio whether every overhang has supports."), warp: L("Give the part a brim in Bambu Studio and keep drafts away from the printer."), loose: L("Wash the build plate with dish soap."),
  clog: L("Unload the filament, cut the tip straight and load it again."), stuck: L("Turn the spool by hand. If it catches, one loop lies under another."),
  ugly: L("Dry the filament. Damp filament strings and turns rough."), empty: L("Weigh the new spool briefly. Then you know beforehand whether it will do."),
  fine: L("Does not count as a failed print.") })[o.reason] || "";
const whyNote = (o) => [o.by_printer ? L("Noticed by the printer") : "", o.nth > 2 && o.line ? L("{0} times now with {1}", o.nth, o.line) : ""].filter(Boolean).join(" · ");
// a recorded print that went wrong: one that was not finished, unless nothing was wrong or printed yet, or a finished one with a reason
const whyNil = (p) => p.state === "failed" && !p.reason && p.reached != null && p.reached < 1;
const whyBad = (p) => p.state === "failed" ? p.reason !== "fine" && !whyNil(p) : !!p.reason;
// what the lists say of it
const whyState = (p) => whyBad(p) ? `<span class="badc">${esc(p.reason ? whyName(p.reason) : L("not successful"))}</span>` : p.reason ? `<span>${esc(whyName(p.reason))}</span>` : whyNil(p) ? `<span>${esc(L("Cancelled"))}</span>` : p.skipped ? `<span class="warnc">${esc(skipTxt(p))}</span>` : "";
// answered by the user: the card calms down
const whyDone = (p) => !!p.over?.reason && !p.over.by_printer;

// the part of the printer's card: how far it got and what it used, then the question or the answer
function whyBox(p) {
  const o = p.over; if (!o) return "";
  // the four to tap at once: a clog or a tangle the printer mostly says itself
  const ask4 = () => `<div class="whyhead"><h4 id="whyq-${esc(p.id)}">${esc(L("What happened?"))}</h4><button type="button" class="whyall" data-whyall="${o.id}">${esc(L("All reasons"))} <span class="chev" aria-hidden="true">›</span></button></div>
    <div class="whyrow" role="group" aria-labelledby="whyq-${esc(p.id)}">${["spaghetti", "loose", "warp", "fine"].map((k) => `<button type="button" data-why="${k}" data-whyof="${o.id}"><span class="whyic">${WHY_ICO[k]}</span><small lang="${esc(LANG)}">${esc(whyName(k))}</small></button>`).join("")}</div>`;
  const told = () => { const note = whyNote(o), tip = whyTip(o);
    return `<button type="button" class="whyline" data-whyall="${o.id}" title="${esc(L("Choose the reason"))}"><span class="whyic${o.reason === "fine" ? "" : " on"}">${WHY_ICO[o.reason] || WHY_ICO.other}</span><span class="grow"><b>${esc(whyName(o.reason))}</b>${note ? `<span class="sub">${esc(note)}</span>` : ""}${tip ? `<span class="whytip">${esc(tip)}</span>` : ""}</span><span class="chev" aria-hidden="true">›</span></button>
      ${o.archive && lanCtl(p.id) && o.reason !== "fine" ? `<button type="button" class="primary whyagain" data-whyagain="${esc(o.archive)}" data-plate="${o.plate || ""}" data-prn="${esc(srName(p))}">${esc(L("Print again"))}</button>` : ""}
      ${o.archive && o.queued ? `<button type="button" class="whyqueue" data-whyqueue="${esc(o.archive)}" data-plate="${o.plate || ""}" data-pid="${esc(p.id)}"${o.queued === "again" ? " disabled" : ""}>${esc(o.queued === "again" ? L("Waits in the queue again") : L("Queue again"))}</button>` : ""}`; };
  return `<div class="scline stop"><i style="width:${Math.max(0, Math.min(100, o.reached || 0))}%"></i></div><div class="scend"><span>${esc(L("at {0} %", Math.round(o.reached || 0)))}</span><span>${[o.grams ? gkg(o.grams) : "", o.grams && o.cost != null ? money(o.cost) : ""].filter(Boolean).map(esc).join(" · ")}</span></div>
    <div class="why">${o.reason ? told() : ask4()}</div>`;
}
// where a recorded print is known here: the printers' cards, the open card of a print and the lists
const whyHolders = (id) => [...(printerData?.printers || []).map((p) => p.over).filter((o) => o?.id === id), ...(prnLog?.prints || []).filter((p) => p.id === id),
  ...(printSheet ? [printSheet.p, ...(printSheet.same?.prints || [])].filter((p) => p.id === id) : [])];
async function whySave(id, reason) {
  try { await api(`api/prints/${id}`, { method: "PATCH", body: { reason } }); } catch (e) { toast(tr(e.message)); return false; }      // the question stays, a second tap does it
  for (const h of whyHolders(id)) Object.assign(h, { reason: reason || null, by_printer: false, nth: 0 });
  strip.draw(); drawPrinter();
  loadPrinter(); printsChanged(); if (printSheet?.p.id === id) reloadPrint();
  return true;
}
// the copy from the queue that went wrong waits there again, with the spools and settings chosen for it
async function whyQueue(b) {
  b.disabled = true;
  try { await api("api/queue/again", { method: "POST", body: { printer: b.dataset.pid, sha: b.dataset.whyqueue, plate: +b.dataset.plate } }); } catch (e) { b.disabled = false; toast(tr(e.message)); return; }
  for (const p of printerData?.printers || []) if (p.id === b.dataset.pid && p.over) p.over.queued = "again";
  toast(L("Added to the queue")); strip.draw(); drawPrinter(); loadQueue();
}
// all reasons to choose from: for a finished print the ones that fit it, "Nothing wrong" stands for it as it is
async function whyPick(p) {
  const over = p.state === "finish", all = over ? ["ugly", "warp", "loose", "spaghetti", "clog", "stuck", "other", "fine"] : ["spaghetti", "loose", "warp", "clog", "stuck", "ugly", "empty", "power", "other", "fine"], now = p.reason || (over ? "fine" : "");
  const k = await ask(`<p class="sub whysub">${esc(L("Your statistics show you what goes wrong most often."))}</p>`, { title: L("What happened?"), block: true, cls: "simple whydlg", choices: all.map((x) => ({ label: whyName(x), value: x, on: x === now, ico: WHY_ICO[x] })) });
  if (!k || k === now && !p.by_printer) return;
  return whySave(p.id, over && k === "fine" ? "" : k);
}
document.addEventListener("click", (e) => {
  const one = e.target.closest?.("[data-why]"), all = e.target.closest?.("[data-whyall]"), again = e.target.closest?.("[data-whyagain]"), queue = e.target.closest?.("[data-whyqueue]"); if (!one && !all && !again && !queue) return;
  e.preventDefault();
  if (one) return void whySave(+one.dataset.whyof, one.dataset.why);
  if (queue) return void whyQueue(queue);
  if (again) return void printAgain(again.dataset.whyagain, { printer: again.dataset.prn, plate: +again.dataset.plate || undefined });
  const o = whyHolders(+all.dataset.whyall)[0]; if (o) whyPick({ state: "failed", ...o });
});
