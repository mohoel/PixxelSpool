"""The picture of the print in Home Assistant shows the colors it is really printed in, not those of the file."""
import struct
import zlib
from helper import Client, begin, done, ok, printer, step, tray, unit, watcher
from filament_tool import dye, main, stats
from filament_tool.api import hass

begin()


def png(rgb, n=8):
    raw = b"".join(b"\0" + bytes(rgb) * n for _ in range(n))
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw)) + part(b"IEND", b"")


p, w = printer(weights={"AMS 1 · Slot 1": 50}), watcher()
AMS = unit({**tray(0), "tray_color": "FF0000FF"}, {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")
step(p, w, gcode_state="IDLE", ams=AMS)
step(p, w, gcode_state="RUNNING", mc_percent=5, ams_mapping=[0], subtask_name="x", task_id="5", subtask_id="5")
stats.save_thumb("5", "x", png((26, 26, 26)))
web = Client(main.app)
get = lambda: web.get("/api/ha/picture?printer=t1").content
p.state["weights_fils"] = {"AMS 1 · Slot 1": [[1, "#FF0000"]]}
key = hass._ha_dyed("t1", hass._ha_picture("t1"))[0]
ok("the colors of the file: as it is", get() == png((26, 26, 26)))
p.state["weights_fils"] = {"AMS 1 · Slot 1": [[1, "#000000"]]}
pic = get()
w_, h, bpp, px = dye._decode(pic)
ok("black in the file, red in the slot: red", px[0] > 60 and px[0] > 2 * px[1], tuple(px[:3]))
ok("... and Home Assistant hears of another picture", hass._ha_dyed("t1", hass._ha_picture("t1"))[0] != key)
step(p, w, gcode_state="FINISH", mc_percent=100)
step(p, w, ams=unit({**tray(0), "tray_color": "00FF00FF"}, {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1"))
ok("over, another spool in the slot: still the one it was printed from", get() == pic)
done()
