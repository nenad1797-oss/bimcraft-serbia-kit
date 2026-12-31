#!/usr/bin/env python3
"""Install bimcraft-serbia-kit PyAddins, ribbon buttons, and Serbia.bimt template.

Usage:
    python scripts/install_pyaddins.py --dry-run
    python scripts/install_pyaddins.py --with-buttons --register-template
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List

SCRIPTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = SCRIPTS_DIR.parent
TEMPLATE_BIMT = KIT_ROOT / "templates" / "Serbia.bimt"

PYADDINS = [
    ("open_asset_browser.py", "RS Asset Browser", "Open BIMobject.com (auto-starts silent converter bridge)"),
    ("save_asset.py", "RS Save Asset", "Save selected object permanently to families/bimobject/ (.bimf)"),
    ("load_asset.py", "RS Load Asset", "List or load saved BIMobject .bimf assets into this project"),
    ("audit_converted.py", "RS Audit CONV", "Highlight unverified [CONV] imported objects"),
    ("load_niche_assembly.py", "RS Niche Assembly", "Load one niche wall/roof assembly from JSON"),
    ("serbia_energy_check.py", "RS Energy Check", "Preliminary Pravilnik 61/2011 U-value & class check"),
    ("export_energy_rs.py", "RS Energy Export", "Export .xlsx/.csv/.ifc takeoff for URSA/KnaufTerm/EnergyPlus"),
]


def default_bimcraft_config_dir() -> Path:
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))
        return Path(appdata) / "BIMCraft"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "BIMCraft"
    return Path.home() / ".config" / "BIMCraft"


def default_pyaddins_folder() -> Path:
    env = os.environ.get("BIMCRAFT_PYADDINS")
    if env:
        return Path(env)
    return default_bimcraft_config_dir() / "pyaddins"


def load_buttons_list(buttons_path: Path) -> List[Dict[str, object]]:
    if not buttons_path.is_file():
        return []
    try:
        raw = json.loads(buttons_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(raw, dict) and isinstance(raw.get("buttons"), list):
        return raw["buttons"]
    if isinstance(raw, list):
        return raw
    return []


def register_template(config_dir: Path, template_path: Path, dry_run: bool) -> None:
    tpl_json = config_dir / "templates.json"
    files: List[str] = []
    if tpl_json.is_file():
        try:
            raw = json.loads(tpl_json.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("files"), list):
                files = [str(p) for p in raw["files"] if isinstance(p, str) and p.strip()]
        except Exception:
            files = []
    target_str = str(template_path.resolve())
    files = [f for f in files if os.path.normcase(f) != os.path.normcase(target_str)]
    files.insert(0, target_str)
    print(f"  [{'DRY-RUN' if dry_run else 'WRITE'}] {tpl_json} (first template: {target_str})")
    if not dry_run:
        tpl_json.parent.mkdir(parents=True, exist_ok=True)
        tpl_json.write_text(json.dumps({"files": files}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Install bimcraft-serbia-kit PyAddins & template.")
    parser.add_argument("--target", type=Path, default=None, help="Override PyAddins folder")
    parser.add_argument("--with-buttons", action="store_true", help="Register ribbon buttons in buttons.json")
    parser.add_argument("--register-template", action="store_true", help="Add Serbia.bimt to BIMCraft New Project templates")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without writing files")
    args = parser.parse_args()

    target_root: Path = args.target if args.target is not None else default_pyaddins_folder()
    scripts_out = target_root / "scripts"

    print(f"Target PyAddins folder: {target_root}")
    for fname, _label, _tip in PYADDINS:
        src = SCRIPTS_DIR / fname
        dst = scripts_out / fname
        print(f"  [{'DRY-RUN' if args.dry_run else 'COPY'}] {src.name} -> {dst}")
        if not args.dry_run:
            scripts_out.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Save marker pointing back to kit root so installed scripts always find catalogs/ and asset-bridge/
    marker_path = target_root / "serbia_kit_root.txt"
    print(f"  [{'DRY-RUN' if args.dry_run else 'WRITE'}] {marker_path} -> {KIT_ROOT}")
    if not args.dry_run:
        target_root.mkdir(parents=True, exist_ok=True)
        marker_path.write_text(str(KIT_ROOT.resolve()) + "\n", encoding="utf-8")

    if args.with_buttons:
        buttons_path = target_root / "buttons.json"
        buttons = load_buttons_list(buttons_path)
        for fname, label, tip in PYADDINS:
            stem = Path(fname).stem
            entry = {
                "label": label,
                "script": stem,
                "panel": "Serbia Kit",
                "tip": tip,
                "inputs": {},
            }
            existing_idx = next((i for i, b in enumerate(buttons) if b.get("label") == label), None)
            if existing_idx is not None:
                buttons[existing_idx] = entry
            else:
                buttons.append(entry)
        # BIMCraft expects {"buttons": [...]} (see crates/pyaddins/src/store.rs)
        payload = {"buttons": buttons}
        print(f"  [{'DRY-RUN' if args.dry_run else 'WRITE'}] {buttons_path} ({len(buttons)} buttons)")
        if not args.dry_run:
            buttons_path.parent.mkdir(parents=True, exist_ok=True)
            buttons_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.register_template:
        if TEMPLATE_BIMT.is_file():
            register_template(default_bimcraft_config_dir(), TEMPLATE_BIMT, args.dry_run)
        else:
            print(f"  [WARN] Template not found: {TEMPLATE_BIMT}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
