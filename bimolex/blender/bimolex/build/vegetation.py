"""OpenScatter vegetation presets with proximity avoidance & Botaniq 5.3 fix."""

import math
from pathlib import Path

import addon_utils
import bmesh
import bpy
from mathutils import Vector

from ..core.collections import move_object_to_collection, remove_collection_tree
from ..core.log import log
from ..io import library as bmx_lib

MASK_COLLECTION = "BMX_Scatter_Masks"
MASK_OBJECT_NAME = "BMX_Grass_Avoid_Mask"
AVOID_USER_COLLECTION = "BMX_Grass_Avoid"

PRESETS = {
    "01_suburban_lawn": {
        "label": "Suburban Lawn (Clover + Daisies)",
        "ground_mat": "GN_Ground/mq_GN501_GROWTH-Lawn.blend",
        "layers": [
            {
                "name": "LawnCut",
                "emitter": "core",
                "gs": [],
                "bq": [
                    r"grass\bq_Grass-Cut_Lolium-perenne_A_spring-summer.blend",
                    r"grass\bq_Grass-Cut_Lolium-perenne_D_spring-summer.blend",
                ],
                "density": 58.0, "dist_min": 0.08, "scale_main": 1.18,
                "smin": 0.52, "smax": 1.55,
                "dn_scale": 0.42, "dn_inf": 0.35, "sn_scale": 0.38, "sn_inf": 0.68,
                "sn_ramp_min": 0.36,
            },
            {
                "name": "LawnStrands",
                "emitter": "full",
                "gs": ["Spring grass set #1_small grass", "Spring grass set #1_small grass 2"],
                "bq": [
                    r"grass\bq_Grass-Strands_Lolium-perenne_A_spring-summer.blend",
                    r"grass\bq_Grass-Strands_Lolium-perenne_B_spring-summer.blend",
                    r"grass\bq_Grass-Strands_Lolium-perenne_C_spring-summer.blend",
                ],
                "density": 250.0, "dist_min": 0.035, "scale_main": 1.48,
                "smin": 0.48, "smax": 1.70,
                "dn_scale": 0.48, "dn_inf": 0.42, "sn_scale": 0.42, "sn_inf": 0.72,
                "sn_ramp_min": 0.34,
            },
            {
                "name": "Clover",
                "emitter": "full",
                "gs": [],
                "bq": [r"weed\bq_Weed_Trifolium-repens_A_spring-summer.blend"],
                "density": 20.0, "dist_min": 0.09, "scale_main": 1.10,
                "smin": 0.58, "smax": 1.50,
                "dn_scale": 0.55, "dn_inf": 0.78, "sn_scale": 0.55, "sn_inf": 0.55,
                "sn_ramp_min": 0.38,
            },
            {
                "name": "Daisy",
                "emitter": "full",
                "gs": [],
                "bq": [r"flowers\bq_Flower_Bellis-perennis_A_spring-summer.blend"],
                "density": 8.0, "dist_min": 0.14, "scale_main": 0.98,
                "smin": 0.58, "smax": 1.48,
                "dn_scale": 0.60, "dn_inf": 0.85, "sn_scale": 0.65, "sn_inf": 0.55,
                "sn_ramp_min": 0.40,
            },
        ],
    },
    "02_wild_meadow": {
        "label": "Wild Meadow (Poppies + Cornflower)",
        "ground_mat": "GN_Ground/mq_GN502_GROWTH-Grass-Clovers.blend",
        "layers": [
            {
                "name": "MeadowGrass",
                "emitter": "full",
                "gs": ["GS Grass 01", "GS Grass 02"],
                "bq": [r"grass\bq_Grass_Bromus-erectus_A_summer.blend"],
                "density": 150.0, "dist_min": 0.045, "scale_main": 1.12,
                "smin": 0.48, "smax": 1.65,
                "dn_scale": 0.42, "dn_inf": 0.65, "sn_scale": 0.38, "sn_inf": 0.75,
                "sn_ramp_min": 0.34,
            },
            {
                "name": "RedPoppies",
                "emitter": "full",
                "gs": ["GS Red poppy 01"],
                "bq": [r"flowers\bq_Flower_Papaver-rhoeas_A_spring-summer-autumn.blend"],
                "density": 22.0, "dist_min": 0.12, "scale_main": 1.12,
                "smin": 0.56, "smax": 1.55,
                "dn_scale": 0.48, "dn_inf": 0.88, "sn_scale": 0.55, "sn_inf": 0.60,
                "sn_ramp_min": 0.38,
            },
            {
                "name": "CornflowerYarrow",
                "emitter": "full",
                "gs": [],
                "bq": [
                    r"flowers\bq_Flower_Centaurea-cyanus_B_spring-summer.blend",
                    r"flowers\bq_Flower_Achillea-millefolium_A_spring-summer.blend",
                ],
                "density": 24.0, "dist_min": 0.11, "scale_main": 1.08,
                "smin": 0.55, "smax": 1.55,
                "dn_scale": 0.52, "dn_inf": 0.86, "dn_invert": True, "sn_scale": 0.58, "sn_inf": 0.62,
                "sn_ramp_min": 0.38,
            },
        ],
    },
    "03_city_park_patch": {
        "label": "City Park (Turf + Dandelions + Pebbles)",
        "ground_mat": "GN_Ground/mq_GN503_GROWTH-Grass-Leaves.blend",
        "layers": [
            {
                "name": "ParkCut",
                "emitter": "core",
                "gs": [],
                "bq": [
                    r"grass\bq_Grass-Cut_Lolium-perenne_A_spring-summer.blend",
                    r"grass\bq_Grass-Cut_Lolium-perenne_D_spring-summer.blend",
                ],
                "density": 24.0, "dist_min": 0.15, "scale_main": 1.05,
                "smin": 0.52, "smax": 1.52,
                "dn_scale": 0.45, "dn_inf": 0.38, "sn_scale": 0.42, "sn_inf": 0.65,
                "sn_ramp_min": 0.36,
            },
            {
                "name": "ParkStrands",
                "emitter": "full",
                "gs": [],
                "bq": [
                    r"grass\bq_Grass-Strands_Lolium-perenne_A_spring-summer.blend",
                    r"grass\bq_Grass-Strands_Lolium-perenne_B_spring-summer.blend",
                    r"grass\bq_Grass-Strands_Lolium-perenne_C_spring-summer.blend",
                ],
                "density": 155.0, "dist_min": 0.045, "scale_main": 1.32,
                "smin": 0.48, "smax": 1.60,
                "dn_scale": 0.48, "dn_inf": 0.38, "sn_scale": 0.45, "sn_inf": 0.68,
                "sn_ramp_min": 0.34,
            },
            {
                "name": "DandelionWeeds",
                "emitter": "full",
                "gs": ["GS Dandelion 01", "GS Dandelion 02", "GS Weed 01"],
                "bq": [
                    r"weed\bq_Weed_Taraxacum-officinale_A_spring-summer.blend",
                    r"weed\bq_Weed_Trifolium-pratense_B_spring-summer.blend",
                ],
                "density": 26.0, "dist_min": 0.09, "scale_main": 1.05,
                "smin": 0.52, "smax": 1.55,
                "dn_scale": 0.58, "dn_inf": 0.82, "sn_scale": 0.62, "sn_inf": 0.58,
                "sn_ramp_min": 0.38,
            },
            {
                "name": "ParkPebbles",
                "emitter": "full",
                "gs": [],
                "bq": [r"rocks\bq_Rock_Granite_A_spring-summer-autumn.blend"],
                "density": 4.5, "dist_min": 0.22, "scale_main": 0.18,
                "smin": 0.45, "smax": 1.50,
                "dn_scale": 0.55, "dn_inf": 0.90, "dn_invert": True, "sn_scale": 0.65, "sn_inf": 0.58,
                "sn_ramp_min": 0.42,
            },
        ],
    },
    "04_woodland_moss_patch": {
        "label": "Woodland Moss (Ferns + Violets + Rocks)",
        "ground_mat": "GN_Ground/mq_GN641_SOIL-Forest-Leafy.blend",
        "layers": [
            {
                "name": "MossCarpet",
                "emitter": "full",
                "gs": ["GS Forest clover 01", "GS Forest clover 02"],
                "bq": [
                    r"mosses-and-lichens\bq_Moss_Rhytidiadelphus-squarrosus_A_spring-summer-autumn.blend",
                    r"mosses-and-lichens\bq_Moss_Rhytidiadelphus-squarrosus_C_spring-summer-autumn.blend",
                ],
                "density": 130.0, "dist_min": 0.045, "scale_main": 1.22,
                "smin": 0.50, "smax": 1.62,
                "dn_scale": 0.46, "dn_inf": 0.85, "sn_scale": 0.45, "sn_inf": 0.68,
                "sn_ramp_min": 0.35,
            },
            {
                "name": "Ferns",
                "emitter": "core",
                "gs": [],
                "bq": [
                    r"plants\bq_Plant_Dryopteris-carthusiana_A_spring-summer-autumn.blend",
                    r"plants\bq_Plant_Dryopteris-carthusiana_B_spring-summer-autumn.blend",
                    r"plants\bq_Plant_Dryopteris-carthusiana_C_spring-summer-autumn.blend",
                    r"plants\bq_Plant_Dryopteris-carthusiana_E_spring-summer-autumn.blend",
                ],
                "density": 12.0, "dist_min": 0.24, "scale_main": 1.02,
                "smin": 0.50, "smax": 1.55,
                "dn_scale": 0.42, "dn_inf": 0.84, "sn_scale": 0.52, "sn_inf": 0.65,
                "sn_ramp_min": 0.36,
            },
            {
                "name": "WoodViolets",
                "emitter": "full",
                "gs": [],
                "bq": [r"flowers\bq_Flower_Viola-reichenbachiana_B_spring-summer.blend"],
                "density": 18.0, "dist_min": 0.10, "scale_main": 1.18,
                "smin": 0.58, "smax": 1.52,
                "dn_scale": 0.62, "dn_inf": 0.88, "sn_scale": 0.68, "sn_inf": 0.58,
                "sn_ramp_min": 0.40,
            },
        ],
    },
    "05_mediterranean_dry": {
        "label": "Mediterranean Dry (Lavender + Stones)",
        "ground_mat": "GN_Ground/mq_GN606_SOIL-Loose.blend",
        "layers": [
            {
                "name": "DryGrass",
                "emitter": "full",
                "gs": ["GS Dryland grass small", "GS Dryland grass medium", "GS Dryland grass dead"],
                "bq": [],
                "density": 105.0, "dist_min": 0.065, "scale_main": 1.12,
                "smin": 0.48, "smax": 1.62,
                "dn_scale": 0.45, "dn_inf": 0.86, "sn_scale": 0.48, "sn_inf": 0.72,
                "sn_ramp_min": 0.34,
            },
            {
                "name": "Lavender",
                "emitter": "core",
                "gs": [],
                "bq": [
                    r"flowers\bq_Flower_Lavandula-angustifolia_B_spring-summer.blend",
                    r"flowers\bq_Flower_Lavandula-angustifolia_C_spring-summer.blend",
                ],
                "density": 12.0, "dist_min": 0.24, "scale_main": 1.00,
                "smin": 0.55, "smax": 1.52,
                "dn_scale": 0.40, "dn_inf": 0.88, "sn_scale": 0.55, "sn_inf": 0.65,
                "sn_ramp_min": 0.38,
            },
            {
                "name": "Wildflowers",
                "emitter": "full",
                "gs": ["GS Dryland meadow flower 01", "GS Rockplain wildflowers 01"],
                "bq": [r"flowers\bq_Flower_Calendula-officinalis_A_spring-summer.blend"],
                "density": 18.0, "dist_min": 0.12, "scale_main": 1.08,
                "smin": 0.55, "smax": 1.52,
                "dn_scale": 0.52, "dn_inf": 0.84, "dn_invert": True, "sn_scale": 0.62, "sn_inf": 0.60,
                "sn_ramp_min": 0.40,
            },
        ],
    },
}

