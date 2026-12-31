"""Headless Blender 5.x end-to-end test for unified Bimolex (zero hardcoded paths, engon, one-way ceiling)."""

import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve()
BIMOLEX_ADDON_PARENT = str(HERE.parent.parent / "blender")
if BIMOLEX_ADDON_PARENT not in sys.path:
    sys.path.insert(0, BIMOLEX_ADDON_PARENT)

_env_bimc = os.environ.get("BMX_TEST_BIMC", "").strip()
TEST_BIMC = _env_bimc if (_env_bimc and Path(_env_bimc).is_file()) else ""

import bimolex
from bimolex.build import archviz as bmx_archviz, import_bim, vegetation as bmx_veg
from bimolex.io import bimcraft as bmx_io, engon_native, library as bmx_lib
from bimolex.model import floors


def _clear_scene():
    for o in list(bpy.data.objects):
        if o.library is None:
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.library is None:
            bpy.data.meshes.remove(m, do_unlink=True)


def run():
    _clear_scene()
    try:
        bimolex.unregister()
    except Exception:
        pass
    bimolex.register()

    # 0. Verify zero hardcoded user paths inside addon source
    addon_dir = Path(BIMOLEX_ADDON_PARENT) / "bimolex"
    for pyf in addon_dir.rglob("*.py"):
        txt = pyf.read_text(encoding="utf-8")
        assert "C:\\Users\\" not in txt and "C:/Users/" not in txt, f"Hardcoded user path in {pyf}"
        assert "BLENDOLEX" not in txt, f"Hardcoded BLENDOLEX path in {pyf}"
    print("PORTABILITY CHECK: 0 hardcoded user paths")

    sc = bpy.context.scene

    # 1. Optional full .bimc import, roof, material, one-way ceiling, reload checks
    if TEST_BIMC:
        sc.bmx_bimc_path = TEST_BIMC
        sc.bmx_apply_materials = True
        sc.bmx_generate_uvs = True
        sc.bmx_roof_tiles = True
        sc.bmx_roof_sleme = True
        sc.bmx_roof_oluci = True
        sc.bmx_roof_tile_preset = "ceramic"
        sc.bmx_roof_tile_detail = 0

        meta = bmx_io.parse_bimc_metadata(TEST_BIMC)
        print("META project:", meta["project_name"], "levels:", [l["name"] for l in meta["levels"]])

        res = import_bim.import_bimc(bpy.context, TEST_BIMC, replace_existing=True)
        print("IMPORT RESULT:", res)
        assert res["objects"] > 100
        assert res["levels"] >= 2
        assert res["skipped_lights"] > 0, f"Expected BIMCraft light fixtures to be stripped, got {res['skipped_lights']}"
        assert not any("svetiljk" in o.name.lower() for o in bpy.data.objects), "BIMCraft light fixture mesh leaked into scene!"
        saved_anchors = json.loads(sc.get("bmx_bimc_light_anchors", "[]"))
        assert len(saved_anchors) == res["skipped_lights"], f"Anchor mismatch: {len(saved_anchors)} vs {res['skipped_lights']}"
        print(f"SKIPPED BIMCRAFT LIGHTS CHECK: {res['skipped_lights']} fixture(s) stripped, {len(saved_anchors)} anchor(s) saved")

        story_names = [s["name"] for s in floors.stories(bpy.context)]
        assert any("Prizemlje" in n for n in story_names)
        assert any("Sprat" in n for n in story_names)

        glass_mat = bpy.data.materials.get(bmx_lib.ARCHI_GLASS_NAME)
        assert glass_mat is not None and res["glass_slots"] > 0

        roof_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("bmx_category") == "roof"]
        roof_mats = {slot.material.name for o in roof_objs for slot in o.material_slots if slot.material}
        assert bmx_lib.ARCHI_GLASS_NAME not in roof_mats

        mq_mats = [m for m in bpy.data.materials if m.name.startswith("MQ_") and m.node_tree is not None]
        assert len(mq_mats) >= 5
        for m in mq_mats:
            assert m.displacement_method == "BUMP", f"{m.name}: {m.displacement_method}"
            for n in m.node_tree.nodes:
                if n.type == "GROUP" and "mapping" in n.name.lower():
                    for inp in n.inputs:
                        if "planar" in inp.name.lower() and "z" in inp.name.lower():
                            assert abs(inp.default_value) < 1e-4, f"{m.name}: PlanarZ={inp.default_value}"

        empties = [o for o in bpy.data.objects if o.type == "EMPTY"]
        assert len(empties) == 0, f"Expected 0 Empty objects before spawning lamps, got {len(empties)}"
        assert res["slopes"] == 4 and res["tile_objects"] == 4 and res["tile_count"] > 100
        assert res["sleme_spines"] == 5 and res["gutters"] == 4 and res["downspouts"] == 4
        for rname in ("BMX_Sleme_Master", "BMX_Oluci_Gutters", "BMX_Oluci_Downspouts"):
            robj = bpy.data.objects.get(rname)
            assert robj is not None and len(robj.data.uv_layers) >= 1

        # One-way per-floor bounce ceiling check
        prizemlje_idx = next(s["index"] for s in floors.stories(bpy.context) if "Prizemlje" in s["name"])
        sc.bmx_oneway_ceiling_viewport = False
        floors.apply(bpy.context, prizemlje_idx)
        ceil_obj = bpy.data.objects.get(floors.ONEWAY_CEILING_NAME)
        assert ceil_obj is not None, "One-way ceiling not created on Prizemlje view!"
        assert ceil_obj.hide_select is True, "One-way ceiling must NOT be selectable!"
        assert ceil_obj.hide_viewport is True, "One-way ceiling must be hidden from cursor/snap/clicker by default!"
        assert ceil_obj.hide_render is False, "One-way ceiling MUST render in Cycles F12!"
        assert all(p.normal.z < -0.99 for p in ceil_obj.data.polygons), "One-way ceiling normal must point -Z!"
        sc.bmx_oneway_ceiling_viewport = True
        assert ceil_obj.hide_viewport is False
        sc.bmx_oneway_ceiling_viewport = False
        assert ceil_obj.hide_viewport is True
        floors.apply(bpy.context, floors.ALL)
        assert bpy.data.objects.get(floors.ONEWAY_CEILING_NAME) is None, "One-way ceiling must disappear on All view!"
        print("ONE-WAY CEILING CHECK: PASSED (-Z normal, unselectable, invisible to cursor, renders in Cycles)")
    else:
        print("SKIP .bimc import/ceiling/reload checks (set BMX_TEST_BIMC to enable)")

    # 2. +Z single-emitter + per-asset seed + height-variation vegetation check (placed clear of the house!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(60.0, 60.0, -0.5))
    tmp_lawn = bpy.context.active_object
    tmp_lawn.name = "BMX_Test_Lawn"
    tmp_lawn.scale = (4.0, 4.0, 0.4)
    bpy.ops.object.transform_apply(scale=True)
    tmp_obs = None
    if bmx_lib.find_asset_library() is not None:
        bpy.ops.mesh.primitive_cube_add(size=0.5, location=(60.8, 60.8, -0.2))
        tmp_obs = bpy.context.active_object
        tmp_obs.name = "BMX_Test_Rock"
        tmp_obs["bmx_grass_avoid"] = True

        n_layers, em_name = bmx_veg.scatter_vegetation(
            bpy.context,
            preset_id="01_suburban_lawn",
            target_objs=[tmp_lawn],
            avoid_margin=0.02,
        )
        emitters = [o for o in bpy.data.objects if o.name.startswith("BMX_Grass_Emitter_")]
        assert len(emitters) == 1, f"Expected exactly 1 emitter, got {[o.name for o in emitters]}"
        em_obj = emitters[0]
        assert em_obj.name == em_name
        assert all(p.normal.z > 0.99 for p in em_obj.data.polygons), "Emitter has non-+Z normals!"
        vg = em_obj.vertex_groups.get("BMX_Core")
        assert vg is not None, "Missing BMX_Core vertex group on single emitter!"
        weights = set()
        for v in em_obj.data.vertices:
            try:
                weights.add(round(vg.weight(v.index), 2))
            except RuntimeError:
                weights.add(0.0)
        assert 0.0 in weights and 1.0 in weights, f"Expected both 0.0 and 1.0 in BMX_Core weights, got {weights}"

        items = list(em_obj.gscatter.scatter_items)
        assert len(items) >= 7, f"Expected >=7 per-asset scatter items, got {len(items)}"
        dist_seeds, dn_seeds, s_rand_seeds, sn_seeds, rot_seeds = [], [], [], [], []
        for si in items:
            mod = next(m for m in si.obj.modifiers if m.type == "NODES")
            main_nt = mod.node_group.nodes["GScatter"].node_tree
            dist_nt = main_nt.nodes["DISTRIBUTION"].node_tree
            scale_nt = main_nt.nodes["SCALE"].node_tree
            rot_nt = main_nt.nodes["ROTATION"].node_tree

            def _get_inner_seed(grp):
                for inner in grp.node_tree.nodes:
                    if inner.bl_idname == "GeometryNodeGroup" and inner.name != "visualizer":
                        s_in = inner.inputs.get("Seed")
                        if s_in is not None:
                            return int(s_in.default_value)
                return None

            d0 = dist_nt.nodes.get("0_group")
            dist_seeds.append(_get_inner_seed(d0))
            d_mus = sorted([n for n in dist_nt.nodes if n.bl_idname == "GeometryNodeGroup"], key=lambda n: n.name)[1]
            dn_seeds.append(_get_inner_seed(d_mus))
            s0 = scale_nt.nodes.get("0_group")
            s_rand_seeds.append(_get_inner_seed(s0))
            s_mus = sorted([n for n in scale_nt.nodes if n.bl_idname == "GeometryNodeGroup"], key=lambda n: n.name)[2]
            sn_seeds.append(_get_inner_seed(s_mus))
            r2 = rot_nt.nodes.get("2_group")
            rot_seeds.append(_get_inner_seed(r2))
        for label, slist in (
            ("dist", dist_seeds),
            ("dist_musgrave", dn_seeds),
            ("scale_rand", s_rand_seeds),
            ("scale_musgrave", sn_seeds),
            ("rotation", rot_seeds),
        ):
            assert len(set(slist)) == len(items), f"Duplicate {label} seeds: {slist}"

        deps = bpy.context.evaluated_depsgraph_get()
        deps.update()
        si_objs = {si.obj.original for si in items}
        z_scales = []
        for inst in deps.object_instances:
            if inst.is_instance and inst.parent and inst.parent.original in si_objs:
                z_scales.append(inst.matrix_world.to_scale().z)
        z_arr = np.array(z_scales, dtype=np.float32)
        p10, p90 = float(np.percentile(z_arr, 10)), float(np.percentile(z_arr, 90))
        z_std = float(z_arr.std())
        ratio = p90 / max(p10, 1e-4)
        print(f"VEG CHECK: 1 emitter, {len(items)} per-asset layers, {len(z_scales)} instances, Z p10={p10:.3f} p90={p90:.3f} ratio={ratio:.2f} std={z_std:.3f}")
        assert ratio > 1.6 and z_std > 0.14, f"Insufficient grass height variation: ratio={ratio:.2f}, std={z_std:.3f}"

        for si in items:
            si.obj.hide_viewport = True
            si.obj.hide_render = True
        deps = bpy.context.evaluated_depsgraph_get()
        deps.update()
        rem = sum(
            1 for inst in deps.object_instances
            if inst.is_instance and inst.parent and inst.parent.original in si_objs and not inst.parent.original.hide_viewport
        )
        assert rem == 0, f"Expected 0 visible grass instances when all OpenScatter items hidden, got {rem}"
        print("VEG HIDE-ALL CHECK: PASSED (0 leftover instances)")

        bmx_veg.clear_vegetation(bpy.context)
        bpy.data.objects.remove(tmp_obs, do_unlink=True)
    else:
        tmp_col = bpy.data.collections.new("_BMX_Test_Mask")
        bpy.context.scene.collection.children.link(tmp_col)
        em_obj, em_area = bmx_veg._create_top_surface_emitter(tmp_lawn, tmp_col, [], grid_step=0.20, outer_inset=0.08)
        assert em_area > 10.0 and all(p.normal.z > 0.99 for p in em_obj.data.polygons)
        bpy.data.objects.remove(em_obj, do_unlink=True)
        bpy.data.collections.remove(tmp_col)
    bpy.data.objects.remove(tmp_lawn, do_unlink=True)

    # 3. Clean reload + scene operators check (when .bimc provided)
    if TEST_BIMC:
        if engon_native.is_engon_available():
            sp, act = bmx_archviz.spawn_interior_lights(bpy.context, strength_w=45.0, kelvin=3000)
            raw_area_lights = [o for o in bpy.data.collections.get("BMX_Interior_Lights", []).objects if o.type == "LIGHT"] if bpy.data.collections.get("BMX_Interior_Lights") else []
            assert len(raw_area_lights) == 0, f"Expected ZERO raw AREA lights, found {raw_area_lights}"
            assert sp == res["skipped_lights"], f"Expected {res['skipped_lights']} spawned Interniq lamps, got {sp}"
            assert act >= sp, f"Expected >= {sp} activated Interniq lamps, got {act}"
            print(f"ENGON-ONLY LIGHTS CHECK: spawned={sp} native Interniq lamp(s), activated={act}, raw AREA=0")
        else:
            print("SKIP engon native check (engon extension not installed)")

        count_before = len([o for o in bpy.data.objects if o.type == "MESH" and o.get("bmx_id") is not None])
        import_bim.import_bimc(bpy.context, TEST_BIMC, replace_existing=True)
        count_after = len([o for o in bpy.data.objects if o.type == "MESH" and o.get("bmx_id") is not None])
        print("RELOAD CHECK:", count_before, "->", count_after)
        assert count_before == count_after

        bpy.ops.bmx.cycles_setup()
        bpy.ops.bmx.setup_compositor()
        bpy.ops.bmx.add_portals()
        bpy.ops.bmx.add_arch_camera()
        assert sc.render.engine == "CYCLES" and sc.camera is not None

    # 4. Isolated Interniq live-emission Cycles test (verifies lights turn ON immediately with zero slider touch!)
    if engon_native.is_engon_available():
        _clear_scene()
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 8
        sc.render.resolution_x = 64
        sc.render.resolution_y = 64
        dark_w = bpy.data.worlds.new("BMX_Test_DarkWorld")
        dark_w.use_nodes = True
        bg = dark_w.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[1].default_value = 0.0
        sc.world = dark_w
        bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0.0, 0.0, 0.0))
        dfloor = bpy.context.active_object
        fmat = bpy.data.materials.new("BMX_Test_FloorMat")
        fmat.use_nodes = True
        fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.7, 0.7, 0.7, 1.0)
        dfloor.data.materials.append(fmat)
        cd = bpy.data.cameras.new("BMX_Test_Cam")
        co = bpy.data.objects.new("BMX_Test_Cam", cd)
        sc.collection.objects.link(co)
        co.location = (0.0, -2.5, 1.2)
        co.rotation_euler = Vector((0.0, 2.5, -0.2)).to_track_quat("-Z", "Y").to_euler()
        sc.camera = co

        roots = engon_native.spawn_engon_asset(bpy.context, engon_native.DEFAULT_CEILING_LAMP_ID, location=(0.0, 0.0, 2.0))
        assert roots and all(r.library is None for r in roots), f"Expected local scene roots only, got {roots}"
        linked_meshes = [o for o in bpy.data.objects if o.library is not None and "iq_Lamp_Ceiling-closed-circular-basic" in o.name and o.type == "MESH"]
        for lm in linked_meshes:
            assert lm.location.length < 1e-4, f"Linked library mesh was moved to {lm.location}!"

        act_cnt = engon_native.set_interniq_light_props(roots, strength=80.0, kelvin=3000)
        assert act_cnt >= 1, f"Expected >=1 activated Interniq object, got {act_cnt}"
        assert abs(float(roots[0].get("pq_light_strength", 0.0)) - 80.0) < 1e-3

        tmp_exr = os.path.join(os.environ.get("TEMP", "/tmp"), "bmx_test_iq_light.exr")
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.filepath = tmp_exr
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(tmp_exr, check_existing=False)
        arr = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
        bpy.data.images.remove(img)
        mean_rgb = arr.mean(axis=0)
        max_val = float(arr.max())
        print(f"INTERNIQ CYCLES LIVE-EMISSION CHECK: mean={mean_rgb.round(4)} max={max_val:.2f}")
        assert float(mean_rgb.mean()) > 0.02 and max_val > 1.0, (
            f"Interniq lamp stayed dark! mean={mean_rgb}, max={max_val}"
        )
    else:
        print("SKIP Interniq live-emission check (engon extension not installed)")

    bimolex.unregister()
    print("ALL BIMOLEX TESTS PASSED!")


if __name__ == "__main__":
    run()
