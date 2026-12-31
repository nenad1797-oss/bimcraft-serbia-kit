"""Mesh helpers: hierarchy cloning (for roof tiles) and world-space box UV projection."""

import bmesh
import bpy
from mathutils import Vector


def hierarchy_meshes(root):
    out = []
    stack = [root]
    while stack:
        o = stack.pop()
        if o.type == "MESH" and o.data is not None:
            out.append(o)
        stack.extend(o.children)
    return out


def copy_hierarchy(src):
    new = src.copy()
    try:
        if src.data is not None:
            new.data = src.data.copy()
    except Exception:
        pass
    for child in list(src.children):
        cnew = copy_hierarchy(child)
        cnew.parent = new
        cnew.matrix_parent_inverse = child.matrix_parent_inverse.copy()
        cnew.matrix_basis = child.matrix_basis.copy()
    return new


def box_project_uvs(obj, scale=1.0, force=False):
    """Create metre-scale world-space triplanar/box UVs on a mesh lacking UV layers."""
    if obj is None or obj.type != "MESH" or obj.data is None:
        return False
    me = obj.data
    if me.uv_layers and not force:
        return False
    if len(me.polygons) == 0:
        return False

    inv_scale = float(scale)
    mw = obj.matrix_world
    nmat = mw.to_3x3().inverted_safe().transposed()

    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new("UVMap")

    for face in bm.faces:
        wn = (nmat @ face.normal).normalized()
        ax, ay, az = abs(wn.x), abs(wn.y), abs(wn.z)
        for loop in face.loops:
            wp = mw @ loop.vert.co
            if az >= ax and az >= ay:
                u, v = wp.x * inv_scale, wp.y * inv_scale
            elif ax >= ay:
                u, v = wp.y * inv_scale, wp.z * inv_scale
            else:
                u, v = wp.x * inv_scale, wp.z * inv_scale
            loop[uv_layer].uv = (u, v)

    bm.to_mesh(me)
    bm.free()
    me.update()
    return True


def ensure_flat_normals(obj):
    """Set all polygons flat-shaded so glTF smooth normals never warp rectangular architectural faces."""
    if obj is None or obj.type != "MESH" or obj.data is None:
        return False
    me = obj.data
    n_polys = len(me.polygons)
    if n_polys == 0:
        return False
    me.polygons.foreach_set("use_smooth", [False] * n_polys)
    me.update()
    return True
