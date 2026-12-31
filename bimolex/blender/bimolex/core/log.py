"""Timestamped logger writing to %TEMP%/bmx_blender.log."""

import datetime
import os
import tempfile

LOG_PATH = os.path.join(tempfile.gettempdir(), "bmx_blender.log")


def log(msg):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = "[%s] %s" % (ts, msg)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print("[Bimolex]", msg)
