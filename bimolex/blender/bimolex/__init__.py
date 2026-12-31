# Blender add-on: Bimolex — BIMCraft (.bimc) to Blender archviz bridge.

bl_info = {
    "name": "Bimolex",
    "author": "Bimolex",
    "version": (1, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > BMX",
    "description": "Import BIMCraft (.bimc) with Archi Glass Krupaja, Materialiq, 3D roof tiles + sleme + oluci, OpenScatter grass avoidance, and HDRI Split",
    "category": "Import-Export",
}

import sys

import bpy

from . import settings
from .core.log import log
from .model import floors
from .ui.operators import (
    BMX_OT_activate_lights,
    BMX_OT_add_arch_camera,
    BMX_OT_add_portals,
    BMX_OT_apply_archi_glass,
    BMX_OT_clear_building,
    BMX_OT_clear_grass,
    BMX_OT_clear_tiles,
    BMX_OT_cycles_setup,
    BMX_OT_import_bimc,
    BMX_OT_reload_last,
    BMX_OT_scatter_grass,
    BMX_OT_setup_compositor,
    BMX_OT_setup_world,
    BMX_OT_tile_roofs,
    BMX_OT_upgrade_materials,
    BMX_OT_view_story,
)
from .ui.panel import BMX_PT_panel
from .ui.prefs import BMX_AddonPrefs

classes = (
    BMX_OT_import_bimc,
    BMX_OT_reload_last,
    BMX_OT_clear_building,
    BMX_OT_view_story,
    BMX_OT_upgrade_materials,
    BMX_OT_apply_archi_glass,
    BMX_OT_tile_roofs,
    BMX_OT_clear_tiles,
    BMX_OT_scatter_grass,
    BMX_OT_clear_grass,
    BMX_OT_cycles_setup,
    BMX_OT_setup_world,
    BMX_OT_setup_compositor,
    BMX_OT_add_portals,
    BMX_OT_activate_lights,
    BMX_OT_add_arch_camera,
    BMX_PT_panel,
    BMX_AddonPrefs,
)


def _purge_submodules():
    prefix = __name__ + "."
    for name in [n for n in sys.modules if n.startswith(prefix)]:
        del sys.modules[name]


def register():
    for c in classes:
        bpy.utils.register_class(c)
    settings.add_scene_props()
    log("Bimolex registered (v1.1.0)")


def unregister():
    try:
        floors.reset()
    except Exception:
        pass
    settings.del_scene_props()
    for c in reversed(classes):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    _purge_submodules()


if __name__ == "__main__":
    register()
