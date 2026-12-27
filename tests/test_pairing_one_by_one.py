"""Two devices paired right after each other: the second one was given the code the first had just used up, and its pairing failed."""
import threading

from helper import begin, done, ok

begin()
from filament_tool import wireless_reader as wr

used, got, save = wr.current_code(), [], wr._save
ok("asked again: the same code", wr.current_code() == used and wr.code_active())
second = threading.Thread(target=lambda: got.append(wr.current_code()))


def slowly(data):
    """The first device is saved, its code not cleared yet: now the second one asks for a code."""
    save(data)
    second.start()
    second.join(.3)


wr._save = slowly
wr.pair(used, dev="pixxelreader-1")
wr._save = save
second.join(5)
ok("it gets a code of its own", len(got) == 1 and wr.code_active() and got[0] == wr.current_code(), (used, got))
ok("and is paired with it", wr.pair(got[0], dev="pixxelreader-2")["token"] and len(wr._load()["readers"]) == 2)
wr.new_code()
ok("a new code on request", wr.code_active() and len(wr.current_code()) == 6)
done()
