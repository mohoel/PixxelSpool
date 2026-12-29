"""The window "Selling price" (js/price.js): from an amount of your own there is a way back to the suggestion, and from an amount per
print hour of your own back to the one PixxelSpool starts with."""
import json
import shutil
import subprocess
import sys

from helper import DATA, ROOT, done, ok

SRC = (ROOT / "filament_tool/static/js/price.js").read_text(encoding="utf-8")
CODE = """var set = { price_hour: null }, SET = () => set, allSpools = () => [], esc = (t) => t, money = (v) => v.toFixed(2), L = (t, ...a) => a.reduce((r, x, i) => r.replace("{" + i + "}", x), t);
""" + SRC + """
var out = {}, say = (...a) => priceSay(...a).replace(/<span class="sub">(.*?)<\\/span>/g, "$1;").replace(/<button.*?data-pr="(.*?)">(.*?)<\\/button>/g, "[$1 $2]");
out.begin = say(1, 1, true, ""); out.own = say(1.5, 1, true, ""); out.loss = say(.1, 1, false, "");
set.price_hour = 1.27; out.rate = say(1.5, 1.5, true, ""); out.told = say(1.37, 1.5, true, "From now on"); out.both = say(2, 1.5, true, "");
set.price_hour = priceHour0(); out.same = say(1, 1, true, "");
"""
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
ObjC.deepUnwrap(c.evaluateScript("({{ all: JSON.stringify(out) }})").toDictionary).all"""
else:
    run = None
if run:
    file = f"{DATA}/pricereset.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the suggestion as it comes: nothing to take back", got.get("begin") == "Suggestion;", r.stdout + r.stderr)
    ok("an amount of its own: keep it for all, or back to the suggestion", got.get("own") == "[always Always use this][idea Suggestion 1.00]", got.get("own"))
    ok("below the costs: only back", got.get("loss") == "[idea Suggestion 1.00]", got.get("loss"))
    ok("an amount per hour of its own: said, and it can be reset", got.get("rate") == "1.27 per print hour;[reset Reset]", got.get("rate"))
    ok("also right after it was set", got.get("told") == "From now on;[reset Reset]", got.get("told"))
    ok("both: first back to the own suggestion", got.get("both") == "[always Always use this][idea Suggestion 1.50]", got.get("both"))
    ok("the one PixxelSpool starts with is none of its own", got.get("same") == "Suggestion;", got.get("same"))
ok("reset takes the amount per hour out and shows the suggestion", 'if (a === "reset") { if (await always(null)) set(idea()); }' in SRC)
done()
