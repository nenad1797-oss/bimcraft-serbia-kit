---
name: bimcraft-serbia
description: Model authentic Serbian buildings in BIMCraft using templates/Serbia.bimt, Serbian RS assemblies, native RS_ families, Serbian Pravilnik/SRPS/Eurocode rules, and local assets. Use whenever modeling, editing, checking, or planning a Serbian house, apartment, or building in BIMCraft.
---

# BIMCraft Serbia Kit Guide

## 1. Mandatory Starting Point & CLI Workflow

- **Always start from `templates/Serbia.bimt`**, never from an empty default project.
  - CLI path on Windows: `%LOCALAPPDATA%\Programs\BIMCraft\bimcraft-cli.exe`
  - Inspect before modeling: `bimcraft-cli run templates/Serbia.bimt --cmd "inspect {}"`
- **Use ONLY Serbian `RS ...` system types and `RS_...` families** (never invent generic foreign types).
- **Fast CLI modeling pattern:** write a `.bcscript` file (one `command {json}` per line; supports `@var = cmd {...}` and `$last` references), then run:
  ```powershell
  & "$env:LOCALAPPDATA\Programs\BIMCraft\bimcraft-cli.exe" run templates/Serbia.bimt --script house.bcscript --save out.bimc --save plan.png --save model.glb
  ```
- To render 3D/elevation/multi-level plan PNGs or verify command schemas, check `bimcraft-cli commands` (e.g. search for `render`, `export`, `view`, `level`, `floor`, `roof`, `stair`, `railing`, `frame`).
- **Units:** millimetres (`mm`); `x` east, `y` north, `z` up.
- **Wall orientation:** draw exterior closed wall loops **clockwise** so the ETICS facade faces outward.

## 2. Core Serbian `Serbia.bimt` Types

### Levels
- Starts with `Prizemlje` (`0 mm`) and `Sprat 1` (`3000 mm`).
- For a 2-story house, add a 3rd level (e.g. `Krov` or `Potkrovlje` at `6000 mm`) via `level {"name": "Krov", "elevation": 6000}`.
- Typical floor-to-floor: `2900–3050 mm` (min clear ceiling height `2600 mm` per *Pravilnik 58/2012*).

### Walls (`category: "wall"`)
- **Exterior house (default):** `RS EW-02 Porotherm 25 S + EPS 12` (`U=0.22`), `RS EW-01 Giter 25 + EPS 12`, `RS EW-02b Porotherm 25 S + Grafit EPS 10`, or `RS EW-04 Ytong Termo TB 30`.
- **Multi-family / A1 fire-rated:** `RS EW-03 Giter 25 + Vuna FKD-S 12` or `RS EW-03b AB 20 + Vuna FKD-S 15`.
- **Basement / soil:** `RS EW-06 Ukopani AB 25 + XPS 10`; **toward unheated garage/stairwell:** `RS EW-07 Zid Prema Negrejanom`.
- **Interior load-bearing:** `RS IW-01 Nosivi Giter 20`, `RS IW-01b Nosivi Porotherm 25`, `RS IW-02 Nosivi AB 20`.
- **Interior partitions:** `RS IW-03 Pregradni Blok 12`, `RS IW-03b Pregradni Ytong 10`, `RS IW-04 Knauf W112 125mm`; **party wall:** `RS IW-05 Medjustanski AB 25`.
- **Curtain wall:** `RS CW-01 Zid Zavesa` (`RS CP-01 Troslojno Staklo 44mm`, `RS ML-01 Alu Profil 50x150 RAL7016`, `RS CM-01 Alu Ugaoni 150x150`).

### Floors, Balconies & Flat Roofs (`category: "floor"`)
- **Ground slab:** `RS FL-01 Pod na tlu` (or `RS FL-01b Pod na tlu + Podno grejanje`).
- **Intermediate slab:** `RS FL-02 Medjuspratna AB 18` (or `RS FL-02b Medjuspratna FERT 16+4`).
- **Over unheated garage:** `RS FL-03 Tavanica iznad garaze`.
- **Cantilevered balcony / open passage:** `RS FL-04 Konzolna AB + XPS 16` (`U <= 0.20`). **Wrap exposed balcony slab edges** with `RS GR-09 Fasadni Venac Balkona` (`60×440` white stucco fascia beam) so raw XPS insulation doesn't show in 3D renders.
- **Flat roof (0° immediately with `floor` tool):** `RS RF-02 Ravan Krov EPS 24 (Flat)` or `RS RF-02b Ravan Prohodni PIR 16 (Flat)`. *(In BIMCraft, `roof` types do NOT store slope — the `roof` tool always defaults to `30°` unless you pass `slope: 0`.)*

