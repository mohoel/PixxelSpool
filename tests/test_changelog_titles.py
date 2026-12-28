"""The changes of a big release are shown folded: titles, a tap opens the text (mdNotes in dialogs.js). A point without a title of its
own stands there open and looks as if it belonged to the one above, which then seems impossible to shut."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bad = []
for name in ("CHANGELOG.md", "CHANGELOG.de.md"):
    newest = (ROOT / name).read_text(encoding="utf-8").split("\n## [")[1]
    points = re.findall(r"(?m)^- .*", newest)
    # as mdNotes: only a long list is folded
    missing = [p[:60] for p in points if not re.match(r"- \*\*.+?:?\*\*:?\s*\S", p)] if len(newest) > 3000 else []
    print("ok  " if not missing else "FAILED", name, "every point has a title", missing)
    bad += missing
raise SystemExit(1 if bad else 0)
