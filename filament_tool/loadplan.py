"""Which spool goes into which slot before a print starts (the window "Put in the spools", js/loading.js).

What is in the AMS already stays. A spool that is missing goes into an empty slot; where none is left it takes the place of
one this print does not need. The nozzle a filament was sliced for and what Bambu Lab says about a line and an AMS count
as well. Pure: it knows no printer and no database, api/printfiles.py gives it both.
"""
import re

from . import archive, db

NEVER = 10 ** 6
# what speaks against a slot. An empty one wins over each of them together, so nothing is taken out without need
OCCUPIED, EXTERNAL, GOES_ON, HT, DRYING, NOT_BEST, UNKNOWN, LOADED = 100, 60, 40, 8, 6, 5, 3, 2
MIXED = 400      # the holder beside the printer, while the same nozzle prints from the AMS as well: only when nothing else is left


def line_type(line: str) -> str:
    """The material a line prints as, with what it says behind it: "eSun PLA+ Silk" is "PLA Silk"."""
    words = (line or "").replace("+", " ").split()
    at = next((i for i, w in enumerate(words) if db.material(w)), 0)
    return " ".join(words[at:])


def left_g(sp: dict):
    """Grams on a spool that lies in the storage: a new one is full, None when nobody knows."""
    full = float(sp.get("weight_g") or sp.get("net_g") or 1000)
    if sp.get("remain_pct") is None:
        return None if sp.get("opened_at") else round(full)
    return round(full * sp["remain_pct"] / 100)


# lines that print or look quite different from what their material says: only for a file made for them
_OTHER = re.compile(r"\b(CF|GF|Aero|Wood|Glow|Support|Translucent|Conductive)\b", re.I)
_LOOK = re.compile(r"\b(Silk|Sparkle|Galaxy|Marble|Metal|Dynamic|Gradient|Palette)\b", re.I)      # ... and these before nothing at all


def line_rank(fe: dict, s: dict) -> int:
    """0: the filament line of the file. 1: an ordinary one of its material. 2: one with a look of its own. 9: not for this file."""
    if fe.get("fid") and s.get("material_id") == fe["fid"]:
        return 0
    said = {w.upper() for w in _OTHER.findall(str(fe.get("type")).replace("-", " "))}
    if {w.upper() for w in _OTHER.findall(s.get("line") or "")} != said:
        return 9
    return 2 if s.get("kind") not in (None, "single") or _LOOK.search(s.get("line") or "") else 1


def closest(fe: dict, spools: list, tol: float = archive.COLOR_TOL) -> list:
    """Of these spools the ones that suit the filament best, the same rule for the queue and for the start of a print: the filament
    the file names, else the most similar color; only between colors nobody can tell apart does the line decide. One with a look
    of its own (silk, sparkle) only when no ordinary one is close enough."""
    if fe.get("product_id") and (same := [s for s in spools if s["product_id"] == fe["product_id"]]):
        return same
    near = [(d, s) for s in spools if line_rank(fe, s) < 9 and (d := archive.de00(fe.get("color"), s.get("hex"))) <= tol]
    near = [x for x in near if line_rank(fe, x[1]) < 2] or near
    lo = min((d for d, _ in near), default=0)
    near = [s for d, s in near if d <= lo + 1]
    best = min((line_rank(fe, s) for s in near), default=0)
    return [s for s in near if line_rank(fe, s) == best]


def pick_spool(fe: dict, spools: list, taken: set, tol: float = archive.COLOR_TOL):
    """The spool for a filament: the one of the last print, else what closest() names. Of several
    alike one with enough on it, an opened one before a new one, and of those the one with the least left."""
    best = None
    for sp in closest(fe, [s for s in spools if s["id"] not in taken and archive._same_type(fe.get("type"), line_type(s.get("line")))], tol):
        g, need = left_g(sp), (fe.get("grams") or 0) * 1.05 + 3
        short = g is not None and g < need
        last = bool(fe.get("spool_id")) and sp["id"] == fe["spool_id"]
        rank = (short, not last, sp.get("away") or 0, not sp.get("opened_at"), -(g or 0) if short else (g if g is not None else 10 ** 5), sp["id"])
        if best is None or rank < best[0]:
            best = (rank, sp)
    return best[1] if best else None


def why_not(fe: dict, sp: dict, t: dict, used: set) -> str:
    """Why this spool may not go into this slot: "nozzle" (it feeds the other one), "used" (by this print), "line" (Bambu Lab
    says so); "" when it may."""
    if fe.get("side") and t.get("side") and fe["side"] != t["side"]:
        return "nozzle"
    return "used" if t["gid"] in used else "line" if "no" in {i["level"] for i in t["against"](sp)} else ""


def _one_nozzle(a, b) -> bool:
    return not a or not b or a == b      # not known: the printer has only one


def too_many(fils: list, slots: list, prefer=None):
    """More colors than the AMS has slots for: {"colors", "slots", "side": the nozzle it is about, 1 left, 2 right, None: the whole printer}, or None.
    fils: of the plate, with "side", the nozzle they were sliced for. slots: [{side, ext}], every slot, also an empty one. Two filaments of one
    color share a slot, and so do two that are printed with the same replacement (prefer: {filament id: product id})."""
    ams = [s for s in slots if not s["ext"]]
    if not ams:         # without an AMS: said in its own words (queue.HOLD[4])
        return None

    def colors(fs):
        got = []
        for fe in fs:
            p = (prefer or {}).get(str(fe["id"]))
            if not any(p == q if p or q else archive._same_type(fe["type"], o["type"]) and archive.de00(fe["color"], o["color"]) <= archive.SAME_COLOR for q, o in got):
                got.append((p, fe))
        return len(got)
    if any(s.get("side") for s in slots) and all(fe.get("side") for fe in fils):
        for side in (1, 2):
            n, m = colors([fe for fe in fils if fe["side"] == side]), sum(_one_nozzle(s.get("side"), side) for s in ams)
            if n > max(m, 1):
                return {"colors": n, "slots": m, "side": side}
        return None
    n = colors(fils)
    return {"colors": n, "slots": len(ams), "side": None} if n > len(ams) else None


