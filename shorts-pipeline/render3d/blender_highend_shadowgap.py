r"""
Woojin Total Housing — Blender 5.3.1 Cycles Path-Traced High-End Architectural Cutaway
======================================================================================
Subject: 하이엔드 매립형 마이너스 걸레받이 (섀도우갭 알루미늄 비드) + 히든 3000K 간접 LED
Engine:  Cycles GPU (CUDA/OPTIX on GTX 1660 Ti) + OpenImageDenoise + AgX Filmic
Features:
  - True multi-bounce Global Illumination (3000K blackbody LED -> oak floor -> limewash wall)
  - Real Bevel modifiers on EVERY structural & finish component (zero sharp CG edges)
  - Individual beveled wide-plank oak floorboards with physical V-grooves & acoustic underlayment
  - Procedural 3D multi-scale PBR shaders (Venetian limewash plaster, oak wood grain, concrete aggregate,
    pine framing studs, gypsum board, brushed titanium-charcoal anodized aluminum, dark walnut louvers)
  - Exact 24.0s (576 frames @ 24fps) deterministic animation matching synced ASMR & Korean narration

Usage:
  blender.exe --background --python blender_highend_shadowgap.py -- --mode qa6 --out-dir <dir>
  blender.exe --background --python blender_highend_shadowgap.py -- --mode full --fps 24 --samples 32 --out-dir <dir>
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

# Parse CLI args after "--"
argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["qa6", "full"], default="qa6")
parser.add_argument("--fps", type=int, default=24)
parser.add_argument("--duration", type=float, default=24.0)
parser.add_argument("--samples", type=int, default=36)
parser.add_argument("--width", type=int, default=1080)
parser.add_argument("--height", type=int, default=1920)
parser.add_argument("--out-dir", required=True)
args = parser.parse_args(argv)

OUT_DIR = Path(args.out_dir)
OUT_DIR.mkdir(parents=True, exist_ok=True)


# =========================================================================
# 1. CLEAN SCENE + CYCLES GPU (CUDA/OPTIX) + AgX COLOR MANAGEMENT
# =========================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

# Enable NVIDIA GTX 1660 Ti (prefer OPTIX -> CUDA)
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
scene.cycles.adaptive_threshold = 0.035
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = "OPTIX" if gpu_backend == "OPTIX" else "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
except Exception:
    pass
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.sample_clamp_indirect = 6.0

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
scene.view_settings.exposure = 0.15

print(f"[Blender Cycles] GPU={gpu_backend} | {args.width}x{args.height} | samples={args.samples}")


# =========================================================================
# 2. PROCEDURAL WORLD STUDIO ENVIRONMENT (Warm Architectural Soft Daylight)
# =========================================================================
world = bpy.data.worlds.new("ArchStudioWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()

w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.64, 0.61, 0.56, 1.0)  # Soft warm architectural greige ambient
w_bg.inputs["Strength"].default_value = 0.42
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


# =========================================================================
# 3. PHOTOREALISTIC PROCEDURAL 3D CYCLES SHADERS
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


def make_limewash_plaster_mat():
    m, nt, bsdf, _ = _new_mat("LimewashPlaster")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Macro Venetian trowel clouds
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 3.2
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.62
    # Micro mineral plaster grain
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 95.0
    n2.inputs["Detail"].default_value = 10.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.58, 0.55, 0.50, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.72, 0.69, 0.64, 1.0)

    r_rough = nt.nodes.new("ShaderNodeMapRange")
    r_rough.inputs["From Min"].default_value = 0.2
    r_rough.inputs["From Max"].default_value = 0.8
    r_rough.inputs["To Min"].default_value = 0.68
    r_rough.inputs["To Max"].default_value = 0.90

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.002

    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(n1.outputs["Fac"], r_rough.inputs["Value"])
    nt.links.new(r_rough.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_oak_wood_mat(name="NaturalOak", dark_factor=1.0, seed_offset=0.0):
    m, nt, bsdf, _ = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (seed_offset * 3.7, seed_offset * 1.9, seed_offset * 2.3)
    mp.inputs["Scale"].default_value = (0.85, 7.5, 6.2)  # Natural subtle European white-oak grain along X!

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 2.1
    wave.inputs["Distortion"].default_value = 8.2
    wave.inputs["Detail"].default_value = 8.0
    wave.inputs["Detail Scale"].default_value = 2.6

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.16
    ramp.color_ramp.elements[0].color = (0.28 * dark_factor, 0.195 * dark_factor, 0.120 * dark_factor, 1.0)
    ramp.color_ramp.elements[1].position = 0.84
    ramp.color_ramp.elements[1].color = (0.44 * dark_factor, 0.32 * dark_factor, 0.205 * dark_factor, 1.0)

    r_rough = nt.nodes.new("ShaderNodeMapRange")
    r_rough.inputs["To Min"].default_value = 0.32
    r_rough.inputs["To Max"].default_value = 0.56

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.0018

    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(wave.outputs["Fac"], r_rough.inputs["Value"])
    nt.links.new(r_rough.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Coat Weight"].default_value = 0.12
    bsdf.inputs["Coat Roughness"].default_value = 0.25
    return m


def make_walnut_louver_mat():
    m, nt, bsdf, _ = _new_mat("DarkWalnutLouver")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (14.0, 14.0, 1.5)  # Vertical wood grain along Z!
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 3.8
    wave.inputs["Distortion"].default_value = 4.5
    wave.inputs["Detail"].default_value = 8.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.065, 0.036, 0.020, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.165, 0.095, 0.052, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.10
    bump.inputs["Distance"].default_value = 0.0012

    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.38
    bsdf.inputs["Coat Weight"].default_value = 0.15
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_concrete_mat():
    m, nt, bsdf, _ = _new_mat("StructuralConcrete")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 18.0
    n1.inputs["Detail"].default_value = 12.0
    n1.inputs["Roughness"].default_value = 0.72
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 65.0

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.25

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.14, 0.135, 0.13, 1.0)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.30, 0.29, 0.275, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.004

    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(n1.outputs["Fac"], mix.inputs["A"])
    nt.links.new(vor.outputs["Distance"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    nt.links.new(mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_pine_stud_mat():
    m, nt, bsdf, _ = _new_mat("PineFramingStud")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (14.0, 14.0, 1.8)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 4.5
    wave.inputs["Distortion"].default_value = 4.0
    wave.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.42, 0.28, 0.15, 1.0)
    ramp.color_ramp.elements[1].color = (0.64, 0.47, 0.28, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.65
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_gypsum_mat(name, col_a, col_b):
    m, nt, bsdf, _ = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 80.0
    n.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = col_a
    ramp.color_ramp.elements[1].color = col_b
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.09
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.84
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_anodized_aluminum_mat():
    m, nt, bsdf, _ = _new_mat("AnodizedTitaniumAluminum")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 180.0, 180.0)  # Fine longitudinal brushed extrusion grain along X!
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 6.0
    n.inputs["Detail"].default_value = 8.0
    r_rough = nt.nodes.new("ShaderNodeMapRange")
    r_rough.inputs["To Min"].default_value = 0.20
    r_rough.inputs["To Max"].default_value = 0.34
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.0006
    bsdf.inputs["Base Color"].default_value = (0.11, 0.115, 0.125, 1.0)  # Rich architectural bronze-charcoal titanium!
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Anisotropic"].default_value = 0.45
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], r_rough.inputs["Value"])
    nt.links.new(r_rough.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_cnc_alu_edge_mat():
    m, nt, bsdf, _ = _new_mat("AluminumCutEdge")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.65, 0.68, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.22
    return m


def make_led_3000k_mat():
    m, nt, bsdf, _ = _new_mat("COB_LED_3000K")
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs["Temperature"].default_value = 3000.0
    bsdf.inputs["Base Color"].default_value = (1.0, 0.92, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.2
    nt.links.new(bb.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.0  # Animated!
    return m, bsdf


def make_diffuser_mat():
    m, nt, bsdf, _ = _new_mat("MilkyPCDiffuser")
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs["Temperature"].default_value = 3000.0
    bsdf.inputs["Base Color"].default_value = (0.95, 0.93, 0.89, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.26
    bsdf.inputs["Transmission Weight"].default_value = 0.35
    bsdf.inputs["Subsurface Weight"].default_value = 0.25
    nt.links.new(bb.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.0  # Animated!
    return m, bsdf


def make_simple_mat(name, color, roughness=0.4, metallic=0.0):
    m, nt, bsdf, _ = _new_mat(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return m, bsdf


mat_plaster = make_limewash_plaster_mat()
mat_concrete = make_concrete_mat()
mat_pine = make_pine_stud_mat()
mat_gyp1 = make_gypsum_mat("Gypsum1P", (0.50, 0.44, 0.36, 1.0), (0.60, 0.54, 0.45, 1.0))
mat_gyp2 = make_gypsum_mat("Gypsum2P", (0.72, 0.70, 0.66, 1.0), (0.80, 0.78, 0.74, 1.0))
mat_alu = make_anodized_aluminum_mat()
mat_alu_cap = make_cnc_alu_edge_mat()
mat_walnut = make_walnut_louver_mat()
mat_led, bsdf_led = make_led_3000k_mat()
mat_diffuser, bsdf_diffuser = make_diffuser_mat()
mat_foam, _ = make_simple_mat("AcousticFoam", (0.04, 0.045, 0.05), roughness=0.92)
mat_screw, _ = make_simple_mat("BlackOxideScrew", (0.06, 0.065, 0.075), roughness=0.28, metallic=0.90)
mat_steel, _ = make_simple_mat("PolishedSteel", (0.76, 0.78, 0.80), roughness=0.16, metallic=0.96)
mat_old_base, bsdf_old_base = make_simple_mat("OldBaseboard", (0.86, 0.84, 0.79), roughness=0.34)
mat_red_x, bsdf_red_x = make_simple_mat("RedX", (0.75, 0.06, 0.06), roughness=0.4)
mat_putty, _ = make_simple_mat("JointPutty", (0.88, 0.86, 0.82), roughness=0.72)

oak_mats = [make_oak_wood_mat(f"OakPlank_{i}", dark_factor=0.90 + 0.06 * (i % 4), seed_offset=i * 1.7) for i in range(6)]


# =========================================================================
# 4. EXACT ARCHITECTURAL BEVELED 3D GEOMETRY (METERS, CUTAWAY AT X = 0.0!)
# =========================================================================
def add_beveled_box(name, size, loc, mat, bevel_w=0.0012, segs=3):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel_w > 0:
        bev = obj.modifiers.new("Bevel", "BEVEL")
        bev.width = bevel_w
        bev.segments = segs
        bev.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth()
    return obj


WALL_LEN = 1.65  # 1.65m architectural section
WALL_H = 1.45    # 1.45m wall height
WALL_CX = WALL_LEN * 0.5

# Clean warm architectural backdrop wall behind cutaway (bright warm tone for crisp top-right transparent black logo!)
backdrop = add_beveled_box("StudioBackdrop", (5.0, 0.05, 4.0), (0.5, 0.90, 1.2), mat_plaster, bevel_w=0.0)

# Concrete structural sub-slab (z in [-0.11, -0.017])
sub_slab = add_beveled_box("ConcreteSubSlab", (WALL_LEN + 0.5, 1.4, 0.093), (WALL_CX + 0.25, -0.58, -0.0635), mat_concrete, bevel_w=0.002)

# Charcoal acoustic foam underlayment pad (z in [-0.017, -0.014])
foam_pad = add_beveled_box("AcousticFoamPad", (WALL_LEN + 0.4, 1.25, 0.003), (WALL_CX + 0.20, -0.682, -0.0155), mat_foam, bevel_w=0.0005)

# A) Structural Reinforced Concrete Wall (y in [0.000, +0.090])
concrete_wall = add_beveled_box("ConcreteWall", (WALL_LEN, 0.090, WALL_H), (WALL_CX, 0.045, WALL_H * 0.5 - 0.017), mat_concrete, bevel_w=0.002)

# B) Kiln-Dried Pine Wood Framing Studs (목공 각재 38x38mm, y in [-0.038, 0.000])
studs_parent = bpy.data.objects.new("WoodStuds", None)
scene.collection.objects.link(studs_parent)
for i, sx in enumerate([0.019, 0.36, 0.72, 1.08, 1.44]):
    st = add_beveled_box(f"Stud_{i}", (0.038, 0.038, WALL_H), (sx, -0.019, WALL_H * 0.5 - 0.017), mat_pine, bevel_w=0.0014)
    st.parent = studs_parent
bot_plate = add_beveled_box("BottomPlate", (WALL_LEN, 0.038, 0.036), (WALL_CX, -0.019, 0.001), mat_pine, bevel_w=0.0012)
bot_plate.parent = studs_parent

# C) 1st Layer Gypsum Board (석고보드 1P, 14mm, y in [-0.052, -0.038], z >= 0.002)
gyp1 = add_beveled_box("Gypsum1P", (WALL_LEN, 0.014, WALL_H), (WALL_CX, -0.045, WALL_H * 0.5 + 0.002), mat_gyp1, bevel_w=0.0008)


# D) PRECISION EXTRUDED ANODIZED ALUMINUM SHADOW-GAP LED Z-PROFILE!
# Exact 2D CAD cross-section in (Y, Z) extruded cleanly along +X from 0.0 to WALL_LEN!
def build_aluminum_z_channel():
    # Profile coordinates in (y, z) meters (note: -Y is outward into room!)
    pts_yz = [
        (-0.0520, 0.0000),  # back bottom against gypsum 1P
        (-0.0555, 0.0000),  # inner reveal back wall
        (-0.0555, 0.0380),  # shadow-gap ceiling (38mm reveal height!)
        (-0.0725, 0.0380),  # LED recess ceiling
        (-0.0725, 0.0315),  # downward anti-glare baffle lip!
        (-0.0760, 0.0315),  # razor-sharp front reveal nose!
        (-0.0760, 0.0980),  # upper mud-in plaster flange!
        (-0.0730, 0.0980),
        (-0.0730, 0.0420),  # precision shelf supporting Gypsum 2P!
        (-0.0520, 0.0420),
    ]
    mesh = bpy.data.meshes.new("AluminumShadowGapChannel")
    bm = bmesh.new()
    v_start = [bm.verts.new((0.0, y, z)) for (y, z) in pts_yz]
    v_end = [bm.verts.new((WALL_LEN, y, z)) for (y, z) in pts_yz]
    n = len(pts_yz)
    # Extruded side walls (material index 0 = Anodized Titanium)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((v_start[i], v_end[i], v_end[j], v_start[j]))
        f.material_index = 0
    # Cross-section end caps (material index 1 = Bright CNC-cut aluminum edge!)
    f_cap0 = bm.faces.new(list(reversed(v_start)))
    f_cap0.material_index = 1
    f_cap1 = bm.faces.new(v_end)
    f_cap1.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("AluminumShadowGapChannel", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat_alu)
    obj.data.materials.append(mat_alu_cap)
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0005
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


alu_parent = bpy.data.objects.new("AluminumChannelGroup", None)
scene.collection.objects.link(alu_parent)
alu_mesh = build_aluminum_z_channel()
alu_mesh.parent = alu_parent

# Countersunk black-oxide anchor screws
screws_parent = bpy.data.objects.new("AnchorScrews", None)
scene.collection.objects.link(screws_parent)
screws_parent.parent = alu_parent
for i, sx in enumerate([0.019, 0.36, 0.72, 1.08]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.0042, depth=0.003, location=(sx, -0.0562, 0.019), rotation=(math.pi / 2, 0, 0))
    sc = bpy.context.active_object
    sc.name = f"BlackScrew_{i}"
    sc.data.materials.append(mat_screw)
    sc.parent = screws_parent

# E) 2nd Layer Gypsum Board (석고보드 2P, 18mm, rests flush on z = 0.042, y in [-0.0725, -0.052])
gyp2 = add_beveled_box("Gypsum2P", (WALL_LEN, 0.0205, WALL_H), (WALL_CX, -0.06225, 0.042 + WALL_H * 0.5), mat_gyp2, bevel_w=0.0008)

# F) Flush Venetian Limewash Plaster Finish (8mm skim + limewash, y in [-0.084, -0.0762], buries aluminum flange cleanly!)
plaster_wall = add_beveled_box("LimewashFinishWall", (WALL_LEN, 0.0078, WALL_H), (WALL_CX, -0.0801, 0.0315 + WALL_H * 0.5), mat_plaster, bevel_w=0.0008)

# Luxury Vertical Walnut Louver Feature Wall (starts cleanly at x = 0.50m, visible during final gallery sweep!)
louver_parent = bpy.data.objects.new("WalnutLouvers", None)
scene.collection.objects.link(louver_parent)
for i in range(18):
    sx = 0.52 + i * 0.044
    slat = add_beveled_box(f"WalnutSlat_{i}", (0.026, 0.016, WALL_H - 0.038), (sx, -0.092, 0.035 + (WALL_H - 0.038) * 0.5), mat_walnut, bevel_w=0.0012)
    slat.parent = louver_parent

# Putty Knife Tool (stainless steel blade + walnut handle)
putty_parent = bpy.data.objects.new("PuttyKnife", None)
scene.collection.objects.link(putty_parent)
pk_b = add_beveled_box("PuttyBlade", (0.11, 0.0025, 0.11), (0, 0, 0.055), mat_steel, bevel_w=0.0004)
pk_b.parent = putty_parent
pk_h = add_beveled_box("PuttyHandle", (0.028, 0.018, 0.12), (0, -0.005, 0.165), mat_walnut, bevel_w=0.004)
pk_h.parent = putty_parent
pk_c = add_beveled_box("PuttyCompound", (0.105, 0.008, 0.022), (0, 0.003, 0.012), mat_putty, bevel_w=0.002)
pk_c.parent = putty_parent

# G) Hidden 3000K COB LED Strip + Frosted Milky PC Diffuser (inside shadow-gap recess!)
led_parent = bpy.data.objects.new("HiddenLEDGroup", None)
scene.collection.objects.link(led_parent)
led_bar = add_beveled_box("COB_LED_Strip", (WALL_LEN - 0.004, 0.012, 0.003), (WALL_CX, -0.064, 0.0362), mat_led, bevel_w=0.0004)
led_bar.parent = led_parent

diffuser_obj = add_beveled_box("MilkyPCDiffuser", (WALL_LEN - 0.002, 0.0155, 0.0032), (WALL_CX, -0.064, 0.0330), mat_diffuser, bevel_w=0.0005)

# H) INDIVIDUAL BEVELED WIDE-PLANK NATURAL OAK FLOORBOARDS (real physical V-grooves + staggered butt joints!)
floor_parent = bpy.data.objects.new("OakFloorPlanks", None)
scene.collection.objects.link(floor_parent)
plank_w = 0.155  # 155mm wide luxury oak planks
plank_t = 0.014  # 14mm real engineered oak thickness
plank_y_start = -0.057  # Tucks cleanly UNDER floating wall with 5mm hidden expansion gap (-0.057 vs -0.052)!
for row in range(8):
    yc = plank_y_start - (row + 0.5) * (plank_w + 0.0012)
    offset_x = ((row * 0.37) % 0.65) - 0.35
    for col in range(3):
        plen = 0.88
        xc = offset_x + col * (plen + 0.0012) + plen * 0.5
        if xc + plen * 0.5 < -0.01 or xc - plen * 0.5 > WALL_LEN + 0.35:
            continue
        # Clip cleanly at cutaway plane x = 0.0 so the cross-section floor edge is razor-straight!
        x0 = max(0.0, xc - plen * 0.5)
        x1 = min(WALL_LEN + 0.35, xc + plen * 0.5)
        if x1 - x0 < 0.03:
            continue
        pl = add_beveled_box(
            f"OakPlank_r{row}_c{col}",
            (x1 - x0, plank_w, plank_t),
            ((x0 + x1) * 0.5, yc, -plank_t * 0.5),
            oak_mats[(row * 3 + col) % len(oak_mats)],
            bevel_w=0.0011,
            segs=2,
        )
        pl.parent = floor_parent

# I) Old Protruding Baseboard (for 0.0s ~ 3.2s contrast -> Red X -> lifts away!)
old_parent = bpy.data.objects.new("OldBaseboardGroup", None)
scene.collection.objects.link(old_parent)
old_base = add_beveled_box("OldBaseboard", (WALL_LEN, 0.022, 0.115), (WALL_CX, -0.095, 0.0575), mat_old_base, bevel_w=0.0025)
old_base.parent = old_parent
redx_parent = bpy.data.objects.new("OldRedX", None)
scene.collection.objects.link(redx_parent)
redx_parent.parent = old_parent
redx_parent.location = (0.16, -0.108, 0.062)
rx1 = add_beveled_box("RedX_1", (0.075, 0.003, 0.012), (0, 0, 0), mat_red_x, bevel_w=0.0005)
rx1.rotation_euler = (0, math.pi / 4, 0)
rx1.parent = redx_parent
rx2 = add_beveled_box("RedX_2", (0.075, 0.003, 0.012), (0, 0, 0), mat_red_x, bevel_w=0.0005)
rx2.rotation_euler = (0, -math.pi / 4, 0)
rx2.parent = redx_parent


# =========================================================================
# 5. CINEMA STUDIO LIGHTING + REAL 3000K LINEAR SHADOW-GAP AREA LIGHT
# =========================================================================
def add_area_light(name, loc, rot_deg, energy, color, sx, sy):
    ldata = bpy.data.lights.new(name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = sx
    ldata.size_y = sy
    ldata.energy = energy
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    scene.collection.objects.link(lobj)
    lobj.location = loc
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lobj, ldata


# Main soft architectural window softbox (upper left-front -> butter-soft shadows + specular rim highlights!)
key_obj, key_light = add_area_light("KeySoftbox", (-0.95, -1.25, 1.55), (50, 0, -34), 115.0, (1.0, 0.96, 0.91), 1.4, 1.8)
# Cool gallery skylight fill from right-front
fill_obj, fill_light = add_area_light("FillSoftbox", (1.45, -1.10, 1.15), (60, 0, 42), 34.0, (0.86, 0.92, 1.0), 1.2, 1.4)
# Overhead soft bounce light
top_obj, top_light = add_area_light("TopSoftbox", (0.35, -0.45, 2.05), (12, 0, 0), 28.0, (1.0, 0.98, 0.95), 1.8, 1.0)

# REAL PHYSICAL 3000K LINEAR AREA LIGHT tucked inside the 38mm shadow-gap pointing straight DOWN onto oak floor!
led_area_obj, led_area_light = add_area_light("ShadowGapLEDLight", (WALL_CX, -0.064, 0.031), (0, 0, 0), 0.0, (1.0, 0.68, 0.34), WALL_LEN - 0.04, 0.014)
led_area_light.spread = math.radians(115)


# =========================================================================
# 6. CINEMA CAMERA (50mm PRIME LENS + SUBTLE ARCHITECTURAL DOF)
# =========================================================================
cam_data = bpy.data.cameras.new("ArchCam")
cam_data.lens = 50.0
cam_data.sensor_width = 36.0
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 4.5
cam_obj = bpy.data.objects.new("ArchCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj


# =========================================================================
# 7. DETERMINISTIC 24.0s ARCHITECTURAL CUTAWAY ANIMATION: set_scene_at(t)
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


def aim_camera(pos: Vector, target: Vector):
    cam_obj.location = pos
    direction = target - pos
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_data.dof.focus_distance = direction.length


def set_scene_at(t: float):
    # Reset defaults
    set_vis(old_parent, False)
    old_parent.location = (0, 0, 0)
    set_vis(redx_parent, False)

    set_vis(alu_parent, True)
    alu_parent.location = (0, 0, 0)
    screws_parent.location = (0, 0, 0)

    set_vis(gyp1, True)
    set_vis(gyp2, True)
    gyp2.location = (WALL_CX, -0.06225, 0.042 + WALL_H * 0.5)

    set_vis(plaster_wall, True)
    plaster_wall.location = (WALL_CX, -0.0801, 0.0315 + WALL_H * 0.5)

    set_vis(louver_parent, True)
    set_vis(putty_parent, False)

    set_vis(led_parent, True)
    led_parent.location = (0, 0, 0)
    set_vis(diffuser_obj, True)
    diffuser_obj.location = (WALL_CX, -0.064, 0.0330)

    floor_parent.location = (0, 0, 0)

    # Default bright architectural daylight
    key_light.energy = 115.0
    fill_light.energy = 34.0
    top_light.energy = 28.0
    w_bg.inputs["Strength"].default_value = 0.42
    led_area_light.energy = 0.0
    bsdf_led.inputs["Emission Strength"].default_value = 0.0
    bsdf_diffuser.inputs["Emission Strength"].default_value = 0.0

    pos = Vector((-0.55, -0.68, 0.28))
    tgt = Vector((0.08, -0.05, 0.14))

    if t < 3.4:
        # PHASE 1 (0.0 - 3.4s): Old protruding baseboard contrast -> Red X -> slides away!
        set_vis(old_parent, True)
        set_vis(redx_parent, t >= 0.9 and t < 2.6)
        set_vis(alu_parent, False)
        set_vis(led_parent, False)
        set_vis(diffuser_obj, False)
        set_vis(louver_parent, False)

        u = ease_io(remap(t, 0.0, 3.4))
        pos = Vector((lerp(0.32, -0.48, u), lerp(-0.76, -0.62, u), lerp(0.24, 0.26, u)))
        tgt = Vector((lerp(0.16, 0.06, u), -0.06, lerp(0.14, 0.13, u)))

        u_out = ease_io(remap(t, 2.2, 3.3))
        old_parent.location = (0.0, -u_out * 0.55, u_out * 0.06)
    elif t < 8.0:
        # PHASE 2 (3.4 - 8.0s): Cutaway Reveal! Concrete + Pine Studs + Gypsum 1P -> Extruded Aluminum Z-Profile glides in & black screws lock!
        set_vis(gyp2, False)
        set_vis(plaster_wall, False)
        set_vis(louver_parent, False)
        set_vis(led_parent, False)
        set_vis(diffuser_obj, False)

        u = ease_io(remap(t, 3.4, 5.0))
        pos = Vector((lerp(-0.48, -0.46, u), lerp(-0.62, -0.48, u), lerp(0.26, 0.22, u)))
        tgt = Vector((lerp(0.06, 0.04, u), -0.05, lerp(0.13, 0.11, u)))

        u_alu = ease_out(remap(t, 3.6, 5.7))
        alu_parent.location = (0.0, lerp(-0.32, 0.0, u_alu), 0.0)
        u_scr = ease_out(remap(t, 5.9, 7.2))
        screws_parent.location = (0.0, lerp(-0.08, 0.0, u_scr), 0.0)
    elif t < 12.6:
        # PHASE 3 (8.0 - 12.6s): Gypsum 2P drops onto aluminum shelf -> Stainless putty knife sweeps -> Flush Venetian limewash plaster!
        set_vis(louver_parent, False)
        set_vis(led_parent, False)
        set_vis(diffuser_obj, False)

        u = ease_io(remap(t, 8.0, 9.2))
        pos = Vector((lerp(-0.46, -0.44, u), lerp(-0.48, -0.54, u), lerp(0.22, 0.24, u)))
        tgt = Vector((lerp(0.04, 0.06, u), -0.06, lerp(0.11, 0.13, u)))

        u_g2 = ease_out(remap(t, 8.0, 9.6))
        gyp2.location = (WALL_CX, -0.06225 - lerp(0.06, 0.0, u_g2), 0.042 + WALL_H * 0.5 + lerp(0.38, 0.0, u_g2))

        if 9.7 <= t < 11.6:
            set_vis(putty_parent, True)
            u_pk = ease_io(remap(t, 9.8, 11.4))
            putty_parent.location = (lerp(0.04, 0.62, u_pk), -0.092, 0.055)
            putty_parent.rotation_euler = (math.radians(-22), math.radians(10), 0)

        set_vis(plaster_wall, t >= 10.1)
        u_pl = ease_io(remap(t, 10.1, 12.1))
        plaster_wall.location = (WALL_CX, -0.0801 - lerp(0.06, 0.0, u_pl), 0.0315 + WALL_H * 0.5)
    elif t < 16.8:
        # PHASE 4 (12.6 - 16.8s): Macro Cutaway into 38mm Shadow-Gap -> Hidden 3000K COB LED glides in -> Frosted PC diffuser snaps!
        u = ease_io(remap(t, 12.6, 13.8))
        pos = Vector((lerp(-0.44, -0.34, u), lerp(-0.54, -0.34, u), lerp(0.24, 0.14, u)))
        tgt = Vector((lerp(0.06, 0.02, u), -0.06, lerp(0.13, 0.07, u)))

        u_led = ease_out(remap(t, 12.8, 14.4))
        led_parent.location = (lerp(-0.24, 0.0, u_led), lerp(-0.07, 0.0, u_led), lerp(-0.028, 0.0, u_led))

        set_vis(diffuser_obj, t >= 14.5)
        u_dif = ease_out(remap(t, 14.6, 16.2))
        diffuser_obj.location = (WALL_CX, -0.064 - lerp(0.06, 0.0, u_dif), 0.0330 - lerp(0.035, 0.0, u_dif))
    elif t < 20.4:
        # PHASE 5 (16.8 - 20.4s): Individual Beveled Oak Floorboards glide cleanly UNDER floating wall + REAL 3000K Path-Traced LED turns ON!
        u = ease_io(remap(t, 16.8, 18.6))
        pos = Vector((lerp(-0.34, -0.32, u), lerp(-0.34, -0.62, u), lerp(0.14, 0.22, u)))
        tgt = Vector((lerp(0.02, 0.16, u), -0.07, lerp(0.07, 0.12, u)))

        u_flr = ease_out(remap(t, 16.8, 18.2))
        floor_parent.location = (0.0, -lerp(0.22, 0.0, u_flr), 0.0)

        # TRUE CYCLES 3000K GLOBAL ILLUMINATION TURN-ON (velvet architectural balance, zero clipping!)
        u_g = ease_io(remap(t, 18.3, 20.2))
        key_light.energy = lerp(115.0, 48.0, u_g)
        fill_light.energy = lerp(34.0, 16.0, u_g)
        top_light.energy = lerp(28.0, 12.0, u_g)
        w_bg.inputs["Strength"].default_value = lerp(0.42, 0.24, u_g)
        led_area_light.energy = lerp(0.0, 13.5, u_g)
        bsdf_led.inputs["Emission Strength"].default_value = lerp(0.0, 11.0, u_g)
        bsdf_diffuser.inputs["Emission Strength"].default_value = lerp(0.0, 5.8, u_g)
    else:
        # PHASE 6 (20.4 - 24.0s): Luxury Floating Wall + Walnut Louver Gallery Hero Sweep (pure path-traced 3000K glow!)
        key_light.energy = 48.0
        fill_light.energy = 16.0
        top_light.energy = 12.0
        w_bg.inputs["Strength"].default_value = 0.24
        led_area_light.energy = 13.5
        bsdf_led.inputs["Emission Strength"].default_value = 11.0
        bsdf_diffuser.inputs["Emission Strength"].default_value = 5.8

        u_h = ease_io(remap(t, 20.4, 24.0))
        pos = Vector((lerp(-0.32, 0.42, u_h), lerp(-0.62, -0.78, u_h), lerp(0.22, 0.24, u_h)))
        tgt = Vector((lerp(0.16, 0.62, u_h), -0.08, lerp(0.12, 0.15, u_h)))

    aim_camera(pos, tgt)


# =========================================================================
# 8. EXECUTE RENDER (QA6 OR FULL 576 FRAMES)
# =========================================================================
t0 = time.time()
if args.mode == "qa6":
    qa_ts = [1.4, 5.2, 8.8, 13.8, 17.8, 22.8]
    for idx, tv in enumerate(qa_ts):
        ts0 = time.time()
        set_scene_at(tv)
        fp = OUT_DIR / f"cycles_qa_{idx:02d}_{tv:.1f}s.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        print(f"  [QA6 {idx+1}/6] t={tv:.1f}s -> {fp.name} ({time.time() - ts0:.2f}s)")
    print(f"=== CYCLES QA6 DONE in {time.time() - t0:.1f}s ===")
else:
    n_frames = int(round(args.duration * args.fps))
    frames_dir = OUT_DIR / "frames"
    frames_dir.mkdir(exist_ok=True)
    for idx in range(n_frames):
        fp = frames_dir / f"f_{idx:05d}.jpg"
        if fp.exists() and fp.stat().st_size > 10000:
            continue
        tv = idx / args.fps
        set_scene_at(tv)
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        if idx % 24 == 0 or idx == n_frames - 1:
            elapsed = time.time() - t0
            rate = (idx + 1) / max(0.1, elapsed)
            eta = (n_frames - idx - 1) / max(0.01, rate)
            print(f"  [Cycles {idx+1}/{n_frames}] t={tv:.1f}s | {elapsed:.1f}s elapsed | ETA {eta:.0f}s")
    print(f"=== CYCLES FULL RENDER ({n_frames} frames) DONE in {time.time() - t0:.1f}s ===")
