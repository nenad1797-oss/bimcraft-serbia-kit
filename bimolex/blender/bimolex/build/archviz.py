"""Archviz helpers: HDRI Split default world, Mist + Fog Glow compositor, opt-in Saffron Flim, Light Portals, Interniq lights, 2-point cameras."""

import json
import math
import tempfile
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

from ..core.log import log
from ..io import library as bmx_lib

DEFAULT_HDRI_REL = Path("00_HDRIs") / "kloofendal_48d_partly_cloudy_puresky_16k.exr"
SAFFRON_REL = Path("06_Compositor") / "Saffron" / "Saffron-main" / "Saffron v0.3.1.blend"


def kelvin_to_rgb(kelvin):
    t = max(1000.0, min(12000.0, float(kelvin))) / 100.0
    if t <= 66.0:
        r = 1.0
        g = max(0.0, min(1.0, (99.4708025861 * math.log(t) - 161.1195681661) / 255.0))
        b = 0.0 if t <= 19.0 else max(0.0, min(1.0, (138.5177312231 * math.log(t - 10.0) - 305.0447927307) / 255.0))
    else:
        r = max(0.0, min(1.0, (329.698727446 * ((t - 60.0) ** -0.1332047592)) / 255.0))
        g = max(0.0, min(1.0, (288.1221695283 * ((t - 60.0) ** -0.0755148492)) / 255.0))
        b = 1.0
    return (r, g, b)


def setup_hdri_split_world(context, hdri_path=None, rotation_deg=42.0, strength=1.15, exposure=0.0):
    """Wire your pre-split HDRI pair (kloofendal_48d_partly_cloudy_puresky_16k) using HDRI Split HYBRID mode."""
    scene = context.scene
    asset_lib = bmx_lib.find_asset_library()
    if hdri_path is None:
        if asset_lib is None:
            raise RuntimeError("AssetLibrary not found.")
        hdri_path = asset_lib / DEFAULT_HDRI_REL
    hdri_path = Path(hdri_path)

    world = scene.world or bpy.data.worlds.new("Bimolex_World")
    scene.world = world
    world.use_nodes = True
    world.lightgroup = "HDRI_Sky"
    world.mist_settings.use_mist = True
    world.mist_settings.start = 24.0
    world.mist_settings.depth = 145.0
    world.mist_settings.falloff = "QUADRATIC"

    used_hds = False
    try:
        addon_utils.enable("bl_ext.user_default.hdri_split", default_set=False, persistent=False)
        from bl_ext.user_default.hdri_split import core as hds_core, nodes as hds_nodes

        info = hds_core.inspect_hdri_path(str(hdri_path))
        if not info.has_split and hdri_path.is_file():
            res = hds_core.split_hdri(str(hdri_path), lowres_width=1024, jpeg_max_width=8192, jpeg_quality=95)
            exr_p, jpg_p, orig_p = res.lowres_exr_path, res.jpeg_path, res.original_path
        elif info.has_split:
            exr_p, jpg_p, orig_p = info.lowres_exr_path, info.jpeg_path, info.original_path
        else:
            raise FileNotFoundError("HDRI split pair not found for %s" % hdri_path)

        # Keep camera-ray JPEG <= 4096 px wide so Cycles GPU stays well inside 6 GB VRAM without thrashing.
        cam_jpg_p = jpg_p
        try:
            probe_img = bpy.data.images.load(str(jpg_p), check_existing=True)
            w_px, h_px = int(probe_img.size[0]), int(probe_img.size[1])
            if w_px > 4096:
                cache_dir = Path(tempfile.gettempdir()) / "bimolex_hdri_cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                cached_jpg = cache_dir / ("%s_4096px.jpg" % Path(jpg_p).stem)
                if not cached_jpg.is_file():
                    new_h = max(1, int(round(h_px * (4096.0 / float(w_px)))))
                    probe_img.scale(4096, new_h)
                    probe_img.filepath_raw = str(cached_jpg)
                    probe_img.file_format = "JPEG"
                    probe_img.save()
                    log("Cached 4K camera-ray sky JPEG: %s (%dx%d)" % (cached_jpg.name, 4096, new_h))
                bpy.data.images.remove(probe_img)
                cam_jpg_p = str(cached_jpg)
        except Exception as img_exc:
            log("WARN camera JPEG 4K cache skipped (%s)" % img_exc)

        hds_nodes.build_or_update_split_world(
            world,
            lowres_exr_path=exr_p,
            jpeg_path=cam_jpg_p,
            original_path=orig_p,
            mode="HYBRID",
            sharp_reflections=False,
        )
        used_hds = True
        log("HDRI Split HYBRID world wired: %s + %s" % (Path(exr_p).name, Path(cam_jpg_p).name))
    except Exception as exc:
        log("WARN hdri_split unavailable (%s), using direct low-res EXR fallback" % exc)
        split_dir = hdri_path.parent / hdri_path.stem
        exr_cand = split_dir / ("%s_1024px.exr" % hdri_path.stem)
        img_path = exr_cand if exr_cand.is_file() else hdri_path
        nt = world.node_tree
        nt.nodes.clear()
        wout = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        env.image = bpy.data.images.load(str(img_path), check_existing=True)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Apply requested Strength and Z rotation cleanly on any Mapping / Background nodes
    if world.node_tree is not None:
        for n in world.node_tree.nodes:
            if n.type == "MAPPING":
                n.inputs["Rotation"].default_value[2] = math.radians(float(rotation_deg))
            elif n.type == "BACKGROUND":
                n.inputs["Strength"].default_value = float(strength)

    vl = context.view_layer
    vl.use_pass_mist = True
    existing_lg = {lg.name for lg in vl.lightgroups}
    for lg_name in ("HDRI_Sky", "Interior_Lights"):
        if lg_name not in existing_lg:
            lg = vl.lightgroups.add()
            lg.name = lg_name

    # Clean, non-washed default color management
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = float(exposure)
    scene.view_settings.gamma = 1.0
    return used_hds


