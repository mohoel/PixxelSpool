"""Jobs › Text for Claude: the text says the wish, the printer and the filament, and nothing that belongs to the user alone.
Every made-up spool, printer and order here carries things that must never be in it."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})", (JS / file).read_text(encoding="utf-8"), re.M | re.S)
    return m.group(0)


def const(file, name):
    return re.search(rf"^const {name} = [^\n]*", (JS / file).read_text(encoding="utf-8"), re.M).group(0)


src = (JS / "textclaude.js").read_text(encoding="utf-8")
CODE = """
var fill = (s, a) => String(s).replace(/\\{(\\d)\\}/g, (_, n) => a[n] ?? ""), L = (s, ...a) => fill(s, a), Lp = (n, one, many) => fill(n === 1 ? one : many, [n]), LOCALE = "en-GB", LANG = "en";
var DEC = () => ".", money = (v) => v + " EUR", gkg = (g) => g + " g", dateShort = (d) => d, cname = (p) => p.name_en, colsOf = (p) => p.colors || [], isEmptyTray = () => false, usedUp = (s) => s.used_up === true;
var secret = { uuid: "SECRET1", tag_uid: "SECRET2", serial: "SECRET3", sn: "SECRET3", ip: "SECRET4", host: "SECRET4", access_code: "SECRET5", location: "SECRET6", place: "SECRET6", order_no: "SECRET7", order: "SECRET7", supplier: "SECRET8", note: "SECRET9", order_id: "SECRET7" };
var sp = (id, line, name_en, hex, g, o) => ({ ...secret, id, product_id: id, line, name_en, hex, g, status: "opened", line_price: 20, ...o });
var spools = [sp(1, "PLA Basic", "Jade White", "#ffffffFF", 640, { ams_slot: "AMS 1 · Slot 1", printer_id: "p1" }), sp(2, "PLA Matte", "Dark | Red", "#BB3D43", null, { ams_slot: "AMS 1 · Slot 2", printer_id: "p2" }),
  sp(3, "PLA Basic", "Black", "#000000", 1000), sp(3, "PLA Basic", "Black", "#000000", null), sp(4, "PETG HF", "Blue", "#0000FF", 0, { used_up: true }), sp(5, "ABS", "Green", "#00FF00", 500, { status: "empty" })];
