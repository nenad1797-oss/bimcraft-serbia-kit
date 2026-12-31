"""Extract outermost sloped roof planes and frames from imported BIMCraft roof meshes."""

import math
from collections import defaultdict

from mathutils import Vector


def _point_in_poly_2d(pt, poly):
    x, y = pt[0], pt[1]
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][0], poly[i][1]
        x2, y2 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1 + 1e-18)
            if x < xi:
                inside = not inside
    return inside


def _simplify_collinear(pts, eps=1e-4):
    if len(pts) < 4:
        return pts
    out = []
    n = len(pts)
    for i in range(n):
        a = Vector(pts[(i - 1) % n])
        b = Vector(pts[i])
        c = Vector(pts[(i + 1) % n])
        ab = b - a
        bc = c - b
        if ab.length < eps or bc.length < eps:
            continue
        if ab.normalized().cross(bc.normalized()).length < 1e-3:
            continue
        out.append(tuple(b))
    return out if len(out) >= 3 else pts


def _trace_boundary_loops(bm_faces):
    """Trace outer boundary loop(s) from edges used by exactly 1 face in the island."""
    edge_counts = defaultdict(int)
    edge_dir = {}
    for f in bm_faces:
        verts = f["verts"]
        n = len(verts)
        for i in range(n):
            a, b = verts[i], verts[(i + 1) % n]
            key = (min(a, b), max(a, b))
            edge_counts[key] += 1
            edge_dir[key] = (a, b)

    adj = defaultdict(list)
    for key, cnt in edge_counts.items():
        if cnt == 1:
            a, b = edge_dir[key]
            adj[a].append(b)

    visited = set()
    loops = []
    for start in list(adj.keys()):
        if start in visited:
            continue
        loop = [start]
        visited.add(start)
        cur = start
        for _ in range(len(adj) + 4):
            nxts = adj.get(cur, [])
            if not nxts:
                break
            nxt = next((x for x in nxts if x == start and len(loop) >= 3), None)
            if nxt is not None:
                break
            nxt = next((x for x in nxts if x not in visited), None)
            if nxt is None:
                break
            loop.append(nxt)
            visited.add(nxt)
            cur = nxt
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def slope_frame(poly, expected_normal=None):
    """Right-handed frame (origin, u along lowest eave, v downslope, n outward up)."""
    n_pts = len(poly)
    if n_pts < 3:
        return None
    best_sum = None
    bi = 0
    for i in range(n_pts):
        a, b = poly[i], poly[(i + 1) % n_pts]
        s = float(a[2]) + float(b[2])
        if best_sum is None or s < best_sum:
            best_sum, bi = s, i

    a = Vector(poly[bi])
    b = Vector(poly[(bi + 1) % n_pts])
    c = Vector(poly[(bi + 2) % n_pts])
    if (b - a).length < 1e-6:
        return None
    u = (b - a).normalized()

    # Compute true plane normal from polygon
    if expected_normal is not None:
        n = Vector(expected_normal).normalized()
    else:
        n = Vector((0.0, 0.0, 0.0))
        for i in range(n_pts):
            p0 = Vector(poly[i])
            p1 = Vector(poly[(i + 1) % n_pts])
            n.x += (p0.y - p1.y) * (p0.z + p1.z)
            n.y += (p0.z - p1.z) * (p0.x + p1.x)
            n.z += (p0.x - p1.x) * (p0.y + p1.y)
        if n.length < 1e-9:
            return None
        n.normalize()
    if n.z < 0.0:
        n = -n

    # Ensure v points downslope (negative Z) and cross(u, v) = n
    v = n.cross(u)
    if v.length < 1e-9:
        return None
    v.normalize()
    if v.z > 0.0:
        u = -u
        v = -v

    return {
        "origin": (float(a.x), float(a.y), float(a.z)),
        "u": (float(u.x), float(u.y), float(u.z)),
        "v": (float(v.x), float(v.y), float(v.z)),
        "n": (float(n.x), float(n.y), float(n.z)),
    }


