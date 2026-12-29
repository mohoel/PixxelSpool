"""More colors than the AMS has slots, on printers with one and two nozzles: the external spool may take one of them, but one nozzle does
not change between the AMS and that spool by itself, so nothing starts that way without a person. And a Filament Track Switch that was
taken off: the printer still names it, "aux" says that it is gone; files that need one do not start then."""
import io
import zipfile

from helper import begin, clear, done, mock_printer, new_spool, ok, refused, tray, unit

begin(archive=True)
from filament_tool import archive, bambu, db, live, planned_check, queueload  # noqa: E402
from filament_tool.api import printfiles, queue, signin  # noqa: E402

signin.adv_why = lambda: ""
MODEL = ["H2C"]
bambu.get, bambu.model_name = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}, lambda s: MODEL[0]
C = {"red": "FF0000", "blue": "0000FF", "green": "00C000", "white": "FFFFFF", "black": "000000"}
with db.session(write=True) as c:
    line = c.execute("SELECT id FROM lines WHERE name = 'PLA Basic'").fetchone()[0]
    P = {k: c.execute("INSERT INTO products (line_id, color_name, hex, kind) VALUES (?, ?, ?, 'single')", (line, "T-" + k, "#" + v)).lastrowid for k, v in C.items()}
ON, OFF = "22101004", "02101004"       # aux of an H2C with and without a Filament Track Switch
RIGHT, LEFT, BOTH = "1003", "1103", "11002E03"      # info of an AMS
SWITCH = {"in": [-1, -1], "out": [14, 14], "info": 0, "stat": 0}


def file(sides, dynamic=False):
    """sides: the nozzle of each of the five colors, 1 left, 2 right."""
    b, noz = io.BytesIO(), "".join(f'<nozzle id="{i}" extruder_id="{i + 1}" nozzle_diameter="0.4" volume_type="Standard"/>' for i in sorted({s - 1 for s in sides}))
    fils = "".join(f'<filament id="{i + 1}" type="PLA" color="#{x}" used_g="20" group_id="{s - 1}" nozzle_diameter="0.40" volume_type="Standard"/>' for i, (x, s) in enumerate(zip(C.values(), sides)))
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Metadata/slice_info.config", '<config><plate><metadata key="index" value="1"/><metadata key="prediction" value="3600"/><metadata key="weight" value="100"/>'
                   f'<metadata key="enable_filament_dynamic_map" value="{str(dynamic).lower()}"/>{noz}{fils}</plate></config>')
    return archive.keep(b.getvalue(), f"{sides}{dynamic}.gcode.3mf")


def there(*units, inside=(), ext=(None, None), aux=None, switch=False):
    """A printer with these AMS (info of each), colors in their slots and at its holders."""
    clear()
    us = [{**unit(*[tray(j, color=C[x] + "FF") if x else {"id": str(j)} for j, x in enumerate([*inside, *[None] * 16][n * 4:n * 4 + 4])], uid=n)["ams"][0], "info": i} for n, i in enumerate(units)]
    t = mock_printer("t1", {"print": {"gcode_state": "IDLE", "fun2": "20", **({"aux": aux} if aux else {}),
                                      "ams": {"ams": us, "tray_exist_bits": f"{sum(1 << i for i, x in enumerate(inside) if x):x}", "ams_exist_bits": "3", "tray_now": "255"},
                                      "vir_slot": [tray(g, color=C[x] + "FF") if x else {"id": str(g)} for g, x in zip((254, 255) if len(ext) == 2 else (255,), ext)],
                                      "device": {"nozzle": {"info": [{"id": n, "diameter": 0.4, "type": "HS01"} for n in range(len(ext))]}, **({"fila_switch": SWITCH} if switch else {})}}})
    t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True, status="connected")
    live.printers.clear()
    live.printers["t1"] = t
    return t


