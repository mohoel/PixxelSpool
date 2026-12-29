"""Milestones: medals for what was printed, on a page of their own (static/js/medals.js draws them).

Everything follows from the recorded prints, spools and dryings, so the prints from before count as well. A medal once earned stays,
also when its print is deleted or corrected later (table milestones). The secret ones are only named once they are there.
"""
from __future__ import annotations

import json
import logging
import math
import sqlite3
import threading
import zlib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from . import bambu, clock_back, db, lengths, misprints, notices, spareparts

log = logging.getLogger(__name__)

# distances in metres; the English name of each medal (translated in the browser and for the phone)
WAY = {"eiffel": 330, "km": 1000, "zug": 2962, "everest": 8849, "kanal": 33000, "mar": 42195, "all": 100000, "iss": 400000}
NAMES = {"eiffel": "Eiffel Tower", "km": "First kilometer", "zug": "Zugspitze", "everest": "Mount Everest", "kanal": "English Channel", "mar": "Marathon",
         "all": "Into space", "iss": "Space station", "p100": "A hundred prints", "row": "Fifty in a row", "week": "Seven days", "h12": "Long haul",
         "leer": "Down to the last meter", "belt": "Assembly line", "chest": "Treasure chest", "year": "One year in", "kg": "Signature color",
         "heavy": "Heavyweight", "light": "Featherweight", "four": "Four at one stroke", "night": "Night shift", "boat": "Maiden voyage",
         "double": "Double shift", "spag": "First spaghetti", "come": "Comeback", "rain": "Rainbow", "fav": "Favorite piece", "dry": "Dry as a desert",
         "ghost": "Witching hour", "moon": "Full moon", "schnaps": "Lucky number", "pi": "Pi", "fri13": "Friday the 13th", "twin": "Twins",
         "opa": "Methuselah", "drama": "Drama queen", "punkt": "Precision landing", "zeit": "Time travel", "dorn": "Sleeping Beauty", "biene": "Busy bee",
         "hamster": "Hoarder", "h42": "Forty-two", "silv": "Between the years", "fehl": "False start"}
SECRET = ("ghost", "moon", "schnaps", "pi", "fri13", "twin", "opa", "drama", "punkt", "zeit", "dorn", "biene", "hamster", "h42", "silv", "fehl")
YEARLY = {"xmas": "Christmas print {0}", "new": "First print {0}", "ost": "Easter egg {0}", "hall": "Halloween {0}", "day3": "3D Printing Day {0}"}
RAINBOW = ("red", "orange", "yellow", "green", "blue", "purple")
GOALS = {"p100": 100, "row": 50, "week": 7, "h12": 720, "leer": 10, "belt": 10, "chest": 100, "year": 365, "kg": 1000, "heavy": 500,
         "four": 4, "night": 10, "fav": 5, "rain": 6}
SLEEP_DAYS, HOARD, WORN = 180, 10, 1.5       # a spool that slept, new spools on one day, how far over its life a nozzle is
FIRST = "-"             # row of the table: the prints from before were looked at

_lock = threading.Lock()
_seen: dict = {"sig": None, "live": {}, "looked": None}       # counted for which state of the database, and which one look() saw