var allSpools = () => spools, gramsLeft = (s) => s.g, spoolPrice = (s) => s.line_price;
var printerData = { printers: [{ ...secret, id: "p1", model: "H2C", printer_name: "SECRET10", status: "ok", connected: true, mounted: [{ diameter: 0.4, sn: "SECRET3" }, { diameter: 0.6 }] }, { ...secret, id: "p2", model: "A1", status: "ok", connected: true, mounted: [{ diameter: 0.4 }] }] };
var overview = { ams: [{ ...secret, name: "AMS 1 · Slot 1", kind: "pro", printer: "p1", spool: spools[0] }, { ...secret, name: "AMS 1 · Slot 3", kind: "pro", printer: "p1", type: "PETG", color: "#112233FF", remain: 50, tray_weight: 1000 }, { ...secret, name: "AMS 1 · Slot 2", kind: "lite", printer: "p2", spool: spools[1] }] };
var insights = { shopping: { noted: [{ ...secret, qty: 2, line: "PLA Basic", name_en: "Red" }, { ...secret, qty: 1, line: "PLA Basic", name_en: "Ordered one", state: "ordered" }] } };
var api = async (u) => u.includes("stats") ? { months: [{ month: "2026-12", prints: 3, grams: 120, spent: 99 }] } : { prints: [{ ...secret, ts: "2026-12-27 10:00:00", name: "Vase.gcode.3mf", state: "failed", grams: 12, archive: "SECRET11", detail: [{ slot: "SECRET12" }] }] };
%s
var out = {};
(async () => {
  TC.wish = " A sign "; TC.size = "120,5"; out.start = await tcText(); TC.from = "ams"; out.model = await tcText();
  TC.printer = "p2"; TC.size = "cats"; out.other = await tcText();
  TC.from = "some"; out.none = await tcText();
  TC.from = "all"; for (const k of ["list", "used", "prints", "prices"]) TC.on.model.add(k); out.full = await tcText();
  TC.kind = "ask"; TC.wish = "Is it enough?"; for (const k of ["printer", "list", "used", "prints", "prices"]) TC.on.ask.add(k); out.ask = await tcText();
  printerData.printers = [{ ...secret, id: "p1", model: "H2C", printer_name: "SECRET10", status: "error", connected: false }, printerData.printers[1]]; out.away = await tcText();
  overview = null; printerData = null; insights = null; spools = []; api = () => Promise.reject(new Error("off")); out.bare = await tcText();
})();
""" % "\n".join([const("manual.js", "BAMBU_BRAND"), const("spoolpage.js", "PAGE_KIND"), const("ams.js", "isExt"), const("ams.js", "unitOf"), const("archive.js", "fileStem"),
                 "var CUR = () => 'EUR';", function("prices.js", "plainNum"), function("catalog.js", "colorList"), src[:src.index("let tcWin")]])
node = shutil.which("node")
if node or sys.platform == "darwin":
    run, text = ([node], CODE + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);") if node else (["/usr/bin/osascript", "-l", "JavaScript"],
        f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
    file = f"{DATA}/claude.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("eight texts were made", len(got) == 8 and all(got.values()), r.stderr or got)
    whole = json.dumps(got, ensure_ascii=False)
    ok("no serial number, address, code, place, order, note or own name", "SECRET" not in whole, re.findall(r".{60}SECRET\d+", whole)[:3])
    ok("all colors at first", all(x in got["start"] for x in ("Jade White", "Dark Red")), got["start"])
    ok("and only what is in the AMS of this printer counts as in it", re.search(r"Dark Red \| [^\n]* \| \n", got["start"] + "\n") and re.search(r"Jade White \|[^\n]* yes", got["start"]), got["start"])
    m = got.get("model", "")
    ok("the wish and the size, without stray spaces", "What I want:\nA sign\nMaximum size: 120.5 mm" in m, m)
    ok("the printer with nozzles and AMS", "My printer: Bambu Lab H2C, two nozzles, left 0.4 mm, right 0.6 mm, AMS 2 Pro" in m, m)
    ok("what is in its AMS, also a spool PixxelSpool does not know", "Bambu Lab | PLA Basic | Jade White | #FFFFFF | 1 | 640 | yes\n– | PETG | – | #112233 | 1 | 500 | yes" in m and "Red" not in m, m)
    ok("the other printer has its own", "Dark Red" in got["other"] and "Jade" not in got["other"] and "Maximum" not in got["other"], got["other"])
    ok("no color chosen: no list, and no rule about one", "from this list" not in got["none"] and "Brand |" not in got["none"] and "Please:" in got["none"], got["none"])
    f = got["full"]
    ok("all colors, empty ones not", "| Black | #000000 | 2 | at least 1000 |" in f and "Blue" not in f and "Green" not in f and "“at least” means" in f, f)
    ok("prices only when asked for", "20 EUR" in f and "EUR" not in m, f)
    ok("shopping list without what is ordered", "2× PLA Basic Red" in f and "Ordered one" not in f, f)
    ok("months and prints", "2026-12: 120 g, 3 prints" in f and "2026-12-27 | Vase | 12 g | Print cancelled" in f, f)
    a = got["ask"]
    ok("what PixxelSpool is stands in every text, right after the wish", all(t.count("What PixxelSpool is:") == 1 for t in got.values()) and m.index("What I want:") < m.index("What PixxelSpool is:") < m.index("My printer:"), m)
    ok("the way of the file there and back, and what follows from it", re.search(r"What happens with your model:\n1\. .*3MF.*\n2\. .*Bambu Studio.*\n3\. .*\.gcode\.3mf .*PixxelSpool", m) and "What the file has to be like:\n- One 3MF" in m, m)
    ok("no hex colors from a list that is not there", "hex color" in m and "hex color" not in got["none"] and "Give each part a clear name." in got["none"], got["none"])
    ok("a question starts with the question and has no 3D part", a.startswith("Is it enough?\n") and "3D Builds" not in a and "3MF" not in a and "Please:\n- Answer from this data" in a, a)
    ok("every printer in a question", a.count("Bambu Lab H2C") == 1 and a.count("Bambu Lab A1") == 1, a)
    ok("one that is switched off: its model, and nothing about its AMS", "\nBambu Lab H2C\nBambu Lab A1, nozzle" in got["away"], got["away"])
    ok("an empty app gives the question alone", got["bare"].startswith("Is it enough?") and "|" not in got["bare"], got["bare"])
pj, page = (JS / "projects.js").read_text(encoding="utf-8"), (ROOT / "filament_tool/static/index.html").read_text(encoding="utf-8")
ok("opened from “Plan a project”, with the colors chosen there one has a spool of", 'id="projclaude"' in page and "catclaude" not in page + src
   and 'if (ids.length) Object.assign(TC, { kind: "model", from: "some", picked: new Set(ids) }); openTextClaude();' in pj and 'openListDlg("project")' in src)
done()
