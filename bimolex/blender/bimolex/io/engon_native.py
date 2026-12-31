"""Native engon (Polygoniq) spawner & controller inside Bimolex — zero external daemons."""

import json
import sys
import traceback
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

from ..core.collections import move_object_to_collection
from ..core.log import log
from . import library as bmx_lib

DEFAULT_CEILING_LAMP_ID = "afe11e91-35a2-415b-ae28-a47d2a02a2ef"  # iq_Lamp_Ceiling-closed-circular-basic
DEFAULT_PENDANT_LAMP_ID = "iq_Lamp_Ceiling-hanging-1shade-spherical"
_INDEX_CACHE = {}


def _get_engon_module():
    mod = sys.modules.get("bl_ext.user_default.engon")
    if mod is None:
        try:
            addon_utils.enable("bl_ext.user_default.engon", default_set=False, persistent=False)
            mod = sys.modules.get("bl_ext.user_default.engon")
        except Exception:
            return None
    return mod


def is_engon_available():
    mod = _get_engon_module()
    if mod is None:
        return False
    return hasattr(mod, "asset_registry") and hasattr(mod, "mapr")


def _ensure_packs_registered(mod):
    """Ensure engon's asset_registry has installed packs loaded even in headless -b mode."""
    try:
        reg = mod.asset_registry.instance
        if reg.get_packs_paths():
            return True
        asset_lib = bmx_lib.find_asset_library()
        if asset_lib is None:
            return False
        pack_infos = [
            asset_lib / "02_Materials" / "Materialiq" / "materialiq_full.pack-info",
            asset_lib / "04_Vegetation" / "Botaniq" / "botaniq_full.pack-info",
            asset_lib / "07_EngonPacks" / "interniq_full" / "interniq_full.pack-info",
            asset_lib / "07_EngonPacks" / "traffiq_full" / "traffiq_full.pack-info",
        ]
        loaded = 0
        reg_opts_cls = getattr(mod.asset_registry, "RegisterOptions", None)
        for pi in pack_infos:
            if pi.is_file():
                try:
                    reg_opts = reg_opts_cls() if reg_opts_cls is not None else None
                    reg.register_pack_from_pack_info_path(str(pi), reg_opts, refresh_registry=False)
                    loaded += 1
                except Exception:
                    try:
                        reg.register_pack_from_pack_info_path(str(pi))
                        loaded += 1
                    except Exception:
                        pass
        if loaded:
            try:
                reg.on_refresh()
            except Exception:
                pass
            log("Registered %d engon pack(s) from %s" % (loaded, asset_lib))
        return bool(reg.get_packs_paths())
    except Exception as exc:
        log("WARN engon pack auto-registration skipped: %s" % exc)
        return False


def _load_pack_mapr_index(pack_name=None):
    """Read mapr_index.json (polygoniq asset_metadata/child_asset_data/asset_data schema)."""
    asset_lib = bmx_lib.find_asset_library()
    if asset_lib is None:
        return []
    key = (str(asset_lib), str(pack_name or "*"))
    if key in _INDEX_CACHE:
        return _INDEX_CACHE[key]

    candidates = [
        asset_lib / "02_Materials" / "Materialiq" / "mapr_index.json",
        asset_lib / "04_Vegetation" / "Botaniq" / "mapr_index.json",
        asset_lib / "07_EngonPacks" / "interniq_full" / "mapr_index.json",
        asset_lib / "07_EngonPacks" / "traffiq_full" / "mapr_index.json",
    ]
    results = []
    for fp in candidates:
        if not fp.is_file():
            continue
        pname = fp.parent.name.lower()
        if pack_name and pack_name.lower() not in pname:
            continue
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            meta = data.get("asset_metadata") or {}
            child_data = data.get("child_asset_data") or {}
            adata = data.get("asset_data") or {}
            for aid, mval in meta.items():
                if not isinstance(mval, dict):
                    continue
                d_ids = child_data.get(aid) or []
                blend_path = ""
                if d_ids and isinstance(adata.get(d_ids[0]), dict):
                    blend_path = str(adata[d_ids[0]].get("primary_blend_file") or "")
                results.append({
                    "id": str(aid),
                    "title": str(mval.get("title") or ""),
                    "blend_path": blend_path,
                    "pack_root": fp.parent,
                })
        except Exception as exc:
            log("WARN reading %s: %s" % (fp, exc))
    _INDEX_CACHE[key] = results
    return results


