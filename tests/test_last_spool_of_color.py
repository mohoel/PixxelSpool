"""The window that starts a print chooses the spool of the last print of the file. Whose spool is whose is told by the color: a filament
whose own spool PixxelSpool did not know then is not given that of another color beside it. And a replacement color somebody chose that is
not loaded is not printed in the original one without a word. Runs lastOf and autoPick of js/printagain.js (node, or macOS)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"
src, photo = (JS / "printagain.js").read_text(encoding="utf-8"), (JS / "photo.js").read_text(encoding="utf-8")
cut = lambda a, b, of=src: of[of.index(a):of.index(b, of.index(a))]        # noqa: E731
CODE = """
var out = {}, st = { plate: 1 }, pre = {}, plan = {}, overview = { ams: [] }, products = [{ id: 7, line: "PLA Matte", hex: "#0A2989" }], tidyMat = (w) => ["PLA", "PETG"].includes(w.toUpperCase()), offSide = () => false;
%s
%s
%s
var row = (id, product, hex, grams) => ({ spool_id: id, product_id: product, hex: hex, grams: grams, line: "PLA Basic" });
var fil = (id, color, grams) => ({ id: id, type: "PLA", color: color, grams: grams });
var who = (fils, rows) => { plan.last = { 1: rows }; var l = lastOf(fils); return fils.map((f) => l[f.id] ? l[f.id].spool_id : 0).join(); };
var RED = "#C12E1F", ORANGE = "#FF6A13";
out.gone = who([fil(1, RED, 4.6), fil(6, ORANGE, 1.3)], [row(40, 1, ORANGE, 1.3)]);
out.both = who([fil(1, RED, 4.6), fil(6, ORANGE, 1.3)], [row(40, 1, ORANGE, 1.3), row(41, 2, RED, 4.6)]);
out.alone = who([fil(1, RED, 4.6)], [row(40, 1, ORANGE, 4.6)]);      // printed in another color on purpose: again so
out.near = who([fil(1, "#FFFFFF", 4), fil(2, "#F7E6DE", 1.7)], [row(38, 34, "#FFFFFF", 5.7)]);      // both from the white one
var P = { id: "p", slots: [{ gid: 0, name: "S1", type: "PLA", color: ORANGE }] }, traySpool = () => ({ id: 40, product_id: 1 });
plan.last = { 1: [row(40, 1, ORANGE, 1.3)] }; out.slot = JSON.stringify(autoPick(P, [fil(1, RED, 4.6), fil(6, ORANGE, 1.3)]).out);
var want = (id, color, known) => { pre = { prefer: { 6: id } }; P.slots[0].color = color; var was = traySpool; if (!known) traySpool = () => null; var o = autoPick(P, [fil(6, ORANGE, 1.3)]).out; traySpool = was; return JSON.stringify(o); };
out.away = want(7, ORANGE, true); out.there = want(1, ORANGE, true); out.nameless = want(7, "#0A2A8A", false); out.other = want(7, ORANGE, false);
%s
""" % (photo[photo.index("function hex2rgb"):photo.index("\n}", photo.index("function dE00")) + 2],
       cut("  const sameType = ", "  // another material altogether"), cut("  const RP_TOL = ", "  const traySpool") + cut("  const lastOf = ", "  // not in the AMS: a spool"), "%s")
node = shutil.which("node")
run = [node] if node else ["osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
if run:
    file = f"{DATA}/last.js"
    with open(file, "w", encoding="utf-8") as f:
        f.write(CODE % ("console.log(JSON.stringify(out));" if node else "JSON.stringify(out);"))
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the red spool of then is not known: red does not take the orange one", got.get("gone") == "0,40", got or r.stderr)
    ok("both known: each its own", got.get("both") == "41,40", got)
    ok("printed in another color on purpose: again so", got.get("alone") == "40", got)
    ok("two that look alike from one spool: again so", got.get("near") == "38,38", got)
    ok("so red has no slot, and is asked for", got.get("slot") == '{"6":0}', got)
    ok("the chosen replacement is not loaded, the original color is: not taken", got.get("away") == "{}", got)
    ok("the chosen one is loaded: its slot", got.get("there") == '{"6":0}', got)
    ok("a slot nobody named that looks like the chosen one stands for it, another color does not", [got.get("nameless"), got.get("other")] == ['{"6":0}', "{}"], got)
done()
