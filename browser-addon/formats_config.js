/* BIMCraft Serbia Kit — editable format compatibility table (best -> worst)
 *
 * Tiers & colors (edit freely as we gain real-world experience):
 *   green-1  : Native / direct lossless import (BIMF, IFC, GLB, GLTF, OBJ)
 *   green-2  : Clean open-source convert via trimesh / Blender (STL, DAE, PLY, 3MF, BLEND)
 *   yellow-1 : Convertible proprietary via RvtIO MIT — verify scale/origin (RFA)
 *   yellow-2 : Archive — auto-unzip & convert best file inside (ZIP, IFCZIP)
 *   orange   : Partial / 2D-only / tricky (DXF, RVT)
 *   red      : Unsupported / skip (SKP, DWG, 3DS, ARCHICAD, RHINO, FBX, VWX, ALLPLAN, DGN, STEP, SAT)
 */
(function () {
  "use strict";

  // Companion 3D render format priority (best -> fallback) for auto-download into render_3d/
  window.BCS_RENDER3D_PRIORITY = ["blend", "usd", "usdz", "fbx", "obj", "3ds", "max", "glb", "gltf"];
  window.BCS_COMPANION_LIGHT_EXTS = ["ies", "ldt"];

  window.BCS_FORMATS = [
    // --- Green-1: Native / direct lossless ---
    {
      key: "bimf",
      label: "BIMF",
      tier: "green-1",
      prio: 1,
      clickable: true,
      tip: "Native BIMCraft parametric family (best)",
      detectRe: /(?:^|[\s([,/._-])bimf\b|\.bimf\b/i,
    },
    {
      key: "ifc",
      label: "IFC",
      tier: "green-1",
      prio: 2,
      clickable: true,
      tip: "Direct IFC open BIM import",
      detectRe: /\bifc(?:2x3|4(?:x\d)?)?\b(?!zip)|\.ifc\b/i,
    },
    {
      key: "glb",
      label: "GLB",
      tier: "green-1",
      prio: 3,
      clickable: true,
      tip: "Direct glTF 2.0 binary 3D mesh import",
      detectRe: /\bglb\b|\.glb\b/i,
    },
    {
      key: "gltf",
      label: "GLTF",
      tier: "green-1",
      prio: 4,
      clickable: true,
      tip: "Direct glTF 2.0 3D mesh import",
      detectRe: /\bgltf\b|\.gltf\b/i,
    },
    {
      key: "obj",
      label: "OBJ",
      tier: "green-1",
      prio: 5,
      clickable: true,
      tip: "Direct Wavefront OBJ 3D mesh import",
      detectRe: /\bwavefront\b|\.obj\b|\bobj\b(?!ect)/i,
    },

    // --- Green-2: Clean open-source convert ---
    {
      key: "stl",
      label: "STL",
      tier: "green-2",
      prio: 6,
      clickable: true,
      tip: "Auto-converts cleanly to GLB via trimesh (MIT)",
      detectRe: /\bstl\b|\.stl\b/i,
    },
    {
      key: "dae",
      label: "DAE",
      tier: "green-2",
      prio: 7,
      clickable: true,
      tip: "Collada — auto-converts to GLB via trimesh (MIT)",
      detectRe: /\bcollada\b|\.dae\b|\bdae\b/i,
    },
    {
      key: "ply",
      label: "PLY",
      tier: "green-2",
      prio: 8,
      clickable: true,
      tip: "Auto-converts to GLB via trimesh (MIT)",
      detectRe: /\.ply\b|\bply\b(?!wood)/i,
    },
    {
      key: "3mf",
      label: "3MF",
      tier: "green-2",
      prio: 9,
      clickable: true,
      tip: "Auto-converts to GLB via trimesh (MIT)",
      detectRe: /\b3mf\b|\.3mf\b/i,
    },
    {
      key: "blend",
      label: "BLEND",
      tier: "green-2",
      prio: 10,
      clickable: true,
      tip: "Blender file — export/convert to GLB (requires Blender)",
      detectRe: /\bblender\b|\.blend\b|\bblend\b(?!er)/i,
    },

    // --- Yellow-1: Proprietary convertible (RvtIO MIT) ---
    {
      key: "rfa",
      label: "RFA",
      tier: "yellow-1",
      prio: 11,
      clickable: true,
      tip: "Revit Family — tries RvtIO (MIT); only works if embedded 3D mesh exists (pure parametric .rfa fails without Revit; prefer IFC/OBJ/GLB/STL)",
      detectRe: /\brev(?:it)?\b|\.rfa\b|\brfa\b/i,
    },

    // --- Yellow-2: Archives (auto-unzip & convert) ---
    {
      key: "ifczip",
      label: "IFCZIP",
      tier: "green-1",
      prio: 12,
      clickable: true,
      tip: "Zipped IFC — bridge unzips & imports directly into BIMCraft",
      detectRe: /\bifczip\b|\.ifczip\b/i,
    },
    {
      key: "zip",
      label: "ZIP",
      tier: "yellow-2",
      prio: 13,
      clickable: true,
      tip: "Archive — bridge unzips & picks best supported file inside",
      detectRe: /\bzip\b|\.zip\b/i,
    },

    // --- Orange: Partial / 2D-only / tricky ---
    {
      key: "dxf",
      label: "DXF",
      tier: "orange",
      prio: 14,
      clickable: true,
      tip: "2D CAD only (no 3D geometry)",
      detectRe: /\bdxf\b|\.dxf\b/i,
    },
    {
      key: "rvt",
      label: "RVT",
      tier: "orange",
      prio: 15,
      clickable: true,
      tip: "Revit project file — slow/heavy conversion via RvtIO; prefer RFA/IFC/GLB",
      detectRe: /\.rvt\b|\brvt\b/i,
    },

    // --- Red: Unsupported / skip ---
    {
      key: "skp",
      label: "SKP",
      tier: "red",
      prio: 20,
      clickable: false,
      tip: "SketchUp (.skp) — not supported in BIMCraft",
      detectRe: /\bsketchup\b|\.skp\b|\bskp\b/i,
    },
    {
      key: "dwg",
      label: "DWG",
      tier: "red",
      prio: 21,
      clickable: false,
      tip: "AutoCAD DWG — not supported directly; pick DXF/IFC/GLB",
      detectRe: /\bautocad\b|\.dwg\b|\bdwg\b/i,
    },
    {
      key: "max",
      label: "3DS",
      tier: "red",
      prio: 22,
      clickable: false,
      tip: "3ds Max — unsupported proprietary format",
      detectRe: /\b3ds\s*max\b|\b3ds\b|\.max\b/i,
    },
    {
      key: "gsm",
      label: "ARCHICAD",
      tier: "red",
      prio: 23,
      clickable: false,
      tip: "ArchiCAD (.gsm) — unsupported proprietary format",
      detectRe: /\barchicad\b|\.gsm\b|\bgsm\b/i,
    },
    {
      key: "3dm",
      label: "RHINO",
      tier: "red",
      prio: 24,
      clickable: false,
      tip: "Rhino (.3dm) — unsupported proprietary format",
      detectRe: /\brhino(?:ceros)?\b|\.3dm\b|\b3dm\b/i,
    },
    {
      key: "fbx",
      label: "FBX",
      tier: "red",
      prio: 25,
      clickable: false,
      tip: "FBX — unsupported without manual Blender export",
      detectRe: /\bfbx\b|\.fbx\b/i,
    },
    {
      key: "vwx",
      label: "VWX",
      tier: "red",
      prio: 26,
      clickable: false,
      tip: "Vectorworks — unsupported proprietary format",
      detectRe: /\bvectorworks\b|\.vwx\b|\bvwx\b/i,
    },
    {
      key: "allplan",
      label: "ALLPLAN",
      tier: "red",
      prio: 27,
      clickable: false,
      tip: "Allplan — unsupported proprietary format",
      detectRe: /\ballplan\b/i,
    },
    {
      key: "dgn",
      label: "DGN",
      tier: "red",
      prio: 28,
      clickable: false,
      tip: "MicroStation DGN — unsupported proprietary format",
      detectRe: /\bmicrostation\b|\.dgn\b|\bdgn\b/i,
    },
    {
      key: "step",
      label: "STEP",
      tier: "red",
      prio: 29,
      clickable: false,
      tip: "STEP CAD solid — not supported directly",
      detectRe: /\.stp\b|\.step\b|\bstep\s*file\b|\bstep\b(?=\s*\()/i,
    },
    {
      key: "sat",
      label: "SAT",
      tier: "red",
      prio: 30,
      clickable: false,
      tip: "ACIS SAT solid — not supported directly",
      detectRe: /\.sat\b|\bacis\b/i,
    },
  ];
})();
