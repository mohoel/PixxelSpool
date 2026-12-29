"""The update file of a printer goes onto its card unchanged, and PixxelSpool deletes only the one it put there. A broken copy never stays
there as if it were whole, and nothing is started on the printer meanwhile."""
import ftplib
import io
import time
import types
import zipfile
from urllib.parse import quote
from helper import Client, begin, clear, done, ok, printer, step, unit, watcher
from filament_tool import bambu, fwfile, live, main, printerfiles
from filament_tool.api import printfiles

begin()
clear()
api = Client(main.app)
card, breaks, seen = {}, {"at": None, "delete": False, "login": False}, []


class Card:
    def __init__(self):
        if breaks["login"]:
            raise OSError("no route to host")

    def size(self, p):
        if p not in card:
            raise ftplib.error_perm("550 no such file")
        return len(card[p])

    def delete(self, p):
        if breaks["delete"]:
            raise ftplib.error_perm("550 not now")
        del card[p]

    def transfercmd(self, cmd):
        path = cmd.removeprefix("STOR ")
        card[path] = b""

        def sendall(b):
            seen.append((fwfile.about(P)["going"], P in printfiles.reprinting))
            if breaks["at"] is not None and len(card[path]) >= breaks["at"]:
                raise OSError("connection lost")
            card[path] += b
        return types.SimpleNamespace(sendall=sendall, settimeout=lambda s: None, unwrap=lambda: None, close=lambda: None)

    voidcmd = voidresp = quit = lambda self, *a: None


printerfiles._ftp = lambda cfg: Card()
p, w = printer(), watcher()
P = p.pid
live.printers[P] = p
bambu.get = lambda pid: {"id": pid, "serial": "03900A000000000", "ip": "", "code": ""}        # an A1
step(p, w, gcode_state="IDLE", ams=unit(bits="0"))
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("a.bin", bytes(range(256)) * 4000)
FILE, NAME = buf.getvalue(), "offline-ota-n2s_v01.09.00.00-20261201.zip"
URL = f"/api/printer/{P}/firmware"


def send(blob=FILE, name=NAME) -> tuple:
    r = api.post(f"{URL}?name={quote(name)}", data=blob)
    for _ in range(200):
        if P not in fwfile._going:
            break
        time.sleep(.02)
    return r.status_code, r.json().get("error"), api.get(URL).json()["file"]


card["/mine.zip"] = b"of the user"
code, err, f = send(name="offline-ota-n2s_v01.09.00.00-20261201 (1).zip")
ok("it is there, unchanged and under its own name", code == 200 and card.get("/" + NAME) == FILE and f == {"name": NAME, "version": "01.09.00.00", "size": len(FILE)}, (code, err, f))
ok("how far it is, and no print starts meanwhile", len(seen) > 2 and seen[0][0] == 0 and 0 < seen[-1][0] < 1 and all(b for _, b in seen) and P not in printfiles.reprinting, seen)
ok("no copy stays on the server", not list(main.db.DATA_DIR.glob("firmware-*.upload")))
for what, blob, name, want in (("unpacked", FILE, "update.bin", "Choose the ZIP file"), ("half a download", FILE[:3000], NAME, "damaged"), ("for another model", FILE, "offline-ota-c12_v01.11.00.00-1.zip", "another printer model"),
                               ("no version in its name", FILE, "holiday.zip", "the name Bambu Lab"), ("a strange name", FILE, "a\r\nDELE x.zip", "the name Bambu Lab"), ("nothing", b"", NAME, "No file")):
    code, err, f = send(blob, name)
    ok(f"turned down: {what}", code == 409 and want in (err or "") and f["name"] == NAME, (code, err))
new = NAME.replace("09", "10")
code, err, f = send(name=new)
ok("a newer one takes the place of the one before", set(card) == {"/mine.zip", "/" + new} and f["name"] == new, list(card))

p.raw["info"] = {"module": [{"name": "ota", "sw_ver": "01.10.00.00"}]}
for name in (NAME, new):
    code, err, f = send(name=name)
    ok("turned down: not newer than the one on the printer", code == 409 and "already has 01.10.00.00" in err and f["name"] == new, (name, code, err))
p.raw["info"] = {"module": [{"name": "ota", "sw_ver": "01.08.00.00"}]}
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:        # a real one has a few hundred MB, more than any other upload may have
    z.writestr("a.bin", bytes(range(256)) * 40000)
BIG = buf.getvalue()
for head in ({}, {"content-length": str(len(BIG))}, {"content-length": str(fwfile.MOST)}):
    r = api.post(f"{URL}?name={NAME}", data=BIG, headers={"content-type": "application/octet-stream", **head})
    while P in fwfile._going:
        time.sleep(.02)
    ok("a large file arrives whole", r.status_code == 200 and card.get("/" + NAME) == BIG, (r.status_code, r.text[:80]))
r = api.post(f"{URL}?name={NAME}", data=BIG, headers={"content-type": "application/octet-stream", "content-length": str(fwfile.MOST + 1)})
ok("there is an end to it", r.status_code == 413, r.status_code)

breaks["at"] = 1
breaks["at"] = 1
code, err, f = send()
ok("the connection breaks: said, and no half file stays", f == {"error": fwfile.NOT_THERE} and set(card) == {"/mine.zip"}, (f, list(card)))
breaks["delete"] = True
code, err, f = send()
ok("it cannot be taken away either: known as incomplete", f.get("part") and f.get("error") and "/" + NAME in card, f)
r = api.delete(URL)
ok("not deleted: said and still known", r.status_code == 409 and api.get(URL).json()["file"]["part"], r.text)
breaks.update(at=None, delete=False)
r = api.delete(URL)
ok("then deleted", r.status_code == 200 and r.json() == {"file": None} and set(card) == {"/mine.zip"}, (r.text, list(card)))

send()
card["/" + NAME] = b"another one"
api.delete(URL)
ok("somebody put another file there: it stays", card.get("/" + NAME) == b"another one" and api.get(URL).json()["file"] is None)
del card["/" + NAME]
send()
del card["/" + NAME]
ok("gone already", api.delete(URL).status_code == 200 and api.get(URL).json()["file"] is None)
breaks["login"] = True
code, err, f = send()
ok("no card, no way to it", f == {"error": fwfile.NOT_THERE}, f)
breaks["login"] = False
step(p, w, gcode_state="RUNNING", mc_percent=5)
code, err, f = send()
ok("not while it prints", code == 409 and "still printing" in err and "/" + NAME not in card, (code, err))
step(p, w, gcode_state="FINISH", mc_percent=100, upgrade_state={"dis_state": 2, "progress": "20"})
code, err, f = send()
ok("nor while it installs", code == 409, (code, err))
ok("nor on one that is not there", api.post(f"/api/printer/nobody/firmware?name={NAME}", data=FILE).status_code == 409)
done()
