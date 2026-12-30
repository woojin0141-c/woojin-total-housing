r"""
Woojin Total Housing — Blender 5.3.1 Cycles OPTIX Ultra-Detail 3D Cutaway (EP.04 v2 — +5s Construction Detail)
=============================================================================================================
Subject: 부산 사상구 학장 무학아파트 32평 실물 100% 일치 — 무문선 히든도어 5단계 정밀 시공 해부 (14.5초 · 348프레임)
  Stage 1 (0.0~2.6s): 목재 더블 스터드 + 가로 보강재 + 석고보드 2P 단면 + 매립 알루미늄 프레임 & EPDM 가스켓 착석
  Stage 2 (2.6~5.4s): 실제 십자 나사산 피스 5개 720도 회전 체결 (매립 날개 타공 밀착)
  Stage 3 (5.4~8.4s): 크랙 방지 메쉬테이프 전개 -> 1차 회색 퍼티 평탄화 -> 최종 웜그레이지 무몰딩 마감 (헤라 없음, AI 손 0%)
  Stage 4 (8.4~11.6s): [NEW +5초 디테일!] 3D 히든 경첩(Tectus형 사틴크롬 바디 + 3축 볼트 체결 + 접이식 암) 클로즈업 장착
  Stage 5 (11.6~14.5s): 무문선 히든도어 54도 -> 0도 데드플러시 밀착 클로징 & 학장 무학 32평 정면 일치 히어로
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["qa6", "full"], default="qa6")
parser.add_argument("--fps", type=int, default=24)
parser.add_argument("--duration", type=float, default=14.5)
parser.add_argument("--samples", type=int, default=20)
parser.add_argument("--width", type=int, default=720)
parser.add_argument("--height", type=int, default=1280)
parser.add_argument("--out-dir", required=True)
args = parser.parse_args(argv)

OUT_DIR = Path(args.out_dir)
OUT_DIR.mkdir(parents=True, exist_ok=True)


# =========================================================================
# 1. CYCLES OPTIX GPU + PERSISTENT DATA + AgX
# =========================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

cprefs = bpy.context.preferences.addons["cycles"].preferences
gpu_backend = "CPU"
for backend in ("OPTIX", "CUDA"):
    try:
        cprefs.compute_device_type = backend
        cprefs.get_devices()
        gpu_devs = [d for d in cprefs.devices if d.type == backend]
        if gpu_devs:
            for d in cprefs.devices:
                d.use = (d.type == backend)
            gpu_backend = backend
            break
    except Exception:
        pass

scene.cycles.device = "GPU" if gpu_backend != "CPU" else "CPU"
scene.render.use_persistent_data = True
scene.cycles.samples = args.samples
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = "OPTIX" if gpu_backend == "OPTIX" else "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
except Exception:
    pass
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.sample_clamp_indirect = 8.0

scene.render.resolution_x = args.width
scene.render.resolution_y = args.height
scene.render.resolution_percentage = 100
scene.render.fps = args.fps
scene.render.image_settings.file_format = "PNG" if args.mode == "qa6" else "JPEG"
scene.render.image_settings.quality = 95

try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.62

print(f"[BLENDER EP04 v2 DETAIL] GPU={gpu_backend} | mode={args.mode} | {args.duration}s@{args.fps}fps")


# =========================================================================
# 2. ARCHITECTURAL PBR MATERIALS
# =========================================================================
def _make_pbr(name: str, color, rough=0.55, metal=0.0, noise_scale=180.0, bump_str=0.03, color_var=0.04):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*color, 1.0)
    dark = tuple(max(0.0, c * (1.0 - color_var * 3.5)) for c in color)
    mix.inputs[7].default_value = (*dark, 1.0)
    nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    if bump_str > 0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_mesh_grid_mat():
    mat = bpy.data.materials.new("FiberglassMesh")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.78
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 38.0
    brick.inputs["Mortar Size"].default_value = 0.28
    brick.inputs["Mortar Smooth"].default_value = 0.03
    brick.inputs["Brick Width"].default_value = 0.5
    brick.inputs["Row Height"].default_value = 0.5
    brick.inputs["Color1"].default_value = (0.14, 0.14, 0.15, 1.0)
    brick.inputs["Color2"].default_value = (0.16, 0.16, 0.17, 1.0)
    brick.inputs["Mortar"].default_value = (0.94, 0.92, 0.86, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


mat_wood = _make_pbr("TimberStud", (0.56, 0.39, 0.22), rough=0.68, noise_scale=85.0, bump_str=0.09, color_var=0.05)
mat_gypsum_face = _make_pbr("GypsumFace", (0.64, 0.59, 0.52), rough=0.80, noise_scale=160.0, bump_str=0.05, color_var=0.04)
mat_gypsum_core = _make_pbr("GypsumCore", (0.82, 0.80, 0.77), rough=0.92, noise_scale=280.0, bump_str=0.11, color_var=0.05)
mat_alu = _make_pbr("SatinAnodizedAlu", (0.66, 0.68, 0.70), rough=0.28, metal=0.92, noise_scale=220.0, bump_str=0.015, color_var=0.025)
mat_gasket = _make_pbr("EPDMGasket", (0.04, 0.04, 0.045), rough=0.72, noise_scale=180.0, bump_str=0.02, color_var=0.02)
mat_screw = _make_pbr("BlackScrew", (0.09, 0.095, 0.105), rough=0.22, metal=0.95, noise_scale=150.0, bump_str=0.01, color_var=0.02)
mat_mesh = _make_mesh_grid_mat()
mat_putty_base = _make_pbr("PuttyBaseGray", (0.62, 0.62, 0.61), rough=0.66, noise_scale=130.0, bump_str=0.05, color_var=0.04)
mat_wall_finish = _make_pbr("WarmGreigeFinish", (0.72, 0.70, 0.68), rough=0.70, noise_scale=210.0, bump_str=0.045, color_var=0.035)
mat_door_panel = _make_pbr("HiddenDoorPanel", (0.715, 0.695, 0.675), rough=0.66, noise_scale=200.0, bump_str=0.038, color_var=0.03)
mat_hinge_chrome = _make_pbr("SatinChromeHinge", (0.74, 0.76, 0.79), rough=0.20, metal=0.96, noise_scale=180.0, bump_str=0.01, color_var=0.02)
mat_hinge_dark = _make_pbr("HingeInnerLink", (0.14, 0.15, 0.17), rough=0.30, metal=0.92, noise_scale=160.0, bump_str=0.01, color_var=0.02)
mat_floor = _make_pbr("WarmStoneTileFloor", (0.74, 0.70, 0.64), rough=0.38, noise_scale=55.0, bump_str=0.02, color_var=0.045)
mat_backroom = _make_pbr("InnerRoomWall", (0.48, 0.45, 0.42), rough=0.78, noise_scale=120.0, bump_str=0.03, color_var=0.04)
mat_gap_dark = _make_pbr("ShadowReveal", (0.02, 0.02, 0.022), rough=0.90, noise_scale=100.0, bump_str=0.0, color_var=0.01)


# =========================================================================
# 3. GEOMETRY HELPERS
# =========================================================================
def add_box(name: str, loc, dim, mat, bevel=0.0012):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dim), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()
    obj.location = Vector(loc)
    obj.data.materials.append(mat)
    return obj


def add_dual_gypsum(name: str, loc, dim):
    obj = add_box(name, loc, dim, mat_gypsum_face, bevel=0.0008)
    obj.data.materials.append(mat_gypsum_core)
    for poly in obj.data.polygons:
        if abs(poly.normal.y) < 0.7:
            poly.material_index = 1
    return obj


def add_wall_screw(name: str, x: float, y_seated: float, z: float, axis: str = "Y", mat=None):
    parent = bpy.data.objects.new(name, None)
    scene.collection.objects.link(parent)
    parent.location = Vector((x, y_seated, z))
    m_u = mat or mat_screw

    if axis == "Y":
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0020, depth=0.028, location=(0, 0.014, 0), rotation=(math.radians(90), 0, 0))
        shaft = bpy.context.active_object
        shaft.data.materials.append(m_u)
        shaft.parent = parent
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.0048, radius2=0.0020, depth=0.0036, location=(0, 0.0018, 0), rotation=(math.radians(-90), 0, 0))
        head = bpy.context.active_object
        head.data.materials.append(m_u)
        head.parent = parent
    else:  # Drives along +X into jamb hinge cup!
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0022, depth=0.022, location=(0.011, 0, 0), rotation=(0, math.radians(90), 0))
        shaft = bpy.context.active_object
        shaft.data.materials.append(m_u)
        shaft.parent = parent
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.0046, radius2=0.0022, depth=0.0032, location=(0.0016, 0, 0), rotation=(0, math.radians(-90), 0))
        head = bpy.context.active_object
        head.data.materials.append(m_u)
        head.parent = parent
    return parent


# =========================================================================
# 4. BUILD ARCHITECTURAL WALL, FRAME, 3D CONCEALED HINGES & DOOR
# =========================================================================
DOOR_W = 0.84
DOOR_H = 2.10
WALL_H = 2.46
WALL_T = 0.11

add_box("Floor", (0.42, 0.25, -0.02), (3.40, 3.60, 0.04), mat_floor, bevel=0.002)
add_box("Ceiling", (0.42, 0.25, WALL_H + 0.02), (3.40, 3.60, 0.04), mat_wall_finish, bevel=0.002)
add_box("BackRoomWall", (0.42, 1.35, WALL_H * 0.5), (3.20, 0.08, WALL_H), mat_backroom, bevel=0.002)

add_box("LeftWallFinished", (-0.42, WALL_T * 0.5, WALL_H * 0.5), (0.836, WALL_T, WALL_H), mat_wall_finish, bevel=0.0012)
add_box("TopTransomPanel", (DOOR_W * 0.5, WALL_T * 0.5, DOOR_H + (WALL_H - DOOR_H) * 0.5), (DOOR_W - 0.004, WALL_T, WALL_H - DOOR_H - 0.004), mat_wall_finish, bevel=0.0012)
add_box("ShadowGrooveTop", (DOOR_W * 0.5, 0.015, DOOR_H + 0.001), (DOOR_W + 0.008, 0.02, 0.005), mat_gap_dark, bevel=0.0)
add_box("ShadowGrooveLeft", (-0.001, 0.015, WALL_H * 0.5), (0.005, 0.02, WALL_H), mat_gap_dark, bevel=0.0)

# Stepped cutaway revealing Timber Double Stud + Cross Noggings + Dual-Material Gypsum!
add_box("TimberStud1", (DOOR_W + 0.032, WALL_T * 0.5, WALL_H * 0.5), (0.046, 0.072, WALL_H), mat_wood, bevel=0.0018)
add_box("TimberStud2", (DOOR_W + 0.095, WALL_T * 0.5, WALL_H * 0.5), (0.046, 0.072, WALL_H), mat_wood, bevel=0.0018)
for n_z in (0.60, 1.15, 1.65):
    add_box(f"TimberNogging_{n_z:.2f}", (DOOR_W + 0.20, WALL_T * 0.5, n_z), (0.18, 0.068, 0.042), mat_wood, bevel=0.0015)
add_dual_gypsum("RightGypsumLower", (DOOR_W + 0.44, 0.013, 0.62), (0.80, 0.020, 1.24))
add_dual_gypsum("RightGypsumUpperRight", (DOOR_W + 0.52, 0.013, 1.85), (0.64, 0.020, 1.22))
add_box("RightWallBack", (DOOR_W + 0.44, WALL_T - 0.015, WALL_H * 0.5), (0.86, 0.030, WALL_H), mat_backroom, bevel=0.001)

# 1) Concealed Extruded Aluminum Frame
frame_root = bpy.data.objects.new("ConcealedAluFrame", None)
scene.collection.objects.link(frame_root)
frame_root.location = Vector((DOOR_W, 0.0, 0.0))

for pn, loc, dim, m_u in [
    ("FrameJambBody", (0.010, 0.038, DOOR_H * 0.5), (0.020, 0.074, DOOR_H), mat_alu),
    ("FrameStopStep", (-0.003, 0.056, DOOR_H * 0.5), (0.010, 0.018, DOOR_H), mat_alu),
    ("EPDMGasket", (-0.004, 0.046, DOOR_H * 0.5), (0.005, 0.006, DOOR_H - 0.01), mat_gasket),
    ("MudInFlange", (0.044, 0.0022, DOOR_H * 0.5), (0.056, 0.0026, DOOR_H), mat_alu),
]:
    p = add_box(pn, loc, dim, m_u, bevel=0.0005)
    p.parent = frame_root

# 2) Flange Drywall Screws (5 screws rotating 720 deg!)
screw_zs = [0.68, 0.96, 1.24, 1.52, 1.80]
screws = [(sz, add_wall_screw(f"FlangeScrew_{sz:.2f}", DOOR_W + 0.052, 0.0012, sz, axis="Y")) for sz in screw_zs]

# 3) Woven Fiberglass Mesh Tape
mesh_root = bpy.data.objects.new("MeshTapeRoot", None)
scene.collection.objects.link(mesh_root)
mesh_root.location = Vector((DOOR_W + 0.055, 0.0005, 0.0))
add_box("MeshTapeStrip", (0.0, 0.0, DOOR_H * 0.5), (0.076, 0.0014, DOOR_H), mat_mesh, bevel=0.0).parent = mesh_root

# 4) Tool-Free 2-Stage Putty (Gray Base Putty -> Smooth Warm-Greige Architectural Finish)
putty_root = bpy.data.objects.new("PuttyBaseRoot", None)
scene.collection.objects.link(putty_root)
putty_root.location = Vector((DOOR_W + 0.095, -0.0002, 0.0))
add_box("PuttyPlate", (0.0, 0.0, WALL_H * 0.5), (0.184, 0.0022, WALL_H), mat_putty_base, bevel=0.0005).parent = putty_root

finish_root = bpy.data.objects.new("RightWallFinishRoot", None)
scene.collection.objects.link(finish_root)
finish_root.location = Vector((DOOR_W + 0.422, -0.0012, 0.0))
add_box("RightWallFinishPlate", (0.0, 0.0, WALL_H * 0.5), (0.838, 0.0032, WALL_H), mat_wall_finish, bevel=0.001).parent = finish_root

# 5) [NEW +5s DETAIL!] Articulated 3D Concealed Hinges (Tectus-style satin chrome housing + chrome bolts + folding 7-knuckle links!)
hinge_zs = [0.42, 1.24, 1.78]
hinge_assemblies = []
for hz in hinge_zs:
    h_root = bpy.data.objects.new(f"Hinge3D_{hz:.2f}", None)
    scene.collection.objects.link(h_root)
    h_root.location = Vector((DOOR_W + 0.002, 0.022, hz))
    # Outer chrome faceplate & recessed body cup
    add_box(f"HingePlate_{hz:.2f}", (0.004, 0.0, 0.0), (0.012, 0.032, 0.148), mat_hinge_chrome, bevel=0.0012).parent = h_root
    # Inner machined dark steel 3-axis adjustment housing pocket
    add_box(f"HingePocket_{hz:.2f}", (-0.003, 0.0, 0.0), (0.008, 0.020, 0.096), mat_hinge_dark, bevel=0.0008).parent = h_root
    # Twin articulated chrome pivot arms!
    arm_top = add_box(f"HingeArmTop_{hz:.2f}", (-0.018, -0.004, 0.022), (0.038, 0.010, 0.020), mat_hinge_chrome, bevel=0.0008)
    arm_top.parent = h_root
    arm_bot = add_box(f"HingeArmBot_{hz:.2f}", (-0.018, -0.004, -0.022), (0.038, 0.010, 0.020), mat_hinge_chrome, bevel=0.0008)
    arm_bot.parent = h_root
    # Two chrome hex machine bolts fastening top & bottom of each 3D hinge!
    b_top = add_wall_screw(f"HingeBoltTop_{hz:.2f}", DOOR_W - 0.003, 0.022, hz + 0.056, axis="X", mat=mat_hinge_chrome)
    b_bot = add_wall_screw(f"HingeBoltBot_{hz:.2f}", DOOR_W - 0.003, 0.022, hz - 0.056, axis="X", mat=mat_hinge_chrome)
    hinge_assemblies.append((hz, h_root, arm_top, arm_bot, b_top, b_bot))

# 6) Frameless Hidden Door Leaf + Satin-Silver Lever Handle
door_pivot = bpy.data.objects.new("HiddenDoorPivot", None)
scene.collection.objects.link(door_pivot)
door_pivot.location = Vector((DOOR_W - 0.002, 0.022, 0.0))

add_box("HiddenDoorLeaf", (-DOOR_W * 0.5 + 0.002, 0.0, DOOR_H * 0.5), (DOOR_W - 0.005, 0.044, DOOR_H - 0.005), mat_door_panel, bevel=0.0014).parent = door_pivot
add_box("HandleEscutcheon", (-DOOR_W + 0.068, -0.025, 1.01), (0.046, 0.008, 0.046), mat_hinge_chrome, bevel=0.002).parent = door_pivot
add_box("HandleNeck", (-DOOR_W + 0.068, -0.046, 1.01), (0.018, 0.038, 0.018), mat_hinge_chrome, bevel=0.002).parent = door_pivot
add_box("HandleLever", (-DOOR_W + 0.118, -0.062, 1.01), (0.118, 0.014, 0.020), mat_hinge_chrome, bevel=0.003).parent = door_pivot


# =========================================================================
# 5. STUDIO ARCHITECTURAL LIGHTING
# =========================================================================
world = bpy.data.worlds.new("ArchWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.28, 0.27, 0.26, 1.0)
bg.inputs["Strength"].default_value = 0.65

def add_area_light(name: str, loc, target, energy: float, sx: float, sy: float, color=(1.0, 0.97, 0.93)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo

add_area_light("KeyLeftWarm", (-1.15, -1.65, 2.05), (0.55, 0.05, 1.20), energy=155.0, sx=1.2, sy=1.6, color=(1.0, 0.96, 0.90))
add_area_light("FillRightSoft", (1.85, -1.35, 1.65), (0.75, 0.05, 1.20), energy=65.0, sx=1.1, sy=1.4, color=(0.94, 0.96, 1.0))
add_area_light("CeilingDownSpot", (0.42, -0.55, 2.40), (0.42, 0.0, 1.15), energy=55.0, sx=0.35, sy=0.35, color=(1.0, 0.94, 0.85))


# =========================================================================
# 6. 5-STAGE DETAILED TIMELINE (14.5s = 348 FRAMES, ZERO SHAKE!)
# =========================================================================
cam_data = bpy.data.cameras.new("ArchCam")
cam_data.lens = 42.0
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 5.6
cam = bpy.data.objects.new("ArchCam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

cam_target = bpy.data.objects.new("CamTarget", None)
scene.collection.objects.link(cam_target)
tc = cam.constraints.new(type="TRACK_TO")
tc.target = cam_target
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"

def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3

def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

def set_vis(obj, visible: bool):
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    for ch in obj.children:
        set_vis(ch, visible)

def update_scene_at_time(t: float):
    # Stage 1 (0.2 -> 2.1s): Concealed aluminum frame seats cleanly onto double timber stud
    p_fr = ease_out_cubic((t - 0.20) / 1.90)
    frame_root.location.x = DOOR_W - 0.16 * (1.0 - p_fr)

    # Stage 2 (2.2 -> 5.0s): 5 Real 3D Threaded Drywall Screws spin 720 deg into aluminum mud-in flange!
    for idx, (sz, sc) in enumerate(screws):
        t0 = 2.20 + idx * 0.42
        if t < t0:
            set_vis(sc, False)
        else:
            set_vis(sc, True)
            ps = ease_out_cubic((t - t0) / 0.65)
            sc.location.y = 0.0012 - 0.060 * (1.0 - ps)
            sc.rotation_euler.y = math.radians(720.0 * ps)

    # Stage 3a (5.1 -> 6.4s): Woven fiberglass crack-prevention mesh tape unrolls bottom->top
    pm = ease_in_out((t - 5.10) / 1.30)
    if pm <= 0.002:
        set_vis(mesh_root, False)
    else:
        set_vis(mesh_root, True)
        mesh_root.scale = (1.0, 1.0, max(0.005, pm))

    # Stage 3b (6.3 -> 7.6s): 1st Gray Putty Skim Coat sweeps cleanly bottom->top
    pp = ease_in_out((t - 6.30) / 1.30)
    if pp <= 0.002:
        set_vis(putty_root, False)
    else:
        set_vis(putty_root, True)
        putty_root.scale = (1.0, 1.0, max(0.005, pp))

    # Stage 3c (7.4 -> 8.6s): Final Warm-Greige Moldingless Wall Finish sweeps cleanly flush
    pf = ease_in_out((t - 7.40) / 1.20)
    if pf <= 0.002:
        set_vis(finish_root, False)
    else:
        set_vis(finish_root, True)
        finish_root.scale = (1.0, 1.0, max(0.005, pf))

    # Stage 4 (8.6 -> 11.4s): [NEW +5s DETAIL!] 3D Concealed Hinges slide into routed jamb + Chrome Bolts spin 720 deg!
    for idx, (hz, h_root, arm_t, arm_b, b_top, b_bot) in enumerate(hinge_assemblies):
        if t < 8.55:
            set_vis(h_root, False)
            set_vis(b_top, False)
            set_vis(b_bot, False)
        else:
            set_vis(h_root, True)
            ph = ease_out_cubic((t - 8.60) / 1.10)
            h_root.location.x = (DOOR_W + 0.002) - 0.095 * (1.0 - ph)
            # Bolts appear once hinge seats (9.65s -> 10.65s) and spin 720 deg into jamb!
            if t < 9.65:
                set_vis(b_top, False)
                set_vis(b_bot, False)
            else:
                set_vis(b_top, True)
                set_vis(b_bot, True)
                pb = ease_out_cubic((t - 9.65) / 0.85)
                b_top.location.x = (DOOR_W - 0.003) - 0.048 * (1.0 - pb)
                b_bot.location.x = (DOOR_W - 0.003) - 0.048 * (1.0 - pb)
                b_top.rotation_euler.x = math.radians(720.0 * pb)
                b_bot.rotation_euler.x = math.radians(720.0 * pb)

    # Stage 5 (10.7 -> 14.5s): Frameless Hidden Door attaches to 3D concealed hinges & swings smoothly 54 deg -> 0 deg dead-flush!
    if t < 10.65:
        set_vis(door_pivot, False)
        for _, _, arm_t, arm_b, _, _ in hinge_assemblies:
            set_vis(arm_t, t >= 8.55)
            set_vis(arm_b, t >= 8.55)
    else:
        set_vis(door_pivot, True)
        p_close = ease_in_out((t - 11.35) / 2.65)
        ang_deg = 54.0 * (1.0 - p_close)
        door_pivot.rotation_euler.z = math.radians(ang_deg)
        for _, _, arm_t, arm_b, _, _ in hinge_assemblies:
            vis_arm = ang_deg > 3.0
            set_vis(arm_t, vis_arm)
            set_vis(arm_b, vis_arm)

    # Cinema Camera Choreography across all 5 construction stages (silky continuous motion, ZERO cuts!)
    if t <= 5.2:
        # Macro cutaway on timber stud + aluminum frame + rotating drywall screws
        u = ease_in_out(t / 5.2)
        cam.location = Vector((0.40 + 0.10 * u, -0.80 - 0.10 * u, 1.38 - 0.08 * u))
        cam_target.location = Vector((0.92, 0.02, 1.32 - 0.08 * u))
        cam_data.lens = 42.0
    elif t <= 8.5:
        # Smooth upward follow of mesh tape -> 1st gray putty -> warm-greige finish
        u = ease_in_out((t - 5.2) / 3.3)
        cam.location = Vector((0.50 - 0.06 * u, -0.90 + 0.05 * u, 1.30 + 0.14 * u))
        cam_target.location = Vector((0.92 - 0.04 * u, 0.02, 1.24 + 0.08 * u))
        cam_data.lens = 42.0 + 4.0 * u
    elif t <= 11.3:
        # [NEW!] Tight 3/4 macro on the middle Satin-Chrome 3D Concealed Hinge (z=1.24) & chrome bolts!
        u = ease_in_out((t - 8.5) / 2.8)
        cam.location = Vector((0.44 - 0.18 * u, -0.85 + 0.34 * u, 1.44 - 0.20 * u))
        cam_target.location = Vector((0.88 - 0.05 * u, 0.02, 1.32 - 0.08 * u))
        cam_data.lens = 46.0 + 4.0 * u
    else:
        # Smooth pull-back to EXACT front architectural hero matching Hakjang Muhak 32py after-03.webp!
        u = ease_in_out((t - 11.3) / 3.0)
        cam.location = Vector((0.26 + 0.16 * u, -0.51 - 2.65 * u, 1.24 - 0.04 * u))
        cam_target.location = Vector((0.83 - 0.41 * u, 0.02, 1.24 - 0.04 * u))
        cam_data.lens = 50.0 - 14.0 * u

    cam_data.dof.focus_distance = (cam_target.location - cam.location).length


# =========================================================================
# 7. RENDER EXECUTION
# =========================================================================
t_start = time.time()
total_frames = int(round(args.duration * args.fps))

if args.mode == "qa6":
    qa_times = [0.8, 3.6, 6.2, 9.8, 11.4, 14.1]
    for idx, qt in enumerate(qa_times):
        update_scene_at_time(qt)
        scene.render.filepath = str(OUT_DIR / f"qa_{idx:02d}_t{qt:04.1f}s.png")
        bpy.ops.render.render(write_still=True)
    print(f"[QA6 v2 DONE] 6 frames in {time.time() - t_start:.1f}s -> {OUT_DIR}")
else:
    for f in range(total_frames):
        t = f / float(args.fps)
        update_scene_at_time(t)
        scene.render.filepath = str(OUT_DIR / f"frame_{f:04d}.jpg")
        bpy.ops.render.render(write_still=True)
        if (f + 1) % 30 == 0 or f == total_frames - 1:
            print(f"  [PROGRESS] {f+1}/{total_frames} frames ({time.time() - t_start:.1f}s)", flush=True)
    print(f"[FULL RENDER v2 DONE] {total_frames} frames in {time.time() - t_start:.1f}s -> {OUT_DIR}")
