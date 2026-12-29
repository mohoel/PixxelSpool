"""Medals for what was printed: each one just before its goal and exactly at it, the calendar, one message for everything from before,
and what is earned stays."""
import json
import time
from datetime import date, datetime, timedelta

from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool import db, lengths, main, milestones, notices, settings

T0 = datetime(2026, 11, 19, 12, 0)      # a Thursday
c = Client(main.app)
n = [0]


def add(ts, name="part", state="finish", grams=20.0, detail=None, **more):
    n[0] += 1
    row = {"ts": ts if isinstance(ts, str) else ts.strftime("%Y-%m-%d %H:%M:%S"), "task": f"t{n[0]}", "name": name, "state": state, "grams": grams,
           "detail": json.dumps(detail or []), "printer": "H2C", **more}
    with db.session(write=True) as conn:
        conn.execute(f"INSERT INTO prints ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))


def clear():
    with db.session(write=True) as conn:
        for t in ("prints", "milestones", "notices", "dryings", "spools"):
            conn.execute(f"DELETE FROM {t}")
    milestones.anew()


def count(today=T0 + timedelta(days=30)):
    with db.session() as conn:
        return milestones.count(conn, today)


def has(mid, today=T0 + timedelta(days=30)):
    return (count(today).get(mid) or {"at": None})["at"]


def product(line, want):
    """A color of this line whose family is the wanted one."""
    with db.session() as conn:
        fam = milestones._colors(conn)
    return next(p for p, x in fam.items() if x["fam"] == want and x["line"].startswith(line))


# --- nothing yet
got = count()
ok("without a print nothing is earned", not [m for m, x in got.items() if x["at"] is not None], got)
v = c.get("/api/milestones").json()
ok("33 to see, 16 kept secret (15 where the clocks are never changed)", (v["got"], v["total"], v["hidden"]) == (0, 33, 15 + milestones._changes_clocks(date.today().year)), (v["got"], v["total"], v["hidden"]))
ok("a secret one is not named", not {x["id"] for x in v["items"]} & set(milestones.SECRET))
ok("every medal has its English name", set(milestones.WAY) | set(milestones.GOALS) | set(milestones.SECRET) <= set(milestones.NAMES))

# --- distances
per = lengths.per_gram("")
add(T0, grams=329 / per)
ok("329 m are not the Eiffel Tower", has("eiffel") is None)
add(T0 + timedelta(hours=1), grams=1.5 / per)
ok("330 m are, at the print that got there", has("eiffel") == "2026-11-19 13:00:00", has("eiffel"))
ok("how far the next one is", 330 <= count()["km"]["n"] <= 331 and count()["km"]["goal"] == 1000, count()["km"])
add(T0 + timedelta(hours=2), grams=2820 / per)
ok("one print can earn several", has("km") == has("zug") == has("pi") == "2026-11-19 14:00:00", (has("km"), has("zug"), has("pi")))

# --- a hundred, fifty in a row, ten on a day, seven days
clear()
for i in range(49):
    add(T0 + timedelta(minutes=i), name=f"a{i}")
ok("49 in a row", has("row") is None and has("belt") == "2026-11-19 12:09:00", (has("row"), has("belt")))
add(T0 + timedelta(minutes=50), name="stopped", state="failed", reason="fine", reached=20)
ok("stopped for no fault is no misprint", has("spag") is None)
add(T0 + timedelta(minutes=51), name="b")
ok("and does not end the row", has("row") == "2026-11-19 12:51:00", has("row"))
add(T0 + timedelta(minutes=52), name="c", state="failed", reached=40)
ok("cancelled, no reason said: no spaghetti", has("spag") is None)
with db.session(write=True) as conn:
    conn.execute("UPDATE prints SET reason = 'loose' WHERE name = 'c'")
ok("the first misprint", has("spag") == "2026-11-19 12:52:00")
add(T0 + timedelta(minutes=53), name="c")
ok("the next try worked", has("come") == "2026-11-19 12:53:00")
for i in range(48):
    add(T0 + timedelta(minutes=60 + i), name=f"d{i}")
ok("99 good ones", has("p100") is None and count()["p100"]["n"] == 99, count()["p100"])
add(T0 + timedelta(minutes=120), name="e", reason="ugly")
ok("one that came out badly does not count", has("p100") is None)
add(T0 + timedelta(minutes=121), name="f")
ok("the hundredth", has("p100") == "2026-11-19 14:01:00", has("p100"))
clear()
for i in (0, 1, 2, 3, 4, 5, 7, 8):
    add(T0 + timedelta(days=i))
ok("six days and a gap", has("week") is None and count()["week"]["n"] == 6, count()["week"])
add(T0 + timedelta(days=6))
ok("the gap is filled", has("week") == "2026-11-25 12:00:00", has("week"))
ok("five times the same", has("fav") == "2026-11-23 12:00:00", has("fav"))

# --- one print
for what, mid, below, at in (("weight", "heavy", {"grams": 500}, {"grams": 501}), ("weight", "light", {"grams": 1}, {"grams": .6}), ("hours", "h12", {"minutes": 719}, {"minutes": 720}),
                             ("minutes", "h42", {"minutes": 41.4}, {"minutes": 42.2}), ("digits", "schnaps", {"grams": 22.3}, {"grams": 22.21}), ("digits", "schnaps", {"grams": 112}, {"grams": 111.2}),
                             ("two digits", "schnaps", {"grams": 2.2}, {"grams": 333}), ("far", "drama", {"state": "failed", "reached": 94}, {"state": "failed", "reached": 97}),
                             ("start", "fehl", {"state": "failed", "reached": 1}, {"state": "failed", "reached": 0}), ("name", "boat", {"name": "boat"}, {"name": "3DBenchy v2"}),
                             ("night", "ghost", {"ts": "2026-11-20 01:00:00"}, {"ts": "2026-11-20 00:59:00"}), ("Friday", "fri13", {"ts": "2026-11-12 12:00:00"}, {"ts": "2026-11-13 12:00:00"}),
                             ("new year", "silv", {"ts": "2027-01-01 01:00:00", "minutes": 59}, {"ts": "2027-01-01 01:00:00", "minutes": 61})):
    clear()
    add(**{"ts": T0, **below})
    ok(f"{mid}, {what}: not yet", has(mid) is None, below)
    add(**{"ts": T0 + timedelta(minutes=1), **at})
    ok(f"{mid}, {what}: earned", has(mid), at)
clear()
add(T0, state="failed", reached=97, reason="fine")
ok("cancelled on purpose is no drama", has("drama") is None)

# --- the calendar
ok("Easter", [milestones.easter(y).isoformat() for y in (2024, 2025, 2026, 2027, 2038)] == ["2024-03-31", "2025-04-20", "2026-04-05", "2027-03-28", "2038-04-25"])
utc = lambda *a: (datetime(*a) - datetime(1970, 1, 1)).total_seconds()
for y, m, d, H, M in ((2026, 11, 24, 14, 53), (2026, 12, 24, 1, 28), (2025, 1, 13, 22, 27), (2024, 4, 23, 23, 49)):
    off = milestones.full_moon(utc(y, m, d, 0, 0)) - utc(y, m, d, H, M)
    ok(f"full moon {y}-{m}-{d}", abs(off) < 900, off)
for kind, before, first, last, after in (("xmas", "2026-12-23", "2026-12-24", "2026-12-26", "2026-12-27"), ("new", "2026-12-31", "2027-01-01", "2027-01-07", "2027-01-08"),
                                         ("ost", "2027-03-25", "2027-03-26", "2027-03-29", "2027-03-30"), ("hall", "2027-10-30", "2027-10-31", "2027-10-31", "2027-11-01"),
                                         ("day3", "2026-12-02", "2026-12-03", "2026-12-03", "2026-12-04")):
    for day, want in ((before, False), (first, True), (last, True), (after, False)):
        clear()
        add(day + " 23:59:59" if day in (before, last) else day + " 00:00:00")
        ok(f"{kind} on {day}", any(m.startswith(kind + "-") for m, x in count().items() if x["at"]) == want)

# --- the hour that is changed (only where there is one)
zone = getattr(time, "tzset", None)
if zone:
    import os
    os.environ["TZ"] = "Europe/Berlin"
    time.tzset()
    for ts, mins, want in (("2027-03-28 01:59:00", 60, False), ("2027-03-28 03:30:00", 45, True), ("2027-03-28 12:00:00", 60, False), ("2026-10-25 05:00:00", 300, True)):
        clear()
        add(ts, minutes=mins)
        ok(f"the changed hour: {ts}, {mins} min", bool(has("zeit")) == want)
    # full on 24 November at 15:53: the night after it
    for ts, want in (("2026-11-24 03:00:00", False), ("2026-11-24 22:00:00", True), ("2026-11-25 03:00:00", True), ("2026-11-24 12:00:00", False), ("2026-11-25 22:00:00", False), ("2026-12-23 23:00:00", True)):
        clear()
        add(ts)
        ok(f"the night of the full moon: {ts}", bool(has("moon")) == want, has("moon"))

    clear()
    hidden = lambda: c.get("/api/milestones").json()["hidden"]
    ok("Berlin: 16 to find", hidden() == 16)
    os.environ["TZ"] = "Asia/Tokyo"
    time.tzset()
    ok("Tokyo: one less, the clocks never change there", hidden() == 15, hidden())
    os.environ["TZ"] = "Europe/Berlin"
    time.tzset()

# --- colors
fam = {f: product("PLA", f) for f in ("red", "orange", "yellow", "green", "blue", "purple", "black", "white")}
part = lambda *fs: [{"slot": f"A{i}", "product_id": fam[f], "grams": 5} for i, f in enumerate(fs)]
clear()
add(T0, detail=part("yellow", "black", "white"))
add(T0, detail=part("yellow"))
ok("a bee has no white", has("biene") is None)
add(T0, detail=part("black", "yellow"))
ok("only yellow and black", has("biene"))
for f in ("red", "orange", "green", "blue"):
    add(T0, detail=part(f))
ok("purple is still missing", has("rain") is None and count()["rain"]["v"]["missing"] == ["purple"], count()["rain"])
add(T0, detail=part("purple"))
ok("all of the rainbow", has("rain"))
ok("three colors", has("four") is None)
add(T0, detail=part("red", "green", "blue", "white"))
ok("four colors in one print", has("four"))
clear()
add(T0, grams=999, detail=[{"product_id": fam["red"], "grams": 999}])
ok("999 g of a color", has("kg") is None)
add(T0, grams=1, detail=[{"product_id": fam["red"], "grams": 1}])
ok("the kilo, with its color", count()["kg"]["v"].get("fam") == "red" and has("kg"), count()["kg"])

# --- two printers
clear()
add("2026-11-19 12:00:10")
add("2026-11-19 12:00:50")
ok("one printer twice", has("double") is None and has("twin") is None)
add("2026-11-19 12:01:01", printer="A1")
ok("two printers on a day", has("double") and has("twin") is None)
add("2026-11-19 12:01:59")
ok("in the same minute", count()["twin"]["v"] == {"time": "12:01"}, count()["twin"])
clear()
has_names, milestones.bambu.printers = milestones.bambu.printers, lambda: [{"id": "p1", "name": "Workshop"}]
add("2026-11-19 12:00:10", printer="P1S")
add("2026-11-19 18:00:00", printer="Workshop")
ok("one printer that got another name in between", has("double") is None, has("double"))
add("2026-11-19 19:00:00", printer="P1S")
ok("both went on: they are two", has("double") == "2026-11-19 18:00:00", has("double"))
milestones.bambu.printers = has_names

# --- spools
clear()
a = new_spool(fam["red"])
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET created_at = '2026-01-01 10:00:00'")
add("2026-06-20 10:00:00", detail=[{"spool_id": a, "grams": 5}])
ok("170 days asleep", has("dorn") is None, has("dorn"))
add("2026-12-20 10:00:00", detail=[{"spool_id": a, "grams": 5}])
ok("half a year", count()["dorn"]["v"] == {"days": 183}, count()["dorn"])
clear()
a = new_spool(fam["red"])
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET created_at = '2026-01-01 10:00:00' WHERE id = ?", (a,))
add("2026-12-19 10:00:00", state="failed", detail=[{"spool_id": a, "grams": 5}])
add("2026-12-20 10:00:00", detail=[{"spool_id": a, "grams": 5}])
ok("a failed print woke it the day before", has("dorn") is None, count().get("dorn"))
ids = [new_spool(fam["red"]) for _ in range(10)]
with db.session(write=True) as conn:
    conn.executemany("UPDATE spools SET created_at = '2026-01-10 10:00:00' WHERE id = ?", [(i,) for i in ids])
ok("filling the storage at the start is no hoarding", has("hamster") is None)
with db.session(write=True) as conn:
    conn.executemany("UPDATE spools SET created_at = '2026-03-10 10:00:00' WHERE id = ?", [(i,) for i in ids])
    conn.execute("UPDATE spools SET import_ref = 'spoolman:1' WHERE id = ?", (ids[0],))
ok("nor is an import", has("hamster") is None)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET import_ref = NULL")
ok("ten new ones on a day", has("hamster"))
with db.session(write=True) as conn:
    conn.executemany("UPDATE spools SET status = 'empty' WHERE id = ?", [(i,) for i in ids[1:]])
ok("nine used up", has("leer") is None and count()["leer"]["n"] == 9)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET status = 'empty' WHERE id = ?", (ids[0],))
ok("ten used up", has("leer"))
clear()
now = datetime.now()
b = new_spool(fam["red"], remain_pct=.3)
add(now - timedelta(minutes=5), detail=[{"spool_id": b, "grams": 5}])
ok("3 g left", count(now)["punkt"]["v"] == {"g": 3}, count(now).get("punkt"))
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET remain_pct = 1")
ok("10 g left", has("punkt", now) is None)

# --- a nozzle long past its life
from filament_tool import spareparts
clear()
p = spareparts.save_part({"name": "Nozzle 0.4 stainless", "qty": 1, "life": 500})
spareparts.mount_part(p["id"], "H2C", "2026-01-01")
add(T0, minutes=749 * 60)
ok("not quite", has("opa") is None)
add(T0, minutes=60)
ok("half as long again", count()["opa"]["v"] == {"hours": 750, "life": 500}, count().get("opa"))

# --- one year
clear()
add("2026-01-01 12:00:00")
ok("364 days", has("year", datetime(2026, 12, 31, 23)) is None and has("year", datetime(2027, 1, 1, 12)) == "2027-01-01 12:00:00")

# --- the bell: everything from before in one message, then one for each
clear()
settings.save({"parts": []})
add(datetime.now() - timedelta(days=40), grams=400 / per, name="3DBenchy")
ok("something new", milestones.look() is True)
bell = [x for x in notices.listing()["items"] if x["kind"] == "medal"]
ok("one message for all of it", len(bell) == 1 and bell[0]["key"] == "medals" and bell[0]["args"][0] >= 2 and bell[0]["link"] == "view:medals", bell)
ok("not twice", milestones.look() is False and len([x for x in notices.listing()["items"] if x["kind"] == "medal"]) == 1)
c.get("/api/milestones")
add(datetime.now() - timedelta(days=39), state="failed", reached=30, reason="spaghetti", name="x")
c.get("/api/milestones")            # the page looked first
ok("a new one is told although the page saw it before", milestones.look() is True)
bell = [x for x in notices.listing()["items"] if x["kind"] == "medal"]
ok("by its name", bell[0]["title"] == "New medal: {0}" and bell[0]["args"] == ["First spaghetti"], bell[0])
with db.session(write=True) as conn:
    conn.execute("DELETE FROM prints")
v = c.get("/api/milestones").json()
have = {x["id"] for x in v["items"] if x["got"]}
ok("it stays when the print is deleted", {"eiffel", "boat", "spag"} <= have, have)
ok("and is not told again", milestones.look() is False)
clear()
ok("a new storage hears nothing", milestones.look() is False and not notices.listing()["items"])
add(date.today().isoformat() + " 00:00:01", state="failed", reached=50, reason="clog")
ok("its first medal by name", milestones.look() and notices.listing()["items"][0]["key"] == "medal:spag", notices.listing()["items"][:1])

# --- the ones of every year
clear()
add("2024-12-25 12:00:00")
v = c.get("/api/milestones").json()
x = [i for i in v["items"] if i["id"].startswith("xmas-")]
ok("the one of 2024 and the next one", [i["got"] for i in x] == [True, False] and x[0]["year"] == 2024 and x[1]["days"][1] >= date.today().isoformat(), x)
milestones.look()
ok("told with its year", milestones.title("xmas-2026") == ("Christmas print {0}", ["2026"]))

clear()
add(date.today().isoformat() + " 00:00:01")
with db.session(write=True) as conn:
    conn.executemany("INSERT INTO milestones (id, at) VALUES (?, ?)", [(f"{k}-{date.today().year}", "2026-01-01 00:00:00") for k in milestones.YEARLY])
v = c.get("/api/milestones").json()
ok("earned this year: the next one waits for the new year", v["total"] == 33, v["total"])

# --- broken rows
clear()
add("nonsense", detail=None)
add(T0, name=None, grams=None, printer=None)
with db.session(write=True) as conn:
    conn.execute("UPDATE prints SET detail = 'not json' WHERE name IS NULL")
ok("broken rows do no harm", count()["p100"]["n"] == 1, count()["p100"])

# --- many prints
clear()
with db.session(write=True) as conn:
    conn.executemany("INSERT INTO prints (ts, task, name, state, grams, detail, minutes, printer) VALUES (?, ?, ?, 'finish', 20, ?, 60, 'H2C')",
                     [((T0 - timedelta(minutes=70 * i)).strftime("%Y-%m-%d %H:%M:%S"), f"m{i}", f"n{i}", json.dumps(part("red", "blue"))) for i in range(10000)])
t = time.perf_counter()
ok("10,000 prints", count()["p100"]["n"] == 10000)
took = time.perf_counter() - t
ok("in reasonable time", took < 3, took)
print(f"10,000 prints: {took:.2f} s")
done()