PRESET_ITEMS = tuple((k, v["label"], v["label"]) for k, v in PRESETS.items())


def fix_botaniq_shaders():
    """Zero out Botaniq bq_Vegetation default snow/emission blowup in Blender 5.3."""
    vg = bpy.data.node_groups.get("bq_Vegetation")
    if vg is not None:
        for n in vg.nodes:
            if n.type == "BSDF_PRINCIPLED":
                em = n.inputs.get("Emission Strength")
                if em is not None and not em.is_linked:
                    em.default_value = 0.0
    for m in bpy.data.materials:
        if not m.use_nodes or m.node_tree is None:
            continue
        for n in m.node_tree.nodes:
            if n.type == "GROUP" and n.node_tree and n.node_tree.name == "bq_Vegetation":
                sa = n.inputs.get("Snow Amount")
                if sa is not None and not sa.is_linked:
                    sa.default_value = 0.0


def _ensure_openscatter():
    try:
        addon_utils.enable("bl_ext.user_default.openscatter", default_set=False, persistent=False)
    except Exception:
        pass
    from bl_ext.user_default.openscatter.scatter import functions as gs_fn
    return gs_fn


def _set_inner_input(wrapper_node, socket_name, value):
    if not wrapper_node or not wrapper_node.node_tree:
        return False
    for inner in wrapper_node.node_tree.nodes:
        if inner.bl_idname == "GeometryNodeGroup" and inner.name != "visualizer":
            for s in inner.inputs:
                if s.name == socket_name:
                    s.default_value = value
                    return True
    return False


