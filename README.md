# `bimcraft-serbia-kit`

A modular, local-first, free & open-source **Serbian BIMCraft library, BIMobject dual-format bridge, and `Bimolex` Blender 5.x archviz monorepo**.

- **Data first, scripts optional:** Every Serbian material, thermal `lambda`, layered wall/slab/roof assembly, foundation, building code rule, and electrical symbol lives as plain JSON + native `.bimt`/`.bimc`/`.bimf` files.
- **Small, swappable pieces:** Converters, PyAddins, local cache bridge, browser extension, and Blender addon are cleanly decoupled.
- **Zero paid dependencies:** Designed around real-world Serbian studio budgets.

## Repository Map

| Path | What's inside |
|---|---|
| `catalogs/materials_rs.json` | 43 Serbian materials (Wienerberger Porotherm, Ytong, Knauf, Austrotherm EPS/XPS, Giter, AB C25/30, mortars, waterproofing, finishes) with `lambda` values |
| `catalogs/core_assemblies.json` | 21 everyday Serbian walls, slabs, foundations, and roofs (with Pravilnik 61/2011 `U_max` & layer ordering) |
| `catalogs/niche_assemblies.json` | 6 niche assemblies (acoustic studio, fire shaft, passive house, PIR sandwich panel, green roof, inverted terrace) |
| `catalogs/codes_rs/` | Editable Serbian code baselines (`structural_srps_ec2.json`, `architectural_rs_stambene.json`, `electrical_srps_hd60364.json`) |
| `catalogs/symbols_el_srps/` | Plain JSON SRPS EN 60617 / JUS 2D electrical symbol definitions |
| `families/` | Native parametric `.bimf` families (`electrical/`, `openings/`, `heating_fixtures/`) + `build_families.py` |
| `templates/` | `Serbia.bimt` (clean Serbian project template) + `Serbia_Niche.bimc` (niche warehouse) + `build_templates.py` |
| `scripts/` | 7 independent BIMCraft PyAddins + `install_pyaddins.py` |
| `asset-bridge/` | Stdlib-only local bridge (`127.0.0.1:41735`) managing per-asset `assets_bimobject/<Brand>/<Product>/{bim,converted,render_3d,ies,meta.json}` + swappable `converters/` (`RvtIO`, `IfcConvert`, Bonsai) |
| `browser-addon/` | MV3 browser extension for Chrome / Edge / Firefox on `bimobject.com` (persistent **`+ Auto-3D`** toggle) |
| `bimolex/` | **Bimolex** Blender 5.x archviz addon (`View3D > N > BMX`): Materialiq/EPBR/Raw_PBR + `Archi Glass Krupaja`, 3D roof tiles + *sleme* + *oluci*, single-emitter OpenScatter grass with per-asset seeds, one-way per-floor bounce ceiling, native `engon` spawning & instant-on Interniq lamps |
| `tools/` | Reversible PBR albedo library patcher (`patch_asset_library.py` + `albedo_changelog.json`) for syncing shared team `AssetLibrary` copies without re-uploading 50+ GB |
| `TEAM_SYNC_PROMPT.md` | One-paste Antigravity setup prompt to make a teammate's PC 100% identical |
| `SETUP-ONCE.ps1` | One-click Windows installer (BIMCraft PyAddins + ribbon buttons + `Serbia.bimt` template + `RvtIO.Cli` `.rfa` converter + `bimolex` Blender junction & auto-enable + clean `bimolex.zip`) |
| `converters_to_look_foreward_to.md` | Tracked list of free/open-source converters, licensing warnings, and mesh sidekicks |
| `FUTURE_GOALS.md` | Planned future improvements (yard vegetation scattering, roads, edge bevelling, GeoNodes cobblestone, roof framing) |

## Companion Blender Extensions (Installed Separately)
- **[hdri-split](https://github.com/nenad1797-oss/hdri-split)** — Driven directly by Bimolex for `HYBRID` low-VRAM HDRI worlds with accurate highlight recovery.
- **[OptimiZoran](https://github.com/nenad1797-oss/OptimiZoran)** — Geometry density, VRAM, and scatter optimizer with live GPU VRAM guard and 1-click packed texture resizing.
- **[OpenScatter](https://github.com/joseph-wardle/openscatter)** — Drives 100% of Bimolex's lawn/vegetation scattering on a single carved emitter per lawn.
- **Engon (Polygoniq)** — Required for native `materialiq_full`, `botaniq_full`, `interniq_full`, and `traffiq_full` spawning and live `pq_light_*` / `tq_main_lights` controls.

## Quick Start

```powershell
# 1. One-click install (BIMCraft Serbia Kit + ribbon buttons + Serbia.bimt + Bimolex in Blender)
.\SETUP-ONCE.ps1

# 2. Install Archi Glass Krupaja + reversible PBR albedo calibration on your AssetLibrary
blender -b --python tools\patch_asset_library.py -- --lib "$HOME\Documents\Blender\AssetLibrary" --install-archi-glass --apply

# 3. Verify Bimolex in headless Blender 5.x
blender -b --python-exit-code 1 --python bimolex\tests\test_bimolex.py
```

### Browser Addon & Local Bridge
1. Enable agent access in BIMCraft (`File > Settings > Agents`).
2. Load `browser-addon/` unpacked in Chrome/Edge/Firefox (`+ Auto-3D` is ON by default).
3. Click **RS Asset Browser** inside BIMCraft (auto-starts `asset-bridge/server.py` silently, or run `start_asset_bridge.bat`).
4. `RvtIO.Cli` (MIT, `IOExtend/RvtIO`) is auto-installed by `SETUP-ONCE.ps1` for automatic `.rfa` → `.glb`/`IFC4` conversion — no manual converter setup needed. Converted assets are prefixed `[CONV]` with `Verified: false` so `audit_converted.py` flags them before issuing drawings.

### Rebuild Data Files After Editing `catalogs/`
```powershell
python families/build_families.py
python templates/build_templates.py
```

## Disclaimers
- Building code files and `serbia_energy_check.py` are **preliminary design helpers**, not permit sign-off. Verify final structural, electrical, and energy-passport calculations against official SRPS standards and certified tools (URSA GF 2 / KnaufTerm 2 PRO / CREP).
- Always inspect `[CONV]` assets (scale, origin, materials) before issuing drawings.
