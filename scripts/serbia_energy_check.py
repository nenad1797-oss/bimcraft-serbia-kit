"""Preliminary thermal U-value and Q_H,nd energy check per Serbian Pravilnik 61/2011 & CREP 102/2025."""
__title__ = "RS Energy Pre-Check (Pravilnik)"

from typing import Literal

import bimcraft as bc

# Pravilnik 61/2011 Prilog 4: U_max [W/(m2*K)]
U_MAX_NEW = {
    "exterior_wall": 0.30,
    "wall_against_ground": 0.35,
    "wall_toward_unheated": 0.40,
    "flat_roof": 0.15,
    "pitched_roof": 0.15,
    "floor_over_open": 0.20,
    "floor_over_unheated": 0.25,
    "floor_on_ground": 0.30,
    "window": 1.50,
    "exterior_door": 1.60,
}
U_MAX_EXISTING = {
    "exterior_wall": 0.40,
    "wall_against_ground": 0.45,
    "wall_toward_unheated": 0.55,
    "flat_roof": 0.20,
    "pitched_roof": 0.20,
    "floor_over_open": 0.30,
    "floor_over_unheated": 0.35,
    "floor_on_ground": 0.40,
    "window": 1.50,
    "exterior_door": 1.60,
}

# Surface resistances (Rsi, Rse) [m2*K/W]
R_SURF = {
    "exterior_wall": (0.13, 0.04),
    "exterior_wall_vent": (0.13, 0.13),
    "wall_against_ground": (0.13, 0.00),
    "wall_toward_unheated": (0.13, 0.13),
    "flat_roof": (0.10, 0.04),
    "pitched_roof": (0.10, 0.04),
    "floor_over_open": (0.17, 0.04),
    "floor_over_unheated": (0.17, 0.04),
    "floor_on_ground": (0.17, 0.00),
}

# Approximate HDD20/12 (Belgrade ~2520, Novi Sad ~2750, Nis ~2580, Kragujevac ~2680, Mountain ~3400)
CITY_HDD = {
    "Beograd": 2520.0,
    "Novi Sad": 2750.0,
    "Nis": 2580.0,
    "Kragujevac": 2680.0,
    "Zlatibor / Mountain": 3400.0,
}


def _classify_type(category, type_name):
    tn = type_name.lower()
    if category == "wall":
        if "iw-" in tn or "unutrasnj" in tn or "pregradn" in tn or "knauf w112" in tn or "medjustansk" in tn or "studio" in tn or "pozarno" in tn or "interior" in tn:
            return None
        if "ukopan" in tn or "ew-06" in tn or "ground" in tn or "basement" in tn:
            return "wall_against_ground"
        if "negrejan" in tn or "ew-07" in tn or "unheated" in tn:
            return "wall_toward_unheated"
        if "vent" in tn or "ew-05" in tn:
            return "exterior_wall"
        return "exterior_wall"
    if category == "roof":
        if "kosi" in tn or "rf-01" in tn or "pitched" in tn:
            return "pitched_roof"
        return "flat_roof"
    if category == "floor":
        if "ravan" in tn or "rf-02" in tn or "flat roof" in tn:
            return "flat_roof"
        if "fl-02" in tn or "medjuspratn" in tn or "fd-02" in tn or "temeljn" in tn or "intermediate" in tn:
            return None
        if "konzol" in tn or "fl-04" in tn or "open" in tn:
            return "floor_over_open"
        if "garaz" in tn or "fl-03" in tn or "unheated" in tn:
            return "floor_over_unheated"
        return "floor_on_ground"
    return None


def _compute_u_value(layers, materials_map, elem_class, type_name):
    if not layers:
        return None, "no layers"
    if elem_class == "exterior_wall" and ("vent" in type_name.lower() or "ew-05" in type_name.lower()):
        rsi, rse = R_SURF["exterior_wall_vent"]
    else:
        rsi, rse = R_SURF.get(elem_class, (0.13, 0.04))

    r_total = rsi + rse
    missing = []
    for lyr in layers:
        mat_name = lyr.get("material", "")
        t_m = float(lyr.get("thickness", 0.0)) / 1000.0
        if t_m <= 0.0:
            continue
        mat = materials_map.get(mat_name) or {}
        params = mat.get("parameters") or {}
        lam = params.get("Thermal_Lambda")
        if lam is None or float(lam) <= 0.0:
            missing.append(mat_name or "?")
            continue
        r_total += t_m / float(lam)

    if missing:
        return None, "missing Thermal_Lambda on: " + ", ".join(sorted(set(missing)))
    if r_total <= 0.0:
        return None, "zero resistance"
    return 1.0 / r_total, ""


