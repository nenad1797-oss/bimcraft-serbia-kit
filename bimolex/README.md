# Bimolex

**BIMCraft (`.bimc`) → Blender 5.x archviz bridge.** Designed to take clean native 3D BIMCraft models straight into photorealistic Cycles renders with zero manual cleanup.

## Key Features

| Feature | Details |
|---|---|
| Material & Glass Upgrade | Maps Serbian `RS ...` and generic BIMCraft materials via `config/material_map.json` to `AssetLibrary` shaders (`materialiq`, `epbr`, `raw_pbr`) + **`Archi Glass Krupaja`** (skips vapor barriers/membranes), enforces `BUMP`-only displacement & `PlanarZ = 0.0` triplanar mapping |
| Roof Tiles, *Sleme* & *Oluci* | Procedural 3D roof tiles (`ceramic`, `corrugated_wavy`, `corrugated_square`), ridge/hip *sleme* caps, and wall-snapped *oluci* gutters & downspouts |
| Single-Emitter OpenScatter Grass | One carved `+Z` emitter per lawn (`BMX_Grass_Emitter_*`) with a `BMX_Core` vertex group (`system.weight_mask`), one OpenScatter layer per individual asset, unique prime-strided seeds, fractal Musgrave height/density waves, and Botaniq 5.3 snow/emission fixes |
| One-Way Per-Floor Bounce Ceiling | Automatically inserts `BMX_OneWay_Ceiling` (normal `-Z`, invisible from above to camera/cursor/snap, matte white bounce inside Cycles) when isolating a lower floor in **Floors / View** |
| Native `engon` & Interniq Lights | Spawns Polygoniq assets natively via `engon` (`io/engon_native.py`) and swaps BIMCraft lighting placeholders with instant-on Interniq lamps driven by `pq_light_*` custom properties |
| `hdri_split` World & Compositor | Drives the companion **`hdri-split`** extension in `HYBRID` mode (4K camera-ray JPEG cache for low VRAM), `AgX - Medium High Contrast`, Mist + Fog Glow, and opt-in Saffron Flim v1.2.0 |

## Saved Asset: `Archi Glass Krupaja`
Installed into your Blender Asset Library at:
`<AssetLibrary>\02_Materials\Archi_Glass_Krupaja.blend`
- Catalog: `Materials/Custom`
- Fast architectural glass node graph (shadow + diffuse rays pass through transparent BSDF with subtle roller-wave normal & roughness variation).
- Install automatically alongside the team albedo calibration via `tools/patch_asset_library.py --install-archi-glass --apply`.

## Install
Run the monorepo root installer:
```powershell
.\SETUP-ONCE.ps1
```
It links `bimolex\blender\bimolex` into Blender's latest `scripts\addons\bimolex`, enables it if `blender.exe` is detected, refreshes `bimolex\blender\bimolex.zip`, and installs all BIMCraft Serbia Kit PyAddins, ribbon buttons, and `Serbia.bimt` template.

In Blender: **View3D → Sidebar (`N`) → `BMX`**.

## Material Map
Edit `config/material_map.json` freely to remap Serbian `RS ...` or generic BIMCraft material names to shaders inside your `AssetLibrary`.

## Testing
```powershell
# Optional: set BMX_TEST_BIMC to a sample .bimc file to also test full .bimc import/reload/one-way ceiling
blender -b --python-exit-code 1 --python bimolex\tests\test_bimolex.py
```
