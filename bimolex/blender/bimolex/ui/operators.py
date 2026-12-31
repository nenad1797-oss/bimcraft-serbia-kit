"""Operators behind the Bimolex sidebar panel."""

import os

import bpy
from mathutils import Vector

from ..build import (
    archviz as bmx_archviz,
    import_bim,
    materials as bmx_materials,
    roof_details as bmx_roof_details,
    tiles as bmx_tiles,
    vegetation as bmx_veg,
)
from ..core.collections import remove_collection_tree
from ..core.log import log
from ..io import bimcraft as bmx_io
from ..io import library as bmx_lib
from ..model import floors
from ..model.roof_extract import extract_roof_slopes
from ..settings import addon_prefs


def _cycles_archviz_setup(context):
    scene = context.scene
    scene.render.engine = "CYCLES"

    gpu_enabled = False
    active_backend = None
    try:
        cycles_addon = context.preferences.addons.get("cycles")
        if cycles_addon is not None:
            cp = cycles_addon.preferences
            for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
                try:
                    cp.compute_device_type = backend
                    cp.get_devices()
                    gpu_devs = [d for d in cp.devices if d.type == backend]
                    if gpu_devs:
                        for d in cp.devices:
                            d.use = (d.type == backend)
                        if backend == "ONEAPI" and hasattr(cp, "use_oneapi_embree"):
                            try:
                                cp.use_oneapi_embree = True
                            except Exception:
                                pass
                        scene.cycles.device = "GPU"
                        gpu_enabled = True
                        active_backend = backend
                        log("Cycles GPU enabled: %s (%s)" % (backend, gpu_devs[0].name))
                        break
                except Exception:
                    continue
    except Exception:
        pass
    if not gpu_enabled:
        scene.cycles.device = "CPU"

    try:
        scene.cycles.transparent_max_bounces = 32
        scene.cycles.max_bounces = 12
        scene.cycles.diffuse_bounces = 6
        scene.cycles.glossy_bounces = 6
        scene.cycles.transmission_bounces = 12
        scene.cycles.use_denoising = True
        scene.cycles.use_preview_denoising = True
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.preview_samples = 32
        scene.cycles.samples = 128
        pref_denoiser = "OPTIX" if active_backend == "OPTIX" else "OPENIMAGEDENOISE"
        for den_attr in ("denoiser", "preview_denoiser"):
            try:
                setattr(scene.cycles, den_attr, pref_denoiser)
            except Exception:
                try:
                    setattr(scene.cycles, den_attr, "OPENIMAGEDENOISE")
                except Exception:
                    pass
        if pref_denoiser == "OPENIMAGEDENOISE" and gpu_enabled:
            try:
                scene.cycles.denoising_use_gpu = True
            except Exception:
                pass
            try:
                scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
            except Exception:
                pass
    except Exception:
        pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    return True


class BMX_OT_import_bimc(bpy.types.Operator):
    bl_idname = "bmx.import_bimc"
    bl_label = "Import .bimc"
    bl_description = "Convert BIMCraft .bimc to GLB, organize by story, apply Archi Glass Krupaja + Materialiq + UVs, tile roofs + sleme + oluci"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        raw_path = context.scene.bmx_bimc_path.strip()
        if not raw_path:
            self.report({"ERROR"}, "Select a .bimc file first.")
            return {"CANCELLED"}
        path = bpy.path.abspath(raw_path)
        if not os.path.isfile(path):
            self.report({"ERROR"}, "File not found: %s" % path)
            return {"CANCELLED"}
        try:
            res = import_bim.import_bimc(context, path, replace_existing=True)
        except Exception as exc:
            log("Import FAILED: %s" % exc)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        prefs = addon_prefs(context)
        if prefs is not None:
            prefs.last_bimc = path
        self.report(
            {"INFO"},
            "Imported %d objects (%d tiles, %d sleme, %d gutters, %d downspouts)."
            % (res["objects"], res["tile_count"], res["sleme_caps"], res["gutters"], res["downspouts"]),
        )
        return {"FINISHED"}


class BMX_OT_reload_last(bpy.types.Operator):
    bl_idname = "bmx.reload_last"
    bl_label = "Reload Last"
    bl_description = "Re-import the last .bimc file cleanly, replacing the previous building"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        prefs = addon_prefs(context)
        path = context.scene.bmx_bimc_path.strip()
        if not path and prefs is not None:
            path = prefs.last_bimc.strip()
        if not path:
            self.report({"ERROR"}, "No previous .bimc file recorded.")
            return {"CANCELLED"}
        context.scene.bmx_bimc_path = path
        return bpy.ops.bmx.import_bimc()


class BMX_OT_clear_building(bpy.types.Operator):
    bl_idname = "bmx.clear_building"
    bl_label = "Clear Building"
    bl_description = "Remove all imported Bimolex building collections and objects"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        removed = 0
        bmx_veg.clear_vegetation(context)
        bmx_roof_details.clear_roof_details()
        for col in [c for c in list(bpy.data.collections) if c.get("bmx_type") == "building"]:
            removed += remove_collection_tree(col, remove_objects=True)
        floors.reset()
        self.report({"INFO"}, "Removed %d object(s)." % removed)
        return {"FINISHED"}


