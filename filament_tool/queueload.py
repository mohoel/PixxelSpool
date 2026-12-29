"""Which spools to put into the AMS for the next prints of the queue, all in one go: what lies there stays when it still fits,
free slots come first, then those of spools needed last or not at all. As many of the next prints as the slots hold at once,
their order stays. When what is loaded is enough for now and waiting saves a trip to the storage, there is nothing to load yet.
A print with a color that is not in the storage takes no slot, the queue says so itself.

for_queue() goes with the queue (api/queue.view), the page shows it and ticks off what lies in its slot (js/queueload.js). While
that window is open the AMS slots wait for their spools (api/machines.expect)."""
from __future__ import annotations

import logging
import re

from . import archive, bambu, db, logic, planned_check

log = logging.getLogger("queueload")
MOST = 60       # prints looked at per printer
# lines that print or look quite different from what their material says: only for a file made for them
_OTHER = re.compile(r"\b(CF|GF|Aero|Wood|Glow|Support|Translucent|Conductive)\b", re.I)
_LOOK = re.compile(r"\b(Silk|Sparkle|Galaxy|Marble|Metal|Dynamic|Gradient|Palette)\b", re.I)      # ... and these before nothing at all


class _Full(Exception):
    """No slot left without taking out what this trip needs."""


class _Missing(Exception):
    """Not in the storage."""


def _spools() -> list:
    """What could be put in: not empty and in no AMS slot. The grams left as the rest of PixxelSpool counts them."""
    with db.session() as conn:
        rows = [dict(r) for r in conn.execute(logic.SPOOL_SELECT.replace("p.sku,", "p.sku, p.material_id,", 1) + " WHERE s.status != 'empty' AND COALESCE(s.ams_slot, '') = ''")]
    out = []
    for s in rows:
        pct = 100 if s["remain_pct"] is None else s["remain_pct"]
        if pct > 0:
            out.append({**s, "type": db.material(s["line"]), "have": float(s["weight_g"] or s["net_g"] or 1000) * pct / 100})
    return out


class _Short(_Missing):
    """Its color is there, but no spool with enough of it."""


