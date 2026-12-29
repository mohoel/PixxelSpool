"""Which spool goes into which slot before a print (loadplan.py and /api/archive/{sha}/load): empty slots first, nothing is taken out
that the print needs, the nozzle and the kind of AMS count, and of several spools alike the right one."""
import itertools
import io
import random
import zipfile

from helper import begin, done, mock_printer, new_spool, ok, put_in, refused, spool, tray, unit
from filament_tool import archive, bambu, db, live, loadplan
from filament_tool.api import printfiles, signin

begin(archive=True)
signin.adv_why = lambda: ""
name = bambu.model_name
bambu.get, bambu.model_name = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}, lambda s: "H2D"

# ------------------------------------------------------------ the calculation alone
no = lambda *words: lambda sp: [{"code": "ams", "level": "no"}] if sp["line"] in words else []


def slot(gid, sp=None, **k):
    return {"gid": gid, "side": None, "kind": "ams", "ext": False, "empty": sp is None, "spool": sp, "against": no(), **k}


def sp(i, hexc="#FFFFFF", line="PLA Basic", product=None, **k):
    return {"id": i, "product_id": product or i, "line": line, "hex": hexc, "weight_g": 1000, "remain_pct": None, "opened_at": None, **k}


def fil(i, color="#FFFFFF", typ="PLA", grams=50, **k):
    return {"id": i, "type": typ, "color": color, "grams": grams, **k}


def go(need, used, trays, spools):
    r = loadplan.plan(need, used, trays, spools)
    return {s["id"]: (s["spool"]["id"], s["gid"], (s["out"] or {}).get("id")) for s in r["steps"]}, [(m["id"], m["why"]) for m in r["missing"]]


red, blue, white = sp(1, "#FF0000"), sp(2, "#0000FF"), sp(3)
got = go([fil(1, "#FF0000")], {0}, [slot(0, sp(9)), slot(1, sp(8)), slot(2), slot(3)], [red, blue])
ok("the first empty slot, nothing is taken out", got == ({1: (1, 2, None)}, []), got)
got = go([fil(1, "#FF0000")], {0}, [slot(0, sp(9)), slot(1, sp(8))], [red])
ok("full: the one the print does not need goes", got == ({1: (1, 1, 8)}, []), got)
got = go([fil(1, "#FF0000")], {0}, [slot(0, sp(9)), slot(1, red), slot(2)], [red])
ok("it lies there already, the printer only does not name it yet: it stays", got == ({1: (1, 1, None)}, []), got)
got = go([fil(1, "#FF0000", side=2)], {0}, [slot(1, red, side=1), slot(4, side=2)], [red])
ok("it lies at the other nozzle: it goes over", got == ({1: (1, 4, None)}, []), got)
got = go([fil(1, "#FF0000")], {0, 1}, [slot(0, sp(9)), slot(1, sp(8))], [red])
ok("all are needed: no slot", got == ({}, [(1, "slot")]), got)
got = go([fil(1, "#FF0000")], {0}, [slot(0, sp(9, product=70)), slot(1, sp(8, product=70)), slot(2, sp(7, product=71))], [red])
ok("the print goes on in the second spool of a color: it stays", got[0][1][1:] == (2, 7), got)
got = go([fil(1, "#FF0000", side=2)], set(), [slot(0, side=1), slot(4, sp(8), side=2)], [red])
ok("the nozzle it was sliced for counts more than an empty slot", got == ({1: (1, 4, 8)}, []), got)
got = go([fil(1, "#FF0000", side=2)], set(), [slot(0, side=1)], [red])
ok("no AMS at that nozzle", got == ({}, [(1, "slot")]), got)
tpu = sp(5, "#000000", "TPU 95A HF")
got = go([fil(1, "#000000", "TPU")], set(), [slot(0, against=no("TPU 95A HF")), slot(254, ext=True)], [tpu])
ok("not for an AMS: the external holder", got == ({1: (5, 254, None)}, []), got)
got = go([fil(1, "#FF0000")], set(), [slot(254, ext=True), slot(0, sp(8))], [red])
ok("the external holder before a spool is taken out", got == ({1: (1, 254, None)}, []), got)
both = [fil(1, "#FF0000"), fil(2, "#0000FF")]
got = go(both, set(), [slot(254, ext=True), slot(0), slot(1, sp(8))], [red, blue])
ok("two filaments at one nozzle: both from the AMS, not one of them from the holder", got == ({1: (1, 0, None), 2: (2, 1, 8)}, []), got)
got = go(both, set(), [slot(254, ext=True), slot(0)], [red, blue])
ok("only when nothing else is left", {x[1] for x in got[0].values()} == {0, 254}, got)
r = loadplan.plan(both, set(), [slot(254, ext=True), slot(0)], [red, blue])
ok("then it is said", all(s["mix"] for s in r["steps"]) and not loadplan.plan(both[:1], set(), [slot(254, ext=True)], [red])["steps"][0]["mix"], r)
got = go([fil(1, "#FF0000", side=1), fil(2, "#0000FF", side=2)], set(), [slot(254, ext=True, side=1), slot(0, sp(8), side=1), slot(4, side=2), slot(255, ext=True, side=2)], [red, blue])
ok("two nozzles: one may print from the holder, the other from the AMS", got == ({1: (1, 254, None), 2: (2, 4, None)}, []), got)
got = go([fil(2, "#0000FF")], {0}, [slot(0, red), slot(254, ext=True), slot(1, sp(8))], [red, blue])
ok("also with one that has its slot already", got == ({2: (2, 1, 8)}, []), got)
got = go([fil(1, "#FF0000"), fil(2, "#0000FF", "TPU")], set(), [slot(0), slot(1, against=no("TPU 95A"))], [red, sp(6, "#0000FF", "TPU 95A")])
ok("one gives way to the other", got == ({1: (1, 1, None), 2: (6, 0, None)}, []), got)
got = go([fil(1, "#FF0000"), fil(2, "#0000FF")], set(), [slot(0)], [red, blue])
ok("one slot for two: one of them goes in", len(got[0]) == 1 and got[1] == [({1: 2, 2: 1}[next(iter(got[0]))], "slot")], got)
ok("no spool of it", go([fil(1, "#00FF00")], set(), [slot(0)], [red, blue]) == ({}, [(1, "spool")]))
ok("another material is no spool of it", go([fil(1, "#FF0000", "PETG")], set(), [slot(0)], [red]) == ({}, [(1, "spool")]))
got = go([fil(1), fil(2)], set(), [slot(0), slot(1)], [white, sp(4)])
ok("two filaments, two spools", sorted(x[0] for x in got[0].values()) == [3, 4], got)

