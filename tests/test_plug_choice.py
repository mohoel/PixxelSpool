"""Options › plugs of the printers: a tap on the choice opens it and nothing else. In 1.5.0 the choice carried the mark of the button
on the printer's card (data-plug), so that the tap switched the plug, and with it the printer, off."""
import re
from helper import ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"
src = {f.name: f.read_text(encoding="utf-8") for f in sorted(JS.glob("*.js"))}
FIELD = r"<(?:select|input|textarea|label)\b((?:[^<>`]|\$\{(?:[^{}]|\{[^{}]*\})*\})*)"
marks = {}
for name, s in src.items():
    for m in re.finditer(FIELD, s):
        for a in re.findall(r"\bdata-[a-z0-9-]+", m[1]):
            marks.setdefault(a, set()).add(name)

climate, card = src["climate.js"], src["printercard.js"]
ok("the choice has a mark of its own", "data-plugfor" in marks and not {"data-plug", "data-light"} & set(marks), {k: v for k, v in marks.items() if "plug" in k})
ok("... which is what is saved", 'saveInto("plugs", e.target.dataset.plugfor, e.target.value)' in climate and "dataset.plug)" not in climate and "dataset.plug," not in climate)
posts = [(n, i) for n, s in src.items() for i in (m.start() for m in re.finditer(r'"api/printer/plug"', s))]
at = card.index('document.addEventListener("click", async (e) => {\n  const lb = ')
end = card.index("\n});", at)
ok("the plug is switched in one place only", posts and all(n == "printercard.js" and at < i < end for n, i in posts), posts)
ok("... and only by their buttons", re.findall(r'closest\("([^"]+)"\)', card[at:end].split("\n")[1]) == ["button[data-light]", "button[data-plug]"], card[at:end].split("\n")[1])
ok("the buttons are there", re.search(r'<button type="button" class="plight pplug[^`]*data-plug=', card) and re.search(r'<button type="button" class="plight [^`]*data-light=', card))

# no other field either: what a tap anywhere on the page listens for is never on a field, unless it asks for more than the mark
shared = []
for name, s in src.items():
    for m in re.finditer(r'^document\.addEventListener\("click"', s, re.M):
        stop = min(i for i in (s.find("\n});", m.start()), s.find("\n}, true);", m.start()), len(s)) if i >= 0)
        line = s[m.start():s.index("\n", m.start())]
        body = line if line.rstrip().endswith("});") else s[m.start():stop]
        shared += [(name, a) for a in re.findall(r'e\.target\.closest\??\.?\("\[(data-[a-z0-9-]+)\]"\)', body) if a in marks]
ok("no field reacts to a tap like a button elsewhere", not shared, shared)
done()
