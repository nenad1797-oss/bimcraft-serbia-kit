"""Scene properties and addon preferences helper for Bimolex."""

import bpy

SCENE_PROPS = (
    "bmx_bimc_path",
    "bmx_apply_materials",
    "bmx_generate_uvs",
    "bmx_roof_tiles",
    "bmx_roof_sleme",
    "bmx_roof_oluci",
    "bmx_roof_tile_preset",
    "bmx_roof_tile_detail",
    "bmx_hide_tiled_roof_skin",
    "bmx_veg_preset",
    "bmx_veg_avoid_margin",
    "bmx_view_story",
    "bmx_oneway_ceiling_viewport",
)


def addon_prefs(context=None):
    ctx = context if context is not None else bpy.context
    try:
        pkg = __package__.split(".")[0]
        entry = ctx.preferences.addons.get(pkg)
        return entry.preferences if entry is not None else None
    except Exception:
        return None


def add_scene_props():
    S = bpy.types.Scene
    S.bmx_bimc_path = bpy.props.StringProperty(
        name="BIMCraft File",
        description="Path to BIMCraft .bimc project file",
        subtype="FILE_PATH",
        default="",
    )
    S.bmx_apply_materials = bpy.props.BoolProperty(
        name="Use Materialiq Library",
        description="Replace BIMCraft flat colors with Materialiq shaders and Archi Glass Krupaja",
        default=True,
    )
    S.bmx_generate_uvs = bpy.props.BoolProperty(
        name="Generate Metre UVs",
        description="Box-project 1:1 metre world-space UVs onto imported meshes missing UV maps",
        default=True,
    )
    S.bmx_roof_tiles = bpy.props.BoolProperty(
        name="Auto-tile Roofs on Import",
        description="Drive Geometry Nodes 3D roof tile instances over every sloped BIMCraft roof plane",
        default=True,
    )
    S.bmx_roof_sleme = bpy.props.BoolProperty(
        name="Generate Sleme (Ridges & Hips)",
        description="Place ceramic ridge and hip caps along all convex roof spines",
        default=True,
    )
    S.bmx_roof_oluci = bpy.props.BoolProperty(
        name="Generate Oluci (Gutters & Downspouts)",
        description="Place half-round gutters along eaves and corner downspouts",
        default=True,
    )
    S.bmx_roof_tile_preset = bpy.props.EnumProperty(
        name="Tile Preset",
        items=(
            ("ceramic", "Ceramic Roof", "Arrayed ceramic roof tiles (Tondach-style)"),
            ("corrugated_wavy", "Corrugated Wavy", "Wavy corrugated sheet roof panel"),
            ("corrugated_square", "Corrugated Square", "Trapezoidal / square sheet roof panel"),
        ),
        default="ceramic",
    )
    S.bmx_roof_tile_detail = bpy.props.IntProperty(
        name="Subsurf Detail",
        description="Subdivision level on arrayed roof tiles (0 = fast, 2 = close-up)",
        default=0,
        min=0,
        max=2,
    )
    S.bmx_hide_tiled_roof_skin = bpy.props.BoolProperty(
        name="Hide Tiled Roof Skin",
        description="Hide the flat top roof placeholder surface when 3D roof tiles are generated (kept off by default so insulation/deck stay visible)",
        default=False,
    )
    S.bmx_veg_preset = bpy.props.EnumProperty(
        name="Grass Preset",
        items=(
            ("01_suburban_lawn", "Suburban Lawn", "Mowed lawn + clover + daisies"),
            ("02_wild_meadow", "Wild Meadow", "Tall grass + poppies + cornflower"),
            ("03_city_park_patch", "City Park", "Park turf + dandelions + pebbles"),
            ("04_woodland_moss_patch", "Woodland Moss", "Moss carpet + ferns + violets"),
            ("05_mediterranean_dry", "Mediterranean Dry", "Dry grass + lavender + wildflowers"),
        ),
        default="01_suburban_lawn",
    )
    S.bmx_veg_avoid_margin = bpy.props.FloatProperty(
        name="Avoid Margin (m)",
        description="Buffer around house, paths, ramps, and rocks where grass clears out",
        default=0.02,
        min=0.0,
        max=1.0,
    )
    S.bmx_view_story = bpy.props.IntProperty(
        name="View Story",
        default=-1,
    )
    S.bmx_oneway_ceiling_viewport = bpy.props.BoolProperty(
        name="Viewport Bounce Ceiling",
        description="Preview the one-way bounce ceiling in Cycles viewport (always OFF for cursor/snap/Engon Clicker; always ON in F12 renders)",
        default=False,
        update=lambda self, ctx: __import__(__package__ + ".model.floors", fromlist=["update_oneway_ceiling_visibility"]).update_oneway_ceiling_visibility(ctx),
    )


def del_scene_props():
    S = bpy.types.Scene
    for name in SCENE_PROPS:
        if hasattr(S, name):
            try:
                delattr(S, name)
            except Exception:
                pass
