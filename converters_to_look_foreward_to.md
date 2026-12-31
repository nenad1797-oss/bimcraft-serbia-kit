# Converters, Readers & Sidekicks to Watch — `bimcraft-serbia-kit`

Tracking sheet for free/open-source (and fallback) BIM/CAD readers, `.rfa`/`.rvt` converters, and mesh-cleanup sidekicks relevant to `bimcraft-serbia-kit`. All status details verified **December 30, 2026**.

> **Rule of thumb for `bimcraft-serbia-kit`:** Keep `asset-bridge/converters/` completely swappable behind a tiny CLI adapter. Never hard-wire the kit to one converter, and always tag converted objects `[CONV]` with `Import_Source`, `Verified: False`, and `Source_URL` until manually checked.

---

## Quick-Reference Comparison

| Tool | License | Commercial Use? | Latest Verified | `.rfa` Geometry Export? | Output Formats | Role in `bimcraft-serbia-kit` |
|---|---|---|---|---|---|---|
| **BIMCraft `crates/rvt`** | Apache-2.0 | Yes | On `main` (Dec 2026) | **No** (`.rvt` only; `.rfa` metadata/types only) | Direct BIMCraft model | Zero-dep `.rvt` project import today; watch for `.rfa` geometry |
| **`IOExtend/RvtIO`** | **MIT** | **Yes** | `v0.10.0` (Dec 19, 2026) | **Yes** (`.rvt`/`.rfa` preview) | IFC2x3, IFC4, **GLB**, CSV, JSON, IOScene | **Primary `.rfa` -> `.glb`/`.ifc` CLI candidate** |
| **`DDC Converters 2.0`** (`cad2data`) | Split: MIT tools + **Proprietary EULA** binaries | **NO** (non-commercial only without paid license) | `v2.0.19` (Dec 8, 2026) | Yes (2016–2027) | GLB, glTF, OBJ, IFC4, JSONL/CSV/XLSX | Personal testing/benchmarking only; **not** default studio backend |
| **`DrunkOnJava/rvt-rs`** | **Apache-2.0** | **Yes** | `v0.31.0` (Dec 23, 2026) | **No** (experimental Rev 2020 revolution only) | IFC4, glTF, plan SVG, CSV (for `.rvt`) | `.rvt` inspector/exporter, `.rfa` parameter extraction, local WASM viewer |
| **`IfcOpenShell` / Bonsai** | LGPL-3.0 | Yes | Bonsai `0.9.1-alpha` (daily Dec 2026) | N/A (works on IFC/meshes) | IFC2x3/IFC4 <-> glTF/GLB/OBJ/DAE/SVG | CLI IFC/GLB bridge + **manual mesh surgery sidekick** |
| **Web fallbacks** (`convert3d.org`, `nsdt.cloud`, `FurniMesh`) | Cloud services | Check ToS | Live (Dec 2026) | Varies (cloud upload) | IFC, GLB, OBJ, SKP, BLEND | Last-resort for **public manufacturer assets only** |

---

## 1. BIMCraft Built-in `crates/rvt` Reader

- **URL:** https://github.com/IPedrax/BIMCraft/tree/main/crates/rvt
- **License:** Apache-2.0 (fenced from `bimcraft-core`, partially ported from `rvt-rs`).
- **Formats:**
  - `.rvt` (Revit 2015–2027): Imports directly into BIMCraft models via `open`, `bimcraft-cli run`, or `bimcraft-cli convert`.
  - `.rfa` (and `.rte`/`.rft`): **Metadata and type inspection only** via `bimcraft-cli info` (`BasicFileInfo` + `PartAtom` family types, parameters, units, shared GUIDs, and `.txt` type-catalog presence).
- **Maturity & Quirks (Dec 2026):**
  - Very active on `main` (3D meshes, wall sweeps, phases, MEP systems on `.rvt` projects).
  - **Does not import standalone `.rfa` 3D geometry** into `.bimf` or active projects yet.
  - Note: Older BIMCraft wiki pages say `.rfa` isn't supported, while newer pages mention reading `.rvt`/`.rfa` 2015–2027 — both are partially right because `.rfa` is read for metadata/types, not geometry.
- **Fit in `bimcraft-serbia-kit`:**
  - Use today for zero-dependency `.rvt` project ingestion.
  - Watch closely for future standalone `.rfa` geometry import — the day it lands, external `.rfa` converters can be retired or demoted to fallbacks.

---

## 2. `IOExtend/RvtIO` + Sibling MIT Tools (`PlaIO`, `IfcIO`, `DwgIO`)

