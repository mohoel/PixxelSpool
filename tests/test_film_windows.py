"""Two windows with a film: the one of a release (news.js) fills the whole screen in black, the one of storage setup (storageedit.js)
stays a window. In 1.5.0 they shared a class, and the rules of the first tore the second apart."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
static = ROOT / "filament_tool" / "static"
part = lambda f, name: (re.search(rf"\nasync function {name}\(.*?\n}}\n", (static / "js" / f).read_text(encoding="utf-8"), re.S) or [""])[0]
code = part("news.js", "filmWindow") + part("storageedit.js", "storageFilm")
ok("both windows are found", "function filmWindow(" in code and "function storageFilm(" in code)
# opened for real up to the window itself: what ask() is given is what the window is
code = """const innerHeight = 900, innerWidth = 1440, window = {}, L = (x) => x, esc = L, icon = L; let now = "";
const ask = (html, o) => { out[now] = o.cls; throw 0; };""" + code + """
now = "release"; filmWindow("1.5.0").catch(() => {}); now = "storage"; storageFilm().catch(() => {});"""
node = shutil.which("node")
run = [node] if node else ["/usr/bin/osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
if run:
    full = "var out = {}; try {" + code + "} catch (e) { out.error = String(e); }"
    open(f"{DATA}/film.js", "w", encoding="utf-8").write(full + "\nconsole.log(JSON.stringify(out));" if node else
        f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(full)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
    r = subprocess.run([*run, f"{DATA}/film.js"], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("both open", {"release", "storage"} == set(got), got or r.stderr)
    css = re.sub(r"/\*.*?\*/", "", (static / "css" / "news.css").read_text(encoding="utf-8"), flags=re.S)
    # every rule that turns a window black or takes its padding away, with the classes it asks for
    full = [set(re.findall(r"\.([\w-]+)", m)) - {"dlgwrap"} for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if "background: #000" in body
            for m in re.findall(r":has\(> [^)]*\)|\.dlg\.[\w.-]+", sel)]
    hit = lambda which: [x for x in full if x <= {"dlg", "askdlg", *got.get(which, "").split()}]
    ok("the film of a release: the whole screen, in black", len(hit("release")) >= 2, full)
    ok("the film of storage setup: none of it", not hit("storage"), hit("storage"))
    ok("and it keeps its own width", ".dlg.filmdlg" in (static / "css" / "storagehelp.css").read_text(encoding="utf-8") and "filmdlg" in got.get("storage", "").split(), got)
done()
