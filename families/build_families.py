#!/usr/bin/env python3
"""Build 12 detailed, native parametric Serbian .bimf families using bimcraft-cli.

Every opening uses smooth, non-plank Serbian materials (NO BIMCraft plank 'Timber'),
full-depth frames matching Wall Thickness, recessed leaves/sashes, glass panes,
aluminum sills, mullions, and handles/pull bars — modeled after BIMCraft's own
multi-solid Single Door / Casement Window architecture.

Output:
  families/openings/
    - RS_Vrata_Unutrasnja.bimf
    - RS_Vrata_Ulazna_Sigurnosna.bimf
    - RS_Vrata_Balkonska.bimf
    - RS_Prozor_Jednokrilni_PVC.bimf
    - RS_Prozor_Dvokrilni_PVC.bimf
    - RS_Prozor_Fiksni_Izlog.bimf
  families/electrical/
    - RS_Uticnica_Schuko_230V.bimf
    - RS_Prekidac_Jednopolni.bimf
    - RS_Svetiljka_Plafonska.bimf
    - RS_Razvodna_Tabla_RT.bimf
  families/heating_fixtures/
    - RS_Radijator_Panelni.bimf
    - RS_Kotao_Zidni.bimf
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
MATERIALS_JSON = ROOT / "catalogs" / "materials_rs.json"
SYMBOLS_JSON = ROOT / "catalogs" / "symbols_el_srps" / "srps_iec60617_symbols.json"
OUT_DIR = Path(__file__).resolve().parent

DEFAULT_CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BIMCraft" / "bimcraft-cli.exe"
REF_LEVEL_PLANE = "9e3c0a10-1f0b-4d8c-8a5e-0000000000a1"


def find_cli() -> Path:
    env_cli = os.environ.get("BIMCRAFT_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    which = shutil.which("bimcraft-cli")
    if which:
        return Path(which)
    if DEFAULT_CLI.is_file():
        return DEFAULT_CLI
    raise FileNotFoundError("Could not find bimcraft-cli. Set BIMCRAFT_CLI env var or install BIMCraft.")


def box_form(x0: Any, y0: Any, x1: Any, y1: Any, z0: Any, z1: Any, material: str, visibility: Dict[str, Any] | None = None) -> Dict[str, Any]:
    form: Dict[str, Any] = {
        "host": {"plane": REF_LEVEL_PLANE},
        "profile": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
        "from": z0,
        "to": z1,
        "material": material,
    }
    if visibility is not None:
        form["visibility"] = visibility
    return form


def door_frame_forms(frame_mat: str, full_wall_depth: bool = True, depth_expr: str = "Frame Depth") -> List[Dict[str, Any]]:
    y0 = "-Wall Thickness / 2" if full_wall_depth else f"-{depth_expr} / 2"
    y1 = "Wall Thickness / 2" if full_wall_depth else f"{depth_expr} / 2"
    return [
        # Left jamb
        box_form("-Width / 2", y0, "-Width / 2 + Frame Width", y1, 0.0, "Height - Frame Width", frame_mat),
        # Right jamb
        box_form("Width / 2 - Frame Width", y0, "Width / 2", y1, 0.0, "Height - Frame Width", frame_mat),
        # Top header
        box_form("-Width / 2", y0, "Width / 2", y1, "Height - Frame Width", "Height", frame_mat),
    ]


def lever_handles(x_left: str, x_right: str, leaf_thick: str, z0: float = 1000.0, z1: float = 1030.0) -> List[Dict[str, Any]]:
    return [
        # Exterior side (+y) lever
        box_form(x_left, f"{leaf_thick} / 2", x_right, f"{leaf_thick} / 2 + 58", z0, z1, "Metal"),
        # Interior side (-y) lever
        box_form(x_left, f"-{leaf_thick} / 2 - 58", x_right, f"-{leaf_thick} / 2", z0, z1, "Metal"),
        # Small rose escutcheons
        box_form(x_right, f"{leaf_thick} / 2", f"({x_right}) + 16", f"{leaf_thick} / 2 + 12", z0 - 15, z1 + 15, "Metal"),
        box_form(x_right, f"-{leaf_thick} / 2 - 12", f"({x_right}) + 16", f"-{leaf_thick} / 2", z0 - 15, z1 + 15, "Metal"),
    ]


def window_outer_frame(frame_mat: str) -> List[Dict[str, Any]]:
    # Note: In BIMCraft window families, `from`/`to` on REF_LEVEL_PLANE are measured relative to Sill Height automatically!
    # We clamp frame depth to min(Frame Depth, Wall Thickness) like BIMCraft's Casement Window.
    y0 = "-min(Frame Depth, Wall Thickness) / 2"
    y1 = "min(Frame Depth, Wall Thickness) / 2"
    return [
        box_form("-Width / 2", y0, "-Width / 2 + Frame Width", y1, 0.0, "Height", frame_mat),
        box_form("Width / 2 - Frame Width", y0, "Width / 2", y1, 0.0, "Height", frame_mat),
        box_form("-Width / 2 + Frame Width", y0, "Width / 2 - Frame Width", y1, "Height - Frame Width", "Height", frame_mat),
        box_form("-Width / 2 + Frame Width", y0, "Width / 2 - Frame Width", y1, 0.0, "Frame Width", frame_mat),
    ]


def window_sills() -> List[Dict[str, Any]]:
    return [
        # Exterior aluminum drip sill (+y faces exterior in BIMCraft openings)
        box_form("-Width / 2 - 20", "min(Frame Depth, Wall Thickness) / 2 - 10", "Width / 2 + 20", "Wall Thickness / 2 + 45", -22.0, 0.0, "RS Okapnica Aluminijum"),
        # Interior white PVC window board (-y faces interior)
        box_form("-Width / 2 - 20", "-Wall Thickness / 2 - 35", "Width / 2 + 20", "-min(Frame Depth, Wall Thickness) / 2 + 10", -24.0, 0.0, "RS PVC Profil Beli"),
    ]


def build_family_specs(symbols_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    syms = symbols_data["symbols"]
    specs: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. Interior Door — smooth white MDF/oak leaf + full-depth frame + levers
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Vrata_Unutrasnja",
            "category": "door",
            "operation": "swing",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 900.0},
                {"name": "Height", "kind": "length", "value": 2050.0},
                {"name": "Frame Width", "kind": "length", "value": 55.0},
                {"name": "Leaf Thickness", "kind": "length", "value": 42.0},
                {"name": "Frame Material", "kind": "material", "value": "RS Vrata MDF Belo"},
                {"name": "Leaf Material", "kind": "material", "value": "RS Vrata MDF Belo"},
                {"name": "U_Value", "kind": "number", "value": 1.8},
            ],
            "types": {
                "70 x 205 (WC - Bela)": {"Width": 700.0, "Height": 2050.0, "U_Value": 1.8},
                "80 x 205 (Kupatilo - Bela)": {"Width": 800.0, "Height": 2050.0, "U_Value": 1.8},
                "90 x 205 (Soba - Bela)": {"Width": 900.0, "Height": 2050.0, "U_Value": 1.8},
                "90 x 205 (Soba - Hrast)": {"Width": 900.0, "Height": 2050.0, "Frame Material": "RS Vrata Hrast Glatki", "Leaf Material": "RS Vrata Hrast Glatki", "U_Value": 1.8},
            },
            "forms": (
                door_frame_forms("Frame Material", full_wall_depth=True)
                + [
                    # Smooth recessed door leaf (no plank texture!)
                    box_form(
                        "-Width / 2 + Frame Width + 2", "-Leaf Thickness / 2",
                        "Width / 2 - Frame Width - 2", "Leaf Thickness / 2",
                        0.0, "Height - Frame Width - 2",
                        "Leaf Material",
                    ),
                ]
                + lever_handles("Width / 2 - Frame Width - 135", "Width / 2 - Frame Width - 40", "Leaf Thickness")
            ),
            "symbols": [
                {"line": [["-Width / 2 + Frame Width", "Wall Thickness / 2"], ["-Width / 2 + Frame Width", "Wall Thickness / 2 + Width - 2 * Frame Width"]]},
                {"arc": {"centre": ["-Width / 2 + Frame Width", "Wall Thickness / 2"], "radius": "Width - 2 * Frame Width", "from": 0.0, "to": 90.0}},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 2. Security Entrance Door (dark anthracite armored leaf + pull bar)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Vrata_Ulazna_Sigurnosna",
            "category": "door",
            "operation": "swing",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 1000.0},
                {"name": "Height", "kind": "length", "value": 2100.0},
                {"name": "Frame Width", "kind": "length", "value": 70.0},
                {"name": "Leaf Thickness", "kind": "length", "value": 68.0},
                {"name": "U_Value", "kind": "number", "value": 1.3},
            ],
            "types": {
                "100 x 210 (Ulazna stan)": {"Width": 1000.0, "Height": 2100.0, "U_Value": 1.3},
                "110 x 210 (Ulazna kuca)": {"Width": 1100.0, "Height": 2100.0, "U_Value": 1.2},
            },
            "forms": (
                door_frame_forms("RS Alu Profil Antracit RAL 7016", full_wall_depth=True)
                + [
                    # Bottom threshold strip
                    box_form("-Width / 2 + Frame Width", "-Leaf Thickness / 2 - 20", "Width / 2 - Frame Width", "Leaf Thickness / 2 + 20", 0.0, 22.0, "RS Okapnica Aluminijum"),
                    # Armored dark leaf
                    box_form("-Width / 2 + Frame Width + 2", "-Leaf Thickness / 2", "Width / 2 - Frame Width - 2", "Leaf Thickness / 2", 22.0, "Height - Frame Width - 2", "RS Sigurnosna Vrata Tamna"),
                    # Subtle horizontal stainless steel decorative inlays on exterior face (+y)
                    box_form("-Width / 2 + Frame Width + 15", "Leaf Thickness / 2", "Width / 2 - Frame Width - 15", "Leaf Thickness / 2 + 4", 550.0, 566.0, "Metal"),
                    box_form("-Width / 2 + Frame Width + 15", "Leaf Thickness / 2", "Width / 2 - Frame Width - 15", "Leaf Thickness / 2 + 4", 1050.0, 1066.0, "Metal"),
                    box_form("-Width / 2 + Frame Width + 15", "Leaf Thickness / 2", "Width / 2 - Frame Width - 15", "Leaf Thickness / 2 + 4", 1550.0, 1566.0, "Metal"),
                    # Exterior vertical stainless steel pull bar (+y)
                    box_form("Width / 2 - Frame Width - 125", "Leaf Thickness / 2 + 52", "Width / 2 - Frame Width - 95", "Leaf Thickness / 2 + 78", 620.0, 1620.0, "Metal"),
                    box_form("Width / 2 - Frame Width - 125", "Leaf Thickness / 2", "Width / 2 - Frame Width - 95", "Leaf Thickness / 2 + 52", 720.0, 745.0, "Metal"),
                    box_form("Width / 2 - Frame Width - 125", "Leaf Thickness / 2", "Width / 2 - Frame Width - 95", "Leaf Thickness / 2 + 52", 1495.0, 1520.0, "Metal"),
                    # Interior lever handle (-y)
                    box_form("Width / 2 - Frame Width - 140", "-Leaf Thickness / 2 - 58", "Width / 2 - Frame Width - 42", "-Leaf Thickness / 2", 1000.0, 1030.0, "Metal"),
                ]
            ),
            "symbols": [
                {"line": [["-Width / 2 + Frame Width", "Wall Thickness / 2"], ["-Width / 2 + Frame Width", "Wall Thickness / 2 + Width - 2 * Frame Width"]]},
                {"arc": {"centre": ["-Width / 2 + Frame Width", "Wall Thickness / 2"], "radius": "Width - 2 * Frame Width", "from": 0.0, "to": 90.0}},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 3. Glazed Balcony Door (white PVC frame + sash + glass pane + handle)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Vrata_Balkonska",
            "category": "door",
            "operation": "swing",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 900.0},
                {"name": "Height", "kind": "length", "value": 2200.0},
                {"name": "Frame Width", "kind": "length", "value": 65.0},
                {"name": "Frame Depth", "kind": "length", "value": 82.0},
                {"name": "U_Value", "kind": "number", "value": 1.1},
            ],
            "types": {
                "90 x 220 (Balkonska PVC)": {"Width": 900.0, "Height": 2200.0, "U_Value": 1.1},
                "100 x 220 (Balkonska PVC)": {"Width": 1000.0, "Height": 2200.0, "U_Value": 1.1},
            },
            "forms": (
                door_frame_forms("RS PVC Profil Beli", full_wall_depth=False, depth_expr="Frame Depth")
                + [
                    # Bottom frame threshold
                    box_form("-Width / 2", "-Frame Depth / 2", "Width / 2", "Frame Depth / 2", 0.0, 50.0, "RS PVC Profil Beli"),
                    # Sash left/right stiles
                    box_form("-Width / 2 + Frame Width", "-26", "-Width / 2 + Frame Width + 75", "26", 50.0, "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form("Width / 2 - Frame Width - 75", "-26", "Width / 2 - Frame Width", "26", 50.0, "Height - Frame Width", "RS PVC Profil Beli"),
                    # Sash top rail & taller bottom kick rail
                    box_form("-Width / 2 + Frame Width + 75", "-26", "Width / 2 - Frame Width - 75", "26", "Height - Frame Width - 75", "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form("-Width / 2 + Frame Width + 75", "-26", "Width / 2 - Frame Width - 75", "26", 50.0, 210.0, "RS PVC Profil Beli"),
                    # Transparent glass pane
                    box_form("-Width / 2 + Frame Width + 75", "-8", "Width / 2 - Frame Width - 75", "8", 210.0, "Height - Frame Width - 75", "Glass"),
                    # Interior balcony handle
                    box_form("Width / 2 - Frame Width - 52", "-68", "Width / 2 - Frame Width - 22", "-26", 1040.0, 1085.0, "Metal"),
                    box_form("Width / 2 - Frame Width - 135", "-68", "Width / 2 - Frame Width - 22", "-52", 1045.0, 1070.0, "Metal"),
                ]
            ),
            "symbols": [
                {"line": [["-Width / 2 + Frame Width", 41.0], ["-Width / 2 + Frame Width", "41 + Width - 2 * Frame Width"]]},
                {"arc": {"centre": ["-Width / 2 + Frame Width", 41.0], "radius": "Width - 2 * Frame Width", "from": 0.0, "to": 90.0}},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 4. Single-Sash PVC Window (frame + sash + glass + alu/PVC sills)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Prozor_Jednokrilni_PVC",
            "category": "window",
            "operation": "swing",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 1200.0},
                {"name": "Height", "kind": "length", "value": 1400.0},
                {"name": "Sill Height", "kind": "length", "value": 900.0},
                {"name": "Frame Width", "kind": "length", "value": 65.0},
                {"name": "Frame Depth", "kind": "length", "value": 82.0},
                {"name": "U_Value", "kind": "number", "value": 1.1},
                {"name": "Glazing_Type", "kind": "text", "value": "Triple Low-E Argon"},
            ],
            "types": {
                "60 x 60 (Ostava)": {"Width": 600.0, "Height": 600.0, "Sill Height": 1500.0, "U_Value": 1.2},
                "60 x 90 (Kupatilo)": {"Width": 600.0, "Height": 900.0, "Sill Height": 1300.0, "U_Value": 1.2},
                "80 x 120 (Soba)": {"Width": 800.0, "Height": 1200.0, "Sill Height": 900.0, "U_Value": 1.1},
                "100 x 120 (Soba)": {"Width": 1000.0, "Height": 1200.0, "Sill Height": 900.0, "U_Value": 1.1},
                "120 x 140 (Standard)": {"Width": 1200.0, "Height": 1400.0, "Sill Height": 900.0, "U_Value": 1.1},
            },
            "forms": (
                window_outer_frame("RS PVC Profil Beli")
                + window_sills()
                + [
                    # Inner sash frame (45 mm profiles)
                    box_form("-Width / 2 + Frame Width", "-24", "-Width / 2 + Frame Width + 45", "24", "Frame Width", "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form("Width / 2 - Frame Width - 45", "-24", "Width / 2 - Frame Width", "24", "Frame Width", "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form("-Width / 2 + Frame Width + 45", "-24", "Width / 2 - Frame Width - 45", "24", "Height - Frame Width - 45", "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form("-Width / 2 + Frame Width + 45", "-24", "Width / 2 - Frame Width - 45", "24", "Frame Width", "Frame Width + 45", "RS PVC Profil Beli"),
                    # Triple-glazed pane
                    box_form("-Width / 2 + Frame Width + 45", "-8", "Width / 2 - Frame Width - 45", "8", "Frame Width + 45", "Height - Frame Width - 45", "Glass"),
                    # Interior window handle
                    box_form("Width / 2 - Frame Width - 32", "-56", "Width / 2 - Frame Width - 12", "-24", "Height / 2 - 60", "Height / 2 + 20", "Metal"),
                ]
            ),
            "symbols": [
                {"line": [["-Width / 2", -41.0], ["Width / 2", -41.0]]},
                {"line": [["-Width / 2", 0.0], ["Width / 2", 0.0]]},
                {"line": [["-Width / 2", 41.0], ["Width / 2", 41.0]]},
                {"line": [["-Width / 2", -41.0], ["-Width / 2", 41.0]]},
                {"line": [["Width / 2", -41.0], ["Width / 2", 41.0]]},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 5. Double-Sash PVC Window (outer frame + central mullion + 2 glass panes + sills)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Prozor_Dvokrilni_PVC",
            "category": "window",
            "operation": "double-swing",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 1600.0},
                {"name": "Height", "kind": "length", "value": 1400.0},
                {"name": "Sill Height", "kind": "length", "value": 900.0},
                {"name": "Frame Width", "kind": "length", "value": 65.0},
                {"name": "Frame Depth", "kind": "length", "value": 82.0},
                {"name": "U_Value", "kind": "number", "value": 1.1},
                {"name": "Glazing_Type", "kind": "text", "value": "Triple Low-E Argon"},
            ],
            "types": {
                "140 x 140 (Dvokrilni)": {"Width": 1400.0, "Height": 1400.0, "Sill Height": 900.0, "U_Value": 1.1},
                "160 x 140 (Dvokrilni)": {"Width": 1600.0, "Height": 1400.0, "Sill Height": 900.0, "U_Value": 1.1},
                "180 x 140 (Dvokrilni)": {"Width": 1800.0, "Height": 1400.0, "Sill Height": 900.0, "U_Value": 1.1},
                "200 x 140 (Dvokrilni)": {"Width": 2000.0, "Height": 1400.0, "Sill Height": 900.0, "U_Value": 1.1},
            },
            "forms": (
                window_outer_frame("RS PVC Profil Beli")
                + window_sills()
                + [
                    # Central vertical mullion (70 mm wide)
                    box_form(-35.0, "-min(Frame Depth, Wall Thickness) / 2", 35.0, "min(Frame Depth, Wall Thickness) / 2", "Frame Width", "Height - Frame Width", "RS PVC Profil Beli"),
                    # Left glass pane
                    box_form("-Width / 2 + Frame Width + 25", "-8", -55.0, "8", "Frame Width + 25", "Height - Frame Width - 25", "Glass"),
                    # Right glass pane
                    box_form(55.0, "-8", "Width / 2 - Frame Width - 25", "8", "Frame Width + 25", "Height - Frame Width - 25", "Glass"),
                    # Left & right sash divider accents (25 mm inner glazing bead frame)
                    box_form("-Width / 2 + Frame Width", "-22", -35.0, "22", "Frame Width", "Frame Width + 25", "RS PVC Profil Beli"),
                    box_form("-Width / 2 + Frame Width", "-22", -35.0, "22", "Height - Frame Width - 25", "Height - Frame Width", "RS PVC Profil Beli"),
                    box_form(35.0, "-22", "Width / 2 - Frame Width", "22", "Frame Width", "Frame Width + 25", "RS PVC Profil Beli"),
                    box_form(35.0, "-22", "Width / 2 - Frame Width", "22", "Height - Frame Width - 25", "Height - Frame Width", "RS PVC Profil Beli"),
                    # Interior handles
                    box_form(-30.0, "-56", -12.0, "-24", "Height / 2 - 55", "Height / 2 + 20", "Metal"),
                    box_form(12.0, "-56", 30.0, "-24", "Height / 2 - 55", "Height / 2 + 20", "Metal"),
                ]
            ),
            "symbols": [
                {"line": [["-Width / 2", -41.0], ["Width / 2", -41.0]]},
                {"line": [["-Width / 2", 0.0], ["Width / 2", 0.0]]},
                {"line": [["-Width / 2", 41.0], ["Width / 2", 41.0]]},
                {"line": [["-Width / 2", -41.0], ["-Width / 2", 41.0]]},
                {"line": [[0.0, -41.0], [0.0, 41.0]]},
                {"line": [["Width / 2", -41.0], ["Width / 2", 41.0]]},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 6. Fixed Panoramic / Storefront Window (Anthracite Alu)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "openings",
        "cmd": {
            "name": "RS_Prozor_Fiksni_Izlog",
            "category": "window",
            "operation": "fixed",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 2400.0},
                {"name": "Height", "kind": "length", "value": 2200.0},
                {"name": "Sill Height", "kind": "length", "value": 0.0},
                {"name": "Frame Width", "kind": "length", "value": 60.0},
                {"name": "Frame Depth", "kind": "length", "value": 90.0},
                {"name": "U_Value", "kind": "number", "value": 1.0},
            ],
            "types": {
                "180 x 220 (Izlog ALU)": {"Width": 1800.0, "Height": 2200.0, "Sill Height": 0.0, "U_Value": 1.0},
                "240 x 220 (Panoramic ALU)": {"Width": 2400.0, "Height": 2200.0, "Sill Height": 0.0, "U_Value": 1.0},
                "300 x 240 (Veliki izlog ALU)": {"Width": 3000.0, "Height": 2400.0, "Sill Height": 0.0, "U_Value": 1.0},
            },
            "forms": (
                window_outer_frame("RS Alu Profil Antracit RAL 7016")
                + [
                    box_form("-Width / 2 + Frame Width", "-10", "Width / 2 - Frame Width", "10", "Frame Width", "Height - Frame Width", "Glass"),
                ]
            ),
            "symbols": [
                {"line": [["-Width / 2", -45.0], ["Width / 2", -45.0]]},
                {"line": [["-Width / 2", 0.0], ["Width / 2", 0.0]]},
                {"line": [["-Width / 2", 45.0], ["Width / 2", 45.0]]},
                {"line": [["-Width / 2", -45.0], ["-Width / 2", 45.0]]},
                {"line": [["Width / 2", -45.0], ["Width / 2", 45.0]]},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 7. Schuko 230 V Outlet (clean white faceplate + recessed round bezel)
    # ------------------------------------------------------------------
    s_out = syms["RS_Uticnica_Schuko_230V"]
    specs.append({
        "subdir": "electrical",
        "cmd": {
            "name": "RS_Uticnica_Schuko_230V",
            "category": "outlet",
            "parameters": [
                {"name": "Mounting Height", "kind": "length", "value": 300.0},
                {"name": "Load", "kind": "number", "value": 200.0},
                {"name": "IP_Rating", "kind": "text", "value": "IP20"},
                {"name": "Circuit", "kind": "text", "instance": True, "value": "-"},
                {"name": "Show Circuit", "kind": "yesno", "instance": True, "value": False},
                {"name": "Label Position", "kind": "integer", "instance": True, "value": 0},
                {"name": "Symbol Offset X", "kind": "length", "instance": True, "value": 0.0},
                {"name": "Symbol Offset Y", "kind": "length", "instance": True, "value": 0.0},
            ],
            "types": {
                "Niska 300 (Schuko)": {"Mounting Height": 300.0, "Load": 200.0, "IP_Rating": "IP20"},
                "Kuhinja 1100 (Schuko)": {"Mounting Height": 1100.0, "Load": 2000.0, "IP_Rating": "IP20"},
                "Kupatilo 1150 (IP44)": {"Mounting Height": 1150.0, "Load": 1500.0, "IP_Rating": "IP44"},
                "Visoka 2100 (Klima/Bojler)": {"Mounting Height": 2100.0, "Load": 2500.0, "IP_Rating": "IP20"},
            },
            "forms": [
                box_form(-43.0, -12.0, 43.0, 0.0, "Mounting Height + (-43)", "Mounting Height + 43", "RS PVC Profil Beli"),
                box_form(-22.0, -16.0, 22.0, -12.0, "Mounting Height + (-22)", "Mounting Height + 22", "RS Alu Profil Antracit RAL 7016"),
            ],
            "connectors": [s_out["connector"]],
            "symbols": s_out["plan_symbols"],
        },
    })

    # ------------------------------------------------------------------
    # 8. Light Switch (clean white faceplate + rocker)
    # ------------------------------------------------------------------
    s_sw = syms["RS_Prekidac_Jednopolni"]
    specs.append({
        "subdir": "electrical",
        "cmd": {
            "name": "RS_Prekidac_Jednopolni",
            "category": "switch",
            "parameters": [
                {"name": "Mounting Height", "kind": "length", "value": 1050.0},
                {"name": "Switch_Type", "kind": "text", "value": "Jednopolni"},
                {"name": "Circuit", "kind": "text", "instance": True, "value": "-"},
                {"name": "Show Circuit", "kind": "yesno", "instance": True, "value": False},
                {"name": "Circuit 2", "kind": "text", "instance": True, "value": "-"},
                {"name": "Show Circuit 2", "kind": "yesno", "instance": True, "value": False},
                {"name": "Label Position", "kind": "integer", "instance": True, "value": 0},
                {"name": "Symbol Offset X", "kind": "length", "instance": True, "value": 0.0},
                {"name": "Symbol Offset Y", "kind": "length", "instance": True, "value": 0.0},
            ],
            "types": {
                "Jednopolni 1050": {"Mounting Height": 1050.0, "Switch_Type": "Jednopolni"},
                "Serijski 1050": {"Mounting Height": 1050.0, "Switch_Type": "Serijski"},
                "Naizmenicni 1050": {"Mounting Height": 1050.0, "Switch_Type": "Naizmenicni"},
                "Unakrsni 1050": {"Mounting Height": 1050.0, "Switch_Type": "Unakrsni"},
            },
            "forms": [
                box_form(-43.0, -12.0, 43.0, 0.0, "Mounting Height + (-43)", "Mounting Height + 43", "RS PVC Profil Beli"),
                box_form(-25.0, -20.0, 25.0, -12.0, "Mounting Height + (-25)", "Mounting Height + 25", "RS Vrata MDF Belo"),
            ],
            "connectors": [s_sw["connector"]],
            "symbols": s_sw["plan_symbols"],
        },
    })

    # ------------------------------------------------------------------
    # 9. Ceiling Luminaire 230 V (bezel ring + diffuser)
    # ------------------------------------------------------------------
    s_lt = syms["RS_Svetiljka_Plafonska"]
    specs.append({
        "subdir": "electrical",
        "cmd": {
            "name": "RS_Svetiljka_Plafonska",
            "category": "lighting",
            "parameters": [
                {"name": "Diameter", "kind": "length", "value": 300.0},
                {"name": "Mounting Height", "kind": "length", "value": 2600.0},
                {"name": "Load", "kind": "number", "value": 24.0},
                {"name": "Circuit", "kind": "text", "instance": True, "value": "-"},
                {"name": "Show Circuit", "kind": "yesno", "instance": True, "value": False},
                {"name": "Label Position", "kind": "integer", "instance": True, "value": 0},
                {"name": "Symbol Offset X", "kind": "length", "instance": True, "value": 0.0},
                {"name": "Symbol Offset Y", "kind": "length", "instance": True, "value": 0.0},
            ],
            "types": {
                "LED 300mm (18 VA)": {"Diameter": 300.0, "Load": 18.0, "Mounting Height": 2600.0},
                "LED 400mm (24 VA)": {"Diameter": 400.0, "Load": 24.0, "Mounting Height": 2600.0},
                "LED 600mm (40 VA)": {"Diameter": 600.0, "Load": 40.0, "Mounting Height": 2600.0},
            },
            "forms": [
                {
                    "host": {"plane": REF_LEVEL_PLANE},
                    "circle": {"centre": [0.0, 0.0], "radius": "Diameter / 2"},
                    "from": "Mounting Height + (-25)",
                    "to": "Mounting Height",
                    "material": "RS Alu Profil Antracit RAL 7016",
                },
                {
                    "host": {"plane": REF_LEVEL_PLANE},
                    "circle": {"centre": [0.0, 0.0], "radius": "Diameter / 2 - 18"},
                    "from": "Mounting Height + (-55)",
                    "to": "Mounting Height + (-25)",
                    "material": "RS PVC Profil Beli",
                },
            ],
            "connectors": [s_lt["connector"]],
            "symbols": s_lt["plan_symbols"],
        },
    })

    # ------------------------------------------------------------------
    # 10. Distribution Board (Razvodna tabla - RT)
    # ------------------------------------------------------------------
    s_rt = syms["RS_Razvodna_Tabla_RT"]
    specs.append({
        "subdir": "electrical",
        "cmd": {
            "name": "RS_Razvodna_Tabla_RT",
            "category": "equipment",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 360.0},
                {"name": "Height", "kind": "length", "value": 480.0},
                {"name": "Depth", "kind": "length", "value": 120.0},
                {"name": "Mounting Height", "kind": "length", "value": 1600.0},
                {"name": "Modules", "kind": "integer", "value": 24},
            ],
            "types": {
                "RT-12 modula": {"Width": 280.0, "Height": 360.0, "Depth": 110.0, "Modules": 12},
                "RT-24 modula": {"Width": 360.0, "Height": 480.0, "Depth": 120.0, "Modules": 24},
                "RT-36 modula": {"Width": 380.0, "Height": 640.0, "Depth": 130.0, "Modules": 36},
            },
            "forms": [
                box_form("-Width / 2", "-Depth", "Width / 2", 0.0, "Mounting Height + (-Height / 2)", "Mounting Height + Height / 2", "RS PVC Profil Beli"),
                box_form("-Width / 2 + 24", "-Depth - 8", "Width / 2 - 24", "-Depth", "Mounting Height + (-Height / 2 + 24)", "Mounting Height + Height / 2 - 24", "RS Okapnica Aluminijum"),
            ],
            "symbols": s_rt["plan_symbols"],
        },
    })

    # ------------------------------------------------------------------
    # 11. Panel Radiator (Type 22 — front/back panels + top grille + brackets)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "heating_fixtures",
        "cmd": {
            "name": "RS_Radijator_Panelni",
            "category": "generic",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 1000.0},
                {"name": "Height", "kind": "length", "value": 600.0},
                {"name": "Depth", "kind": "length", "value": 102.0},
                {"name": "Mounting Height", "kind": "length", "value": 120.0},
                {"name": "Power_W", "kind": "number", "value": 1650.0},
            ],
            "types": {
                "Tip 22 — 600 x 600 (1000 W)": {"Width": 600.0, "Height": 600.0, "Depth": 102.0, "Power_W": 1000.0},
                "Tip 22 — 1000 x 600 (1650 W)": {"Width": 1000.0, "Height": 600.0, "Depth": 102.0, "Power_W": 1650.0},
                "Tip 22 — 1200 x 600 (2000 W)": {"Width": 1200.0, "Height": 600.0, "Depth": 102.0, "Power_W": 2000.0},
                "Tip 22 — 1600 x 600 (2650 W)": {"Width": 1600.0, "Height": 600.0, "Depth": 102.0, "Power_W": 2650.0},
            },
            "forms": [
                # Front & rear radiator panels (white enamel)
                box_form("-Width / 2", "-Depth - 30", "Width / 2", "-Depth - 8", "Mounting Height", "Mounting Height + Height", "RS PVC Profil Beli"),
                box_form("-Width / 2", -52.0, "Width / 2", -30.0, "Mounting Height", "Mounting Height + Height", "RS PVC Profil Beli"),
                # Top grille / convector core
                box_form("-Width / 2 + 8", "-Depth - 8", "Width / 2 - 8", -52.0, "Mounting Height + 15", "Mounting Height + Height - 6", "RS Okapnica Aluminijum"),
                # Side cheeks
                box_form("-Width / 2", "-Depth - 8", "-Width / 2 + 8", -52.0, "Mounting Height", "Mounting Height + Height", "RS PVC Profil Beli"),
                box_form("Width / 2 - 8", "-Depth - 8", "Width / 2", -52.0, "Mounting Height", "Mounting Height + Height", "RS PVC Profil Beli"),
            ],
            "connectors": [
                {"kind": "pipe", "domain": "hot", "flow": "in", "at": ["Width / 2", "-Depth / 2 - 30", "Mounting Height + Height - 50"], "direction": [1.0, 0.0, 0.0], "size": 15.0},
                {"kind": "pipe", "domain": "cold", "flow": "out", "at": ["Width / 2", "-Depth / 2 - 30", "Mounting Height + 50"], "direction": [1.0, 0.0, 0.0], "size": 15.0},
            ],
            "symbols": [
                {"line": [["-Width / 2", -132.0], ["Width / 2", -132.0], ["Width / 2", -30.0], ["-Width / 2", -30.0], ["-Width / 2", -132.0]]},
                {"line": [["-Width / 2", -81.0], ["Width / 2", -81.0]]},
            ],
        },
    })

    # ------------------------------------------------------------------
    # 12. Wall-Mounted Boiler / Heat Pump Indoor Unit (white casing + control bezel)
    # ------------------------------------------------------------------
    specs.append({
        "subdir": "heating_fixtures",
        "cmd": {
            "name": "RS_Kotao_Zidni",
            "category": "equipment",
            "parameters": [
                {"name": "Width", "kind": "length", "value": 440.0},
                {"name": "Height", "kind": "length", "value": 740.0},
                {"name": "Depth", "kind": "length", "value": 340.0},
                {"name": "Mounting Height", "kind": "length", "value": 1200.0},
                {"name": "Power_kW", "kind": "number", "value": 24.0},
            ],
            "types": {
                "Zidni 12 kW": {"Power_kW": 12.0, "Width": 400.0, "Height": 700.0, "Depth": 320.0},
                "Zidni 18 kW": {"Power_kW": 18.0, "Width": 440.0, "Height": 740.0, "Depth": 340.0},
                "Zidni 24 kW": {"Power_kW": 24.0, "Width": 440.0, "Height": 740.0, "Depth": 340.0},
            },
            "forms": [
                box_form("-Width / 2", "-Depth", "Width / 2", 0.0, "Mounting Height", "Mounting Height + Height", "RS PVC Profil Beli"),
                # Dark control display bezel
                box_form(-105.0, "-Depth - 6", 105.0, "-Depth", "Mounting Height + 110", "Mounting Height + 235", "RS Alu Profil Antracit RAL 7016"),
            ],
            "connectors": [
                {"kind": "pipe", "domain": "hot", "flow": "out", "at": [-100.0, -170.0, "Mounting Height"], "direction": [0.0, 0.0, -1.0], "size": 22.0},
                {"kind": "pipe", "domain": "cold", "flow": "in", "at": [100.0, -170.0, "Mounting Height"], "direction": [0.0, 0.0, -1.0], "size": 22.0},
                {"kind": "pipe", "domain": "waste", "flow": "out", "at": [0.0, -170.0, "Mounting Height"], "direction": [0.0, 0.0, -1.0], "size": 20.0},
            ],
            "symbols": [
                {"line": [["-Width / 2", "-Depth"], ["Width / 2", "-Depth"], ["Width / 2", 0.0], ["-Width / 2", 0.0], ["-Width / 2", "-Depth"]]},
                {"arc": {"centre": [0.0, "-Depth / 2"], "radius": 80.0, "from": 0.0, "to": 360.0}},
                {"text": {"at": [0.0, "-Depth - 110"], "height": 85.0, "value": "K", "align": "center"}},
            ],
        },
    })

    return specs


def main() -> int:
    cli = find_cli()
    mats_data = json.loads(MATERIALS_JSON.read_text(encoding="utf-8"))
    symbols_data = json.loads(SYMBOLS_JSON.read_text(encoding="utf-8"))
    specs = build_family_specs(symbols_data)

    # Create smooth joinery materials in the build session so saved .bimf references them cleanly
    script_lines: List[str] = []
    joinery_ids = {"pvc_frame_white", "alu_frame_anthracite", "door_mdf_white", "door_oak_smooth", "door_security_dark", "sill_aluminum"}
    for m in mats_data["materials"]:
        if m["id"] in joinery_ids:
            script_lines.append("material " + json.dumps({
                "name": m["name"],
                "color": m["color"],
                "transparency": int(m.get("transparency", 0)),
                "cut": m.get("cut", "solid"),
                "surface": m.get("surface", "none"),
            }, ensure_ascii=False))

    saved_paths: List[Path] = []
    for spec in specs:
        target_dir = OUT_DIR / spec["subdir"]
        target_dir.mkdir(parents=True, exist_ok=True)
        name = spec["cmd"]["name"]
        out_path = target_dir / f"{name}.bimf"
        saved_paths.append(out_path)
        script_lines.append("family " + json.dumps(spec["cmd"], ensure_ascii=False))
        script_lines.append("family " + json.dumps({"name": name, "save": out_path.as_posix()}, ensure_ascii=False))

    with tempfile.NamedTemporaryFile("w", suffix=".bcscript", encoding="utf-8", delete=False) as tf:
        tf.write("\n".join(script_lines) + "\n")
        script_path = Path(tf.name)

    try:
        proc = subprocess.run(
            [str(cli), "run", "--script", str(script_path)],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
    finally:
        script_path.unlink(missing_ok=True)

    if proc.returncode != 0:
        print("FAILED building families:", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode

    # Remove old superseded single-window file if present
    old_win = OUT_DIR / "openings" / "RS_Prozor_PVC_Alu.bimf"
    if old_win.is_file():
        old_win.unlink()

    print(f"Built {len(saved_paths)} detailed Serbian .bimf families via {cli}:")
    for p in saved_paths:
        print(f"  - {p.relative_to(ROOT)} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
