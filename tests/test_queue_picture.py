"""The small picture in the print queue: in the color chosen for the print, like the large one in its window (queueDye, node or what macOS
brings along), and kept when the list is drawn anew although a dyed picture has another address."""
import json
import re
import shutil
import subprocess
import sys

from helper import DATA, ROOT, begin, done, ok

begin()
js = {f: (ROOT / "filament_tool" / "static" / "js" / f"{f}.js").read_text(encoding="utf-8") for f in ("queue", "prints")}
m = re.search(r"^function queueDye\(.*?^\}", js["queue"], re.M | re.S)
code = (m.group(0) if m else "") + """
var red = { hex: "#DE4343" }, one = { fe: { id: 1, color: "#8A6A5C" }, prod: red }, two = { fe: { id: 2, color: "#ffffffff" }, prod: { hex: "#FFFFFF" } };
var out = { chosen: queueDye([one, two], { 1: 7 }), none: queueDye([one, two], {}), empty: queueDye([one], undefined), same: queueDye([two], { 2: 5 }),
  unknown: queueDye([{ fe: { id: 1, color: "" }, prod: red }], { 1: 7 }), gone: queueDye([{ fe: { id: 1, color: "#8A6A5C" }, prod: undefined }], { 1: 7 }), nothing: queueDye(undefined, {}) };"""
node, file = shutil.which("node"), f"{DATA}/dye.js"
if node or sys.platform == "darwin":
    open(file, "w").write(code + "console.log(JSON.stringify(out));" if node else f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("another filament chosen: its color, the others as in the file", got.get("chosen") == [[1, "#8A6A5C", "#DE4343"], [2, "#FFFFFF", "#FFFFFF"]], got or r.stderr)
    ok("nothing chosen, the same color, no color known: the picture of the file", got and not any(got.get(k) for k in ("none", "empty", "same", "unknown", "gone", "nothing")), got)
ok("the list, the start time and the window use it", js["queue"].count("queuePic(e") == 2 and "queueDye(xs, st.prefer)" in js["prints"])
ok("known by what it shows, not by its address", js["queue"].count("dataset.q + i.dataset.pic") == 2 and "data-pic=" in js["queue"])
done()