class Printer:
    """The slots of one printer and what they would hold after some steps of the plan."""

    def __init__(self, pid: str):
        from .api import ams, printfiles
        from .live import printers
        t = printers[pid]
        self.pid, self.snap = pid, t.snapshot()
        self.sides, self.refill = bambu.slot_sides(self.snap), next((x["on"] for x in bambu.ams_settings(
            self.snap.get("print") or {}, bambu.model_name((bambu.get(pid) or {}).get("serial") or "")) if x["key"] == "refill"), True)
        self.trays = {}
        for v in ams.view(pid):
            if ":" in str(v.get("entity") or "") and v.get("name"):
                self.trays[int(v["entity"].split(":", 1)[1])] = v
        self.order = {g: n for n, g in enumerate(self.trays)}
        loaded = printfiles.loaded(pid)
        self.have = {s["gid"]: {**s, "side": self.side(s["gid"]), "spool": (self.trays.get(s["gid"], {}).get("spool") or {}).get("id")} for s in loaded}
        for g, v in self.trays.items():      # assigned here, the printer has no name for it yet (it gets one after the print, or never without advanced control)
            sp = v.get("spool")
            if sp and g not in self.have and v.get("occupied") is not False:
                self.have[g] = {"gid": g, "name": v["name"], "type": db.material(sp["line"]), "color": sp["hex"], "label": sp["line"], "fid": "", "product_id": sp["product_id"],
                                "have_g": ams.tray_left(v), "slack": 0, "same": [], "side": self.side(g), "spool": sp["id"]}
        self.unknown = {g for g, v in self.trays.items() if g not in self.have and v.get("occupied") is True}     # something is in it, the printer does not know what
        self.used = planned_check._running(pid, loaded)
        job, now = ams.job_view(pid) or {}, bambu.job(self.snap)
        on = {n for r in job.get("rows") or [] for n in (r["slot"], *(r.get("backup") or []))} if job.get("active") else set()      # and the slots it goes on with when one runs out
        busy = now["state"] in bambu.BUSY       # also while it heats up, and when its file cannot be read: then what the printer says itself
        on |= set(now["slots"]) if busy and not (now.get("two_d") or now.get("calibration")) else set()      # (a laser or calibration may still carry the slots of the print before)
        self.printing = {g for g, v in self.trays.items() if v["name"] in on or (on or busy) and v.get("active")}
        self._fits: dict = {}

    def side(self, gid: int):
        return self.sides.get(gid if gid >= bambu.HT_BASE else gid // 4)

    def ext(self, gid: int) -> bool:
        return not self.trays[gid]["name"].startswith("AMS")

    def fits(self, gid: int, sp: dict) -> bool:
        from .api import ams
        k = (gid, sp["line_id"])
        if k not in self._fits:
            v = self.trays[gid]
            self._fits[k] = not any(i["code"] in ("ams", "ht", "lite") and i["level"] == "no" for x in ams._fit_issues(self.pid, [v["name"]], {v["name"]: {**v, "spool": sp}}) for i in x["issues"])
        return self._fits[k]

    def slots_for(self, sp: dict, side) -> list:
        """The slots it may go into: the AMS. An external holder only for what no AMS takes, or without an AMS."""
        ok = [g for g in self.trays if (not side or not self.side(g) or self.side(g) == side) and self.fits(g, sp)]
        return [g for g in ok if not self.ext(g)] or [g for g in ok if self.ext(g)]


class State:
    """What lies where, and what is used up of it, at one point of the plan."""

    def __init__(self, have: dict, used: dict):
        self.have, self.used = have, used

    def copy(self) -> "State":
        return State(dict(self.have), dict(self.used))

    def slots(self, pr: Printer) -> list:
        """As printfiles.loaded(), in the order of the printer: with the slots that take over when one runs out."""
        out = []
        for g, s in sorted(self.have.items(), key=lambda x: pr.order.get(x[0], len(pr.order))):
            same = [o for o, x in self.have.items() if o != g and not pr.ext(o) and not pr.ext(g) and not bambu.apart(pr.sides, g, o)
                    and (x.get("product_id") == s["product_id"] if s.get("product_id") and x.get("product_id") else o in (s.get("same") or []))]
            out.append({**s, "same": same})
        return out


def _wants(fe: dict, prefer: dict, s: dict) -> bool:
    want = prefer.get(str(fe["id"]))
    if want:
        return s.get("product_id") == want
    return archive._same_type(fe["type"], s["type"]) and archive.de00(fe["color"], s["color"]) <= archive.COLOR_TOL


def _uses(e: dict, s: dict) -> bool:
    return any(_wants(fe, e["prefer"], s) for fe in e["fils"])


def _holds(pr: Printer, e: dict, slots: list) -> set:
    """The slots this print already has its filament from: only these stay. A second yellow beside the one it takes makes room."""
    got, at = [], {}
    for fe in e["fils"]:
        m = archive.auto_pick([*got, fe], slots, e["prefer"], e["sides"])
        if m is not None:
            got, at = [*got, fe], m
    by, out = {s["gid"]: s for s in slots}, set()
    for fe in got:
        s = by[at[fe["id"]]]
        out.add(s["gid"])
        if pr.refill and s.get("have_g") is not None and s["have_g"] < (fe.get("grams") or 0):      # the AMS goes on with its twins
            out |= set(s["same"])
    return out


def _line_rank(fe: dict, s: dict) -> int:
    """0: the filament line of the file. 1: an ordinary one of its material. 2: one with a look of its own. 9: not for this file."""
    if fe.get("fid") and s["material_id"] == fe["fid"]:
        return 0
    said = {w.upper() for w in _OTHER.findall(str(fe["type"]).replace("-", " "))}
    if {w.upper() for w in _OTHER.findall(s["line"])} != said:
        return 9
    return 2 if s["kind"] != "single" or _LOOK.search(s["line"]) else 1


def _spool_for(fe: dict, prefer: dict, need: float, spools: list, taken: set, pr: Printer, side):
    """The spool to fetch: of the chosen product, else of the line of the file, then the closest color. Opened ones that are enough first, the smallest rest
    of them, from the storage before the reserve."""
    fit = [s for s in spools if s["id"] not in taken and _wants(fe, prefer, {"product_id": s["product_id"], "type": s["type"], "color": s["hex"]}) and pr.slots_for(s, side)]
    if fit and not prefer.get(str(fe["id"])):
        best = min(_line_rank(fe, s) for s in fit)
        fit = [s for s in fit if _line_rank(fe, s) == best] if best < 9 else []
        near = min((archive.de00(fe["color"], s["hex"]) for s in fit), default=0)
        fit = [s for s in fit if archive.de00(fe["color"], s["hex"]) <= near + 1]
    if not fit:
        return None
    return min(fit, key=lambda s: (s["have"] < need, 0 if s["have"] >= need else -s["have"], s["opened_at"] is None and s["status"] == "stored", s["slot_id"] is None, s["slot_kind"] == "overflow", s["have"], s["id"]))


def _put(pr: Printer, st: State, sp: dict, side, pinned: set, later: list, e: dict, keep: set, into=None) -> int:
    """Put it into the best slot, the state follows. _Full when every one is needed."""
    def rank(g):
        s = st.have.get(g)
        if s is None:
            return (0, g in pr.unknown, 0, g in pr.printing, g)
        nxt = next((i for i, x in enumerate(later) if _uses(x, s)), None)
        return (2 if _uses(e, s) else 1, 0, -nxt if nxt is not None else -len(later) - 1, g in pr.printing, g)
    free = [g for g in pr.slots_for(sp, side) if g not in pinned and (g == into or g not in keep)]
    if into is not None:        # there and nowhere else, also on the external holder
        free = [into] if into not in pinned and (not side or not pr.side(into) or pr.side(into) == side) and pr.fits(into, sp) else []
    if not free:
        raise _Full()
    g = min(free, key=rank)
    st.have[g] = {"gid": g, "name": pr.trays[g]["name"], "type": sp["type"], "color": sp["hex"], "label": sp["line"], "fid": sp["material_id"] or "", "product_id": sp["product_id"],
                  "have_g": round(sp["have"]), "slack": 0, "same": [], "side": pr.side(g), "spool": sp["id"], "new": True}
    st.used.pop(g, None)
    return g


def _one(pr: Printer, st: State, e: dict, pinned: set, later: list, spools: list, taken: set) -> tuple:
    """This print can start from here on: (state after it, slots it prints from, {slot: spool put in})."""
    st, put, got = st.copy(), {}, set()
    for _ in range(2 * len(e["fils"]) + 3):
        slots, used = st.slots(pr), dict(st.used)
        p = planned_check._filament(e["fils"], slots, e["sides"], e["prefer"], used, pr.refill)
        if not p:
            pick = set((archive.auto_pick(e["fils"], slots, e["prefer"], e["sides"]) or {}).values())
            by = {s["gid"]: s for s in slots}
            st.used = used
            return st, pick | {o for g in pick for o in by[g]["same"] if (by[g].get("have_g") or 0) < used.get(g, 0)} | set(put), put
        keep = _holds(pr, e, slots) | set(put)
        side = lambda fe: e["sides"].get(fe["id"])
        need = lambda fe: (fe.get("grams") or 0)
        if p["code"] == "short":
            fe = next(x for x in e["fils"] if x["id"] == p["low"][0]["id"])
            at = archive.auto_pick(e["fils"], slots, e["prefer"], e["sides"])[fe["id"]]
            miss = p["low"][0]["need"] - p["low"][0]["have"]
            sp, into = None, at
            if pr.refill and not pr.ext(at):       # a second one of the same, the AMS goes on with it
                sp = _spool_for(fe, {str(fe["id"]): st.have[at].get("product_id") or -1}, miss, spools, taken | got, pr, side(fe))
                if sp:
                    try:
                        g = _put(pr, st, sp, side(fe), pinned | {at}, later, e, keep)
                        put[g] = sp["id"]
                        got.add(sp["id"])
                        continue
                    except _Full:
                        pass
            sp = _spool_for(fe, e["prefer"], p["low"][0]["need"], spools, taken | got, pr, side(fe))
            if not sp or sp["have"] < p["low"][0]["need"]:
                raise _Short()
        else:
            pick = lambda x: archive.auto_pick([x], slots, e["prefer"], e["sides"])
            fe = next((x for x in e["fils"] if x["id"] in (p.get("ids") or [])), None) or next((x for x in e["fils"] if pick(x) is None), None) \
                or next((x for n, x in enumerate(e["fils"]) if archive.auto_pick(e["fils"][:n + 1], slots, e["prefer"], e["sides"]) is None), None)
            sp, into = _spool_for(fe, e["prefer"], need(fe), spools, taken | got, pr, side(fe)) if fe else None, None
            if not sp:
                raise _Missing()
        g = _put(pr, st, sp, side(fe), pinned, later, e, keep, into)
        put[g] = sp["id"]
        got.add(sp["id"])
    raise _Missing()


def _copies(pr: Printer, st: State, e: dict, *more) -> tuple:
    """As many copies of a print as there is filament for, at least one: (as from _one(), copies)."""
    def some(n):
        return *_one(pr, st, {**e, "fils": [{**f, "grams": (f.get("grams") or 0) * n} for f in e["one"]]}, *more), n
    try:
        return some(e["n"])
    except _Missing:
        if e["n"] == 1:
            raise
    best, lo, hi = some(1), 1, e["n"]
    while hi - lo > 1:
        mid = (lo + hi) // 2
        try:
            best, lo = some(mid), mid
        except (_Missing, _Full):
            hi = mid
    return best


def _hold_good(pr: Printer, start: State, st: State, puts: dict, es: list) -> bool:
    """Everything goes in at once: do the prints before still start then, one after the other? A spool for a later one can be the closer color
    for an earlier one, and too little for it. es: [(print, copies)]"""
    used = {g: x for g, x in start.used.items() if g not in puts}
    slots = State({**start.have, **{g: st.have[g] for g in puts}}, used).slots(pr)
    return not any(planned_check._filament([{**f, "grams": (f.get("grams") or 0) * k} for f in e["one"]], slots, e["sides"], e["prefer"], used, pr.refill) for e, k in es)


def _trip(pr: Printer, st: State, es: list, i: int, spools: list, taken: set) -> tuple:
    """One trip to the storage before print i: (state, first print it does not cover, {slot: spool}, prints covered)."""
    pinned, puts, n, start, before = set(), {}, 0, st, []
    while i < len(es):
        try:
            st2, on, put, k = _copies(pr, st, es[i], pinned, [x for x in es[i + 1:] if not x.get("gone")], spools, taken | set(puts.values()))
        except _Full:
            if not n:       # more colors than slots: nothing to plan for it
                i += 1
                continue
            break
        except _Short:      # what there is of its color stays
            pinned |= {g for g, s in st.have.items() if _uses(es[i], s)}
            i += 1
            continue
        except _Missing:
            i += 1
            continue
        if any(g in puts for g in put) or put and before and not _hold_good(pr, start, st2, {**puts, **put}, before):
            break
        before.append((es[i], k))
        st, i, n = st2, i + 1, n + k
        pinned |= on
        puts.update(put)
    return st, i, puts, n


def _rest(pr: Printer, st: State, es: list, i: int) -> tuple:
    """How far what is loaded lasts: (state, first print that needs something)."""
    while i < len(es):
        used = dict(st.used)
        if planned_check._filament(es[i]["fils"], st.slots(pr), es[i]["sides"], es[i]["prefer"], used, pr.refill):
            break
        st = State(st.have, used)
        i += 1
    return st, i


def _trips(pr: Printer, st: State, es: list, i: int, spools: list, taken: set) -> int:
    n = 0
    while True:
        st, i = _rest(pr, st, es, i)
        if i >= len(es):
            return n
        st, j, puts, _ = _trip(pr, st, es, i, spools, taken)
        if not puts:
            return n
        n, i, taken = n + 1, max(j, i + 1), taken | set(puts.values())


def of_printer(pid: str, entries: list, spools: list, taken: set):
    """The plan of one printer, None: nothing to put in now. entries: in the order they print."""
    from .api import queue
    pr = Printer(pid)
    if not pr.trays:
        return None
    es = []
    for e in entries[:MOST]:
        plate = next((x for x in (e["meta"] or {}).get("plates") or [] if x["plate"] == e["plate"]), None)
        fils = [f for f in (plate or {}).get("filaments") or [] if f.get("type") and f.get("color")]
        if fils:
            n = max(1, e["copies"] - e["done"])
            sides = queue.sided(e, pid, [])[1] if pr.sides else {}
            es.append({"id": e["id"], "n": n, "prefer": e.get("prefer") or {}, "sides": sides, "one": fils, "fils": [{**f, "grams": (f.get("grams") or 0) * n} for f in fils]})
    start = State(pr.have, pr.used)
    for e in es[1:]:        # a color that is nowhere: it cannot print whatever is put in, so it keeps no slot
        try:
            _one(pr, start, {**e, "fils": e["one"]}, set(), [], spools, taken)
        except (_Full, _Short):
            pass
        except _Missing:
            e["gone"] = True
    st, i, puts, n = _trip(pr, start, es, 0, spools, taken)
    if not puts:
        return None
    ready = _rest(pr, start, es, 0)[1]
    if ready and 1 + _trips(pr, st, es, i, spools, taken | set(puts.values())) > _trips(pr, start, es, 0, spools, taken):
        return None
    by = {s["id"]: s for s in spools}

    def meant(sp):       # the color of the file it stands in for, the page says so when it is another one
        s = by[sp]
        fes = [fe for e in es for fe in e["one"] if not e["prefer"].get(str(fe["id"])) and _wants(fe, {}, {"product_id": s["product_id"], "type": s["type"], "color": s["hex"]})]
        fe = min(fes, key=lambda x: archive.de00(x["color"], s["hex"]), default=None)
        return fe and {k: fe.get(k) for k in ("type", "color", "fid")}
    return {"printer": pid, "prints": n, "put": [{"for": meant(sp), "gid": g, "entity": pr.trays[g]["entity"], "slot": pr.trays[g]["name"], "side": pr.side(g), "spool": sp,
                                                  "out": (pr.have.get(g) or {}).get("spool"), "printing": g in pr.printing} for g, sp in sorted(puts.items())]}


def for_queue(rows: list, pl: dict, prs: list) -> list:
    """The plans of all printers that have something to put in. rows: the entries with their "meta", pl: printqueue.plan()."""
    from .live import printers
    spools, taken, out = None, set(), []
    for p in prs:
        mine = []       # every copy where it prints: they may go to several printers
        for e in rows:
            i = pl["entries"].get(e["id"]) or {}
            k, start = (i.get("runs") or {}).get(p["id"]) or (0, 0)
            if k:
                mine.append(({**e, "copies": k, "done": 0}, start))
        if not mine or not planned_check._known(printers.get(p["id"])):
            continue
        spools = _spools() if spools is None else spools
        mine = [e for e, _ in sorted(mine, key=lambda x: x[1])]
        try:
            one = of_printer(p["id"], mine, spools, taken)
        except Exception:  # noqa: BLE001 - a hint, the queue has to go on without it
            log.exception("What to load")
            continue
        if one:
            taken |= {x["spool"] for x in one["put"]}
            out.append({**one, "until": p["left_min"] if any(x["printing"] for x in one["put"]) else 0})
    return out
