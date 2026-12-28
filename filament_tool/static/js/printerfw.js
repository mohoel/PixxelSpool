// The firmware of a printer: which one is newer and how it gets there. Without the cloud PixxelSpool
// puts the update file onto its card (fwfile.py); the update always starts on the printer
const fwRuns = (p) => !!p.updating;
const fwSay = (p) => (p.updating.restart ? L("It restarts") : L("Installing firmware"));
// what the card shows instead of a job; its head says already what the printer does
function fwBox(p) {
  const u = p.updating, pct = u.pct;
  return `<div class="fwbox" role="status"><div class="fwline${pct == null ? " run" : ""}"><i${pct == null ? "" : ` style="width:${pct}%"`}></i></div><div class="fwend"><span>${pct == null ? "" : `${pct} %`}</span><span>${esc(L("Leave it on"))}</span></div></div>`;
}
// where a printer keeps its files (Bambu Lab's wiki, "USB Flash Drive Specifications" and the pages about offline updates):
// X1, P1, A1 and A2 take a microSD card; H2, H3, P2S, P3C and X2D a USB stick
const fwSd = (p) => /^(X1|P1|A1|A2)/.test(p.model || "");
const fwOn = (p) => fwSd(p) ? L("The update file is on the SD card") : L("The update file is on the USB stick");
const FW_UP = {};       // printer -> share of the file that went from here to PixxelSpool
const fwPart = (p) => FW_UP[p.id] != null ? FW_UP[p.id] * .3 : p.firmware?.file?.going != null ? .3 + p.firmware.file.going * .7 : null;
const fwBar = (x) => `<div class="fwline nowiz"><i style="width:${Math.round(x * 100)}%"></i></div>`;
// the row in the window of a printer
function fwRow(p) {
  const f = p.firmware, line = (sub, more = "", cls = "") => `<div class="ordline nowiz fwrow"><span>${L("Firmware")}<small class="ohint${cls}">${esc(sub)}</small></span>${more}</div>`;
  if (fwRuns(p)) return `${line([p.updating.restart ? fwSay(p) : "", p.updating.pct == null ? "" : `${p.updating.pct} %`, L("Leave it on")].filter(Boolean).join(" · "))}<div class="fwline nowiz${p.updating.pct == null ? " run" : ""}"><i${p.updating.pct == null ? "" : ` style="width:${p.updating.pct}%"`}></i></div>`;
  // done with it: the file on the card is only in the way
  const left = f?.file?.name && !f.new && fwPart(p) == null ? `<div class="ordline nowiz fwrow"><span>${esc(L("Update file"))}<small class="ohint">${esc([fwSd(p) ? L("Still on the SD card") : L("Still on the USB stick"), fmtSize(f.file.size)].filter(Boolean).join(" · "))}</small></span><button type="button" class="small" data-fwdel="${esc(p.id)}">${esc(L("Delete"))}</button></div>` : "";
  return !f ? "" : f.new ? line(L("New: {0}", f.new), `<button type="button" class="small" data-fwhow="${esc(p.id)}">${esc(L("Show how"))}</button>`, " fwnew") : line(f.now) + left;
}
// step 2: the file goes to PixxelSpool, which puts it onto the card
function fwFile(p) {
  const f = p.firmware.file || {}, part = fwPart(p), sd = fwSd(p), i = (t) => `<i>2</i><span class="grow">${t}</span>`;
  const pick = (t) => `<label class="btn small fwpick" tabindex="0" role="button">${esc(t)}<input type="file" accept=".zip,application/zip" data-fwfile="${esc(p.id)}" hidden></label>`;
  if (part != null) return i(`${esc(sd ? L("Copying it to the SD card") : L("Copying it to the USB stick"))}<small>${esc(`${Math.round(part * 100)} %`)}</small>${fwBar(part)}`);
  if (f.name && !f.part && !f.error) return `<i class="ok" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 12.6l4.6 4.5L19 7.4"/></svg></i><span class="grow">${esc(fwOn(p))}<small>${esc([f.version, fmtSize(f.size)].filter(Boolean).join(" · "))}</small></span><button type="button" class="small" data-fwdel="${esc(p.id)}">${esc(L("Delete"))}</button>`;
  const hand = sd ? L("Or by hand: eject the SD card on the printer, copy the file onto it at a computer and put it back in. Do not unpack or rename the file.") : L("Or by hand: eject the USB stick on the printer, copy the file onto it at a computer and plug it back in. Do not unpack or rename the file.");
  return i(`${esc(sd ? L("PixxelSpool copies it to the SD card") : L("PixxelSpool copies it to the USB stick"))} ${ihelp(hand)}${f.error ? `<small class="bad" role="alert">${esc(tr(f.error))}</small>` : f.part ? `<small class="bad">${esc(L("Only a part of the file arrived"))}</small>` : `<small>${esc(L("As downloaded, not unpacked"))}</small>`}${pick(L("Choose file"))}`);
}
const fwP = (id) => (bbCfg.printers || []).find((x) => x.id === id);
// both places at once: the open window and the row behind it
function fwDraw(id) {
  const p = fwP(id), li = document.querySelector(`[data-fwstep="${CSS.escape(id)}"]`); if (!p?.firmware) return;
  if (li) { const bar = li.querySelector(".fwline i"), part = fwPart(p); if (bar && part != null) { bar.style.width = `${Math.round(part * 100)}%`; li.querySelector("small").textContent = `${Math.round(part * 100)} %`; } else li.innerHTML = fwFile(p); }
}
async function fwFollow(id) {
  for (;;) {
    let r = null; try { r = await api(`api/printer/${encodeURIComponent(id)}/firmware`); } catch (e) {}
    const p = fwP(id); if (!p?.firmware) return;
    if (r) { p.firmware.file = r.file; fwDraw(id); if (r.file?.going == null) { if (!document.querySelector(`[data-fwstep="${CSS.escape(id)}"]`)) toast(r.file?.error ? tr(r.file.error) : fwOn(p)); drawBambuCfg(); return; } }
    await new Promise((ok) => setTimeout(ok, 1000));
  }
}
function fwSend(id, file) {
  const x = new XMLHttpRequest(), fail = (t) => { delete FW_UP[id]; const p = fwP(id); if (p?.firmware) p.firmware.file = { ...(p.firmware.file || {}), error: t }; fwDraw(id); };
  FW_UP[id] = 0; fwDraw(id);
  x.open("POST", `api/printer/${encodeURIComponent(id)}/firmware?name=${encodeURIComponent(file.name)}`); x.setRequestHeader("Content-Type", "application/octet-stream");
  x.upload.onprogress = (e) => { if (e.lengthComputable) { FW_UP[id] = e.loaded / e.total; fwDraw(id); } };
  x.onerror = () => fail("Upload failed");
  x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch (e) {} if (x.status >= 300) return fail(failText(x, d)); delete FW_UP[id]; const p = fwP(id); if (p?.firmware) p.firmware.file = d.file; fwDraw(id); fwFollow(id); };
  x.send(file);
}
async function fwDelete(b) {
  const id = b.dataset.fwdel, p = fwP(id); b.disabled = true;
  try { const r = await api(`api/printer/${encodeURIComponent(id)}/firmware`, { method: "DELETE" }); if (p?.firmware) p.firmware.file = r.file; } catch (e) { b.disabled = false; return toast(tr(e.message)); }
  fwDraw(id); drawBambuCfg(); toast(L("Update file deleted"));
}
function fwHow(p) {
  const f = p.firmware, a1 = bbFamOf(p.serial) === "a1", x1 = /^X1/.test(p.model || ""), hex = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8 20 7.4v9.2l-8 4.6-8-4.6V7.4z"/><circle cx="12" cy="12" r="3.2"/></svg>`;
  const go = (...s) => `<span class="bbway">${[a1 ? `<b>${esc(L("Settings"))}</b>` : `<b>${hex}</b>`, ...s.map((t) => `<b>${esc(t)}</b>`)].join('<i aria-hidden="true">›</i>')}</span>`, step = (n, t, more = "") => `<li${more ? ' class="more"' : ""}><i>${n}</i><span class="grow">${t}</span>${more}</li>`;
  const menu = x1 ? [L("General"), L("Firmware version")] : [L("Firmware")], unseen = fwSd(p) ? L("If the printer does not list the file, eject the SD card in its settings, take it out and put it back in.") : L("If the printer does not list the file, eject the USB stick in its settings, unplug it and plug it back in.");
  winFrame("fwdlg", `<h3>${esc(L("Update the {0}", p.name))}</h3><p class="sub fwfrom">${esc(f.now)} <span aria-hidden="true">→</span> <b>${esc(f.new)}</b></p>
    <p>${esc(L("You do this on the printer itself or in Bambu Handy."))}</p>${go(...menu)}
    ${f.asof || f.file ? `<p class="fwcard">${esc(L("In LAN-only mode it does not get updates by itself. Then this works:"))}</p>
      <ol class="fwsteps">${step(1, esc(L("Get the file for the {0}", p.model || p.name)), `<a class="btn small" href="https://bambulab.com/en/support/firmware-download/all" target="_blank" rel="noopener">Bambu Lab ${icoSvg("out")}</a>`)}
      <li class="more" data-fwstep="${esc(p.id)}">${fwFile(p)}</li>
      ${step(3, `${esc(L("Then start it on the printer:"))} ${ihelp(unseen)}${go(...menu, L("Update offline"))}`)}</ol>` : ""}
    <p class="sub fwtime">${esc(L("It takes up to 30 minutes. Leave the printer on until then."))}</p>`, { x: true, back: true, name: L("Update the {0}", p.name) });
  if (f.file?.going != null && FW_UP[p.id] == null) fwFollow(p.id);
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-fwhow]"), d = e.target.closest("[data-fwdel]"), p = b && fwP(b.dataset.fwhow); if (p?.firmware) fwHow(p); if (d) fwDelete(d);
});
document.addEventListener("change", (e) => { const id = e.target.dataset?.fwfile, file = id && e.target.files[0]; if (file) fwSend(id, file); });
document.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches?.(".fwpick")) { e.preventDefault(); e.target.querySelector("input").click(); } });
