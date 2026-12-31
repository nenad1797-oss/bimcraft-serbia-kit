"""Sidebar panel (View3D > Sidebar > BMX)."""

import os

import bpy

from ..model import floors
from ..settings import addon_prefs


class BMX_PT_panel(bpy.types.Panel):
    bl_label = "Bimolex"
    bl_idname = "BMX_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BMX"

    def draw(self, context):
        layout = self.layout
        s = context.scene

        # ---- BIMCraft Import ----
        box = layout.box()
        box.label(text="BIMCraft Import", icon="IMPORT")
        box.prop(s, "bmx_bimc_path", text="")
        row = box.row(align=True)
        row.operator("bmx.import_bimc", icon="FILE_BLEND")
        row.operator("bmx.reload_last", text="", icon="FILE_REFRESH")
        box.operator("bmx.clear_building", icon="TRASH")
        try:
            last = addon_prefs(context).last_bimc
        except Exception:
            last = ""
        if last:
            box.label(text="Last: " + os.path.basename(bpy.path.abspath(last)), icon="INFO")

        # ---- Floors / View ----
        sts = floors.stories(context)
        box = layout.box()
        box.label(text="Floors / View", icon="OUTLINER_COLLECTION")
        active_floor = int(getattr(s, "bmx_view_story", -1))
        row = box.row(align=True)
        row.operator("bmx.view_story", text="All", depress=(active_floor < 0)).index = -1
        if not sts:
            box.label(text="Import a .bimc first", icon="INFO")
        else:
            col = box.column(align=True)
            for st in sts:
                col.operator("bmx.view_story", text=st["name"], depress=(active_floor == st["index"])).index = st["index"]
            if active_floor >= 0:
                box.prop(s, "bmx_oneway_ceiling_viewport")

        # ---- Materials & Glass ----
        box = layout.box()
        box.label(text="Materials & Glass", icon="MATERIAL")
        box.prop(s, "bmx_apply_materials")
        box.prop(s, "bmx_generate_uvs")
        box.operator("bmx.upgrade_materials", icon="SHADING_TEXTURE")
        box.operator("bmx.apply_archi_glass", icon="SHADING_RENDERED")

        # ---- Roof Tiles, Sleme & Oluci ----
        box = layout.box()
        box.label(text="Roof (Tiles, Sleme & Oluci)", icon="HOME")
        box.prop(s, "bmx_roof_tiles")
        box.prop(s, "bmx_roof_sleme")
        box.prop(s, "bmx_roof_oluci")
        box.prop(s, "bmx_roof_tile_preset", text="")
        box.prop(s, "bmx_roof_tile_detail")
        row = box.row(align=True)
        row.operator("bmx.tile_roofs", text="Rebuild Roof", icon="MOD_ARRAY")
        row.operator("bmx.clear_tiles", text="", icon="X")

        # ---- Vegetation (OpenScatter) ----
        box = layout.box()
        box.label(text="Yard Grass (OpenScatter)", icon="OUTLINER_OB_CURVES")
        box.prop(s, "bmx_veg_preset", text="")
        box.prop(s, "bmx_veg_avoid_margin")
        row = box.row(align=True)
        row.operator("bmx.scatter_grass", text="Scatter Grass", icon="PARTICLES")
        row.operator("bmx.clear_grass", text="", icon="X")

        # ---- Lighting & Render Prep ----
        box = layout.box()
        box.label(text="Lighting & Archviz", icon="WORLD")
        box.operator("bmx.cycles_setup", icon="RENDER_STILL")
        box.operator("bmx.setup_world", icon="WORLD_DATA")
        box.operator("bmx.setup_compositor", icon="NODE_COMPOSITING")
        box.operator("bmx.add_portals", icon="LIGHT_AREA")
        box.operator("bmx.activate_lights", text="Spawn / Activate Engon Lights", icon="OUTLINER_OB_LIGHT")
        box.operator("bmx.add_arch_camera", icon="CAMERA_DATA")