best = lambda fe, *of: (loadplan.pick_spool(fe, list(of), set()) or {}).get("id")
a, b, c = sp(1, product=7, opened_at="2026-01-01", remain_pct=30), sp(2, product=7), sp(3, product=7, opened_at="2026-01-01", remain_pct=4)
ok("the opened one before a new one, but only with enough on it", best(fil(1, product_id=7, grams=100), a, b, c) == 1)
ok("too much for the opened ones: the new one", best(fil(1, product_id=7, grams=500), a, b, c) == 2)
ok("none has enough: the one with the most", best(fil(1, product_id=7, grams=2000), a, c) == 1)
ok("the least that is still enough", best(fil(1, product_id=7, grams=20), a, b, c) == 3)
ok("the one of the last print", best(fil(1, product_id=7, grams=20, spool_id=1), a, b, c) == 1)
ok("not from another printer when one lies in the storage", best(fil(1, product_id=7, grams=20), {**c, "away": 1}, b) == 2)
ok("a line of another brand", best(fil(1, "#FF0000"), sp(5, "#FF0000", "eSun PLA+")) == 5 and loadplan.line_type("eSun PLA+ Silk") == "PLA Silk")

random.seed(4)
for _ in range(300):
    n, m = random.randint(1, 4), random.randint(4, 6)
    cost = [[random.choice([0, 1, 5, 40, 100, loadplan.NEVER]) for _ in range(m)] for _ in range(n)]
    at = loadplan.assign(cost)
    if len(set(at)) != n or sum(cost[i][j] for i, j in enumerate(at)) != min(sum(cost[i][j] for i, j in enumerate(p)) for p in itertools.permutations(range(m), n)):
        ok("the cheapest of all ways", False, (cost, at))
        break
else:
    ok("the cheapest of all ways", True)


# ------------------------------------------------------------ with a printer and the storage
def file(sides):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        noz = "".join(f'<nozzle id="{i}" extruder_id="{i + 1}" nozzle_diameter="0.4" volume_type="Standard"/>' for i in (0, 1))
        fils = "".join(f'<filament id="{i}" tray_info_idx="GFA00" type="PLA" color="#{c}" used_g="20" group_id="{s - 1}" nozzle_diameter="0.40" volume_type="Standard"/>' for i, c, s in sides)
        z.writestr("Metadata/slice_info.config", '<config><plate><metadata key="index" value="1"/><metadata key="prediction" value="3600"/>'
                   f'<metadata key="weight" value="20"/>{noz}{fils}</plate></config>')
        z.writestr("3D/3dmodel.model", "<model></model>")
    return archive.keep(f.getvalue(), "two.gcode.3mf")


def product(hexc):
    with db.session() as cn:
        return cn.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name = 'PLA Basic' AND p.hex = ? LIMIT 1", (hexc,)).fetchone()[0]


with db.session() as cn:
    A, B = [r["hex"] for r in cn.execute("SELECT DISTINCT p.hex FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name='PLA Basic' AND p.hex IN ('#FFFFFF','#C12E1F','#0A2989','#000000') ORDER BY p.hex")][:2]