### Pitched Roofs & Automatic Framing (`roof` + `frame`)
- **Clay tile roof:** `RS RF-01 Kosi Krov Crep + Vuna 25`; **metal standing seam:** `RS RF-01b Kosi Krov Lim + Vuna 25`.
- **Auto-generate rafters & ridge:** run `frame {"id": <roof_id>, "type": "RS FR-01 Rogovi 10x16 @ 800"}` (or `RS FR-02 Rogovi 10x14 @ 800`).
- For traditional Serbian *krovna stolica* purlins/wall plates/posts: `RS GR-04 Drvena Roznjaca 14x18`, `RS GR-05 Drvena Vencanica 12x14`, `RS ST-04 Drveni Stub 14x14`.

### Foundations, Structure & Seismic (`SRPS EN 1998`)
- **Foundations:** `RS FD-01b Trakasti 600x400` (`stripfooting`), `RS PF-02 Stopa 1200x1200` (`footing`), `RS FD-02 Temeljna AB Ploca 35` (`floor`).
- **Tie-columns / beams (*serklaži*):** `RS KS-01 AB Stub 25x25 C25/30`, `RS GR-03 AB Serklaz 25x25`, `RS GR-01 AB Greda 25x40`, steel `RS GR-06 Celik IPE 200`, `RS KS-05 Celik HEA 160`.

### Stairs & Ramps (`stair` / `ramp`)
- **Stairs:** `RS SP-01 AB Monolitno 150 (Kuca)`, `RS SP-02 AB Monolitno 180 (Zgrada)`, `RS SP-03 AB + Hrast Gazista 40`, `RS SP-04 AB + Keramika / Teraco`, `RS SP-05 Celicna Centralna + Hrast`, `RS SP-06 Drveno Zatvoreno (Hrast)`, `RS SP-07 Drveno Otvoreno (Potkrovlje)`, `RS SP-08 Konzolno Moderno (Hrast 80)`, `RS SP-09 Celicno Industrijsko / Pozarno`.
- **Ramps:** `RS RP-01 Pristupna Rampa AB 200`, `RS RP-02 Garazna Rampa AB 250`.

### Railings, Site (`toposolid`), Rooms & Ceilings
- **Railings:** `RS OG-01 Ograda Terasa Staklo 1100` (balconies/high drops), `RS OG-02 Ograda Metalna 1000`, `RS OG-03 Ograda Stepeniste 950` (all `< 120 mm` gap).
- **Site:** `RS TS-01 Teren Zemlja + Glina`, `RS TS-02 Dvoriste Behaton 6 + Tampon`, `RS TS-03 Prilaz Asfalt AB11 + Tampon`.
- **Rooms:** `RS Soba / Dnevna`, `RS Kuhinja / Trpezarija`, `RS Kupatilo / WC`, `RS Hodnik / Komunikacija`, `RS Terasa / Balkon`, `RS Garaza / Tehnicka`.
- **Ceilings:** `RS CL-01 Spusteni Plafon Knauf GKB`, `RS CL-02 Modularni 600x600`.

### Native Serbian `.bimf` Families (Always pass `family` + valid `type`)
- **Openings:** `RS_Vrata_Ulazna_Sigurnosna`, `RS_Vrata_Unutrasnja`, `RS_Vrata_Balkonska`, `RS_Prozor_Jednokrilni_PVC`, `RS_Prozor_Dvokrilni_PVC`, `RS_Prozor_Fiksni_Izlog`.
- **Electrical & heating:** `RS_Uticnica_Schuko_230V`, `RS_Prekidac_Jednopolni`, `RS_Svetiljka_Plafonska`, `RS_Razvodna_Tabla_RT`, `RS_Radijator_Panelni`, `RS_Kotao_Zidni`.
- Run `inspect {}` to read the exact type names (e.g. `"90 x 205 (Soba - Bela)"`, `"120 x 140 (Bela)"`).

## 2.5. Site, Yard, Foundations & Bimolex Archviz Readiness

Follow these rules on every house so **Bimolex** (Blender archviz) can automatically generate grass, sandstone/asphalt paving, roof tiles, *sleme*, and wall-snapped *oluci* with zero manual fixes:

- **Foundations & Grounded Columns:**
  - Place strip footings (`RS FD-01b`) under all load-bearing walls below the ground slab (`base_offset` under floor bottom).
  - Sink pad footings (`RS PF-01` / `RS PF-02`) at least `50 mm` below exterior paving (`top <= paving_top - 50 mm`) to prevent coplanar Z-fighting.
  - Lower every exterior porch/terrace column's `base_offset` down to the exact patio/terrace top elevation (and increase `height` to match) so columns never levitate above paving.
- **Full-Plot Floors & Yard (`toposolid`) for Automatic Grass:**
  - Always create a full-plot lawn toposolid (`RS TS-01 Teren Zemlja + Glina`, top around `-200` to `-250 mm`) spanning the entire yard so Bimolex's **Scatter Grass** runs 100% automatically.
  - Model paved terraces/walkways/pool decks (`RS TS-02 Dvoriste Behaton 6 + Tampon`, top `-50` to `-150 mm`) and asphalt driveways (`RS TS-03 Prilaz Asfalt AB11 + Tampon`, top `-150` to `-160 mm` meeting the garage door) as distinct toposolids so Bimolex maps sandstone/asphalt and carves grass around them automatically.
  - Add a low perimeter curb + metal fence (`RS OG-02`) around the plot edges, leaving an open driveway gate directly in front of the garage.
