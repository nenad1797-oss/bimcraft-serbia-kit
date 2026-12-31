"""Load a single niche Serbian assembly from catalogs/niche_assemblies.json without duplicating levels."""
__title__ = "RS Load Niche Assembly"

import json
import os
from pathlib import Path
from typing import Literal

import bimcraft as bc


def _find_catalog_dir(override):
    candidates = []
    if override and override.strip():
        candidates.append(Path(override.strip()))
    env_dir = os.environ.get("BIMCRAFT_SERBIA_KIT")
    if env_dir:
        candidates.append(Path(env_dir) / "catalogs")
    try:
        here = Path(__file__).resolve().parent
        marker = here.parent / "serbia_kit_root.txt"
        if marker.is_file():
            candidates.append(Path(marker.read_text(encoding="utf-8").strip()) / "catalogs")
        candidates.append(here.parent / "catalogs")
    except NameError:
        pass
    candidates.append(Path.cwd() / "catalogs")

    for path in candidates:
        if (path / "niche_assemblies.json").is_file() and (path / "materials_rs.json").is_file():
            return path
    return None


def main(
    assembly_id: Literal["NW-01", "NW-02", "NW-03", "NW-04", "NR-01", "NR-02", "ALL"] = "NW-03",
    catalog_dir: str = "",
):
    """Add one niche Serbian wall or roof type (and its materials) into the open model.

    assembly_id: niche assembly ID from catalogs/niche_assemblies.json (or ALL)
    catalog_dir: optional path to bimcraft-serbia-kit/catalogs folder
    """
    cdir = _find_catalog_dir(catalog_dir)
    if cdir is None:
        return (
            "Could not locate catalogs/niche_assemblies.json. "
            "Pass catalog_dir or set BIMCRAFT_SERBIA_KIT to your bimcraft-serbia-kit folder."
        )

    mats_data = json.loads((cdir / "materials_rs.json").read_text(encoding="utf-8"))
    niche_data = json.loads((cdir / "niche_assemblies.json").read_text(encoding="utf-8"))
    mat_by_id = {m["id"]: m for m in mats_data.get("materials", [])}

    wanted = []
    for section, cat in (("walls", "wall"), ("floors", "floor"), ("roofs", "roof")):
        for asm in niche_data.get(section, []):
            if assembly_id == "ALL" or asm.get("id") == assembly_id:
                wanted.append((cat, asm))

    if not wanted:
        return "Assembly ID '%s' not found in niche_assemblies.json." % assembly_id

    info = bc.inspect() or {}
    existing_mats = set((info.get("materials") or {}).keys())

    try:
        bc.execute("parameter", {"name": "Thermal_Lambda", "categories": ["material"], "kind": "number"})
    except bc.CommandError:
        pass

    needed_mat_ids = set()
    for _, asm in wanted:
        for lyr in asm.get("layers", []):
            needed_mat_ids.add(lyr["material_id"])

    added_mats = []
    loaded_types = []
    with bc.batch():
        for mid in sorted(needed_mat_ids):
            mat = mat_by_id.get(mid)
            if not mat or mat["name"] in existing_mats:
                continue
            bc.execute(
                "material",
                {
                    "name": mat["name"],
                    "color": mat.get("color", "#cccccc"),
                    "transparency": int(mat.get("transparency", 0)),
                    "cut": mat.get("cut", "none"),
                    "surface": mat.get("surface", "none"),
                    "parameters": {
                        "Thermal_Lambda": float(mat["lambda_w_mk"]),
                        "Manufacturer": str(mat.get("manufacturer") or ""),
                        "Model": str(mat.get("model") or ""),
                    },
                },
            )
            added_mats.append(mat["name"])

        for cat, asm in wanted:
            layers = []
            for lyr in asm.get("layers", []):
                mat = mat_by_id[lyr["material_id"]]
                layers.append({
                    "function": lyr["function"],
                    "material": mat["name"],
                    "thickness": float(lyr["thickness_mm"]),
                })
            bc.execute("type", {"category": cat, "name": asm["name"], "layers": layers})
            loaded_types.append(asm["name"])

    for tname in loaded_types:
        print("Loaded type:", tname)
    if added_mats:
        print("Added materials:", ", ".join(added_mats))

    return "Loaded %d niche assembly type(s) and %d material(s) without duplicating levels." % (
        len(loaded_types),
        len(added_mats),
    )
