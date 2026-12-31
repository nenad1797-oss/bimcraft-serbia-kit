"""Upgrade imported BIMCraft GLB hex materials to Archi Glass Krupaja & Materialiq shaders."""

import json
import re
from pathlib import Path

from ..core.log import log
from ..core.mesh import box_project_uvs, ensure_flat_normals
from ..io import library as bmx_lib

HEX_RE = re.compile(r"^#[0-9a-f]{6}(?:\s+\d+%\s+clear)?$", re.IGNORECASE)
GLASS_CATS = {"window", "door", "railing", "curtainpanel"}
FLAT_NORMAL_CATS = {
    "wall",
    "floor",
    "roof",
    "ceiling",
    "beam",
    "column",
    "structuralcolumn",
    "stripfooting",
    "footing",
    "stair",
    "door",
    "window",
    "railing",
    "toposolid",
}


def load_material_map(map_path):
    try:
        data = json.loads(Path(map_path).read_text(encoding="utf-8"))
        rules = sorted(data.get("rules") or [], key=lambda r: int(r.get("priority", 99)))
        excludes = [str(k).lower() for k in (data.get("glass_exclude_keywords") or [])]
        return rules, excludes
    except Exception as exc:
        log("WARN failed reading material_map.json (%s): %s" % (map_path, exc))
        return [], ["parna brana", "hidroizolacija", "folija", "membrane", "vazdusni"]


def _hex_to_rgb(mat_name):
    m = re.match(r"^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})", str(mat_name or ""), re.IGNORECASE)
    if not m:
        return None
    return tuple(int(m.group(i), 16) / 255.0 for i in (1, 2, 3))


def _resolve_bimcraft_names(glb_mat_name, meta):
    if not meta:
        return []
    key = str(glb_mat_name or "").strip().lower()
    # Strip Blender .001 suffixes if present
    key = re.sub(r"\.\d{3}$", "", key)
    entries = (meta.get("materials_by_hex") or {}).get(key) or []
    return entries


def _is_excluded_from_glass(text, excludes):
    low = str(text or "").lower()
    return any(ex in low for ex in excludes)


def _match_rule(candidates, rules, excludes, obj_cat="", obj_type=""):
    # Check glass first, strictly honoring exclusions
    for c in candidates:
        cname = c["name"].lower()
        if _is_excluded_from_glass(cname, excludes):
            continue
        if c.get("is_glass"):
            return next((r for r in rules if r.get("builtin") == "archi_glass_krupaja"), None)

    for rule in rules:
        if rule.get("builtin") == "archi_glass_krupaja":
            continue
        kws = [str(k).lower() for k in (rule.get("keywords") or [])]
        for c in candidates:
            cname = c["name"].lower()
            if any(kw in cname for kw in kws):
                return rule

    # Category / type fallback only when no material name matched
    if obj_cat == "toposolid":
        tlow = str(obj_type or "").lower()
        if any(k in tlow for k in ("asfalt", "asphalt", "prilaz")):
            return next((r for r in rules if r.get("name") == "MQ_Asphalt"), None)
        if any(k in tlow for k in ("behaton", "staza", "dvoriste", "kamen", "stone", "plocnik")):
            return next((r for r in rules if r.get("name") == "MQ_Stone_Paving"), None)
        return next((r for r in rules if r.get("name") == "MQ_Lawn_Ground"), None)
    if obj_cat == "stair":
        return next((r for r in rules if r.get("name") == "MQ_Oak_Wood"), None)
    return None


def _is_slot_glass(glb_mat, candidates, excludes, obj_cat=""):
    raw_name = (glb_mat.name if glb_mat else "").lower()
    if _is_excluded_from_glass(raw_name, excludes):
        return False
    if candidates:
        if all(_is_excluded_from_glass(c["name"], excludes) for c in candidates):
            return False
        if any(c.get("is_glass") and not _is_excluded_from_glass(c["name"], excludes) for c in candidates):
            return True
    if "clear" in raw_name:
        if obj_cat in GLASS_CATS or "glass" in raw_name or "stakl" in raw_name:
            return True
        if "%" in raw_name and obj_cat not in ("roof", "wall", "floor", "ceiling"):
            return True
    if any(k in raw_name for k in ("glass", "staklo", "glaz")):
        return True
    return False


