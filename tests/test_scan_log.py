"""The log says of every scan which reader it was and what came out, without the serial number of the tag, and when the NFC module of a
wireless reader drops out."""
import logging

from helper import Client, begin, done, ok

begin()
from filament_tool import db, wireless_reader
from filament_tool.main import app

lines = []


class Keep(logging.Handler):
    def emit(self, r):
        if r.name in ("scan", "wreader"):
            lines.append(r.getMessage())


logging.getLogger().addHandler(Keep())
logging.getLogger("scan").setLevel(logging.INFO)
logging.getLogger("wreader").setLevel(logging.INFO)
c = Client(app)
got = lambda: [lines.pop(0) for _ in range(len(lines))]
v, pid = db.connect().execute("SELECT variant_id, id FROM products WHERE variant_id IS NOT NULL LIMIT 1").fetchone()
T = {"uid": "AABBCC01", "tray_uid": "5" * 32, "variant_id": v, "material_id": "GFA00", "detailed_type": "PLA Basic", "color_rgba": "FF0000FF"}
c.post("/api/simulate", json=T)
a = got()
ok("a new spool", a == [f"USB reader: new, {v} PLA Basic #FF0000"], a)
s = c.post("/api/spools", json={"tag": T, "product_id": pid, "auto": "slot"}).json()
got()
c.post("/api/simulate", json=T)
a = got()
ok("a known one with its number and slot", a == [f"USB reader: known, {v} PLA Basic #FF0000, spool {s['id']}, slot {s['slot_id']}"], a)
c.post("/api/batch/start")
for _ in range(2):
    c.post("/api/simulate", json=T)
a = got()
ok("storing several: scanned twice", len(a) == 2 and "(storing several): known" in a[0] and "on the list already" in a[1], a)
c.post("/api/batch/cancel")
c.post("/api/simulate", json={"uid": "04A1B2C3D4E5F6", "tray_uid": "NFC-04A1B2C3D4E5F6", "plain": True})
a = got()
ok("a sticker", a == ["USB reader: plain, sticker"], a)

r = wireless_reader.pair(wireless_reader.new_code()["code"], "Desk")
got()
say = lambda **k: c.request("POST", "/api/wreader/hello", {"fw": "0.5.7", "nfc": True, **k}, {"Authorization": "Bearer " + r["token"]})
for k in ({}, {"shaky": True}, {"shaky": True}, {"nfc": False}, {}):
    say(**k)
a = got()
ok("the NFC module: once per change", len(a) == 3 and "dropouts" in a[0] and "does not answer" in a[1] and "again" in a[2] and all(x.startswith("Desk") for x in a), a)
ok("no serial number in any line", not any("5" * 8 in x or "04A1B2" in x or "AABBCC01" in x for x in a))
done()