def project_poly(poly, frame):
    """Project 3D slope vertices onto the slope frame's (u, v) plane."""
    o = Vector(frame["origin"])
    u = Vector(frame["u"])
    v = Vector(frame["v"])
    return [(float((Vector(p) - o).dot(u)), float((Vector(p) - o).dot(v))) for p in poly]


def span_at(poly2, v_val):
    """Return (u_min, u_max) where horizontal line v = v_val crosses poly2, or None."""
    xs = []
    n = len(poly2)
    for i in range(n):
        u1, v1 = poly2[i]
        u2, v2 = poly2[(i + 1) % n]
        if (v1 <= v_val <= v2) or (v2 <= v_val <= v1):
            if abs(v2 - v1) < 1e-9:
                xs.extend((u1, u2))
            else:
                t = (v_val - v1) / (v2 - v1)
                if 0.0 <= t <= 1.0:
                    xs.append(u1 + t * (u2 - u1))
    if len(xs) < 2:
        return None
    return (min(xs), max(xs))


def _quantize_vert(v):
    return (round(float(v.x), 3), round(float(v.y), 3), round(float(v.z), 3))


def extract_roof_slopes(roof_objs, preferred_top_hexes=None):
    """Cluster coplanar upward-sloped faces on BIMCraft roof meshes and keep only outermost top skins."""
    pref = {str(h).lower() for h in (preferred_top_hexes or ())}
    slopes = []

    for obj in roof_objs:
        if obj is None or obj.type != "MESH" or obj.data is None:
            continue
        me = obj.data
        mw = obj.matrix_world
        nmat = mw.to_3x3().inverted_safe().transposed()
        mat_names = [m.name.lower() if m else "" for m in me.materials]

        # Collect upward-sloped polygons with quantized world vertices
        faces = []
        for poly in me.polygons:
            wn = (nmat @ poly.normal).normalized()
            if wn.z <= 0.12 or wn.z >= 0.995:
                continue
            wverts = [_quantize_vert(mw @ me.vertices[vi].co) for vi in poly.vertices]
            wc = Vector(mw @ poly.center)
            d = float(wn.dot(wc))
            mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
            faces.append({
                "index": poly.index,
                "normal": wn,
                "d": d,
                "verts": wverts,
                "center": wc,
                "area": float(poly.area),
                "mat_name": mname,
            })

        if not faces:
            continue

        # Cluster connected coplanar faces (shared vertex, dot(n1, n2) > 0.998, |d1 - d2| < 0.015)
        vert_to_faces = defaultdict(list)
        for idx, f in enumerate(faces):
            for v in f["verts"]:
                vert_to_faces[v].append(idx)

        visited = set()
        islands = []
        for i in range(len(faces)):
            if i in visited:
                continue
            stack = [i]
            visited.add(i)
            cluster = []
            while stack:
                cur = stack.pop()
                cf = faces[cur]
                cluster.append(cf)
                for v in cf["verts"]:
                    for nb in vert_to_faces[v]:
                        if nb in visited:
                            continue
                        nf = faces[nb]
                        if cf["normal"].dot(nf["normal"]) > 0.998 and abs(cf["d"] - nf["d"]) < 0.015:
                            visited.add(nb)
                            stack.append(nb)

            avg_n = Vector((0.0, 0.0, 0.0))
            area = 0.0
            cx = cy = cz = 0.0
            mat_set = set()
            for f in cluster:
                w = max(f["area"], 1e-6)
                avg_n += f["normal"] * w
                area += f["area"]
                cx += f["center"].x * w
                cy += f["center"].y * w
                cz += f["center"].z * w
                if f["mat_name"]:
                    mat_set.add(f["mat_name"])
            if avg_n.length < 1e-9 or area < 1.5:
                continue
            avg_n.normalize()
            centroid = Vector((cx / area, cy / area, cz / area))
            avg_d = float(avg_n.dot(centroid))

            loops = _trace_boundary_loops(cluster)
            if not loops:
                continue
            # Choose largest loop by XY bounding box area
            best_loop = max(
                loops,
                key=lambda lp: (max(p[0] for p in lp) - min(p[0] for p in lp))
                * (max(p[1] for p in lp) - min(p[1] for p in lp)),
            )
            best_loop = _simplify_collinear(best_loop)
            if len(best_loop) < 3:
                continue
            # Filter out narrow structural strips (e.g. hip/ridge rafter tops baked into BIMCraft roof mesh)
            tmp_frame = slope_frame(best_loop, expected_normal=avg_n)
            if tmp_frame is not None:
                p2 = project_poly(best_loop, tmp_frame)
                u_span = max(p[0] for p in p2) - min(p[0] for p in p2)
                v_span = max(p[1] for p in p2) - min(p[1] for p in p2)
                if min(u_span, v_span) < 0.45:
                    continue
            poly2_xy = [(p[0], p[1]) for p in best_loop]
            islands.append({
                "normal": avg_n,
                "n_key": (round(avg_n.x, 2), round(avg_n.y, 2), round(avg_n.z, 2)),
                "d": avg_d,
                "area": area,
                "centroid": centroid,
                "poly": best_loop,
                "poly_xy": poly2_xy,
                "mats": mat_set,
                "matches_top": bool(pref and (mat_set & pref)),
            })

        # Keep only outermost top-skin islands (discard any island buried beneath a higher co-normal island)
        top_islands = []
        for idx, isl in enumerate(islands):
            buried = False
            c2 = (isl["centroid"].x, isl["centroid"].y)
            for j, other in enumerate(islands):
                if j == idx:
                    continue
                if isl["normal"].dot(other["normal"]) <= 0.995:
                    continue
                if other["d"] > isl["d"] + 0.015:
                    if _point_in_poly_2d(c2, other["poly_xy"]):
                        buried = True
                        break
            if not buried:
                top_islands.append(isl)

        # Deduplicate nearly identical normal groups: if multiple islands share exact n_key & overlapping centroid,
        # keep highest d (breaking ties with preferred top-layer hex).
        filtered = []
        for isl in top_islands:
            frame = slope_frame(isl["poly"], expected_normal=isl["normal"])
            if frame is None:
                continue
            filtered.append({
                "poly": isl["poly"],
                "frame": frame,
                "source_obj": obj.name,
                "area": isl["area"],
                "normal": tuple(isl["normal"]),
                "d": isl["d"],
                "centroid": tuple(isl["centroid"]),
                "matches_top": isl["matches_top"],
            })
        slopes.extend(filtered)

    return slopes