- **URLs:**
  - `RvtIO`: https://github.com/IOExtend/RvtIO
  - Organization: https://github.com/IOExtend
  - Sibling repos:
    - `PlaIO` (Archicad): https://github.com/IOExtend/PlaIO
    - `IfcIO` (IFC2x3/IFC4 + IDS audits): https://github.com/IOExtend/IfcIO
    - `DwgIO` (AutoCAD DWG): https://github.com/IOExtend/DwgIO
- **License:** **MIT** across the `IOExtend` ecosystem (free for commercial studio use).
- **Tech Stack & Install:** Pure managed .NET 8 / .NET 10, cross-platform (Windows/Linux/macOS), no native wrappers, no Revit/Archicad/AutoCAD required.
  - `dotnet tool install --global RvtIO.Cli` (or grab releases from GitHub).
- **Formats (`RvtIO`):**
  - Reads: `.rvt`, `.rfa`, `.rte`, `.rft` (tested on Revit 2020–2026; Revit 2027 partial).
  - Writes: **IFC2x3**, **IFC4** (`ReferenceView_V1.2` / `DesignTransferView_V1.0`), **binary glTF 2.0 (`.glb`, Y-up metres, PBR colors/transparency, element/material `extras`)**, CSV, compact/full JSON, and `IOScene`.
  - Handy flags: `--ifc-length-unit mm`, `--ifc-revit-parameters`, `--report`, `--strict`, multi-output in a single read (`--ifc ... --glb ... --csv ...`).
- **Maturity & Quirks (Dec 2026):**
  - Latest release: **`v0.10.0` (Dec 19, 2026)**, very active daily commits across the org (pushed Dec 30, 2026).
  - Pre-1.0 preview — CLI flags and library API may still evolve.
  - Geometry coverage is partial for some element kinds; Revit 2027 support is partial.
- **Sibling Tools to Watch:**
  - **`PlaIO`** — Pure .NET reader for Archicad `.pla`, `.pln`, `.bimx` containers (early stage, active Dec 2026). Useful if Serbian manufacturers/colleagues share Archicad libraries.
  - **`IfcIO`** — Pure .NET IFC2x3/IFC4 reader, builder, and IDS validator.
  - **`DwgIO`** — Pure .NET DWG reader without AutoCAD (helpful for legacy Serbian 2D CAD details).
  - **Other related `IOExtend` repos:** `NwcIO` (Navisworks `.nwc`/`.nwd`/`.nwf`), `TdbIO` (Tekla Structures), `PclIO` (point clouds `.e57`/`.rcp`/`.rcs`/`.fls`), `IOViewer` (zero-dependency standalone WebGL HTML viewer), `IOExtend.Web` (.NET WebAssembly local browser tools).
- **Fit in `bimcraft-serbia-kit`:**
  - **Primary recommended free, commercially safe CLI converter** for `asset-bridge/converters/` (`.rfa` -> `.glb` or `.ifc` -> BIMCraft `import_mesh` / `insert`).

---

## 3. `DDC Converters 2.0` (`datadrivenconstruction/cad2data-Revit-IFC-DWG`)

- **URL:** https://github.com/datadrivenconstruction/cad2data-Revit-IFC-DWG
- **Mirror:** https://cadbimconverter.com/download/
- **License:** **⚠️ CRITICAL WARNING — SPLIT LICENSE!**
  - **MIT (open-source, commercial OK):** Workflows, notebooks, scripts, docs, AI instructions, and `ddc-tools` only.
  - **Proprietary EULA (FREE FOR NON-COMMERCIAL USE ONLY):** The actual converter binaries (`RVTconverter.exe`, `dwg2excel.exe`, `IFC to Excel`, etc.). Under `EULA.md` and `LICENSE-PROPRIETARY`, **any business, self-employed professional, architectural office, paid client work, or commercial pipeline requires a paid license** (`info@datadrivenconstruction.io`).
- **Formats:**
  - Latest release: **`v2.0.19` (Dec 8, 2026)**; offline portable packages for Windows x64 (Linux/macOS CLI builds in `v2026.10.1` releases).
  - Reads `.rvt` / `.rfa` (Revit 2016–2027, validated 2019–2027) -> GLB (default), glTF, OBJ, tessellated IFC4, JSONL/CSV/XLSX/SQLite.
  - Also includes IFC/IFCZIP -> Excel/JSONL/SQLite and DWG (R13–2018) -> Excel/CSV/JSONL/DXF/SVG.
- **Maturity & Quirks (Dec 2026):**
  - Mature offline CLI (`RVTconverter.exe family.rfa --gltf --obj --ifc --properties`) with JSON run reports (`summary.json`, `report.json`).
  - No textures exported; IFC4 output is tessellated geometry.
- **Fit in `bimcraft-serbia-kit`:**
  - **Personal learning, non-commercial testing, and benchmarking only** — **not** eligible for free commercial use in Serbian studio production unless licensed.
  - Keep **out** of the default `asset-bridge` pipeline; leave documented only as an optional user-supplied adapter if someone evaluates or licenses it later.

