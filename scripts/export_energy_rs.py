"""Export software-agnostic Serbian energy takeoff (.xlsx, .csv, .ifc) for URSA GF 2, KnaufTerm 2 PRO, or EnergyPlus."""
__title__ = "RS Export Energy Takeoff"

import csv
import math
from pathlib import Path

import bimcraft as bc


def _compass(azimuth_deg):
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = int(((azimuth_deg % 360.0) + 22.5) // 45.0) % 8
    return dirs[idx]


def _wall_orientation(wall):
    start = wall.get("start") or [0.0, 0.0]
    end = wall.get("end") or [1.0, 0.0]
    dx = float(end[0]) - float(start[0])
    dy = float(end[1]) - float(start[1])
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return "N"
    # BIMCraft: x east, y north. For a counter-clockwise exterior loop, outward normal is (dy, -dx).
    nx, ny = dy, -dx
    az = math.degrees(math.atan2(nx, ny)) % 360.0
    return _compass(az)


def _r_surf(cat, type_name):
    tn = type_name.lower()
    if cat == "wall":
        if "ukopan" in tn or "ew-06" in tn:
            return 0.13, 0.00
        if "negrejan" in tn or "ew-07" in tn:
            return 0.13, 0.13
        if "vent" in tn or "ew-05" in tn:
            return 0.13, 0.13
        return 0.13, 0.04
    if cat == "roof":
        return 0.10, 0.04
    if cat == "floor":
        if "ravan" in tn or "rf-02" in tn or "flat roof" in tn:
            return 0.10, 0.04
        if "garaz" in tn or "fl-03" in tn or "konzol" in tn or "fl-04" in tn:
            return 0.17, 0.04
        return 0.17, 0.00
    return 0.13, 0.04


def _calc_u(layers, materials, cat, type_name):
    if not layers:
        return None
    rsi, rse = _r_surf(cat, type_name)
    r_tot = rsi + rse
    for lyr in layers:
        t_m = float(lyr.get("thickness") or 0.0) / 1000.0
        if t_m <= 0.0:
            continue
        mat = materials.get(lyr.get("material") or "") or {}
        lam = (mat.get("parameters") or {}).get("Thermal_Lambda")
        if lam is None or float(lam) <= 0.0:
            return None
        r_tot += t_m / float(lam)
    return (1.0 / r_tot) if r_tot > 0.0 else None


def _layer_summary(layers, materials):
    parts = []
    for lyr in layers:
        mname = lyr.get("material") or ""
        t = float(lyr.get("thickness") or 0.0)
        lam = ((materials.get(mname) or {}).get("parameters") or {}).get("Thermal_Lambda")
        lam_s = ("%.3f" % float(lam)) if lam is not None else "?"
        parts.append("%.0fmm %s (λ=%s)" % (t, mname, lam_s))
    return " | ".join(parts)


def _write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def main(
    output_dir: str = "",
    project_name: str = "Serbia_Energy_Takeoff",
    export_xlsx: bool = True,
    export_csv: bool = True,
    export_ifc: bool = True,
):
    """Export grouped assembly areas, layer stacks, orientations, windows, and rooms.

    output_dir: folder where files are written (defaults to Desktop/BIMCraft_Energy_Export)
    project_name: base filename without extension
    export_xlsx: write multi-sheet Excel workbook (requires openpyxl)
    export_csv: write individual CSV tables
    export_ifc: export IFC4 model alongside spreadsheets
    """
    if output_dir.strip():
        out_dir = Path(output_dir.strip())
    else:
        out_dir = Path.home() / "Desktop" / "BIMCraft_Energy_Export"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_name = project_name.strip() or "Serbia_Energy_Takeoff"

    info = bc.inspect() or {}
    materials = info.get("materials") or {}
    all_types = info.get("types") or {}

    walls = bc.query(category="wall") or []
    floors = bc.query(category="floor") or []
    roofs = bc.query(category="roof") or []
    windows = bc.query(category="window") or []
    doors = bc.query(category="door") or []
    rooms = bc.query(category="room") or []

    wall_orient_by_guid = {}
    wall_orient_by_id = {}
    for w in walls:
        ori = _wall_orientation(w)
        if w.get("guid"):
            wall_orient_by_guid[w["guid"]] = ori
        if w.get("id") is not None:
            wall_orient_by_id[w["id"]] = ori

    # Sheet 1: Assemblies & Layers
    asm_headers = ["Category", "Type Name", "Total Thickness (mm)", "Calculated U (W/m2K)", "Layer Stack (Ext->Int / Top->Bot)"]
    asm_rows = []
    for cat in ("wall", "floor", "roof"):
        for tname, tdef in sorted((all_types.get(cat) or {}).items()):
            layers = tdef.get("layers") or []
            u = _calc_u(layers, materials, cat, tname)
            asm_rows.append([
                cat,
                tname,
                round(float(tdef.get("thickness") or sum(float(l.get("thickness") or 0.0) for l in layers)), 1),
                round(u, 3) if u is not None else "",
                _layer_summary(layers, materials),
            ])

    # Sheet 2: Envelope Takeoff grouped by (category, type, orientation)
    env_groups = {}
    for w in walls:
        tname = str(w.get("type") or "")
        ori = _wall_orientation(w)
        gross = float(w.get("area_m2") or 0.0)
        op = float(w.get("openings_area_m2") or 0.0)
        net = max(0.0, gross - op)
        key = ("wall", tname, ori)
        g = env_groups.setdefault(key, [0, 0.0, 0.0, 0.0])
        g[0] += 1
        g[1] += gross
        g[2] += op
        g[3] += net

    for cat, items in (("floor", floors), ("roof", roofs)):
        for el in items:
            tname = str(el.get("type") or "")
            area = float(el.get("area_m2") or el.get("plan_area_m2") or 0.0)
            op = float(el.get("openings_area_m2") or 0.0)
            key = (cat, tname, "HORIZONTAL")
            g = env_groups.setdefault(key, [0, 0.0, 0.0, 0.0])
            g[0] += 1
            g[1] += area
            g[2] += op
            g[3] += max(0.0, area - op)

    env_headers = ["Category", "Type Name", "Orientation", "Count", "Gross Area (m2)", "Openings (m2)", "Net Area (m2)", "Calc U (W/m2K)"]
    env_rows = []
    for (cat, tname, ori), (cnt, gross, op, net) in sorted(env_groups.items()):
        layers = ((all_types.get(cat) or {}).get(tname) or {}).get("layers") or []
        u = _calc_u(layers, materials, cat, tname)
        env_rows.append([cat, tname, ori, cnt, round(gross, 2), round(op, 2), round(net, 2), round(u, 3) if u is not None else ""])

    # Sheet 3: Windows & Doors by orientation
    op_groups = {}
    for cat, items in (("window", windows), ("door", doors)):
        for el in items:
            host = el.get("host")
            ori = wall_orient_by_guid.get(host) or wall_orient_by_id.get(host) or "UNKNOWN"
            tname = str(el.get("type") or "")
            w_m = float(el.get("width") or 0.0) / 1000.0
            h_m = float(el.get("height") or 0.0) / 1000.0
            area = max(0.0, w_m * h_m)
            u_val = (el.get("values") or {}).get("U_Value")
            key = (cat, tname, ori)
            g = op_groups.setdefault(key, [0, 0.0, u_val])
            g[0] += 1
            g[1] += area
    op_headers = ["Category", "Type Name", "Orientation", "Count", "Total Area (m2)", "U_Value (W/m2K)"]
    op_rows = []
    for (cat, tname, ori), (cnt, area, u_val) in sorted(op_groups.items()):
        op_rows.append([cat, tname, ori, cnt, round(area, 2), round(float(u_val), 2) if u_val is not None else ""])

    # Sheet 4: Rooms / Heated Area
    room_headers = ["Number", "Name", "Level", "Area (m2)", "Volume (m3)"]
    room_rows = []
    total_ak = 0.0
    total_ve = 0.0
    for r in rooms:
        a = float(r.get("area_m2") or 0.0)
        v = float(r.get("volume_m3") or 0.0)
        total_ak += a
        total_ve += v
        room_rows.append([str(r.get("number") or ""), str(r.get("name") or ""), str(r.get("level") or ""), round(a, 2), round(v, 2)])

    # Summary sheet
    sum_headers = ["Metric", "Value", "Notes"]
    sum_rows = [
        ["Project Name", safe_name, ""],
        ["Target Software", "URSA GF 2 / KnaufTerm 2 PRO / EnergyPlus", "Software-agnostic takeoff"],
        ["Regulation Reference", "Pravilnik 61/2011 & CREP 102/2025", "Verify before permit filing"],
        ["Net Heated Area A_k (m2)", round(total_ak, 2), "Sum of room areas"],
        ["Heated Volume V_e (m3)", round(total_ve, 2), "Sum of room volumes"],
        ["Exterior/Interior Wall Types", len(all_types.get("wall") or {}), ""],
        ["Windows Count", len(windows), "Grouped by host wall orientation"],
        ["Doors Count", len(doors), ""],
    ]

    written = []

    if export_csv:
        for suffix, hdr, rws in (
            ("summary", sum_headers, sum_rows),
            ("assemblies_layers", asm_headers, asm_rows),
            ("envelope_takeoff", env_headers, env_rows),
            ("windows_doors", op_headers, op_rows),
            ("rooms", room_headers, room_rows),
        ):
            p = out_dir / ("%s_%s.csv" % (safe_name, suffix))
            _write_csv(p, hdr, rws)
            written.append(str(p))

    if export_xlsx:
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill

            wb = openpyxl.Workbook()
            sheets = [
                ("Summary", sum_headers, sum_rows),
                ("Assemblies_Layers", asm_headers, asm_rows),
                ("Envelope_Takeoff", env_headers, env_rows),
                ("Windows_Doors_Orientation", op_headers, op_rows),
                ("Rooms_Heated_Area", room_headers, room_rows),
            ]
            hdr_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
            hdr_font = Font(color="FFFFFF", bold=True)

            for idx, (title, hdr, rws) in enumerate(sheets):
                ws = wb.active if idx == 0 else wb.create_sheet(title=title)
                ws.title = title
                ws.append(hdr)
                for col_i in range(1, len(hdr) + 1):
                    cell = ws.cell(row=1, column=col_i)
                    cell.fill = hdr_fill
                    cell.font = hdr_font
                for r in rws:
                    ws.append(r)
                for col_cells in ws.columns:
                    max_len = max(len(str(c.value or "")) for c in col_cells)
                    ws.column_dimensions[col_cells[0].column_letter].width = min(max(max_len + 3, 12), 70)

            xlsx_path = out_dir / ("%s.xlsx" % safe_name)
            wb.save(str(xlsx_path))
            written.append(str(xlsx_path))
        except ImportError:
            print("NOTE: openpyxl not installed — skipped .xlsx (CSV tables were exported instead).")

    if export_ifc:
        ifc_path = out_dir / ("%s.ifc" % safe_name)
        bc.execute("save", {"path": str(ifc_path)})
        written.append(str(ifc_path))

    for wpath in written:
        print("Exported:", wpath)

    return "Exported %d file(s) to %s" % (len(written), str(out_dir))
