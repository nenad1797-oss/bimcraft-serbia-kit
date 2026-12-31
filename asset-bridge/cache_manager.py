"""Offline local cache manager for downloaded BIMobject / local assets (with .zip auto-extract)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FORMAT_PRIORITY = {
    "bimf": 1,
    "ifc": 2,
    "glb": 3,
    "gltf": 4,
    "obj": 5,
    "rfa": 6,
    "rvt": 7,
    "stl": 8,
    "dae": 9,
    "ply": 10,
    "3mf": 11,
    "off": 12,
    "dxf": 13,
    "blend": 20,
    "usd": 21,
    "usdz": 22,
    "fbx": 23,
    "3ds": 24,
    "max": 25,
    "ies": 30,
    "ldt": 31,
    "zip": 50,
    "ifczip": 51,
}

RENDER_3D_EXTS = {"blend", "usd", "usdz", "fbx", "obj", "3ds", "max", "glb", "gltf"}
LIGHT_EXTS = {"ies", "ldt"}
VALID_ROLES = {"bim", "render_3d", "ies", "textures"}

SUPPORTED_INNER_EXTS = {k for k in FORMAT_PRIORITY if k not in ("zip", "ifczip")}

BADGES = {
    "bimf": "[NATIVE .bimf]",
    "ifc": "[IFC/3D - STATIC]",
    "glb": "[IFC/3D - STATIC]",
    "gltf": "[IFC/3D - STATIC]",
    "obj": "[IFC/3D - STATIC]",
    "rfa": "[CONV RFA - VERIFY]",
    "rvt": "[CONV RVT - VERIFY]",
    "stl": "[CONV 3D - VERIFY]",
    "dae": "[CONV 3D - VERIFY]",
    "ply": "[CONV 3D - VERIFY]",
    "3mf": "[CONV 3D - VERIFY]",
    "off": "[CONV 3D - VERIFY]",
    "dxf": "[2D CAD - DXF]",
    "zip": "[AUTO-UNZIP]",
    "ifczip": "[AUTO-UNZIP]",
}


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (text or "").strip())
    return cleaned.strip("_")[:60] or "asset"


def format_badge(ext: str) -> str:
    return BADGES.get(ext.lower().lstrip("."), "[UNKNOWN]")


def pick_best_format(formats: List[str]) -> Optional[str]:
    norm = [f.lower().lstrip(".") for f in formats if f]
    ranked = sorted(norm, key=lambda f: FORMAT_PRIORITY.get(f, 99))
    return ranked[0] if ranked else None


def extract_best_from_archive(archive_path: Path, extract_dir: Path) -> Tuple[Optional[Path], List[str]]:
    """Safely extract .zip/.ifczip and return (best_supported_file, all_found_exts)."""
    extract_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = extract_dir.resolve()
    candidates: List[Path] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            target = (extract_dir / info.filename).resolve()
            if not str(target).startswith(str(root_resolved)):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            ext = target.suffix.lower().lstrip(".")
            if ext in SUPPORTED_INNER_EXTS:
                candidates.append(target)

    if not candidates:
        return None, []
    candidates.sort(key=lambda p: (FORMAT_PRIORITY.get(p.suffix.lower().lstrip("."), 99), p.name.lower()))
    found_exts = sorted({p.suffix.lower().lstrip(".") for p in candidates}, key=lambda e: FORMAT_PRIORITY.get(e, 99))
    return candidates[0], found_exts


class CacheManager:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache_dir / "index.json"
        if not self.index_path.is_file():
            self._save_index([])

    def _load_index(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_index(self, items: List[Dict[str, Any]]) -> None:
        self.index_path.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def list_items(self) -> List[Dict[str, Any]]:
        return self._load_index()

    def get_item(self, item_id: str) -> Optional[Dict[str, Any]]:
        for item in self._load_index():
            if item.get("id") == item_id:
                return item
        return None

    def _asset_dir(self, brand: str, product_name: str, asset_slug: str = "") -> Path:
        slug_brand = slugify(brand or "Generic")
        slug_prod = slugify(product_name or asset_slug or "Asset")
        return self.cache_dir / slug_brand / slug_prod

    def _write_asset_meta(self, asset_dir: Path, record: Dict[str, Any]) -> None:
        meta_path = asset_dir / "meta.json"
        meta_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _load_or_init_record(
        self,
        asset_dir: Path,
        brand: str,
        product_name: str,
        source_url: str,
        asset_slug: str = "",
    ) -> Dict[str, Any]:
        slug_brand = slugify(brand or "Generic")
        slug_prod = slugify(product_name or asset_slug or "Asset")
        item_id = slugify(asset_slug) if asset_slug else f"{slug_brand}_{slug_prod}"
        meta_path = asset_dir / "meta.json"
        if meta_path.is_file():
            try:
                rec = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(rec, dict):
                    rec.setdefault("ies_files", [])
                    rec.setdefault("render_3d_file", None)
                    rec.setdefault("render_3d_format", None)
                    rec.setdefault("textures_dir", None)
                    rec.setdefault("bim_file", rec.get("cached_file"))
                    rec.setdefault("asset_dir", str(asset_dir))
                    if source_url and not rec.get("source_url"):
                        rec["source_url"] = source_url
                    return rec
            except Exception:
                pass
        return {
            "id": item_id,
            "asset_slug": item_id,
            "brand": brand or "Generic",
            "product_name": product_name or slug_prod,
            "source_url": source_url or "",
            "asset_dir": str(asset_dir),
            "original_format": "",
            "archive_source": None,
            "archive_note": "",
            "cached_file": None,
            "bim_file": None,
            "converted_file": None,
            "converted_format": None,
            "render_3d_file": None,
            "render_3d_format": None,
            "ies_files": [],
            "textures_dir": None,
            "badge": "[UNKNOWN]",
            "sha256": "",
            "size_bytes": 0,
            "imported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }

    def _upsert_record(self, record: Dict[str, Any], asset_dir: Path) -> Dict[str, Any]:
        record["asset_dir"] = str(asset_dir)
        record["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._write_asset_meta(asset_dir, record)
        items = [it for it in self._load_index() if it.get("id") != record.get("id")]
        items.insert(0, record)
        self._save_index(items)
        return record

    def store_bytes(
        self,
        data: bytes,
        filename: str,
        brand: str,
        product_name: str,
        source_url: str,
        fmt: str,
        role: str = "bim",
        asset_slug: str = "",
    ) -> Dict[str, Any]:
        ext = fmt.lower().lstrip(".")
        norm_role = role.lower() if role and role.lower() in VALID_ROLES else "bim"
        if ext in LIGHT_EXTS:
            norm_role = "ies"
        elif norm_role == "bim" and ext in ("blend", "usd", "usdz", "fbx", "3ds", "max"):
            norm_role = "render_3d"

        asset_dir = self._asset_dir(brand, product_name, asset_slug=asset_slug)
        asset_dir.mkdir(parents=True, exist_ok=True)
        record = self._load_or_init_record(asset_dir, brand, product_name, source_url, asset_slug=asset_slug)

        safe_name = Path(filename).name
        if norm_role == "bim":
            sub_dir = asset_dir / "bim"
            sub_dir.mkdir(parents=True, exist_ok=True)
            dest_file = sub_dir / safe_name
            dest_file.write_bytes(data)

            archive_note = ""
            effective_file = dest_file
            effective_ext = ext
            if ext in ("zip", "ifczip"):
                try:
                    best, all_exts = extract_best_from_archive(dest_file, sub_dir / "extracted")
                except zipfile.BadZipFile:
                    best, all_exts = None, []
                if best is not None:
                    effective_file = best
                    effective_ext = best.suffix.lower().lstrip(".")
                    archive_note = f"Extracted .{effective_ext} from .{ext} (found: {', '.join('.' + e for e in all_exts)})"
                else:
                    archive_note = f"Archive .{ext} contained no supported BIM/3D file."

            record["original_format"] = effective_ext
            record["archive_source"] = str(dest_file) if ext in ("zip", "ifczip") else record.get("archive_source")
            record["archive_note"] = archive_note
            record["cached_file"] = str(effective_file)
            record["bim_file"] = str(effective_file)
            record["badge"] = format_badge(effective_ext)
            record["sha256"] = hashlib.sha256(data).hexdigest()
            record["size_bytes"] = len(data)
            return self._upsert_record(record, asset_dir)

        if norm_role == "render_3d":
            sub_dir = asset_dir / "render_3d"
            sub_dir.mkdir(parents=True, exist_ok=True)
            dest_file = sub_dir / safe_name
            dest_file.write_bytes(data)
            effective_file = dest_file
            effective_ext = ext
            if ext == "zip":
                try:
                    best, _ = extract_best_from_archive(dest_file, sub_dir / "extracted")
                except zipfile.BadZipFile:
                    best = None
                if best is not None:
                    effective_file = best
                    effective_ext = best.suffix.lower().lstrip(".")
            record["render_3d_file"] = str(effective_file)
            record["render_3d_format"] = effective_ext
            return self._upsert_record(record, asset_dir)

        if norm_role == "ies":
            sub_dir = asset_dir / "ies"
            sub_dir.mkdir(parents=True, exist_ok=True)
            dest_file = sub_dir / safe_name
            dest_file.write_bytes(data)
            ies_list = [p for p in record.get("ies_files", []) if p != str(dest_file)]
            ies_list.append(str(dest_file))
            record["ies_files"] = ies_list
            return self._upsert_record(record, asset_dir)

        # textures
        sub_dir = asset_dir / "render_3d" / "textures"
        sub_dir.mkdir(parents=True, exist_ok=True)
        dest_file = sub_dir / safe_name
        dest_file.write_bytes(data)
        if ext == "zip":
            try:
                extract_best_from_archive(dest_file, sub_dir)
            except zipfile.BadZipFile:
                pass
        record["textures_dir"] = str(sub_dir)
        return self._upsert_record(record, asset_dir)

    def store_file(
        self,
        src_path: Path,
        brand: str,
        product_name: str,
        source_url: str,
        fmt: Optional[str] = None,
        role: str = "bim",
        asset_slug: str = "",
    ) -> Dict[str, Any]:
        ext = (fmt or src_path.suffix).lower().lstrip(".")
        data = src_path.read_bytes()
        record = self.store_bytes(
            data, src_path.name, brand, product_name, source_url, ext, role=role, asset_slug=asset_slug
        )
        if ext == "obj":
            mtl = src_path.with_suffix(".mtl")
            target = record.get("render_3d_file") if role == "render_3d" else record.get("cached_file")
            if mtl.is_file() and target:
                shutil.copy2(mtl, Path(target).with_suffix(".mtl"))
        return record

    def update_conversion(self, item_id: str, converted_path: Path, converted_format: str) -> Optional[Dict[str, Any]]:
        items = self._load_index()
        updated: Optional[Dict[str, Any]] = None
        for item in items:
            if item.get("id") == item_id:
                item["converted_file"] = str(converted_path)
                item["converted_format"] = converted_format
                updated = item
                if item.get("asset_dir"):
                    self._write_asset_meta(Path(item["asset_dir"]), item)
                break
        if updated is not None:
            self._save_index(items)
        return updated