# ---------------------------------------------------------------- the calendar
def easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return date(y, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


def span(kind: str, y: int) -> tuple:
    """First and last day of a medal that comes every year."""
    e = easter(y)
    return {"xmas": (date(y, 12, 24), date(y, 12, 26)), "new": (date(y, 1, 1), date(y, 1, 7)), "ost": (e - timedelta(days=2), e + timedelta(days=1)),
            "hall": (date(y, 10, 31),) * 2, "day3": (date(y, 12, 3),) * 2}[kind]


def full_moon(near: float) -> float:
    """The full moon closest to this moment (both in seconds since 1970), to some minutes (Meeus, Astronomical Algorithms, chapter 49)."""
    def at(k: float) -> float:
        t = k / 1236.85
        sun, moon, f = (math.radians(x) for x in (2.5534 + 29.1053567 * k, 201.5643 + 385.81693528 * k + .0107582 * t * t, 160.7108 + 390.67050284 * k - .0016118 * t * t))
        e, s = 1 - .002516 * t, math.sin
        jde = (2451550.09766 + 29.530588861 * k + .00015437 * t * t - .40614 * s(moon) + .17302 * e * s(sun) + .01614 * s(2 * moon) + .01043 * s(2 * f)
               + .00734 * e * s(moon - sun) - .00515 * e * s(moon + sun) + .00209 * e * e * s(2 * sun) - .00111 * s(moon - 2 * f))
        return (jde - 2440587.5) * 86400 - 70
    k = round((near / 86400 + 2440587.5 - 2451550.09766) / 29.530588861 - .5) + .5
    return min((at(k + d) for d in (-1, 0, 1)), key=lambda x: abs(x - near))


def _moon_night(d: datetime, nights: dict) -> bool:
    """Between 20:00 and 6:00 of the night whose midnight is closest to the full moon."""
    if 6 <= d.hour < 20:
        return False
    night = (d + timedelta(hours=4)).date()
    if night not in nights:
        mid = datetime(night.year, night.month, night.day)
        nights[night] = (datetime.fromtimestamp(full_moon(mid.timestamp())) + timedelta(hours=12)).date() == night
    return nights[night]


def _changes_clocks(y: int) -> bool:
    return len({datetime(y, m, 1, 12).astimezone().utcoffset() for m in range(1, 13)}) > 1


def _when(ts) -> Optional[datetime]:
    try:
        return datetime.strptime(str(ts)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _same_digits(grams: float) -> str:
    """"22.2" or "111", as the weight stands in the app; "" for others and below three digits."""
    s = f"{grams:.1f}" if grams < 100 else str(round(grams))
    n = s.replace(".", "")
    return s if len(n) >= 3 and len(set(n)) == 1 and n[0] != "0" else ""


# ---------------------------------------------------------------- counting
def _minutes(r) -> Optional[float]:
    """How long a print took, as announced; one from before 1.2 has it only in its archived file."""
    if r["minutes"] or not r["archive"]:
        return r["minutes"]
    from . import archive
    try:
        return next((p.get("minutes") for p in (archive.meta(r["archive"]) or {}).get("plates") or [] if p.get("plate") == r["plate"]), None)
    except (OSError, ValueError):
        return None


def _colors(conn: sqlite3.Connection) -> dict:
    """product -> the family of its (first) color, and its name for the page."""
    out = {}
    for p in conn.execute("SELECT p.id, p.hex, p.colors, p.color_name, p.name_de, p.name_en, l.name AS line FROM products p JOIN lines l ON l.id = p.line_id"):
        try:
            c = [x for x in json.loads(p["colors"] or "[]") if isinstance(x, str)][:1] or [p["hex"]]
        except ValueError:
            c = [p["hex"]]
        c = [str(x).lstrip("#")[:6] for x in c if x]
        try:
            fam = clock_back.family(["#" + x for x in c]) if c and len(c[0]) == 6 and int(c[0], 16) >= 0 else ""
        except ValueError:
            fam = ""
        out[p["id"]] = {"fam": fam, "hex": "#" + c[0] if fam else "", "line": p["line"], "name_de": p["name_de"], "name_en": p["name_en"], "color_name": p["color_name"]}
    return out


def count(conn: sqlite3.Connection, today: Optional[datetime] = None) -> dict:
    """{medal: {"at": when it was earned, None: not yet ("" = nobody knows when), "n": how far, "goal": of how much, "v": what its text names}}"""
    today = today or datetime.now()
    out: dict = {}

    def got(mid: str, at: str, **v) -> None:
        if mid not in out or out[mid]["at"] is None:
            out[mid] = {**out.get(mid, {}), "at": at, "v": v}

    def far(mid: str, n: float, **v) -> None:
        m = out.setdefault(mid, {"at": None})
        m.update(n=round(n, 1), goal=GOALS.get(mid) or WAY.get(mid) or 0)
        m["v"] = {**v, **(m.get("v") or {})}

    # ---- the distance
    way = 0.0
    for ts, _, m in sorted(lengths.printed(conn), key=lambda x: x[0]):
        for mid, goal in (*WAY.items(), ("pi", 3140)):
            if way < goal <= way + m:
                got(mid, ts)
        way += m
    for mid in WAY:
        far(mid, way)

    # ---- the prints, one after the other
    # a print keeps the name its printer had: one that is gone now and ended before the other began may be the same printer, renamed
    names = {p["name"] for p in bambu.printers()}
    lived = {r["printer"]: (str(r["a"]), str(r["b"])) for r in conn.execute("SELECT printer, MIN(ts) AS a, MAX(ts) AS b FROM prints WHERE printer IS NOT NULL GROUP BY printer")}

    def renamed(old: str, new: str) -> bool:
        return bool(names) and old not in names and lived[old][1] <= lived[new][0]
    colors, product = _colors(conn), dict(conn.execute("SELECT id, product_id FROM spools").fetchall())
    used_last = {r["id"]: str(r["created_at"]) for r in conn.execute("SELECT id, created_at FROM spools")}
    good = row = best_row = nights = most_day = longest = heaviest = most_colors = 0
    days, printers, minute, files, lost, per_color, families, moons = Counter(), defaultdict(set), {}, Counter(), set(), Counter(), set(), {}
    run, best_run, last_day, first, record_day = 0, 0, None, None, ""
    for r in conn.execute("SELECT id, ts, name, state, grams, detail, minutes, printer, archive, plate, reason, reached FROM prints ORDER BY ts, id"):
        d = _when(r["ts"])
        if not d:
            continue
        ts, day, first = str(r["ts"]), d.date(), first or d
        key = f"{r['archive']}:{r['plate']}" if r["archive"] else str(r["name"] or "").strip().lower()
        try:
            detail = [x for x in json.loads(r["detail"] or "[]") if isinstance(x, dict) and (x.get("grams") or 0) > 0]
        except (ValueError, TypeError):
            detail = []
        rested = 0          # days its longest untouched spool lay there, a failed print wakes it as well
        for sid in {x.get("spool_id") for x in detail} & used_last.keys():
            was = _when(used_last[sid])
            rested, used_last[sid] = max(rested, (d - was).days if was else 0), max(ts, used_last[sid])
        if r["state"] == "failed" and r["reached"] is not None and r["reached"] < 1 and r["reason"] != "fine":
            got("fehl", ts)
        if misprints.bad(r):
            row = 0
            if r["reason"]:         # something went wrong: a print cancelled by hand has no reason, or "Nothing wrong"
                got("spag", ts)
            if key:
                lost.add(key)
            if r["state"] == "failed" and (r["reached"] or 0) >= 95:
                got("drama", ts, pct=round(r["reached"]))
            continue
        if r["state"] == "failed":        # stopped for no fault: neither good nor bad
            continue
        good, row = good + 1, row + 1
        best_row = max(best_row, row)
        if good == GOALS["p100"]:
            got("p100", ts)
        if row == GOALS["row"]:
            got("row", ts)
        if day != last_day:
            run = run + 1 if last_day and day - last_day == timedelta(days=1) else 1
            last_day, best_run = day, max(best_run, run)
            if run == GOALS["week"]:
                got("week", ts)
        days[day] += 1
        if days[day] > most_day:
            most_day, record_day = days[day], day.isoformat()
        if days[day] == GOALS["belt"]:
            got("belt", ts)
        if d.hour < 5:
            nights += 1
            if nights == GOALS["night"]:
                got("night", ts)
        if d.hour == 0:
            got("ghost", ts, time=ts[11:16])
        if _moon_night(d, moons):
            got("moon", ts)
        if d.weekday() == 4 and d.day == 13:
            got("fri13", ts)
        for kind in YEARLY:
            a, b = span(kind, d.year)
            if a <= day <= b:
                got(f"{kind}-{d.year}", ts)
        if r["printer"]:
            if any(not renamed(o, r["printer"]) for o in printers[day] - {r["printer"]}):
                got("double", ts)
            printers[day].add(r["printer"])
            if (o := minute.setdefault(ts[:16], r["printer"])) != r["printer"] and not renamed(o, r["printer"]):
                got("twin", ts, time=ts[11:16])
        if key:
            files[key] += 1
            if files[key] == GOALS["fav"]:
                got("fav", ts)
            if key in lost:
                got("come", ts)
                lost.discard(key)
        if "benchy" in str(r["name"] or "").lower():
            got("boat", ts)
        mins = _minutes(r)
        if mins:
            longest = max(longest, mins)
            if mins >= GOALS["h12"]:
                got("h12", ts)
            if round(mins) == 42:
                got("h42", ts)
            start = datetime.fromtimestamp(d.timestamp() - mins * 60)
            if start.astimezone().utcoffset() != d.astimezone().utcoffset():
                got("zeit", ts)
            if start.year != d.year:
                got("silv", ts, years=[start.year, d.year])
        # ---- its filament
        if rested >= SLEEP_DAYS:
            got("dorn", ts, days=rested)
        g = float(r["grams"] or 0)
        if g > 0:
            heaviest = max(heaviest, g)
            if g > GOALS["heavy"]:
                got("heavy", ts, g=round(g))
            if g < 1:
                got("light", ts, g=round(g, 1) or .1)
            if same := _same_digits(g):
                got("schnaps", ts, g=float(same))
        mine = {x.get("slot") or n: product.get(x.get("spool_id")) or x.get("product_id") for n, x in enumerate(detail)}
        most_colors = max(most_colors, len(set(mine.values()) - {None}))
        if len(set(mine.values()) - {None}) >= GOALS["four"]:
            got("four", ts)
        fams = {colors[p]["fam"] for p in mine.values() if p in colors}
        if fams == {"yellow", "black"} and None not in mine.values():
            got("biene", ts)
        families |= fams & set(RAINBOW)
        if len(families) == len(RAINBOW):
            got("rain", ts)
        for x in detail:
            p = product.get(x.get("spool_id")) or x.get("product_id")
            if p:
                per_color[p] += x["grams"]
                if per_color[p] >= GOALS["kg"]:
                    got("kg", ts, **colors.get(p, {}))
    top = max(per_color, key=per_color.get, default=None)
    far("p100", good), far("row", best_row), far("week", best_run), far("belt", most_day, day=record_day), far("night", nights), far("h12", longest)
    far("heavy", heaviest), far("four", most_colors), far("fav", max(files.values(), default=0)), far("kg", per_color[top] if top else 0, **(colors.get(top) or {}))
    far("rain", len(families), missing=[f for f in RAINBOW if f not in families])

    # ---- one year since the first print
    if first:
        try:
            goal = first.replace(year=first.year + 1)
        except ValueError:          # 29 February
            goal = first.replace(year=first.year + 1, month=3, day=1)
        if today >= goal:
            got("year", goal.strftime("%Y-%m-%d %H:%M:%S"))
        far("year", max(0, (today - first).days), day=first.date().isoformat())
    else:
        far("year", 0)

    # ---- the spools
    stock, empty = (conn.execute(f"SELECT COUNT(*) FROM spools WHERE status {x} 'empty'").fetchone()[0] for x in ("!=", "="))
    far("chest", stock), far("leer", empty)
    if stock >= GOALS["chest"]:
        got("chest", "")
    if empty >= GOALS["leer"]:
        ends = conn.execute("SELECT COALESCE(s.ran_out, (SELECT MAX(e.ts) FROM events e WHERE e.spool_id = s.id AND e.action = 'empty'), s.updated_at) AS t "
                            "FROM spools s WHERE s.status = 'empty' ORDER BY t").fetchall()
        got("leer", str(ends[GOALS["leer"] - 1]["t"]))
    # new spools on one day: not while the storage is being filled for the first time, nor from an import
    start = conn.execute("SELECT date(MIN(created_at), '+14 days') FROM spools").fetchone()[0]
    hoard = conn.execute("SELECT MAX(created_at) AS t, COUNT(*) AS n FROM spools WHERE import_ref IS NULL AND date(created_at) >= ? GROUP BY date(created_at) "
                         "HAVING n >= ? ORDER BY t LIMIT 1", (start or "9999", HOARD)).fetchone()
    if hoard:
        got("hamster", str(hoard["t"]), n=hoard["n"])

    # ---- dryings, nozzles, and what is left after the newest prints
    dried = conn.execute("SELECT MIN(ended) FROM dryings WHERE ended IS NOT NULL").fetchone()[0]
    if dried:
        got("dry", str(dried))
    now = today.strftime("%Y-%m-%d %H:%M:%S")
    for p in spareparts.parts_view(conn):
        life = float(p.get("life") or 0)
        for m in p["mounted"] if life and str(p.get("kind") or "").startswith("nozzle") else []:
            if m["hours"] >= life * WORN:
                got("opa", now, hours=int(m["hours"]), life=int(life))
    since = (today - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    for r in conn.execute("SELECT ts, detail FROM prints WHERE ts >= ? AND state = 'finish' AND reason IS NULL ORDER BY ts", (since,)).fetchall():
        try:
            sids = [x["spool_id"] for x in json.loads(r["detail"] or "[]") if x.get("spool_id") and (x.get("grams") or 0) > 0]
        except (ValueError, TypeError, AttributeError):
            continue
        for sid in sids:
            s = conn.execute("SELECT s.remain_pct * COALESCE(s.weight_g, l.net_g, 1000) / 100.0 AS g FROM spools s JOIN products p ON p.id = s.product_id "
                             "JOIN lines l ON l.id = p.line_id WHERE s.id = ? AND s.status != 'empty'", (sid,)).fetchone()
            if s and s["g"] is not None and 0 < s["g"] < 5:
                got("punkt", str(r["ts"]), g=max(1, round(s["g"])))
    return out


# ---------------------------------------------------------------- what is earned
def _live(conn: sqlite3.Connection) -> tuple:
    """(everything counted, the state of the database it was counted for)"""
    # names and spools of a print can be corrected as well (their length would not do: "A" and "B" are both one letter)
    said = zlib.crc32("|".join(f"{r[0]}{r[1]}" for r in conn.execute("SELECT name, detail FROM prints ORDER BY id")).encode())
    sig = (said, tuple(conn.execute("SELECT COUNT(*), MAX(id), MAX(ts), ROUND(SUM(grams), 1), COUNT(reason), COUNT(archive) FROM prints").fetchone()),
           tuple(conn.execute("SELECT COUNT(*), MAX(id), SUM(status = 'empty') FROM spools").fetchone()),
           conn.execute("SELECT COUNT(ended) FROM dryings").fetchone()[0], date.today().isoformat(), str(db.DB_PATH))
    with _lock:
        if _seen["sig"] == sig:
            return _seen["live"], sig
    live = count(conn)
    with _lock:
        _seen.update(sig=sig, live=live)
    return live, sig


def anew() -> None:
    """A backup was restored."""
    with _lock:
        _seen.update(sig=None, live={}, looked=None)


def title(mid: str) -> tuple:
    kind, _, y = mid.partition("-")
    return (YEARLY[kind], [y]) if kind in YEARLY else (NAMES[mid], [])


def look() -> bool:
    """Keep what was earned since the last look and say it in the bell. Everything from before comes in one message."""
    with db.session() as conn:
        live, sig = _live(conn)
        if _seen["looked"] == sig:
            return False
        have = {r[0] for r in conn.execute("SELECT id FROM milestones")}
    fresh = sorted((m for m in live if live[m]["at"] is not None and m not in have), key=lambda m: live[m]["at"])
    if FIRST in have and not fresh:
        _seen["looked"] = sig
        return False
    with db.session(write=True) as conn:
        conn.executemany("INSERT OR IGNORE INTO milestones (id, at, v) VALUES (?, ?, ?)",
                         [(m, live[m]["at"], json.dumps(live[m]["v"], ensure_ascii=False)) for m in fresh] + ([] if FIRST in have else [(FIRST, "", "{}")]))
    _seen["looked"] = sig
    if FIRST not in have and len(fresh) != 1:
        return bool(fresh) and notices.add("medal", "medals", "Your prints so far have earned {0} medals", [sum(1 for m in fresh if m not in SECRET) or len(fresh)], "ok", "view:medals")
    new = False
    for m in fresh:
        text, args = title(m)
        new |= notices.add("medal", f"medal:{m}", f"New medal: {text}" if args else "New medal: {0}", args or [text], "ok", f"medal:{m}")
    return new


def view(conn: sqlite3.Connection) -> dict:
    """For the page: every medal with its date or how far it is. Of the secret ones only those that are there."""
    live = _live(conn)[0]
    have = {r["id"]: r for r in conn.execute("SELECT id, at, v FROM milestones WHERE id != ?", (FIRST,))}
    items, today = [], date.today()

    def add(mid: str, **more) -> None:
        a, b = live.get(mid) or {"at": None, "v": {}}, have.get(mid)
        at = b["at"] if b else a["at"]
        v = {**(a.get("v") or {}), **(json.loads(b["v"] or "{}") if b else {})}
        items.append({"id": mid, "got": at is not None, "at": at or "", "n": a.get("n"), "goal": a.get("goal"), "v": v, **more})
    for mid in NAMES:
        if mid not in SECRET:
            add(mid)
    for kind in YEARLY:
        done = {int(m.split("-")[1]) for m in {*live, *have} if m.startswith(kind + "-")}
        y = next(y for y in range(today.year, today.year + 3) if y not in done and span(kind, y)[1] >= today)
        # the one of next year only shows up once this year is over: it is not to look like a gap right after it was earned
        for y in sorted(done | ({y} if y == today.year or today.year not in done else set())):
            add(f"{kind}-{y}", year=y, days=[d.isoformat() for d in span(kind, y)])
    secret = [m for m in SECRET if m in have or (live.get(m) or {}).get("at") is not None]
    for mid in secret:
        add(mid, secret=True)
    # where the clocks are never changed, "Time travel" cannot be found
    hidden = len(SECRET) - len(secret) - ("zeit" not in secret and not _changes_clocks(today.year))
    way = (live.get("km") or {}).get("n") or 0
    return {"items": items, "hidden": hidden, "metres": way, "got": sum(1 for x in items if x["got"] and not x.get("secret")),
            "total": sum(1 for x in items if not x.get("secret"))}
