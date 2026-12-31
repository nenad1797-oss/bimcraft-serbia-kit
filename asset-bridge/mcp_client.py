"""Stdlib-only stdio MCP client for pushing assets into an open BIMCraft window (`mcp --connect`)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BIMCraft" / "bimcraft-cli.exe"
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_bimcraft_cli() -> Optional[Path]:
    env_cli = os.environ.get("BIMCRAFT_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    which = shutil.which("bimcraft-cli")
    if which:
        return Path(which)
    if DEFAULT_CLI.is_file():
        return DEFAULT_CLI
    return None


class BimCraftMcpClient:
    """Short-lived JSON-RPC session over `bimcraft-cli mcp --connect`."""

    def __init__(self, cli_path: Optional[Path] = None, port: Optional[int] = None) -> None:
        self.cli_path = cli_path or find_bimcraft_cli()
        self.port = port
        self._proc: Optional[subprocess.Popen[str]] = None
        self._next_id = 1

    def __enter__(self) -> "BimCraftMcpClient":
        if self.cli_path is None:
            raise RuntimeError("bimcraft-cli not found. Set BIMCRAFT_CLI env var or install BIMCraft.")
        args = [str(self.cli_path), "mcp", "--connect"]
        if self.port is not None:
            args.append(str(self.port))
        self._proc = subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            creationflags=_CREATION_FLAGS,
        )
        self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "bimcraft-serbia-asset-bridge", "version": "1.0.0"},
        })
        self._notify("notifications/initialized", {})
        return self

    def __exit__(self, *_: object) -> None:
        if self._proc is not None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
                self._proc.wait(timeout=3)
            except Exception:
                self._proc.kill()
            self._proc = None

    def _notify(self, method: str, params: Dict[str, Any]) -> None:
        assert self._proc is not None and self._proc.stdin is not None
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        self._proc.stdin.write(json.dumps(msg) + "\n")
        self._proc.stdin.flush()

    def _rpc(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        assert self._proc is not None and self._proc.stdin is not None and self._proc.stdout is not None
        req_id = self._next_id
        self._next_id += 1
        msg = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        self._proc.stdin.write(json.dumps(msg) + "\n")
        self._proc.stdin.flush()

        line = self._proc.stdout.readline()
        if not line:
            stderr = self._proc.stderr.read().strip() if self._proc.stderr else ""
            raise RuntimeError(
                f"bimcraft-cli mcp --connect closed unexpectedly. "
                f"Ensure BIMCraft is open with File > Settings > Agents enabled. {stderr}"
            )
        resp = json.loads(line)
        if "error" in resp:
            raise RuntimeError(f"MCP error: {resp['error']}")
        return resp.get("result", {})

    def execute(self, command: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        result = self._rpc("tools/call", {
            "name": "execute",
            "arguments": {"command": command, "params": params or {}},
        })
        if result.get("isError"):
            text = "".join(c.get("text", "") for c in result.get("content", []))
            raise RuntimeError(f"BIMCraft command '{command}' refused: {text}")
        content = result.get("content") or []
        if content and content[0].get("type") == "text":
            try:
                return json.loads(content[0]["text"])
            except Exception:
                return {"raw": content[0]["text"]}
        return result


def build_conv_family_name(brand: str, product_name: str) -> str:
    safe_brand = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (brand or "Brand")).strip("_")
    safe_prod = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (product_name or "Asset")).strip("_")
    return f"[CONV] {safe_brand}_{safe_prod}"[:80]


def ensure_audit_parameters(client: BimCraftMcpClient) -> None:
    defs = [
        {"name": "Import_Source", "categories": ["component"], "kind": "text", "group": "identity-data"},
        {"name": "Verified", "categories": ["component"], "kind": "yesno", "group": "identity-data"},
        {"name": "Source_URL", "categories": ["component"], "kind": "text", "group": "identity-data"},
    ]
    for d in defs:
        try:
            client.execute("parameter", d)
        except RuntimeError:
            pass


def push_asset_to_bimcraft(
    file_path: Path,
    fmt: str,
    brand: str,
    product_name: str,
    source_url: str,
    is_converted_rfa: bool = False,
    at: Optional[List[float]] = None,
    port: Optional[int] = None,
) -> Dict[str, Any]:
    """Load an asset (.bimf/.glb/.gltf/.obj/.ifc) into the open BIMCraft window."""
    ext = fmt.lower().lstrip(".")
    place_at = at if at is not None else [0.0, 0.0]

    with BimCraftMcpClient(port=port) as client:
        ensure_audit_parameters(client)
        created_ids: List[int] = []
        created_families: List[str] = []

        if ext == "bimf":
            fam_resp = client.execute("family", {"path": file_path.as_posix(), "overwrite": "no"})
            fam_name = fam_resp.get("name") or file_path.stem
            comp_resp = client.execute("component", {"family": fam_name, "at": place_at})
            created_families.append(fam_name)
            if "id" in comp_resp:
                created_ids.append(int(comp_resp["id"]))
            import_source = "Native_BIMF"
            verified = True
        elif ext in ("glb", "gltf", "obj"):
            params: Dict[str, Any] = {"path": file_path.as_posix(), "at": place_at}
            if ext == "obj":
                params["units"] = "m"
                params["up"] = "y"
            resp = client.execute("import_mesh", params)
            created_ids = [int(i) for i in (resp.get("components") or [])]
            created_families = list(resp.get("families") or [])
            import_source = "Converted_RFA" if is_converted_rfa else f"Direct_{ext.upper()}"
            verified = not is_converted_rfa
        elif ext == "ifc":
            before_levels = (client.execute("elements", {"category": "level"}) or {}).get("elements") or []
            before_level_ids = {int(lv["id"]) for lv in before_levels if lv.get("id") is not None}
            target_level = (
                sorted(before_levels, key=lambda lv: float(lv.get("elevation") or 0.0))[0].get("name")
                if before_levels
                else None
            )

            resp = client.execute("insert", {"path": file_path.as_posix()})

            after_levels = (client.execute("elements", {"category": "level"}) or {}).get("elements") or []
            new_level_ids = [
                int(lv["id"])
                for lv in after_levels
                if lv.get("id") is not None and int(lv["id"]) not in before_level_ids
            ]
            new_level_set = set(new_level_ids)

            id_map = resp.get("ids") or {}
            created_ids = [int(v) for v in id_map.values() if int(v) not in new_level_set]
            created_families = [
                str(entry)[len("family: "):].strip()
                for entry in (resp.get("library") or [])
                if str(entry).startswith("family: ")
            ]

            if target_level and created_ids:
                try:
                    client.execute("modify", {"ids": created_ids, "level": target_level})
                except RuntimeError:
                    for cid in created_ids:
                        try:
                            client.execute("modify", {"id": cid, "level": target_level})
                        except RuntimeError:
                            pass

            if target_level and new_level_ids:
                try:
                    client.execute("delete", {"ids": new_level_ids})
                except RuntimeError:
                    pass

            import_source = "Converted_RFA" if is_converted_rfa else "Direct_IFC"
            verified = not is_converted_rfa
        elif ext == "dxf":
            resp = client.execute("import_cad", {"path": file_path.as_posix()})
            created_families = [file_path.stem]
            import_source = "Direct_DXF"
            verified = True
        else:
            raise ValueError(f"Unsupported format for direct BIMCraft import: .{ext}")

        if ext != "dxf" and not created_ids:
            raise RuntimeError(
                "BIMCraft imported 0 objects — the file contained no supported 3D geometry."
            )

        # Apply [CONV] prefix and unverified metadata for converted .rfa files
        final_families = list(created_families)
        if is_converted_rfa:
            conv_name = build_conv_family_name(brand, product_name)
            renamed: List[str] = []
            for idx, fam in enumerate(created_families):
                target = conv_name if idx == 0 else f"{conv_name}_{idx + 1}"
                try:
                    client.execute("rename", {"family": fam, "rename": target})
                    renamed.append(target)
                except RuntimeError:
                    renamed.append(fam)
            final_families = renamed

        for cid in created_ids:
            try:
                client.execute("modify", {
                    "id": cid,
                    "params": {
                        "Import_Source": import_source,
                        "Verified": verified,
                        "Source_URL": source_url or "",
                    },
                })
            except RuntimeError:
                pass

        return {
            "ok": True,
            "families": final_families,
            "component_ids": created_ids,
            "import_source": import_source,
            "verified": verified,
        }


def reload_mesh_in_bimcraft(file_path: Path, port: Optional[int] = None) -> Dict[str, Any]:
    """Call BIMCraft reload_mesh after manual Bonsai/Blender cleanup."""
    with BimCraftMcpClient(port=port) as client:
        resp = client.execute("reload_mesh", {"path": file_path.as_posix()})
        return {"ok": True, "result": resp}
