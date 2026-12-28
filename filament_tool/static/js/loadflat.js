// Putting in the spools before a print, the quiet view: the slots as bars in the color of their spools, as on the card of a
// printer (stripparts.js). What is to be done says loading.js, as for the 3D view; a bar is a button to choose its slot.
"use strict";
Loading.flat = (el) => {
  const MARK = { in: '<path d="M12 5v13M6.5 12.5 12 18l5.5-5.5"/>', out: '<path d="M12 19V6M6.5 11.5 12 6l5.5 5.5"/>', ok: '<path d="M6 12.8l4 4L18 8.4"/>', read: "", stuck: '<path d="M8 4h8v7l-3 4h-2l-3-4zM12 18v2.5"/>' };
  const pad = { l: 0, r: 0, t: 80, b: 350 }, was = {}; let units = [], last, tall = 0, drawn = 0;
  el.innerHTML = '<div class="ldunits"></div>'; const box = el.firstChild;
  // roll: the spool shown in the slot, or null; state: "in" it is to go in, "out" it is to be taken out, "stuck" its filament is in the nozzle, "read" the printer is on it, "ok"
  function bar({ gid, no, roll, pct, state, name, label, on, pick, not, dim }) {
    const bg = roll && srBg(roll), fill = roll ? Math.max(5, Math.round(pct ?? 100)) : 0, tint = roll?.hex ? roll : { hex: String(roll?.color || "#888888").slice(0, 7) }; if (bg) was[gid] = bg;      // of a spool that goes the color stays until it has run out of the bar
    return `<button type="button" class="ldbar ${state}${on ? " on" : ""}${pick ? " pick" : ""}${not ? " not" : ""}${dim ? " dim" : ""}" data-gid="${gid}" aria-label="${esc(label)}"${pick || not ? ` aria-pressed="${!!on}"` : ""}${not ? ' aria-disabled="true"' : ""}>
      <span class="ldtube"><span><i class="${roll && !bg ? "unknown" : ""}" style="height:${fill}%;${roll && !bg ? "" : `background:${bg || was[gid] || "none"}`}"></i></span><em${roll && pct != null && state !== "in" ? ` style="${(drawn ? fill * drawn / 100 > 32 : fill > 26) ? textOnSp(tint) : `bottom:calc(${fill}% + 6px)`}">${Math.round(pct)} %` : ">"}</em><span class="ldmark">${state ? `<svg viewBox="0 0 24 24" aria-hidden="true">${MARK[state]}</svg>` : ""}</span></span>
      <b>${esc(no)}</b><small>${esc(name)}</small></button>`;
  }
  function bars() { drawn = tall; patchHtml(box, units.map((u) => `<section class="ldunit${u.slots.length < 2 ? " one" : ""}"><h3><b>${esc(u.name)}</b>${u.at ? `<span>${esc(u.at)}</span>` : ""}</h3><div>${u.slots.map(bar).join("")}</div></section>`).join("")); }
  // as large as all units fit into the room above the card, in rows; without the names when they would be too small with them. If even small ones do not fit, it scrolls
  function fit(again) {
    if (!units.length) return; const W = el.clientWidth - pad.l - pad.r - 24, H = el.clientHeight - pad.t - pad.b; if (W < 60) return;
    const small = W < 560, p = small ? 14 : 18, gap = small ? 11 : 14, far = small ? 12 : 20, least = small ? 84 : 112; el.classList.toggle("small", small); el.style.setProperty("--least", `${least}px`);
    const title = () => Math.max(...[...box.querySelectorAll("h3")].map((e) => e.offsetHeight)) + 13, head = title(); let bw = 0, bh = 58, low = false;
    const high = (b, names) => { let rows = 1, x = 0; for (const u of units) { const w = Math.max(u.slots.length * (b + gap) - gap + p * 2, least); if (w > W) return 0; if (x && x + far + w > W) { rows++; x = w; } else x += (x ? far : 0) + w; }
      return Math.min(b * 1.7, (H - far * (rows - 1)) / rows - head - (names ? 60 : 28) - p * 2); };
    for (const names of [true, false]) for (let b = 104; !bw && b >= (names ? 58 : 40); b -= 2) { const h = high(b, names); if (h >= b * 1.15) [bw, bh, low] = [b, Math.floor(h), !names]; }
    if (!bw) { bw = 40; low = true; }
    for (const [k, v] of Object.entries({ "--bw": bw, "--bh": bh, "--gap": gap, "--pad": p, "--far": far })) el.style.setProperty(k, `${v}px`); box.classList.toggle("low", low); box.classList.toggle("tiny", bh < 78); box.classList.toggle("none", H < 130); tall = bh; if (again !== true && title() !== head) { fit(true); return; }      // a name in two lines
    box.style.inset = `calc(${pad.t - 10}px + var(--sa-top, 0px)) ${pad.r}px ${pad.b - 14}px ${pad.l}px`; if (again !== false) near();
  }
  // when it scrolls: to the unit where something is to be done
  function near() {
    const b = box.scrollHeight > box.clientHeight + 4 && box.querySelector(".ldbar:is(.in, .out, .read, .stuck)"); if (!b) return; const r = b.closest("section").getBoundingClientRect(), o = box.getBoundingClientRect();
    if (r.top < o.top || r.bottom > o.bottom) box.scrollBy({ top: r.bottom - o.bottom > 0 ? Math.min(r.bottom - o.bottom + 12, r.top - o.top - 10) : r.top - o.top - 10, behavior: calmOn() ? "auto" : "smooth" });
  }
  return {
    pad, fit() { fit(); if (tall !== drawn) bars(); },
    draw(list) {
      units = list; bars(); fit(false); if (tall !== drawn) bars(); const now = list.flatMap((u) => u.slots).find((s) => s.on)?.gid; if (now !== last) { last = now; near(); }
    },
  };
};
