"""Asset library loaders: Archi Glass Krupaja, Materialiq shaders, and roof tile presets."""

import os
import traceback
from pathlib import Path

import bpy

from ..core.log import log
from ..settings import addon_prefs

MATERIAL_TAG = "bmx_mat_key"
ARCHI_GLASS_NAME = "Archi Glass Krupaja"
DEFAULT_ASSET_LIB = Path.home() / "Documents" / "Blender" / "AssetLibrary"

ROOF_TILE_PRESETS = {
    "ceramic": {
        "subdir": "ceramic-roof_79f3ec57-8129-4238-bf68-f9143816a9dd",
        "blend": "ceramic-roof_3b9ffebe-86df-4527-8891-105b198e4095.blend",
        "collection": "Ceramic Roof",
    },
    "corrugated_wavy": {
        "subdir": "corrugate-roof-p_5b11aba7-7511-4a6d-88e8-f7dd9410a261",
        "blend": "corrugate-roof-panel-wavy_2K_44e489f5-e471-4cf6-9af1-e59b6ab96cd9.blend",
        "collection": "Corrugate Roof Panel Wavy",
    },
    "corrugated_square": {
        "subdir": "corrugate-roof-p_87278e8b-36c2-4fe9-ae9c-c2659f1b2d1a",
        "blend": "corrugate-roof-panel-square_2K_60eb5459-db8f-45c5-8877-4c12156f30bd.blend",
        "collection": "Corrugate Roof Panel Square",
    },
}


def project_root():
    """Return bimolex/ folder (contains assets/ and config/)."""
    here = Path(__file__).resolve()
    for p in (here.parent.parent.parent.parent, here.parent.parent.parent, here.parent.parent):
        if (p / "config" / "material_map.json").is_file() or (p / "assets" / "models").is_dir():
            return p
    return here.parent.parent.parent


def repo_root():
    """Return monorepo root (contains bimolex/, catalogs/, asset-bridge/)."""
    p = project_root()
    if (p.parent / "catalogs").is_dir() or (p.parent / "asset-bridge").is_dir():
        return p.parent
    return p


def find_bimobject_dir(prefs=None):
    """Return dual-format assets_bimobject/ directory."""
    if prefs is None:
        prefs = addon_prefs()
    if prefs is not None and getattr(prefs, "bimobject_assets_dir", ""):
        p = Path(bpy.path.abspath(prefs.bimobject_assets_dir))
        if p.is_dir():
            return p
    return repo_root() / "assets_bimobject"


def material_map_path():
    prefs = addon_prefs()
    if prefs is not None and getattr(prefs, "material_map_path", ""):
        cand = Path(bpy.path.abspath(prefs.material_map_path))
        if cand.is_file():
            return cand
    return project_root() / "config" / "material_map.json"


def find_asset_library(prefs=None):
    if prefs is None:
        prefs = addon_prefs()
    if prefs is not None and getattr(prefs, "asset_library_dir", ""):
        p = Path(bpy.path.abspath(prefs.asset_library_dir))
        if p.is_dir():
            return p
    try:
        libs = list(bpy.context.preferences.filepaths.asset_libraries)
        for lib in libs:
            if lib.name.lower() == "main" and lib.path and Path(lib.path).is_dir():
                return Path(lib.path)
        for lib in libs:
            if lib.path and Path(lib.path).is_dir():
                return Path(lib.path)
    except Exception:
        pass
    # Discover from installed engon pack paths (walk upward for shared AssetLibrary root)
    try:
        import sys
        engon_mod = sys.modules.get("bl_ext.user_default.engon")
        if engon_mod is not None:
            reg = getattr(engon_mod, "asset_registry", None)
            if reg is not None and getattr(reg, "instance", None) is not None:
                for pp in reg.instance.get_packs_paths():
                    cur = Path(pp).resolve()
                    for _ in range(5):
                        if (cur / "02_Materials").is_dir() or (cur / "07_EngonPacks").is_dir():
                            return cur
                        if cur.parent == cur:
                            break
                        cur = cur.parent
    except Exception:
        pass
    return DEFAULT_ASSET_LIB if DEFAULT_ASSET_LIB.is_dir() else None


