# `asset-bridge/` — Local Offline Cache, Swappable Converters & BIMCraft MCP Bridge

Lightweight, stdlib-only Python HTTP server listening strictly on `127.0.0.1:41735`.

## Quick start

1. In BIMCraft, enable agent access: `File > Settings > Agents` (or launch `bimcraft --control 0`).
2. Start the bridge:
   ```powershell
   python asset-bridge/server.py
   ```
3. Open `http://127.0.0.1:41735/` to browse your offline cache, or click **Send to BIMCraft** from the browser addon on `bimobject.com`.

## Swappable Converters (`converters/`)

To swap or add a converter, implement `Converter` in `converters/` and register it in `converters/__init__.py`:

- **`rvtio.py`** — MIT `IOExtend/RvtIO` (`dotnet tool install --global RvtIO.Cli`) for `.rfa`/`.rvt` → `.glb` (or IFC4 fallback).
- **`ifcconvert.py`** — LGPL `IfcOpenShell` (`IfcConvert`) for `.ifc` → `.glb`.
- **`bonsai_helper.py`** — Optional Blender/Bonsai launcher for manual mesh/origin/polygon cleanup, followed by **Reload Mesh** (`reload_mesh`).

## Safety Markers

- `.bimf` → `[NATIVE .bimf]` (`Verified: true`)
- `.ifc` / `.glb` / `.gltf` / `.obj` → `[IFC/3D - STATIC]` (`Verified: true`)
- `.rfa` (converted) → `[CONV RFA - VERIFY]`, family renamed to `[CONV] Brand_ProductName`, with `Import_Source: Converted_RFA`, `Verified: false`, `Source_URL`. Run `scripts/audit_converted.py` inside BIMCraft to highlight all unverified objects before issuing drawings.
