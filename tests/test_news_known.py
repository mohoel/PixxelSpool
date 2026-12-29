"""What's new: a topic that was shown is known on every device. From then on it stands small at the end, and a window with nothing
else does not open by itself (a second device, a beta before the release)."""
from helper import Client, begin, done, ok

begin()
from filament_tool import news, settings, updater  # noqa: E402
from filament_tool.main import app  # noqa: E402
from filament_tool.api import system  # noqa: E402

c = Client(app)
now = {"v": "1.5.1"}
facts = system._news_facts
system._news_facts = lambda *a: {**facts(*a), "version": now["v"], "facts": {"printer", "control", "reader", "counting"}}
updater.local_notes = lambda since: "" if since and updater._ver(since) >= updater._ver(now["v"]) else "- changes"
TILES = {n["id"]: [t["title"] for t in n["tiles"]] for n in news.NEWS if n.get("release")}
OWN = [t["title"] for n in news.NEWS if n["id"] == "1.5.1" for t in n["tiles"] if not t.get("below")]


def fresh(prev="1.5.0", first="", **k):
    settings._store({**settings.load(), "setup_done": True, "prev_version": prev, "first_version": first, "news_topics": None, "count_installs": False, "news_seen": ["advanced-control"], **k})
    news.start()


ask = lambda since="", show="": c.get(f"/api/news?since={since}&show={show}&page={now['v']}").json()
parts = lambda r: ([t["title"] for t in (r["item"] or {}).get("tiles", []) if not t.get("known")], [t["title"] for t in (r["item"] or {}).get("tiles", []) if t.get("known")])
close = lambda r: c.request("POST", "/api/news/seen", {"id": r["item"]["id"], "topics": [t["title"] for t in r["item"]["tiles"]]}).status_code == 200

fresh()
ok("updated from 1.5.0: only what is new, all of it large", parts(ask("1.5.0")) == (OWN, []), parts(ask("1.5.0")))
new, old = parts(ask(show="latest"))
ok("opened by hand: what 1.5.0 brought is known", new == OWN and "Live in 3D" in old and "A new design" in old, (new, old))
ok("a device that was off for long: the same", parts(ask("1.4.1"))[0] == OWN and "Live in 3D" in parts(ask("1.4.1"))[1], parts(ask("1.4.1")))
ok("closed", close(ask("1.5.0")))
r = ask("1.5.0")
ok("the second device: no window, and no plain changelog in its place", r["item"] is None and not r["notes"] and r["version"] == "1.5.1", r)
ok("... nor on the one that was off for long, whose old topics nobody closed here", ask("1.4.1")["item"] is None, parts(ask("1.4.1")))
ok("by hand it is as large as before", parts(ask(show="latest"))[0] == OWN)

fresh(prev="1.4.1")
new, old = parts(ask("1.4.1"))
ok("1.5.0 left out: its topics are new, too", set(OWN) < set(new) and "Live in 3D" in new and not old, (new, old))
ok("... by hand, too, but not what it had before", "Live in 3D" in parts(ask(show="latest"))[0] and "PixxelScale neo" in parts(ask(show="latest"))[1], parts(ask(show="latest")))
ok("without closing nothing is known", parts(ask("1.4.1"))[0] == new)

# a beta, then the finished version with one more topic
fresh()
close(ask("1.5.0"))
rel = next(n for n in news.NEWS if n["id"] == "1.5.1")
ok("a beta before: nothing again", ask("1.5.1-beta.1")["item"] is None, ask("1.5.1-beta.1"))
rel["tiles"].append({"icon": "star", "title": "Brand new", "text": "x"})
r = ask("1.5.1-beta.1")
ok("one topic more: only this one is new", parts(r) == (["Brand new"], OWN), parts(r))
rel["tiles"].pop()

# a new installation: nothing was shown yet
fresh(prev="", first="1.5.1")
ok("a new installation: everything by hand, nothing by itself", not parts(ask(show="latest"))[1] and ask("")["item"] is None, parts(ask(show="latest")))

# what comes in: only titles that exist
fresh()
before = settings.load()["news_topics"]
c.request("POST", "/api/news/seen", {"id": "1.5.1", "topics": ["Medals", "nonsense", 7, None, {}]})
ok("only known titles are kept", set(settings.load()["news_topics"]) == set(before) | {"Medals"}, settings.load()["news_topics"])
settings._store({**settings.load(), "news_topics": "odd"})
ok("an odd value of a backup does no harm", parts(ask("1.5.0"))[0] == OWN)
ok("every topic has a name of its own within its release", all(len(t) == len(set(t)) for t in TILES.values()), [i for i, t in TILES.items() if len(t) != len(set(t))])
done()
