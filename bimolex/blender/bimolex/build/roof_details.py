"""Procedural roof details: sleme (ridge & hip caps) + oluci (gutters & corner downspouts)."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from ..core.collections import move_object_to_collection
from ..core.log import log
from ..core.mesh import box_project_uvs
from ..io import library as bmx_lib
from ..model.roof_extract import extract_roof_edges

SLEME_MASTER_NAME = "BMX_Sleme_Master"
SLEME_GROUP_NAME = "BMX_Sleme_Instancer"


def _make_clay_fallback():
    mat = bpy.data.materials.get("BMX_Sleme_Clay")
    if mat is None:
        mat = bpy.data.materials.new("BMX_Sleme_Clay")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.48, 0.14, 0.08, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.62
    return mat


def _make_metal_fallback():
    mat = bpy.data.materials.get("BMX_Oluci_Metal")
    if mat is None:
        mat = bpy.data.materials.new("BMX_Oluci_Metal")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.85
            bsdf.inputs["Roughness"].default_value = 0.34
    return mat


def _build_sleme_master_mesh(mat):
    """Build ONE curved, slightly tapered ceramic ridge/hip cap (0.42 m long along +X)."""
    old = bpy.data.objects.get(SLEME_MASTER_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)

    length = 0.42
    half_len = length * 0.5
    w_narrow = 0.105
    w_wide = 0.118
    h_narrow = 0.088
    h_wide = 0.098
    thick = 0.014
    segs = 12

    bm = bmesh.new()
    rings_outer = []
    rings_inner = []
    for x, w, h in ((-half_len, w_wide, h_wide), (half_len, w_narrow, h_narrow)):
        ro = []
        ri = []
        for s in range(segs + 1):
            ang = math.pi * (s / float(segs))
            yo = math.cos(ang) * w
            zo = math.sin(ang) * h
            yi = math.cos(ang) * max(w - thick, 0.01)
            zi = math.sin(ang) * max(h - thick, 0.01)
            ro.append(bm.verts.new((x, yo, zo)))
            ri.append(bm.verts.new((x, yi, zi)))
        rings_outer.append(ro)
        rings_inner.append(ri)

    for s in range(segs):
        bm.faces.new((rings_outer[0][s], rings_outer[1][s], rings_outer[1][s + 1], rings_outer[0][s + 1]))
        bm.faces.new((rings_inner[0][s + 1], rings_inner[1][s + 1], rings_inner[1][s], rings_inner[0][s]))
    # Bottom rims
    bm.faces.new((rings_outer[0][0], rings_inner[0][0], rings_inner[1][0], rings_outer[1][0]))
    bm.faces.new((rings_inner[0][segs], rings_outer[0][segs], rings_outer[1][segs], rings_inner[1][segs]))
    # End caps
    for k in (0, 1):
        for s in range(segs):
            if k == 0:
                bm.faces.new((rings_outer[0][s + 1], rings_inner[0][s + 1], rings_inner[0][s], rings_outer[0][s]))
            else:
                bm.faces.new((rings_outer[1][s], rings_inner[1][s], rings_inner[1][s + 1], rings_outer[1][s + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(SLEME_MASTER_NAME + "_mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    if mat is not None:
        me.materials.append(mat)

    obj = bpy.data.objects.new(SLEME_MASTER_NAME, me)
    obj["bmx_sleme_master"] = True
    box_project_uvs(obj, scale=1.0, force=False)
    return obj


def _get_or_build_sleme_group(master_obj):
    ng = bpy.data.node_groups.get(SLEME_GROUP_NAME)
    if ng is None:
        ng = bpy.data.node_groups.new(SLEME_GROUP_NAME, "GeometryNodeTree")
        ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        gin = ng.nodes.new("NodeGroupInput")
        gin.location = (-360, 0)
        info = ng.nodes.new("GeometryNodeObjectInfo")
        info.location = (-360, -180)
        info.name = "BMX_SlemeInfo"
        inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
        inst.location = (0, 0)
        gout = ng.nodes.new("NodeGroupOutput")
        gout.location = (300, 0)
        ng.links.new(gin.outputs["Geometry"], inst.inputs["Points"])
        ng.links.new(info.outputs["Geometry"], inst.inputs["Instance"])
        ng.links.new(inst.outputs["Instances"], gout.inputs["Geometry"])
    else:
        info = ng.nodes.get("BMX_SlemeInfo")
    if info is not None:
        info.transform_space = "ORIGINAL"
        info.inputs["Object"].default_value = master_obj
    return ng


def build_sleme(context, slopes, tiles_coll, roof_tile_mat=None):
    """Instance ceramic ridge & hip caps (sleme) along all convex ridges and hip spines."""
    edges = extract_roof_edges(slopes)
    ridges = edges["ridges"]
    if not ridges:
        return 0, 0

    if roof_tile_mat is None:
        roof_tile_mat = bpy.data.materials.get("metal_red") or bpy.data.materials.get("MQ_Ceramic_Roof_Tile") or _make_clay_fallback()

    master = _build_sleme_master_mesh(roof_tile_mat)
    move_object_to_collection(master, tiles_coll)
    master.hide_viewport = True
    master.hide_render = True
    master.hide_select = True
    ng = _get_or_build_sleme_group(master)

    step = 0.35
    total_objs = 0
    total_caps = 0
    for idx, r in enumerate(ridges):
        a = Vector(r["start"])
        b = Vector(r["end"])
        length = (b - a).length
        if length < 0.30:
            continue
        t = (b - a).normalized()
        n = Vector(r["normal"]).normalized()
        side = n.cross(t)
        if side.length < 1e-6:
            continue
        side.normalize()
        n_ortho = t.cross(side).normalized()
        if n_ortho.z < 0.0:
            side = -side
            n_ortho = -n_ortho

        # Local points along +X (offset up so caps sit cleanly atop the tiled slopes)
        pts = []
        s = 0.08
        while s <= max(length - 0.08, 0.08) + 1e-4:
            pts.append((s, 0.0, 0.032))
            s += step
        if not pts:
            pts = [(length * 0.5, 0.0, 0.032)]

        me = bpy.data.meshes.new("RoofSleme_%s_%d_mesh" % (r["kind"], idx + 1))
        me.from_pydata(pts, [], [])
        me.update()
        obj = bpy.data.objects.new("RoofSleme_%s_%d" % (r["kind"], idx + 1), me)
        mw = Matrix((t, side, n_ortho)).transposed().to_4x4()
        mw.translation = a
        obj.matrix_world = mw
        obj["bmx_sleme"] = True
        obj["bmx_tile"] = True
        tiles_coll.objects.link(obj)
        mod = obj.modifiers.new(name="BMX_SlemeInstances", type="NODES")
        mod.node_group = ng
        total_objs += 1
        total_caps += len(pts)

    log("ROOF sleme: %d spine(s), %d ridge/hip cap instance(s)" % (total_objs, total_caps))
    return total_objs, total_caps


def _add_tube_segment(bm, p0, p1, radius, segs=12):
    d = p1 - p0
    if d.length < 1e-5:
        return
    z_axis = d.normalized()
    ref = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    r0, r1 = [], []
    for s in range(segs):
        ang = 2.0 * math.pi * (s / float(segs))
        off = (x_axis * math.cos(ang) + y_axis * math.sin(ang)) * radius
        r0.append(bm.verts.new(p0 + off))
        r1.append(bm.verts.new(p1 + off))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))


def _add_gutter_trough(bm, p0, p1, outward, radius=0.065, segs=10, thick=0.004):
    """Add a half-round open-top gutter trough with outer lip and hanger straps."""
    d = p1 - p0
    if d.length < 1e-4:
        return
    axis = d.normalized()
    out = Vector((outward.x, outward.y, 0.0)).normalized()
    up = Vector((0.0, 0.0, 1.0))

    def _prof(r):
        pts = []
        for s in range(segs + 1):
            ang = math.pi + math.pi * (s / float(segs))
            # Open top; curved belly below centerline
            pts.append(out * (math.cos(ang) * r) + up * (math.sin(ang) * r))
        return pts

    outer_p = _prof(radius)
    inner_p = _prof(radius - thick)
    ro0 = [bm.verts.new(p0 + o) for o in outer_p]
    ro1 = [bm.verts.new(p1 + o) for o in outer_p]
    ri0 = [bm.verts.new(p0 + o) for o in inner_p]
    ri1 = [bm.verts.new(p1 + o) for o in inner_p]
    for s in range(segs):
        bm.faces.new((ro0[s], ro1[s], ro1[s + 1], ro0[s + 1]))
        bm.faces.new((ri0[s + 1], ri1[s + 1], ri1[s], ri0[s]))
    # Top lips
    bm.faces.new((ro0[0], ri0[0], ri1[0], ro1[0]))
    bm.faces.new((ri0[segs], ro0[segs], ro1[segs], ri1[segs]))
    # End caps
    for k, ro, ri in ((0, ro0, ri0), (1, ro1, ri1)):
        for s in range(segs):
            if k == 0:
                bm.faces.new((ro[s + 1], ri[s + 1], ri[s], ro[s]))
            else:
                bm.faces.new((ro[s], ri[s], ri[s + 1], ro[s + 1]))

    # Subtle hanger straps every 0.85 m
    length = d.length
    pos = 0.35
    while pos < length - 0.20:
        c = p0 + axis * pos
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation(c + up * 0.008)
            @ Matrix(((axis.x, out.x, 0, 0), (axis.y, out.y, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
            @ Matrix.Diagonal((0.022, radius * 2.1, 0.010, 1.0)),
        )
        pos += 0.85


def _add_ring_clamp(bm, center, radius=0.056, height=0.028):
    z_off = Vector((0, 0, height * 0.5))
    _add_tube_segment(bm, center - z_off, center + z_off, radius, segs=12)


def _extract_wall_segments(context, wall_objs=None):
    """Collect outward-facing vertical exterior wall segments (p_a, p_b, n_xy, center_xy) from full-height walls."""
    if wall_objs is None:
        wall_objs = []
        for o in context.scene.objects:
            if o.type != "MESH" or o.data is None or o.get("bmx_category") != "wall":
                continue
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            z_span = max(p.z for p in pts) - min(p.z for p in pts)
            if z_span >= 2.0:
                wall_objs.append(o)

    segments = []
    for o in wall_objs:
        if o is None or o.type != "MESH" or o.data is None:
            continue
        mw = o.matrix_world
        me = o.data
        nmat = mw.to_3x3().inverted_safe().transposed()
        for poly in me.polygons:
            if poly.area < 1.0:
                continue
            wn = (nmat @ poly.normal).normalized()
            if abs(wn.z) >= 0.2:
                continue
            n_xy = Vector((wn.x, wn.y, 0.0))
            if n_xy.length < 1e-4:
                continue
            n_xy.normalize()
            t_xy = Vector((-n_xy.y, n_xy.x, 0.0))
            wpts = [mw @ me.vertices[vi].co for vi in poly.vertices]
            proj_t = [(p - wpts[0]).dot(t_xy) for p in wpts]
            t_min, t_max = min(proj_t), max(proj_t)
            if (t_max - t_min) < 0.5:
                continue
            avg_d = sum(p.dot(n_xy) for p in wpts) / len(wpts)
            ref_xy = Vector((wpts[0].x, wpts[0].y, 0.0))
            base = ref_xy + n_xy * (avg_d - ref_xy.dot(n_xy))
            t0 = (ref_xy - Vector((wpts[0].x, wpts[0].y, 0.0))).dot(t_xy)
            p_a = base + t_xy * (t_min - t0)
            p_b = base + t_xy * (t_max - t0)
            segments.append({
                "p_a": p_a,
                "p_b": p_b,
                "n_xy": n_xy,
                "center_xy": 0.5 * (p_a + p_b),
            })
    return segments


def _snap_corner_to_wall(pos_xy, segments, r_pipe=0.050, max_dist=2.2):
    """Find the closest outward-facing vertical wall face within max_dist of an eave corner."""
    best = None
    best_dist = float("inf")
    for seg in segments:
        n_xy = seg["n_xy"]
        c_xy = seg["center_xy"]
        # Only snap to faces whose outward normal faces toward this eave corner
        if (pos_xy - c_xy).dot(n_xy) <= 0.05:
            continue
        p_a, p_b = seg["p_a"], seg["p_b"]
        ab = p_b - p_a
        seg_len = ab.length
        if seg_len < 1e-4:
            continue
        ab_u = ab / seg_len
        t = (pos_xy - p_a).dot(ab_u)
        margin = min(0.14, seg_len * 0.2)
        t_clamped = max(margin, min(seg_len - margin, t))
        proj = p_a + ab_u * t_clamped
        dist = (pos_xy - proj).length
        if dist <= max_dist and dist < best_dist:
            best_dist = dist
            best = (proj, n_xy)
    if best is None:
        return None
    proj, n_xy = best
    wall_xy = proj + n_xy * (r_pipe + 0.025)
    return wall_xy, n_xy


def build_oluci(context, slopes, root_coll, asset_lib_dir=None, ground_z=0.0, wall_objs=None):
    """Generate half-round gutters + 4 wall-snapped corner downspouts (oluci) along pitched roof eaves."""
    edges = extract_roof_edges(slopes)
    eaves = edges["eaves"]
    corners = edges["corners"]
    if not eaves:
        return 0, 0

    col = bpy.data.collections.get("Roof_Oluci")
    if col is None:
        col = bpy.data.collections.new("Roof_Oluci")
        root_coll.children.link(col)
    col["bmx_type"] = "roof_oluci"
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    metal_mat = bpy.data.materials.get("MQ_Anthracite_Steel")
    if metal_mat is None:
        metal_mat = bmx_lib.load_materialiq_shader(
            asset_lib_dir or bmx_lib.find_asset_library(),
            "ML_Metal/mq_ML040_STEEL-Blackened-Smooth.blend",
            name_override="MQ_Anthracite_Steel",
            value_mul=0.48,
            sat_mul=0.22,
            min_roughness=0.38,
            bump_scale=0.15,
        ) or _make_metal_fallback()

    bm_g = bmesh.new()
    for ev in eaves:
        a = Vector(ev["start"])
        b = Vector(ev["end"])
        out = Vector(ev["outward"]).normalized()
        axis = (b - a).normalized()
        p0 = a - axis * 0.065 + out * 0.060 + Vector((0, 0, -0.045))
        p1 = b + axis * 0.065 + out * 0.060 + Vector((0, 0, -0.045))
        _add_gutter_trough(bm_g, p0, p1, out)

    bmesh.ops.recalc_face_normals(bm_g, faces=list(bm_g.faces))
    me_g = bpy.data.meshes.new("BMX_Oluci_Gutters_mesh")
    bm_g.to_mesh(me_g)
    bm_g.free()
    for p in me_g.polygons:
        p.use_smooth = True
    me_g.materials.append(metal_mat)
    gut_obj = bpy.data.objects.new("BMX_Oluci_Gutters", me_g)
    gut_obj["bmx_oluci"] = True
    col.objects.link(gut_obj)
    box_project_uvs(gut_obj, scale=1.0, force=False)

    wall_segs = _extract_wall_segments(context, wall_objs=wall_objs)
    bm_d = bmesh.new()
    downspout_corners = corners[:4]
    r_pipe = 0.050
    snapped_count = 0
    for c in downspout_corners:
        pos = Vector(c["pos"])
        out = Vector(c["outward"]).normalized()
        inw = Vector(c["inward"]).normalized()
        top_pt = pos + out * 0.060 + Vector((0, 0, -0.095))
        # Conical hopper directly under gutter corner
        _add_tube_segment(bm_d, top_pt + Vector((0, 0, 0.04)), top_pt - Vector((0, 0, 0.10)), 0.072, segs=12)
        # Upper elbow
        neck_mid = top_pt + Vector((0, 0, -0.10))

        pos_xy = Vector((pos.x, pos.y, 0.0))
        snap = _snap_corner_to_wall(pos_xy, wall_segs, r_pipe=r_pipe, max_dist=2.2)
        if snap is not None:
            wall_xy, wall_out = snap
            snapped_count += 1
        else:
            fallback_xy = Vector((top_pt.x, top_pt.y, 0.0)) + Vector((inw.x, inw.y, 0.0)) * 1.0
            wall_xy = fallback_xy
            wall_out = Vector((out.x, out.y, 0.0)).normalized()

        hdist = (wall_xy - Vector((neck_mid.x, neck_mid.y, 0.0))).length
        wall_pt = Vector((wall_xy.x, wall_xy.y, top_pt.z - max(0.32, min(0.75, hdist * 0.72))))
        # Swan neck (*labudov vrat*) returning from gutter corner straight to facade wall
        _add_tube_segment(bm_d, neck_mid, wall_pt, r_pipe, segs=12)
        # Vertical downspout pipe down to splash shoe height
        foot_pt = Vector((wall_xy.x, wall_xy.y, ground_z + 0.20))
        _add_tube_segment(bm_d, wall_pt, foot_pt, r_pipe, segs=12)
        # Wall clamp rings every 1.6 m with horizontal stand-off pin anchored into facade
        z = wall_pt.z - 0.8
        while z > foot_pt.z + 0.3:
            clamp_c = Vector((wall_xy.x, wall_xy.y, z))
            _add_ring_clamp(bm_d, clamp_c, radius=r_pipe + 0.008)
            pin_end = clamp_c - wall_out * (r_pipe + 0.04)
            _add_tube_segment(bm_d, clamp_c, pin_end, 0.008, segs=8)
            z -= 1.6
        # 45° bottom splash shoe pointing outward along wall normal
        shoe_end = foot_pt + wall_out * 0.20 + Vector((0, 0, -0.12))
        _add_tube_segment(bm_d, foot_pt, shoe_end, r_pipe + 0.003, segs=12)

    bmesh.ops.recalc_face_normals(bm_d, faces=list(bm_d.faces))
    me_d = bpy.data.meshes.new("BMX_Oluci_Downspouts_mesh")
    bm_d.to_mesh(me_d)
    bm_d.free()
    for p in me_d.polygons:
        p.use_smooth = True
    me_d.materials.append(metal_mat)
    ds_obj = bpy.data.objects.new("BMX_Oluci_Downspouts", me_d)
    ds_obj["bmx_oluci"] = True
    col.objects.link(ds_obj)
    box_project_uvs(ds_obj, scale=1.0, force=False)

    log("ROOF oluci: %d gutter eave(s), %d corner downspout(s) (%d wall-snapped)" % (
        len(eaves), len(downspout_corners), snapped_count
    ))
    return len(eaves), len(downspout_corners)


def clear_roof_details():
    removed = 0
    for obj in list(bpy.data.objects):
        if obj.get("bmx_sleme") or obj.get("bmx_sleme_master") or obj.get("bmx_oluci"):
            try:
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
            except Exception:
                pass
    col = bpy.data.collections.get("Roof_Oluci")
    if col is not None:
        try:
            bpy.data.collections.remove(col)
        except Exception:
            pass
    return removed
