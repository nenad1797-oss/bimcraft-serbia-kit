"""List or load permanently saved BIMobject .bimf assets from families/bimobject/."""
__title__ = "RS Load Asset"

import os
from pathlib import Path

import bimcraft as bc


def _find_kit_root():
    candidates = []
    env_dir = os.environ.get("BIMCRAFT_SERBIA_KIT")
    if env_dir:
        candidates.append(Path(env_dir.strip()))
    try:
        here = Path(__file__).resolve().parent
        marker = here.parent / "serbia_kit_root.txt"
        if marker.is_file():
            candidates.append(Path(marker.read_text(encoding="utf-8").strip()))
        candidates.append(here.parent)
    except NameError:
        pass
    candidates.append(Path.cwd())
    for root in candidates:
        if (root / "families").is_dir() or (root / "templates").is_dir():
            return root
    return None


def _list_saved_assets(assets_dir):
    if not assets_dir.is_dir():
        return []
    # Recursive glob: flat families/bimobject/ for v1, subfolder-ready for v2
    files = sorted(assets_dir.rglob("*.bimf"), key=lambda p: p.relative_to(assets_dir).as_posix().lower())
    return files


def _pick_asset(files, assets_dir, query):
    q = query.strip()
    if q.isdigit():
        idx = int(q) - 1
        if 0 <= idx < len(files):
            return files[idx], []

    ql = q.lower()
    for p in files:
        if p.stem.lower() == ql or p.name.lower() == ql:
            return p, []

    matches = [p for p in files if ql in p.relative_to(assets_dir).as_posix().lower()]
    if len(matches) == 1:
        return matches[0], []
    return None, matches


def main(
    asset_name: str = "",
    place_x_mm: bc.Length = 0.0,
    place_y_mm: bc.Length = 0.0,
    place_instance: bool = True,
):
    """List or load saved .bimf assets from families/bimobject/ into this project.

    asset_name: blank lists all saved assets; or enter a number (e.g. '1') or name/search text
    place_x_mm: X insertion coordinate in mm
    place_y_mm: Y insertion coordinate in mm
    place_instance: place one instance immediately after loading
    """
    kit_root = _find_kit_root()
    if kit_root is None:
        return "Could not locate bimcraft-serbia-kit folder (set BIMCRAFT_SERBIA_KIT)."

    assets_dir = kit_root / "families" / "bimobject"
    files = _list_saved_assets(assets_dir)

    if not files:
        print("Saved asset folder:", assets_dir)
        return "No saved .bimf assets yet. Select an imported object and click RS Save Asset."

    q = asset_name.strip()
    if not q:
        print("=== SAVED BIMOBJECT ASSETS (%s) ===" % assets_dir)
        for idx, p in enumerate(files, start=1):
            rel = p.relative_to(assets_dir).as_posix()
            size_kb = p.stat().st_size / 1024.0
            print("  %2d. %s (%.1f KB)" % (idx, rel, size_kb))
        print("Run RS Load Asset with the number (e.g. '1') or part of the name to load.")
        return "%d saved asset(s) in %s." % (len(files), str(assets_dir))

    target, matches = _pick_asset(files, assets_dir, q)
    if target is None:
        if matches:
            print("Multiple assets matched '%s':" % q)
            for p in matches:
                print("  -", p.relative_to(assets_dir).as_posix())
            return "Multiple matches for '%s' — be more specific or use the list number." % q
        return "No saved asset matched '%s'. Leave asset_name blank to see all %d asset(s)." % (q, len(files))

    resp = bc.execute("family", {"path": target.as_posix(), "overwrite": "no"}) or {}
    fam_name = str(resp.get("name") or target.stem)
    fam_cat = str(((resp.get("family") or {}).get("category")) or "generic").lower()
    print("Loaded family:", fam_name, "(category: %s)" % fam_cat)

    if not place_instance:
        return "Loaded '%s' from %s." % (fam_name, target.name)

    if fam_cat in ("door", "window"):
        return "Loaded %s family '%s' — place it on a wall with the %s tool." % (
            fam_cat,
            fam_name,
            fam_cat.title(),
        )

    comp = bc.execute("component", {"family": fam_name, "at": [float(place_x_mm), float(place_y_mm)]}) or {}
    cid = comp.get("id")
    if cid is not None:
        bc.select([cid])
        print("Placed instance id:", cid)
    return "Loaded and placed '%s' at (%.0f, %.0f) mm." % (fam_name, float(place_x_mm), float(place_y_mm))
