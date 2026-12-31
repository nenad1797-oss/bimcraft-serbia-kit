"""MIT-licensed trimesh converter (.stl/.ply/.dae/.3mf/.off -> .glb)."""

from __future__ import annotations

from pathlib import Path

from .base import ConversionResult, Converter


class TrimeshConverter(Converter):
    name = "trimesh"
    supported_inputs = ("stl", "ply", "dae", "3mf", "off")
    output_format = "glb"
    license_note = "MIT (trimesh — free for commercial use)"

    def is_available(self) -> bool:
        try:
            import trimesh  # noqa: F401
            return True
        except Exception:
            return False

    def convert(self, src_path: Path, out_dir: Path, preferred_output: str = "glb") -> ConversionResult:
        try:
            import trimesh
        except Exception as exc:
            return ConversionResult(
                ok=False,
                converter_name=self.name,
                message=f"trimesh not available ({exc}). Install: pip install trimesh",
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        out_glb = out_dir / f"{src_path.stem}.glb"
        try:
            loaded = trimesh.load(str(src_path), force="scene")
            loaded.export(str(out_glb), file_type="glb")
        except Exception as exc:
            return ConversionResult(
                ok=False,
                converter_name=self.name,
                message=f"trimesh failed converting {src_path.name}: {exc}",
            )
        if not out_glb.is_file() or out_glb.stat().st_size == 0:
            return ConversionResult(
                ok=False,
                converter_name=self.name,
                message=f"trimesh produced empty output for {src_path.name}",
            )
        return ConversionResult(
            ok=True,
            converter_name=self.name,
            output_path=out_glb,
            output_format="glb",
            message=f"Converted {src_path.suffix.upper()} via trimesh (MIT) -> {out_glb.name}",
        )
