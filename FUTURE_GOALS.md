# Future Goals & v2 Ideas

Deferred items kept on ice until we actually need them during real Serbian projects.

## On Ice

### `RS Krovna Stolica` PyAddin (traditional Serbian timber roof framing)
- Auto-generate the full traditional Serbian pitched roof structure under pitched roofs: *venčanice* (wall plates), *rožnjače* (purlins), *stubovi* (posts), *kosnici* (diagonal braces), and *klešta* (collar ties).
- **Current workaround:** BIMCraft's built-in `frame` command generates common rafters, ridge board, rim/sub-fascia, and opening trimmers (`RS FR-01 Rogovi 10x16 @ 800`), while purlins, wall plates, and posts can be placed manually using our `RS GR-*` timber beams and `RS ST-*` columns.

### Upgraded native `.bimf` openings
- Add PVC *roletna* shutter boxes, sliding patio doors, double entrance doors, and 2D elevation swing arrows to the native Serbian opening families (`families/openings/`).

### Expanded 3D / BIM conversion
- Track upstream `RvtIO` parametric `.rfa` B-Rep tessellation progress (see [converters_to_look_foreward_to.md](converters_to_look_foreward_to.md)).
- Track BIMCraft's native `crates/rvt` reader for direct `.rvt`/`.rfa` support.
- Add optional headless Blender / Assimp conversion for `.3ds`, `.fbx`, and `.blend` files when a manufacturer only ships those formats.

### Improved yard vegetation spawning & scattering
- Upgrade Bimolex's `OpenScatter` yard presets to support tight vertex-hull rock cutouts (eliminating large rotated-AABB halos), organic grass height/color variation along patio & wall edges, automatic perimeter shrubs/hedges/trees scatter zones, and seasonal Botaniq switching via native `engon` properties.

### Roads & driveways
- **Note on BIMCraft support:** BIMCraft currently has **no native Road / Street / Subregion tool** — roads, driveways, and paths are modeled using flat `toposolid` pads (e.g. `RS TS-03 Prilaz Asfalt AB11 + Tampon`) or `ramp` elements.
- **Future plan:** Add a procedural Blender Geometry Nodes road/curb/sidewalk generator in Bimolex (potentially driven from CADCraft/DWG centerlines or BIMCraft `toposolid` curves) with kerbs, drainage grates, and road markings.

### Procedural edge bevelling (softening harsh CAD edges)
- Add a clean per-category Bevel modifier pass in Bimolex (e.g. `2–4 mm` on walls, slabs, concrete curbs, stairs, and terrace fascia; `6–8 mm` on timber beams) so harsh 90° BIMCraft CAD corners catch realistic highlights in Cycles.

### Actual 3D Geometry Nodes cobblestone / behaton generator
- Replace flat `MQ_Stone_Paving` textures on patios, walkways, and courtyards with a real 3D Geometry Nodes cobblestone / Serbian *behaton* interlocking paver generator (bevelled stone instances, subtle random tilt/height/shade variation, recessed mortar/sand bed underneath) so close-up yard renders never feel janky.

### Curated asset library subfolders
- Split `families/bimobject/` into category subfolders (sanitary, furniture, kitchen, lighting, etc.) once the saved-asset library grows large.
- Note: `scripts/load_asset.py` already scans subfolders recursively (`rglob("*.bimf")`).

### Upstream BIMCraft wishlist
- Fix toposolid 3D view material colors (currently renders flat grey regardless of top-layer material).
- Native Road / Subregion tool.
- Native HVAC engineering module (currently on BIMCraft's 2.x roadmap).
- Native `.rfa` family loader / geometry importer.
