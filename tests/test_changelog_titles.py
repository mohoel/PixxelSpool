"""The changes of a big release are shown folded: titles, a tap opens the text (mdNotes in dialogs.js). A point without a title of its
own stands there open and looks as if it belonged to the one above, which then seems impossible to shut."""
import re

from helper import ROOT, done, ok

for name in ("CHANGELOG.md", "CHANGELOG.de.md"):
    newest = (ROOT / name).read_text(encoding="utf-8").split("\n## [")[1]
    points = re.findall(r"(?m)^- .*", newest)
    # as mdNotes: only a long list is folded
    missing = [p[:60] for p in points if not re.match(r"- \*\*.+?:?\*\*:?\s*\S", p)] if len(newest) > 3000 else []
    ok(f"{name}: every point has a title", not missing, missing)
    # shown alone: a title is no half sentence that goes on in the text
    cut = [p[:60] for p in points if re.match(r"- \*\*[^*]+[,.]\*\*|- \*\*[^*]+[^:?!*]\*\*", p)] if len(newest) > 3000 else []
    ok(f"{name}: every title stands by itself", not cut, cut)
done()
