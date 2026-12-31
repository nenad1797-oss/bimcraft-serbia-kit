#!/usr/bin/env python3
"""Silent headless local HTTP bridge between browser-addon/, converters, and BIMCraft.

Listens strictly on 127.0.0.1:41735 (stdlib only, no API keys, no external telemetry).
Uses a local staging folder solely to unzip archives and run converters (.rfa/.stl/.dae/.ply).
To keep an imported asset permanently across projects, select it in BIMCraft and run RS Save Asset.

Usage:
    python asset-bridge/server.py
    python asset-bridge/server.py --port 41735
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cache_manager import CacheManager
from converters import get_available_converter, list_converters
from converters.bonsai_helper import find_blender, open_in_bonsai
from mcp_client import find_bimcraft_cli, push_asset_to_bimcraft, reload_mesh_in_bimcraft

VERSION = "2.0.0"
DEFAULT_PORT = 41735
CACHE_DIR = HERE.parent / "assets_bimobject"


class BridgeState:
    def __init__(self, cache_dir: Path, bimcraft_port: Optional[int] = None) -> None:
        self.cache = CacheManager(cache_dir)
        self.bimcraft_port = bimcraft_port


def _run_converter(src: Path, out_dir: Path, ext: str, preferred_output: str):
    conv = get_available_converter(ext)
    if conv is None:
        return None, None
    try:
        res = conv.convert(src, out_dir, preferred_output=preferred_output)
    except TypeError:
        res = conv.convert(src, out_dir)
    return conv, res


def make_handler(state: BridgeState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            print(f"[asset-bridge] {format % args}")

        def _cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/health":
                cli = find_bimcraft_cli()
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "version": VERSION,
                    "bimcraft_cli": str(cli) if cli else None,
                    "blender": find_blender(),
                    "converters": list_converters(),
                    "cache_count": len(state.cache.list_items()),
                })
                return
            if path == "/api/cache":
                self._send_json(HTTPStatus.OK, {"ok": True, "items": state.cache.list_items()})
                return
            if path == "/" or path == "/index.html":
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "service": "bimcraft-serbia-asset-bridge",
                    "version": VERSION,
                    "note": "Headless local bridge. Use BIMobject in your browser and RS Save Asset / RS Load Asset inside BIMCraft.",
                })
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid JSON: {exc}"})
                return

            if path == "/api/import":
                self._handle_import(body)
                return
            if path == "/api/convert":
                self._handle_convert(body)
                return
            if path == "/api/bonsai":
                self._handle_bonsai(body)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

        def _handle_convert(self, body: Dict[str, Any]) -> None:
            cache_id = str(body.get("cache_id") or "")
            output_format = str(body.get("output_format") or "glb").lower().lstrip(".")
            record = state.cache.get_item(cache_id)
            if not record:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Staging item not found: {cache_id}"})
                return
            ext = str(record["original_format"]).lower()
            src = Path(record.get("bim_file") or record["cached_file"])
            out_dir = Path(record["asset_dir"]) / "converted" if record.get("asset_dir") else src.parent / "converted"
            conv, res = _run_converter(src, out_dir, ext, output_format)
            if conv is None or res is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {
                    "ok": False,
                    "error": f"No converter available for .{ext} (install RvtIO: dotnet tool install --global RvtIO.Cli).",
                })
                return
            if not res.ok or res.output_path is None:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": res.message})
                return
            updated = state.cache.update_conversion(record["id"], res.output_path, res.output_format)
            self._send_json(HTTPStatus.OK, {
                "ok": True,
                "converter": conv.name,
                "item": updated or record,
                "message": res.message,
            })

        def _handle_import(self, body: Dict[str, Any]) -> None:
            role = str(body.get("role") or "bim").lower()
            send_to_bimcraft = bool(body.get("send_to_bimcraft", role == "bim"))
            rfa_output_format = str(body.get("rfa_output_format") or "glb").lower().lstrip(".")
            asset_slug = str(body.get("asset_slug") or "")
            cache_id = body.get("cache_id")

            if cache_id:
                record = state.cache.get_item(str(cache_id))
                if not record:
                    self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Staging item not found: {cache_id}"})
                    return
            else:
                brand = str(body.get("brand") or "Generic")
                product_name = str(body.get("product_name") or "Asset")
                source_url = str(body.get("source_url") or "")
                fmt = str(body.get("format") or "").lower().lstrip(".")
                local_path = body.get("local_path")
                file_b64 = body.get("file_base64")
                filename = str(body.get("filename") or f"{product_name}.{fmt or 'bin'}")

                if local_path:
                    src = Path(str(local_path))
                    if not src.is_file():
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"File not found: {src}"})
                        return
                    record = state.cache.store_file(
                        src, brand, product_name, source_url, fmt or src.suffix, role=role, asset_slug=asset_slug
                    )
                elif file_b64:
                    try:
                        raw = base64.b64decode(file_b64)
                    except Exception as exc:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid base64: {exc}"})
                        return
                    if not fmt:
                        fmt = Path(filename).suffix.lower().lstrip(".")
                    record = state.cache.store_bytes(
                        raw, filename, brand, product_name, source_url, fmt, role=role, asset_slug=asset_slug
                    )
                else:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "Provide cache_id, local_path, or file_base64."},
                    )
                    return

            if role in ("render_3d", "ies", "textures"):
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "cached": True,
                    "sent": False,
                    "role": role,
                    "item": record,
                    "message": f"Saved companion [{role}] into assets_bimobject/{record['brand']}/{record['product_name']}/",
                })
                return

            orig_ext = str(record["original_format"]).lower()
            if orig_ext in ("zip", "ifczip"):
                self._send_json(HTTPStatus.OK, {
                    "ok": False,
                    "cached": True,
                    "sent": False,
                    "item": record,
                    "error": record.get("archive_note") or "Archive contained no supported BIM/3D file.",
                })
                return

            is_rfa = orig_ext in ("rfa", "rvt")
            needs_mesh_conv = orig_ext in ("stl", "ply", "dae", "3mf", "off")
            is_converted = is_rfa or needs_mesh_conv
            target_path = Path(record["converted_file"] or record["cached_file"])
            target_fmt = str(record["converted_format"] or orig_ext)

            conv_note = ""
            if record.get("archive_note"):
                conv_note += f" [{record['archive_note']}]"
            if (is_rfa and (not record.get("converted_file") or record.get("converted_format") != rfa_output_format)) or (needs_mesh_conv and not record.get("converted_file")):
                pref = rfa_output_format if is_rfa else "glb"
                conv_out = Path(record["asset_dir"]) / "converted" if record.get("asset_dir") else Path(record["cached_file"]).parent / "converted"
                conv, res = _run_converter(
                    Path(record["cached_file"]),
                    conv_out,
                    orig_ext,
                    pref,
                )
                if conv is None or res is None:
                    self._send_json(HTTPStatus.OK, {
                        "ok": True,
                        "cached": True,
                        "sent": False,
                        "item": record,
                        "message": f"Staged .{orig_ext} file {record['badge']}, but no converter is installed for .{orig_ext}.",
                    })
                    return
                if not res.ok or res.output_path is None:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {
                        "ok": False,
                        "cached": True,
                        "item": record,
                        "error": res.message,
                    })
                    return
                updated = state.cache.update_conversion(record["id"], res.output_path, res.output_format)
                record = updated or record
                target_path = res.output_path
                target_fmt = res.output_format
                conv_note += f" ({res.message})"

            if not send_to_bimcraft:
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "cached": True,
                    "sent": False,
                    "item": record,
                    "message": f"Staged {record['brand']} — {record['product_name']} {record['badge']}{conv_note}",
                })
                return

            try:
                mcp_res = push_asset_to_bimcraft(
                    file_path=target_path,
                    fmt=target_fmt,
                    brand=record["brand"],
                    product_name=record["product_name"],
                    source_url=record.get("source_url", ""),
                    is_converted_rfa=is_converted,
                    port=state.bimcraft_port,
                )
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "cached": True,
                    "sent": True,
                    "item": record,
                    "bimcraft": mcp_res,
                    "message": f"Imported {record['brand']} — {record['product_name']} {record['badge']}{conv_note}",
                })
            except Exception as exc:
                self._send_json(HTTPStatus.OK, {
                    "ok": True,
                    "cached": True,
                    "sent": False,
                    "item": record,
                    "message": f"Staged locally {record['badge']}{conv_note}, but could not send to BIMCraft window: {exc}",
                })

        def _handle_bonsai(self, body: Dict[str, Any]) -> None:
            cache_id = str(body.get("cache_id") or "")
            action = str(body.get("action") or "open")
            record = state.cache.get_item(cache_id)
            if not record:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Staging item not found: {cache_id}"})
                return
            target = Path(record.get("converted_file") or record["cached_file"])
            if action == "reload":
                try:
                    res = reload_mesh_in_bimcraft(target, port=state.bimcraft_port)
                    self._send_json(HTTPStatus.OK, {"ok": True, "message": f"Reloaded {target.name} in BIMCraft.", "result": res})
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": str(exc)})
                return
            res = open_in_bonsai(target)
            code = HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_REQUEST
            self._send_json(code, res)

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="BIMCraft Serbia Kit headless local asset bridge")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local port (default 41735)")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR, help="Staging directory for archives/conversions")
    parser.add_argument("--bimcraft-port", type=int, default=None, help="Optional BIMCraft --control port")
    args = parser.parse_args()

    state = BridgeState(cache_dir=args.cache_dir, bimcraft_port=args.bimcraft_port)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state))
    print(f"BIMCraft Serbia Kit headless asset-bridge v{VERSION} listening on http://127.0.0.1:{args.port}/")
    print(f"Staging directory: {args.cache_dir}")
    print(f"Converters: {json.dumps(list_converters())}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down asset-bridge.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