- **Garages & Wide Openings:**
  - Separate unheated garages from heated rooms with `RS EW-07 Zid Prema Negrejanom` and drop the garage floor slab to `-150 mm`.
  - Create wide double garage openings (`5000 × 2250 mm`) cleanly with `wall_opening` (or open doorway) down to `-150 mm` so parked cars and headlights are clearly visible inside.
- **Inspecting DWGs with CADCraft:**
  - Use `"C:\Program Files\CADCraft\cadcraft-cli.exe" info <file.dwg>` and `"C:\Program Files\CADCraft\cadcraft-cli.exe" convert <file.dwg> <out.png|out.dxf>` to inspect geometry, layers, dimensions, and layouts before scripting in BIMCraft.

## 3. Serbian Codes Not Enforced by BIMCraft

Read these JSON reference files when checking details:
- `catalogs/codes_rs/architectural_rs_stambene.json` (*Pravilnik 58/2012*)
- `catalogs/codes_rs/structural_srps_ec2.json` (*SRPS EN 1992-1-1 / EN 1998*)
- `catalogs/codes_rs/electrical_srps_hd60364.json` (*230/400 V TN-S*)
- `catalogs/core_assemblies.json` and `catalogs/niche_assemblies.json`

Key rules to follow manually:
- **Ceiling height:** `>= 2600 mm` clear in habitable rooms.
- **Stairs:** single-family min `900 mm` wide (`<= 180 mm` riser, `>= 270 mm` tread); multi-family min `1200 mm` (`<= 175 / >= 280`).
- **Balcony railings:** `>= 1100 mm` high (`RS OG-01`).
- **Authentic Serbian room programs:** Use *Predsoblje / Ulaz*, *Hodnik*, *Dnevna soba*, *Trpezarija*, *Kuhinja*, *Ostava / Špajz*, *Kotlarnica*, *Kupatilo*, *WC*, *Spavaća soba*, *Dečija soba*, *Radna soba*, *Terasa / Lođa / Balkon*, *Garaža*. **Do NOT add American walk-in closets ("garderober")** in typical Serbian family homes — use standard bedroom wardrobes (*plakari*) and put extra storage in *ostava / špajz* or *hodnik*.
- **Standard doors:** entrance `100×210`, room `90×205`, bath/WC `80×205` or `70×205`, balcony `90×220` or `160×220`.
- **Energy limits (`Pravilnik 61/2011`):** `U_max` = `0.30` ext wall, `0.15` roof, `0.30` ground slab, `0.20` cantilever/balcony over open, `1.50` window; Class C target `Q_H,nd <= 65 kWh/(m²a)` (single-family).

## 4. Searching & Loading Local Assets

Prefer sources in this order:
1. **Native `.bimf` families already in `Serbia.bimt`** (all `RS_...` openings, electrics, heating) + BIMCraft built-in furniture/plumbing families (`Sofa`, `Table`, `Chair`, `Bed`, `Desk`, `Wardrobe`, `Base Cabinet`, `Bathtub`).
2. **Saved BIMobject `.bimf` assets** in `families/bimobject/` — load via `family {"path": "...", "overwrite": "no"}` then `component {"family": ..., "at": [x, y]}`.
3. **Already-downloaded staging files** in `asset-bridge/cache/` — `.glb`/`.obj` via `import_mesh`; `.ifc` via `insert` (**important:** after `insert`, move imported elements onto `Prizemlje` via `modify` and `delete` any duplicate `"Level"` BIMCraft created!).
4. **Niche assemblies** in `catalogs/niche_assemblies.json` — add needed materials and `type` directly (do NOT blindly `insert` `Serbia_Niche.bimc`, which can duplicate levels).
5. If a specific real-brand asset isn't on disk yet, ask the user to click it in BIMobject with the browser addon rather than trying to scrape BIMobject via HTTP/scripts.

## 5. Verification Checklist

Before reporting done:
1. Run `inspect {}` on the saved `.bimc` and confirm zero warnings and zero unintended non-RS wall/floor/roof/column/beam/railing/door/window types.
2. Check that exterior doors/windows use `RS_` families, the balcony uses `RS FL-04` + `RS GR-09` white stucco fascia + `RS OG-01`, stairs use an `RS SP-` type, and pitched roofs have `frame` applied (`RS FR-01`).
3. For full residential fit-outs, include `RS_Uticnica_Schuko_230V` and `RS_Prekidac_Jednopolni` alongside lights, radiators, boiler, and distribution board.
4. Run a preliminary *Pravilnik 61/2011* thermal U-value / `Q_H,nd` check (see `scripts/serbia_energy_check.py` formulas and `catalogs/codes_rs/architectural_rs_stambene.json`).
5. Render both a **3D view PNG** (check roof framing rim boards at eaves don't look bulky/exposed) and **floor plan PNG(s)** and inspect them visually with `read_file`.