def _set_wrapper_input(wrapper_node, socket_name, value):
    for s in wrapper_node.inputs:
        if s.name == socket_name:
            s.default_value = value
            return True
    return False


def _tune_musgrave_inner(wrapper_node, scale, seed, ramp_min=None, detail=2.0, roughness=0.55):
    """Configure a Musgrave effect's inner node tree safely (copying if shared across scatter items)."""
    if not wrapper_node or not wrapper_node.node_tree:
        return False
    for inner in wrapper_node.node_tree.nodes:
        if inner.bl_idname == "GeometryNodeGroup" and inner.name != "visualizer":
            for s in inner.inputs:
                if s.name == "Scale":
                    s.default_value = float(scale)
                elif s.name == "Seed":
                    s.default_value = int(seed)
            if inner.node_tree is not None:
                if inner.node_tree.users > 1:
                    inner.node_tree = inner.node_tree.copy()
                for sub in inner.node_tree.nodes:
                    if sub.type == "TEX_NOISE":
                        d_in = sub.inputs.get("Detail")
                        if d_in is not None and not d_in.is_linked:
                            d_in.default_value = float(detail)
                        r_in = sub.inputs.get("Roughness")
                        if r_in is not None and not r_in.is_linked:
                            r_in.default_value = float(roughness)
                    elif ramp_min is not None and sub.type == "VALTORGB":
                        elems = sub.color_ramp.elements
                        if len(elems) >= 1:
                            rm = float(ramp_min)
                            elems[0].color = (rm, rm, rm, 1.0)
            return True
    return False


