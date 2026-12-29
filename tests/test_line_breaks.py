"""Texts that broke in two: the buttons and tiles of a print in a narrow window, its state, a long medal name."""
import json
import re
from pathlib import Path

from helper import done, ok

APP = Path(__file__).resolve().parent.parent / "filament_tool"
css = lambda name: (APP / "static" / "css" / name).read_text()

details = css("details.css")
narrow = details[details.index("a narrow window (phone, tablet)"):]
narrow = narrow[:narrow.index("\n}")]
ok("the window of a print is as narrow on a tablet as on a phone (wide from 1000 px on)", bool("@media (max-width: 1000px)" in narrow))
ok("main button on a row of its own, the menu beside the others", bool("grid-template-columns: auto auto min-content" in narrow and "grid-column: 1 / -1" in narrow))
ok("three tiles in a row: the price stays on one line", bool(re.search(r"\.dtiles:has\(> \.dtile:nth-child\(3\):last-child\) > \.dtile > b \{ font-size: clamp\(", details)))
ok("'Cancelled · add a reason' on one line", bool(re.search(r"\.whyat \+ \.badge \{[^}]*white-space: nowrap", css("whyfailed.css"))))
ok("its arrow stays at the edge, never on a line of its own", bool(re.search(r"dd:has\(> \.whyat\) > \.chev \{ position: absolute", css("whyfailed.css"))))

de = json.loads((APP / "locales" / "de.json").read_text())
de = de.get("texts", de)
ok("a soft hyphen: the medal's name is wider than its column on a phone", bool("\u00ad" in de["Christmas print {0}"]))
done()
