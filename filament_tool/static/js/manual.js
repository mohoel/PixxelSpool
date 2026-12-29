// Adding a spool by hand
let products = null, manLines = [];
const BAMBU_BRAND = "Bambu Lab";
async function loadProducts() {
  products = await api("api/products");
  try { manLines = (await api("api/brands")).lines; } catch (e) { manLines = []; }
  const brands = [...new Set(manLines.map((l) => l.brand))].sort();
  const cur = $("#manBrand").value;
  $("#manBrand").innerHTML = [BAMBU_BRAND, ...brands].map((b) => `<option>${esc(b)}</option>`).join("") + `<option value="+">${esc(L("Add another brand …"))}</option>`;
  if ([BAMBU_BRAND, ...brands].includes(cur)) $("#manBrand").value = cur;
  fillManLines(); drawProject(); drawImgPick();
}
function fillManLines() {
  const b = $("#manBrand").value, cur = $("#manLine").value;
  const lines = b === BAMBU_BRAND ? [...new Set(products.filter((p) => !p.brand).map((p) => p.line))].sort()
    : manLines.filter((l) => l.brand === b).map((l) => l.name).sort();
  $("#manLine").innerHTML = lines.map((l) => `<option>${esc(l)}</option>`).join("");
  if (lines.includes(cur)) $("#manLine").value = cur;
  fillManColors();
}
function fillManColors() {
  const l = $("#manLine").value, list = products.filter((p) => p.line === l);
  $("#manColor").innerHTML = list.length
    ? list.map((p) => `<option value="${p.id}">${esc(cname(p))}${p.bambu_no ? " · " + esc(p.bambu_no) : ""}</option>`).join("")
    : `<option value="">${esc(L("No colors yet. Add them under Other brands."))}</option>`;
  drawMan(); manPrefill();
}
// the window "Add spool manually": the chosen spool on top, every color of the line as a dot
function drawMan() {
  const id = Number($("#manColor").value), l = $("#manLine").value, list = (products || []).filter((p) => p.line === l), p = list.find((x) => x.id === id), dots = $("#mandots");
  $("#manroll").style.cssText = p ? swBg(p) : "";
  $("#manname").innerHTML = p ? title(p) : esc(l);
  const n = p ? allSpools().filter((s) => s.product_id === p.id).length : 0;
  if (!p) $("#mansub").innerHTML = `<button type="button" class="uline" onclick="openOpt('brandtool')">${esc(L("No colors yet. Add them under Other brands."))}</button>`;
  else $("#mansub").textContent = [p.bambu_no, n ? L("you have {0}", n) : L("you have none yet")].filter(Boolean).join(" · ");
  setHtml(dots, list.map((x) => `<button type="button" data-mc="${x.id}" style="${swBg(x)}" title="${esc(cname(x))}" aria-label="${esc(cname(x))}"></button>`).join(""));
  dots.querySelectorAll("button").forEach((b) => { const on = Number(b.dataset.mc) === id; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
  $("#manAdd").disabled = !p;
}
// for the sticker of a used-up spool (stickers.js): the window opens with the color of the old one, the new spool gets the sticker
let manNext = null, manStick = null;
async function manOpen(s, stick) {
  if (!products) await loadProducts().catch(() => {});
  if (products?.some((p) => p.id === s.product_id)) {
    $("#manBrand").value = s.brand || BAMBU_BRAND; fillManLines();
    $("#manLine").value = s.line; fillManColors();
    $("#manColor").value = s.product_id; $("#manPrice").value = ""; manPrefill();
  }
  manNext = stick; openOpt("manualtool");
}
function manFor() {       // opened in any other way: a spool without a sticker, as ever
  manStick = manNext; manNext = null;
  $("#manCount").hidden = !!manStick; $("#manN").value = 1;
  $("#manhint").hidden = !!manStick; $("#manstick").hidden = !manStick;
  $("#manstick").textContent = manStick ? L("The NFC sticker belongs to this spool from now on. The old spool #{0} is kept as empty, with its history.", manStick.from) : "";
}
$("#manBrand").onchange = (e) => {
  if (e.target.value !== "+") return fillManLines();
  e.target.value = BAMBU_BRAND; fillManLines(); openOpt("brandtool");
};
$("#manLine").onchange = fillManColors;
$("#mandots").onclick = (e) => { const b = e.target.closest("[data-mc]"); if (b) { $("#manColor").value = b.dataset.mc; drawMan(); manPrefill(); } };
$("#manWhere").onclick = (e) => { const b = e.target.closest("[data-mw]"); if (b) document.querySelectorAll("#manWhere button").forEach((x) => x.classList.toggle("on", x === b)); };
$("#manCount").onclick = (e) => { const b = e.target.closest("[data-mn]"); if (b) $("#manN").value = Math.max(1, Math.min(50, (parseInt($("#manN").value, 10) || 1) + +b.dataset.mn)); };
$("#manPrice").addEventListener("input", () => { $("#manPrice").dataset.done = ""; });      // typed for the next one
async function manPrefill() {
  // the line's standard price (Statistics) as suggestion; a price the user typed is kept
  const inp = $("#manPrice"), pid = $("#manColor").value;
  if (inp.dataset.done && inp.dataset.done !== pid) { inp.value = ""; inp.dataset.done = ""; }      // typed for the spool added before: not the price of another color
  if (!pid || (inp.value.trim() && inp.dataset.auto !== inp.value)) return;
  const was = inp.value;
  try { const r = await api(`api/prices/last/${pid}?standard=1`); if (inp.value !== was || $("#manColor").value !== pid) return;      // typed meanwhile, or another color by now
    inp.value = r.price != null ? priceStr(r.price) : ""; inp.dataset.auto = inp.value; }
  catch (e) { /* no suggestion */ }
}
$("#manAdd").onclick = async (ev) => {
  if (!$("#manColor").value) return toast(L("Please choose a color"));
  const btn = ev.currentTarget; btn.disabled = true;      // a double tap adds one spool
  try { await manAdd(); } finally { btn.disabled = false; }
};
async function manAdd() {
  const pid = Number($("#manColor").value), inp = $("#manPrice"), stick = manStick;
  let from, price = inp.value.trim();
  if (await openOrder(pid)) {
    from = await askWhichOrder(pid); if (from === null) return;
    if (from && from.price != null && price === inp.dataset.auto) price = "";      // the standard price was only a suggestion
  }
  try {
    const sp = await api("api/spools/manual", { method: "POST", body: { product_id: $("#manColor").value, reserve: $("#manWhere .on").dataset.mw === "reserve", price,
      from_order: from === undefined ? undefined : !!from, order: from ? from.order || "" : undefined, count: stick ? undefined : Math.max(1, Math.min(50, parseInt($("#manN").value, 10) || 1)), sticker: stick || undefined } });
    const at = [...new Set((sp.all || []).map((x) => x.slot_id))].join(", ");
    inp.dataset.done = String(pid); $("#manN").value = 1;
    if (stick && stickLink?.id !== sp.id) linkAwait(sp.id);
    await orSay(refresh()); showView("storage");      // it is stored: a lost answer now must not read "Spool not added"
    showSpool(sp, null, stick ? L("New spool added, the sticker is on it now. Slot: <b>{0}</b>.", esc(sp.slot_id)) : sp.all?.length > 1 ? L("{0} spools added, on {1}. Just scan them later and their tags will be linked.", sp.all.length, `<b>${esc(at)}</b>`) : L("Added manually. Slot: <b>{0}</b>. Just scan it later and the tag will be linked.", esc(sp.slot_id)));
  } catch (e) { noPlace(e.raw || e.message, L("Spool not added")); }
}