def _energy_class(q_h_nd, building_type):
    if building_type == "Single-family house":
        bands = [
            (10.0, "A+"), (15.0, "A"), (35.0, "B"), (65.0, "C"),
            (110.0, "D"), (160.0, "E"), (215.0, "F"),
        ]
    else:
        bands = [
            (9.0, "A+"), (15.0, "A"), (30.0, "B"), (60.0, "C"),
            (95.0, "D"), (140.0, "E"), (190.0, "F"),
        ]
    for limit, label in bands:
        if q_h_nd <= limit:
            return label
    return "G"


def main(
    building_type: Literal["Single-family house", "Multi-family building"] = "Single-family house",
    building_status: Literal["New", "Existing"] = "New",
    city: Literal["Beograd", "Novi Sad", "Nis", "Kragujevac", "Zlatibor / Mountain"] = "Beograd",
    default_window_u: float = 1.3,
    heating_days: int = 180,
    ach_infiltration: float = 0.5,
):
    """Sanity-check thermal U-values and estimate Q_H,nd energy class (preliminary helper).

    building_type: single-family house or multi-family residential building
    building_status: New (stricter U_max & Class C min) or Existing
    city: Serbian climate zone reference for approximate heating degree-days
    default_window_u: fallback window U_w [W/(m2*K)] when family lacks U_Value
    heating_days: heating season length (days) for gains estimate
    ach_infiltration: air changes per hour (n) for ventilation heat loss
    """
    info = bc.inspect() or {}
    materials = info.get("materials") or {}
    all_types = info.get("types") or {}
    u_limits = U_MAX_NEW if building_status == "New" else U_MAX_EXISTING

    ht_total = 0.0
    envelope_rows = []
    failing_ids = []
    warnings = []

    type_u_cache = {}
    for cat in ("wall", "floor", "roof"):
        elements = bc.query(category=cat) or []
        cat_types = all_types.get(cat) or {}
        for el in elements:
            tname = str(el.get("type") or "")
            eclass = _classify_type(cat, tname)
            if eclass is None:
                continue

            cache_key = (cat, tname, eclass)
            if cache_key not in type_u_cache:
                tdef = cat_types.get(tname) or {}
                u_val, err = _compute_u_value(tdef.get("layers") or [], materials, eclass, tname)
                type_u_cache[cache_key] = (u_val, err)
            u_val, err = type_u_cache[cache_key]

            gross_area = float(el.get("area_m2") or el.get("plan_area_m2") or 0.0)
            op_area = float(el.get("openings_area_m2") or 0.0)
            net_area = max(0.0, gross_area - op_area) if cat == "wall" else max(0.0, gross_area)
            if net_area <= 0.0:
                continue

            u_lim = u_limits.get(eclass)
            if u_val is None:
                warnings.append("%s '%s': %s" % (cat, tname, err))
                continue

            ht_i = u_val * net_area
            ht_total += ht_i
            passed = True if u_lim is None else (u_val <= u_lim + 1e-6)
            if not passed:
                failing_ids.append(el["id"])

            envelope_rows.append((cat, tname, eclass, net_area, u_val, u_lim, passed))

    # Windows & exterior doors
    for cat, eclass, fallback_u in (("window", "window", float(default_window_u)), ("door", "exterior_door", 1.8)):
        elements = bc.query(category=cat) or []
        u_lim = u_limits[eclass]
        for el in elements:
            if cat == "door":
                tname_l = str(el.get("type") or "").lower()
                if not ("ulaz" in tname_l or "balkon" in tname_l or "exterior" in tname_l):
                    continue
            w_m = float(el.get("width") or 0.0) / 1000.0
            h_m = float(el.get("height") or 0.0) / 1000.0
            area = max(0.0, w_m * h_m)
            if area <= 0.0:
                continue
            vals = el.get("values") or {}
            u_val = float(vals["U_Value"]) if vals.get("U_Value") is not None else fallback_u
            ht_total += u_val * area
            passed = u_val <= u_lim + 1e-6
            if not passed:
                failing_ids.append(el["id"])
            envelope_rows.append((cat, str(el.get("type") or cat), eclass, area, u_val, u_lim, passed))

    # Heated area & volume from rooms (or fallback to ground floor area * 2.7 m)
    rooms = bc.query(category="room") or []
    a_k = sum(float(r.get("area_m2") or 0.0) for r in rooms)
    v_e = sum(float(r.get("volume_m3") or 0.0) for r in rooms)
    if a_k <= 0.0:
        floors = bc.query(category="floor") or []
        a_k = sum(
            float(f.get("plan_area_m2") or f.get("area_m2") or 0.0)
            for f in floors
            if not any(k in str(f.get("type") or "").lower() for k in ("fd-02", "ravan", "rf-02"))
        )
        v_e = a_k * 2.7

    hdd = CITY_HDD.get(city, 2520.0)
    hv = 0.34 * float(ach_infiltration) * v_e
    q_loss_kwh = (ht_total + hv) * hdd * 24.0 / 1000.0
    # Rough internal + solar gains credit (~5 W/m2 internal over heating season, conservative)
    q_gains_kwh = 5.0 * a_k * float(heating_days) * 24.0 / 1000.0
    q_net_kwh = max(0.0, q_loss_kwh - 0.85 * q_gains_kwh)
    q_h_nd = (q_net_kwh / a_k) if a_k > 0.0 else 0.0
    cls = _energy_class(q_h_nd, building_type)

    if failing_ids:
        bc.select(failing_ids)

    print("=== SERBIA ENERGY PRE-CHECK (PRELIMINARY DESIGN HELPER) ===")
    print("Regulation: Pravilnik 61/2011 & CREP 102/2025 | Status: %s | Type: %s | City: %s" % (building_status, building_type, city))
    print("Heated area A_k: %.2f m2 | Heated volume V_e: %.2f m3 | HDD: %.0f K*d" % (a_k, v_e, hdd))
    print("-" * 92)
    print("%-8s | %-30s | %8s | %7s | %7s | %s" % ("Cat", "Type", "Area m2", "U", "U_max", "Status"))
    print("-" * 92)
    seen = {}
    for cat, tname, eclass, area, u_val, u_lim, passed in envelope_rows:
        k = (cat, tname, u_val, u_lim, passed)
        seen[k] = seen.get(k, 0.0) + area
    for (cat, tname, u_val, u_lim, passed), area in sorted(seen.items()):
        print(
            "%-8s | %-30s | %8.2f | %7.3f | %7.2f | %s"
            % (cat, tname[:30], area, u_val, u_lim, "PASS" if passed else "FAIL")
        )
    print("-" * 92)
    print("H_T (transmission): %.1f W/K | H_V (ventilation, n=%.2f): %.1f W/K" % (ht_total, float(ach_infiltration), hv))
    print("Estimated Q_H,nd: %.1f kWh/(m2*a) -> Energy Class: %s" % (q_h_nd, cls))
    print("NOTE: Preliminary sanity check only. Use export_energy_rs.py + URSA GF 2 / KnaufTerm 2 PRO / EnergyPlus for certified CREP passport.")
    for w in sorted(set(warnings)):
        print("WARN:", w)

    if failing_ids:
        return "FAIL: %d element(s) exceed U_max (selected). Est. Q_H,nd = %.1f kWh/(m2*a), Class %s." % (
            len(failing_ids),
            q_h_nd,
            cls,
        )
    if building_status == "New" and cls not in ("A+", "A", "B", "C"):
        return "U-values PASS, but est. Q_H,nd = %.1f kWh/(m2*a) (Class %s < required Class C)." % (q_h_nd, cls)
    return "PASS: Est. Q_H,nd = %.1f kWh/(m2*a) -> Class %s (%d envelope rows checked)." % (q_h_nd, cls, len(seen))
