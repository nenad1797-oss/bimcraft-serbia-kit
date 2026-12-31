"""Open BIMobject.com in your default browser (silently auto-starting the converter bridge)."""
__title__ = "RS Asset Browser"

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path


def _check_bridge(port):
    url = "http://127.0.0.1:%d/health" % port
    try:
        with urllib.request.urlopen(url, timeout=0.8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if data.get("ok") else None
    except Exception:
        return None


def _find_kit_root():
    candidates = []
    env_dir = os.environ.get("BIMCRAFT_SERBIA_KIT")
    if env_dir:
        candidates.append(Path(env_dir.strip()))
    try:
        here = Path(__file__).resolve().parent
        marker = here.parent / "serbia_kit_root.txt"
        if marker.is_file():
            candidates.append(Path(marker.read_text(encoding="utf-8").strip()))
        candidates.append(here.parent)
    except NameError:
        pass
    candidates.append(Path.cwd())
    for root in candidates:
        if (root / "asset-bridge" / "server.py").is_file():
            return root
    return None


def _start_bridge(kit_root, port):
    server_py = kit_root / "asset-bridge" / "server.py"
    python_exe = sys.executable or "python"
    kwargs = {
        "cwd": str(kit_root),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000 | 0x00000008
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([python_exe, str(server_py), "--port", str(port)], **kwargs)
    except Exception:
        return None

    for _ in range(10):
        time.sleep(0.25)
        health = _check_bridge(port)
        if health is not None:
            return health
    return None


def main(
    search_query: str = "",
    bridge_port: int = 41735,
    auto_start_bridge: bool = True,
):
    """Open BIMobject.com and ensure the silent local converter bridge is running.

    search_query: optional keyword to search on BIMobject (e.g. 'toilet', 'chair', 'sofa')
    bridge_port: local port where asset-bridge/server.py listens
    auto_start_bridge: automatically start the silent background bridge if offline
    """
    port = int(bridge_port)
    health = _check_bridge(port)
    started_now = False

    if health is None and auto_start_bridge:
        kit_root = _find_kit_root()
        if kit_root is not None:
            health = _start_bridge(kit_root, port)
            started_now = health is not None

    q = search_query.strip()
    if q:
        url = "https://www.bimobject.com/en/product?freetext=" + urllib.parse.quote_plus(q)
    else:
        url = "https://www.bimobject.com/en/product"
    webbrowser.open(url)
    print("Opened:", url)

    if health is None:
        print("NOTE: Silent converter bridge is offline on 127.0.0.1:%d." % port)
        print("Start it with start_asset_bridge.bat or: python asset-bridge/server.py")
        return "Opened BIMobject.com. Bridge offline."

    convs = health.get("converters") or []
    rvtio_ready = any(c.get("name") == "rvtio" and c.get("available") for c in convs)
    conv_msg = "RvtIO ready" if rvtio_ready else "direct only"
    if started_now:
        print("Auto-started silent converter bridge on 127.0.0.1:%d (%s)." % (port, conv_msg))
    return "Opened BIMobject.com. Bridge online (%s)." % conv_msg