def apply_glass_only(objs, glass_mat, meta=None, map_path=None):
    _, excludes = load_material_map(map_path or bmx_lib.material_map_path())
    replaced = 0
    for obj in objs:
        if obj is None or obj.type != "MESH" or obj.data is None:
            continue
        cat = str(obj.get("bmx_category") or "")
        for idx, slot in enumerate(obj.material_slots):
            m = slot.material
            if m is None or m == glass_mat:
                continue
            cands = _resolve_bimcraft_names(m.name, meta)
            if _is_slot_glass(m, cands, excludes, obj_cat=cat):
                obj.data.materials[idx] = glass_mat
                replaced += 1
    return replaced


def upgrade_scene_materials(
    objs,
    meta,
    asset_lib_dir=None,
    map_path=None,
    use_materialiq=True,
    generate_uvs=True,
):
    """Apply metre box UVs, Archi Glass Krupaja, and Materialiq shaders to imported meshes."""
    if asset_lib_dir is None:
        asset_lib_dir = bmx_lib.find_asset_library()
    rules, excludes = load_material_map(map_path or bmx_lib.material_map_path())
    glass_mat = bmx_lib.load_archi_glass_krupaja(asset_lib_dir=asset_lib_dir)

    stats = {
        "glass_slots": 0,
        "mq_slots": 0,
        "mq_materials": set(),
        "uv_meshes": 0,
    }
    loaded_cache = {}

    for obj in objs:
        if obj is None or obj.type != "MESH" or obj.data is None:
            continue
        cat = str(obj.get("bmx_category") or "")
        obj_type = str(obj.get("bmx_type") or "")
        if cat in FLAT_NORMAL_CATS:
            ensure_flat_normals(obj)
        if generate_uvs:
            if box_project_uvs(obj, scale=1.0, force=False):
                stats["uv_meshes"] += 1

        for idx, slot in enumerate(obj.material_slots):
            orig_mat = slot.material
            if orig_mat is None:
                continue
            if orig_mat == glass_mat:
                continue

            cands = _resolve_bimcraft_names(orig_mat.name, meta)
            if _is_slot_glass(orig_mat, cands, excludes, obj_cat=cat):
                obj.data.materials[idx] = glass_mat
                stats["glass_slots"] += 1
                continue

            if not use_materialiq:
                continue

            rule = _match_rule(cands, rules, excludes, obj_cat=cat, obj_type=obj_type)
            if rule is None:
                continue
            if rule.get("builtin") == "archi_glass_krupaja":
                obj.data.materials[idx] = glass_mat
                stats["glass_slots"] += 1
                continue

            provider = str(rule.get("provider") or ("materialiq" if rule.get("mq_path") else "")).lower()
            rname = str(rule.get("name") or Path(rule.get("mq_path") or rule.get("mat_name") or "mat").stem)
            if rname not in loaded_cache:
                if provider in ("epbr", "raw_pbr", "poliigon") and asset_lib_dir is not None:
                    rel_blend = rule.get("blend_path") or (
                        "02_Materials/EPBR_library/Easy_PBR_library/Assets_Library.blend"
                        if provider == "epbr"
                        else "02_Materials/Raw_PBR_Catalog.blend"
                    )
                    loaded_cache[rname] = bmx_lib.load_blend_material_by_name(
                        blend_path=asset_lib_dir / rel_blend,
                        mat_name=str(rule.get("mat_name") or rname),
                        name_override=rname,
                        value_mul=rule.get("value_mul", 1.0),
                        sat_mul=rule.get("sat_mul", 1.0),
                        min_roughness=rule.get("min_roughness"),
                    )
                else:
                    mq_path = rule.get("mq_path")
                    if not mq_path:
                        continue
                    from ..io import engon_native
                    loaded_cache[rname] = engon_native.spawn_engon_material(
                        context=None,
                        mq_rel_path=mq_path,
                        name_override=rname,
                        value_mul=rule.get("value_mul", 1.0),
                        sat_mul=rule.get("sat_mul", 1.0),
                        min_roughness=rule.get("min_roughness"),
                        bump_scale=rule.get("bump_scale"),
                        map_scale=rule.get("map_scale"),
                    )
            mq_mat = loaded_cache[rname]
            if mq_mat is not None:
                obj.data.materials[idx] = mq_mat
                stats["mq_slots"] += 1
                stats["mq_materials"].add(mq_mat.name)

    stats["mq_materials"] = len(stats["mq_materials"])
    log(
        "Material upgrade: %d glass slot(s), %d MQ slot(s) across %d unique MQ shader(s), %d UV mesh(es)"
        % (stats["glass_slots"], stats["mq_slots"], stats["mq_materials"], stats["uv_meshes"])
    )
    return stats
