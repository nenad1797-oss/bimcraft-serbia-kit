#!/usr/bin/env python3
"""Reversible AssetLibrary PBR albedo calibrator & Archi Glass Krupaja installer.

Run inside headless Blender 5.x:
    blender -b --python tools/patch_asset_library.py -- --lib "<AssetLibrary>" --dry-run
    blender -b --python tools/patch_asset_library.py -- --lib "<AssetLibrary>" --apply
    blender -b --python tools/patch_asset_library.py -- --lib "<AssetLibrary>" --revert
    blender -b --python tools/patch_asset_library.py -- --lib "<AssetLibrary>" --install-archi-glass

Note: Blender edits one target .blend at a time via a tiny subprocess per file so linked
node groups and library paths are preserved cleanly without corrupting unrelated datablocks.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CHANGELOG = HERE / "albedo_changelog.json"
BACKUP_FILENAME = "_bimolex_albedo_backup.json"


def _parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Patch/revert shared Blender AssetLibrary PBR albedos")
    p.add_argument("--lib", required=True, help="Root path to shared Blender AssetLibrary")
    p.add_argument("--changelog", default=str(DEFAULT_CHANGELOG), help="Path to albedo_changelog.json")
    p.add_argument("--dry-run", action="store_true", help="Print planned changes without modifying disk")
    p.add_argument("--apply", action="store_true", help="Apply calibrations and save backup manifest")
    p.add_argument("--revert", action="store_true", help="Restore original values from backup manifest")
    p.add_argument("--install-archi-glass", action="store_true", help="Create 02_Materials/Archi_Glass_Krupaja.blend if missing")
    return p.parse_args(argv)


WORKER_CODE = r"""
import json, sys, bpy
cfg = json.loads(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8").read())
mode = cfg["mode"]
entries = cfg["entries"]
backups = {}

for e in entries:
    adj = e["adjustment"]
    method = adj.get("method")
    node_name = adj.get("node_name", "")
    sock_name = adj.get("socket_name", "")
    sock_idx = adj.get("socket_index")
    bkey = f"{e['rel_path']}::{e['material']}::{method}::{node_name}::{sock_name if sock_name else sock_idx}"

    if mode == "revert":
        bval = cfg.get("backup", {}).get(bkey)
        if bval is None:
            continue
        if bval.get("kind") == "image_colorspace":
            img = bpy.data.images.get(bval["image"])
            if img is not None:
                img.colorspace_settings.name = bval["old_val"]
                print(f"REVERTED colorspace {img.name} -> {bval['old_val']}")
            continue
        mat = bpy.data.materials.get(e["material"])
        if mat is None or not mat.use_nodes or mat.node_tree is None:
            continue
        nt = mat.node_tree
        if bval.get("kind") == "socket_val":
            n = nt.nodes.get(bval["node"])
            if n is not None:
                if bval.get("index") is not None and bval["index"] < len(n.inputs):
                    n.inputs[bval["index"]].default_value = bval["old_val"]
                elif bval.get("socket") in n.inputs:
                    val = bval["old_val"]
                    n.inputs[bval["socket"]].default_value = tuple(val) if isinstance(val, list) else val
                print(f"REVERTED {e['material']} {bval['node']}")
        continue

    # apply mode (idempotent — only records original backup on first patch!)
    already_backed = bkey in cfg.get("backup", {})
    if method == "image_colorspace":
        img = bpy.data.images.get(adj["image_name"])
        if img is None:
            print(f"SKIP missing image {adj['image_name']} in {bpy.data.filepath}")
            continue
        if not already_backed:
            backups[bkey] = {"kind": "image_colorspace", "image": img.name, "old_val": img.colorspace_settings.name}
        img.colorspace_settings.name = adj["new_colorspace"]
        print(f"PATCHED colorspace {img.name} -> {adj['new_colorspace']}")
        continue

    mat = bpy.data.materials.get(e["material"])
    if mat is None or not mat.use_nodes or mat.node_tree is None:
        print(f"SKIP missing material {e['material']} in {bpy.data.filepath}")
        continue
    nt = mat.node_tree
    n = nt.nodes.get(node_name)
    if n is None:
        print(f"SKIP missing node {node_name} in {e['material']}")
        continue

    if method == "socket_index":
        if sock_idx is not None and sock_idx < len(n.inputs) and not n.inputs[sock_idx].is_linked:
            old_v = float(n.inputs[sock_idx].default_value)
            if not already_backed:
                backups[bkey] = {"kind": "socket_val", "node": node_name, "index": int(sock_idx), "old_val": old_v}
            n.inputs[sock_idx].default_value = float(adj["new_value"])
            print(f"PATCHED {e['material']}.{node_name}.inputs[{sock_idx}]: {old_v:.4f} -> {adj['new_value']}")
    elif method == "socket_value":
        if sock_name in n.inputs and not n.inputs[sock_name].is_linked:
            old_v = n.inputs[sock_name].default_value
            if hasattr(old_v, "__len__"):
                old_ser = [float(x) for x in old_v]
                if not already_backed:
                    backups[bkey] = {"kind": "socket_val", "node": node_name, "socket": sock_name, "old_val": old_ser}
                n.inputs[sock_name].default_value = tuple(adj["new_value"])
            else:
                if not already_backed:
                    backups[bkey] = {"kind": "socket_val", "node": node_name, "socket": sock_name, "old_val": float(old_v)}
                n.inputs[sock_name].default_value = float(adj["new_value"])
            print(f"PATCHED {e['material']}.{node_name}.{sock_name} -> {adj['new_value']}")
    elif method == "base_color_mul":
        if sock_name in n.inputs and not n.inputs[sock_name].is_linked:
            old_c = [float(x) for x in n.inputs[sock_name].default_value]
            if not already_backed:
                backups[bkey] = {"kind": "socket_val", "node": node_name, "socket": sock_name, "old_val": old_c}
            vm = float(adj.get("value_mul", 1.0))
            base_c = cfg.get("backup", {}).get(bkey, {}).get("old_val", old_c)
            n.inputs[sock_name].default_value = (base_c[0] * vm, base_c[1] * vm, base_c[2] * vm, base_c[3])
            print(f"PATCHED {e['material']}.{node_name}.{sock_name} * {vm:.3f}")

if backups:
    open(cfg["backup_out"], "w", encoding="utf-8").write(json.dumps(backups, indent=2))
bpy.ops.wm.save_mainfile()
print(f"SAVED {bpy.data.filepath} (mode={mode}, edits={len(entries)})")
"""


def _install_archi_glass(lib_root: Path) -> int:
    dst = lib_root / "02_Materials" / "Archi_Glass_Krupaja.blend"
    if dst.is_file():
        print(f"[OK] Archi Glass Krupaja already installed: {dst}")
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Build using Bimolex's exact programmatic glass generator
    bmx_parent = HERE.parent / "bimolex" / "blender"
    code = f"""
import sys, bpy
sys.path.insert(0, r"{bmx_parent}")
from bimolex.io.library import _build_archi_glass_programmatic, ARCHI_GLASS_NAME
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
mat = _build_archi_glass_programmatic(ARCHI_GLASS_NAME)
mat.use_fake_user = True
mat.asset_mark()
bpy.ops.wm.save_as_mainfile(filepath=r"{dst}")
print("INSTALLED", r"{dst}")
"""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tmp_py = tf.name
    try:
        proc = subprocess.run([bpy_exe(), "-b", "--python", tmp_py], capture_output=True, text=True, check=False)
        print(proc.stdout.strip()[-400:])
        return proc.returncode
    finally:
        Path(tmp_py).unlink(missing_ok=True)


def bpy_exe() -> str:
    return sys.executable if "blender" in Path(sys.executable).name.lower() else "blender"


def main() -> int:
    args = _parse_args(sys.argv)
    lib_root = Path(args.lib)
    if not lib_root.is_dir():
        print(f"ERROR AssetLibrary not found: {lib_root}")
        return 2

    if args.install_archi_glass:
        rc = _install_archi_glass(lib_root)
        if not (args.dry_run or args.apply or args.revert):
            return rc

    changelog_path = Path(args.changelog)
    if not changelog_path.is_file():
        print(f"ERROR changelog not found: {changelog_path}")
        return 2
    entries = json.loads(changelog_path.read_text(encoding="utf-8"))
    if isinstance(entries, dict):
        entries = entries.get("entries") or []

    by_file: dict[str, list[dict]] = {}
    for e in entries:
        by_file.setdefault(e["rel_path"], []).append(e)

    backup_path = lib_root / BACKUP_FILENAME
    backup_data = json.loads(backup_path.read_text(encoding="utf-8")) if backup_path.is_file() else {}

    if args.dry_run or not (args.apply or args.revert):
        print(f"=== DRY RUN: {len(entries)} calibration(s) across {len(by_file)} .blend file(s) ===")
        for rel, group in by_file.items():
            fp = lib_root / rel
            status = "FOUND" if fp.is_file() else "MISSING"
            print(f"[{status}] {rel}")
            for e in group:
                print(f"   - {e['material']} ({e['category']}): {e.get('measured_linear_lum')} -> {e.get('target_linear_lum')} | {e['adjustment']}")
        return 0

    mode = "revert" if args.revert else "apply"
    if mode == "revert" and not backup_data:
        print(f"ERROR backup manifest not found: {backup_path}")
        return 2

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as wf:
        wf.write(WORKER_CODE)
        worker_py = wf.name

    try:
        new_backups = dict(backup_data)
        for rel, group in by_file.items():
            fp = lib_root / rel
            if not fp.is_file():
                print(f"SKIP missing file: {fp}")
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as cf, \
                 tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as bf:
                cfg_p = Path(cf.name)
                bak_p = Path(bf.name)
            cfg_p.write_text(json.dumps({
                "mode": mode,
                "entries": group,
                "backup": backup_data,
                "backup_out": str(bak_p),
            }), encoding="utf-8")
            proc = subprocess.run(
                [bpy_exe(), "-b", str(fp), "--python", worker_py, "--", str(cfg_p)],
                capture_output=True, text=True, check=False,
            )
            if proc.returncode != 0:
                print(f"ERROR patching {rel}: {proc.stderr[-300:]}")
            else:
                for line in proc.stdout.splitlines():
                    if line.startswith(("SAVED", "SKIP")):
                        print(" ", line)
                if mode == "apply" and bak_p.is_file():
                    raw_b = bak_p.read_text(encoding="utf-8").strip()
                    if raw_b:
                        new_backups.update(json.loads(raw_b))
            cfg_p.unlink(missing_ok=True)
            bak_p.unlink(missing_ok=True)

        if mode == "apply":
            backup_path.write_text(json.dumps(new_backups, indent=2), encoding="utf-8")
            print(f"[OK] Saved reversible backup -> {backup_path}")
        elif mode == "revert":
            print(f"[OK] Reverted all calibrated materials from {backup_path}")
    finally:
        Path(worker_py).unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
