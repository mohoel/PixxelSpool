"""How long the filament is, next to its weight: from the density of each material, for the stock, the time and printer chosen, and for
Home Assistant. Everything printed before counts as well."""
import json
from datetime import datetime, timedelta

from helper import Client, begin, done, new_spool, ok

begin(setup_done=True)
from filament_tool import db, lengths, main, stats

near = lambda a, b, by=.6: abs(a - b) <= by
ok("a kilo of PLA Basic: about 330 m", near(1000 * lengths.per_gram("PLA Basic"), 330), 1000 * lengths.per_gram("PLA Basic"))
with db.session() as c:
    names = [r[0] for r in c.execute("SELECT name FROM lines WHERE brand IS NULL")]
ok("every line of the catalog has its own density", not set(names) - set(lengths.LINES), set(names) - set(lengths.LINES))
ok("all of them are plausible", all(.9 < x < 1.5 for x in [*lengths.LINES.values(), *lengths.MATERIALS.values()]))
ok("another brand: by its material", lengths.per_gram("Sunlu PETG", "Sunlu") == lengths.per_gram("PETG") and lengths.per_gram("PLA Matte", "Elegoo") == lengths.per_gram("PLA", "x"))
ok("nylon, whatever its number", lengths.per_gram("eSun PA12", "eSun") == lengths.per_gram("PA", "x") != lengths.per_gram("PAHT-CF", "x"))
ok("the thick one is shorter", lengths.per_gram("TPU 75A (2.85mm)") < .5 * lengths.per_gram("TPU 85A"))
ok("nothing known: as PLA", lengths.per_gram(None) == lengths.per_gram("") == lengths.per_gram("Something") == lengths.per_gram("PLA", "x"))

with db.session() as c:
    of = lambda line: c.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = ? LIMIT 1", (line,)).fetchone()[0]
    pla, petg = of("PLA Basic"), of("PETG HF")
a, b = new_spool(pla), new_spool(petg, remain_pct=50)
day = lambda n: (datetime.now() - timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")


def add(ts, printer, grams, detail):
    with db.session(write=True) as c:
        c.execute("INSERT INTO prints (ts, task, state, printer, grams, detail) VALUES (?, ?, 'finish', ?, ?, ?)", (ts, f"{ts}{printer}{grams}", printer, grams, detail))


P, Q = 1000 * lengths.per_gram("PLA Basic"), 1000 * lengths.per_gram("PETG HF")
add(day(1), "H2C", 1500, json.dumps([{"spool_id": a, "grams": 1000}, {"spool_id": b, "grams": 500}]))
add(day(2), "A1", 1000, json.dumps([{"spool_id": 999, "product_id": petg, "grams": 1000}]))        # that spool was deleted
add(day(45), "A1", 1000, "[]")          # an amount without a spool
add(day(45), "A1", None, "not json")
add(day(800), "A1", 1000, json.dumps([{"spool_id": a, "grams": 1000}]))
N = 1000 * lengths.per_gram("")
with db.session(write=True) as c:
    year, one, week = stats.overview(c), stats.overview(c, printer="A1"), stats.overview(c, frm=day(7)[:10])
by = lambda d: {x["printer"]: x["m"] for x in d["by_printer"]}
ok("the last 12 months", near(year["prints_total"]["m"], P + Q * 1.5 + N), year["prints_total"])
ok("by printer", near(by(year)["H2C"], P + Q / 2) and near(by(year)["A1"], Q + N), by(year))
ok("one printer", near(one["prints_total"]["m"], Q + N), one["prints_total"])
ok("a range", near(week["prints_total"]["m"], P + Q * 1.5), week["prints_total"])
ok("the months add up", near(sum(m["m"] for m in year["months"]), year["prints_total"]["m"]), [m["m"] for m in year["months"]])
ok("the last 30 days, of all printers", near(one["this_month"]["m"], P + Q * 1.5), one["this_month"])
ok("in stock", near(year["stock"]["m"], P + Q / 2) and near(sum(m["m"] for m in year["stock"]["materials"]), year["stock"]["m"]), year["stock"]["m"])
got = Client(main.app).get("/api/ha/state").json()["printed"]
ok("Home Assistant: everything so far", got["grams"] == 4500 and near(got["m"], 2 * P + Q * 1.5 + N), got)
done()
