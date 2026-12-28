"""PixxelSpool says "du" in German: our own texts, the settings of the slicer, and the messages of the printer, whose
texts come from Bambu Lab with "Sie"."""
import json
import re
import time
from pathlib import Path

from helper import done, ok
from filament_tool import hms
from filament_tool.informal import du

ROOT = Path(__file__).resolve().parent.parent / "filament_tool"
# "Sie" for a thing stands at the start of a sentence, or after a full stop or colon; the one for a person after a verb
FORMAL = re.compile(r"[a-zäöüß]n Sie\b|\bIhnen\b|\b(?:[Bb]evor|[Ww]enn|[Nn]achdem|[Ww]ährend|[Ff]alls|[Ss]obald|[Ss]odass|[Dd]ass|[Dd]amit|[Oo]b) Sie\b")

for rel in ("locales/de.json", "static/slicer/options.de.json"):
    f = ROOT / rel
    if f.exists():
        bad = [v for v in json.loads(f.read_text(encoding="utf-8")).values() if isinstance(v, str) and FORMAL.search(v)]
        ok(f"{rel}: nobody is addressed as Sie", not bad, bad[:5])

for sie, want in {
    "Bitte prüfen und reinigen Sie das Heizbett.": "Bitte prüfe und reinige das Heizbett.",
    "Bitte entnehmen Sie das Filament und versuchen Sie es erneut.": "Bitte entnimm das Filament und versuche es erneut.",
    "Bitte bestätigen Sie die Platzierung, bevor Sie fortfahren.": "Bitte bestätige die Platzierung, bevor du fortfährst.",
    "Warten Sie, bevor Sie Material laden/entladen.": "Warte, bevor du Material lädst/entlädst.",
    "Wenn Sie es mehrmals versucht haben und es immer noch fehlschlägt, wenden Sie sich bitte an den Kundendienst.":
        "Wenn du es mehrmals versucht hast und es immer noch fehlschlägt, wende dich bitte an den Kundendienst.",
    "Wenn Sie ein AMS verwenden oder die Position kalibrieren, können Sie dies ignorieren.":
        "Wenn du ein AMS verwendest oder die Position kalibrierst, kannst du dies ignorieren.",
    "Sie können die Kammertür öffnen. Möchten Sie fortfahren?": "Du kannst die Kammertür öffnen. Möchtest du fortfahren?",
    "Um Sie und Ihren Drucker zu schützen, wechseln Sie das Hotend.": "Um dich und deinen Drucker zu schützen, wechsle das Hotend.",
    "Ihre Düse ist verstopft. Verringern Sie die Temperatur.": "Deine Düse ist verstopft. Verringere die Temperatur.",
    "Überprüfen Sie die Slicer-Einstellungen oder starten Sie neu.": "Überprüfe die Slicer-Einstellungen oder starte neu.",
    "Brechen Sie den Druck ab, reinigen die Düse oder passen Sie die Platte an.":
        "Brich den Druck ab, reinige die Düse oder passe die Platte an.",
    "Informationen zur Fehlerbehebung finden Sie im Assistenten.": "Informationen zur Fehlerbehebung findest du im Assistenten.",
    "Wenn es klemmt, finden Sie Hilfe im Wiki. Haben Sie das Filament entfernt?": "Wenn es klemmt, findest du Hilfe im Wiki. Hast du das Filament entfernt?",
    "Bitte finden Sie die Ursache. Nach der Reparatur klicken Sie auf „Weiter“.": "Bitte finde die Ursache. Nach der Reparatur klicke auf „Weiter“.",
    "Störung der Klappe: Sie kann verklemmt sein.": "Störung der Klappe: Sie kann verklemmt sein.",
    "Die Düse ist heiß. Sie kühlt ab.": "Die Düse ist heiß. Sie kühlt ab.",
}.items():
    ok(want, du(sie) == want, du(sie))

# the printer's messages, where they are read: German rewritten, other languages as they come
code = {"attr": 0x03000100, "code": 0x00010001}
ecode, dev = "0300010000010001", hms._dev("03900A000000000")
for lang, text in (("de", "Bitte starten Sie den Drucker neu."), ("en", "Please restart the printer."), ("nl", "Start Sie opnieuw.")):
    hms._mem[(dev, lang)] = (time.time(), {"hms": {ecode: text}, "err": {"03008001": text}})
want = "Bitte starte den Drucker neu."
said = [m["text"] for m in hms.decode([code], 0x03008001, "03900A000000000", "de")]
ok("text of a code", [hms.text_of(c, dev, "de") for c in (ecode, "03008001")] == [want] * 2)
ok("messages of the printer", said == [want, want], said)
ok("other languages as they come", (hms.text_of(ecode, dev, "nl"), hms.text_of(ecode, dev, "en")) == ("Start Sie opnieuw.", "Please restart the printer."))
done()