def setup_compositor(context, enable_glare=True, enable_mist=True, saffron_flim=False):
    """Build Blender 5.3 compositor: Mist aerial haze + Fog Glow glare + optional Saffron Flim."""
    scene = context.scene
    scene.use_nodes = True
    nt = getattr(scene, "compositing_node_group", None)
    if nt is None:
        nt = bpy.data.node_groups.new("Bimolex_Compositor", "CompositorNodeTree")
        scene.compositing_node_group = nt
    nt.nodes.clear()
    if not any(it.name == "Image" and it.in_out == "OUTPUT" for it in nt.interface.items_tree):
        nt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = nt.nodes.new("CompositorNodeRLayers")
    rl.location = (-500, 0)
    comp = nt.nodes.new("NodeGroupOutput")
    comp.location = (550, 0)
    cur_socket = rl.outputs["Image"]

    if enable_mist and "Mist" in rl.outputs:
        context.view_layer.use_pass_mist = True
        math_mul = nt.nodes.new("ShaderNodeMath")
        math_mul.location = (-220, -220)
        math_mul.operation = "MULTIPLY"
        math_mul.inputs[1].default_value = 0.11
        nt.links.new(rl.outputs["Mist"], math_mul.inputs[0])

        mix_mist = nt.nodes.new("ShaderNodeMix")
        mix_mist.location = (-20, 0)
        mix_mist.data_type = "RGBA"
        mix_mist.blend_type = "MIX"
        mix_mist.inputs[7].default_value = (0.76, 0.84, 0.96, 1.0)
        nt.links.new(math_mul.outputs["Value"], mix_mist.inputs[0])
        nt.links.new(cur_socket, mix_mist.inputs[6])
        cur_socket = mix_mist.outputs[2]

    if enable_glare:
        gl = nt.nodes.new("CompositorNodeGlare")
        gl.location = (180, 0)
        if "Type" in gl.inputs:
            gl.inputs["Type"].default_value = "Fog Glow"
        if "Quality" in gl.inputs:
            gl.inputs["Quality"].default_value = "High"
        if "Threshold" in gl.inputs:
            gl.inputs["Threshold"].default_value = 2.2
        if "Strength" in gl.inputs:
            gl.inputs["Strength"].default_value = 0.18
        if "Size" in gl.inputs:
            gl.inputs["Size"].default_value = 0.65
        nt.links.new(cur_socket, gl.inputs["Image"])
        cur_socket = gl.outputs["Image"]

    flim_applied = False
    if saffron_flim:
        asset_lib = bmx_lib.find_asset_library()
        saffron_blend = (asset_lib / SAFFRON_REL) if asset_lib is not None else None
        if saffron_blend is not None and saffron_blend.is_file():
            try:
                flim_name = "[View] flim v1.2.0 default"
                ng = bpy.data.node_groups.get(flim_name)
                if ng is None:
                    with bpy.data.libraries.load(str(saffron_blend), link=False) as (df, dt):
                        if flim_name in df.node_groups:
                            dt.node_groups = [flim_name]
                    ng = bpy.data.node_groups.get(flim_name)
                if ng is not None:
                    flim_node = nt.nodes.new("CompositorNodeGroup")
                    flim_node.location = (360, 0)
                    flim_node.node_tree = ng
                    nt.links.new(cur_socket, flim_node.inputs[0])
                    cur_socket = flim_node.outputs[0]
                    # Saffron view transform expects Raw/Standard (no double AgX tonemap)
                    scene.view_settings.view_transform = "Standard"
                    scene.view_settings.look = "None"
                    scene.view_settings.exposure = 0.0
                    scene.view_settings.gamma = 1.0
                    flim_applied = True
                    log("Applied Saffron Flim v1.2.0 default view transform (one-time override)")
            except Exception as exc:
                log("WARN failed loading Saffron Flim: %s" % exc)

    nt.links.new(cur_socket, comp.inputs["Image"])
    return flim_applied