def _short_asset_label(layer_name, obj_name, fallback_idx=0):
    """Build a compact readable collection suffix for OpenScatter's layer list."""
    clean = obj_name.replace("bq_", "").replace("GS ", "")
    for strip in (
        "_spring-summer-autumn", "_spring-summer", "_summer", "_autumn", "_spring",
        "Spring grass set #1_", "Grass-Cut_", "Grass-Strands_", "Grass_",
        "Weed_", "Flower_", "Moss_", "Plant_", "Rock_",
    ):
        clean = clean.replace(strip, "")
    clean = clean.replace(" ", "_").replace("-", "_").replace(".", "_")
    while "__" in clean:
        clean = clean.replace("__", "_")
    clean = clean.strip("_")
    # Pull trailing variant letter if present (e.g. Lolium_perenne_A -> A)
    parts = [p for p in clean.split("_") if p]
    if parts and len(parts[-1]) == 1 and parts[-1].isalpha():
        tag = parts[-1].upper()
    elif parts and parts[-1].isdigit():
        tag = parts[-1]
    elif clean:
        tag = clean[:12]
    else:
        tag = str(fallback_idx + 1)
    return "%s_%s" % (layer_name, tag)


def _bbox_world(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _append_bbox_box(bm, mn, mx, pad_xy=0.0, z_lo=None, z_hi=None):
    x0, y0 = mn.x - pad_xy, mn.y - pad_xy
    x1, y1 = mx.x + pad_xy, mx.y + pad_xy
    z0 = mn.z if z_lo is None else z_lo
    z1 = mx.z if z_hi is None else z_hi
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        return
    verts = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    faces = (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    )
    for fi in faces:
        bm.faces.new([verts[i] for i in fi])


def _append_world_mesh(bm, obj, pad_z_lo=0.0, pad_z_hi=0.0):
    """Copy an object's actual world-space geometry into bm (exact footprint, hollow fences stay hollow!)."""
    mw = obj.matrix_world
    src_me = obj.data
    vert_map = {}
    for p in src_me.polygons:
        fv = []
        for vi in p.vertices:
            if vi not in vert_map:
                wp = mw @ src_me.vertices[vi].co
                vert_map[vi] = bm.verts.new(wp)
            fv.append(vert_map[vi])
        if len(fv) >= 3:
            try:
                bm.faces.new(fv)
            except ValueError:
                pass


def build_avoidance_mask(context, lawn_objs, pad_xy=0.18):
    """Merge exact world-space geometry of building, paths/driveways, ramps, and bmx_grass_avoid rocks."""
    old = bpy.data.objects.get(MASK_OBJECT_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)

    mask_col = bpy.data.collections.get(MASK_COLLECTION)
    if mask_col is None:
        mask_col = bpy.data.collections.new(MASK_COLLECTION)
        context.scene.collection.children.link(mask_col)

    lawn_set = set(lawn_objs)
    avoid_col = bpy.data.collections.get(AVOID_USER_COLLECTION)
    avoid_col_objs = set(avoid_col.objects) if avoid_col is not None else set()

    bm = bmesh.new()
    obs_count = 0
    ground_cats = {"wall", "floor", "stripfooting", "footing", "stair", "ramp", "column", "structuralcolumn"}

    for obj in context.scene.objects:
        if obj.type != "MESH" or obj.data is None or obj in lawn_set:
            continue
        if obj.get("bmx_tile") or obj.get("bmx_tile_master") or obj.get("bmx_sleme") or obj.get("bmx_oluci"):
            continue
        cat = str(obj.get("bmx_category") or "")
        is_user_avoid = bool(obj.get("bmx_grass_avoid")) or (obj in avoid_col_objs)

        if is_user_avoid:
            _append_world_mesh(bm, obj)
            obs_count += 1
        elif cat == "toposolid":
            # Non-lawn toposolids (behaton walkway, asphalt driveway, etc.)
            _append_world_mesh(bm, obj)
            obs_count += 1
        elif cat in ground_cats:
            mn, mx = _bbox_world(obj)
            if mn.z < 2.2:
                if cat == "floor" and (mx.x - mn.x) > 3.0 and (mx.y - mn.y) > 3.0:
                    # Solid ground floor slab (extrude vertically so grass never grows inside the house)
                    _append_bbox_box(bm, mn, mx, pad_xy=pad_xy, z_lo=-0.8, z_hi=1.5)
                else:
                    # Use exact geometry so perimeter fences, walls, ramps, and stairs stay exact!
                    _append_world_mesh(bm, obj)
                obs_count += 1

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(MASK_OBJECT_NAME + "_mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()

    mask_obj = bpy.data.objects.new(MASK_OBJECT_NAME, me)
    mask_obj.hide_viewport = True
    mask_obj.hide_render = True
    mask_obj.hide_select = True
    mask_col.objects.link(mask_obj)
    log("Built exact grass avoidance mask from %d obstacle(s) (%d polys)" % (obs_count, len(me.polygons)))
    return mask_obj


def _load_gs_objects(gs_lib, obj_names, col):
    if not obj_names or not gs_lib.is_file():
        return []
    with bpy.data.libraries.load(str(gs_lib), link=False) as (df, dt):
        avail = set(df.objects)
        dt.objects = [n for n in obj_names if n in avail]
    loaded = []
    for obj in dt.objects:
        if obj is not None and not isinstance(obj, str):
            col.objects.link(obj)
            obj.hide_viewport = False
            obj.hide_render = False
            loaded.append(obj)
    return loaded


def _load_bq_objects(bq_base, rel_paths, col):
    loaded = []
    for rel in rel_paths:
        fp = bq_base / rel
        if not fp.is_file():
            log("WARN missing Botaniq asset: %s" % fp)
            continue
        with bpy.data.libraries.load(str(fp), link=False) as (df, dt):
            dt.objects = [n for n in df.objects if "proxy" not in n.lower()]
        for obj in dt.objects:
            if obj is not None and not isinstance(obj, str) and obj.type == "MESH":
                col.objects.link(obj)
                obj.hide_viewport = False
                obj.hide_render = False
                loaded.append(obj)
    return loaded


def find_lawn_targets(context):
    """Auto-detect ONLY lawn/grass toposolids (exclude behaton/asphalt/stone), or selected mesh(es)."""
    lawns = []
    for obj in context.scene.objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        if obj.get("bmx_category") == "toposolid":
            tname = str(obj.get("bmx_type") or "").lower()
            if any(ex in tname for ex in ("behaton", "asfalt", "asphalt", "kamen", "stone", "plocic", "prilaz", "staza")):
                continue
            if any(k in tname for k in ("trava", "humus", "lawn", "grass", "teren", "zemlja")):
                lawns.append(obj)
    if lawns:
        return lawns
    return [o for o in context.selected_objects if o.type == "MESH" and o.data is not None]


def clear_vegetation(context):
    """Remove Bimolex OpenScatter vegetation, source collections, and avoidance masks."""
    removed = 0
    for col in [c for c in list(bpy.data.collections) if c.name.startswith("BMX_Veg_") or c.name == MASK_COLLECTION]:
        removed += remove_collection_tree(col, remove_objects=True)
    for obj in [o for o in list(bpy.data.objects) if o.get("bmx_veg_scatter") or o.name == MASK_OBJECT_NAME]:
        try:
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1
        except Exception:
            pass
    # Clear OpenScatter scatter_items on any surface that had Bimolex layers
    for obj in list(bpy.data.objects):
        gs_data = getattr(obj, "gscatter", None)
        if gs_data is not None and hasattr(gs_data, "scatter_items"):
            items = gs_data.scatter_items
            for idx in range(len(items) - 1, -1, -1):
                si = items[idx]
                if si.obj is None or si.obj.name.startswith("GScatter") or si.obj.get("bmx_veg_scatter"):
                    if si.obj is not None:
                        try:
                            bpy.data.objects.remove(si.obj, do_unlink=True)
                        except Exception:
                            pass
                    items.remove(idx)
    return removed


def _collect_avoid_boxes_2d(context, lawn_objs, lawn_top_z, margin=0.02):
    """Collect exact 2D XY exclusion boxes for above-ground obstacles (skipping buried footings!)."""
    lawn_set = set(lawn_objs)
    avoid_col = bpy.data.collections.get(AVOID_USER_COLLECTION)
    avoid_col_objs = set(avoid_col.objects) if avoid_col is not None else set()
    ground_cats = {"floor", "stripfooting", "footing", "stair", "ramp", "column", "structuralcolumn"}
    boxes = []

    for obj in context.scene.objects:
        if obj.type != "MESH" or obj.data is None or obj in lawn_set:
            continue
        if obj.get("bmx_tile") or obj.get("bmx_tile_master") or obj.get("bmx_sleme") or obj.get("bmx_oluci"):
            continue
        cat = str(obj.get("bmx_category") or "")
        is_user_avoid = bool(obj.get("bmx_grass_avoid")) or (obj in avoid_col_objs)

        if is_user_avoid:
            mn, mx = _bbox_world(obj)
            if mx.z < lawn_top_z - 0.04:
                continue
            pad = margin + 0.02
            boxes.append((mn.x - pad, mn.y - pad, mx.x + pad, mx.y + pad, "rock"))
        elif cat == "toposolid":
            mn, mx = _bbox_world(obj)
            if mx.z < lawn_top_z - 0.04:
                continue
            boxes.append((mn.x - margin, mn.y - margin, mx.x + margin, mx.y + margin, "path"))
        elif cat == "wall":
            mn, mx = _bbox_world(obj)
            if mx.z < lawn_top_z - 0.04 or mn.z >= 1.5:
                continue
            # Per-polygon thin box so hollow perimeter fence stays HOLLOW!
            dx, dy = mx.x - mn.x, mx.y - mn.y
            if dx > 12.0 and dy > 12.0:
                mw = obj.matrix_world
                for p in obj.data.polygons:
                    wpts = [mw @ obj.data.vertices[vi].co for vi in p.vertices]
                    px0, py0 = min(v.x for v in wpts), min(v.y for v in wpts)
                    px1, py1 = max(v.x for v in wpts), max(v.y for v in wpts)
                    if (px1 - px0) < 0.8 or (py1 - py0) < 0.8:
                        boxes.append((px0 - margin, py0 - margin, px1 + margin, py1 + margin, "fence"))
            else:
                boxes.append((mn.x - margin, mn.y - margin, mx.x + margin, mx.y + margin, "wall"))
        elif cat in ground_cats:
            mn, mx = _bbox_world(obj)
            # Ignore buried underground foundations/footings so grass hugs the exterior facade!
            if mx.z < lawn_top_z - 0.04 or mn.z >= 1.5:
                continue
            boxes.append((mn.x - margin, mn.y - margin, mx.x + margin, mx.y + margin, cat))
    return boxes


def _point_in_any_box(x, y, boxes):
    for x0, y0, x1, y1, kind in boxes:
        if x0 <= x <= x1 and y0 <= y <= y1:
            if kind == "rock":
                # Smooth oval clearing around rocks instead of sharp square
                cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                rx, ry = max(0.5 * (x1 - x0), 1e-4), max(0.5 * (y1 - y0), 1e-4)
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    return True
            else:
                return True
    return False


def _create_top_surface_emitter(
    surf,
    mask_col,
    avoid_boxes,
    core_boxes=None,
    grid_step=0.10,
    outer_inset=0.08,
    core_outer_inset=0.34,
):
    """Build ONE carved +Z lawn emitter mesh with a BMX_Core vertex group for wide-margin inner layers."""
    mn, mx = _bbox_world(surf)
    z_top = mx.z + 0.002

    x0 = mn.x + outer_inset
    x1 = mx.x - outer_inset
    y0 = mn.y + outer_inset
    y1 = mx.y - outer_inset
    if x1 <= x0 or y1 <= y0:
        x0, x1, y0, y1 = mn.x, mx.x, mn.y, mx.y

    nx = max(4, int(math.ceil((x1 - x0) / grid_step)))
    ny = max(4, int(math.ceil((y1 - y0) / grid_step)))
    dx = (x1 - x0) / float(nx)
    dy = (y1 - y0) / float(ny)

    bm = bmesh.new()
    vgrid = {}

    def _v(ix, iy):
        key = (ix, iy)
        v = vgrid.get(key)
        if v is None:
            v = bm.verts.new((x0 + ix * dx, y0 + iy * dy, z_top))
            vgrid[key] = v
        return v

    kept = 0
    for ix in range(nx):
        cx = x0 + (ix + 0.5) * dx
        for iy in range(ny):
            cy = y0 + (iy + 0.5) * dy
            if _point_in_any_box(cx, cy, avoid_boxes):
                continue
            bm.faces.new((_v(ix, iy), _v(ix + 1, iy), _v(ix + 1, iy + 1), _v(ix, iy + 1)))
            kept += 1

    # NEVER call bmesh.ops.recalc_face_normals() on an open 2D flat sheet — it flips faces to -Z!
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()

    ename = "BMX_Grass_Emitter_%s" % (surf.name[:20])
    me = bpy.data.meshes.new(ename + "_mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()
    if len(me.polygons) > 0:
        assert all(p.normal.z > 0.99 for p in me.polygons), "Emitter %s has non-+Z normals!" % ename

    emitter = bpy.data.objects.new(ename, me)
    emitter.hide_viewport = True
    emitter.hide_render = True
    emitter.hide_select = True
    emitter["bmx_veg_scatter"] = True
    mask_col.objects.link(emitter)

    # Create BMX_Core vertex group on this single emitter so core layers stay masked without a hidden 2nd emitter
    c_boxes = core_boxes if core_boxes is not None else avoid_boxes
    x0_core = mn.x + core_outer_inset
    x1_core = mx.x - core_outer_inset
    y0_core = mn.y + core_outer_inset
    y1_core = mx.y - core_outer_inset
    vg = emitter.vertex_groups.new(name="BMX_Core")
    for v in emitter.data.vertices:
        vx, vy = v.co.x, v.co.y
        in_core_bounds = (x0_core <= vx <= x1_core and y0_core <= vy <= y1_core)
        blocked = _point_in_any_box(vx, vy, c_boxes)
        vg.add([v.index], 1.0 if (in_core_bounds and not blocked) else 0.0, "REPLACE")

    log("Built single carved +Z emitter '%s': %d/%d cells kept (area=%.1f m², z=%.4f, vg=BMX_Core)" % (
        ename, kept, nx * ny, kept * dx * dy, z_top
    ))
    return emitter, kept * dx * dy


def scatter_vegetation(context, preset_id="01_suburban_lawn", target_objs=None, avoid_margin=0.02, density_scale=1.0):
    """Scatter per-asset OpenScatter layers on a SINGLE carved +Z emitter per lawn (with BMX_Core VG + unique seeds)."""
    preset = PRESETS.get(preset_id) or PRESETS["01_suburban_lawn"]
    if target_objs is None:
        target_objs = find_lawn_targets(context)
    if not target_objs:
        raise RuntimeError("No lawn toposolid found. Select a ground mesh or use RS TP-01 Teren Humus + Trava.")

    asset_lib = bmx_lib.find_asset_library()
    if asset_lib is None:
        raise RuntimeError("Blender AssetLibrary not found.")
    gs_lib = asset_lib / "04_Vegetation" / "PlantLibrary_BD3D" / "geoscatter_plantlibrary.blend"
    bq_base = asset_lib / "04_Vegetation" / "Botaniq" / "blends" / "models"

    gs_fn = _ensure_openscatter()
    clear_vegetation(context)

    # Apply preset Materialiq ground shader (Bump Only, 3D triplanar, untouched node graph)
    gmat = bmx_lib.load_materialiq_shader(
        asset_lib,
        preset["ground_mat"],
        name_override="MQ_Lawn_Ground",
        value_mul=0.84,
        sat_mul=0.92,
        min_roughness=0.84,
    )
    for surf in target_objs:
        if gmat is not None:
            surf.data.materials.clear()
            surf.data.materials.append(gmat)

    mask_col = bpy.data.collections.get(MASK_COLLECTION)
    if mask_col is None:
        mask_col = bpy.data.collections.new(MASK_COLLECTION)
        context.scene.collection.children.link(mask_col)

    full_margin = float(avoid_margin)
    core_margin = full_margin + 0.28

    emitters = []
    total_full_area = 0.0
    for surf in target_objs:
        _, surf_mx = _bbox_world(surf)
        lawn_top_z = surf_mx.z
        full_boxes = _collect_avoid_boxes_2d(context, target_objs, lawn_top_z, margin=full_margin)
        core_boxes = _collect_avoid_boxes_2d(context, target_objs, lawn_top_z, margin=core_margin)
        em_single, area_full = _create_top_surface_emitter(
            surf,
            mask_col,
            full_boxes,
            core_boxes=core_boxes,
            grid_step=0.10,
            outer_inset=0.08,
            core_outer_inset=0.34,
        )
        emitters.append((surf, em_single, area_full))
        total_full_area += area_full
        log("Collected %d 2D avoidance zone(s) for %s (margin=%.2fm / core=%.2fm)" % (
            len(full_boxes), surf.name, full_margin, core_margin
        ))

    # Keep lush density while respecting 6 GB RTX 2060 VRAM on large plots
    area_factor = min(1.0, (260.0 / max(total_full_area, 1.0)) ** 0.30) * float(density_scale)
    log("Vegetation '%s': target=%d mesh(es), carved_area=%.1f m², area_factor=%.2f" % (
        preset_id, len(target_objs), total_full_area, area_factor
    ))

    created_layers = 0
    seed_idx = 0
    G = context.scene.gscatter

    for orig_surf, em_single, _ in emitters:
        if len(em_single.data.polygons) == 0:
            log("SKIP lawn %s: emitter has 0 polygons" % orig_surf.name)
            continue

        bpy.ops.object.select_all(action="DESELECT")
        em_single.select_set(True)
        context.view_layer.objects.active = em_single
        G.scatter_surface = em_single

        for ly in preset["layers"]:
            tmp_col = bpy.data.collections.new("_BMX_Veg_TmpLoad")
            loaded_gs = _load_gs_objects(gs_lib, ly.get("gs", []), tmp_col)
            loaded_bq = _load_bq_objects(bq_base, ly.get("bq", []), tmp_col)
            layer_assets = loaded_gs + loaded_bq
            if not layer_assets:
                bpy.data.collections.remove(tmp_col)
                continue

            density_each = (float(ly["density"]) * area_factor) / float(len(layer_assets))
            used_names = {}

            for asset_idx, asset_obj in enumerate(layer_assets):
                # Build a clean 1-object collection per individual asset so OpenScatter exposes each asset & seed
                base_label = _short_asset_label(ly["name"], asset_obj.name, fallback_idx=asset_idx)
                col_name = "BMX_Veg_%s" % base_label
                if col_name in used_names or col_name in bpy.data.collections:
                    cnt = used_names.get(col_name, 1) + 1
                    used_names[col_name] = cnt
                    col_name = "BMX_Veg_%s_%d" % (base_label, cnt)
                else:
                    used_names[col_name] = 1

                asset_col = bpy.data.collections.new(col_name)
                try:
                    tmp_col.objects.unlink(asset_obj)
                except Exception:
                    pass
                asset_col.objects.link(asset_obj)

                G.scatter_surface = em_single
                gs_fn.scatter_collection(asset_col, "system.default")
                si = em_single.gscatter.scatter_items[-1]
                em_single.gscatter.scatter_index = len(em_single.gscatter.scatter_items) - 1
                si.obj["bmx_veg_scatter"] = True
                si.obj.hide_viewport = False
                si.obj.hide_render = False

                mod = next((m for m in si.obj.modifiers if m.type == "NODES"), None)
                if mod is None or mod.node_group is None:
                    seed_idx += 1
                    continue
                main_nt = mod.node_group.nodes["GScatter"].node_tree

                # Base Distribution with unique prime-strided seed
                dist_nt = main_nt.nodes["DISTRIBUTION"].node_tree
                d0 = dist_nt.nodes.get("0_group")
                if d0 is not None:
                    _set_inner_input(d0, "Density", density_each)
                    _set_inner_input(d0, "Distance Min", float(ly["dist_min"]))
                    _set_inner_input(d0, "Seed", int(101 + seed_idx * 37))
                    _set_inner_input(d0, "Viewport Display %", 100.0)

                # Organic Musgrave patchiness on Distribution (unique seed + fractal detail)
                G.active_category = "DISTRIBUTION"
                bpy.ops.gscatter.add_effect(type="system.musgrave")
                d_groups = sorted(
                    [n for n in dist_nt.nodes if n.bl_idname == "GeometryNodeGroup"],
                    key=lambda n: n.name,
                )
                if len(d_groups) >= 2:
                    dn = d_groups[-1]
                    dn_scale = float(ly["dn_scale"]) * (0.90 + 0.06 * (asset_idx % 4))
                    _tune_musgrave_inner(dn, scale=dn_scale, seed=int(31 + seed_idx * 53), ramp_min=None, detail=2.0, roughness=0.55)
                    _set_wrapper_input(dn, "_influence", float(ly["dn_inf"]))
                    _set_wrapper_input(dn, "_blend_type", "MULTIPLY")
                    _set_wrapper_input(dn, "_invert", bool(ly.get("dn_invert", False)))

                # Mask core layers with BMX_Core vertex group on the same single emitter
                if ly.get("emitter") == "core":
                    G.active_category = "DISTRIBUTION"
                    bpy.ops.gscatter.add_effect(type="system.weight_mask")
                    d_groups_wm = sorted(
                        [n for n in dist_nt.nodes if n.bl_idname == "GeometryNodeGroup"],
                        key=lambda n: n.name,
                    )
                    if len(d_groups_wm) >= 3:
                        wm = d_groups_wm[-1]
                        _set_inner_input(wm, "Weight Map", "BMX_Core")
                        _set_wrapper_input(wm, "_influence", 1.0)
                        _set_wrapper_input(wm, "_blend_type", "MULTIPLY")

                # Organic Scale randomization + macro Musgrave height waves (unique seeds)
                scale_nt = main_nt.nodes["SCALE"].node_tree
                s0 = scale_nt.nodes.get("0_group")
                if s0 is not None:
                    _set_inner_input(s0, "Min", float(ly["smin"]))
                    _set_inner_input(s0, "Max", float(ly["smax"]))
                    _set_inner_input(s0, "Seed", int(53 + seed_idx * 41))
                s1 = scale_nt.nodes.get("1_group")
                if s1 is not None:
                    _set_inner_input(s1, "Main", float(ly["scale_main"]))

                G.active_category = "SCALE"
                bpy.ops.gscatter.add_effect(type="system.musgrave")
                s_groups = sorted(
                    [n for n in scale_nt.nodes if n.bl_idname == "GeometryNodeGroup"],
                    key=lambda n: n.name,
                )
                if len(s_groups) >= 3:
                    sn = s_groups[-1]
                    sn_scale = float(ly["sn_scale"]) * (0.88 + 0.07 * (asset_idx % 4))
                    sn_ramp_min = float(ly.get("sn_ramp_min", 0.35))
                    _tune_musgrave_inner(sn, scale=sn_scale, seed=int(71 + seed_idx * 61), ramp_min=sn_ramp_min, detail=2.0, roughness=0.55)
                    _set_wrapper_input(sn, "_influence", float(ly["sn_inf"]))
                    _set_wrapper_input(sn, "_blend_type", "MULTIPLY")

                # Independent random Z-rotation seed per individual asset
                rot_nt = main_nt.nodes["ROTATION"].node_tree
                r2 = rot_nt.nodes.get("2_group")
                if r2 is not None:
                    _set_inner_input(r2, "Seed", int(89 + seed_idx * 47))

                created_layers += 1
                seed_idx += 1

            bpy.data.collections.remove(tmp_col)

    # Keep the single emitter active in OpenScatter so the user immediately sees ALL layers
    if emitters:
        first_em = emitters[0][1]
        G.scatter_surface = first_em
        try:
            bpy.ops.object.select_all(action="DESELECT")
            first_em.select_set(True)
            context.view_layer.objects.active = first_em
        except Exception:
            pass

    fix_botaniq_shaders()
    return created_layers, emitters[0][1].name if emitters else MASK_OBJECT_NAME
