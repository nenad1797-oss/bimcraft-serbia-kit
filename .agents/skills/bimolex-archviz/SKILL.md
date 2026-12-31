---
name: bimolex-archviz
description: Render BIMCraft (.bimc) buildings in Blender 5.x using the Bimolex addon, native engon (Polygoniq) spawning, Engon/Interniq-only lights, one-way per-floor bounce ceilings, automatic OpenScatter grass, HDRI Split HYBRID worlds, Mist + Fog Glow, and opt-in Saffron Flim v1.2.0.
---

# Bimolex Archviz Skill (Blender 5.x + `engon`)

## 1. Monorepo Layout
- `bimolex/blender/bimolex/` — Blender addon (`View3D > N > BMX`), junctioned by root `SETUP-ONCE.ps1`.
- `bimolex/config/material_map.json` — editable Serbian material mapping (`engon`/`materialiq`, `epbr`, `raw_pbr`/`poliigon`, `Archi Glass Krupaja`).
- `assets_bimobject/<Brand>/<Product>/` — dual-format BIMobject folders (`bim/`, `converted/`, `render_3d/`, `ies/`, `meta.json`). Auto-swapping is intentionally NOT forced: use `render_3d/` manually when replacing hero fixtures.
- `tools/patch_asset_library.py` + `tools/albedo_changelog.json` — reversible PBR albedo calibration for the shared team `AssetLibrary`.

## 2. Mandatory `engon` Spawning Rule
- **ALWAYS spawn Polygoniq assets (`materialiq_full`, `botaniq_full`, `interniq_full`, `traffiq_full`) natively through `engon` — NEVER via raw `bpy.data.libraries.load()`.**
  - Use `bimolex.io.engon_native.spawn_engon_asset(context, asset_id_or_name, location=..., rotation=..., scale=..., make_editable=False, collection=...)` (or `bpy.ops.engon.browser_spawn_asset(asset_id=...)`).
  - Why: native `engon` spawning preserves Traffiq car rigs & `tq_main_lights`, Interniq `pq_light_*` controls, Botaniq seasonal/wind controls, and automatic duplicate datablock cleanup.
- For Materialiq shaders, use `bimolex.io.engon_native.spawn_engon_material(...)` so `displacement_method = "BUMP"` and `PlanarZ = 0.0` (3D triplanar mapping) are applied automatically without modifying disk assets.

## 3. Mandatory Lighting Rule (Engon / Interniq Only)
- **ONLY Engon / Interniq lamps are allowed for interior & architectural light fixtures** — do NOT spawn BIMCraft light fixture meshes (`RS_Svetiljka_*`, etc.) or crude raw Blender `AREA` lights.
- `bimolex.build.import_bim.import_bimc()` automatically **strips BIMCraft light fixture meshes on import** (preserving switches, outlets, and distribution panels) and saves their ceiling coordinates in `scene["bmx_bimc_light_anchors"]` so they never overlap or override Interniq lamps.
- `bimolex.build.archviz.spawn_interior_lights(context, strength_w=45.0, kelvin=3000)` reads `bmx_bimc_light_anchors` (and removes any legacy BIMCraft light meshes in older `.blend` files), skips anchors within `0.45 m` of user-placed Interniq lamps, spawns native Interniq ceiling lamps (`iq_Lamp_Ceiling-closed-circular-basic`) via `engon_native.spawn_engon_asset()`, and drives their native `pq_light_strength`, `pq_light_kelvin`, `pq_light_use_rgb`, and `pq_light_rgb` custom properties (deduplicated by `as_pointer()` with `view_layer.update()` so Cycles emits immediately without touching Engon's slider).
- For Traffiq vehicles, enable headlights via `engon_native.set_traffiq_lights(objs, main_lights=1.0, strength=45.0, kelvin=6000)` (plus optional directional `SPOT` beams aimed slightly down across the driveway for dramatic throws).

## 4. Standard Bimolex Pipeline
1. **Import `.bimc`:** `bimolex.build.import_bim.import_bimc(context, bimc_path, replace_existing=True)` — builds per-story collections, `Archi Glass Krupaja` (skipping vapor barriers/membranes), Materialiq/EPBR/Raw_PBR shaders (`BUMP` + `PlanarZ=0`), metre box UVs, Geometry Nodes 3D roof tiles, *sleme* ridge/hip caps, and wall-snapped *oluci* gutters & downspouts.
2. **Automatic yard grass:** `bimolex.build.vegetation.scatter_vegetation(context, preset_id="01_suburban_lawn", avoid_margin=0.02)` — builds a **single** carved `+Z` emitter per lawn (`BMX_Grass_Emitter_*`) with a **`BMX_Core`** vertex group masking wide-margin core layers (`system.weight_mask`), creates **one OpenScatter layer per individual asset** with unique prime-strided seeds (Distribution, Density Musgrave, Scale Random, Scale Musgrave, Rotation), fractal Musgrave detail & `ColorRamp` floor (`sn_ramp_min`) for organic height/density waves, skips buried footings, avoids house/paths/driveway/fence/`bmx_grass_avoid` rocks, and fixes Botaniq 5.3 snow/emission blowup. Hiding all OpenScatter items on that single emitter hides 100% of the grass.
3. **One-way per-floor bounce ceiling:** When `Floors / View` selects a lower floor (`index >= 0`), `model/floors.py` automatically adds `BMX_OneWay_Ceiling` (normal `-Z`, `Backfacing AND Is Camera Ray -> Transparent BSDF`, else matte white `0.76` plaster bounce). It stays `hide_select=True` and `hide_viewport=True` by default so cursor, Face Snap, and Engon Clicker never hit it while still bouncing light properly in Cycles F12 renders; toggle `Viewport Bounce Ceiling` in `Floors / View` to preview it live.
4. **World & Compositor:**
   - Default world: `bmx_archviz.setup_hdri_split_world(context)` (`kloofendal_48d_partly_cloudy_puresky_16k` in `HYBRID` mode, auto-cached to `<= 4096 px` camera JPEG in `%TEMP%\bimolex_hdri_cache\` to stay inside 6 GB VRAM).
   - Default color management: **`AgX - Medium High Contrast`**.
   - Compositor: `bmx_archviz.setup_compositor(context, enable_glare=True, enable_mist=True, saffron_flim=False)`. Pass `saffron_flim=True` (paired with `Standard` / `None` / `Exposure 0.0`) only when specifically requesting the Saffron Flim v1.2.0 look.
5. **Test renders:** Keep iterations fast at 50% resolution (`960×540`) and `16–24` samples on OPTIX GPU.

## 5. Never Hardcode User Paths
- Always resolve `AssetLibrary` via `bimolex.io.library.find_asset_library()` and `bimcraft-cli` via `bimolex.io.bimcraft.find_bimcraft_cli()`.
- Never touch teammates' AssetLibrary `.blend` files directly from archviz scripts — put shared calibrations in `tools/albedo_changelog.json` and run `tools/patch_asset_library.py`.
