"""Roof tiles: 1 shared master tile mesh + Geometry Nodes Instance on Points per roof slope.

Replaces realized ARRAY copies (3.4M+ polys, 62 Empty crosshairs) with GPU-friendly
instancing (1,880 unique polys, ZERO Empties, instant viewport & Cycles BVH).
"""

import bpy
from mathutils import Matrix, Vector

from ..core.collections import move_object_to_collection
from ..core.log import log
from ..io.library import drop_collection, load_roof_tiles
from ..model.roof_extract import extract_roof_slopes, project_poly, span_at

TILE_BUDGET = 6000
LAP_TOTAL_FRACTION = 0.25
MASTER_NAME = "BMX_Tile_Master"
INSTANCER_GROUP_NAME = "BMX_RoofTile_Instancer"


def family(root):
    out, stack = [], [root]
    while stack:
        o = stack.pop()
        out.append(o)
        stack.extend(o.children)
    return out


def tile_mesh(root):
    for o in family(root):
        if o.type == "MESH" and o.data is not None:
            return o
    return None


def arrays_of(mesh_obj):
    ax = ay = None
    for m in mesh_obj.modifiers:
        if m.type != "ARRAY":
            continue
        d = m.relative_offset_displace
        if abs(d.x) >= abs(d.y):
            ax = m
        else:
            ay = m
    return ax, ay


