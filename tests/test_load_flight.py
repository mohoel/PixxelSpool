"""A spool on its way into the AMS never cuts through its neighbors (js/loadscene.js, the window "Put in the spools"): it turns
and moves to the side only above their tops. Measured on the shapes themselves at every height, also against the housing."""
import json
import shutil
import subprocess
import sys

from helper import DATA, ROOT, done, ok

CODE = "var calmOn = () => false; var out = {};\n" + (ROOT / "filament_tool/static/js/loadscene.js").read_text(encoding="utf-8").replace('"use strict";', "", 1) + """
var P = Loading.POSE, cos = Math.cos, sin = Math.sin;
// points all over a spool that stands at x, y and is turned by yaw
var points = (x0, q) => { const l = []; for (const x of [-P.w, -P.w / 2, 0, P.w / 2, P.w]) for (const r of [P.r, 7, 4]) for (let i = 0; i < 72; i++) { const a = i / 36 * Math.PI, z = r * sin(a); l.push([x0 + q.x + x * cos(q.yaw) + z * sin(q.yaw), q.y + r * cos(a), z * cos(q.yaw) - x * sin(q.yaw)]); } return l; };
var worst = (rest) => { let d = 99; for (let y = 0; y <= P.away; y += 0.1) for (const side of [-1, 0, 1]) for (let t = 0; t < 12; t += 3) for (const p of points(0, Loading.pose(y, side, t))) d = Math.min(d, rest(p)); return +d.toFixed(2); };
// how far a point is from the spool in the slot beside it, less than 0 inside
var beside = (n) => (p) => Math.max(Math.abs(p[0] - n * P.step) - P.w, Math.hypot(p[1] - P.axle, p[2]) - P.r);
out.left = worst(beside(-1)); out.right = worst(beside(1));
out.wall = worst((p) => Math.max(Math.abs(Math.abs(p[0]) - P.step / 2) - 0.2, p[1] - 8.2, Math.abs(p[2]) - 10.4));      // the walls between the slots
out.down = [0, 1, 2, 3].map((i) => { const q = Loading.pose(P.clear * i / 3, 1, 5); return [q.x, q.yaw]; });
out.turns = Loading.pose(P.up).yaw; out.calm = Loading.pose(P.up, 0, 1, true).y - Loading.pose(P.up, 0, 2, true).y;
// the wait in the air leaves the ones below alone, also turned by the largest angle and at its lowest point
out.air = Math.min(...Array.from({ length: 60 }, (_, i) => Math.min(...points(0, Loading.pose(P.up, 0, i / 3)).map((p) => p[1])))) - (P.axle + P.r);
"""
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/flight.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("never closer to the one beside it than when both lie in their slots", min(got.get("left", -9), got.get("right", -9)) >= 1.3, got or r.stderr)
    ok("nor through the walls between the slots", got.get("wall", -9) > 0, got)
    ok("straight up and down as long as something is beside it", got.get("down") == [[0, 0]] * 4, got)
    ok("above it turns to show itself", got.get("turns", 0) > 0.5, got)
    ok("it waits above all of them", got.get("air", -9) > 3, got)
    ok("still when movements are off", got.get("calm") == 0, got)
done()
