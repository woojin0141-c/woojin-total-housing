r"""
Woojin Total Housing — Blender 5.3.1 Cycles V2 Ultra-Detail Architectural Cutaway (EP.02)
=========================================================================================
Subject: 히든도어(무문선 도어) 벽체 매립 알루미늄 프레임 + 메쉬테이프 퍼티 + 3D 히든 경첩 단면
V2 Detail Upgrades over V1:
  1. True Dual-Material Gypsum Board (Kraft paper surface vs porous chalk core on cut edges)
  2. Multi-Chamber Extruded Concealed Door Frame + EPDM Black Acoustic Gasket + Perforated Mud-In Flange
  3. Real Woven Fiberglass Crack-Prevention Mesh Tape unrolling over flange before putty trowel sweep!
  4. True Articulated 3D Concealed Hinge (Tectus-style housing cups + folding pivot arms + 3-axis bolts)
  5. Real Door Kinematics (62° open -> 0° dead-flush close, leaving ONLY a razor-sharp 2.5mm shadow reveal!)
  6. Architectural Sunlight Gobo + Multi-Focal Cinema Lens (38mm -> 80mm macro -> 50mm gallery hero)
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
parser.add_argument("--mode", choices=["qa6", "qa_p2", "full"], default="qa6")
parser.add_argument("--fps", type=int, default=24)
parser.add_argument("--duration", type=float, default=24.0)
parser.add_argument("--start-frame", type=int, default=0)
parser.add_argument("--samples", type=int, default=20)
parser.add_argument("--width", type=int, default=720)
parser.add_argument("--height", type=int, default=1280)
parser.add_argument("--out-dir", required=True)
args = parser.parse_args(argv)

OUT_DIR = Path(args.out_dir)
OUT_DIR.mkdir(parents=True, exist_ok=True)


# =========================================================================
# 1. CYCLES OPTIX GPU + PERSISTENT DATA + AgX COLOR MANAGEMENT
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
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.sample_clamp_indirect = 7.0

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
scene.view_settings.exposure = -0.22

print(f"[Blender V2 HiddenDoor] GPU={gpu_backend} | {args.width}x{args.height} | samples={args.samples}")


# =========================================================================
# 2. ARCHITECTURAL STUDIO WORLD
# =========================================================================
world = bpy.data.worlds.new("V2ArchWorld")
scene.world = world
world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
wn.clear()
w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.62, 0.59, 0.54, 1.0)
w_bg.inputs["Strength"].default_value = 0.40
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


# =========================================================================
# 3. V2 ULTRA-DETAIL PROCEDURAL PBR SHADERS
# =========================================================================
def _new_mat(name: str):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf, out


def make_plaster_mat(name="VenetianLimewash", base_a=(0.59, 0.56, 0.51, 1.0), base_b=(0.73, 0.70, 0.65, 1.0)):
    m, nt, bsdf, _ = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 2.8
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.62
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 110.0
    n2.inputs["Detail"].default_value = 10.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = base_a
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = base_b
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.66
    rr.inputs["To Max"].default_value = 0.88
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0018
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(n1.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_lvl_stud_mat():
    m, nt, bsdf, _ = _new_mat("StructuralWoodStud")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (12.0, 12.0, 1.4)
    w = nt.nodes.new("ShaderNodeTexWave")
    w.inputs["Scale"].default_value = 3.6
    w.inputs["Distortion"].default_value = 4.5
    w.inputs["Detail"].default_value = 8.0
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (0.38, 0.25, 0.13, 1.0)
    r.color_ramp.elements[1].color = (0.62, 0.45, 0.27, 1.0)
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.14
    b.inputs["Distance"].default_value = 0.0018
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.64
    nt.links.new(w.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_gypsum_paper_mat(name, col):
    m, nt, bsdf, _ = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 90.0
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.05
    b.inputs["Distance"].default_value = 0.001
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.86
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_gypsum_chalk_core_mat():
    m, nt, bsdf, _ = _new_mat("GypsumChalkCore")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 180.0
    n.inputs["Detail"].default_value = 12.0
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 260.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.35
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.26
    b.inputs["Distance"].default_value = 0.002
    bsdf.inputs["Base Color"].default_value = (0.76, 0.75, 0.72, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.94
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], mix.inputs["A"])
    nt.links.new(vor.outputs["Distance"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_anodized_alu_frame_mat():
    m, nt, bsdf, _ = _new_mat("ConcealedAluFrame")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (180.0, 180.0, 1.8)  # Vertical extrusion lines along Z!
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 6.0
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.22
    rr.inputs["To Max"].default_value = 0.34
    bsdf.inputs["Base Color"].default_value = (0.52, 0.54, 0.57, 1.0)  # Satin silver-champagne architectural extruded aluminum!
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Anisotropic"].default_value = 0.42
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    return m


def make_fiberglass_mesh_mat():
    """Real procedural woven white-yellow fiberglass drywall joint mesh tape with open grid alpha!"""
    m, nt, bsdf, _ = _new_mat("FiberglassMeshTape")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Brick/grid pattern via two orthogonal Wave textures
    wx = nt.nodes.new("ShaderNodeTexWave")
    wx.wave_type = "BANDS"
    wx.bands_direction = "X"
    wx.inputs["Scale"].default_value = 65.0
    wz = nt.nodes.new("ShaderNodeTexWave")
    wz.wave_type = "BANDS"
    wz.bands_direction = "Z"
    wz.inputs["Scale"].default_value = 65.0

    # Threshold each wave to crisp threads
    gt_x = nt.nodes.new("ShaderNodeMath"); gt_x.operation = "GREATER_THAN"; gt_x.inputs[1].default_value = 0.62
    gt_z = nt.nodes.new("ShaderNodeMath"); gt_z.operation = "GREATER_THAN"; gt_z.inputs[1].default_value = 0.62
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"

    nt.links.new(tc.outputs["Object"], wx.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], wz.inputs["Vector"])
    nt.links.new(wx.outputs["Fac"], gt_x.inputs[0])
    nt.links.new(wz.outputs["Fac"], gt_z.inputs[0])
    nt.links.new(gt_x.outputs["Value"], mx.inputs[0])
    nt.links.new(gt_z.outputs["Value"], mx.inputs[1])

    bsdf.inputs["Base Color"].default_value = (0.94, 0.91, 0.78, 1.0)  # Realistic fiberglass mesh yellow-ivory!
    bsdf.inputs["Roughness"].default_value = 0.65
    nt.links.new(mx.outputs["Value"], bsdf.inputs["Alpha"])
    return m


def make_oak_floor_mat():
    m, nt, bsdf, _ = _new_mat("NaturalOakFloor")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.9, 7.2, 6.0)
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "BANDS"; w.bands_direction = "Y"
    w.inputs["Scale"].default_value = 2.0; w.inputs["Distortion"].default_value = 8.0; w.inputs["Detail"].default_value = 8.0
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (0.28, 0.195, 0.120, 1.0)
    r.color_ramp.elements[1].color = (0.45, 0.33, 0.21, 1.0)
    b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.12; b.inputs["Distance"].default_value = 0.0015
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.42
    nt.links.new(w.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_simple_mat(name, col, rough=0.35, metal=0.0):
    m, _, bsdf, _ = _new_mat(name)
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m


mat_plaster = make_plaster_mat()
mat_door_face = make_plaster_mat("DoorFlushPlaster", (0.58, 0.55, 0.50, 1.0), (0.72, 0.69, 0.64, 1.0))
mat_stud = make_lvl_stud_mat()
mat_gyp_paper1 = make_gypsum_paper_mat("GypsumPaper1P", (0.64, 0.58, 0.49))
mat_gyp_paper2 = make_gypsum_paper_mat("GypsumPaper2P", (0.82, 0.80, 0.76))
mat_gyp_core = make_gypsum_chalk_core_mat()
mat_alu = make_anodized_alu_frame_mat()
mat_alu_cut = make_simple_mat("AluCutSection", (0.74, 0.77, 0.80), rough=0.18, metal=0.96)
mat_mesh_tape = make_fiberglass_mesh_mat()
mat_epdm = make_simple_mat("EPDMAcousticGasket", (0.025, 0.027, 0.030), rough=0.72, metal=0.0)
mat_hinge_steel = make_simple_mat("TectusHingeSteel", (0.36, 0.37, 0.39), rough=0.22, metal=0.95)
mat_hinge_dark = make_simple_mat("HingePocketDark", (0.07, 0.075, 0.085), rough=0.32, metal=0.88)
mat_brass_bolt = make_simple_mat("AdjustmentBoltBrass", (0.74, 0.58, 0.28), rough=0.24, metal=0.94)
mat_matte_black = make_simple_mat("MatteBlackHandle", (0.035, 0.037, 0.042), rough=0.28, metal=0.85)
mat_putty = make_simple_mat("JointCompoundPutty", (0.90, 0.88, 0.85), rough=0.70, metal=0.0)
mat_steel_tool = make_simple_mat("TrowelSteel", (0.78, 0.80, 0.83), rough=0.14, metal=0.97)
mat_old_casing = make_simple_mat("OldThickCasing", (0.32, 0.19, 0.10), rough=0.42, metal=0.0)
mat_red_x = make_simple_mat("RedX", (0.75, 0.06, 0.06), rough=0.38, metal=0.0)
mat_oak = make_oak_floor_mat()
mat_door_core = make_simple_mat("DoorWoodCore", (0.52, 0.39, 0.24), rough=0.68, metal=0.0)


# =========================================================================
# 4. V2 ULTRA-DETAIL 3D ARCHITECTURAL GEOMETRY (HORIZONTAL CUTAWAY @ Z = 1.05m!)
# =========================================================================
# Coordinate System (meters):
#   +X = Right along wall (x = 0.0 is the exact hidden door jamb opening!)
#        x < 0.0 : Structural wall (wood studs + 2-ply gypsum + mud-in aluminum flange)
#        x > 0.0 : Door opening & Flush Hidden Door Panel (hinge side at x = 0.0025!)
#   -Y = Outward toward room (front flush plaster wall plane is y = -0.060!)
#        +Y = Deep into wall (wall thickness y in [-0.060, +0.060] = 120mm partition!)
#   +Z = Up from oak floor (z = 0.0 is floor; cutaway shows vertical jamb cleanly up to z = 1.65m!)

def add_beveled_box(name, size, loc, mat, bevel_w=0.0010, segs=3, edge_mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if edge_mat is not None:
        obj.data.materials.append(edge_mat)
        # Assign chalk core material to side/top/bottom cut faces (normals along X or Z!)
        for poly in obj.data.polygons:
            if abs(poly.normal.y) < 0.5:
                poly.material_index = 1
    if bevel_w > 0:
        bev = obj.modifiers.new("Bevel", "BEVEL")
        bev.width = bevel_w
        bev.segments = segs
        bev.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth()
    return obj


WALL_H = 2.45
CUT_Z = 1.24  # Clean horizontal architectural cutaway plane on left jamb so camera sees full internal stack!

# Architectural Room Context: Natural Oak Floor + Deep Back Corridor Wall + Seamless Ceiling-Height Gallery Wall!
for r in range(10):
    add_beveled_box(f"OakFloor_{r}", (3.2, 0.18, 0.015), (0.20, -0.08 - r * 0.182, -0.0075), mat_oak, bevel_w=0.001)
for r in range(6):
    add_beveled_box(f"OakBack_{r}", (3.2, 0.18, 0.015), (0.20, 0.10 + r * 0.182, -0.0075), mat_oak, bevel_w=0.001)

back_room_wall = add_beveled_box("InnerRoomWall", (4.5, 0.05, 3.6), (0.3, 1.45, 1.6), make_plaster_mat("InnerRoomPlaster", (0.42, 0.39, 0.35, 1.0), (0.54, 0.51, 0.46, 1.0)), bevel_w=0.0)
# Right flush wall past door opening (x > 0.785m, full height WALL_H = 2.45m, flush front y = -0.0643!)
right_wall = add_beveled_box("RightFlushWall", (1.6, 0.1286, WALL_H), (0.785 + 0.80, 0.0, WALL_H * 0.5), mat_plaster, bevel_w=0.0010)
# Top lintel flush wall above door (z from 1.764m up to full WALL_H = 2.45m -> ZERO top notch!)
top_lintel = add_beveled_box("TopLintelWall", (0.79, 0.1286, WALL_H - 1.764), (0.39, 0.0, 1.764 + (WALL_H - 1.764) * 0.5), mat_plaster, bevel_w=0.0010)
# Dark recessed shadow cavity behind the 3.5mm door perimeter gap so the minimal hidden-door outline reads razor-sharp!
shadow_top = add_beveled_box("ShadowGapTop", (0.79, 0.04, 0.014), (0.39, -0.036, 1.760), mat_epdm, bevel_w=0.0)
shadow_right = add_beveled_box("ShadowGapRight", (0.012, 0.04, 1.76), (0.783, -0.036, 0.88), mat_epdm, bevel_w=0.0)

# A) Structural Doubled Wood Door Jack Stud (목공 문틀 보강 각재, sliced cleanly at CUT_Z during cutaway!)
stud_jack = add_beveled_box("DoorJackStud", (0.048, 0.082, CUT_Z), (-0.046, 0.010, CUT_Z * 0.5), mat_stud, bevel_w=0.0015)
stud_king = add_beveled_box("DoorKingStud", (0.048, 0.082, CUT_Z), (-0.095, 0.010, CUT_Z * 0.5), mat_stud, bevel_w=0.0015)
stud_wall2 = add_beveled_box("WallStud2", (0.044, 0.082, CUT_Z), (-0.42, 0.010, CUT_Z * 0.5), mat_stud, bevel_w=0.0014)
back_gyp = add_beveled_box("BackGypsum", (0.95, 0.014, CUT_Z), (-0.495, 0.058, CUT_Z * 0.5), mat_gyp_paper2, bevel_w=0.0008, edge_mat=mat_gyp_core)

# Upper continuation of left wall above CUT_Z (exact flush y = -0.0643, full height to WALL_H = 2.45m!)
left_wall_upper = add_beveled_box("LeftWallUpper", (0.95, 0.1286, WALL_H - CUT_Z), (-0.479, 0.0, CUT_Z + (WALL_H - CUT_Z) * 0.5), mat_plaster, bevel_w=0.0010)
# Seamless left flush wall panel for Phase 5-6 hero (covers CUT_Z seam completely on hero reveal!)
left_hero_full = add_beveled_box("LeftHeroFullWall", (0.95, 0.0044, WALL_H - 0.030), (-0.479, -0.0623, 0.030 + (WALL_H - 0.030) * 0.5), mat_plaster, bevel_w=0.0006)
add_beveled_box("HeroShadowGapLeft", (0.95, 0.025, 0.030), (-0.479, -0.052, 0.015), mat_epdm, bevel_w=0.0)

# B) Front Gypsum 1P (석고보드 1P, 12mm, y in [-0.043, -0.031], DUAL MATERIAL PAPER + CHALK CORE!)
gyp_1p = add_beveled_box("FrontGypsum1P", (0.92, 0.012, CUT_Z), (-0.482, -0.037, CUT_Z * 0.5), mat_gyp_paper1, bevel_w=0.0007, edge_mat=mat_gyp_core)

# C) PRECISION EXTRUDED CONCEALED ALUMINUM HIDDEN DOOR FRAME (히든도어 매립 알루미늄 프레임!)
# Cross-section in (X, Y) extruded vertically along +Z (0.0 .. WALL_H)!
# Features:
#   - Structural box jamb sitting against jack stud at x = -0.022 .. 0.000, y = -0.056 .. +0.050
#   - Recessed door-stop rabbet at y = -0.016 (where flush 42mm door seats dead-flush with y = -0.060!)
#   - EPDM acoustic gasket slot + actual black EPDM rubber seal strip!
#   - Mud-in plaster wing flange extending LEFT along x = -0.022 .. -0.064 at y = -0.0565 (with real perforation holes!)
def build_hidden_door_alu_frame():
    # 2D cross-section in (x, y) meters
    pts_xy = [
        (-0.022,  0.048),   # inner back corner against stud
        ( 0.000,  0.048),   # inner opening back face
        ( 0.000, -0.014),   # door stop step!
        (-0.010, -0.014),   # recessed door pocket wall
        (-0.010, -0.056),   # front pocket edge (door closes to y = -0.059!)
        (-0.004, -0.056),   # razor-sharp 2.5mm architectural shadow lip!
        (-0.004, -0.060),   # flush plaster termination nose!
        (-0.062, -0.060),   # wide mud-in flange extending left over 2P gypsum!
        (-0.062, -0.0565),  # flange thickness 3.5mm
        (-0.022, -0.0565),  # flange step back into jamb
    ]
    mesh = bpy.data.meshes.new("HiddenDoorAluFrame")
    bm = bmesh.new()
    v_bot = [bm.verts.new((x, y, 0.0)) for (x, y) in pts_xy]
    v_top = [bm.verts.new((x, y, CUT_Z)) for (x, y) in pts_xy]
    n = len(pts_xy)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
        f.material_index = 0
    f_b = bm.faces.new(list(reversed(v_bot))); f_b.material_index = 1
    f_t = bm.faces.new(v_top); f_t.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("HiddenDoorAluFrame", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat_alu)
    obj.data.materials.append(mat_alu_cut)
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0005
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True); bpy.ops.object.shade_smooth(); obj.select_set(False)
    return obj


frame_group = bpy.data.objects.new("HiddenDoorFrameGroup", None)
scene.collection.objects.link(frame_group)
alu_frame = build_hidden_door_alu_frame()
alu_frame.parent = frame_group

# Black EPDM Acoustic Seal Gasket seated inside the door-stop step!
epdm_gasket = add_beveled_box("EPDMAcousticSeal", (0.0055, 0.0065, CUT_Z), (-0.003, -0.0155, CUT_Z * 0.5), mat_epdm, bevel_w=0.0012)
epdm_gasket.parent = frame_group

# Perforated Mud-In Flange Countersunk Screws (driven cleanly through flange into jack stud!)
screws_group = bpy.data.objects.new("FrameScrews", None)
scene.collection.objects.link(screws_group)
screws_group.parent = frame_group
for idx, sz in enumerate([0.45, 0.68, 0.90, 1.12]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.0046, depth=0.004, location=(-0.042, -0.0608, sz), rotation=(math.pi / 2, 0, 0))
    sc = bpy.context.active_object
    sc.name = f"FlangeScrew_{idx}"
    sc.data.materials.append(mat_hinge_dark)
    sc.parent = screws_group
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0022, depth=0.0046, location=(-0.042, -0.0610, sz), rotation=(math.pi / 2, 0, 0))
    sh = bpy.context.active_object
    sh.name = f"FlangeScrewHead_{idx}"
    sh.data.materials.append(mat_brass_bolt)
    sh.parent = screws_group

# D) Front Gypsum 2P (석고보드 2P, 13mm, y in [-0.056, -0.043], sits cleanly behind mud-in flange!)
gyp_2p = add_beveled_box("FrontGypsum2P", (0.90, 0.013, CUT_Z), (-0.472, -0.0495, CUT_Z * 0.5), mat_gyp_paper2, bevel_w=0.0007, edge_mat=mat_gyp_core)

# E) WOVEN FIBERGLASS MESH TAPE (유리섬유 메쉬 테이프 — bridges aluminum flange x=-0.062 & Gypsum 2P seam!)
mesh_tape = add_beveled_box("FiberglassMeshTape", (0.068, 0.0010, CUT_Z), (-0.054, -0.0612, CUT_Z * 0.5), mat_mesh_tape, bevel_w=0.0)

# F) FLUSH VENETIAN LIMEWASH PLASTER FINISH LAYER (y in [-0.064, -0.0605], buries flange & mesh tape seamlessly!)
plaster_finish = add_beveled_box("FlushPlasterFinish", (0.946, 0.0042, CUT_Z), (-0.477, -0.0622, CUT_Z * 0.5), mat_plaster, bevel_w=0.0006)

# Putty Trowel Tool (sweeps smoothly UP along the mesh-taped flange!)
trowel_grp = bpy.data.objects.new("PuttyTrowel", None)
scene.collection.objects.link(trowel_grp)
tr_blade = add_beveled_box("TrowelBlade", (0.14, 0.002, 0.12), (0, 0, 0), mat_steel_tool, bevel_w=0.0004)
tr_blade.parent = trowel_grp
tr_putty = add_beveled_box("TrowelPutty", (0.13, 0.008, 0.025), (0, 0.004, 0.045), mat_putty, bevel_w=0.002)
tr_putty.parent = trowel_grp
tr_handle = add_beveled_box("TrowelHandle", (0.026, 0.022, 0.13), (0, -0.032, -0.045), mat_stud, bevel_w=0.005)
tr_handle.rotation_euler = (math.radians(55), 0, 0)
tr_handle.parent = trowel_grp

# G) TRUE ARTICULATED 3D CONCEALED HINGE (Tectus-Style 3D 히든 경첩 @ z = 1.00m!)
#    Part 1: Frame-side concealed mortise housing cup + 3-axis brass adjustment screws (fixed to frame!)
#    Part 2: Articulated multi-link hinge arms rotating smoothly with door angle!
#    Part 3: Door-side concealed mortise cup (parented to door leaf!)
HINGE_Z = 1.00
hinge_frame_grp = bpy.data.objects.new("ConcealedHinge_FrameSide", None)
scene.collection.objects.link(hinge_frame_grp)
hinge_frame_grp.location = (-0.011, -0.036, HINGE_Z)

hf_body = add_beveled_box("HingeFrameCup", (0.018, 0.026, 0.135), (-0.007, 0.0, 0.0), mat_hinge_dark, bevel_w=0.0012)
hf_body.parent = hinge_frame_grp
hf_plate = add_beveled_box("HingeFrameFaceplate", (0.004, 0.028, 0.148), (0.002, 0.0, 0.0), mat_hinge_steel, bevel_w=0.0006)
hf_plate.parent = hinge_frame_grp
# 3-Axis Micro-Adjustment Brass Bolts (top & bottom of faceplate!)
for bz in (-0.056, -0.040, 0.040, 0.056):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0038, depth=0.005, location=(0.0035, 0.0, bz), rotation=(0, math.pi / 2, 0))
    bolt = bpy.context.active_object
    bolt.name = f"Hinge3AxisBolt_{bz:.3f}"
    bolt.data.materials.append(mat_brass_bolt)
    bolt.parent = hinge_frame_grp

# Articulated Dual Pivot Link Arm (bridges frame cup -> door cup strictly INSIDE the concealed mortise gap!)
hinge_arm_grp = bpy.data.objects.new("ConcealedHinge_Arm", None)
scene.collection.objects.link(hinge_arm_grp)
hinge_arm_grp.location = (-0.008, -0.035, HINGE_Z)
for az in (-0.018, 0.018):
    arm = add_beveled_box(f"HingeLinkArm_{az:.3f}", (0.026, 0.008, 0.015), (0.013, 0.0, az), mat_hinge_steel, bevel_w=0.0008)
    arm.parent = hinge_arm_grp
bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.0038, depth=0.064, location=(0.013, 0.0, 0.0))
pin = bpy.context.active_object
pin.name = "HingePivotPin"
pin.data.materials.append(mat_brass_bolt)
pin.parent = hinge_arm_grp

# H) FLUSH HIDDEN DOOR LEAF (INWARD-SWING true concealed-hinge pivot at INNER jamb edge (-0.002, -0.0212, 0)!)
#    When closed (angle = 0°):
#      Door front face sits at y = -0.0642 (DEAD FLUSH 0.2mm with plaster wall front y = -0.0644!)
#      Door spans X in [0.000, +0.781] -> symmetrical crisp 4.0mm architectural shadow reveal left & right!
#    When open (+52° INWARD):
#      Door front-left edge swings cleanly to (+0.033, -0.044) exposing the 3D concealed hinge inside the jamb gap with ZERO poke-through!
door_pivot = bpy.data.objects.new("HiddenDoorPivot", None)
scene.collection.objects.link(door_pivot)
door_pivot.location = (-0.002, -0.0212, 0.0)

# Door core (42mm thick solid engineered core, height = 1.752m -> crisp 3.5mm top reveal under top_lintel!)
door_leaf = add_beveled_box("HiddenDoorLeaf", (0.781, 0.042, 1.752), (0.3925, -0.022, 1.752 * 0.5 + 0.006), mat_door_face, bevel_w=0.0009, edge_mat=mat_door_core)
door_leaf.parent = door_pivot

# Door-side concealed hinge mortise plate (bright brushed stainless on left hinge edge!)
hd_plate = add_beveled_box("HingeDoorFaceplate", (0.004, 0.026, 0.145), (0.002, -0.022, HINGE_Z), mat_steel_tool, bevel_w=0.0006)
hd_plate.parent = door_pivot

# Minimalist Matte-Black Rosette-Less Lever Handle (STRICTLY on RIGHT edge of front face!)
handle_grp = bpy.data.objects.new("MinimalLeverHandle", None)
scene.collection.objects.link(handle_grp)
handle_grp.parent = door_pivot
handle_grp.location = (0.695, -0.043, 0.96)
h_neck = add_beveled_box("HandleNeck", (0.018, 0.036, 0.018), (0.0, -0.018, 0.0), mat_matte_black, bevel_w=0.002)
h_neck.parent = handle_grp
h_lever = add_beveled_box("HandleLever", (0.135, 0.015, 0.018), (-0.058, -0.038, 0.0), mat_matte_black, bevel_w=0.0025)
h_lever.parent = handle_grp

# Sleek recessed black shadow-gap baseboard along right wall & left wall for ultra-consistent Woojin high-end aesthetic!
add_beveled_box("HeroShadowGapRight", (1.4, 0.025, 0.030), (0.785 + 0.70, -0.052, 0.015), mat_epdm, bevel_w=0.0)

# I) Old Thick Protruding Wooden Door Casing (0.0s - 3.2s contrast -> Red X -> lifts cleanly away!)
old_casing_grp = bpy.data.objects.new("OldDoorCasingGroup", None)
scene.collection.objects.link(old_casing_grp)
old_c = add_beveled_box("OldThickCasing", (0.075, 0.024, WALL_H), (-0.038, -0.076, WALL_H * 0.5), mat_old_casing, bevel_w=0.0025)
old_c.parent = old_casing_grp
redx_grp = bpy.data.objects.new("OldCasingRedX", None)
scene.collection.objects.link(redx_grp)
redx_grp.parent = old_casing_grp
redx_grp.location = (-0.038, -0.090, 1.00)
rx1 = add_beveled_box("RX1", (0.068, 0.003, 0.011), (0, 0, 0), mat_red_x, bevel_w=0.0004); rx1.rotation_euler = (0, math.pi / 4, 0); rx1.parent = redx_grp
rx2 = add_beveled_box("RX2", (0.068, 0.003, 0.011), (0, 0, 0), mat_red_x, bevel_w=0.0004); rx2.rotation_euler = (0, -math.pi / 4, 0); rx2.parent = redx_grp


# =========================================================================
# 5. CINEMA STUDIO LIGHTING + ARCHITECTURAL SUNLIGHT GOBO + WARM ROOM DEPTH
# =========================================================================
def add_area_light(name, loc, rot_deg, energy, color, sx, sy, spread_deg=180):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx; ld.size_y = sy
    ld.energy = energy; ld.color = color
    ld.spread = math.radians(spread_deg)
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lo, ld


# Main raking architectural window light (tighter 75° spread creates dramatic editorial gallery shadow lines!)
key_obj, key_light = add_area_light("ArchWindowKey", (-1.10, -1.35, 1.85), (58, 0, -38), 145.0, (1.0, 0.95, 0.89), 1.2, 1.9, spread_deg=85)
# Cool skylight fill from right-front
fill_obj, fill_light = add_area_light("SkylightFill", (1.35, -1.25, 1.45), (65, 0, 38), 38.0, (0.86, 0.92, 1.0), 1.3, 1.6, spread_deg=140)
# Warm 3000K interior room glow behind the hidden door (creates gorgeous warm contrast when door opens!)
room_obj, room_light = add_area_light("WarmInnerRoomGlow", (0.45, 0.72, 1.55), (120, 0, 15), 55.0, (1.0, 0.76, 0.48), 0.9, 1.1, spread_deg=120)
# Dedicated macro highlight light for the 3D Concealed Hinge & brass 3-axis adjustment bolts!
hinge_light_obj, hinge_light = add_area_light("HingeDetailLight", (0.32, -0.25, 1.20), (62, 0, 42), 18.0, (1.0, 0.97, 0.92), 0.35, 0.45, spread_deg=75)


# =========================================================================
# 6. MULTI-FOCAL CINEMA CAMERA (38mm wide -> 80mm macro hinge -> 50mm hero!)
# =========================================================================
cam_data = bpy.data.cameras.new("V2ArchCam")
cam_data.sensor_width = 36.0
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 4.2
cam_obj = bpy.data.objects.new("V2ArchCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj


# =========================================================================
# 7. DETERMINISTIC 24.0s V2 ULTRA-DETAIL TIMELINE: set_scene_at(t)
# =========================================================================
def clamp01(v): return max(0.0, min(1.0, v))
def ease_io(t): t = clamp01(t); return 4*t*t*t if t < 0.5 else 1 - ((-2*t + 2) ** 3) / 2
def ease_out(t): t = clamp01(t); return 1 - ((1 - t) ** 3)
def lerp(a, b, t): return a + (b - a) * t
def remap(v, a, b): return clamp01((v - a) / (b - a))


def set_vis(obj, vis: bool):
    obj.hide_render = not vis
    obj.hide_viewport = not vis
    for ch in obj.children:
        set_vis(ch, vis)


def aim_camera(pos: Vector, target: Vector, lens_mm: float = 50.0):
    cam_obj.location = pos
    direction = target - pos
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens_mm
    cam_data.dof.focus_distance = direction.length


def set_door_angle(deg: float):
    """Articulate flush door leaf + 3D Tectus concealed hinge cleanly (INWARD +Y swing around inner pivot: hinge ALWAYS left, handle ALWAYS right, ZERO poke-through, ZERO camera clip!)."""
    rad = math.radians(deg)
    door_pivot.rotation_euler = (0.0, 0.0, rad)
    # Link arm unfolds strictly inside the jamb-to-door mortise gap (behind y=-0.035) and retracts completely inside cup when closed!
    u_open = clamp01(deg / 52.0)
    hinge_arm_grp.location = (-0.008, -0.035, HINGE_Z)
    hinge_arm_grp.rotation_euler = (0.0, 0.0, rad * 0.14)
    hinge_arm_grp.scale = (lerp(0.12, 1.0, u_open), 1.0, 1.0)
    set_vis(hinge_arm_grp, deg > 3.5)


def set_scene_at(t: float):
    # Reset defaults
    set_vis(old_casing_grp, False); old_casing_grp.location = (0, 0, 0)
    set_vis(redx_grp, False)
    set_vis(frame_group, True); frame_group.location = (0, 0, 0)
    screws_group.location = (0, 0, 0)
    set_vis(gyp_1p, True)
    set_vis(gyp_2p, True); gyp_2p.location = (-0.472, -0.0495, CUT_Z * 0.5)
    set_vis(mesh_tape, True); mesh_tape.location = (-0.054, -0.0612, CUT_Z * 0.5)
    set_vis(plaster_finish, True); plaster_finish.location = (-0.477, -0.0622, CUT_Z * 0.5)
    set_vis(left_wall_upper, False)
    set_vis(left_hero_full, False)
    set_vis(top_lintel, False)
    set_vis(trowel_grp, False)
    set_vis(hinge_frame_grp, True); hinge_frame_grp.location = (-0.011, -0.036, HINGE_Z)
    set_vis(hinge_arm_grp, True)
    set_vis(door_pivot, True)
    door_pivot.location = (-0.002, -0.0212, 0.0)
    set_door_angle(0.0)
    hinge_light.energy = 0.0

    pos = Vector((0.18, -0.95, 1.38))
    tgt = Vector((-0.02, -0.02, 1.15))
    lens = 48.0

    if t < 3.4:
        # PHASE 1 (0.0 - 3.4s): Old protruding dark wood door casing -> Red X -> lifts away!
        set_vis(old_casing_grp, True)
        set_vis(redx_grp, 0.8 <= t < 2.6)
        set_vis(left_wall_upper, True)
        set_vis(left_hero_full, True)
        set_vis(top_lintel, True)
        set_vis(frame_group, False)
        set_vis(mesh_tape, False)
        set_vis(hinge_frame_grp, False)
        set_vis(hinge_arm_grp, False)
        set_door_angle(0.0)

        u = ease_io(remap(t, 0.0, 3.4))
        pos = Vector((lerp(0.32, 0.28, u), lerp(-1.45, -0.72, u), lerp(1.06, 1.48, u)))
        tgt = Vector((lerp(0.08, -0.03, u), -0.04, lerp(1.00, 1.16, u)))
        lens = lerp(40.0, 48.0, u)

        u_out = ease_io(remap(t, 2.2, 3.3))
        old_casing_grp.location = (0.0, -u_out * 0.75, 0.0)
    elif t < 7.8:
        # PHASE 2 (3.4 - 7.8s): 32° ARCHITECTURAL TOP-DOWN CUTAWAY! Shows Wood Jack Stud + Gypsum 1P/2P + CNC Aluminum Frame locking in!
        set_vis(mesh_tape, False)
        set_vis(plaster_finish, False)
        set_vis(hinge_frame_grp, False)
        set_vis(hinge_arm_grp, False)
        set_vis(door_pivot, False)

        u = ease_io(remap(t, 3.4, 5.0))
        pos = Vector((lerp(0.28, 0.24, u), lerp(-0.72, -0.52, u), lerp(1.48, 1.54, u)))
        tgt = Vector((-0.035, -0.01, 1.16))
        lens = lerp(48.0, 54.0, u)

        u_fr = ease_out(remap(t, 3.6, 5.6))
        frame_group.location = (lerp(0.26, 0.0, u_fr), lerp(-0.14, 0.0, u_fr), 0.0)
        u_sc = ease_out(remap(t, 5.8, 7.2))
        screws_group.location = (0.0, lerp(-0.08, 0.0, u_sc), 0.0)
    elif t < 12.6:
        # PHASE 3 (7.8 - 12.6s): WOVEN FIBERGLASS MESH TAPE + PUTTY TROWEL over aluminum mud-in flange -> Dead-flush plaster!
        set_vis(hinge_frame_grp, False)
        set_vis(hinge_arm_grp, False)
        set_vis(door_pivot, False)

        u = ease_io(remap(t, 7.8, 9.2))
        pos = Vector((lerp(0.24, 0.16, u), lerp(-0.52, -0.58, u), lerp(1.54, 1.44, u)))
        tgt = Vector((-0.055, -0.04, 1.12))
        lens = 50.0

        u_mt = ease_out(remap(t, 7.9, 9.4))
        mesh_tape.location = (-0.054, -0.0612 - lerp(0.08, 0.0, u_mt), CUT_Z * 0.5 + lerp(0.35, 0.0, u_mt))

        if 9.5 <= t < 11.6:
            set_vis(trowel_grp, True)
            u_tr = ease_io(remap(t, 9.6, 11.4))
            trowel_grp.location = (-0.054, -0.078, lerp(0.75, 1.22, u_tr))
            trowel_grp.rotation_euler = (math.radians(-16), 0, math.radians(-6))

        set_vis(plaster_finish, t >= 10.6)
        u_pl = ease_io(remap(t, 10.6, 12.2))
        plaster_finish.location = (-0.477, -0.0622 - lerp(0.05, 0.0, u_pl), CUT_Z * 0.5)
    elif t < 17.4:
        # PHASE 4 (12.6 - 17.4s):
        #   4A (12.6 - 14.8s): Clean unobstructed close-up of 3D Tectus concealed hinge & brass bolts seating into left jamb mortise (door NOT mounted yet)
        #   4B (14.8 - 17.4s): Camera pulls back cleanly to full architectural frame (y=-1.85, 38mm) as flush door mounts at +52° INWARD open (left hinge + right black handle + warm inner room all crystal clear!)
        set_vis(left_wall_upper, True)
        set_vis(left_hero_full, True)
        set_vis(top_lintel, True)
        hinge_light.energy = 6.5

        if t < 14.6:
            u = ease_io(remap(t, 12.6, 14.2))
            pos = Vector((lerp(0.16, 0.34, u), lerp(-0.58, -0.62, u), lerp(1.44, 1.05, u)))
            tgt = Vector((lerp(-0.055, -0.005, u), -0.035, lerp(1.12, 1.00, u)))
            lens = lerp(50.0, 54.0, u)
        else:
            u2 = ease_io(remap(t, 14.6, 16.5))
            pos = Vector((lerp(0.34, 0.42, u2), lerp(-0.62, -1.85, u2), lerp(1.05, 1.03, u2)))
            tgt = Vector((lerp(-0.005, 0.34, u2), -0.035, lerp(1.00, 0.98, u2)))
            lens = lerp(54.0, 38.0, u2)

        u_hg = ease_out(remap(t, 12.8, 14.2))
        hinge_frame_grp.location = (-0.011 + lerp(0.10, 0.0, u_hg), -0.036 - lerp(0.03, 0.0, u_hg), HINGE_Z)

        set_door_angle(52.0)
        set_vis(hinge_arm_grp, True)
        if t < 14.8:
            # Show folded/extended hinge arm gliding in cleanly with the frame cup
            hinge_arm_grp.location = (-0.008 + lerp(0.10, 0.0, u_hg), -0.035 - lerp(0.03, 0.0, u_hg), HINGE_Z)
            hinge_arm_grp.scale = (0.72, 1.0, 1.0)
            set_vis(door_pivot, False)
        else:
            set_vis(door_pivot, True)
            u_dr = ease_out(remap(t, 14.8, 16.3))
            door_pivot.location = (-0.002 + lerp(0.09, 0.0, u_dr), -0.0212 + lerp(0.10, 0.0, u_dr), 0.0)
    elif t < 20.8:
        # PHASE 5 (17.4 - 20.8s): SMOOTH INWARD -> DEAD-FLUSH CLOSING (+52° -> 0°)!
        # Camera gently pulls back from y=-1.85 to y=-2.55 — FULL door visible start to finish, hinge ALWAYS on LEFT, matte-black lever ALWAYS on RIGHT!
        set_vis(left_wall_upper, True)
        set_vis(left_hero_full, True)
        set_vis(top_lintel, True)
        hinge_light.energy = lerp(6.5, 0.0, remap(t, 17.4, 19.2))
        u_cam = ease_io(remap(t, 17.4, 20.5))
        pos = Vector((lerp(0.42, 0.36, u_cam), lerp(-1.85, -2.55, u_cam), lerp(1.03, 1.02, u_cam)))
        tgt = Vector((lerp(0.34, 0.38, u_cam), -0.04, lerp(0.98, 0.96, u_cam)))
        lens = lerp(38.0, 36.0, u_cam)

        u_close = ease_io(remap(t, 17.5, 20.4))
        set_door_angle(lerp(52.0, 0.0, u_close))
    else:
        # PHASE 6 (20.8 - 24.0s): LUXURY MINIMALIST GALLERY HERO! Full seamless wall + hidden door + razor 3.5mm shadow line + black lever handle!
        set_vis(left_wall_upper, True)
        set_vis(left_hero_full, True)
        set_vis(top_lintel, True)
        set_door_angle(0.0)
        u_h = ease_io(remap(t, 20.8, 24.0))
        pos = Vector((lerp(0.36, 0.05, u_h), lerp(-2.55, -2.72, u_h), lerp(1.02, 1.04, u_h)))
        tgt = Vector((lerp(0.38, 0.36, u_h), -0.05, 0.96))
        lens = 36.0

    aim_camera(pos, tgt, lens)


# =========================================================================
# 8. RENDER EXECUTION
# =========================================================================
t0 = time.time()
if args.mode == "qa6":
    qa_ts = [1.4, 5.4, 9.0, 10.6, 15.8, 22.6]
    for idx, tv in enumerate(qa_ts):
        ts0 = time.time()
        set_scene_at(tv)
        fp = OUT_DIR / f"v2_qa_{idx:02d}_{tv:.1f}s.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        print(f"  [V2 QA6 {idx+1}/6] t={tv:.1f}s -> {fp.name} ({time.time() - ts0:.2f}s)")
    print(f"=== V2 HIDDEN DOOR QA6 DONE in {time.time() - t0:.1f}s ===")
elif args.mode == "qa_p2":
    qa_ts = [13.8, 16.0, 18.0, 19.2, 20.4, 22.6]
    for idx, tv in enumerate(qa_ts):
        set_scene_at(tv)
        fp = OUT_DIR / f"p2_fix_{idx:02d}_{tv:.1f}s.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
    print(f"=== P2 FIX QA DONE in {time.time() - t0:.1f}s ===")
else:
    n_frames = int(round(args.duration * args.fps))
    frames_dir = OUT_DIR / "frames"
    frames_dir.mkdir(exist_ok=True)
    for idx in range(args.start_frame, n_frames):
        fp = frames_dir / f"f_{idx:05d}.jpg"
        if args.start_frame == 0 and fp.exists() and fp.stat().st_size > 10000:
            continue
        tv = idx / args.fps
        set_scene_at(tv)
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        if idx % 24 == 0 or idx == n_frames - 1:
            elapsed = time.time() - t0
            done_n = max(1, idx - args.start_frame + 1)
            rate = done_n / max(0.1, elapsed)
            eta = (n_frames - idx - 1) / max(0.01, rate)
            print(f"  [V2 Cycles {idx+1}/{n_frames}] t={tv:.1f}s | {elapsed:.1f}s | ETA {eta:.0f}s")
    print(f"=== V2 FULL RENDER ({args.start_frame}..{n_frames}) DONE in {time.time() - t0:.1f}s ===")