def _build_archi_glass_programmatic(name=ARCHI_GLASS_NAME):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (620, 0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (380, 0)
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (120, -140)
    transp.inputs["Color"].default_value = (0.97, 0.985, 0.99, 1.0)

    glass = nt.nodes.new("ShaderNodeBsdfGlass")
    glass.location = (120, 120)
    glass.inputs["Color"].default_value = (0.985, 0.995, 0.995, 1.0)
    glass.inputs["IOR"].default_value = 1.52

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-680, 60)

    noise_wave = nt.nodes.new("ShaderNodeTexNoise")
    noise_wave.location = (-420, 20)
    noise_wave.inputs["Scale"].default_value = 1.45
    noise_wave.inputs["Detail"].default_value = 1.5
    noise_wave.inputs["Roughness"].default_value = 0.40
    nt.links.new(tc.outputs["Object"], noise_wave.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-160, 20)
    bump.inputs["Strength"].default_value = 0.022
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise_wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], glass.inputs["Normal"])

    noise_rg = nt.nodes.new("ShaderNodeTexNoise")
    noise_rg.location = (-420, 240)
    noise_rg.inputs["Scale"].default_value = 2.8
    noise_rg.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], noise_rg.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-160, 240)
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.008
    mr.inputs["To Max"].default_value = 0.032
    nt.links.new(noise_rg.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], glass.inputs["Roughness"])

    lp = nt.nodes.new("ShaderNodeLightPath")
    lp.location = (-160, -240)
    m_max = nt.nodes.new("ShaderNodeMath")
    m_max.location = (120, -280)
    m_max.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Shadow Ray"], m_max.inputs[0])
    nt.links.new(lp.outputs["Is Diffuse Ray"], m_max.inputs[1])

    nt.links.new(m_max.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(glass.outputs["BSDF"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def load_archi_glass_krupaja(asset_lib_dir=None):
    existing = bpy.data.materials.get(ARCHI_GLASS_NAME)
    if existing is not None and existing.get(MATERIAL_TAG) == "archi_glass_krupaja":
        return existing
    if existing is not None:
        return existing

    if asset_lib_dir is None:
        asset_lib_dir = find_asset_library()

    if asset_lib_dir is not None:
        fp = Path(asset_lib_dir) / "02_Materials" / "Archi_Glass_Krupaja.blend"
        if fp.is_file():
            try:
                before = set(bpy.data.materials)
                with bpy.data.libraries.load(str(fp), link=False) as (src, dst):
                    if ARCHI_GLASS_NAME in src.materials:
                        dst.materials = [ARCHI_GLASS_NAME]
                    elif src.materials:
                        dst.materials = [src.materials[0]]
                new_mats = [m for m in bpy.data.materials if m not in before]
                if new_mats:
                    mat = new_mats[0]
                    mat.name = ARCHI_GLASS_NAME
                    mat[MATERIAL_TAG] = "archi_glass_krupaja"
                    log("Loaded Archi Glass Krupaja from AssetLibrary")
                    return mat
            except Exception:
                log("Failed loading Archi_Glass_Krupaja.blend, falling back:\n" + traceback.format_exc())

    mat = _build_archi_glass_programmatic(ARCHI_GLASS_NAME)
    mat[MATERIAL_TAG] = "archi_glass_krupaja"
    log("Built Archi Glass Krupaja programmatically (fallback)")
    return mat


def apply_safe_materialiq_tuning(
    mat,
    value_mul=1.0,
    sat_mul=1.0,
    min_roughness=None,
    bump_scale=None,
    map_scale=None,
):
    """Apply safe BUMP displacement, 3D triplanar mapping (PlanarZ=0), and gentle tuning without mutating assets on disk."""
    try:
        mat.displacement_method = "BUMP"
    except Exception:
        pass
    if not mat.use_nodes or mat.node_tree is None:
        return mat
    nt = mat.node_tree
    for n in nt.nodes:
        if n.type == "GROUP" and (
            "mq_Mapping" in n.name
            or (n.node_tree is not None and "mapping" in n.node_tree.name.lower())
        ):
            for inp in n.inputs:
                low_name = inp.name.lower()
                if "planar" in low_name and "z" in low_name:
                    try:
                        inp.default_value = 0.0
                    except Exception:
                        pass
    if bump_scale is not None:
        for n in nt.nodes:
            if n.type == "NORMAL_MAP" and "Strength" in n.inputs:
                n.inputs["Strength"].default_value *= float(bump_scale)
            elif n.type == "GROUP" and "mq_Displacement" in n.name:
                if "Strength" in n.inputs:
                    n.inputs["Strength"].default_value *= float(bump_scale)
    if map_scale is not None:
        for n in nt.nodes:
            if n.type == "GROUP" and "mq_Mapping" in n.name:
                for inp in n.inputs:
                    if "Mapping" in inp.name and "Scale" in inp.name:
                        try:
                            inp.default_value = float(map_scale)
                        except Exception:
                            pass
    if value_mul != 1.0 or sat_mul != 1.0 or min_roughness is not None:
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            bc = bsdf.inputs.get("Base Color")
            if bc is not None and (value_mul != 1.0 or sat_mul != 1.0):
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = float(sat_mul)
                hsv.inputs["Value"].default_value = float(value_mul)
                if bc.is_linked:
                    src_sock = bc.links[0].from_socket
                    nt.links.remove(bc.links[0])
                    nt.links.new(src_sock, hsv.inputs["Color"])
                else:
                    hsv.inputs["Color"].default_value = bc.default_value
                nt.links.new(hsv.outputs["Color"], bc)
            rg = bsdf.inputs.get("Roughness")
            if rg is not None and min_roughness is not None:
                if rg.is_linked:
                    mnode = nt.nodes.new("ShaderNodeMath")
                    mnode.operation = "MAXIMUM"
                    mnode.inputs[1].default_value = float(min_roughness)
                    src_sock = rg.links[0].from_socket
                    nt.links.remove(rg.links[0])
                    nt.links.new(src_sock, mnode.inputs[0])
                    nt.links.new(mnode.outputs["Value"], rg)
                else:
                    rg.default_value = max(float(rg.default_value), float(min_roughness))
    return mat


def load_materialiq_shader(
    asset_lib_dir,
    rel_path,
    name_override=None,
    value_mul=1.0,
    sat_mul=1.0,
    min_roughness=None,
    bump_scale=None,
    map_scale=None,
):
    """Load & tune a Materialiq shader once, cached by bmx_mat_key to prevent duplicates."""
    cache_key = "mq:%s:%s" % (name_override or "", rel_path)
    for m in bpy.data.materials:
        try:
            if m.get(MATERIAL_TAG) == cache_key:
                return m
        except Exception:
            continue

    if asset_lib_dir is None:
        return None
    fp = Path(asset_lib_dir) / "02_Materials" / "Materialiq" / "blends" / "materials" / rel_path
    if not fp.is_file():
        log("WARN missing Materialiq file: %s" % fp)
        return None

    try:
        before = set(bpy.data.materials)
        with bpy.data.libraries.load(str(fp), link=False) as (df, dt):
            dt.materials = list(df.materials[:1])
        new_mats = [m for m in bpy.data.materials if m not in before]
        if not new_mats:
            return None
        mat = new_mats[0]
    except Exception:
        log("WARN failed loading Materialiq %s:\n%s" % (fp, traceback.format_exc()))
        return None

    if name_override:
        mat.name = name_override
    mat[MATERIAL_TAG] = cache_key

    apply_safe_materialiq_tuning(
        mat,
        value_mul=value_mul,
        sat_mul=sat_mul,
        min_roughness=min_roughness,
        bump_scale=bump_scale,
        map_scale=map_scale,
    )

    log("Loaded Materialiq shader: %s (%s)" % (mat.name, rel_path))
    return mat


def load_blend_material_by_name(blend_path, mat_name, name_override=None, cache_key=None, min_roughness=None, value_mul=1.0, sat_mul=1.0):
    """Load a named material from a shared library .blend (EPBR / Raw_PBR_Catalog) with safe tuning."""
    ck = cache_key or ("ext:%s:%s" % (name_override or "", mat_name))
    for m in bpy.data.materials:
        try:
            if m.get(MATERIAL_TAG) == ck:
                return m
        except Exception:
            continue
    fp = Path(blend_path)
    if not fp.is_file():
        log("WARN missing external material blend: %s" % fp)
        return None
    try:
        before = set(bpy.data.materials)
        with bpy.data.libraries.load(str(fp), link=False) as (df, dt):
            if mat_name in df.materials:
                dt.materials = [mat_name]
            else:
                matches = [n for n in df.materials if mat_name.lower() in n.lower()]
                if not matches:
                    log("WARN material '%s' not found in %s" % (mat_name, fp))
                    return None
                dt.materials = [matches[0]]
        new_mats = [m for m in bpy.data.materials if m not in before]
        if not new_mats:
            return None
        mat = new_mats[0]
    except Exception:
        log("WARN failed loading '%s' from %s:\n%s" % (mat_name, fp, traceback.format_exc()))
        return None
    if name_override:
        mat.name = name_override
    mat[MATERIAL_TAG] = ck
    try:
        mat.displacement_method = "BUMP"
    except Exception:
        pass
    if mat.use_nodes and mat.node_tree is not None and (value_mul != 1.0 or sat_mul != 1.0 or min_roughness is not None):
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            bc = bsdf.inputs.get("Base Color")
            if bc is not None and (value_mul != 1.0 or sat_mul != 1.0):
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = float(sat_mul)
                hsv.inputs["Value"].default_value = float(value_mul)
                if bc.is_linked:
                    src_sock = bc.links[0].from_socket
                    nt.links.remove(bc.links[0])
                    nt.links.new(src_sock, hsv.inputs["Color"])
                else:
                    hsv.inputs["Color"].default_value = bc.default_value
                nt.links.new(hsv.outputs["Color"], bc)
            rg = bsdf.inputs.get("Roughness")
            if rg is not None and min_roughness is not None and not rg.is_linked:
                rg.default_value = max(float(rg.default_value), float(min_roughness))
    log("Loaded external library shader: %s (%s)" % (mat.name, fp.name))
    return mat


def find_roof_tile_blend(preset):
    info = ROOF_TILE_PRESETS.get(preset) or ROOF_TILE_PRESETS["ceramic"]
    root = project_root()
    cand = root / "assets" / "models" / info["subdir"] / info["blend"]
    if cand.is_file():
        return cand, info["collection"]
    return None, info["collection"]


def load_roof_tiles(preset):
    path, coll_name = find_roof_tile_blend(preset)
    out = {"root": None, "coll": None, "path": str(path) if path else None}
    if path is None:
        log("WARN roof tile blend not found for preset '%s'" % preset)
        return out
    try:
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            if coll_name and coll_name in src.collections:
                dst.collections = [coll_name]
            elif src.collections:
                dst.collections = [src.collections[0]]
        coll = dst.collections[0] if dst.collections else None
        if coll is None or isinstance(coll, str):
            return out
        out["coll"] = coll
        out["root"] = next((o for o in coll.objects if o.parent is None), None)
        if out["root"] is None and coll.objects:
            out["root"] = coll.objects[0]
    except Exception:
        log("WARN roof tile load failed from %s:\n%s" % (path, traceback.format_exc()))
    return out


def drop_collection(coll):
    if coll is None:
        return
    try:
        for o in list(coll.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(coll)
    except Exception:
        log("WARN failed dropping temp collection:\n" + traceback.format_exc())
