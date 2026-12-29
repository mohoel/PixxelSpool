// "Text for Claude": the wish of the user with the data they tick, as a text to paste into Claude. PixxelSpool sends nothing itself.
// Never in it: serial numbers, addresses, codes, orders, storage slots.
const TC_MOST = 40000;      // characters (some 500 colors), longer than that is said instead of cut
const TC = { kind: "model", wish: "", printer: "", from: "all", picked: new Set(), size: "", fit: "", on: { model: new Set(["colors", "printer"]), ask: new Set(["colors"]) } };
const TC_DATA = () => [["colors", L("Colors and what is left")], ["printer", L("Printer")], ["list", L("Shopping list")], ["used", L("Consumption")], ["prints", L("Last prints")], ["prices", L("Prices")]];
const TC_IDEAS = () => TC.kind === "model" ? [L("A holder for …"), L("A sign with the name …"), L("A spare part to measure")] : [L("What can I print with my leftovers?"), L("What should I buy next?"), L("Which colors go well together?")];
const tcPrinters = () => (printerData?.printers || []).filter((p) => p.status !== "off");
const tcPrinter = () => tcPrinters().find((p) => p.id === TC.printer) || tcPrinters()[0];
// "Bambu Lab H2C, nozzle 0.4 mm, AMS 2 Pro + AMS HT"
function tcPrinterLine(p) {
  if (!p.connected) return `Bambu Lab ${p.model || ""}`.trim();      // switched off: its nozzle and AMS are not known now. Never its name, that is the user's own
  const m = (x) => String(x).replace(".", DEC()), noz = (p.mounted || []).filter((n) => n.diameter), ds = noz.map((n) => m(n.diameter));
  const units = [...new Map((overview?.ams || []).filter((t) => t.printer === p.id && !isExt(t)).map((t) => [unitOf(t), PAGE_KIND[t.kind] || "AMS"])).values()], by = [...new Set(units)].map((k) => { const n = units.filter((x) => x === k).length; return n > 1 ? `${n}× ${k}` : k; });
  return [`Bambu Lab ${p.model || ""}`.trim(), !ds.length ? "" : noz.length > 1 ? L("two nozzles, left {0} mm, right {1} mm", ds[0], ds[1]) : L("nozzle {0} mm", ds[0]), by.join(" + ") || L("without AMS")].filter(Boolean).join(", ");
}
const tcStock = () => allSpools().filter((s) => s.status !== "empty" && !usedUp(s));
function tcSpools() {
  const all = tcStock(), p = tcPrinter(); if (TC.kind === "ask" || TC.from === "all") return all;
  return TC.from === "some" ? all.filter((s) => TC.picked.has(s.product_id)) : all.filter((s) => s.ams_slot && (!p || (s.printer_id || "p1") === p.id));
}
// in the AMS, but not known to PixxelSpool: what the printer says about it
const tcLoose = (p) => (overview?.ams || []).filter((t) => t.printer === p?.id && !t.spool && !isEmptyTray(t) && t.type && t.color).map((t) => ["–", t.type, "–", String(t.color).slice(0, 7).toUpperCase(), 1, t.remain >= 0 && t.tray_weight ? Math.round(t.tray_weight * t.remain / 100) : L("unknown"), L("yes")]);
// the way of the file from Claude back into PixxelSpool: [what the user does, for Claude; short for the user; where]. The text and the
// steps after copying both come from here
const TC_WAY = () => [[L("I download your model as a 3MF (Build it › Download 3MF)."), L("Download the model as 3MF"), "Build it › Download 3MF"],
  [L("I open the 3MF in Bambu Studio, assign my filaments to the parts and slice it for my printer."), L("Open it in Bambu Studio, assign the colors and slice")],
  [L("I export the sliced plate as a .gcode.3mf and add it to PixxelSpool. It reads the colors, grams and time from it, compares them with my spools and prints it or puts it into the queue."), L("Export the sliced file and add it to the print queue"), "Export plate sliced file"]];
