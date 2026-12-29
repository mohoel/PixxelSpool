"""The examples in "What's new" (NEWS_DEMOS): each adds itself under the name news.py uses, the print of "Live in 3D" is one the 3D
view can show, and the topics say what they should (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
from filament_tool import news  # noqa: E402
from filament_tool.updater import _ver  # noqa: E402

STATIC = ROOT / "filament_tool" / "static"
bundles = json.loads((STATIC / "bundles.json").read_text(encoding="utf-8"))
app = {f: (STATIC / f).read_text(encoding="utf-8") for f in bundles["app.js"]}
there = {m: f for f, text in app.items() for m in re.findall(r"^\(window\.NEWS_DEMOS \|\|= \{\}\)\.(\w+) = \w+;$", text, re.M)}
ok("the examples are in the page", {"tap", "live3d", "push"} <= set(there), there)
for name in ("live3d", "push"):
    ok(f"{name}: it asks the server for nothing", not re.search(r"\bapi\(|\bfetch\(|setPref\(|localStorage", app[there[name]]))

new = news.shown(next(n for n in news.NEWS if n["id"] == "1.5.0"), {"since": "", "facts": set(), "models": [], "host": "pi"}, lambda v: v and _ver(v))
by = {t["title"]: t for t in news.NEWS[[n["id"] for n in news.NEWS].index("1.5.0")]["tiles"]}
ok("nothing to open where there is nothing to see", not [t for t in ("A new design", "Does your printer need you?", "New sounds", "Skip objects", "The scale learns", "The clock helps you tidy up") if by[t].get("go")])
ok("without a printer there is a large tile on top all the same", new["tiles"] and new["tiles"][0].get("size") == "hero", new["tiles"][:1])
order = list(by)
ok("the pixel clock stands right before what is new about it", order.index("Pixel clock") + 1 == order.index("The clock helps you tidy up"), order)

# the rocket: 16 bytes a path, every number within its field, the layers in order
m = re.search(r"^function demoRocket\(\) \{.*?^\}", app[there["live3d"]], re.M | re.S)
code = m.group(0) + """
var r = demoRocket(), w = new Uint16Array(r.buf), b = new Uint8Array(r.buf), h = r.head, max = 0, tall = 0, one = 0, cols = {}, flat = 0;
for (var i = 0; i < h.count; i++) { for (var j = 0; j < 4; j++) max = Math.max(max, Math.abs(w[i * 8 + j] / 100 + h.origin[j % 2])); tall = Math.max(tall, w[i * 8 + 4] / 100); one += w[i * 8 + 5]; cols[b[i * 16 + 14]] = 1; if (w[i * 8] === w[i * 8 + 2] && w[i * 8 + 1] === w[i * 8 + 3]) flat++; }
var up = h.layers.every(function (e, k) { return e > (k ? h.layers[k - 1] : 0); });
var out = { size: r.buf.byteLength === h.count * 16, last: h.layers[h.layers.length - 1] === h.count, up: up, z: h.z.length === h.layers.length, inside: max <= h.box[3] + 5, tall: tall, top: h.box[5], one: one, colors: Object.keys(cols).length, small: h.count < 60000, flat: flat };
"""
node, file = shutil.which("node"), f"{DATA}/rocket.js"
if node or sys.platform == "darwin":
    text = code + "console.log(JSON.stringify(out));" if node else f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
    open(file, "w").write(text)
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the print is whole", all(got.get(k) for k in ("size", "last", "up", "z", "inside", "small")) and got.get("flat") == 0, got or r.stderr)
    ok("it is as tall as it says and in three colors", got.get("tall") == got.get("top") and got.get("one") == 0 and got.get("colors") == 3, got)

# an example with a finger runs through on its own: nobody taps, types or scrolls meanwhile, only the x and Escape end it, all at once
m = re.search(r"^function demoFinger\(quit\) \{.*?^\}", app["js/demostage.js"], re.M | re.S)
code = """var heard = {}, setTimeout = function () {}, innerWidth = 400, innerHeight = 800, body = { classList: { add: function () {}, remove: function () {} } };
var document = { body: body, createElement: function () { return { classList: body.classList, setAttribute: function () {}, remove: function () {}, style: {} }; } };
var addEventListener = function (e, f) { heard[e] = f; }, removeEventListener = function (e) { delete heard[e]; };
""" + (m.group(0) if m else "") + """
var ended = 0, tell = function (type, more, x) { var r = [0, 0], e = Object.assign({ type: type, isTrusted: true, cancelable: true, target: { closest: function () { return x ? {} : null; } }, preventDefault: function () { r[0] = 1; }, stopImmediatePropagation: function () { r[1] = 1; } }, more); if (heard[type]) heard[type](e); return r.join(""); };
var start = function () { return demoFinger(function () { ended++; }); }, out = {}; start();
out.held = ["pointerdown", "mousedown", "click", "touchmove", "wheel", "keydown"].map(function (t) { return tell(t); }).join(" ") + " " + ended;
out.own = tell("click", { isTrusted: false }) + " " + tell("keydown", { metaKey: true, key: "r" });
out.x = tell("pointerdown", {}, true) + " " + ended + " " + tell("click", {}, true) + " " + ended + " " + tell("click") + " " + ended;
start(); out.esc = tell("keydown", { key: "Escape" }) + " " + ended + " " + Object.keys(heard).length;
var f = start(); f.off(); out.off = tell("click") + " " + ended;"""
file = f"{DATA}/finger.js"
if node or sys.platform == "darwin":
    text = code + "console.log(JSON.stringify(out));" if node else f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary));"""
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    for name, key, want in (("nothing else can be tapped, typed or scrolled", "held", "11 11 11 11 11 11 0"), ("what the finger taps itself, and the keys of the browser", "own", "00 00"),
                            ("the x ends the example once, after that all is as ever", "x", "00 0 11 1 00 1"), ("Escape, too", "esc", "11 2 0"), ("over by itself: nothing is held any more", "off", "00 2")):
        ok(name, got.get(key) == want, got.get(key, r.stderr[:300]))
done()