def extract_roof_edges(slopes, match_tol=0.10):
    """Extract convex ridges/hips (for sleme), lowest eaves (for oluci), and outer corners (for downspouts)."""
    ridges = []
    eaves = []

    def _edge_matches(a1, b1, a2, b2):
        same = (a1 - a2).length <= match_tol and (b1 - b2).length <= match_tol
        flip = (a1 - b2).length <= match_tol and (b1 - a2).length <= match_tol
        return same or flip

    # 1. Convex ridges & hips (shared edges between two different slopes)
    n_sl = len(slopes)
    for i in range(n_sl):
        pi = [Vector(p) for p in slopes[i]["poly"]]
        ni = Vector(slopes[i]["normal"]).normalized()
        ci = Vector(slopes[i]["centroid"]) if "centroid" in slopes[i] else sum(pi, Vector((0, 0, 0))) / len(pi)
        for ei in range(len(pi)):
            a1, b1 = pi[ei], pi[(ei + 1) % len(pi)]
            if (b1 - a1).length < 0.30:
                continue
            for j in range(i + 1, n_sl):
                if slopes[i].get("source_obj") != slopes[j].get("source_obj"):
                    continue
                pj = [Vector(p) for p in slopes[j]["poly"]]
                nj = Vector(slopes[j]["normal"]).normalized()
                cj = Vector(slopes[j]["centroid"]) if "centroid" in slopes[j] else sum(pj, Vector((0, 0, 0))) / len(pj)
                for ej in range(len(pj)):
                    a2, b2 = pj[ej], pj[(ej + 1) % len(pj)]
                    if (b2 - a2).length < 0.30:
                        continue
                    if _edge_matches(a1, b1, a2, b2):
                        n_avg = (ni + nj)
                        if n_avg.length < 1e-6:
                            continue
                        n_avg.normalize()
                        mid = 0.5 * (a1 + b1)
                        # Convex ridge/hip: slope centroids sit BELOW the ridge relative to n_avg
                        if (0.5 * (ci + cj) - mid).dot(n_avg) < -1e-4:
                            is_ridge = abs(a1.z - b1.z) < 0.05
                            # For hips, orient start -> end uphill toward the ridge
                            s_pt, e_pt = (a1, b1) if a1.z <= b1.z else (b1, a1)
                            ridges.append({
                                "start": tuple(s_pt),
                                "end": tuple(e_pt),
                                "normal": tuple(n_avg),
                                "length": float((e_pt - s_pt).length),
                                "kind": "ridge" if is_ridge else "hip",
                            })
                        break

    # Deduplicate overlapping ridge segments
    uniq_ridges = []
    for r in ridges:
        ra, rb = Vector(r["start"]), Vector(r["end"])
        if any(_edge_matches(ra, rb, Vector(u["start"]), Vector(u["end"])) for u in uniq_ridges):
            continue
        uniq_ridges.append(r)

    # 2. Eaves (lowest horizontal edges on each slope)
    for sl in slopes:
        pts = [Vector(p) for p in sl["poly"]]
        n = Vector(sl["normal"]).normalized()
        out_xy = Vector((n.x, n.y, 0.0))
        if out_xy.length < 1e-4:
            continue
        out_xy.normalize()
        min_z = min(p.z for p in pts)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            if (b - a).length < 0.40:
                continue
            if abs(a.z - b.z) < 0.05 and (0.5 * (a.z + b.z) - min_z) < 0.15:
                eaves.append({
                    "start": tuple(a),
                    "end": tuple(b),
                    "outward": (float(out_xy.x), float(out_xy.y), 0.0),
                    "z": float(0.5 * (a.z + b.z)),
                    "length": float((b - a).length),
                })

    # 3. Outer corners where two eaves meet (for downspouts)
    corners = []
    endpoints = []
    for ev in eaves:
        endpoints.append((Vector(ev["start"]), Vector(ev["outward"])))
        endpoints.append((Vector(ev["end"]), Vector(ev["outward"])))

    used = set()
    for i in range(len(endpoints)):
        if i in used:
            continue
        pi, oi = endpoints[i]
        group_pts = [pi]
        group_outs = [oi]
        used.add(i)
        for j in range(i + 1, len(endpoints)):
            if j in used:
                continue
            pj, oj = endpoints[j]
            if (pj - pi).length <= 0.12:
                group_pts.append(pj)
                group_outs.append(oj)
                used.add(j)
        avg_p = sum(group_pts, Vector((0, 0, 0))) / len(group_pts)
        avg_out = sum(group_outs, Vector((0, 0, 0)))
        if avg_out.length < 1e-4:
            avg_out = oi
        else:
            avg_out.normalize()
        if any((avg_p - Vector(c["pos"])).length < 0.30 for c in corners):
            continue
        corners.append({
            "pos": (float(avg_p.x), float(avg_p.y), float(avg_p.z)),
            "outward": (float(avg_out.x), float(avg_out.y), 0.0),
            "inward": (float(-avg_out.x), float(-avg_out.y), 0.0),
        })

    return {
        "ridges": uniq_ridges,
        "eaves": eaves,
        "corners": corners,
    }
