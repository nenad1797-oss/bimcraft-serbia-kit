"""Add-on preferences for Bimolex."""

import bpy


class BMX_AddonPrefs(bpy.types.AddonPreferences):
    bl_idname = __package__.split(".")[0]

    bimcraft_cli: bpy.props.StringProperty(
        name="bimcraft-cli",
        description="Optional override path to bimcraft-cli.exe",
        subtype="FILE_PATH",
        default="",
    )
    asset_library_dir: bpy.props.StringProperty(
        name="Asset Library",
        description="Optional override path to Blender AssetLibrary (auto-detected from Blender prefs / engon)",
        subtype="DIR_PATH",
        default="",
    )
    bimobject_assets_dir: bpy.props.StringProperty(
        name="BIMobject Assets Folder",
        description="Optional override path to dual-format assets_bimobject/ folder",
        subtype="DIR_PATH",
        default="",
    )
    material_map_path: bpy.props.StringProperty(
        name="Material Map JSON",
        description="Optional override path to config/material_map.json",
        subtype="FILE_PATH",
        default="",
    )
    last_bimc: bpy.props.StringProperty(
        name="Last .bimc",
        subtype="FILE_PATH",
        default="",
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "bimcraft_cli")
        layout.prop(self, "asset_library_dir")
        layout.prop(self, "bimobject_assets_dir")
        layout.prop(self, "material_map_path")
        layout.prop(self, "last_bimc")
