"""An error that stopped the print on the pixel clock: also with the messages of the printer switched off for the phone. It is told
under "prints" then (watcher.py), and the clock said only PAUSE, without its red light."""
from helper import Clock, begin, done, ok, printer, step, tray, unit, watcher
from filament_tool import clocks, hms, push, wireless_reader
from filament_tool import watcher as W

begin()
hms._texts = lambda dev, lang: {"hms": {}, "err": {"07008003": "Failed to feed the filament."}}
r = wireless_reader.entry(wireless_reader.add_display("Clock", host="clock.test", via="ng")["id"])
for n, off in enumerate(((), ("printer",))):
    push.set_kinds([k for k in push.KINDS if k not in off])
    W.time = Clock()
    p, w = printer(), watcher()
    step(p, w, gcode_state="IDLE", mc_percent=0, print_error=0, ams=unit(tray(0)))
    for state, pct, err in (("RUNNING", 5, 0), ("RUNNING", 45, 0), ("PAUSE", 45, 0x07008003)):
        step(p, w, gcode_state=state, mc_percent=pct, layer_num=pct, total_layer_num=100, print_error=err, subtask_name="Vase", task_id=str(7 + n), subtask_id=str(7 + n))
    got = [m["view"] for m in clocks._state(r["id"])["msgs"] if m["what"] == "attention"]
    ok(f"switched off: {off}: what is wrong, in words", [(v["k"], v["t"]) for v in got] == [("error", "Filament stuck")], got)
    clocks._look_notes()
    ok("and its light", clocks.answer(r)["lights"][1] is True, clocks.answer(r))
    clocks._drop(r["id"], lambda m: True)
    from filament_tool import notices
    notices.clear()
    clocks._notes_at = 0
    clocks._look_notes()

# short, whole and never cut in the middle of a word
LONG = "The heatbed temperature is abnormal; the temperature sensor may have a short circuit or the cable may be loose"
v = lambda key, args, level="bad": clocks._note_view("printer", key, args, level, "")["t"]
for code, want in (("03008007", "Power failure"), ("07018011", "Filament empty"), ("0701210000020001", "Filament empty"), ("18008010", "Filament stuck"), ("03008016", "Nozzle clogged"),
                   ("0300800F", "Door open"), ("0C008042", "Spaghetti"), ("07028002", "Cutter stuck"), ("05008061", "Check plate")):
    ok(f"{code}: in words of our own", v(f"hms:7@45:{code}", [code, LONG, "Vase"]) == want, v(f"hms:7@45:{code}", [code, LONG, "Vase"]))
ok("told again: the same", v("hms:7@45:03008007#12", ["0300-8007", LONG, "Vase"]) == "Power failure")
ok("something else that stopped it", v("hms:7@45:0300ABCD", ["", LONG, "Vase"]) == "Printer paused", v("hms:7@45:0300ABCD", ["", LONG, "Vase"]))
ok("with several printers: which one", v("hms:7@45:0300ABCD", ["", LONG, "A1", "Vase"]) == "A1 paused", v("hms:7@45:0300ABCD", ["", LONG, "A1", "Vase"]))
ok("it did not stop", v("hms:7:0300ABCD", ["", LONG, "A1"], "warn") == "Check A1" and v("hms:7:0300ABCD", ["", LONG]) == "Check printer")
had, clocks.get_printers = clocks.get_printers, lambda: {"A1": None}        # name_of() falls back to the id
ok("a code without a text", v("hms:7:0300ABCD", ["0300-ABCD", "A1"]) == "Check A1" and v("hms:7:0300ABCD", ["0300-ABCD"]) == "Check printer", v("hms:7:0300ABCD", ["0300-ABCD", "A1"]))
clocks.get_printers = had
ok("a short sentence stays", v("hms:7:0300ABCD", ["", "The nozzle is cold. Please wait."]) == "The nozzle is cold")
ok("by hand", v("hand:p1:1766", ["Pull out the filament, then select “Done” on the printer once it is out", "A1"], "info") == "Filament by hand")
from filament_tool import settings
for lang in ("de", "en", "es", "fr", "nl"):
    settings.save({"lang": lang})
    ok(f"{lang}: all of them fit", all(0 < len(v(f"hms:7@45:{c}", ["", LONG, "Vase"])) <= 24 for c in ("03008007", "03008004", "03008016", "07008003", "0300800B", "03008042", "03008005", "03008003", "03008019", "0300ABCD")))
ok("a long name ends with a word", clocks._plain("Kleine Rakete mit grossem Antrieb", 24) == "Kleine Rakete mit", clocks._plain("Kleine Rakete mit grossem Antrieb", 24))
ok("one long word is cut", clocks._plain("x" * 50, 20) == "x" * 20)
done()
