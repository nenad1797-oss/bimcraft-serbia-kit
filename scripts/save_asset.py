"""Save selected BIMCraft object(s) permanently as standalone .bimf files in families/bimobject/."""
__title__ = "RS Save Asset"

import json
import os
import re
import shutil
import subprocess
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


def _find_cli():
    env_cli = os.environ.get("BIMCRAFT_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    which = shutil.which("bimcraft-cli")
    if which:
        return Path(which)
    default_cli = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BIMCraft" / "bimcraft-cli.exe"
    if default_cli.is_file():
        return default_cli
    return None


def _safe_filename(name):
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", str(name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or "Saved_Asset"


def _rename_bimf_internal_name(bimf_path, new_name):
    data = json.loads(bimf_path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data["name"] = new_name
        bimf_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _pin_to_template(cli_path, template_path, bimf_path):
    cmd_payload = json.dumps({"path": bimf_path.as_posix(), "overwrite": "version"})
    proc = subprocess.run(
        [
            str(cli_path),
            "run",
            str(template_path),
            "--cmd",
            "family " + cmd_payload,
            "--save",
            str(template_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "bimcraft-cli failed").strip())


def main(
    selected: bc.Selection = bc.SELECTION,
    asset_name: str = "",
    pin_to_template: bool = False,
):
    """Save the selected object permanently to families/bimobject/ (.bimf).

    selected: object(s) selected in BIMCraft to save
    asset_name: optional clean name (single selection only; blank keeps family name)
    pin_to_template: also embed this family into templates/Serbia.bimt for all new projects
    """
    sel = selected if selected else bc.selection()
    if not sel:
        return "Select an imported object in BIMCraft first, then run RS Save Asset."

    kit_root = _find_kit_root()
    if kit_root is None:
        return "Could not locate bimcraft-serbia-kit folder (set BIMCRAFT_SERBIA_KIT)."

    out_dir = kit_root / "families" / "bimobject"
    out_dir.mkdir(parents=True, exist_ok=True)

    sel_set = set(int(i) for i in sel)
    elements = bc.query() or []
    families = []
    seen = set()
    for el in elements:
        eid = el.get("id")
        if eid is None or int(eid) not in sel_set:
            continue
        fam = str(el.get("family") or "").strip()
        if fam and fam not in seen:
            seen.add(fam)
            families.append(fam)

    if not families:
        return "Selected element(s) are not family-based objects (select a component, door, window, etc.)."

    custom_name = asset_name.strip()
    saved_paths = []
    pinned = []
    pin_errors = []

    cli_path = _find_cli() if pin_to_template else None
    template_path = kit_root / "templates" / "Serbia.bimt"

    for fam_name in families:
        target_name = custom_name if (custom_name and len(families) == 1) else fam_name
        file_stem = _safe_filename(target_name)
        out_path = out_dir / (file_stem + ".bimf")

        bc.execute("family", {"name": fam_name, "save": out_path.as_posix()})

        if custom_name and len(families) == 1 and target_name != fam_name:
            _rename_bimf_internal_name(out_path, target_name)

        saved_paths.append(str(out_path))
        print("Saved permanently:", out_path)

        if pin_to_template:
            if cli_path is None:
                pin_errors.append("bimcraft-cli not found — could not pin to Serbia.bimt")
            elif not template_path.is_file():
                pin_errors.append("Template not found: %s" % template_path)
            else:
                try:
                    _pin_to_template(cli_path, template_path, out_path)
                    pinned.append(target_name)
                    print("Pinned to Serbia.bimt:", target_name)
                except Exception as exc:
                    pin_errors.append("%s: %s" % (target_name, exc))

    msg = "Saved %d asset(s) to %s (preserved even if this project is deleted)." % (
        len(saved_paths),
        str(out_dir),
    )
    if pinned:
        msg += " Pinned %d to Serbia.bimt." % len(pinned)
    if pin_errors:
        for err in pin_errors:
            print("WARN:", err)
        msg += " Pin warning(s): %d." % len(pin_errors)
    return msg
