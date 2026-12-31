"""End-to-end BIMCraft (.bimc) importer: GLB load, story organization, materials, glass, roof tiles."""

import json
import os
import re
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

from ..build import materials as bmx_materials
from ..build import roof_details as bmx_roof_details
from ..build import tiles as bmx_tiles
from ..model.roof_extract import extract_roof_slopes
from ..core.collections import (
    move_object_to_collection,
    remove_collection_tree,
    sanitize_name,
    setup_project_collections,
)
from ..core.log import log
from ..io import bimcraft as bmx_io
from ..io import library as bmx_lib
from ..model import floors


_LIGHT_FIXTURE_TOKENS = (
    "svetiljk", "plafonjer", "luster", "rasvet", "lampa", "lamp_",
    "sijalic", "reflektor", "lighting", "light_fixture", "luminaire",
    "ceiling_light", "wall_sconce", "pendant", "chandelier",
    "downlight", "spotlight",
)
_STRUCTURAL_CATS = {
    "wall", "floor", "roof", "door", "window", "toposolid", "stair",
    "ramp", "railing", "column", "structuralcolumn", "beam",
    "footing", "stripfooting",
}


def is_bimcraft_light_fixture(category, family_name="", type_name="", obj_name=""):
    """Return True if a BIMCraft object is a light fixture (never matches switches/outlets/panels)."""
    cat = str(category or "").strip().lower()
    if cat in ("lighting", "lightingfixture", "light"):
        return True
    if cat in _STRUCTURAL_CATS:
        return False
    blob = "%s %s %s" % (family_name or "", type_name or "", obj_name or "")
    low = blob.lower()
    if any(ex in low for ex in ("prekidac", "uticnic", "razvodna", "switch", "outlet", "socket", "panel")):
        return False
    return any(tok in low for tok in _LIGHT_FIXTURE_TOKENS)


def _short_label(text, max_len=20):
    s = str(text or "").strip()
    if not s:
        return ""
    # Prefer RS code prefix (e.g. "RS EW-02", "RS RF-01", "RS SP-03")
    m = re.match(r"^(RS\s+[A-Z]{2}-\d+[a-z]?)", s)
    if m:
        return m.group(1).replace(" ", "_")
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", s).strip("_")[:max_len]


def _extract_element_id(obj_name):
    if re.fullmatch(r"\d+", obj_name):
        return obj_name
    m = re.match(r"^(\d+)(?:[._\s]|$)", obj_name)
    return m.group(1) if m else None