class BMX_OT_view_story(bpy.types.Operator):
    bl_idname = "bmx.view_story"
    bl_label = "View Story"
    bl_description = "Show this story and all stories below (All restores everything)"

    index: bpy.props.IntProperty(default=-1)

    def execute(self, context):
        context.scene.bmx_view_story = int(self.index)
        floors.apply(context, self.index)
        return {"FINISHED"}


class BMX_OT_upgrade_materials(bpy.types.Operator):
    bl_idname = "bmx.upgrade_materials"
    bl_label = "Upgrade Materials & Glass"
    bl_description = "Re-run Materialiq mapping, Archi Glass Krupaja replacement, and metre UVs on imported objects"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        objs = [o for o in context.scene.objects if o.type == "MESH" and o.get("bmx_id") is not None]
        if not objs:
            self.report({"WARNING"}, "No Bimolex objects found in scene.")
            return {"CANCELLED"}
        bimc_path = bpy.path.abspath(context.scene.bmx_bimc_path.strip()) if context.scene.bmx_bimc_path.strip() else ""
        meta = bmx_io.parse_bimc_metadata(bimc_path) if (bimc_path and os.path.isfile(bimc_path)) else None
        stats = bmx_materials.upgrade_scene_materials(
            objs,
            meta,
            asset_lib_dir=bmx_lib.find_asset_library(),
            map_path=bmx_lib.material_map_path(),
            use_materialiq=bool(context.scene.bmx_apply_materials),
            generate_uvs=bool(context.scene.bmx_generate_uvs),
        )
        self.report(
            {"INFO"},
            "Upgraded: %d glass slot(s), %d Materialiq slot(s), %d UV mesh(es)."
            % (stats["glass_slots"], stats["mq_slots"], stats["uv_meshes"]),
        )
        return {"FINISHED"}


class BMX_OT_apply_archi_glass(bpy.types.Operator):
    bl_idname = "bmx.apply_archi_glass"
    bl_label = "Apply Archi Glass Krupaja"
    bl_description = "Assign Archi Glass Krupaja to selected mesh(es), or to all detected glass slots if nothing is selected"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        glass_mat = bmx_lib.load_archi_glass_krupaja()
        sel = [o for o in context.selected_objects if o.type == "MESH" and o.data is not None]
        if sel:
            for o in sel:
                o.data.materials.clear()
                o.data.materials.append(glass_mat)
            self.report({"INFO"}, "Applied Archi Glass Krupaja to %d selected object(s)." % len(sel))
            return {"FINISHED"}

        objs = [o for o in context.scene.objects if o.type == "MESH" and o.get("bmx_id") is not None]
        count = bmx_materials.apply_glass_only(objs, glass_mat)
        self.report({"INFO"}, "Replaced %d glass slot(s) with Archi Glass Krupaja." % count)
        return {"FINISHED"}


