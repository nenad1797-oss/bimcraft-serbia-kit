# `browser-addon/` — BIMobject Extension (Chrome / Edge / Firefox)

Manifest V3 WebExtension that shows a **Send to BIMCraft** bar and format safety badges (`[NATIVE .bimf]`, `[IFC/3D - STATIC]`, `[CONV RFA - VERIFY]`) on `bimobject.com` product pages, forwarding finished downloads straight to `asset-bridge/server.py` (`http://127.0.0.1:41735`).

No API keys needed — uses your normal browser login.

## Load Unpacked

- **Firefox (default `manifest.json`, Manifest V2 — auto-grants permissions!):** Open `about:debugging#/runtime/this-firefox` → **Load Temporary Add-on** → pick `browser-addon/manifest.json`.
- **Chrome / Edge / Brave (Manifest V3):** Rename `manifest.chrome.json` to `manifest.json`, then open `chrome://extensions` (or `edge://extensions`) → enable **Developer mode** → **Load unpacked** → pick `browser-addon/`.

## Inline Format Badges on `bimobject.com`
- **`✓ DIRECT` (green):** `.ifc`, `.obj`, `.glb`, `.gltf`
- **`⚡ AUTO-CONV` (amber):** `.rfa` / Revit (`RvtIO` MIT), `.stl` / `.dae` / `.ply` / `.3mf` (`trimesh` MIT), `.zip` (auto-extracted)
- **`2D CAD` (blue):** `.dxf`
- **`✕ SKIP` (grey):** Archicad, SketchUp, 3ds Max, Vectorworks, Allplan, AutoCAD, FBX