one, two = new_spool(product(A)), new_spool(product(B))
sha = file([(1, A[1:], 1), (2, B[1:], 2)])
trays = [{"id": "0", "info": "1101", "tray": [tray(i) if i < 2 else {"id": str(i)} for i in range(4)]}, {"id": "1", "info": "1001", "tray": [tray(i, color="00FF00FF") for i in range(4)]}]
t = mock_printer("h", {"print": {"gcode_state": "IDLE", "ams": {"ams": trays, "tray_exist_bits": "f3", "ams_exist_bits": "3"},
                                 "device": {"nozzle": {"info": [{"id": n, "diameter": 0.4, "type": "HS01"} for n in (0, 1)]}}}})
t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True)
ask = lambda **k: printfiles.archive_load(sha, {"printer": "h", "plate": 1, "slots": {}, **k})
r = ask()
ok("each on its side: into the empty slot, or in place of one", [(s["id"], s["spool"]["id"], s["gid"], s["out"] is None) for s in r["steps"]] == [(1, one, 2, True), (2, two, 4, False)], r)
ok("which nozzle each slot feeds", r["sides"] == {**{str(i): 1 for i in range(4)}, **{str(i): 2 for i in range(4, 8)}}, r["sides"])
ok("where else it may go", r["steps"][0]["may"] == [0, 1, 2, 3] and r["steps"][1]["may"] == [4, 5, 6, 7], r["steps"])
ok("and why not into the others", {r["steps"][0]["no"].get(g) for g in (4, 5, 6, 7)} == {"nozzle"} and not {0, 1, 2, 3} & set(r["steps"][0]["no"]), r["steps"])
ok("nothing about a tag or a price goes out", not {"tray_uid", "price"} & set(r["steps"][0]["spool"]) and r["steps"][0]["spool"]["chip"] is False)
r = ask(slots={"1": 0, "2": ""})
ok("a filament with a slot needs nothing", [s["id"] for s in r["steps"]] == [2], r)
put_in("AMS 1 · Slot 1", two)
r = ask(slots={"1": 1})
ok("it lies at the other nozzle: it moves over", [(s["spool"]["id"], s["spool"]["here"], s["spool"]["ams_slot"], s["gid"]) for s in r["steps"]] == [(two, True, "AMS 1 · Slot 1", 4)], r)
r = ask(slots={"1": 0})
ok("not when this print already uses it there", r["steps"] == [] and r["missing"] == [{"id": 2, "why": "spool"}], r)
other = bambu.MockPrinter("o", lambda *a, **k: None)
other.raw = {"print": {"gcode_state": "RUNNING", "ams": unit()}}
live.printers["o"] = other
with db.session(write=True) as cn:
    cn.execute("UPDATE spools SET ams_slot='AMS 1 · Slot 1', printer_id='o', status='in_use' WHERE id=?", (one,))
ok("a printer that prints keeps its spools", {"id": 1, "why": "spool"} in ask()["missing"], ask())
other.raw["print"]["gcode_state"] = "IDLE"
ok("one that stands still can give it", [s["spool"]["id"] for s in ask()["steps"] if s["id"] == 1] == [one])
ok("nonsense is refused", all(refused(printfiles.archive_load, sha, p) for p in ({}, {"printer": "x", "plate": 1}, {"printer": "h", "plate": 9}, {"printer": "h", "plate": 1, "slots": {"1": "a"}}, {"printer": [], "plate": 1}, {"printer": "h", "plate": 1, "want": 3})))
ok("the storage is as it was", spool(one)["ams_slot"] == "AMS 1 · Slot 1" and spool(two)["ams_slot"] == "AMS 1 · Slot 1")
# ---- the same rule for the queue and for the start of a print: the color, then the line
sp = [{"id": 1, "product_id": 11, "line": "PLA Basic", "hex": "#F7E6DE", "material_id": "GFA00", "kind": "single"},
      {"id": 2, "product_id": 12, "line": "PLA Matte", "hex": "#FFFFFF", "material_id": "GFA01", "kind": "single"},
      {"id": 3, "product_id": 13, "line": "PLA Silk+", "hex": "#FDFDFD", "material_id": "GFA06", "kind": "single"}]
fe = {"id": 1, "type": "PLA", "color": "#FDFDFD", "fid": "GFA00", "grams": 10}
ok("the more similar color before the line of the file", loadplan.pick_spool(fe, sp, set())["id"] == 2)
ok("the filament of the file before both", loadplan.pick_spool({**fe, "product_id": 11}, sp, set())["id"] == 1)
ok("silk only when nothing else is close", loadplan.pick_spool(fe, sp[2:], set())["id"] == 3)
ok("the same color twice: the line of the file", loadplan.pick_spool(fe, [{**sp[1], "id": 9}, {**sp[1], "id": 10, "material_id": "GFA00", "line": "PLA Basic"}], set())["id"] == 10)
done()
