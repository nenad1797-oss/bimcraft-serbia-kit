"""BIMCraft CLI wrapper and .bimc JSON metadata parser."""

import gzip
import json
import os
import shutil
import subprocess
from pathlib import Path

from ..core.log import log
from ..settings import addon_prefs

DEFAULT_CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BIMCraft" / "bimcraft-cli.exe"
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_bimcraft_cli(prefs=None):
    if prefs is None:
        prefs = addon_prefs()
    if prefs is not None and getattr(prefs, "bimcraft_cli", ""):
        cand = Path(prefs.bimcraft_cli)
        if cand.is_file():
            return cand
    env_cli = os.environ.get("BIMCRAFT_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    which = shutil.which("bimcraft-cli")
    if which:
        return Path(which)
    if DEFAULT_CLI.is_file():
        return DEFAULT_CLI
    return None


def export_bimc_to_glb(bimc_path, out_glb, cli_path=None):
    cli = Path(cli_path) if cli_path else find_bimcraft_cli()
    if cli is None or not cli.is_file():
        raise RuntimeError(
            "bimcraft-cli not found. Install BIMCraft or set its path in Bimolex Add-on Preferences."
        )
    cmd = [str(cli), "convert", str(bimc_path), str(out_glb)]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        creationflags=_CREATION_FLAGS,
    )
    if proc.returncode != 0 or not Path(out_glb).is_file():
        err = (proc.stderr or proc.stdout).strip()[:400]
        raise RuntimeError("bimcraft-cli convert failed (rc=%d): %s" % (proc.returncode, err))
    log("Converted %s -> %s (%d bytes)" % (bimc_path, out_glb, Path(out_glb).stat().st_size))
    return Path(out_glb)


def _read_bimc_json(bimc_path):
    raw = Path(bimc_path).read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def material_hex_key(mat_def):
    """Build BIMCraft's exact GLB material name: '#rrggbb' or '#rrggbb N% clear'."""
    col = mat_def.get("color") or [200, 200, 200]
    if len(col) < 3:
        col = [200, 200, 200]
    vals = []
    for c in col[:3]:
        fv = float(c)
        if 0.0 <= fv <= 1.0 and isinstance(c, float):
            vals.append(max(0, min(255, int(round(fv * 255.0)))))
        else:
            vals.append(max(0, min(255, int(round(fv)))))
    hx = "#%02x%02x%02x" % (vals[0], vals[1], vals[2])
    transp = int(round(float(mat_def.get("transparency") or 0)))
    if transp > 0:
        return "%s %d%% clear" % (hx, transp)
    return hx


def _is_glass_name(name, transp):
    low = (name or "").lower()
    if any(ex in low for ex in ("parna brana", "hidroizolacija", "folija", "membrane", "vazdusni", "vazduh")):
        return False
    if any(k in low for k in ("glass", "staklo", "glaz", "glazing")):
        return True
    return transp >= 50


def parse_bimc_metadata(bimc_path):
    """Parse levels, materials (by GLB hex name), elements (by ID), and roof top-layer hexes."""
    data = _read_bimc_json(bimc_path)
    project_name = str(data.get("name") or Path(bimc_path).stem)

    # Build GUID -> {"kind", "name"} map from `library`
    guid_to_lib = {}
    lib = data.get("library")
    if isinstance(lib, dict):
        for entry in lib.values():
            if isinstance(entry, dict) and entry.get("guid"):
                guid_to_lib[str(entry["guid"])] = entry

    # Materials keyed by GLB hex string (e.g. "#ede9df", "#a8d4e6 70% clear")
    materials_by_hex = {}
    mat_defs = data.get("materials") or {}
    if isinstance(mat_defs, dict):
        for mat_name, mdef in mat_defs.items():
            if not isinstance(mdef, dict):
                continue
            hx = material_hex_key(mdef).lower()
            transp = int(round(float(mdef.get("transparency") or 0)))
            materials_by_hex.setdefault(hx, []).append({
                "name": str(mat_name),
                "transparency": transp,
                "is_glass": _is_glass_name(mat_name, transp),
            })

    # Levels sorted lowest -> highest elevation
    raw_elems = data.get("elements") or {}
    levels = []
    if isinstance(raw_elems, dict):
        for eid, el in raw_elems.items():
            if isinstance(el, dict) and el.get("category") == "level":
                levels.append({
                    "id": str(eid),
                    "guid": str(el.get("guid") or eid),
                    "name": str(el.get("name") or ("Level " + str(eid))),
                    "elevation_m": float(el.get("elevation") or 0.0) / 1000.0,
                })
    levels.sort(key=lambda lv: lv["elevation_m"])
    level_by_guid = {}
    for idx, lv in enumerate(levels):
        lv["index"] = idx
        level_by_guid[lv["guid"]] = lv

    # Resolve element GUID references -> host level for hosted doors/windows
    guid_to_elem = {}
    if isinstance(raw_elems, dict):
        for eid, el in raw_elems.items():
            if isinstance(el, dict) and el.get("guid"):
                guid_to_elem[str(el["guid"])] = (str(eid), el)

    elements_by_id = {}
    if isinstance(raw_elems, dict):
        for eid, el in raw_elems.items():
            if not isinstance(el, dict):
                continue
            cat = str(el.get("category") or "unknown").lower()
            lv_guid = el.get("level")
            if not lv_guid and el.get("host"):
                host_pair = guid_to_elem.get(str(el["host"]))
                if host_pair:
                    lv_guid = host_pair[1].get("level")
            lv_info = level_by_guid.get(str(lv_guid)) if lv_guid else None

            type_ref = str(el.get("type") or "")
            type_name = (guid_to_lib.get(type_ref) or {}).get("name") or type_ref
            fam_ref = str(el.get("family") or "")
            fam_name = (guid_to_lib.get(fam_ref) or {}).get("name") or fam_ref

            params = el.get("params") if isinstance(el.get("params"), dict) else {}
            elements_by_id[str(eid)] = {
                "id": str(eid),
                "guid": str(el.get("guid") or ""),
                "category": cat,
                "level_guid": lv_info["guid"] if lv_info else "",
                "level_name": lv_info["name"] if lv_info else "",
                "story_index": lv_info["index"] if lv_info else 0,
                "type_name": str(type_name),
                "family_name": str(fam_name),
                "params": params,
            }

    # Roof outermost (top) layer material + hex
    roof_top_materials = {}
    roof_types = (data.get("types") or {}).get("roof") or {}
    if isinstance(roof_types, dict):
        for rt_name, rt_def in roof_types.items():
            if not isinstance(rt_def, dict):
                continue
            layers = rt_def.get("layers") or []
            if not layers:
                continue
            top_layer = layers[0]
            mat_guid = str(top_layer.get("material") or "")
            mat_name = (guid_to_lib.get(mat_guid) or {}).get("name") or ""
            mdef = mat_defs.get(mat_name) if mat_name else None
            hx = material_hex_key(mdef).lower() if isinstance(mdef, dict) else ""
            roof_top_materials[str(rt_name)] = {"name": mat_name, "hex": hx}

    return {
        "project_name": project_name,
        "levels": levels,
        "materials_by_hex": materials_by_hex,
        "elements_by_id": elements_by_id,
        "roof_top_materials": roof_top_materials,
    }