entry = lambda sha, **k: {"id": 1, "sha": sha, "plate": 1, "copies": 1, "done": 0, "prefer": {}, "start_at": None, "printer": "t1", "meta": archive.meta(sha), **k}
pick = lambda sha, **k: queue.pick_slots(entry(sha, **k), "t1")
FOUR, MIX, NONE = ("red", "blue", "green", "white"), queue.HOLD[5], queue.HOLD[6]


def problem(sha, **k):
    live.printers["t1"].fresh = True
    return (planned_check.problems("t1", [entry(sha, **k)]).get(1) or {}).get("code")


def puts(sha):
    x = queueload.of_printer("t1", [entry(sha)], queueload._spools(), set())
    return [y["gid"] for y in x["put"]] if x else None


five = file((1,) * 5)
MODEL[0] = "P2S"
there(RIGHT, inside=FOUR, ext=("black",))
ok("one nozzle, the fifth color beside the printer: a person starts it", pick(five) == (None, MIX), pick(five))
ok("a planned one says so before its time", problem(five) == "mix", problem(five))
there(RIGHT, RIGHT, inside=(*FOUR, "black"), ext=("black",))
ok("the color lies in the AMS as well: that one", pick(five) == ({1: 0, 2: 1, 3: 2, 4: 3, 5: 4}, "") and problem(five) is None, pick(five))
there(RIGHT, RIGHT, inside=FOUR, ext=("black",))
sp = new_spool(P["black"])
ok("the queue has one put into the AMS for it", puts(five) == [4], puts(five))

MODEL[0] = "H2C"
split, right = file((2, 2, 2, 2, 1)), file((2,) * 5)
there(RIGHT, inside=FOUR, ext=("black", None), aux=OFF)
ok("two nozzles, one AMS: the fifth color from the holder of the other nozzle", pick(split) == ({1: 0, 2: 1, 3: 2, 4: 3, 5: 254}, "") and problem(split) is None, pick(split))
there(RIGHT, inside=FOUR, ext=(None, "black"), aux=OFF)
ok("all five sliced for the nozzle of the AMS: a person starts it", pick(right) == (None, MIX), pick(right))
ok("at the holder of the wrong nozzle", pick(split)[0] is None and problem(split) == "side", pick(split))
there(RIGHT, inside=FOUR, aux=OFF)
sp = new_spool(P["black"])
ok("the queue hangs it on the holder of that nozzle", puts(split) == [254], puts(split))
r = printfiles.archive_load(split, {"printer": "t1", "plate": 1, "slots": {str(i + 1): i for i in range(4)}})
ok("the window too, without a warning", [(s["gid"], s["mix"]) for s in r["steps"]] == [(254, False)], r)
r = printfiles.archive_load(right, {"printer": "t1", "plate": 1, "slots": {str(i + 1): i for i in range(4)}})
ok("... and with one when that nozzle prints from the AMS", [(s["gid"], s["mix"]) for s in r["steps"]] == [(255, True)], r)

there(RIGHT, LEFT, inside=(*FOUR, "black"), aux=OFF)
ok("two AMS, one for each nozzle", pick(split) == ({1: 0, 2: 1, 3: 2, 4: 3, 5: 4}, ""), pick(split))
ok("... a fifth color for the right one lies at the left one", pick(right)[0] is None and problem(right) == "side", problem(right))

# more colors than slots: said in the window, and in the queue also before its turn
def many(sha, **k):
    x = queue.too_many(entry(sha, **k), "t1", archive.meta(sha)["plates"][0]["filaments"])
    return x and (x["colors"], x["slots"], x["side"])


