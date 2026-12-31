"""MIT-licensed IOExtend/RvtIO CLI adapter (.rfa/.rvt -> .glb or .ifc)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .base import ConversionResult, Converter

_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_IFC_GEOM_TOKENS = (
    "IFCSHAPEREPRESENTATION",
    "IFCPRODUCTDEFINITIONSHAPE",
    "IFCFACETEDBREP",
    "IFCTRIANGULATEDFACESET",
    "IFCEXTRUDEDAREASOLID",
    "IFCSWEPTAREASOLID",
    "IFCPOLYGONALFACESET",
)


def _ifc_has_geometry(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore").upper()
    except OSError:
        return False
    return any(tok in text for tok in _IFC_GEOM_TOKENS)


def find_rvtio_binary() -> Optional[str]:
    env_bin = os.environ.get("RVTIO_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    which = shutil.which("rvtio")
    if which:
        return which
    dotnet_tools = Path.home() / ".dotnet" / "tools"
    for name in ("rvtio.exe", "rvtio"):
        cand = dotnet_tools / name
        if cand.is_file():
            return str(cand)
    return None


def _summarize_report(report_path: Path) -> str:
    if not report_path.is_file():
        return ""
    try:
        rep = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    parts = []
    if isinstance(rep, dict):
        for key in ("exportedElements", "exportedCount", "elementsExported", "totalElements"):
            if key in rep:
                parts.append(f"exported={rep[key]}")
                break
        skipped = rep.get("skippedElements") or rep.get("omitted") or rep.get("leftOut")
        if isinstance(skipped, list) and skipped:
            parts.append(f"skipped={len(skipped)}")
    return (" [" + ", ".join(parts) + "]") if parts else ""


class RvtIOConverter(Converter):
    name = "rvtio"
    supported_inputs = ("rfa", "rvt")
    output_format = "glb"
    license_note = "MIT (IOExtend/RvtIO — free for commercial use)"

    def _binary(self) -> Optional[str]:
        return find_rvtio_binary()

    def is_available(self) -> bool:
        return self._binary() is not None

    def convert(self, src_path: Path, out_dir: Path, preferred_output: str = "glb") -> ConversionResult:
        exe = self._binary()
        if not exe:
            return ConversionResult(
                ok=False,
                converter_name=self.name,
                message="rvtio not found (install: dotnet tool install --global RvtIO.Cli).",
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        pref = preferred_output.lower().lstrip(".")
        if pref not in ("glb", "ifc"):
            pref = "glb"
        order = [pref, "ifc" if pref == "glb" else "glb"]
        report_json = out_dir / f"{src_path.stem}.rvtio.report.json"

        errors = []
        for idx, fmt in enumerate(order):
            out_file = out_dir / f"{src_path.stem}.{fmt}"
            if fmt == "glb":
                cmd = [exe, str(src_path), str(out_file), "--report", str(report_json)]
            else:
                cmd = [
                    exe,
                    str(src_path),
                    str(out_file),
                    "--ifc-length-unit",
                    "mm",
                    "--report",
                    str(report_json),
                ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                creationflags=_CREATION_FLAGS,
            )
            if proc.returncode == 0 and out_file.is_file() and out_file.stat().st_size > 0:
                if fmt == "ifc" and not _ifc_has_geometry(out_file):
                    out_file.unlink(missing_ok=True)
                    errors.append("ifc: RvtIO produced an empty IFC with 0 geometry elements")
                    continue
                summary = _summarize_report(report_json)
                tag = fmt.upper() if idx == 0 else f"{fmt.upper()} fallback"
                return ConversionResult(
                    ok=True,
                    converter_name=self.name,
                    output_path=out_file,
                    output_format=fmt,
                    message=f"Converted via RvtIO ({tag}) -> {out_file.name}{summary}",
                )
            combined_out = (proc.stderr or "") + "\n" + (proc.stdout or "")
            if fmt == "glb" and (proc.returncode == 4 or "no decoded triangle geometry" in combined_out.lower()):
                return ConversionResult(
                    ok=False,
                    converter_name=self.name,
                    message=(
                        "This standalone .rfa uses parametric Revit geometry with no embedded 3D mesh, "
                        "so RvtIO cannot convert it without Revit. Download IFC, OBJ, GLB, STL, or DAE "
                        "for this product instead."
                    ),
                )
            err = (proc.stderr or proc.stdout).strip()[:300]
            errors.append(f"{fmt}: rc={proc.returncode} {err}")

        return ConversionResult(
            ok=False,
            converter_name=self.name,
            message="RvtIO conversion failed (" + "; ".join(errors) + ")",
        )