def import_bimc(context, bimc_path, replace_existing=True):
    bimc_path = str(Path(bimc_path).resolve())
    if not os.path.isfile(bimc_path):
        raise FileNotFoundError("BIMCraft file not found: %s" % bimc_path)

    meta = bmx_io.parse_bimc_metadata(bimc_path)
    project_name = meta["project_name"]
    levels = meta["levels"]
    root_name = "Bimolex_" + sanitize_name(project_name)

    if replace_existing:
        old_col = bpy.data.collections.get(root_name)
        if old_col is not None:
            removed = remove_collection_tree(old_col, remove_objects=True)
            log("Reload: removed %d previous object(s) from %s" % (removed, root_name))

    colls = setup_project_collections(project_name, levels)
    fallback_story = next(iter(colls["stories"].values()), colls["root"])

    tmp_fd, tmp_glb = tempfile.mkstemp(prefix="bmx_", suffix=".glb")
    os.close(tmp_fd)
    try:
        bmx_io.export_bimc_to_glb(bimc_path, tmp_glb)
        before_objs = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=tmp_glb)
        bpy.context.view_layer.update()
        new_objs = [o for o in bpy.data.objects if o not in before_objs]
    finally:
        try:
            os.remove(tmp_glb)
        except OSError:
            pass

    elems_by_id = meta["elements_by_id"]
    imported_meshes = []
    light_anchors = []
    skipped_lights = 0
    for obj in new_objs:
        eid = _extract_element_id(obj.name)
        info = elems_by_id.get(eid) if eid else None

        cat_check = info["category"] if info is not None else ""
        fam_check = info["family_name"] if info is not None else ""
        typ_check = info["type_name"] if info is not None else ""
        if is_bimcraft_light_fixture(cat_check, fam_check, typ_check, obj.name):
            if obj.type == "MESH" and obj.data is not None:
                pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
                ctr = sum(pts, Vector((0, 0, 0))) / 8.0
                max_z = max(p.z for p in pts)
                light_anchors.append({
                    "id": info["id"] if info is not None else obj.name,
                    "level": info["level_name"] if info is not None else "",
                    "type": info["type_name"] if info is not None else obj.name,
                    "pos": [round(float(ctr.x), 4), round(float(ctr.y), 4), round(float(max_z), 4)],
                })
            me = obj.data if obj.type == "MESH" else None
            bpy.data.objects.remove(obj, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
            skipped_lights += 1
            continue

        if info is not None:
            cat = info["category"]
            obj["bmx_id"] = info["id"]
            obj["bmx_guid"] = info["guid"]
            obj["bmx_category"] = cat
            obj["bmx_level"] = info["level_name"]
            obj["bmx_story_index"] = int(info["story_index"])
            obj["bmx_type"] = info["type_name"]
            obj["bmx_family"] = info["family_name"]
            params = info.get("params") or {}
            if params.get("Source_URL"):
                obj["bmx_source_url"] = str(params["Source_URL"])
            if params.get("Import_Source"):
                obj["bmx_import_source"] = str(params["Import_Source"])
            if "Verified" in params:
                obj["bmx_verified"] = bool(params["Verified"])

            suffix = _short_label(info["family_name"] or info["type_name"])
            new_name = "%s_%s%s" % (cat.capitalize(), info["id"], ("_" + suffix) if suffix else "")
            obj.name = new_name

            if cat == "toposolid":
                target_col = colls["site"]
            else:
                target_col = colls["stories"].get(info["level_guid"], fallback_story)
        else:
            obj["bmx_id"] = obj.name
            obj["bmx_category"] = "misc"
            target_col = colls["root"]

        move_object_to_collection(obj, target_col)
        if obj.type == "MESH" and obj.data is not None:
            imported_meshes.append(obj)

    context.scene["bmx_bimc_light_anchors"] = json.dumps(light_anchors)
    if skipped_lights > 0:
        log("Skipped %d BIMCraft light fixture mesh(es); saved %d anchor(s) for Engon/Interniq lamps" % (
            skipped_lights, len(light_anchors)
        ))

    bpy.context.view_layer.update()

    asset_lib = bmx_lib.find_asset_library()
    map_path = bmx_lib.material_map_path()
    mat_stats = bmx_materials.upgrade_scene_materials(
        imported_meshes,
        meta,
        asset_lib_dir=asset_lib,
        map_path=map_path,
        use_materialiq=bool(context.scene.bmx_apply_materials),
        generate_uvs=bool(context.scene.bmx_generate_uvs),
    )

    n_slopes = n_tile_objs = n_tiles = 0
    n_sleme_objs = n_sleme_caps = n_gutters = n_downspouts = 0
    if context.scene.bmx_roof_tiles:
        pref_hexes = {v["hex"] for v in meta.get("roof_top_materials", {}).values() if v.get("hex")}
        n_slopes, n_tile_objs, n_tiles = bmx_tiles.tile_all_roofs(
            context,
            preset=context.scene.bmx_roof_tile_preset,
            detail_level=int(context.scene.bmx_roof_tile_detail),
            preferred_top_hexes=pref_hexes,
        )
        roof_objs = [o for o in imported_meshes if o.get("bmx_category") == "roof"]
        slopes = extract_roof_slopes(roof_objs, preferred_top_hexes=pref_hexes) if roof_objs else []
        bmx_roof_details.clear_roof_details()
        if slopes and getattr(context.scene, "bmx_roof_sleme", True):
            n_sleme_objs, n_sleme_caps = bmx_roof_details.build_sleme(
                context, slopes, colls["roof_tiles"]
            )
        if slopes and getattr(context.scene, "bmx_roof_oluci", True):
            # Determine lowest ground top Z for downspout splash shoes
            ground_z = 0.0
            topo_objs = [o for o in imported_meshes if o.get("bmx_category") == "toposolid"]
            if topo_objs:
                ground_z = min(max((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in topo_objs)
            wall_objs = [o for o in imported_meshes if o.get("bmx_category") == "wall"]
            n_gutters, n_downspouts = bmx_roof_details.build_oluci(
                context, slopes, colls["root"], asset_lib_dir=asset_lib, ground_z=ground_z, wall_objs=wall_objs
            )

    floors.reapply(context)

    summary = {
        "project": project_name,
        "objects": len(imported_meshes),
        "levels": len(levels),
        "glass_slots": mat_stats["glass_slots"],
        "mq_slots": mat_stats["mq_slots"],
        "mq_materials": mat_stats["mq_materials"],
        "uv_meshes": mat_stats["uv_meshes"],
        "slopes": n_slopes,
        "tile_objects": n_tile_objs,
        "tile_count": n_tiles,
        "sleme_spines": n_sleme_objs,
        "sleme_caps": n_sleme_caps,
        "gutters": n_gutters,
        "downspouts": n_downspouts,
        "skipped_lights": skipped_lights,
    }
    log("Import complete: %s" % summary)
    return summary