there(RIGHT, aux=OFF)
three = file((2, 2, 2, 1, 1))
ok("five for the nozzle of the AMS", many(right) == (5, 4, 2), many(right))
ok("four there and one for the holder of the other one: enough", many(split) is None, many(split))
ok("two for the nozzle without an AMS", many(three) == (2, 0, 1), many(three))
ok("printed with the same replacement they share a slot", many(right, prefer={"1": P["red"], "2": P["red"]}) is None and many(right, prefer={"1": P["red"], "2": P["blue"]}) == (5, 4, 2))
ok("the window has it per plate", [p["many"] for p in printfiles.archive_plan(right)["printers"]] == [{1: {"colors": 5, "slots": 4, "side": 2}}] and printfiles.archive_plan(split)["printers"][0]["many"] == {})
there(RIGHT, LEFT, aux=OFF)
ok("an AMS at each nozzle", many(right) == (5, 4, 2) and many(three) is None)
there(BOTH, aux=ON, switch=True)
ok("with the switch all slots count for both", many(split) == (5, 4, None), many(split))
there(BOTH, BOTH, aux=ON, switch=True)
ok("... two AMS are enough", many(split) is None and many(right) is None)
MODEL[0] = "P2S"
there(RIGHT, ext=(None,))
ok("one nozzle", many(five) == (5, 4, None), many(five))
there(ext=(None,))
ok("without an AMS it has words of its own", many(five) is None, many(five))
there(RIGHT, ext=(None,))
q = queue.queue_add({"sha": five, "plate": 1, "printer": "t1"})["entries"]
ok("the queue says it", [e["many"] for e in q] == [{"colors": 5, "slots": 4, "side": None}], q)
MODEL[0] = "H2C"

# the Filament Track Switch
there(BOTH, BOTH, inside=(*FOUR, "black"), ext=("black", "black"), aux=ON, switch=True)
ok("the color lies at both holders and in the AMS: that one", pick(file((2,) * 5)) == ({1: 0, 2: 1, 3: 2, 4: 3, 5: 4}, ""), pick(file((2,) * 5)))
t = there(BOTH, BOTH, inside=(*FOUR, "black"), aux=ON, switch=True)
dyn = file((2, 2, 2, 2, 1), dynamic=True)
ok("connected: every slot feeds both nozzles", bambu.slot_sides(t.raw) == {} and bambu.track_switch(t.raw["print"]) and all(pick(s)[0] for s in (split, right, dyn)))
fils = lambda sha: [f.get("side") for f in printfiles.archive_plan(sha)["plates"][0]["filaments"]]
ok("the window knows the nozzle to load a filament into", fils(split) == [2, 2, 2, 2, 1] and fils(dyn) == [None] * 5, fils(split))
t = there(RIGHT, LEFT, inside=(*FOUR, "black"), aux=OFF, switch=True)
ok("taken off, the printer names it still: each AMS and holder has its nozzle again", bambu.track_switch(t.raw["print"]) is None and bambu.slot_sides(t.raw) == {0: 2, 1: 1, 254: 1, 255: 2}, bambu.slot_sides(t.raw))
ok("a file that needs it does not start", pick(dyn) == (None, NONE) and problem(dyn) == "switch", pick(dyn))
ok("... in the window either", printfiles.archive_plan(dyn)["printers"][0]["why"] == NONE and printfiles.archive_plan(split)["printers"][0]["why"] == "")
printfiles.control.ctl_printer = lambda payload: t
sent = []
printfiles.printerfiles.upload_print_file = lambda *a, **k: sent.append(a) or "/x.gcode.3mf"
ok("... nor when it is sent", refused(printfiles.send_print, dyn, {"printer": "t1", "plate": 1, "slots": {str(i + 1): i for i in range(5)}}) and not sent)
there(RIGHT, LEFT, aux=OFF, switch=True)
for x in C:
    new_spool(P[x])
ok("... and no spool is fetched for it", puts(dyn) is None and puts(split) == [0, 1, 2, 3, 4], (puts(dyn), puts(split)))
there(RIGHT, LEFT, inside=(*FOUR, "black"))
ok("a printer that does not say: as before", pick(dyn)[0] is not None, pick(dyn))
done()
