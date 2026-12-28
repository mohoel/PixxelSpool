"""PixxelSpool says "du" in German, everywhere. Texts that come from Bambu Lab (messages of the printer, the settings of
the slicer) say "Sie": du() rewrites them. The printer's lists are loaded anew every week, so it works by the forms of the
verbs and not by a list of sentences. A "Sie" that means a thing ("Die Düse ist heiß. Sie kühlt ab.") stays."""
from __future__ import annotations

import re
from functools import lru_cache

# strong verbs: infinitive → (imperative, "du ..."); with a prefix as well (entnehmen, fortfahren)
_STRONG = {"sehen": ("sieh", "siehst"), "lesen": ("lies", "liest"), "geben": ("gib", "gibst"), "nehmen": ("nimm", "nimmst"),
           "messen": ("miss", "misst"), "brechen": ("brich", "brichst"), "treten": ("tritt", "trittst"),
           "lassen": ("lass", "lässt"), "helfen": ("hilf", "hilfst"), "sprechen": ("sprich", "sprichst"),
           "werfen": ("wirf", "wirfst"), "vergessen": ("vergiss", "vergisst"), "laden": ("lade", "lädst"),
           "fahren": ("fahre", "fährst"), "halten": ("halte", "hältst"), "tragen": ("trage", "trägst"),
           "schlagen": ("schlage", "schlägst"), "tun": ("tu", "tust"), "seien": ("sei", "seist"),
           "haben": ("habe", "hast"), "sind": ("sei", "bist"), "werden": ("werde", "wirst")}
_PREFIX = "ab|an|auf|aus|be|bei|durch|ein|ent|er|fern|fest|fort|frei|heran|heraus|herunter|hinein|hoch|mit|nach|über|um|unter|ver|vor|weg|weiter|wieder|zu|zurück"
_STRONG_RE = re.compile(rf"^((?:{_PREFIX})*)({'|'.join(_STRONG)})$")
_MODAL = {"können": "kannst", "möchten": "möchtest", "wollen": "willst", "sollten": "solltest", "sollen": "sollst",
          "müssen": "musst", "dürfen": "darfst", "könnten": "könntest", "müssten": "müsstest", "würden": "würdest"}
_VERB = r"[A-Za-zÄÖÜäöüß]+(?:en|ern|eln|tun)"
_AND = r"(?:und|oder)"


def _imperative(verb: str) -> str:
    low = verb.lower()
    m = _STRONG_RE.match(low)
    if m:
        out = m[1] + _STRONG[m[2]][0]
    elif low.endswith("eln"):
        out = low[:-3] + "le"               # wechseln → wechsle
    elif low.endswith("ern"):
        out = low[:-1] + "e"                # verringern → verringere
    else:
        out = low[:-1]                      # prüfen → prüfe
    return out[0].upper() + out[1:] if verb[0].isupper() else out


def _second(verb: str) -> str:
    if verb in _MODAL:
        return _MODAL[verb]
    m = _STRONG_RE.match(verb)
    if m:
        return m[1] + _STRONG[m[2]][1]
    if verb.endswith(("eln", "ern")):
        return verb[:-1] + "st"
    stem = verb[:-2]
    if stem.endswith(("s", "ß", "z", "x")):
        return stem + "t"                   # fortsetzen → fortsetzt
    if stem.endswith(("d", "t")) or re.search(r"[^aeiouäöülrhmn][mn]$", stem):
        return stem + "est"                 # starten → startest, öffnen → öffnest
    return stem + "st"


def _clause(m: re.Match) -> str:
    """bevor Sie den Druck starten → bevor du den Druck startest. Verbs stand at the end and before und, oder and a slash."""
    body = re.sub(r"\bsich\b", "dich", m[2])
    body = re.sub(rf"\b([a-zäöüß]+(?:en|ern|eln|tun)|sind)(?=$|/| {_AND} )", lambda v: _second(v[1]), body)
    return f"{m[1]} du{body}"


_CLAUSE = re.compile(r"\b((?:[Bb]evor|[Ww]enn|[Nn]achdem|[Ww]ährend|[Ff]alls|[Ss]obald|[Ss]odass|[Dd]ass|[Dd]amit|[Oo]b|[Ii]ndem|[Ss]olange|[Bb]is|[Ww]ie|[Ww]as))"
                     r" Sie\b((?:[^.,;:!?()]|\.(?=\S))*)")
_MODAL_RE = "|".join(_MODAL)
_STATES = re.compile(r"(?<![Bb]itte )(?<!und )(?<!oder )\b(finden|(?:[Hh]ab|[Ee]rhalt|[Bb]enötig|[Bb]rauch|[Ee]rkenn|[Ee]rreich)en) Sie\b")
_YOUR = re.compile(r"\bIhr(e[mnrs]?)?\b")
_FORMAL = re.compile(r"\b(?:Sie|Ihnen|Ihr(?:e[mnrs]?)?)\b")


@lru_cache(maxsize=4096)
def du(text: str) -> str:
    """The German text with "du" instead of "Sie"."""
    if not _FORMAL.search(text):
        return text
    t = re.sub(r"\b([Uu]m|[Ff]ür|[Oo]hne|[Aa]n|[Aa]uf) Sie\b", r"\1 dich", text)
    t = re.sub(rf"\b({_MODAL_RE}) Sie\b", lambda m: _MODAL[m[1]] + " du", t)
    t = re.sub(rf"\b({_MODAL_RE.title()}) Sie\b", lambda m: _MODAL[m[1].lower()].capitalize() + " du", t)
    t = re.sub(rf"(^|[.!?:] )Sie ({_MODAL_RE})\b(?=[^.!?]*en\b)", lambda m: f"{m[1]}Du {_MODAL[m[2]]}", t)
    t = re.sub(rf"\bSie ({_MODAL_RE})\b", lambda m: m[0] if re.search(r"(?:^|[.!?:] )$", t[:m.start()]) else "du " + _MODAL[m[1]], t)
    t = _CLAUSE.sub(_clause, t)
    # nothing to do, but a statement: Weitere Details finden Sie im Wiki → findest du; Haben Sie …? → Hast du …?
    t = _STATES.sub(lambda m: (_second(m[1].lower()).capitalize() if m[1][0].isupper() else _second(m[1])) + " du", t)
    # brechen Sie den Druck ab, reinigen die Düse oder passen Sie … an: the one in the middle belongs to it
    t = re.sub(rf"(?<=, )({_VERB})(?= (?:den|die|das) [^.,;]* {_AND} {_VERB} Sie\b)", lambda m: _imperative(m[1]), t)
    # prüfen und reinigen Sie → prüfe und reinige; wenden Sie sich → wende dich
    t = re.sub(rf"((?:(?:(?<=^)|(?<=[Bb]itte )|(?<=[.,;:!?] )|(?<=\()){_VERB} {_AND} )?)\b({_VERB}) Sie\b( sich\b)?",
               lambda m: re.sub(_VERB, lambda v: _imperative(v[0]), m[1]) + _imperative(m[2]) + (" dich" if m[3] else ""), t)
    t = _YOUR.sub(lambda m: ("Dein" if re.search(r"(?:^|[.!?] )$", t[:m.start()]) else "dein") + (m[1] or ""), t)
    return re.sub(r"\bIhnen\b", "dir", t)
