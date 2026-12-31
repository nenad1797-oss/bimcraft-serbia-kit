"""Optional Bonsai (Blender) mesh-cleanup sidekick helper."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional


def find_blender() -> Optional[str]:
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    which = shutil.which("blender")
    if which:
        return which
    if os.name == "nt":
        pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
        if pf.is_dir():
            matches = sorted(pf.glob("Blender */blender.exe"), reverse=True)
            if matches:
                return str(matches[0])
    return None


def open_in_bonsai(file_path: Path) -> Dict[str, object]:
    """Launch Blender (with Bonsai add-on if installed) for manual origin/polygon cleanup."""
    if not file_path.is_file():
        return {"ok": False, "error": f"Cached file not found: {file_path}"}
    blender = find_blender()
    if not blender:
        return {
            "ok": False,
            "error": "Blender / Bonsai not found. Install Blender + Bonsai (https://bonsaibim.org/) or set BLENDER_BIN.",
        }

    ext = file_path.suffix.lower()
    if ext in (".glb", ".gltf"):
        py_expr = f"import bpy; bpy.ops.import_scene.gltf(filepath={str(file_path)!r})"
    elif ext == ".obj":
        py_expr = f"import bpy; bpy.ops.wm.obj_import(filepath={str(file_path)!r})"
    else:
        py_expr = f"print('Open this IFC manually in Bonsai IFC Project panel:', {str(file_path)!r})"

    try:
        subprocess.Popen([blender, "--python-expr", py_expr])
    except OSError as exc:
        return {"ok": False, "error": f"Failed to launch Blender: {exc}"}

    return {
        "ok": True,
        "blender": blender,
        "file": str(file_path),
        "message": "Launched Blender/Bonsai. Clean origin/scale/decimation, overwrite the cached file, then click Reload in BIMCraft.",
    }