def find_asset_id(asset_id_or_query, pack=None):
    """Resolve a Polygoniq asset ID or partial title/filename to its exact mapr asset_id."""
    query = str(asset_id_or_query or "").strip()
    if not query:
        return None
    mod = _get_engon_module()
    if mod is not None:
        _ensure_packs_registered(mod)
        try:
            prov = mod.asset_registry.instance.master_asset_provider
            direct = prov.get_asset(query)
            if direct is not None:
                return str(direct.id_)
        except Exception:
            pass

    qlow = query.lower().replace(".blend", "")
    for entry in _load_pack_mapr_index(pack_name=pack):
        if qlow == entry["id"].lower() or qlow in entry["title"].lower() or qlow in entry["blend_path"].lower():
            return entry["id"]
    return None


def _remove_engon_duplicates(mod):
    try:
        pack_paths = mod.asset_registry.instance.get_packs_paths()
        filters = [mod.polib.remove_duplicates_bpy.polygoniq_duplicate_data_filter]
        mod.polib.remove_duplicates_bpy.remove_duplicate_datablocks(bpy.data.materials, filters, pack_paths)
        mod.polib.remove_duplicates_bpy.remove_duplicate_datablocks(bpy.data.images, filters, pack_paths)
        mod.polib.remove_duplicates_bpy.remove_duplicate_datablocks(bpy.data.node_groups, filters, pack_paths)
    except Exception:
        pass


def spawn_engon_asset(
    context,
    asset_id_or_name,
    location=None,
    rotation=None,
    scale=None,
    make_editable=False,
    collection=None,
    pack=None,
):
    """Spawn a Polygoniq asset natively through engon (preserves rigs, lamps, seasons, duplicate cleanup)."""
    mod = _get_engon_module()
    if mod is None:
        log("WARN engon not available; cannot natively spawn '%s'" % asset_id_or_name)
        return []

    asset_id = find_asset_id(asset_id_or_name, pack=pack) or str(asset_id_or_name)
    before_scene = set(context.scene.objects)
    spawned_roots = []

    try:
        _ensure_packs_registered(mod)
        reg = mod.asset_registry.instance
        asset = reg.master_asset_provider.get_asset(asset_id)
        if asset is None:
            # Try operator path only if registry has it after refresh
            raise KeyError("Asset '%s' not found in engon master_asset_provider" % asset_id)

        spawner = mod.mapr.blender_asset_spawner.AssetSpawner(
            reg.master_asset_provider,
            reg.master_file_provider,
        )
        # Prefer native ModelSpawnOptions so lights/cars/trees spawn with full hierarchy & controls
        target_col = collection if collection is not None else context.scene.collection
        spawn_kwargs = {
            "make_active": True,
            "select_spawned": True,
            "collection_factory_method": lambda _c=target_col: _c,
        }
        if location is not None:
            spawn_kwargs["location_override"] = Vector(location)
        if rotation is not None:
            from mathutils import Euler
            spawn_kwargs["rotation_euler_override"] = Euler(rotation)
        spawn_opts = mod.hatchery.spawn.ModelSpawnOptions(**spawn_kwargs)
        spawner.spawn(context, asset, spawn_opts)

        if make_editable:
            try:
                mod.polib.asset_pack_bpy.make_selection_editable(
                    context, True, keep_selection=True, keep_active=True
                )
            except Exception as exc:
                log("WARN engon make_selection_editable skipped: %s" % exc)
        _remove_engon_duplicates(mod)
    except Exception as exc:
        log("WARN engon AssetSpawner failed for '%s' (%s), trying operator fallback" % (asset_id, exc))
        try:
            bpy.ops.engon.browser_spawn_asset(asset_id=asset_id)
        except Exception as exc2:
            log("ERROR engon spawn failed completely for '%s': %s" % (asset_id, exc2))
            return []

    new_scene_objs = [o for o in context.scene.objects if o not in before_scene and o.library is None]
    for o in new_scene_objs:
        if o.parent is None:
            if location is not None:
                o.location = Vector(location)
            if rotation is not None:
                o.rotation_euler = rotation
            if scale is not None:
                o.scale = Vector(scale)
            spawned_roots.append(o)
        if collection is not None:
            try:
                move_object_to_collection(o, collection)
            except Exception:
                pass

    log("Spawned engon asset '%s' -> %d local scene obj(s) (%d root(s), editable=%s)" % (
        asset_id, len(new_scene_objs), len(spawned_roots), make_editable
    ))
    return spawned_roots or new_scene_objs