def slot_cost(fe: dict, sp: dict, t: dict, used: set, goes_on: set, mixed: bool = False) -> int:
    """What it costs to put this spool into this slot, NEVER when it may not go there."""
    if why_not(fe, sp, t, used):
        return NEVER
    levels = {i["level"] for i in t["against"](sp)}
    here = t.get("spool")
    if here and here.get("id") == sp["id"]:      # it lies there already, only the printer does not name it yet
        return 0
    n = NOT_BEST if levels else 0
    if not t["empty"]:
        n += OCCUPIED + (0 if here else UNKNOWN) + (GOES_ON if here and here.get("product_id") in goes_on else 0) + (LOADED if t.get("loaded") else 0)
    if t["ext"]:
        n += EXTERNAL + (MIXED if mixed else 0)
    elif t.get("kind") == "ht":
        n += HT
    return n + (DRYING if t.get("drying") else 0)


def assign(cost: list) -> list:
    """The cheapest slot for every row, each slot once (Hungarian method). cost: rows x columns, at least as many columns."""
    n, m = len(cost), len(cost[0]) if cost else 0
    u, v, p, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        low, seen = [float("inf")] * (m + 1), [False] * (m + 1)
        while True:
            seen[j0] = True
            i0, delta, j1 = p[j0], float("inf"), 0
            for j in range(1, m + 1):
                if seen[j]:
                    continue
                cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < low[j]:
                    low[j], way[j] = cur, j0
                if low[j] < delta:
                    delta, j1 = low[j], j
            for j in range(m + 1):
                if seen[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    low[j] -= delta
            j0 = j1
            if not p[j0]:
                break
        while j0:
            p[j0], j0 = p[way[j0]], way[j0]
    out = [-1] * n
    for j in range(1, m + 1):
        if p[j]:
            out[p[j] - 1] = j - 1
    return out


def plan(need: list, used: set, trays: list, spools: list) -> dict:
    """need: filaments without a slot [{id, type, color, grams, side, product_id, spool_id}], used: slots this print uses
    already, trays: every slot [{gid, side, kind, ext, empty, spool, against(spool), loaded, drying}], spools: what could be
    put in (away: 1 it lies in another AMS). {"steps": [{id, spool, gid, out, may, no: {gid: why_not}, mix: with others at its nozzle}], "missing": [{id, why}]}"""
    goes_on = {(t.get("spool") or {}).get("product_id") for t in trays if t["gid"] in used} - {None}
    taken, rows, missing = set(), [], []
    for fe in sorted(need, key=lambda f: not f.get("product_id")):      # who knows its product chooses first
        # two filaments of the file from one product (both replaced by it): one spool for both
        twin = next((r for r in rows if fe.get("product_id") and r[1]["product_id"] == fe["product_id"] == r[0].get("product_id") and _one_nozzle(r[0].get("side"), fe.get("side"))), None)
        if twin:
            twin[0].setdefault("also", []).append(fe["id"])
            continue
        sp = pick_spool(fe, spools, taken)
        if sp is None:
            missing.append({"id": fe["id"], "why": "spool"})
            continue
        # another filament of this print at the same nozzle: the printer does not change between the AMS and the holder by itself
        mixed = any(f is not fe and _one_nozzle(f.get("side"), fe.get("side")) for f in need) or any(t["gid"] in used and _one_nozzle(t.get("side"), fe.get("side")) for t in trays)
        cost = [slot_cost(fe, sp, t, used, goes_on, mixed) for t in trays]
        if not cost or min(cost) >= NEVER:
            missing.append({"id": fe["id"], "why": "slot"})
            continue
        taken.add(sp["id"])
        rows.append((fe, sp, cost, mixed))
    # a column of its own for each row that nobody else wants: a filament for which no slot is left ends up there
    idle = [[NEVER * 10] * len(rows) for _ in rows]
    at = assign([r[2] + idle[i] for i, r in enumerate(rows)]) if rows else []
    steps = []
    for (fe, sp, cost, mixed), j in zip(rows, at):
        if j < 0 or j >= len(trays) or cost[j] >= NEVER:
            missing += [{"id": i, "why": "slot"} for i in (fe["id"], *fe.get("also", []))]
            continue
        t = trays[j]
        steps.append({"id": fe["id"], **({"also": fe["also"]} if fe.get("also") else {}), "spool": sp, "gid": t["gid"], "mix": mixed, "out": None if t["empty"] or (t.get("spool") or {}).get("id") == sp["id"] else t.get("spool") or {}, "sort": j,
                      "may": [x["gid"] for x, c in zip(trays, cost) if c < NEVER], "no": {x["gid"]: w for x in trays if (w := why_not(fe, sp, x, used))}})
    # a spool that only changes its place first: its slot may be the one for another. Then from the left to the right
    steps.sort(key=lambda s: (not s["spool"].get("here"), s.pop("sort")))
    return {"steps": steps, "missing": missing}
