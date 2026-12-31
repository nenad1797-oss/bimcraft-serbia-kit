"""LGPL-licensed IfcOpenShell IfcConvert adapter (.ifc -> .glb)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .base import ConversionResult, Converter

_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class IfcConvertAdapter(Converter):
    name = "ifcconvert"
    supported_inputs = ("ifc",)
    output_format = "glb"
    license_note = "LGPL-3.0 (IfcOpenShell — free for commercial use)"

    def _binary(self) -> Optional[str]:
        env_bin = os.environ.get("IFCCONVERT_BIN")
        if env_bin and Path(env_bin).is_file():
            return env_bin
        return shutil.which("IfcConvert") or shutil.which("ifcconvert")

    def is_available(self) -> bool:
        return self._binary() is not None

    def convert(self, src_path: Path, out_dir: Path) -> ConversionResult:
        exe = self._binary()
        if not exe:
            return ConversionResult(
                ok=False,
                converter_name=self.name,
                message="IfcConvert not found on PATH (optional IfcOpenShell CLI).",
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        out_glb = out_dir / f"{src_path.stem}.glb"
        cmd = [exe, str(src_path), str(out_glb)]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            creationflags=_CREATION_FLAGS,
        )
        if proc.returncode == 0 and out_glb.is_file():
            return ConversionResult(
                ok=True,
                converter_name=self.name,
                output_path=out_glb,
                output_format="glb",
                message=f"Converted via IfcConvert -> {out_glb.name}",
            )
        err = (proc.stderr or proc.stdout).strip()[:400]
        return ConversionResult(
            ok=False,
            converter_name=self.name,
            message=f"IfcConvert failed (rc={proc.returncode}): {err}",
        )