class BMX_OT_tile_roofs(bpy.types.Operator):
    bl_idname = "bmx.tile_roofs"
    bl_label = "Build Roof Tiles, Sleme & Oluci"
    bl_description = "Extract sloped faces from imported BIMCraft roofs and generate 3D tiles, ridge/hip caps (sleme), and gutters/downspouts (oluci)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        sc = context.scene
        pref_hexes = None
        bimc_path = bpy.path.abspath(sc.bmx_bimc_path.strip()) if sc.bmx_bimc_path.strip() else ""
        if bimc_path and os.path.isfile(bimc_path):
            try:
                meta = bmx_io.parse_bimc_metadata(bimc_path)
                pref_hexes = {v["hex"] for v in meta.get("roof_top_materials", {}).values() if v.get("hex")}
            except Exception:
                pref_hexes = None
        n_slopes, n_objs, n_tiles = bmx_tiles.tile_all_roofs(
            context,
            preset=sc.bmx_roof_tile_preset,
            detail_level=int(sc.bmx_roof_tile_detail),
            preferred_top_hexes=pref_hexes,
        )
        roof_objs = [o for o in sc.objects if o.type == "MESH" and o.get("bmx_category") == "roof"]
        slopes = extract_roof_slopes(roof_objs, preferred_top_hexes=pref_hexes) if roof_objs else []
        tiles_col = next((c for c in bpy.data.collections if c.get("bmx_type") == "roof_tiles"), sc.collection)
        root_col = next((c for c in bpy.data.collections if c.get("bmx_type") == "building"), sc.collection)
        bmx_roof_details.clear_roof_details()
        n_sc = n_gut = n_ds = 0
        if slopes and sc.bmx_roof_sleme:
            _, n_sc = bmx_roof_details.build_sleme(context, slopes, tiles_col)
        if slopes and sc.bmx_roof_oluci:
            topo_objs = [o for o in sc.objects if o.type == "MESH" and o.get("bmx_category") == "toposolid"]
            gz = min(max((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in topo_objs) if topo_objs else 0.0
            n_gut, n_ds = bmx_roof_details.build_oluci(context, slopes, root_col, ground_z=gz)
        floors.reapply(context)
        self.report({"INFO"}, "Roof: %d tiles, %d sleme caps, %d gutters, %d downspouts." % (n_tiles, n_sc, n_gut, n_ds))
        return {"FINISHED"}


class BMX_OT_clear_tiles(bpy.types.Operator):
    bl_idname = "bmx.clear_tiles"
    bl_label = "Clear Roof Details"
    bl_description = "Remove generated 3D roof tiles, sleme caps, and oluci gutters/downspouts"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = bmx_tiles.clear_roof_tiles() + bmx_roof_details.clear_roof_details()
        self.report({"INFO"}, "Cleared %d roof detail object(s)." % n)
        return {"FINISHED"}


class BMX_OT_scatter_grass(bpy.types.Operator):
    bl_idname = "bmx.scatter_grass"
    bl_label = "Scatter Grass Preset"
    bl_description = "Scatter the selected OpenScatter grass preset across lawn toposolids (automatically avoiding house, paths, ramps, and bmx_grass_avoid rocks)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        sc = context.scene
        try:
            layers, mask_name = bmx_veg.scatter_vegetation(
                context,
                preset_id=sc.bmx_veg_preset,
                avoid_margin=float(sc.bmx_veg_avoid_margin),
            )
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, "Scattered %d OpenScatter layer(s) with proximity mask '%s'." % (layers, mask_name))
        return {"FINISHED"}


class BMX_OT_clear_grass(bpy.types.Operator):
    bl_idname = "bmx.clear_grass"
    bl_label = "Clear Grass"
    bl_description = "Remove Bimolex OpenScatter vegetation layers and masks"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = bmx_veg.clear_vegetation(context)
        self.report({"INFO"}, "Removed %d vegetation object(s)." % n)
        return {"FINISHED"}


class BMX_OT_cycles_setup(bpy.types.Operator):
    bl_idname = "bmx.cycles_setup"
    bl_label = "Archviz Cycles Setup"
    bl_description = "Configure Cycles GPU (OptiX/CUDA/HIP/oneAPI), AgX Medium High Contrast, denoiser, and high bounces"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        _cycles_archviz_setup(context)
        self.report({"INFO"}, "Configured Cycles (%s) + AgX Medium High Contrast." % context.scene.cycles.device)
        return {"FINISHED"}


class BMX_OT_setup_world(bpy.types.Operator):
    bl_idname = "bmx.setup_world"
    bl_label = "Default HDRI Split World"
    bl_description = "Wire your pre-split kloofendal_48d_partly_cloudy_puresky_16k HDRI in HYBRID mode (70x smaller, crisp sky + clean lighting)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        try:
            used_hds = bmx_archviz.setup_hdri_split_world(context)
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, "HDRI Split world ready (hybrid=%s)." % used_hds)
        return {"FINISHED"}


class BMX_OT_setup_compositor(bpy.types.Operator):
    bl_idname = "bmx.setup_compositor"
    bl_label = "Mist + Fog Glow Compositor"
    bl_description = "Build Blender 5.3 compositor with zero-cost Mist aerial haze and subtle Fog Glow glare"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        bmx_archviz.setup_compositor(context, enable_glare=True, enable_mist=True, saffron_flim=False)
        self.report({"INFO"}, "Compositor configured (Mist + Fog Glow).")
        return {"FINISHED"}


class BMX_OT_add_portals(bpy.types.Operator):
    bl_idname = "bmx.add_portals"
    bl_label = "Add Window Light Portals"
    bl_description = "Place Cycles AREA Light Portals over exterior windows and glazed balcony doors"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = bmx_archviz.add_window_light_portals(context)
        self.report({"INFO"}, "Added %d Cycles light portal(s)." % n)
        return {"FINISHED"}


class BMX_OT_activate_lights(bpy.types.Operator):
    bl_idname = "bmx.activate_lights"
    bl_label = "Spawn / Activate Interior Lights"
    bl_description = "Place warm lights under BIMCraft ceiling fixtures and activate Interniq lamp emission (Interior_Lights lightgroup)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        sp, act = bmx_archviz.spawn_interior_lights(context)
        self.report({"INFO"}, "Spawned %d fixture light(s), activated %d Interniq node(s)." % (sp, act))
        return {"FINISHED"}


class BMX_OT_add_arch_camera(bpy.types.Operator):
    bl_idname = "bmx.add_arch_camera"
    bl_label = "Add 2-Point Arch Camera"
    bl_description = "Add a level-pitch architectural camera with vertical shift so building walls stay straight"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cam = bmx_archviz.create_arch_camera(context)
        self.report({"INFO"}, "Created camera: %s" % cam.name)
        return {"FINISHED"}