def spawn_engon_material(context, mq_rel_path, name_override=None, **tune_kwargs):
    """Load a Materialiq shader natively via engon when available, then apply safe BUMP + PlanarZ=0 tuning."""
    asset_lib = bmx_lib.find_asset_library()
    # Keep Bimolex's deterministic tuning & caching by preferring engon's asset provider to resolve/spawn,
    # falling back seamlessly to direct AssetLibrary blend loading when engon lacks the material ID.
    mod = _get_engon_module()
    if mod is not None:
        stem = Path(mq_rel_path).stem
        aid = find_asset_id(stem, pack="materialiq")
        if aid is not None:
            try:
                cache_key = "mq:%s:%s" % (name_override or "", mq_rel_path)
                for m in bpy.data.materials:
                    if m.get(bmx_lib.MATERIAL_TAG) == cache_key:
                        return m
                reg = mod.asset_registry.instance
                asset = reg.master_asset_provider.get_asset(aid)
                if asset is not None:
                    before_m = set(bpy.data.materials)
                    spawner = mod.mapr.blender_asset_spawner.AssetSpawner(
                        reg.master_asset_provider,
                        reg.master_file_provider,
                    )
                    sp_opts = mod.hatchery.spawn.MaterialSpawnOptions(target_objects=set())
                    spawner.spawn(context, asset, sp_opts)
                    new_m = [m for m in bpy.data.materials if m not in before_m]
                    if new_m:
                        mat = new_m[0]
                        if name_override:
                            mat.name = name_override
                        mat[bmx_lib.MATERIAL_TAG] = cache_key
                        bmx_lib.apply_safe_materialiq_tuning(mat, **tune_kwargs)
                        log("Loaded Materialiq via native engon: %s (%s)" % (mat.name, aid))
                        return mat
            except Exception as exc:
                log("WARN engon material spawn fallback for %s: %s" % (mq_rel_path, exc))

    return bmx_lib.load_materialiq_shader(
        asset_lib_dir=asset_lib,
        rel_path=mq_rel_path,
        name_override=name_override,
        **tune_kwargs,
    )


def set_interniq_light_props(objs, strength=45.0, kelvin=3000, use_rgb=False, rgb=(1.0, 1.0, 1.0)):
    """Drive native Interniq pq_light_* custom properties so Engon's Light Adjustments panel works live."""
    mod = _get_engon_module()
    all_objs = []
    seen = set()
    stack = list(objs)
    while stack:
        o = stack.pop()
        if o is None:
            continue
        ptr = o.as_pointer()
        if ptr in seen:
            continue
        seen.add(ptr)
        if o.library is None:
            all_objs.append(o)
        stack.extend(o.children)

    adjusted = 0
    for o in all_objs:
        has_light_prop = any(k in o.keys() for k in ("pq_light_strength", "pq_light_kelvin", "pq_light_use_rgb"))
        if not has_light_prop:
            continue
        updated_via_engon = False
        if mod is not None:
            try:
                upd = mod.polib.custom_props_bpy.update_custom_prop
                upd(bpy.context, [o], "pq_light_use_rgb", bool(use_rgb))
                if use_rgb:
                    upd(bpy.context, [o], "pq_light_rgb", tuple(float(c) for c in rgb[:3]))
                else:
                    upd(bpy.context, [o], "pq_light_kelvin", int(kelvin))
                upd(bpy.context, [o], "pq_light_strength", float(strength))
                updated_via_engon = True
            except Exception:
                pass
        if not updated_via_engon:
            o["pq_light_use_rgb"] = bool(use_rgb)
            o["pq_light_kelvin"] = int(kelvin)
            o["pq_light_rgb"] = list(float(c) for c in rgb[:3])
            o["pq_light_strength"] = float(strength)
        try:
            o.update_tag(refresh={"OBJECT", "DATA"})
        except Exception:
            pass
        adjusted += 1
    if adjusted:
        try:
            bpy.context.view_layer.update()
        except Exception:
            pass
    return adjusted


def set_traffiq_lights(objs, main_lights=1.0, strength=45.0, kelvin=6000):
    """Drive native Traffiq tq_main_lights custom property + headlamp emission sockets."""
    all_objs = []
    seen = set()
    stack = list(objs)
    while stack:
        o = stack.pop()
        if o is None:
            continue
        ptr = o.as_pointer()
        if ptr in seen:
            continue
        seen.add(ptr)
        all_objs.append(o)
        stack.extend(o.children)
    hits = 0
    for o in all_objs:
        if "tq_main_lights" in o.keys():
            o["tq_main_lights"] = float(main_lights)
            hits += 1
        if o.type == "MESH" and o.data:
            for slot in o.material_slots:
                m = slot.material
                if m and m.use_nodes and m.node_tree and "tq_light" in m.name.lower():
                    for n in m.node_tree.nodes:
                        if n.type == "GROUP" and n.node_tree and "tq_light" in n.node_tree.name.lower():
                            st_seen = 0
                            t_seen = 0
                            for inp in n.inputs:
                                if inp.name == "tq_main_lights":
                                    inp.default_value = float(main_lights)
                                elif inp.name == "Strength":
                                    inp.default_value = float(strength if st_seen == 0 else max(2.0, strength * 0.06))
                                    st_seen += 1
                                elif inp.name == "Temperature":
                                    if t_seen == 0:
                                        inp.default_value = float(kelvin)
                                    t_seen += 1
    return hits
