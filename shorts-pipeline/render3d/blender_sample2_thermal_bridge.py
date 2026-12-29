"""
Blender 5.3.1 2x Cinema-Grade + 5x Fast 3D BuildPedia Renderer — Sample 2 (v3 Final):
"단열재 붙였는데 아파트 모서리만 곰팡이 피는 진짜 이유 (열교 꺾임 단열 차이)"

v3 Perfection & 5x Speedup:
  - 24fps (624 frames), use_persistent_data=True, animation=True via frame_change_pre handler
  - Default 720x1280 @ 12 TAA samples (FFmpeg lanczos+unsharp -> crisp 1080x1920)
  - Shot 6 (22.54..24.38s) composited via crisp FFmpeg vstack (Top: Shot 3 cold+mold vs Bottom: Shot 5 30cm return blocked+spotless -> ZERO floor-slab occlusion!)
  - Multi-layer architectural cutaway (concrete + rebar + pink IsoPink + gypsum + silk wallpaper + oak planks + white baseboard) + elevated 3D ice-blue arrows + organic alpha-faded mold!
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
OUT_DIR = Path(argv[0]) if len(argv) >= 1 else Path("./_frames_s2")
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
    scene.view_settings.exposure = -0.30


def setup_world_and_lights(scene):
    world = bpy.data.worlds.new("ArchitecturalStudio")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.88
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.04, 0.07, 0.12, 1.0)
    e1 = ramp.color_ramp.elements.new(0.45)
    e1.color = (0.09, 0.15, 0.24, 1.0)
    ramp.color_ramp.elements[2].position = 0.90
    ramp.color_ramp.elements[2].color = (0.36, 0.50, 0.65, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_d = bpy.data.lights.new("SunKey", type="SUN")
    sun_d.energy = 2.6
    sun_d.angle = math.radians(4.0)
    sun_d.color = (1.0, 0.95, 0.88)
    sun_o = bpy.data.objects.new("SunKey", sun_d)
    scene.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(44), math.radians(22), math.radians(38)), "XYZ")

    key_d = bpy.data.lights.new("WarmIndoorKey", type="AREA")
    key_d.energy = 115.0
    key_d.size = 1.4
    key_d.color = (1.0, 0.94, 0.85)
    key_o = bpy.data.objects.new("WarmIndoorKey", key_d)
    scene.collection.objects.link(key_o)
    key_o.location = (0.85, -0.85, 1.55)
    key_o.rotation_euler = Euler((math.radians(48), math.radians(16), math.radians(42)), "XYZ")

    cool_d = bpy.data.lights.new("WinterRim", type="AREA")
    cool_d.energy = 90.0
    cool_d.size = 1.2
    cool_d.color = (0.52, 0.82, 1.0)
    cool_o = bpy.data.objects.new("WinterRim", cool_d)
    scene.collection.objects.link(cool_o)
    cool_o.location = (-0.75, 0.70, 1.15)
    cool_o.rotation_euler = Euler((math.radians(52), 0.0, math.radians(-135)), "XYZ")


def make_concrete_mat():
    mat = bpy.data.materials.new("ArchitecturalConcrete")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.82
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 28.0
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.7
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.22, 0.24, 0.27, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.44, 0.46, 0.49, 1.0)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_plank_floor_mat():
    mat = bpy.data.materials.new("OakPlankFloor")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.34
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.25
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.35
    brick.inputs["Color1"].default_value = (0.44, 0.28, 0.16, 1.0)
    brick.inputs["Color2"].default_value = (0.56, 0.38, 0.23, 1.0)
    brick.inputs["Mortar"].default_value = (0.18, 0.11, 0.06, 1.0)
    brick.inputs["Scale"].default_value = 7.5
    brick.inputs["Mortar Size"].default_value = 0.014
    brick.inputs["Brick Width"].default_value = 1.4
    brick.inputs["Row Height"].default_value = 0.24
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_isopink_mat(bright=False):
    mat = bpy.data.materials.new("IsoPinkFoam" + ("Bright" if bright else ""))
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.52
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 140.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    c = (0.98, 0.36, 0.50, 1.0) if bright else (0.94, 0.42, 0.54, 1.0)
    bsdf.inputs["Base Color"].default_value = c
    if bright and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.98, 0.28, 0.44, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.30
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_silk_wallpaper_mat():
    mat = bpy.data.materials.new("SilkWallpaper")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.88, 0.85, 0.79, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 210.0
    n.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_mold_patch_mat():
    mat = bpy.data.materials.new("OrganicMoldPatch")
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.88
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], vm.inputs[0])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 14.0
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    math_sub = nt.nodes.new("ShaderNodeMath")
    math_sub.operation = "SUBTRACT"
    nt.links.new(n.outputs["Fac"], math_sub.inputs[0])
    math_mul = nt.nodes.new("ShaderNodeMath")
    math_mul.operation = "MULTIPLY"
    math_mul.inputs[1].default_value = 1.45
    nt.links.new(vm.outputs["Value"], math_mul.inputs[0])
    nt.links.new(math_mul.outputs["Value"], math_sub.inputs[1])
    c_ramp = nt.nodes.new("ShaderNodeValToRGB")
    c_ramp.color_ramp.elements[0].position = 0.15
    c_ramp.color_ramp.elements[0].color = (0.14, 0.22, 0.24, 1.0)
    c_ramp.color_ramp.elements[1].position = 0.55
    c_ramp.color_ramp.elements[1].color = (0.02, 0.04, 0.03, 1.0)
    nt.links.new(math_sub.outputs["Value"], c_ramp.inputs["Fac"])
    nt.links.new(c_ramp.outputs["Color"], bsdf.inputs["Base Color"])
    a_ramp = nt.nodes.new("ShaderNodeValToRGB")
    a_ramp.color_ramp.elements[0].position = 0.05
    a_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    a_ramp.color_ramp.elements[1].position = 0.36
    a_ramp.color_ramp.elements[1].color = (0.92, 0.92, 0.92, 1.0)
    nt.links.new(math_sub.outputs["Value"], a_ramp.inputs["Fac"])
    nt.links.new(a_ramp.outputs["Color"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_simple_mat(name, color, roughness=0.4, metallic=0.0, emission=None, emission_strength=0.0, coat=0.0):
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


def build_cylinder(name, radius, depth, loc, rot=(0, 0, 0), segments=20, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=depth)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_cone_arrow(name, radius=0.015, depth=0.036, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=radius, radius2=0.001, depth=depth)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_sphere(name, radius=0.010, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=radius)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    for p in obj.data.polygons:
        p.use_smooth = True
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_thermal_ribbon(scene, name, n_pts, mat, depth=0.009):
    cd = bpy.data.curves.new(name, type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = depth
    cd.bevel_resolution = 6
    cd.use_fill_caps = True
    sp = cd.splines.new("POLY")
    sp.points.add(n_pts - 1)
    for i in range(n_pts):
        sp.points[i].co = (0, 0, 0.35, 1.0)
        sp.points[i].radius = 0.01
    obj = bpy.data.objects.new(name, cd)
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def eval_cold_path(u, blocked=False, lane=0):
    z_top = 0.415 - lane * 0.025
    if u < 0.32:
        t = u / 0.32
        x = -0.11 + 0.03 * t
        y = 0.29 - 0.12 * t
        z = z_top
    elif u < 0.58:
        t = (u - 0.32) / 0.26
        x = -0.08 + 0.005 * math.sin(t * math.pi)
        y = 0.17 - 0.17 * t
        z = z_top
    else:
        t = (u - 0.58) / 0.42
        if not blocked:
            x = -0.08 + 0.105 * t
            y = 0.00 + 0.072 * math.sin(t * math.pi * 0.65)
            z = z_top - 0.20 * (t ** 1.2)
        else:
            if t < 0.42:
                k = t / 0.42
                x = -0.08 + 0.056 * k
                y = 0.00 - 0.02 * k
                z = z_top
            else:
                k = (t - 0.42) / 0.58
                x = -0.024 - 0.11 * k
                y = -0.02 - 0.08 * k
                z = z_top + 0.03 * math.sin(k * math.pi)
    return Vector((x, y, z))


def update_thermal_ribbon_and_arrow(ribbon_obj, arrow_obj, u_end, blocked, lane=0):
    sp = ribbon_obj.data.splines[0]
    n = len(sp.points)
    u_start = max(0.0, u_end - 0.42)
    for i in range(n):
        frac = i / (n - 1)
        u = u_start + (u_end - u_start) * frac
        p = eval_cold_path(u, blocked=blocked, lane=lane)
        sp.points[i].co = (p.x, p.y, p.z, 1.0)
        sp.points[i].radius = 0.35 + 0.75 * frac
    p_tip = eval_cold_path(u_end, blocked=blocked, lane=lane)
    p_prev = eval_cold_path(max(0.0, u_end - 0.025), blocked=blocked, lane=lane)
    arrow_obj.location = p_tip
    d = p_tip - p_prev
    if d.length > 1e-5:
        arrow_obj.rotation_euler = d.to_track_quat("Z", "Y").to_euler()


def build_corner_diorama(scene, prefix, has_return_insul, mats):
    root = bpy.data.objects.new(f"{prefix}_Root", None)
    scene.collection.objects.link(root)

    wall_h = 0.36
    zc = wall_h * 0.5 + 0.04

    ext_conc = build_box(f"{prefix}_ExtConcrete", (0.70, 0.12, wall_h), (0.21, 0.22, zc), mat=mats["concrete"])
    side_conc = build_box(f"{prefix}_SideConcrete", (0.12, 0.62, wall_h), (-0.08, -0.03, zc), mat=mats["concrete"])
    floor = build_box(f"{prefix}_Floor", (0.72, 0.64, 0.04), (0.20, -0.02, 0.02), mat=mats["floor"])

    rebars = []
    for rx in (-0.08, 0.04, 0.18, 0.32, 0.46):
        rebars.append(build_cylinder(f"{prefix}_RebarX_{rx:.2f}", 0.007, 0.035, (rx, 0.22, wall_h + 0.045), mat=mats["rebar"]))
    for ry in (0.10, -0.04, -0.18):
        rebars.append(build_cylinder(f"{prefix}_RebarY_{ry:.2f}", 0.007, 0.035, (-0.08, ry, wall_h + 0.045), mat=mats["rebar"]))

    ext_insul = build_box(f"{prefix}_ExtInsul", (0.54, 0.056, wall_h - 0.005), (0.25, 0.132, zc), mat=mats["isopink"])
    ext_gyp = build_box(f"{prefix}_ExtGypsum", (0.54, 0.012, wall_h - 0.005), (0.25, 0.098, zc), mat=mats["gypsum"])
    ext_wallp = build_box(f"{prefix}_ExtWallp", (0.54, 0.005, wall_h - 0.005), (0.25, 0.090, zc), mat=mats["wallpaper"])
    side_wallp = build_box(f"{prefix}_SideWallp", (0.008, 0.44, wall_h - 0.005), (-0.016, -0.12, zc), mat=mats["wallpaper"])

    base_ext = build_box(f"{prefix}_BaseExt", (0.54, 0.010, 0.042), (0.25, 0.084, 0.061), mat=mats["baseboard"], bevel_width=0.001)
    base_side = build_box(f"{prefix}_BaseSide", (0.010, 0.42, 0.042), (-0.009, -0.12, 0.061), mat=mats["baseboard"], bevel_width=0.001)

    for o in (ext_conc, side_conc, floor, ext_insul, ext_gyp, ext_wallp, side_wallp, base_ext, base_side, *rebars):
        scene.collection.objects.link(o)
        o.parent = root

    ret_insul = ret_gyp = ret_bar = None
    if has_return_insul:
        ret_insul = build_box(f"{prefix}_ReturnInsul", (0.054, 0.30, wall_h - 0.005), (0.008, -0.05, zc), mat=mats["isopink_bright"])
        ret_gyp = build_box(f"{prefix}_ReturnGyp", (0.014, 0.30, wall_h - 0.005), (0.042, -0.05, zc), mat=mats["wallpaper"])
        ret_bar = build_box(f"{prefix}_DimBar30cm", (0.010, 0.30, 0.008), (0.012, -0.05, wall_h + 0.046), mat=mats["gold_dim"], bevel_width=0.001)
        for o in (ret_insul, ret_gyp, ret_bar):
            scene.collection.objects.link(o)
            o.parent = root

    mold_spots = []
    for idx, (loc, rot, sc) in enumerate([
        ((0.035, 0.086, 0.16), (math.radians(90), 0.0, 0.0), (0.14, 0.20, 1.0)),
        ((-0.011, 0.042, 0.16), (math.radians(90), 0.0, math.radians(90)), (0.14, 0.20, 1.0)),
    ]):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        mesh = bpy.data.meshes.new(f"{prefix}_MoldDecal_{idx}")
        bm.to_mesh(mesh)
        bm.free()
        m = bpy.data.objects.new(f"{prefix}_MoldDecal_{idx}", mesh)
        m.location = loc
        m.rotation_euler = rot
        m.scale = sc
        m.data.materials.append(mats["mold"])
        scene.collection.objects.link(m)
        m.parent = root
        mold_spots.append(m)

    cond_drops = []
    for idx in range(7):
        cd = build_sphere(f"{prefix}_Cond_{idx}", radius=0.0052, mat=mats["cyan_drop"])
        cd.location = (0.008 + (idx % 3) * 0.018, 0.083 - (idx // 3) * 0.028, 0.12 + idx * 0.025)
        scene.collection.objects.link(cd)
        cd.parent = root
        cond_drops.append(cd)

    return root, ret_insul, ret_gyp, ret_bar, mold_spots, cond_drops


def look_at(cam_obj, target_pt):
    direction = Vector(target_pt) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_group_vis_now(root_obj, visible, skip_set=()):
    root_obj.hide_render = not visible
    root_obj.hide_viewport = not visible
    for ch in root_obj.children:
        if ch in skip_set:
            ch.hide_render = True
            ch.hide_viewport = True
        else:
            ch.hide_render = not visible
            ch.hide_viewport = not visible


def main():
    clear_scene()
    scene = bpy.context.scene
    setup_render(scene)
    setup_world_and_lights(scene)

    mats = {
        "concrete": make_concrete_mat(),
        "floor": make_plank_floor_mat(),
        "isopink": make_isopink_mat(bright=False),
        "isopink_bright": make_isopink_mat(bright=True),
        "gypsum": make_simple_mat("GypsumBoard", (0.78, 0.77, 0.74), roughness=0.72),
        "wallpaper": make_silk_wallpaper_mat(),
        "baseboard": make_simple_mat("WhiteBaseboard", (0.94, 0.94, 0.93), roughness=0.28, coat=0.3),
        "rebar": make_simple_mat("SteelRebar", (0.18, 0.16, 0.15), roughness=0.45, metallic=0.88),
        "mold": make_mold_patch_mat(),
        "cyan_drop": make_simple_mat("CondDrop", (0.02, 0.84, 1.0), roughness=0.04, emission=(0.0, 0.78, 1.0), emission_strength=0.9, coat=1.0),
        "cold_wave": make_simple_mat("IceColdWave", (0.04, 0.76, 1.0), roughness=0.08, emission=(0.06, 0.80, 1.0), emission_strength=3.8),
        "gold_dim": make_simple_mat("GoldDim30cm", (1.0, 0.82, 0.16), roughness=0.2, emission=(1.0, 0.78, 0.12), emission_strength=2.6),
    }

    unitA_root, _, _, _, moldA, condA = build_corner_diorama(scene, "UnitA", False, mats)
    unitB_root, retInsB, retGypB, retBarB, moldB, condB = build_corner_diorama(scene, "UnitB", True, mats)

    ribA1 = build_thermal_ribbon(scene, "RibA1", 34, mats["cold_wave"], depth=0.0095)
    ribA2 = build_thermal_ribbon(scene, "RibA2", 34, mats["cold_wave"], depth=0.0075)
    arrA1 = build_cone_arrow("ArrA1", 0.017, 0.040, mats["cold_wave"])
    arrA2 = build_cone_arrow("ArrA2", 0.014, 0.034, mats["cold_wave"])

    ribB1 = build_thermal_ribbon(scene, "RibB1", 34, mats["cold_wave"], depth=0.0095)
    ribB2 = build_thermal_ribbon(scene, "RibB2", 34, mats["cold_wave"], depth=0.0075)
    arrB1 = build_cone_arrow("ArrB1", 0.017, 0.040, mats["cold_wave"])
    arrB2 = build_cone_arrow("ArrB2", 0.014, 0.034, mats["cold_wave"])

    for o in (arrA1, arrA2, arrB1, arrB2):
        scene.collection.objects.link(o)

    skipB = set(moldB + condB)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 44.0
    cam_data.clip_start = 0.01
    cam_data.dof.use_dof = False
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def anim_mold(molds, conds, growth):
        g = max(0.05, min(1.0, growth))
        for m in molds:
            m.scale = (0.14 * g, 0.20 * g, 1.0)
        for idx, c in enumerate(conds):
            lg = max(0.01, min(1.0, g * 1.2 - idx * 0.08))
            c.scale = (lg, lg, lg * 1.25)

    def update_scene_for_frame(scn):
        f = scn.frame_current
        if f <= 324:
            showA, showB = True, False
        elif f <= 585:
            showA, showB = False, True
        else:
            showA, showB = True, False

        set_group_vis_now(unitA_root, showA)
        set_group_vis_now(unitB_root, showB, skip_set=skipB)
        for o in (ribA1, ribA2, arrA1, arrA2):
            o.hide_render = not showA
        for o in (ribB1, ribB2, arrB1, arrB2):
            o.hide_render = not showB

        if f <= 64:
            t = f / 64.0
            update_thermal_ribbon_and_arrow(ribA1, arrA1, 0.45 + 0.55 * t, False, 0)
            update_thermal_ribbon_and_arrow(ribA2, arrA2, 0.30 + 0.55 * t, False, 1)
            anim_mold(moldA, condA, 0.35 + 0.65 * t)
            cam_obj.location = (0.42 - 0.06 * t, -0.40 + 0.06 * t, 0.66 - 0.06 * t)
            look_at(cam_obj, (0.01, 0.05, 0.24))
        elif f <= 187:
            t = (f - 65) / 122.0
            u1 = (0.15 + 0.85 * t) % 1.0
            u2 = (0.05 + 0.85 * t) % 1.0
            update_thermal_ribbon_and_arrow(ribA1, arrA1, max(0.08, u1), False, 0)
            update_thermal_ribbon_and_arrow(ribA2, arrA2, max(0.08, u2), False, 1)
            anim_mold(moldA, condA, 0.25 + 0.40 * t)
            cam_obj.location = (0.62 - 0.14 * t, -0.60 + 0.10 * t, 0.82 - 0.12 * t)
            look_at(cam_obj, (0.06, 0.04, 0.23))
        elif f <= 324:
            t = (f - 188) / 136.0
            update_thermal_ribbon_and_arrow(ribA1, arrA1, 0.20 + 0.80 * t, False, 0)
            update_thermal_ribbon_and_arrow(ribA2, arrA2, 0.08 + 0.80 * t, False, 1)
            anim_mold(moldA, condA, 0.25 + 0.75 * t)
            cam_obj.location = (0.40 - 0.14 * t, -0.36 + 0.14 * t, 0.78 - 0.12 * t)
            look_at(cam_obj, (-0.01, 0.06, 0.25))
        elif f <= 388:
            t = (f - 325) / 63.0
            e = 1.0 - (1.0 - min(1.0, t * 1.25)) ** 3
            retInsB.location = (0.008 + 0.26 * (1.0 - e), -0.05 - 0.10 * (1.0 - e), 0.22)
            retGypB.location = (0.042 + 0.32 * (1.0 - e), -0.05 - 0.10 * (1.0 - e), 0.22)
            retBarB.location = (0.012 + 0.26 * (1.0 - e), -0.05 - 0.10 * (1.0 - e), 0.406)
            update_thermal_ribbon_and_arrow(ribB1, arrB1, 0.28, True, 0)
            update_thermal_ribbon_and_arrow(ribB2, arrB2, 0.18, True, 1)
            cam_obj.location = (0.54, -0.52, 0.72)
            look_at(cam_obj, (0.02, -0.02, 0.24))
        elif f <= 585:
            t = min(1.0, (f - 389) / 151.0)
            retInsB.location = (0.008, -0.05, 0.22)
            retGypB.location = (0.042, -0.05, 0.22)
            retBarB.location = (0.012, -0.05, 0.406)
            u1 = (0.20 + t * 1.25) % 1.0
            u2 = (0.06 + t * 1.25) % 1.0
            update_thermal_ribbon_and_arrow(ribB1, arrB1, max(0.10, u1), True, 0)
            update_thermal_ribbon_and_arrow(ribB2, arrB2, max(0.10, u2), True, 1)
            cam_obj.location = (0.48 - 0.10 * t, -0.46 + 0.08 * t, 0.74 - 0.12 * t)
            look_at(cam_obj, (0.00, 0.04, 0.25))
        else:
            t = (f - 586) / 37.0
            update_thermal_ribbon_and_arrow(ribA1, arrA1, 0.25 + 0.20 * t, False, 0)
            update_thermal_ribbon_and_arrow(ribA2, arrA2, 0.12 + 0.18 * t, False, 1)
            anim_mold(moldA, condA, 0.18 + 0.17 * t)
            e = 1.0 - (1.0 - t) ** 2
            cam_obj.location = (
                0.48 + (0.42 - 0.48) * e,
                -0.46 + (-0.40 - (-0.46)) * e,
                0.72 + (0.66 - 0.72) * e,
            )
            look_at(cam_obj, (0.01, 0.05, 0.24))

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(update_scene_for_frame)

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

    print(f"RENDER_SAMPLE2_V3_FAST_DONE: {OUT_DIR}")


if __name__ == "__main__":
    main()
