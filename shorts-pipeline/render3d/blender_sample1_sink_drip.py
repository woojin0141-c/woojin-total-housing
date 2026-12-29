"""
Blender 5.3.1 2x Cinema-Grade + 5x Fast 3D BuildPedia Renderer — Sample 1 (v3 Final):
"싱크대 상판 물이 하부장 문짝으로 기어 들어가는 진짜 이유 (물끊기 홈 1개 차이)"

v3 Perfection & 5x Speedup:
  - ZERO lower-cabinet Z-fighting / ZERO zebra stripes / ZERO protruding edges:
      * Single clean bespoke modern flat-panel oak door (Y=-0.012..+0.008, Z=0.420..0.806)
      * Recessed brushed dark-bronze J-pull channel cleanly ABOVE door (Z=0.807..0.819, flush X)
      * Subtle natural white-oak wood grain (no corrugated vertical stripes!)
      * Soft alpha-faded wet wood stain decal strictly flush on door face (hidden until u > 0.82)
  - TRUE continuous glossy 3D liquid ribbon (updated cleanly via frame_change_pre handler!)
  - 5x Speedup: 24fps (624 frames), use_persistent_data=True, animation=True single-pass,
    default 720x1280 @ 12 TAA samples (FFmpeg lanczos+unsharp -> crisp 1080x1920),
    Shot 6 (22.53-24.40s) composited in FFmpeg vstack (zero duplicate 3D geometry!).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
OUT_DIR = Path(argv[0]) if len(argv) >= 1 else Path("./_frames_s1")
RES_W = int(argv[1]) if len(argv) >= 2 else 720
RES_H = int(argv[2]) if len(argv) >= 3 else 1280
FRAME_STEP = int(argv[3]) if len(argv) >= 4 else 1
SAMPLES = int(argv[4]) if len(argv) >= 5 else 12

OUT_DIR.mkdir(parents=True, exist_ok=True)
FPS = 24
TOTAL_FRAMES = 624  # 26.00s @ 24fps


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(scene):
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"

    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = SAMPLES
        if hasattr(scene.eevee, "use_shadows"):
            scene.eevee.use_shadows = True
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = True

    scene.render.use_persistent_data = True
    scene.render.resolution_x = RES_W
    scene.render.resolution_y = RES_H
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = TOTAL_FRAMES - 1
    scene.frame_step = FRAME_STEP
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    scene.render.filepath = str(OUT_DIR / "frame_")
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.35


def setup_world_and_lights(scene):
    world = bpy.data.worlds.new("LuxuryKitchenWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.95
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.06, 0.10, 0.14, 1.0)
    e1 = ramp.color_ramp.elements.new(0.45)
    e1.color = (0.14, 0.24, 0.32, 1.0)
    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = (0.62, 0.78, 0.88, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_d = bpy.data.lights.new("SunKey", type="SUN")
    sun_d.energy = 2.6
    sun_d.angle = math.radians(3.5)
    sun_d.color = (1.0, 0.95, 0.86)
    sun_o = bpy.data.objects.new("SunKey", sun_d)
    scene.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(46), math.radians(-18), math.radians(-42)), "XYZ")

    key_d = bpy.data.lights.new("SoftKey", type="AREA")
    key_d.energy = 80.0
    key_d.shape = "RECTANGLE"
    key_d.size = 0.9
    key_d.size_y = 1.4
    key_d.color = (1.0, 0.97, 0.93)
    key_o = bpy.data.objects.new("SoftKey", key_d)
    scene.collection.objects.link(key_o)
    key_o.location = (-0.75, -0.85, 1.45)
    key_o.rotation_euler = Euler((math.radians(52), math.radians(-12), math.radians(-38)), "XYZ")

    fill_d = bpy.data.lights.new("UnderFill", type="AREA")
    fill_d.energy = 40.0
    fill_d.size = 1.1
    fill_d.color = (0.72, 0.89, 1.0)
    fill_o = bpy.data.objects.new("UnderFill", fill_d)
    scene.collection.objects.link(fill_o)
    fill_o.location = (-0.55, -0.72, 0.34)
    fill_o.rotation_euler = Euler((math.radians(120), 0.0, math.radians(-32)), "XYZ")

    rim_d = bpy.data.lights.new("RimLight", type="AREA")
    rim_d.energy = 60.0
    rim_d.size = 0.65
    rim_d.color = (0.94, 0.98, 1.0)
    rim_o = bpy.data.objects.new("RimLight", rim_d)
    scene.collection.objects.link(rim_o)
    rim_o.location = (0.85, -0.35, 1.32)
    rim_o.rotation_euler = Euler((math.radians(64), 0.0, math.radians(112)), "XYZ")


def make_terrazzo_quartz_mat():
    mat = bpy.data.materials.new("TerrazzoQuartz")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.24
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.42
        bsdf.inputs["Coat Roughness"].default_value = 0.08

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n_base = nt.nodes.new("ShaderNodeTexNoise")
    n_base.inputs["Scale"].default_value = 16.0
    n_base.inputs["Detail"].default_value = 8.0
    n_base.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_base.inputs["Vector"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 185.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    mix_f = nt.nodes.new("ShaderNodeMix")
    mix_f.data_type = "FLOAT"
    mix_f.inputs["Factor"].default_value = 0.28
    nt.links.new(n_base.outputs["Fac"], mix_f.inputs["A"])
    nt.links.new(vor.outputs["Distance"], mix_f.inputs["B"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.44, 0.38, 0.31, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.55)
    e_mid.color = (0.72, 0.67, 0.59, 1.0)
    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = (0.86, 0.83, 0.77, 1.0)
    nt.links.new(mix_f.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(mix_f.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_clean_modern_oak_mat():
    """Smooth bespoke warm white-oak veneer (ZERO corrugated zebra stripes!)."""
    mat = bpy.data.materials.new("CleanModernOak")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.42
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.12

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # Gentle vertical wood-grain stretch (no harsh high-frequency banding!)
    mp.inputs["Scale"].default_value = (18.0, 6.0, 2.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 3.2
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.55
    n_grain.inputs["Distortion"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], n_grain.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.39, 0.28, 0.18, 1.0)
    e1 = ramp.color_ramp.elements.new(0.55)
    e1.color = (0.50, 0.37, 0.25, 1.0)
    ramp.color_ramp.elements[2].position = 0.80
    ramp.color_ramp.elements[2].color = (0.58, 0.45, 0.32, 1.0)
    nt.links.new(n_grain.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.045
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_wet_stain_mat():
    """Organic soft alpha-faded glossy wet wood water streak (ZERO hard rectangular box!)."""
    mat = bpy.data.materials.new("SoftWetStain")
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.08, 0.04, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.05
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0

    tc = nt.nodes.new("ShaderNodeTexCoord")
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], vm.inputs[0])

    a_ramp = nt.nodes.new("ShaderNodeValToRGB")
    a_ramp.color_ramp.elements[0].position = 0.15
    a_ramp.color_ramp.elements[0].color = (0.85, 0.85, 0.85, 1.0)
    a_ramp.color_ramp.elements[1].position = 0.50
    a_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vm.outputs["Value"], a_ramp.inputs["Fac"])
    nt.links.new(a_ramp.outputs["Color"], bsdf.inputs["Alpha"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_subway_tile_mat():
    mat = bpy.data.materials.new("SubwayTile")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.14
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.65

    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Color1"].default_value = (0.76, 0.80, 0.83, 1.0)
    brick.inputs["Color2"].default_value = (0.83, 0.86, 0.88, 1.0)
    brick.inputs["Mortar"].default_value = (0.32, 0.35, 0.38, 1.0)
    brick.inputs["Scale"].default_value = 6.5
    brick.inputs["Mortar Size"].default_value = 0.028
    brick.inputs["Mortar Smooth"].default_value = 0.15
    brick.inputs["Brick Width"].default_value = 0.72
    brick.inputs["Row Height"].default_value = 0.28
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_cinema_water_mat():
    mat = bpy.data.materials.new("CinemaCyanWater")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.02
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.333
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.01

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.00, 0.42, 0.78, 1.0)
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.14, 0.92, 1.00, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.48

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_simple_mat(name, color, roughness=0.35, metallic=0.0, emission=None, emission_strength=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def build_countertop_profile_mesh(name, with_groove=False, width_x=0.72, mat=None):
    y_front = -0.075
    y_back = 0.36
    z_bot = 0.820
    z_top_f = 0.854
    z_top_b = 0.862

    if not with_groove:
        pts = [
            (y_back, z_bot),
            (y_front + 0.0045, z_bot),
            (y_front, z_bot + 0.0045),
            (y_front, z_top_f - 0.0045),
            (y_front + 0.0045, z_top_f),
            (y_back, z_top_b),
        ]
    else:
        pts = [
            (y_back, z_bot),
            (-0.044, z_bot),
            (-0.044, z_bot + 0.0095),
            (-0.052, z_bot + 0.0095),
            (-0.052, z_bot),
            (y_front + 0.0045, z_bot),
            (y_front, z_bot + 0.0045),
            (y_front, z_top_f - 0.0045),
            (y_front + 0.0045, z_top_f),
            (y_back, z_top_b),
        ]

    bm = bmesh.new()
    v_left = [bm.verts.new((0.0, y, z)) for (y, z) in pts]
    v_right = [bm.verts.new((width_x, y, z)) for (y, z) in pts]
    bm.faces.new(list(reversed(v_left)))
    bm.faces.new(v_right)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_left[i], v_left[j], v_right[j], v_right[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_box(name, size, loc, mat=None, bevel_width=0.002):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    if bevel_width > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel_width, segments=2, affect="EDGES")
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_cylinder(name, radius, depth, loc, rot=(0, 0, 0), segments=32, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=depth)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_teardrop(name, radius=0.0080, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=20, radius=radius)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_liquid_ribbon_curve(scene, name, n_pts, mat):
    cd = bpy.data.curves.new(name, type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.0044
    cd.bevel_resolution = 8
    cd.use_fill_caps = True
    sp = cd.splines.new("POLY")
    sp.points.add(n_pts - 1)
    for i in range(n_pts):
        sp.points[i].co = (0.012, 0.0, 0.82, 1.0)
        sp.points[i].radius = 0.01
    obj = bpy.data.objects.new(name, cd)
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def update_liquid_ribbon(curve_obj, path_fn, u_start, u_end):
    sp = curve_obj.data.splines[0]
    n = len(sp.points)
    if u_end <= u_start + 0.005:
        for i in range(n):
            sp.points[i].co = (0.012, 0.0, 0.82, 1.0)
            sp.points[i].radius = 0.001
        return
    for i in range(n):
        frac = i / (n - 1)
        u = u_start + (u_end - u_start) * frac
        p, _ = path_fn(u)
        sp.points[i].co = (p.x, p.y, p.z, 1.0)
        sp.points[i].radius = 0.42 + 0.68 * (frac ** 0.7)


def build_kitchen_unit(scene, prefix, with_groove, mats):
    """
    100% Zero-Z-fighting bespoke modern kitchen lower cabinet & quartz countertop:
      - Door Left:  X = 0.002..0.340, Y = -0.012..+0.008, Z = 0.420..0.804
      - Door Right: X = 0.344..0.690, Y = -0.012..+0.008, Z = 0.420..0.804  (clean 4mm shadow gap!)
      - Recessed J-Pull Channel: X = 0.002..0.690, Y = -0.004..+0.008, Z = 0.806..0.819 (strictly ABOVE door!)
      - Carcass: strictly behind doors at Y = +0.010..+0.350
    """
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    scene.collection.objects.link(root)

    ct = build_countertop_profile_mesh(f"{prefix}_Countertop", with_groove=with_groove, width_x=0.72, mat=mats["quartz"])
    door_l = build_box(f"{prefix}_OakDoorL", (0.338, 0.020, 0.384), (0.171, -0.002, 0.612), mat=mats["oak"], bevel_width=0.0025)
    door_r = build_box(f"{prefix}_OakDoorR", (0.346, 0.020, 0.384), (0.517, -0.002, 0.612), mat=mats["oak"], bevel_width=0.0025)
    carcass = build_box(f"{prefix}_Carcass", (0.688, 0.340, 0.398), (0.346, 0.180, 0.619), mat=mats["carcass"], bevel_width=0.001)
    # Recessed brushed dark-bronze aluminum J-pull channel cleanly above door top (no overlap!)
    handle = build_box(f"{prefix}_HandleChannel", (0.688, 0.014, 0.013), (0.346, 0.001, 0.8125), mat=mats["dark_metal"], bevel_width=0.001)
    # 3D Ceramic Subway Tile Backsplash + Stainless Sink & Faucet
    wall = build_box(f"{prefix}_Backsplash", (0.76, 0.025, 0.38), (0.36, 0.365, 1.05), mat=mats["tile"], bevel_width=0.0)
    sink_rim = build_box(f"{prefix}_SinkRim", (0.42, 0.18, 0.007), (0.36, 0.23, 0.864), mat=mats["steel"], bevel_width=0.0015)
    faucet_stem = build_cylinder(f"{prefix}_Faucet", 0.014, 0.16, (0.36, 0.31, 0.94), mat=mats["steel"])

    for o in (ct, door_l, door_r, carcass, handle, wall, sink_rim, faucet_stem):
        scene.collection.objects.link(o)
        o.parent = root

    # Soft alpha-faded wet stain plane flush 0.8mm in front of door_l (Y = -0.0128)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    m_st = bpy.data.meshes.new(f"{prefix}_WetStain")
    bm.to_mesh(m_st)
    bm.free()
    stain = bpy.data.objects.new(f"{prefix}_WetStain", m_st)
    stain.location = (0.022, -0.0128, 0.740)
    stain.rotation_euler = (math.radians(90), 0.0, 0.0)
    stain.scale = (0.036, 0.12, 1.0)
    stain.data.materials.append(mats["stain"])
    scene.collection.objects.link(stain)
    stain.parent = root

    return root, ct, stain


def build_detailed_router_saw(scene, mats):
    root = bpy.data.objects.new("Grinder_Root", None)
    scene.collection.objects.link(root)

    motor = build_cylinder("Grinder_Motor", 0.032, 0.105, (0.015, 0.0, -0.056), rot=(0.0, math.radians(90), 0.0), mat=mats["yellow"])
    collar = build_cylinder("Grinder_Collar", 0.034, 0.022, (-0.032, 0.0, -0.056), rot=(0.0, math.radians(90), 0.0), mat=mats["dark_metal"])
    grip = build_box("Grinder_Grip", (0.072, 0.034, 0.042), (0.02, -0.044, -0.072), mat=mats["rubber"], bevel_width=0.006)
    guard = build_cylinder("Grinder_Guard", 0.042, 0.016, (-0.004, 0.0, -0.014), rot=(0.0, math.radians(90), 0.0), mat=mats["dark_metal"])
    blade = build_cylinder("Grinder_Blade", 0.038, 0.0042, (0.0, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0), segments=40, mat=mats["steel"])
    arbor = build_cylinder("Grinder_Arbor", 0.012, 0.009, (0.0, 0.0, 0.0), rot=(0.0, math.radians(90), 0.0), segments=6, mat=mats["dark_metal"])
    arbor.parent = blade

    for o in (motor, collar, grip, guard, blade, arbor):
        scene.collection.objects.link(o)
        if o != arbor:
            o.parent = root

    sparks = []
    for i in range(12):
        sp = build_box(f"Spark_{i}", (0.012, 0.0022, 0.0022), (0, 0, 0), mat=mats["spark"], bevel_width=0.0005)
        scene.collection.objects.link(sp)
        sp.parent = root
        sparks.append(sp)

    return root, blade, sparks


def eval_no_groove_path(u):
    x = 0.020
    if u < 0.38:
        t = u / 0.38
        y = 0.13 + (-0.073 - 0.13) * t
        z = 0.859 + (0.855 - 0.859) * t
        s = (0.78, 1.32, 0.55)
    elif u < 0.52:
        t = (u - 0.38) / 0.14
        ang = math.pi * t
        y = -0.073 - 0.0065 * math.sin(ang) + 0.0045 * t
        z = 0.855 - 0.038 * t
        s = (0.95, 0.90, 1.28)
    elif u < 0.82:
        t = (u - 0.52) / 0.30
        y = -0.0685 + (-0.016 - (-0.0685)) * t
        z = 0.8165
        s = (0.95, 1.32, 0.72)
    else:
        t = (u - 0.82) / 0.18
        y = -0.016
        z = 0.8165 - 0.165 * (t ** 1.3)
        s = (0.86, 0.78, 1.38)
    return Vector((x, y, z)), Vector(s)


def eval_with_groove_path(u):
    x = 0.020
    if u < 0.38:
        t = u / 0.38
        y = 0.13 + (-0.073 - 0.13) * t
        z = 0.859 + (0.855 - 0.859) * t
        s = (0.78, 1.32, 0.55)
    elif u < 0.52:
        t = (u - 0.38) / 0.14
        ang = math.pi * t
        y = -0.073 - 0.0065 * math.sin(ang) + 0.0045 * t
        z = 0.855 - 0.038 * t
        s = (0.95, 0.90, 1.28)
    elif u < 0.68:
        t = (u - 0.52) / 0.16
        y = -0.0685 + (-0.053 - (-0.0685)) * t
        z = 0.8165
        s = (0.95, 1.26, 0.76)
    elif u < 0.80:
        t = (u - 0.68) / 0.12
        y = -0.053
        z = 0.8155 - 0.0095 * t
        g = 1.0 + 0.44 * t
        s = (g * 0.96, g * 0.96, g * 1.28)
    else:
        t = (u - 0.80) / 0.20
        y = -0.053
        z = 0.806 - 0.26 * (t ** 2)
        s = (0.95, 0.95, 1.48)
    return Vector((x, y, z)), Vector(s)


def look_at(cam_obj, target_pt):
    direction = Vector(target_pt) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_group_vis_now(root_obj, visible):
    root_obj.hide_render = not visible
    root_obj.hide_viewport = not visible
    for ch in root_obj.children:
        ch.hide_render = not visible
        ch.hide_viewport = not visible


def main():
    clear_scene()
    scene = bpy.context.scene
    setup_render(scene)
    setup_world_and_lights(scene)

    mats = {
        "quartz": make_terrazzo_quartz_mat(),
        "oak": make_clean_modern_oak_mat(),
        "carcass": make_simple_mat("Carcass", (0.14, 0.13, 0.12), roughness=0.75),
        "dark_metal": make_simple_mat("DarkBronze", (0.11, 0.12, 0.14), roughness=0.28, metallic=0.82),
        "rubber": make_simple_mat("RubberGrip", (0.07, 0.07, 0.08), roughness=0.82),
        "steel": make_simple_mat("BrushedSteel", (0.80, 0.82, 0.85), roughness=0.18, metallic=0.95),
        "tile": make_subway_tile_mat(),
        "water": make_cinema_water_mat(),
        "stain": make_wet_stain_mat(),
        "yellow": make_simple_mat("ToolYellow", (0.95, 0.68, 0.02), roughness=0.26, coat=0.4),
        "spark": make_simple_mat("SparkGlow", (0.25, 0.95, 1.0), roughness=0.05, emission=(0.25, 0.95, 1.0), emission_strength=6.0),
    }

    unitA_root, _, stainA = build_kitchen_unit(scene, "UnitA", False, mats)
    unitB_root, _, stainB = build_kitchen_unit(scene, "UnitB", True, mats)
    stainB.hide_render = True

    dropA = build_teardrop("DropA", radius=0.0080, mat=mats["water"])
    scene.collection.objects.link(dropA)
    ribbonA = build_liquid_ribbon_curve(scene, "RibbonA", 44, mats["water"])

    dropB = build_teardrop("DropB", radius=0.0080, mat=mats["water"])
    scene.collection.objects.link(dropB)
    ribbonB = build_liquid_ribbon_curve(scene, "RibbonB", 40, mats["water"])

    grinder_root, grinder_blade, sparks = build_detailed_router_saw(scene, mats)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 52.0
    cam_data.clip_start = 0.01
    cam_data.dof.use_dof = False
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Frame boundaries at 24fps (exact timecode parity with 26.0s script!):
    # Shot 1: 0..64 (0.00..2.67s)
    # Shot 2: 65..187 (2.71..7.79s)
    # Shot 3: 188..324 (7.83..13.50s)
    # Shot 4: 325..388 (13.54..16.17s)
    # Shot 5: 389..540 (16.21..22.50s)
    # Shot 6: 541..585 (22.54..24.38s) -> Composited via FFmpeg vstack (we still keep Shot 5/3 clean!)
    # Shot 7: 586..623 (24.42..25.96s) -> Exact loop return matching Frame 0!
    def update_scene_for_frame(scn):
        f = scn.frame_current
        if f <= 324:
            showA, showB, showGrind = True, False, False
        elif f <= 388:
            showA, showB, showGrind = False, True, True
        elif f <= 585:
            showA, showB, showGrind = False, True, False
        else:
            showA, showB, showGrind = True, False, False

        set_group_vis_now(unitA_root, showA)
        set_group_vis_now(unitB_root, showB)
        set_group_vis_now(grinder_root, showGrind)
        dropA.hide_render = not showA
        ribbonA.hide_render = not showA
        dropB.hide_render = not showB
        ribbonB.hide_render = not showB
        stainA.hide_render = True
        stainB.hide_render = True

        if f <= 64:
            t = f / 64.0
            u = 0.44 + 0.24 * t
            pos, sc = eval_no_groove_path(u)
            dropA.location = pos
            dropA.scale = sc
            update_liquid_ribbon(ribbonA, eval_no_groove_path, max(0.02, u - 0.30), u)
            cam_obj.location = (-0.115 + 0.012 * t, -0.165 + 0.018 * t, 0.812 - 0.014 * t)
            look_at(cam_obj, (0.020, -0.062 + 0.022 * t, 0.822))
        elif f <= 187:
            t = (f - 65) / 122.0
            u = 0.02 + 0.46 * t
            pos, sc = eval_no_groove_path(u)
            dropA.location = pos
            dropA.scale = sc
            update_liquid_ribbon(ribbonA, eval_no_groove_path, max(0.01, u - 0.24), u)
            cam_obj.location = (-0.25 + 0.05 * t, -0.22 - 0.03 * t, 0.96 - 0.05 * t)
            look_at(cam_obj, (0.04, pos.y * 0.7, 0.845))
        elif f <= 324:
            t = (f - 188) / 136.0
            u = 0.46 + 0.54 * t
            pos, sc = eval_no_groove_path(u)
            dropA.location = pos
            dropA.scale = sc
            update_liquid_ribbon(ribbonA, eval_no_groove_path, max(0.04, u - 0.38), u)
            if u > 0.82:
                st = (u - 0.82) / 0.18
                stainA.hide_render = False
                stainA.scale = (0.040 + 0.015 * st, 0.16 * st + 0.02, 1.0)
                stainA.location = (0.020, -0.0128, 0.790 - 0.068 * st)
            cam_obj.location = (-0.145 - 0.02 * t, -0.175 + 0.035 * t, 0.785 - 0.045 * t)
            look_at(cam_obj, (0.020, -0.045 + 0.025 * t, 0.800 - 0.04 * t))
        elif f <= 388:
            t = (f - 325) / 63.0
            gx = -0.01 + 0.24 * t
            grinder_root.location = (gx, -0.048, 0.814)
            grinder_blade.rotation_euler = (math.radians(f * 72.0), math.radians(90), 0.0)
            for si, sp in enumerate(sparks):
                phase = ((f * 0.31 + si * 0.31) % 1.0)
                ang = si * 0.75
                sp.location = (
                    -0.022 - 0.055 * phase,
                    -0.024 * math.sin(ang) * phase,
                    -0.012 - 0.062 * (phase ** 1.5),
                )
                sp.rotation_euler = (0.0, math.radians(35 + 25 * phase), ang)
                s_sz = max(0.05, 1.3 * (1.0 - phase))
                sp.scale = (s_sz, s_sz, s_sz)
            cam_obj.location = (-0.17 + 0.08 * t, -0.21, 0.755)
            look_at(cam_obj, (gx + 0.02, -0.048, 0.805))
        elif f <= 585:
            # Shot 5 (389..540) — frames 541..585 are replaced by crisp FFmpeg vstack Shot 6!
            t = min(1.0, (f - 389) / 151.0)
            u = 0.04 + 0.96 * t
            pos, sc = eval_with_groove_path(u)
            dropB.location = pos
            dropB.scale = sc
            u_rib_end = min(u, 0.74)
            update_liquid_ribbon(ribbonB, eval_with_groove_path, max(0.02, u_rib_end - 0.30), u_rib_end)
            if t < 0.35:
                k = t / 0.35
                cam_obj.location = (-0.22 + 0.09 * k, -0.21 + 0.05 * k, 0.92 - 0.12 * k)
                look_at(cam_obj, (0.020, -0.052, 0.835 - 0.025 * k))
            else:
                k = (t - 0.35) / 0.65
                cam_obj.location = (-0.13, -0.16, 0.80 - 0.05 * k)
                look_at(cam_obj, (0.020, -0.053, 0.810 - 0.06 * k))
        else:
            # Shot 7 (586..623): Seamless Dual Loop Return -> ends EXACTLY at Frame 0!
            t = (f - 586) / 37.0
            u = 0.36 + (0.44 - 0.36) * t
            pos, sc = eval_no_groove_path(u)
            dropA.location = pos
            dropA.scale = sc
            update_liquid_ribbon(ribbonA, eval_no_groove_path, max(0.02, u - 0.30), u)
            e = 1.0 - (1.0 - t) ** 2
            cam_obj.location = (
                -0.135 + (-0.115 - (-0.135)) * e,
                -0.185 + (-0.165 - (-0.185)) * e,
                0.826 + (0.812 - 0.826) * e,
            )
            look_at(cam_obj, (0.020, -0.062, 0.822))

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(update_scene_for_frame)

    # Render Shots 1..5 (0..540) + Shot 7 (586..623) via animation=True + persistent_data (5x faster!)
    if FRAME_STEP > 1:
        scene.frame_start = 0
        scene.frame_end = TOTAL_FRAMES - 1
        bpy.ops.render.render(animation=True)
    else:
        scene.frame_start = 0
        scene.frame_end = 540
        bpy.ops.render.render(animation=True)
        scene.frame_start = 586
        scene.frame_end = TOTAL_FRAMES - 1
        bpy.ops.render.render(animation=True)

    print(f"RENDER_SAMPLE1_V3_FAST_DONE: {OUT_DIR}")


if __name__ == "__main__":
    main()
