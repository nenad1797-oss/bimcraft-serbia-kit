#!/usr/bin/env python3
"""Build templates/Serbia.bimt and templates/Serbia_Niche.bimc from plain JSON catalogs.

Data stays completely separate from code: edit JSON files in catalogs/ and re-run:
    python templates/build_templates.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Set

ROOT = Path(__file__).resolve().parent.parent
CATALOGS = ROOT / "catalogs"
FAMILIES = ROOT / "families"
TEMPLATES = ROOT / "templates"

DEFAULT_CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BIMCraft" / "bimcraft-cli.exe"

# Duplicate generic foreign families replaced by native Serbian RS_ families
GENERIC_FAMILIES_TO_DELETE = [
    "Single Door",
    "Double Door",
    "Sliding Door",
    "Fixed Window",
    "Casement Window",
    "Sliding Window",
    "Outlet",
    "Switch",
    "Ceiling Luminaire",
    "Distribution Board",
]


def find_cli() -> Path:
    env_cli = os.environ.get("BIMCRAFT_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    which = shutil.which("bimcraft-cli")
    if which:
        return Path(which)
    if DEFAULT_CLI.is_file():
        return DEFAULT_CLI
    raise FileNotFoundError("Could not find bimcraft-cli. Set BIMCRAFT_CLI env var or install BIMCraft.")


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_cli_script(cli: Path, lines: List[str], save_path: Path | None = None) -> subprocess.CompletedProcess[str]:
    with tempfile.NamedTemporaryFile("w", suffix=".bcscript", encoding="utf-8", delete=False) as tf:
        tf.write("\n".join(lines) + "\n")
        script_path = Path(tf.name)

    cmd = [str(cli), "run", "--script", str(script_path)]
    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--save", str(save_path)])

    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    finally:
        script_path.unlink(missing_ok=True)


def inspect_empty_defaults(cli: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        [str(cli), "run", "--cmd", "inspect {}"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return json.loads(proc.stdout.strip().splitlines()[0])


def cmd_line(cmd_id: str, payload: Dict[str, Any]) -> str:
    return f"{cmd_id} {json.dumps(payload, ensure_ascii=False)}"


def material_cmd(mat: Dict[str, Any]) -> str:
    params: Dict[str, Any] = {
        "Thermal_Lambda": float(mat["lambda_w_mk"]),
        "Density_kg_m3": float(mat["density_kg_m3"]),
        "Fire_Class": str(mat.get("fire_class") or ""),
        "SRPS_Grade": str(mat.get("grade") or ""),
        "Manufacturer": str(mat.get("manufacturer") or ""),
        "Model": str(mat.get("model") or ""),
        "Description": str(mat.get("notes") or ""),
    }
    return cmd_line("material", {
        "name": mat["name"],
        "color": mat["color"],
        "transparency": int(mat.get("transparency", 0)),
        "cut": mat.get("cut", "none"),
        "surface": mat.get("surface", "none"),
        "parameters": params,
    })


def assembly_cmds(
    category: str,
    asm: Dict[str, Any],
    mat_by_id: Dict[str, Dict[str, Any]],
    set_energy_type_params: bool = True,
) -> List[str]:
    out: List[str] = []
    if category in ("wall", "floor", "roof", "ceiling", "toposolid"):
        layers = [
            {
                "function": lyr["function"],
                "material": mat_by_id[lyr["material_id"]]["name"],
                "thickness": float(lyr["thickness_mm"]),
            }
            for lyr in asm["layers"]
        ]
        payload: Dict[str, Any] = {"category": category, "name": asm["name"], "layers": layers}
        if category == "ceiling" and asm.get("grid_mm"):
            payload["grid"] = float(asm["grid_mm"])
        out.append(cmd_line("type", payload))
        if set_energy_type_params and category in ("wall", "floor", "roof"):
            tp: Dict[str, Any] = {"Pravilnik_Class": str(asm.get("pravilnik_element_class") or "")}
            if asm.get("u_max_new") is not None:
                tp["U_Max_New"] = float(asm["u_max_new"])
            if asm.get("expected_u_w_m2k") is not None:
                tp["Expected_U"] = float(asm["expected_u_w_m2k"])
            out.append(cmd_line("type_parameter", {"category": category, "type": asm["name"], "values": tp}))
    elif category == "stripfooting":
        out.append(cmd_line("type", {
            "category": "stripfooting",
            "name": asm["name"],
            "width": float(asm["width_mm"]),
            "depth": float(asm["depth_mm"]),
            "material": mat_by_id[asm["material_id"]]["name"],
        }))
    elif category == "footing":
        out.append(cmd_line("type", {
            "category": "footing",
            "name": asm["name"],
            "width": float(asm["width_mm"]),
            "depth": float(asm["depth_mm"]),
            "round": bool(asm.get("round", False)),
            "material": mat_by_id[asm["material_id"]]["name"],
        }))
    elif category == "framing":
        payload = {
            "category": "framing",
            "name": asm["name"],
            "spacing": float(asm["spacing"]),
            "thickness": float(asm["thickness"]),
            "depth": float(asm["depth"]),
            "material": mat_by_id[asm["material_id"]]["name"],
        }
        for key in ("ridge", "rim", "bridging", "trimmers", "bottom_plates", "top_plates", "corner", "under_partitions", "stock", "layout", "headers"):
            if key in asm:
                payload[key] = asm[key]
        out.append(cmd_line("type", payload))
    elif category in ("column", "structuralcolumn", "beam"):
        payload = {
            "category": category,
            "name": asm["name"],
            "material": mat_by_id[asm["material_id"]]["name"],
        }
        if asm.get("profile"):
            payload["profile"] = asm["profile"]
        else:
            payload["width"] = float(asm["width_mm"])
            payload["depth"] = float(asm["depth_mm"])
            if "round" in asm:
                payload["round"] = bool(asm["round"])
        out.append(cmd_line("type", payload))
    elif category == "railing":
        payload = {
            "category": "railing",
            "name": asm["name"],
            "height": float(asm["height_mm"]),
            "spacing": float(asm["spacing_mm"]),
        }
        if asm.get("panel"):
            p = dict(asm["panel"])
            if "material_id" in p:
                p["material"] = mat_by_id[p.pop("material_id")]["name"]
            payload["panel"] = p
        if asm.get("posts"):
            posts = []
            for item in asm["posts"]:
                pi = dict(item)
                if "material_id" in pi:
                    pi["material"] = mat_by_id[pi.pop("material_id")]["name"]
                posts.append(pi)
            payload["posts"] = posts
        if asm.get("rails"):
            rails = []
            for item in asm["rails"]:
                ri = dict(item)
                if "material_id" in ri:
                    ri["material"] = mat_by_id[ri.pop("material_id")]["name"]
                rails.append(ri)
            payload["rails"] = rails
        out.append(cmd_line("type", payload))
    elif category == "curtainpanel":
        out.append(cmd_line("type", {
            "category": "curtainpanel",
            "name": asm["name"],
            "thickness": float(asm["thickness_mm"]),
            "offset": float(asm.get("offset_mm", 0.0)),
            "material": mat_by_id[asm["material_id"]]["name"],
        }))
    elif category in ("mullion", "cornermullion"):
        payload = {
            "category": category,
            "name": asm["name"],
            "width": float(asm["width_mm"]),
            "depth": float(asm["depth_mm"]),
            "offset_x": float(asm.get("offset_x_mm", 0.0)),
            "offset_y": float(asm.get("offset_y_mm", 0.0)),
            "material": mat_by_id[asm["material_id"]]["name"],
        }
        if category == "cornermullion" and "rotation" in asm:
            payload["rotation"] = float(asm["rotation"])
        out.append(cmd_line("type", payload))
    elif category == "room":
        payload = {"category": "room", "name": asm["name"]}
        if "colour" in asm:
            payload["colour"] = asm["colour"]
        out.append(cmd_line("type", payload))
    elif category == "stair":
        payload = {
            "category": "stair",
            "name": asm["name"],
            "construction": asm["construction"],
        }
        for key in ("waist", "tread_thickness", "riser_thickness", "nosing", "stringer_width", "stringer_depth", "carriage_width", "carriage_depth"):
            if key in asm:
                payload[key] = float(asm[key])
        if asm.get("material_id"):
            payload["material"] = mat_by_id[asm["material_id"]]["name"]
        out.append(cmd_line("type", payload))
    elif category == "ramp":
        payload = {
            "category": "ramp",
            "name": asm["name"],
            "thickness": float(asm["thickness_mm"]),
        }
        if asm.get("material_id"):
            payload["material"] = mat_by_id[asm["material_id"]]["name"]
        out.append(cmd_line("type", payload))
    return out


def collect_used_material_ids(assemblies: Dict[str, Any]) -> Set[str]:
    used: Set[str] = set()
    for section in ("walls", "floors", "roofs", "ceilings", "toposolids"):
        for asm in assemblies.get(section, []):
            for lyr in asm.get("layers", []):
                used.add(lyr["material_id"])
    for section in ("strip_footings", "pad_footings", "framing", "columns", "structural_columns", "beams", "curtain_panels", "mullions", "corner_mullions", "stairs", "ramps"):
        for asm in assemblies.get(section, []):
            if asm.get("material_id"):
                used.add(asm["material_id"])
    for asm in assemblies.get("railings", []):
        if asm.get("panel", {}).get("material_id"):
            used.add(asm["panel"]["material_id"])
        for grp in ("posts", "rails"):
            for item in asm.get(grp, []):
                if item.get("material_id"):
                    used.add(item["material_id"])
    return used


def common_parameter_cmds(include_component_audit: bool) -> List[str]:
    cmds = [
        cmd_line("parameter", {"name": "Thermal_Lambda", "categories": ["material"], "kind": "number", "description": "Thermal conductivity lambda [W/(m*K)]"}),
        cmd_line("parameter", {"name": "Density_kg_m3", "categories": ["material"], "kind": "number", "description": "Bulk density [kg/m3]"}),
        cmd_line("parameter", {"name": "Fire_Class", "categories": ["material"], "kind": "text", "description": "Euroclass reaction to fire (A1, A2, D, E...)"}),
        cmd_line("parameter", {"name": "SRPS_Grade", "categories": ["material"], "kind": "text", "description": "Strength class / grade (e.g. C25/30, C24)"}),
        cmd_line("parameter", {"name": "Pravilnik_Class", "categories": ["wall", "floor", "roof"], "scope": "type", "kind": "text", "group": "data", "description": "Serbian Pravilnik 61/2011 element class"}),
        cmd_line("parameter", {"name": "U_Max_New", "categories": ["wall", "floor", "roof"], "scope": "type", "kind": "number", "group": "data", "description": "Max allowed U-value for new buildings [W/(m2*K)]"}),
        cmd_line("parameter", {"name": "Expected_U", "categories": ["wall", "floor", "roof"], "scope": "type", "kind": "number", "group": "data", "description": "Expected reference U-value [W/(m2*K)]"}),
    ]
    if include_component_audit:
        cmds.extend([
            cmd_line("parameter", {"name": "Import_Source", "categories": ["component"], "kind": "text", "group": "identity-data", "description": "Origin of asset (e.g. Converted_RFA, Direct_IFC, Native_BIMF)"}),
            cmd_line("parameter", {"name": "Verified", "categories": ["component"], "kind": "yesno", "group": "identity-data", "description": "True after designer verifies geometry/scale/origin"}),
            cmd_line("parameter", {"name": "Source_URL", "categories": ["component"], "kind": "text", "group": "identity-data", "description": "Original product URL (e.g. BIMobject)"}),
        ])
    return cmds


def build_serbia_template(cli: Path, defaults: Dict[str, Any]) -> Path:
    mats_data = load_json(CATALOGS / "materials_rs.json")
    core = load_json(CATALOGS / "core_assemblies.json")
    el_code = load_json(CATALOGS / "codes_rs" / "electrical_srps_hd60364.json")
    st_code = load_json(CATALOGS / "codes_rs" / "structural_srps_ec2.json")
    ar_code = load_json(CATALOGS / "codes_rs" / "architectural_rs_stambene.json")

    mat_by_id = {m["id"]: m for m in mats_data["materials"]}
    used_mats = collect_used_material_ids(core)
    # Always keep joinery materials used by RS_ .bimf families
    for jid in ("pvc_frame_white", "alu_frame_anthracite", "door_mdf_white", "door_oak_smooth", "door_security_dark", "sill_aluminum"):
        used_mats.add(jid)

    lines: List[str] = []
    # Units & Serbian levels (rename by element id so Level itself renames, not just plan view)
    lines.append(cmd_line("units", {"length": "mm", "area": "m2", "volume": "m3"}))
    lines.append(cmd_line("rename", {"id": 100000, "rename": "Prizemlje"}))
    lines.append(cmd_line("rename", {"id": 100001, "rename": "Sprat 1"}))

    # Parameters
    lines.extend(common_parameter_cmds(include_component_audit=True))

    # All Serbian materials
    for mat in mats_data["materials"]:
        lines.append(material_cmd(mat))

    # All core Serbian assemblies
    for asm in core.get("walls", []):
        lines.extend(assembly_cmds("wall", asm, mat_by_id))
    for asm in core.get("floors", []):
        lines.extend(assembly_cmds("floor", asm, mat_by_id))
    for asm in core.get("roofs", []):
        lines.extend(assembly_cmds("roof", asm, mat_by_id))
    for asm in core.get("ceilings", []):
        lines.extend(assembly_cmds("ceiling", asm, mat_by_id))
    for asm in core.get("strip_footings", []):
        lines.extend(assembly_cmds("stripfooting", asm, mat_by_id))
    for asm in core.get("pad_footings", []):
        lines.extend(assembly_cmds("footing", asm, mat_by_id))
    for asm in core.get("toposolids", []):
        lines.extend(assembly_cmds("toposolid", asm, mat_by_id))
    for asm in core.get("framing", []):
        lines.extend(assembly_cmds("framing", asm, mat_by_id))
    for asm in core.get("columns", []):
        lines.extend(assembly_cmds("column", asm, mat_by_id))
    for asm in core.get("structural_columns", []):
        lines.extend(assembly_cmds("structuralcolumn", asm, mat_by_id))
    for asm in core.get("beams", []):
        lines.extend(assembly_cmds("beam", asm, mat_by_id))
    for asm in core.get("railings", []):
        lines.extend(assembly_cmds("railing", asm, mat_by_id))
    # Rename Curtain Wall's referenced defaults BEFORE applying Serbian specs so references stay intact
    default_types = defaults.get("types", {})
    rename_in_place = [
        ("curtainpanel", "Glazed", "RS CP-01 Troslojno Staklo 44mm"),
        ("mullion", "50 x 150", "RS ML-01 Alu Profil 50x150 RAL7016"),
        ("cornermullion", "50 x 150 45°", "RS CM-01 Alu Ugaoni 150x150"),
    ]
    renamed_defaults: Set[tuple[str, str]] = set()
    for cat, old_name, new_name in rename_in_place:
        inspect_key = {"curtainpanel": "curtain_panel", "cornermullion": "corner_mullion"}.get(cat, cat)
        if old_name in default_types.get(inspect_key, {}):
            lines.append(cmd_line("rename_type", {"category": cat, "type": old_name, "name": new_name}))
            renamed_defaults.add((cat, old_name))

    for asm in core.get("curtain_panels", []):
        lines.extend(assembly_cmds("curtainpanel", asm, mat_by_id))
    for asm in core.get("mullions", []):
        lines.extend(assembly_cmds("mullion", asm, mat_by_id))
    for asm in core.get("corner_mullions", []):
        lines.extend(assembly_cmds("cornermullion", asm, mat_by_id))
    for asm in core.get("rooms", []):
        lines.extend(assembly_cmds("room", asm, mat_by_id))
    for asm in core.get("stairs", []):
        lines.extend(assembly_cmds("stair", asm, mat_by_id))
    for asm in core.get("ramps", []):
        lines.extend(assembly_cmds("ramp", asm, mat_by_id))

    # Replace generic system door/window types with Serbian defaults
    lines.append(cmd_line("type", {"category": "door", "name": "RS Otvor Vrata 90x205", "width": 900.0, "height": 2050.0}))
    lines.append(cmd_line("type", {"category": "window", "name": "RS Otvor Prozor 120x140", "width": 1200.0, "height": 1400.0, "sill": 900.0}))

    # Strip generic default types
    for name in list(default_types.get("wall", {}).keys()):
        if name == "Curtain Wall":
            lines.append(cmd_line("rename_type", {"category": "wall", "type": "Curtain Wall", "name": "RS CW-01 Zid Zavesa"}))
        else:
            lines.append(cmd_line("delete_type", {"category": "wall", "type": name}))
    for cat in ("floor", "roof", "ceiling", "footing", "door", "window", "toposolid", "framing", "column", "railing", "mullion", "room", "stair", "ramp"):
        for name in list(default_types.get(cat, {}).keys()):
            if (cat, name) in renamed_defaults:
                continue
            lines.append(cmd_line("delete_type", {"category": cat, "type": name}))
    for inspect_key, delete_cat in (
        ("structural_column", "structuralcolumn"),
        ("curtain_panel", "curtainpanel"),
        ("corner_mullion", "cornermullion"),
    ):
        for name in list(default_types.get(inspect_key, {}).keys()):
            if (delete_cat, name) in renamed_defaults:
                continue
            lines.append(cmd_line("delete_type", {"category": delete_cat, "type": name}))
    for run_cat in ("stripfooting", "beam"):
        for name in list(default_types.get("runs", {}).get(run_cat, {}).keys()):
            lines.append(cmd_line("delete_type", {"category": run_cat, "type": name}))

    # Load all 12 native Serbian .bimf families
    bimf_files = sorted(FAMILIES.rglob("*.bimf"))
    for bimf in bimf_files:
        lines.append(cmd_line("family", {"path": bimf.as_posix(), "overwrite": "version_and_values"}))

    # Remove confusing duplicate generic opening/electrical families
    default_fams = set((defaults.get("families") or {}).keys())
    for fam_name in GENERIC_FAMILIES_TO_DELETE:
        if fam_name in default_fams:
            lines.append(cmd_line("family", {"name": fam_name, "delete": True}))

    # Apply Serbian electrical settings (SRPS HD 60364)
    for v_name, v_cfg in el_code["voltages"].items():
        lines.append(cmd_line("voltage", {"name": v_name, **v_cfg}))
    for ds_name, ds_cfg in el_code["distribution_systems"].items():
        lines.append(cmd_line("distribution_system", {"name": ds_name, **ds_cfg}))
    for wt_name, wt_cfg in el_code["wire_types"].items():
        lines.append(cmd_line("wire_type", {"name": wt_name, **wt_cfg}))

    for ds_name in el_code.get("remove_default_systems", []):
        if ds_name in defaults.get("distribution_systems", {}):
            lines.append(cmd_line("distribution_system", {"name": ds_name, "delete": True}))
    for v_name in el_code.get("remove_default_voltages", []):
        if v_name in defaults.get("voltages", {}):
            lines.append(cmd_line("voltage", {"name": v_name, "delete": True}))
    for wt_name in el_code.get("remove_default_wires", []):
        if wt_name in defaults.get("wire_types", {}):
            lines.append(cmd_line("wire_type", {"name": wt_name, "delete": True}))

    # Apply Serbian building code baselines
    lines.append(cmd_line("building_code", {"discipline": "structural", "set": st_code["base_code"]}))
    lines.append(cmd_line("building_code", {"discipline": "structural", "create": st_code["code"], "over": st_code["base_code"]}))
    lines.append(cmd_line("building_code", {
        "discipline": "structural",
        "amendments": [st_code["code"]],
        "amend": st_code["code"],
        "rules": st_code["bimcraft_rules"],
    }))

    lines.append(cmd_line("building_code", {"discipline": "architectural", "set": ar_code["base_code"]}))
    lines.append(cmd_line("building_code", {"discipline": "architectural", "create": ar_code["code"], "over": ar_code["base_code"]}))
    lines.append(cmd_line("building_code", {
        "discipline": "architectural",
        "amendments": [ar_code["code"]],
        "amend": ar_code["code"],
        "rules": ar_code["bimcraft_rules"],
    }))

    # Keep Serbian materials + Glass/Metal/Timber/etc. used by kept families; purge unused generic junk
    keep = [{"kind": "material", "name": mat_by_id[mid]["name"]} for mid in sorted(used_mats) if mid in mat_by_id]
    lines.append(cmd_line("purge", {"kinds": ["material"], "keep": keep}))

    out_path = TEMPLATES / "Serbia.bimt"
    proc = run_cli_script(cli, lines, save_path=out_path)
    if proc.returncode != 0:
        print("FAILED building Serbia.bimt:", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit(proc.returncode)
    return out_path


def build_niche_warehouse(cli: Path, defaults: Dict[str, Any]) -> Path:
    mats_data = load_json(CATALOGS / "materials_rs.json")
    niche = load_json(CATALOGS / "niche_assemblies.json")
    mat_by_id = {m["id"]: m for m in mats_data["materials"]}
    used_mats = collect_used_material_ids(niche)

    lines: List[str] = []
    lines.append(cmd_line("units", {"length": "mm", "area": "m2", "volume": "m3"}))
    lines.extend(common_parameter_cmds(include_component_audit=False))

    for mid in sorted(used_mats):
        lines.append(material_cmd(mat_by_id[mid]))

    for asm in niche.get("walls", []):
        lines.extend(assembly_cmds("wall", asm, mat_by_id))
    for asm in niche.get("floors", []):
        lines.extend(assembly_cmds("floor", asm, mat_by_id))
    for asm in niche.get("roofs", []):
        lines.extend(assembly_cmds("roof", asm, mat_by_id))

    default_types = defaults.get("types", {})
    if niche.get("walls"):
        for name in list(default_types.get("wall", {}).keys()):
            lines.append(cmd_line("delete_type", {"category": "wall", "type": name}))
    if niche.get("roofs"):
        for name in list(default_types.get("roof", {}).keys()):
            lines.append(cmd_line("delete_type", {"category": "roof", "type": name}))

    lines.append(cmd_line("purge", {"kinds": ["material"]}))

    out_path = TEMPLATES / "Serbia_Niche.bimc"
    proc = run_cli_script(cli, lines, save_path=out_path)
    if proc.returncode != 0:
        print("FAILED building Serbia_Niche.bimc:", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit(proc.returncode)
    return out_path


def main() -> int:
    cli = find_cli()
    defaults = inspect_empty_defaults(cli)
    serbia_bimt = build_serbia_template(cli, defaults)
    niche_bimc = build_niche_warehouse(cli, defaults)
    print(f"Built templates via {cli}:")
    print(f"  - {serbia_bimt.relative_to(ROOT)} ({serbia_bimt.stat().st_size} bytes)")
    print(f"  - {niche_bimc.relative_to(ROOT)} ({niche_bimc.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
