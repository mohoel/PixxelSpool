"""Measures every i sign (explanations, .ihelp and .ihi) of a running copy: its middle has to be at the middle of the capitals
of the text it stands behind. python3 tools/dev/isign.py [http://127.0.0.1:8000/] (needs playwright; CHROME=path of another Chrome). Only against a test copy."""
import json
import os
import sys

STEPS = r"""
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), seen = new Map(), bad = [];
const pen = document.createElement("canvas").getContext("2d");
function textBefore(el) {      // the last letter in front of the sign, else the first behind it
  const host = el.closest("label, h2, h3, h4, p, li, summary, .optrow, .cesec, .kpi, .cerowt, .tmfslice, small, div") || el.parentElement;
  const w = document.createTreeWalker(host, NodeFilter.SHOW_TEXT); let last = null, next = null, n;
  while ((n = w.nextNode())) { if (!n.data.trim() || el.contains(n)) continue; const r = document.createRange(), i = n.data.trimEnd().length - 1; r.setStart(n, i); r.setEnd(n, i + 1); const b = r.getBoundingClientRect(); if (!b.height) continue;
    if (el.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_PRECEDING) last = [n, b]; else if (!next) { r.setStart(n, n.data.search(/\S/)); r.setEnd(n, n.data.search(/\S/) + 1); next = [n, r.getBoundingClientRect()]; } }
  return last || next;
}
const el0 = (x) => !!x.closest("#shopset");      // the shop settings are a window, measured there
function measure(where) {
  for (const svg of document.querySelectorAll(".ihi")) {
    const b = svg.getBoundingClientRect(); if (!b.width || where !== "Prices" && el0(svg)) continue; const t = textBefore(svg.closest(".ihelp") || svg); if (!t) { bad.push(where + ": no text"); continue; }
    const cs = getComputedStyle(t[0].parentElement); pen.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`; const m = pen.measureText("H");
    const base = t[1].top + t[1].height * m.fontBoundingBoxAscent / (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent), off = (b.top + b.bottom) / 2 - (base - m.actualBoundingBoxAscent / 2);
    const name = t[0].data.trim().slice(-34), key = where + " | " + name; if (!seen.has(key)) seen.set(key, [Math.round(off * 10) / 10, parseFloat(cs.fontSize), Math.round(b.width * 10) / 10]);
  }
}
function unhide() {      // the page is thrown away afterwards: show what is folded
  document.querySelectorAll("details").forEach((d) => { d.open = true; });
  for (const el of document.querySelectorAll(".ihi")) if (!el0(el)) for (let p = el, up = 0; p && p !== document.body; p = p.parentElement, up++) { p.hidden = false; if (p.matches(".foldbox, .tool, .optcat, .optfold")) p.classList.add("open"); if (getComputedStyle(p).display === "none") p.style.display = up < 3 ? "revert" : "block"; }
}
const go = async (where, fn, ms = 900) => { try { await Promise.race([fn(), wait(1500)]); await wait(ms); measure(where); } catch (e) { bad.push(where + ": " + e.message); } };
const shut = async () => { for (const x of [...document.querySelectorAll(".dlgwrap [data-ox], .dlgwrap .dlgx")].reverse()) x.click(); await wait(500); };
await go("Text for Claude", () => openTextClaude()); await shut();
await go("Selling price", () => openPrice({ id: 0, name: "Whale", grams: 27, cost: .61, power_cost: .05, minutes: 69 })); await shut();
await go("Prints", () => { showView("print"); openListDlg("arctool"); }, 1500); await go("Prints, history", () => document.querySelector("#arctool [data-prnmode=log], #arctool [data-pm=log]")?.click(), 1200); await shut();
await go("Statistics", () => showView("statsview"), 1500);
for (const b of [...document.querySelectorAll("#statsview button")].filter((x) => x.closest("[role=tablist], .seg")).slice(0, 8)) await go("Statistics", () => b.isConnected && b.click(), 450);
await go("Prices", () => openOpt(document.querySelector("#priceI").closest(".tool").id), 1200);
for (const t of ["Prices", "Bulk discount"]) await go("Prices", () => [...document.querySelectorAll("[data-wt]")].find((b) => b.textContent === L(t))?.click(), 500); await shut();
await go("Options", () => { showView("tools"); try { cedToggle(CABS()[0].key); } catch (e) {} }, 900);
await go("Options", () => { const h = document.querySelector("#vptool, #lantool, #tools .tool"); h.insertAdjacentHTML("beforeend", `<div class="habline"><small class="ohint habwarn">Starts without anyone looking at the <span class="nowrap ihn">plate${ihelp("x")}</span></small></div><p class="tmfslice">${icon("info", "ihi")}<span>Slice it in Bambu Studio</span></p><details class="tmfinfo" open><summary><span>Amounts estimated ${icon("info", "ihi")}</span></summary></details>`); unhide(); }, 700);
await go("Firmware", () => { const p = printerData.printers[0]; fwHow({ ...p, firmware: { now: "1", new: "2", file: { name: "a.zip" }, asof: 1 } }); }); await shut();
await go("Tidying up", () => { showView("reorg"); return tidyStart(); }, 1800); await go("Tidying up", () => document.querySelectorAll("details").forEach((d) => { d.open = true; }), 400);
return JSON.stringify({ seen: [...seen], bad });
"""


def main() -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        pg = p.chromium.launch(executable_path=os.environ.get("CHROME")).new_page(viewport={"width": 1280, "height": 1000})
        pg.goto(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/")
        pg.wait_for_function('typeof overview !== "undefined" && overview')
        pg.wait_for_timeout(1000)
        report(json.loads(pg.evaluate("async () => {" + STEPS + "}")))


def report(d: dict) -> None:
    for name, (off, size, width) in sorted(d["seen"], key=lambda x: -abs(x[1][0])):
        print(f"{'!!' if abs(off) > 1 else '  '} {off:+.1f} px  text {size:g} px, sign {width:g} px  {name}")
    print(len(d["seen"]), "signs,", sum(abs(x[1][0]) > 1 for x in d["seen"]), "off", *d["bad"], sep=" · ")


if __name__ == "__main__":
    main()