---

## 4. `DrunkOnJava/rvt-rs`

- **URL:** https://github.com/DrunkOnJava/rvt-rs
- **Local in-browser WASM viewer (zero upload):** https://drunkonjava.github.io/rvt-rs/
- **License:** **Apache-2.0** (free for commercial use).
- **Tech Stack & Channels:** Clean-room Rust CLIs (20 tools including `rvt-info`, `rvt-ifc`, `rvt-gltf`, `rvt-elements`, `rvt-rs-mcp`), Python bindings (`pip install rvt`), Docker image, and privacy-audited WebAssembly browser viewer.
- **Formats:** Reads `.rvt`, `.rfa`, `.rte`, `.rft` (Revit 2008–2027) -> IFC4, glTF, plan SVG, CSV.
- **Maturity & Quirks (Dec 2026):**
  - Latest release: **`v0.31.0` (Dec 23, 2026)**, 203 stars, rigorous evidence-backed `support-matrix.json`.
  - Projects: `partial` on Revit 2023–2025; `experimental` on 2008–2022 and 2026–2027.
  - **Key `.rfa` quirk:** Extracts `.rfa` metadata, previews, schema, `FamilyTypeTable` types, and saved parameters — **but does NOT yet export general standalone `.rfa` 3D geometry** (only an experimental single positive revolution in standalone Revit 2020 families).
- **Fit in `bimcraft-serbia-kit`:**
  - Great free Apache-2.0 companion for inspecting `.rvt` files, extracting `.rfa` parameter/type tables (helpful when authoring clean native `.bimf` families), and zero-upload browser previews via WASM.
  - Watch closely for future general `.rfa` geometry export — if it arrives, it becomes a strong Rust/Python alternative alongside `RvtIO`.

---

## 5. `IfcOpenShell` (`IfcConvert`) & Bonsai (Blender)

- **URLs:**
  - `IfcOpenShell`: https://github.com/IfcOpenShell/IfcOpenShell
  - **Bonsai** (formerly BlenderBIM): https://bonsaibim.org/
- **License:** **LGPL-3.0** (open-source, free for commercial use).
- **Maturity (Dec 2026):** Production gold standard for IFC validation (`express_rules=True`) and conversion. Bonsai `v0.9.1-alpha` builds publish daily (Dec 29, 2026).
- **Formats:**
  - `IfcConvert` CLI converts IFC2x3/IFC4 <-> glTF/GLB/OBJ/DAE/SVG/STEP.
  - Bonsai provides full native IFC authoring inside Blender plus Blender's full mesh/decimation/origin toolset.
- **Quirks:** Blender/Bonsai is a heavier desktop tool — great as an interactive sidekick, not an invisible microservice inside `asset-bridge`.
- **Fit in `bimcraft-serbia-kit`:**
  - `IfcConvert`: Optional CLI bridge & IFC validator inside `asset-bridge/converters/` (e.g., IFC -> GLB fallback or validating exported IFC4).
  - **Bonsai (Blender):** Dedicated **"mesh surgery" sidekick** for fixing bad origins, Z-up/Y-up flips, wrong unit scales, and bloated polygon counts on messy BIMobject downloads before re-importing into BIMCraft via `import_mesh` / `reload_mesh`.

---

## 6. Quick Web Fallbacks (Public Manufacturer Assets Only)

Use only when a free local converter fails on a **public** BIMobject/manufacturer file. **Never upload confidential client project models to third-party web converters.**

- **`convert3d.org/rfa-to-ifc`** — https://convert3d.org/rfa-to-ifc
  - Quick one-off online `.rfa` -> `.ifc`/3D conversion (uploads file to remote server).
- **`3dconvert.nsdt.cloud`** — https://3dconvert.nsdt.cloud
  - NSDT 3D Convert cloud platform covering `.rfa`, `.rvt`, `.ifc`, `.glb`, `.gltf`, `.obj`, `.step`, point clouds (remote cloud upload; also offers API/plugins).
- **`FurniMesh`** — https://furnimesh.com
  - Furniture-focused browser/AI 3D tool converting between IFC/DAE/3DS/3MF and GLB/OBJ/SKP/BLEND.
- **Bonus local-only (zero upload) browser option:** https://drunkonjava.github.io/rvt-rs/ (runs Rust->WASM inside your browser tab with audited zero external requests — great for quick inspection/previews of `.rvt`/`.rfa` without installing anything).

Always import web-converted outputs with the `[CONV]` prefix and metadata (`Import_Source: Converted_RFA`, `Verified: False`, `Source_URL`), then run `audit_converted.py` to double-check scale, orientation, and origin before issuing drawings.