const tcList = (head, xs, num) => `${head}\n${xs.filter(Boolean).map((x, i) => `${num ? `${i + 1}.` : "-"} ${x}`).join("\n")}`;
const tcAbout = (day) => `${L("What PixxelSpool is:")}\n${L("PixxelSpool is the app I use at home for my filament and my Bambu Lab printers. It knows every spool I have, what is left on it and which ones are in the AMS, records my prints and runs my print queue. You have no access to it. What you need from its database is in this text, as of {0}.", day)}`;
async function tcText() {
  const on = TC.on[TC.kind], model = TC.kind === "model", p = tcPrinter(), out = [], day = new Date().toLocaleDateString(LOCALE, { day: "numeric", month: "long", year: "numeric" });
  let listed = false;
  const wish = TC.wish.trim() || L("(your wish)"), size = parseFloat(plainNum(TC.size));
  if (model) out.push(L("Design the following with 3D Builds. I will print it myself."), `${L("What I want:")}\n${wish}${size > 0 ? `\n${L("Maximum size: {0} mm", size.toLocaleString(LOCALE))}` : ""}${TC.fit.trim() ? `\n${L("It has to fit: {0}", TC.fit.trim())}` : ""}`);
  else out.push(wish);
  out.push(tcAbout(day));
  if (model) out.push(tcList(L("What happens with your model:"), TC_WAY().map((x) => x[0]), true));
  if (on.has("printer") && (model ? p : tcPrinters().length)) out.push(`${tcPrinters().length > 1 && !model ? `${L("My printers:")}\n` : `${L("My printer:")} `}${(model ? [p] : tcPrinters()).map(tcPrinterLine).join("\n")}`);
  if (on.has("colors")) {
    const more = model && TC.from !== "some" ? tcLoose(p).map((r) => (on.has("prices") ? [...r, ""] : r)) : [], l = colorList({ spools: tcSpools(), ams: model && p ? p.id : true, price: on.has("prices"), more });
    listed = l.n > 0 || more.length > 0;
    if (listed) out.push(`${L("My filament:")}\n${l.text}\n${L("“Left in g” is what all spools of this color have together.")}${l.least ? `\n${L("“at least” means: one of the spools was opened and never weighed.")}` : ""}`);
  }
  if (on.has("list")) { const xs = (insights?.shopping?.noted || []).filter((x) => x.state !== "ordered"); if (xs.length) out.push(`${L("On my shopping list:")}\n${xs.map((x) => `${x.qty || 1}× ${x.line} ${cname(x)}`).join("\n")}`); }
  if (on.has("used")) {
    const d = await api("api/stats").catch(() => null), ms = (d?.months || []).filter((m) => m.prints).slice(-6);
    if (ms.length) out.push(`${L("Filament used per month:")}\n${ms.map((m) => `${m.month}: ${gkg(m.grams)}, ${Lp(m.prints, "{0} print", "{0} prints")}`).join("\n")}`);
  }
  if (on.has("prints")) {
    const d = await api("api/prints/list?limit=20").catch(() => null);
    if (d?.prints?.length) out.push(`${L("My last prints:")}\n${d.prints.map((x) => [dateShort(x.ts.slice(0, 10)), fileStem(x.name) || L("Print job"), x.grams ? gkg(x.grams) : "", x.state === "failed" ? L("Print cancelled") : ""].filter(Boolean).join(" | ")).join("\n")}`);
  }
  if (model) out.push(tcList(L("What the file has to be like:"), [L("One 3MF with everything in it, in millimeters and in its real size. An STL has no colors."),
    L("Make each color its own part, but keep all parts together as one multicolor object, so I can assign the colors in Bambu Studio."),
    listed ? L("Name each part after its filament, for example “Lid, PLA Basic Black”, and give it the hex color from the list.") : L("Give each part a clear name."),
    L("Lay it flat on the build plate, the way it should be printed."), L("Give the file a short, clear name. PixxelSpool shows the print under it."), L("Do not slice it and do not write G-code, I do that myself.")]),
  tcList(L("Please:"), [listed ? L("Use only colors and materials from this list, those in the AMS first.") : "", listed ? L("Do not plan more of a color than is left of it.") : "", L("It should print without supports where possible."),
    L("Tell me at the end which filament and which filament number in the 3MF belongs to which part, and roughly how many grams the print needs in total."),
    L("Ask only if it would not fit or work without the answer. Otherwise tell me what you assumed.")]));
  else out.push(tcList(L("Please:"), [L("Answer from this data and say so when something is missing for it."), L("Name filament the way it is called here, with material and color. Then I find it in PixxelSpool and can put it onto my shopping list there.")]));
  return out.join("\n\n");
}
let tcWin = null;
function openTextClaude() {
  if (tcWin) return;
  const w = tcWin = winFrame("claudedlg", '<div class="tcbody"></div>', { x: true, back: true, name: L("Text for Claude"), from: $("#catmenu .morebtn") }), body = w.box.querySelector(".tcbody");
  w.then(() => { tcWin = null; });
  const chip = (attr, on, t, dot = "", sub = "") => `<button type="button" class="tcchip${on ? " on" : ""}" ${attr} aria-pressed="${on}">${dot}${esc(t)}${sub ? `<small>${esc(sub)}</small>` : ""}</button>`;
  let turn = 0, text = "", find = "", first = new Set(TC.picked);      // first: chosen before, they do not jump while one chooses
  const preview = async () => {
    const me = ++turn, t = await tcText(); if (me !== turn || tcWin !== w) return;
    text = t; const pre = body.querySelector(".tcpre"), n = body.querySelector(".tclen"); if (!pre) return;
    pre.textContent = t; const long = t.length > TC_MOST; n.classList.toggle("bad", long);
    n.textContent = long ? L("The text is too long: {0} characters. Leave something out.", t.length.toLocaleString(LOCALE)) : "";
    body.querySelector("[data-tccopy]").disabled = long;
  };
  const draw = () => {
    const model = TC.kind === "model", ps = tcPrinters(), on = TC.on[TC.kind], colors = [...new Map(tcStock().map((s) => [s.product_id, s])).values()].sort((a, b) => first.has(b.product_id) - first.has(a.product_id) || a.line.localeCompare(b.line, LANG) || cname(a).localeCompare(cname(b), LANG)).filter((s) => find.toLowerCase().split(/\s+/).every((w) => `${s.line} ${cname(s)}`.toLowerCase().includes(w)));
    const seg = (name, vals, cur, attr) => `<div class="seg on-always" role="group" aria-label="${esc(name)}">${vals.map(([k, t]) => `<button type="button" ${attr}="${k}" class="${k === cur ? "on" : ""}" aria-pressed="${k === cur}">${esc(t)}</button>`).join("")}</div>`;
    patchHtml(body, `<h3>${esc(L("Text for Claude"))} ${ihelp(L("Claude does not know your filament. PixxelSpool puts your wish and your own data into one text. With it Claude designs a 3D model in colors you have, to fit your printer, or answers questions, for example what you should buy next. You paste the text into Claude yourself."))}</h3><p class="sub tcintro">${esc(L("Copy it and paste it into Claude. PixxelSpool sends nothing."))}</p>
      <div class="tccols"><div class="tcin">${seg(L("What do you want?"), [["model", L("Design a 3D model")], ["ask", L("Ask something")]], TC.kind, "data-tckind")}
        <textarea class="tcwish" rows="3" maxlength="2000" data-k="wish" aria-label="${esc(L("What do you want?"))}" placeholder="${esc(L("What do you want?"))}"></textarea>
        <div class="tcchips">${TC_IDEAS().map((t) => chip(`data-tcidea="${esc(t)}"`, false, t)).join("")}</div>
        ${model ? `${ps.length > 1 ? `<h4>${esc(L("Printer"))}</h4>${seg(L("Printer"), ps.map((p) => [p.id, srName(p)]), tcPrinter()?.id, "data-tcprn")}` : ""}
          <h4>${esc(L("Colors"))}</h4>${seg(L("Colors"), [["all", L("All")], ["ams", L("In the AMS")], ["some", L("Choose")]], TC.from, "data-tcfrom")}
          <div class="tcsize"><label><span>${esc(L("Maximum size"))}</span><span class="tcmm"><input type="text" inputmode="decimal" maxlength="6" data-tcsize value="${esc(TC.size)}" placeholder="–"> mm</span></label>
          <label><span>${esc(L("Has to fit"))}</span><input type="text" maxlength="200" data-tcfit value="${esc(TC.fit)}" placeholder="${esc(L("e.g. a 25 mm table top"))}"></label></div>` : ""}
        <h4>${esc(L("Data from PixxelSpool"))} ${ihelp(L("Comes straight from your PixxelSpool database, as it is right now: every color you have with material, number of spools and what is left, your printers with nozzle and AMS, your shopping list, consumption, last prints and prices. What you tick goes into the text in full. Never in it: serial numbers, addresses, access codes, orders and storage slots."))}</h4><div class="tcchips">${TC_DATA().map(([k, t]) => chip(`data-tcdata="${k}"`, on.has(k), t)).join("")}</div></div>
      <div class="tcout">${model && TC.from === "some" ? `<div class="tcpick"><div class="tcfind"><h4>${esc(L("Choose colors"))}</h4><input type="search" data-tcfind value="${esc(find)}" placeholder="${esc(L("Search"))}" aria-label="${esc(L("Search"))}" autocomplete="off"></div><div class="tcchips tccolors">${colors.map((s) => chip(`data-tcprod="${s.product_id}" data-k="c${s.product_id}"`, TC.picked.has(s.product_id), cname(s), sw(s), s.line)).join("") || `<p class="sub">${esc(L("Nothing found"))}</p>`}</div></div>` : ""}<h4>${esc(L("Preview"))}</h4><pre class="tcpre" tabindex="0"></pre></div></div>
      <p class="tclen" role="status"></p><div class="tcfoot"><button type="button" class="primary" data-tccopy>${esc(L("Copy"))}</button></div>`);
    const ta = body.querySelector(".tcwish"); if (ta.value !== TC.wish) ta.value = TC.wish;
    preview();
  };
  const after = () => {
    const model = TC.kind === "model", step = (n, t, sub = "") => `<li><i>${n}</i><span class="grow">${esc(t)}${sub ? `<small>${esc(sub)}</small>` : ""}</span></li>`;
    body.innerHTML = `<div class="tcdone"><svg class="tcok" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="M5.5 10.2l3 3.2 6-6.4"/></svg><h3 tabindex="-1">${esc(L("Copied"))}</h3></div>
      <ol class="fwsteps">${model ? step(1, L("Paste it into Claude"), L("3D Builds needs a paid plan.")) + TC_WAY().map(([, t, sub], i) => step(i + 2, t, sub)).join("")
        : step(1, L("Paste it into Claude"))}</ol>${model ? "" : `<p class="sub tcday">${esc(L("The data is from today. Copy it anew when something has changed."))}</p>`}
      <div class="tcfoot two"><button type="button" data-tcback>${esc(L("Back"))}</button><button type="button" class="primary" data-ox>${esc(L("Done"))}</button></div>`;
    body.querySelector("h3").focus({ preventScroll: true });
  };
  w.box.addEventListener("input", (e) => {
    if (e.target.matches(".tcwish")) TC.wish = e.target.value; else if (e.target.matches("[data-tcsize]")) TC.size = e.target.value; else if (e.target.matches("[data-tcfit]")) TC.fit = e.target.value; else if (e.target.matches("[data-tcfind]")) { find = e.target.value.trim(); draw(); return; } else return;
    preview();
  });
  w.box.addEventListener("click", (e) => {
    const b = e.target.closest("button"), d = b?.dataset; if (!b) return;
    if ("tckind" in d) TC.kind = d.tckind; else if ("tcprn" in d) TC.printer = d.tcprn; else if ("tcfrom" in d) { TC.from = d.tcfrom; find = ""; first = new Set(TC.picked); }
    else if ("tcprod" in d) { const id = +d.tcprod; TC.picked.has(id) ? TC.picked.delete(id) : TC.picked.add(id); }
    else if ("tcdata" in d) { const s = TC.on[TC.kind]; s.has(d.tcdata) ? s.delete(d.tcdata) : s.add(d.tcdata); }
    else if ("tcidea" in d) { TC.wish = d.tcidea.replace(/\s?…$/, " "); draw(); const ta = body.querySelector(".tcwish"); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); return; }
    else if ("tccopy" in d && !TC.wish.trim()) { const ta = body.querySelector(".tcwish"); ta.focus(); if (!calmOn()) ta.animate([0, -5, 5, -3, 3, 0].map((x) => ({ translate: `${x}px 0` })), 340); return; }
    else if ("tccopy" in d) return Promise.resolve(copyText(text, null)).then((ok) => { if (ok && tcWin === w) after(); });
    else if ("tcback" in d) { body.innerHTML = ""; } else return;
    draw();
  });
  draw(); if (matchMedia("(pointer: fine)").matches) body.querySelector(".tcwish").focus({ preventScroll: true });
}
$("#catclaude").onclick = openTextClaude;
// "Open it" in the news: the page "Colors", its menu open and the entry pointed at, so that one finds it the next time
function showTextClaude() {
  const m = $("#catclaude"); showView("catalog"); scrollTo({ top: 0, behavior: "instant" });
  setTimeout(() => {
    if (view !== "catalog" || winTop()) return; if ($("#catmenu .menu").hidden) $("#catmenu .morebtn").click();
    m.classList.add("pointed"); m.addEventListener("animationend", () => m.classList.remove("pointed"), { once: true });
  }, 650);
}