def add_window_light_portals(context):
    """Place Cycles AREA Light Portals aligned to exterior window and balcony door openings."""
    col = bpy.data.collections.get("BMX_Light_Portals")
    if col is None:
        col = bpy.data.collections.new("BMX_Light_Portals")
        context.scene.collection.children.link(col)
    for o in list(col.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    objs = [
        o for o in context.scene.objects
        if o.type == "MESH" and o.get("bmx_category") in ("window", "door")
    ]
    count = 0
    for o in objs:
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        dx, dy, dz = mx.x - mn.x, mx.y - mn.y, mx.z - mn.z
        if dz < 0.7 or max(dx, dy) < 0.6:
            continue
        # Skip solid interior doors that have no glass slot
        if o.get("bmx_category") == "door":
            if not any(s.material and "glass" in s.material.name.lower() for s in o.material_slots):
                continue
        ctr = 0.5 * (mn + mx)
        ld = bpy.data.lights.new("Portal_" + o.name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.cycles.is_portal = True
        if dx >= dy:
            ld.size = max(0.3, dx - 0.1)
            ld.size_y = max(0.3, dz - 0.1)
            rot = (math.pi / 2.0, 0.0, 0.0)
        else:
            ld.size = max(0.3, dy - 0.1)
            ld.size_y = max(0.3, dz - 0.1)
            rot = (math.pi / 2.0, 0.0, math.pi / 2.0)
        lo = bpy.data.objects.new("Portal_" + o.name, ld)
        lo.location = ctr
        lo.rotation_euler = rot
        col.objects.link(lo)
        count += 1
    log("Added %d window/balcony Cycles light portal(s)" % count)
    return count


def force_material_emission(m, strength, col_rgb):
    if m is None or not m.use_nodes or m.node_tree is None:
        return False
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None and "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        for inp in ("Emission Color", "Emission Strength"):
            for lk in list(bsdf.inputs[inp].links):
                nt.links.remove(lk)
        bsdf.inputs["Emission Color"].default_value = (*col_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = float(strength)
        return True
    em = next((n for n in nt.nodes if n.type == "EMISSION"), None)
    if em is not None:
        em.inputs["Color"].default_value = (*col_rgb, 1.0)
        em.inputs["Strength"].default_value = float(strength)
        return True
    # Support Interniq shader GROUP nodes (e.g. iq_Transparent_Milky-mid-density_Lamp-*)
    out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out_n is not None and out_n.inputs.get("Surface") is not None:
        surf_in = out_n.inputs["Surface"]
        em_n = nt.nodes.new("ShaderNodeEmission")
        em_n.inputs["Color"].default_value = (*col_rgb, 1.0)
        em_n.inputs["Strength"].default_value = float(strength)
        if surf_in.is_linked:
            old_sock = surf_in.links[0].from_socket
            nt.links.remove(surf_in.links[0])
            mix = nt.nodes.new("ShaderNodeMixShader")
            mix.inputs["Fac"].default_value = 0.72
            nt.links.new(old_sock, mix.inputs[1])
            nt.links.new(em_n.outputs["Emission"], mix.inputs[2])
            nt.links.new(mix.outputs["Shader"], surf_in)
        else:
            nt.links.new(em_n.outputs["Emission"], surf_in)
        return True
    return False


def activate_interniq_lights(objs, strength=55.0, kelvin=3200):
    """Turn on emission and Interior_Lights lightgroup on Interniq/BIMCraft lamp hierarchies."""
    rgb = kelvin_to_rgb(kelvin)
    lit_count = 0
    seen_mats = set()
    for o in objs:
        if o.type == "LIGHT":
            o.lightgroup = "Interior_Lights"
            if o.data is not None:
                o.data.color = rgb
                if o.data.energy < 1.0:
                    o.data.energy = float(strength)
            lit_count += 1
        elif o.type == "MESH" and o.data is not None:
            o.lightgroup = "Interior_Lights"
            for slot in o.material_slots:
                m = slot.material
                if m is None or m.name in seen_mats:
                    continue
                low = m.name.lower()
                if any(k in low for k in ("bulb", "emit", "light", "lamp", "glow", "led", "transparent_", "fabric_cotton-canvas-holder", "shade")):
                    if force_material_emission(m, strength=strength, col_rgb=rgb):
                        seen_mats.add(m.name)
                        lit_count += 1
    return lit_count


def spawn_interior_lights(context, strength_w=45.0, kelvin=3000):
    """Spawn native Engon/Interniq lamps at BIMCraft light anchors and remove any legacy BIMCraft light meshes."""
    from ..io import engon_native
    from .import_bim import is_bimcraft_light_fixture

    col = bpy.data.collections.get("BMX_Interior_Lights")
    if col is None:
        col = bpy.data.collections.new("BMX_Interior_Lights")
        context.scene.collection.children.link(col)
    col_objs = set(col.objects)

    # Load saved ceiling anchors from import_bimc()
    anchors = []
    raw_anchors = context.scene.get("bmx_bimc_light_anchors")
    if raw_anchors:
        try:
            parsed = json.loads(raw_anchors) if isinstance(raw_anchors, str) else list(raw_anchors)
            for item in parsed:
                if isinstance(item, dict) and isinstance(item.get("pos"), (list, tuple)) and len(item["pos"]) == 3:
                    anchors.append(dict(item))
        except Exception as exc:
            log("WARN failed reading bmx_bimc_light_anchors: %s" % exc)

    # Also strip any legacy BIMCraft light fixture meshes left in older .blend files
    removed_legacy = 0
    for o in list(context.scene.objects):
        if o.type == "MESH" and not o.get("bmx_interniq_light") and is_bimcraft_light_fixture(
            o.get("bmx_category"), o.get("bmx_family"), o.get("bmx_type"), o.name
        ):
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            ctr = sum(pts, Vector((0, 0, 0))) / 8.0
            max_z = max(p.z for p in pts)
            pos = [round(float(ctr.x), 4), round(float(ctr.y), 4), round(float(max_z), 4)]
            if not any((Vector(a["pos"]) - Vector(pos)).length < 0.15 for a in anchors):
                anchors.append({
                    "id": str(o.get("bmx_id") or o.name),
                    "level": str(o.get("bmx_level") or ""),
                    "type": str(o.get("bmx_type") or o.name),
                    "pos": pos,
                })
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
            removed_legacy += 1
    if removed_legacy:
        context.scene["bmx_bimc_light_anchors"] = json.dumps(anchors)
        log("Removed %d legacy BIMCraft light fixture mesh(es)" % removed_legacy)

    # Preserve positions of user-placed Interniq lamps outside BMX_Interior_Lights so we don't double-spawn
    manual_iq_positions = []
    for o in context.scene.objects:
        if o.library is None and o not in col_objs and not o.get("bmx_interniq_light"):
            if "iq_lamp" in o.name.lower():
                manual_iq_positions.append(o.matrix_world.translation.copy())

    for o in list(col.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    spawned = 0
    for anchor in anchors:
        spawn_pos = Vector(anchor["pos"])
        if any((spawn_pos.xy - mp.xy).length < 0.45 for mp in manual_iq_positions):
            continue
        roots = engon_native.spawn_engon_asset(
            context,
            engon_native.DEFAULT_CEILING_LAMP_ID,
            location=spawn_pos,
            make_editable=False,
            collection=col,
            pack="interniq",
        )
        if roots:
            for r in roots:
                r["bmx_interniq_light"] = True
                r["bmx_replaced_fixture"] = str(anchor.get("id") or "")
                r.lightgroup = "Interior_Lights"
                engon_native.set_interniq_light_props([r], strength=strength_w, kelvin=kelvin)
            spawned += 1
        else:
            log("WARN could not spawn Engon Interniq lamp for anchor %s (engon unavailable?)" % anchor.get("id"))

    iq_objs = [
        o for o in context.scene.objects
        if o.library is None and (
            o.get("bmx_interniq_light") or "iq_lamp" in o.name.lower() or "iq_light" in o.name.lower()
        )
    ]
    activated = engon_native.set_interniq_light_props(iq_objs, strength=strength_w, kelvin=kelvin)
    if activated == 0 and iq_objs:
        activated = activate_interniq_lights(iq_objs, strength=strength_w, kelvin=kelvin)
    log("Engon/Interniq-only lights: %d anchor lamp(s) spawned, %d legacy BIMCraft mesh(es) removed, %d Interniq node(s) activated" % (
        spawned, removed_legacy, activated
    ))
    return spawned, activated


def create_arch_camera(context, name="BMX_Arch_Camera", pos=(20.0, -14.5, 2.3), look_xy=(5.2, 4.5), lens=26.0, shift_y=0.08):
    """Two-point perspective architectural camera (level pitch = straight verticals!)."""
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.lens = float(lens)
    cd.shift_y = float(shift_y)
    cd.clip_start = 0.05
    cd.clip_end = 250.0
    co = bpy.data.objects.new(name, cd)
    context.scene.collection.objects.link(co)
    co.location = Vector(pos)
    dx = look_xy[0] - pos[0]
    dy = look_xy[1] - pos[1]
    yaw = math.atan2(dy, dx) - math.pi / 2.0
    co.rotation_euler = (math.pi / 2.0, 0.0, yaw)
    context.scene.camera = co
    return co
