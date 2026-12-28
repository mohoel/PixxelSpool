// The firmware of a printer: which one is newer and how it gets there. PixxelSpool sends nothing, the update starts on the printer
const fwRuns = (p) => !!p.updating;
const fwSay = (p) => (p.updating.restart ? L("It restarts") : L("Installing firmware"));
// what the card shows instead of a job; its head says already what the printer does
function fwBox(p) {
  const u = p.updating, pct = u.pct;
  return `<div class="fwbox" role="status"><div class="fwline${pct == null ? " run" : ""}"><i${pct == null ? "" : ` style="width:${pct}%"`}></i></div><div class="fwend"><span>${pct == null ? "" : `${pct} %`}</span><span>${esc(L("Leave it on"))}</span></div></div>`;
}
// the row in the window of a printer
function fwRow(p) {
  const f = p.firmware, line = (sub, more = "", cls = "") => `<div class="ordline nowiz fwrow"><span>${L("Firmware")}<small class="ohint${cls}">${esc(sub)}</small></span>${more}</div>`;
  if (fwRuns(p)) return `${line([p.updating.restart ? fwSay(p) : "", p.updating.pct == null ? "" : `${p.updating.pct} %`, L("Leave it on")].filter(Boolean).join(" · "))}<div class="fwline nowiz${p.updating.pct == null ? " run" : ""}"><i${p.updating.pct == null ? "" : ` style="width:${p.updating.pct}%"`}></i></div>`;
  return !f ? "" : f.new ? line(L("New: {0}", f.new), `<button type="button" class="small" data-fwhow="${esc(p.id)}">${esc(L("Show how"))}</button>`, " fwnew") : line(f.now);
}
function fwHow(p) {
  const f = p.firmware, a1 = bbFamOf(p.serial) === "a1", hex = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8 20 7.4v9.2l-8 4.6-8-4.6V7.4z"/><circle cx="12" cy="12" r="3.2"/></svg>`;
  const way = `<span class="bbway">${a1 ? "" : `<b>${hex}</b><i aria-hidden="true">›</i>`}${a1 ? `<b>${esc(L("Settings"))}</b><i aria-hidden="true">›</i>` : ""}<b>${esc(L("Firmware"))}</b></span>`, step = (n, t, more = "") => `<li${more ? ' class="more"' : ""}><i>${n}</i><span class="grow">${t}</span>${more}</li>`;
  winFrame("fwdlg", `<h3>${esc(L("Update the {0}", p.name))}</h3><p class="sub fwfrom">${esc(f.now)} <span aria-hidden="true">→</span> <b>${esc(f.new)}</b></p>
    <p>${esc(L("You do this on the printer itself or in Bambu Handy."))}</p>${way}
    ${f.asof ? `<p class="fwcard">${esc(L("In LAN-only mode it does not get updates by itself. Then the memory card works:"))}</p>
      <ol class="fwsteps">${step(1, esc(L("Get the file for the {0}", p.model || p.name)), `<a class="btn small" href="https://bambulab.com/en/support/firmware-download/all" target="_blank" rel="noopener">Bambu Lab ${icoSvg("out")}</a>`)}
      ${step(2, `${esc(a1 || bbFamOf(p.serial) === "p1" || /^X1/.test(p.model || "") ? L("Copy it to the SD card") : L("Copy it to the USB stick"))}<small>${esc(L("Do not unpack or rename it"))}</small>`)}
      ${step(3, `${esc(L("Put it into the printer, then there:"))}${way}`)}</ol>` : ""}
    <p class="sub fwtime">${esc(L("It takes about 20 minutes. Leave the printer on until then."))}</p>`, { x: true, back: true, name: L("Update the {0}", p.name) });
}
document.addEventListener("click", (e) => { const b = e.target.closest("[data-fwhow]"), p = b && (bbCfg.printers || []).find((x) => x.id === b.dataset.fwhow); if (p?.firmware) fwHow(p); });
