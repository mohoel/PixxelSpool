// "Preview" of "Firmware over the network" in the news: the real window of a printer in LAN-only mode (printerfw.js) with a made-up one
// (demostage.js). No file is chosen: a tap on the button lets one run onto its USB stick, and it can be deleted again.
function openDemoFw() {
  const p = { id: "demo", name: "P2S", model: "P2S", serial: "", ip: "", on: true, firmware: { now: "01.03.00", new: "01.03.20", asof: "", file: {} } }, cfg = { ...bbCfg, printers: [...(bbCfg.printers || []), p] };
  let first = 0, tick = 0;
  const end = demoStage({ data: { bbCfg: cfg }, answer: (path, method) => { if (path === "api/bambu/config") return cfg; if (path !== "api/printer/demo/firmware") return undefined; if (method === "DELETE") p.firmware.file = {}; return { file: p.firmware.file }; } }); if (!end) return;
  fwHow(p); const w = winTop()._win, box = w.box;
  const run = () => {      // as the real one: first to PixxelSpool, then onto the stick
    clearTimeout(first); if (FW_UP.demo != null || p.firmware.file.name) return; let x = 0; FW_UP.demo = 0; fwDraw("demo");
    tick = setInterval(() => { x = Math.min(1, x + .02 + Math.random() * .025); FW_UP.demo = x / .3; if (x < 1) return fwDraw("demo"); clearInterval(tick); delete FW_UP.demo; p.firmware.file = { name: "offline-ota-p2s_v01.03.20.zip", version: "01.03.20", size: 268 * 2 ** 20 }; fwDraw("demo"); }, 90);
  };
  box.addEventListener("click", (e) => { if (e.target.closest(".fwpick")) { e.preventDefault(); e.stopPropagation(); run(); } }, true);
  box.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.closest(".fwpick")) { e.preventDefault(); e.stopPropagation(); run(); } }, true);
  first = setTimeout(run, 2200);
  w.gone = () => { clearTimeout(first); clearInterval(tick); delete FW_UP.demo; end(); drawBambuCfg(); };
}
(window.NEWS_DEMOS ||= {}).fw = openDemoFw;