def mesh_bbox(mesh_obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(dg)
    me = ev.to_mesh()
    mn = [1e18, 1e18, 1e18]
    mx = [-1e18, -1e18, -1e18]
    for v in me.vertices:
        for i in range(3):
            mn[i] = min(mn[i], v.co[i])
            mx[i] = max(mx[i], v.co[i])
    ev.to_mesh_clear()
    if mn[0] > mx[0]:
        return None, None
    return tuple(mn), tuple(mx)


def read_tile_spec_and_strip_arrays(mesh_obj, detail_level=0):
    """Read single-tile bbox and array pitch/direction/lap BEFORE removing ARRAY modifiers."""
    ax, ay = arrays_of(mesh_obj)
    if ax is not None:
        su = 1.0 if float(ax.relative_offset_displace.x) >= 0.0 else -1.0
        rel_x = abs(float(ax.relative_offset_displace.x))
    else:
        su = 1.0
        rel_x = 0.98

    if ay is not None:
        sv = 1.0 if float(ay.relative_offset_displace.y) >= 0.0 else -1.0
        rel_y = abs(float(ay.relative_offset_displace.y))
        rel_z = abs(float(ay.relative_offset_displace.z))
    else:
        sv = 1.0
        rel_y = 0.95
        rel_z = 0.0

    # Measure single-tile local bbox with ARRAY counts temporarily set to 1
    if ax is not None:
        ax.count = 1
    if ay is not None:
        ay.count = 1
    lv = max(0, int(detail_level))
    for mod in list(mesh_obj.modifiers):
        if mod.type == "SUBSURF":
            mod.levels = lv
            mod.render_levels = lv

    bpy.context.view_layer.update()
    cmin, cmax = mesh_bbox(mesh_obj)
    if cmin is None:
        return None
    size = tuple(cmax[i] - cmin[i] for i in range(3))
    if min(size) <= 1e-6:
        return None

    # Remove ARRAY modifiers so the master is strictly ONE tile
    for mod in [m for m in mesh_obj.modifiers if m.type == "ARRAY"]:
        mesh_obj.modifiers.remove(mod)

    return {
        "cmin": cmin,
        "size": size,
        "su": su,
        "sv": sv,
        "du": max(rel_x * size[0], 1e-4),
        "dv": max(rel_y * size[1], 1e-4),
        "lap": rel_z * size[2],
    }


def lap_step(spec, nv):
    if nv < 2:
        return 0.0
    total = min(spec["lap"] * nv, spec["size"][2] * LAP_TOTAL_FRACTION)
    return total / float(nv - 1)


def is_rect(poly2):
    us = set(round(p[0], 3) for p in poly2)
    vs = set(round(p[1], 3) for p in poly2)
    return len(us) == 2 and len(vs) == 2


def _slope_points(spec, poly2, box, budget):
    """Compute local (u - cmin_x, v - cmin_y, lift - cmin_z) instance points for one slope."""
    u0, v0, width, depth = box
    size, du, dv, cmin = spec["size"], spec["du"], spec["dv"], spec["cmin"]
    su, sv = spec["su"], spec["sv"]
    pts = []

    if is_rect(poly2):
        nu = max(1, int(round((width - size[0]) / du)) + 1)
        nv = max(1, int(round((depth - size[1]) / dv)) + 1)
        lap = lap_step(spec, nv)
        u_start = u0 + (width - ((nu - 1) * du + size[0])) / 2.0
        v_start = v0 + (depth - ((nv - 1) * dv + size[1])) / 2.0
        if su < 0.0:
            u_start += (nu - 1) * du
        if sv < 0.0:
            v_start += (nv - 1) * dv
        for r in range(nv):
            vv = v_start + r * dv * sv
            lift = r * lap
            for c in range(nu):
                if budget is not None and budget["tiles"] >= budget["max"]:
                    budget["cut"] = True
                    return pts
                uu = u_start + c * du * su
                pts.append((uu - cmin[0], vv - cmin[1], lift - cmin[2]))
                if budget is not None:
                    budget["tiles"] += 1
        return pts

    # Tapering hip / triangular slope: row-by-row clipped inside slope edges
    nv = max(1, int(round((depth - size[1]) / dv)) + 1)
    pitch_v = 0.0 if nv < 2 else (depth - size[1]) / float(nv - 1)
    lap = lap_step(spec, nv)
    v_first = v0 + ((nv - 1) * pitch_v if sv < 0.0 else 0.0)
    for k in range(nv):
        v_row = v_first + k * pitch_v * sv
        span = None
        for vv in (v_row, v_row + size[1]):
            s = span_at(poly2, vv)
            if s is None:
                continue
            span = s if span is None else (max(span[0], s[0]), min(span[1], s[1]))
        if span is None or span[1] - span[0] < size[0] * 0.4:
            continue
        row_w = span[1] - span[0]
        nu = max(1, int(round((row_w - size[0]) / du)) + 1)
        u_start = span[0] + (row_w - ((nu - 1) * du + size[0])) / 2.0
        if su < 0.0:
            u_start += (nu - 1) * du
        lift = k * lap
        for c in range(nu):
            if budget is not None and budget["tiles"] >= budget["max"]:
                budget["cut"] = True
                return pts
            uu = u_start + c * du * su
            pts.append((uu - cmin[0], v_row - cmin[1], lift - cmin[2]))
            if budget is not None:
                budget["tiles"] += 1
    return pts


def _get_or_build_instancer_group(master_obj):
    ng = bpy.data.node_groups.get(INSTANCER_GROUP_NAME)
    if ng is None:
        ng = bpy.data.node_groups.new(INSTANCER_GROUP_NAME, "GeometryNodeTree")
        ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

        nodes = ng.nodes
        links = ng.links
        gin = nodes.new("NodeGroupInput")
        gin.location = (-360, 0)
        obj_info = nodes.new("GeometryNodeObjectInfo")
        obj_info.location = (-360, -180)
        obj_info.name = "BMX_MasterInfo"
        inst = nodes.new("GeometryNodeInstanceOnPoints")
        inst.location = (0, 0)
        gout = nodes.new("NodeGroupOutput")
        gout.location = (300, 0)

        links.new(gin.outputs["Geometry"], inst.inputs["Points"])
        links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
        links.new(inst.outputs["Instances"], gout.inputs["Geometry"])
    else:
        obj_info = ng.nodes.get("BMX_MasterInfo")

    if obj_info is not None:
        obj_info.transform_space = "ORIGINAL"
        obj_info.inputs["Object"].default_value = master_obj
    return ng


def clear_roof_tiles(tiles_coll=None):
    removed = 0
    colls = [tiles_coll] if tiles_coll is not None else [
        c for c in bpy.data.collections if c.get("bmx_type") == "roof_tiles"
    ]
    for col in colls:
        for obj in list(col.objects):
            try:
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
            except Exception:
                pass
    old_master = bpy.data.objects.get(MASTER_NAME)
    if old_master is not None:
        try:
            bpy.data.objects.remove(old_master, do_unlink=True)
        except Exception:
            pass
    return removed


def tile_all_roofs(context, preset="ceramic", detail_level=0, preferred_top_hexes=None):
    """Extract outer sloped planes from bmx_category=='roof' meshes and instance 3D tiles via Geometry Nodes."""
    bpy.context.view_layer.update()
    roof_objs = [o for o in context.scene.objects if o.type == "MESH" and o.get("bmx_category") == "roof"]
    if not roof_objs:
        return 0, 0, 0

    slopes = extract_roof_slopes(roof_objs, preferred_top_hexes=preferred_top_hexes)
    if not slopes:
        log("ROOF tiles: no sloped planes found on %d roof object(s)" % len(roof_objs))
        return 0, 0, 0

    tiles_coll = next((c for c in bpy.data.collections if c.get("bmx_type") == "roof_tiles"), None)
    if tiles_coll is None:
        tiles_coll = bpy.data.collections.new("Roof_Tiles")
        tiles_coll["bmx_type"] = "roof_tiles"
        context.scene.collection.children.link(tiles_coll)
    clear_roof_tiles(tiles_coll)

    loaded = load_roof_tiles(preset)
    asset_root = loaded.get("root")
    tmp_coll = loaded.get("coll")
    src_mesh_obj = tile_mesh(asset_root) if asset_root is not None else None
    if src_mesh_obj is None:
        drop_collection(tmp_coll)
        return len(slopes), 0, 0

    # Clone ONLY the tile mesh object (NO Empty parent!) to serve as the hidden shared master
    master = src_mesh_obj.copy()
    master.data = src_mesh_obj.data.copy()
    master.name = MASTER_NAME
    master.parent = None
    master.matrix_world = Matrix.Identity(4)
    move_object_to_collection(master, tiles_coll)

    spec = read_tile_spec_and_strip_arrays(master, detail_level=detail_level)
    drop_collection(tmp_coll)
    if spec is None:
        bpy.data.objects.remove(master, do_unlink=True)
        return len(slopes), 0, 0

    # Hide master object itself; GeometryNodeObjectInfo still reads its evaluated geometry cleanly.
    master.hide_viewport = True
    master.hide_render = True
    master.hide_select = True
    master["bmx_tile_master"] = True

    ng = _get_or_build_instancer_group(master)

    budget = {"tiles": 0, "max": TILE_BUDGET, "cut": False}
    total_objs = 0
    total_tiles = 0
    for idx, sl in enumerate(slopes):
        frame = sl.get("frame")
        poly = sl.get("poly") or []
        if not frame or len(poly) < 3:
            continue
        poly2 = project_poly(poly, frame)
        us = [p[0] for p in poly2]
        vs = [p[1] for p in poly2]
        box = (min(us), min(vs), max(us) - min(us), max(vs) - min(vs))
        if box[3] < spec["size"][1] * 0.5:
            continue

        pts = _slope_points(spec, poly2, box, budget)
        if not pts:
            continue

        me_name = "RoofTiles_Slope_%d_mesh" % (idx + 1)
        me = bpy.data.meshes.new(me_name)
        me.from_pydata(pts, [], [])
        me.update()

        obj = bpy.data.objects.new("RoofTiles_Slope_%d" % (idx + 1), me)
        u = Vector(frame["u"])
        v = Vector(frame["v"])
        n = Vector(frame["n"])
        mat_w = Matrix((u, v, n)).transposed().to_4x4()
        mat_w.translation = Vector(frame["origin"])
        obj.matrix_world = mat_w
        obj["bmx_tile"] = True
        obj["bmx_roof_slope"] = idx + 1
        tiles_coll.objects.link(obj)

        mod = obj.modifiers.new(name="BMX_TileInstances", type="NODES")
        mod.node_group = ng

        total_objs += 1
        total_tiles += len(pts)
        log("ROOF tiles #%d: 1 instancer object, %d tile instance(s)" % (idx + 1, len(pts)))

    if budget["cut"]:
        log("WARN roof tile budget (%d) reached; remaining tiles skipped" % TILE_BUDGET)
    return len(slopes), total_objs, total_tiles
