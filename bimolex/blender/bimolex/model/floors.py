"""Per-floor view filter with Cycles one-way bounce ceiling (invisible from above & un-clickable)."""

import bmesh
import bpy
from mathutils import Vector

ALL = -1
STATE = {"index": ALL, "colls": {}}
ONEWAY_CEILING_NAME = "BMX_OneWay_Ceiling"
ONEWAY_CEILING_MAT = "BMX_OneWay_Ceiling_Mat"


def _building_collections():
    return [c for c in bpy.data.collections if c.get("bmx_type") == "building"]


def stories(context=None):
    """Return sorted [{'index', 'name'}] from imported Bimolex story collections."""
    out = []
    seen = set()
    for bcol in _building_collections():
        for c in bcol.children:
            if c.get("bmx_type") == "story":
                idx = int(c.get("bmx_story_index", 0))
                if idx not in seen:
                    seen.add(idx)
                    out.append({
                        "index": idx,
                        "name": str(c.get("bmx_story_name") or c.name),
                    })
    out.sort(key=lambda s: s["index"])
    return out


def index_from_scene(context=None):
    ctx = context if context is not None else bpy.context
    try:
        return int(ctx.scene.bmx_view_story)
    except Exception:
        return ALL


def _restore():
    for name, was in list(STATE["colls"].items()):
        c = bpy.data.collections.get(name)
        if c is not None:
            try:
                c.hide_viewport = bool(was)
            except Exception:
                pass
    STATE["colls"].clear()


def _hide(col):
    STATE["colls"].setdefault(col.name, bool(col.hide_viewport))
    col.hide_viewport = True


def _get_or_create_oneway_material():
    """Cycles one-way shader: invisible from above (+Z camera rays), opaque matte white bounce from below (-Z)."""
    mat = bpy.data.materials.get(ONEWAY_CEILING_MAT)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(ONEWAY_CEILING_MAT)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (560, 0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (320, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (40, 120)
    bsdf.inputs["Base Color"].default_value = (0.76, 0.76, 0.75, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (40, -140)
    transp.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-260, -240)
    lp = nt.nodes.new("ShaderNodeLightPath")
    lp.location = (-260, -400)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.location = (40, -300)

    nt.links.new(geom.outputs["Backfacing"], mul.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def remove_oneway_ceiling():
    old = bpy.data.objects.get(ONEWAY_CEILING_NAME)
    if old is not None:
        me = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)


def update_oneway_ceiling_visibility(context=None):
    ctx = context if context is not None else bpy.context
    obj = bpy.data.objects.get(ONEWAY_CEILING_NAME)
    if obj is None:
        return
    show_vp = bool(getattr(ctx.scene, "bmx_oneway_ceiling_viewport", False))
    obj.hide_viewport = not show_vp
    obj.hide_select = True
    obj.hide_render = False
    obj.display_type = "BOUNDS"


def _build_oneway_ceiling(ctx, story_idx):
    remove_oneway_ceiling()
    active_walls = []
    active_floors = []
    above_floors = []

    for bcol in _building_collections():
        for c in bcol.children:
            if c.get("bmx_type") != "story":
                continue
            ci = int(c.get("bmx_story_index", 0))
            for o in c.objects:
                if o.type != "MESH" or o.data is None:
                    continue
                cat = str(o.get("bmx_category") or "")
                if ci == story_idx:
                    if cat == "wall":
                        active_walls.append(o)
                    elif cat == "floor":
                        active_floors.append(o)
                elif ci == story_idx + 1 and cat == "floor":
                    above_floors.append(o)

    bounds_objs = active_walls or active_floors
    if not bounds_objs:
        return None

    pts = [o.matrix_world @ Vector(c) for o in bounds_objs for c in o.bound_box]
    x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
    y0, y1 = min(p.y for p in pts), max(p.y for p in pts)

    if above_floors:
        apts = [o.matrix_world @ Vector(c) for o in above_floors for c in o.bound_box]
        z_ceil = min(p.z for p in apts) - 0.002
    elif active_walls:
        wpts = [o.matrix_world @ Vector(c) for o in active_walls for c in o.bound_box]
        z_ceil = max(p.z for p in wpts) - 0.002
    else:
        z_ceil = max(p.z for p in pts) + 2.80

    bm = bmesh.new()
    v0 = bm.verts.new((x0, y0, z_ceil))
    v1 = bm.verts.new((x0, y1, z_ceil))
    v2 = bm.verts.new((x1, y1, z_ceil))
    v3 = bm.verts.new((x1, y0, z_ceil))
    f = bm.faces.new((v0, v1, v2, v3))
    f.normal_update()
    # Strictly downward -Z normal (front face seen from inside room, backfacing from above!)
    if f.normal.z > 0.0:
        f.normal_flip()

    me = bpy.data.meshes.new(ONEWAY_CEILING_NAME + "_mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()
    me.materials.append(_get_or_create_oneway_material())

    obj = bpy.data.objects.new(ONEWAY_CEILING_NAME, me)
    obj["bmx_oneway_ceiling"] = True
    obj["bmx_story_index"] = int(story_idx)
    obj.hide_select = True
    obj.hide_render = False
    obj.display_type = "BOUNDS"
    show_vp = bool(getattr(ctx.scene, "bmx_oneway_ceiling_viewport", False))
    obj.hide_viewport = not show_vp
    ctx.scene.collection.objects.link(obj)
    return obj


def apply(context=None, index=None):
    ctx = context if context is not None else bpy.context
    if index is None:
        index = index_from_scene(ctx)
    index = int(index)
    _restore()
    STATE["index"] = index
    hidden = 0

    if index <= ALL:
        remove_oneway_ceiling()
        return 0

    has_hidden_above = False
    for bcol in _building_collections():
        story_cols = [c for c in bcol.children if c.get("bmx_type") == "story"]
        top_idx = max((int(c.get("bmx_story_index", 0)) for c in story_cols), default=ALL)
        for c in story_cols:
            if int(c.get("bmx_story_index", 0)) > index:
                _hide(c)
                hidden += 1
                has_hidden_above = True
        if top_idx > index:
            for c in bcol.children:
                if c.get("bmx_type") in ("roof_tiles", "roof_oluci"):
                    _hide(c)
                    hidden += 1
                    has_hidden_above = True

    if has_hidden_above:
        _build_oneway_ceiling(ctx, index)
    else:
        remove_oneway_ceiling()
    return hidden


def reapply(context=None):
    return apply(context, index_from_scene(context))


def reset():
    _restore()
    remove_oneway_ceiling()
    STATE["index"] = ALL
