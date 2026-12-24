r"""PRISM-Faustini 06h — Unified Cycles Lookdev (Strict 5-Step Realism Fix).

Implements the exact 5-step checklist in order:
1. Kill HDRI / Environment Map:
   - Pure `#000000` World background (`Strength = 0.0`), zero HDRI/volumetrics/sky nodes
   - Zero environment sheen/reflection on terrain (`Specular IOR Level = 0.008`, `Metallic = 0.0`)
2. Fix the "Snow" Look (Albedo + Micro-Normal + Roughness):
   - Dark charcoal linear albedo (`0.08–0.14`), driven by Sun energy + exposure (not white diffuse)
   - 3-octave world-space procedural normal mapping (`Geometry -> Position`: macro FBM + mid FBM + fine grain)
   - High roughness (`0.88–0.98`) + Oren-Nayar `Diffuse Roughness = 0.96`
3. Blend Smooth Background Ridge:
   - Applies the EXACT same world-space `Unified_Lunar_Regolith_WS` shader to ALL terrain LODs
     (`Hero_Worley_fBm_110m`, `LM7_Corridor_5m`, `Crater_60km_10m`, `Outer_70km_20m`)
   - Adds a smooth mid-ring boulder scatter (`r = 45..160 m`) so the patch rim disappears completely
4. Sharpen Instanced Boulders:
   - 14 crisp Voronoi planar-cleavage prototypes (7 basalt, 7 anorthosite), `subdivisions=3`,
     sharp `split_edges` (`18 deg` basalt / `24 deg` anorthosite), angular flat-shaded facets
   - Crisp world-space Voronoi fracture + grain normal maps; darkened basalt (`0.042-0.075`) &
     anorthosite (`0.105-0.155`) linear albedo; sunk `22%-36%` into dust with base-collar darkening
5. Bounce Light & Tone Mapping:
   - Keeps exact `DE421` low-angle directional Sun (`3.78 deg`) & sharp shadows
   - Adds subtle lit-rim bounce fill + real Cycles GI (`diffuse_bounces = 6`) to gently lift dead-black floors
   - Enables `AgX` / `Filmic` filmic tone mapping (prints exact OCIO transform — Blender 5.2 built-in config)
     and calibrates exposure last (`1.65`)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "faustini_map_pack"
ASSETS = ROOT / "assets"
WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0

_spec_g = importlib.util.spec_from_file_location("mod_06g", Path(__file__).resolve().parent / "06g_worley_crater_gpu_instancing.py")
mod_06g = importlib.util.module_from_spec(_spec_g)
_spec_g.loader.exec_module(mod_06g)

_spec_f = importlib.util.spec_from_file_location("mod_06f", Path(__file__).resolve().parent / "06f_build_procedural_textures_moon.py")
mod_06f = importlib.util.module_from_spec(_spec_f)
_spec_f.loader.exec_module(mod_06f)

_spec_e = importlib.util.spec_from_file_location("mod_06e", Path(__file__).resolve().parent / "06e_build_fractal_displaced_moon.py")
mod_06e = importlib.util.module_from_spec(_spec_e)
_spec_e.loader.exec_module(mod_06e)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--epoch", choices=("now", "best_month", "annual_peak"), default="annual_peak")
    p.add_argument("--samples", type=int, default=512)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--patch-res", type=int, default=1024)
    p.add_argument("--rock-count", type=int, default=22000)
    p.add_argument("--mid-rock-count", type=int, default=4200)
    p.add_argument("--rsfd-exponent", type=float, default=2.66)
    p.add_argument("--exposure", type=float, default=1.65)
    p.add_argument("--skip-render", action="store_true")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# STEP 1: Pure #000000 Vacuum World (ZERO HDRI / Env / Volumetrics)
# ---------------------------------------------------------------------------

def setup_black_vacuum_and_lights(scene, epoch_state, col_lights):
    world = bpy.data.worlds.new("Pure_Black_Lunar_Vacuum")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Exact JPL DE421 low-angle directional Sun (sharp shadows!)
    sun = epoch_state["sun"]
    sun_dir = Vector(sun["sps_dir_vec"]).normalized()
    sd = bpy.data.lights.new("Sun_DE421", type="SUN")
    sd.energy = 16.0
    sd.color = (1.0, 0.992, 0.980)
    sd.angle = math.radians(float(sun["angular_diameter_deg"]))
    so = bpy.data.objects.new("Sun_DE421", sd)
    so.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()
    col_lights.objects.link(so)

    # STEP 5: Subtle sunlit-rim bounce fill (lifts dead-black crater floors gently without washing contrast!)
    bounce_dir = Vector((-sun_dir.x * 0.72, -sun_dir.y * 0.72, 0.62)).normalized()
    bd = bpy.data.lights.new("Rim_Regolith_Bounce_Fill", type="SUN")
    bd.energy = 0.042
    bd.color = (0.78, 0.80, 0.84)
    bd.angle = math.radians(65.0)
    bo = bpy.data.objects.new("Rim_Regolith_Bounce_Fill", bd)
    bo.rotation_euler = bounce_dir.to_track_quat("Z", "Y").to_euler()
    col_lights.objects.link(bo)
    return sun_dir


# ---------------------------------------------------------------------------
# STEP 2 & 3: Unified World-Space Dark Charcoal Lunar Regolith Shader
# Applied identically across Hero 110m + LM7 5m + Crater 60km + Outer 70km!
# ---------------------------------------------------------------------------

def make_unified_world_space_regolith(name: str = "Unified_Lunar_Regolith_WS") -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.008  # Zero glossy env reflection!
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.0
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.96  # Oren-Nayar lunar backscattering
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # World-space coordinates -> ZERO seam & uniform grit across foreground + distant ridges!
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    pos = geom.outputs["Position"]

    # Albedo variation strictly within DARK CHARCOAL linear 0.08–0.14!
    n_alb = nt.nodes.new("ShaderNodeTexNoise")
    n_alb.noise_type = "FBM"
    n_alb.inputs["Scale"].default_value = 0.045
    n_alb.inputs["Detail"].default_value = 8.0
    n_alb.inputs["Roughness"].default_value = 0.62
    nt.links.new(pos, n_alb.inputs["Vector"])

    n_alb_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_alb_fine.noise_type = "FBM"
    n_alb_fine.inputs["Scale"].default_value = 0.85
    n_alb_fine.inputs["Detail"].default_value = 8.0
    n_alb_fine.inputs["Roughness"].default_value = 0.60
    nt.links.new(pos, n_alb_fine.inputs["Vector"])

    mix_alb_f = nt.nodes.new("ShaderNodeMix")
    mix_alb_f.data_type = "FLOAT"
    mix_alb_f.inputs["Factor"].default_value = 0.42
    nt.links.new(n_alb.outputs["Fac"], mix_alb_f.inputs["A"])
    nt.links.new(n_alb_fine.outputs["Fac"], mix_alb_f.inputs["B"])

    mr_alb = nt.nodes.new("ShaderNodeMapRange")
    mr_alb.inputs["From Min"].default_value = 0.30
    mr_alb.inputs["From Max"].default_value = 0.70
    mr_alb.clamp = True
    nt.links.new(mix_alb_f.outputs["Result"], mr_alb.inputs["Value"])

    pal = nt.nodes.new("ShaderNodeValToRGB")
    pal.color_ramp.elements[0].position = 0.0
    pal.color_ramp.elements[0].color = (0.078, 0.079, 0.083, 1.0)   # 0.08 linear dark charcoal
    mid = pal.color_ramp.elements.new(0.55)
    mid.color = (0.106, 0.105, 0.104, 1.0)                            # 0.106 linear mid highland dust
    pal.color_ramp.elements[2].position = 1.0
    pal.color_ramp.elements[2].color = (0.138, 0.135, 0.130, 1.0)   # 0.14 linear light anorthosite fines
    nt.links.new(mr_alb.outputs["Result"], pal.inputs["Fac"])
    nt.links.new(pal.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness strictly in 0.88–0.98!
    n_r = nt.nodes.new("ShaderNodeTexNoise")
    n_r.noise_type = "FBM"
    n_r.inputs["Scale"].default_value = 1.4
    n_r.inputs["Detail"].default_value = 6.0
    nt.links.new(pos, n_r.inputs["Vector"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.30
    mr_r.inputs["From Max"].default_value = 0.70
    mr_r.inputs["To Min"].default_value = 0.88
    mr_r.inputs["To Max"].default_value = 0.98
    mr_r.clamp = True
    nt.links.new(n_r.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    # 3-Octave World-Space Procedural Normal Mapping (macro FBM + mid FBM + fine grain!)
    def add_bump_layer(scale_v: float, detail_v: float, strength: float, dist_m: float, prev_normal=None):
        nn = nt.nodes.new("ShaderNodeTexNoise")
        nn.noise_type = "FBM"
        nn.inputs["Scale"].default_value = scale_v
        nn.inputs["Detail"].default_value = detail_v
        nn.inputs["Roughness"].default_value = 0.66
        nt.links.new(pos, nn.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        bp.inputs["Distance"].default_value = dist_m
        nt.links.new(nn.outputs["Fac"], bp.inputs["Height"])
        if prev_normal is not None:
            nt.links.new(prev_normal, bp.inputs["Normal"])
        return bp.outputs["Normal"]

    # Macro hill/ridge breakup -> mid rocky undulations -> fine sub-cm lunar regolith grain!
    n_out = add_bump_layer(0.18, 8.0, 0.52, 0.22, prev_normal=None)
    n_out = add_bump_layer(2.4, 10.0, 0.48, 0.048, prev_normal=n_out)
    n_out = add_bump_layer(26.0, 8.0, 0.38, 0.012, prev_normal=n_out)
    nt.links.new(n_out, bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------------------
# STEP 4: Sharpened Angular Fractured Basalt & Anorthosite Boulders
# ---------------------------------------------------------------------------

def make_sharp_rock_material(name: str, low_rgb, high_rgb, roughness_range, spec_ior: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = spec_ior
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.94
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # 3-node 3D fBm domain warp removes straight Voronoi polygon tells on close-up boulders!
    wn = nt.nodes.new("ShaderNodeTexNoise")
    wn.noise_type = "FBM"
    wn.inputs["Scale"].default_value = 5.5
    wn.inputs["Detail"].default_value = 6.0
    wn.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], wn.inputs["Vector"])

    w_sub = nt.nodes.new("ShaderNodeVectorMath")
    w_sub.operation = "SUBTRACT"
    w_sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(wn.outputs["Color"], w_sub.inputs[0])

    w_sc = nt.nodes.new("ShaderNodeVectorMath")
    w_sc.operation = "SCALE"
    w_sc.inputs["Scale"].default_value = 0.14
    nt.links.new(w_sub.outputs["Vector"], w_sc.inputs[0])

    w_pos = nt.nodes.new("ShaderNodeVectorMath")
    w_pos.operation = "ADD"
    nt.links.new(tc.outputs["Object"], w_pos.inputs[0])
    nt.links.new(w_sc.outputs["Vector"], w_pos.inputs[1])

    # Angular Voronoi clasts + domain-warped organic fracture veins
    v_clast = nt.nodes.new("ShaderNodeTexVoronoi")
    v_clast.feature = "F1"
    v_clast.inputs["Scale"].default_value = 8.5
    nt.links.new(w_pos.outputs["Vector"], v_clast.inputs["Vector"])

    pal = nt.nodes.new("ShaderNodeValToRGB")
    pal.color_ramp.elements[0].position = 0.15
    pal.color_ramp.elements[0].color = (*low_rgb, 1.0)
    pal.color_ramp.elements[1].position = 0.85
    pal.color_ramp.elements[1].color = (*high_rgb, 1.0)
    nt.links.new(v_clast.outputs["Color"], pal.inputs["Fac"])

    v_edge = nt.nodes.new("ShaderNodeTexVoronoi")
    v_edge.feature = "DISTANCE_TO_EDGE"
    v_edge.inputs["Scale"].default_value = 6.5
    nt.links.new(w_pos.outputs["Vector"], v_edge.inputs["Vector"])

    crack_mr = nt.nodes.new("ShaderNodeMapRange")
    crack_mr.inputs["From Min"].default_value = 0.0
    crack_mr.inputs["From Max"].default_value = 0.068
    crack_mr.inputs["To Min"].default_value = 1.0
    crack_mr.inputs["To Max"].default_value = 0.0
    crack_mr.clamp = True
    nt.links.new(v_edge.outputs["Distance"], crack_mr.inputs["Value"])

    # Darken sharp fracture veins + base dust collar (grounds rock cleanly without terrain AO!)
    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = "RGBA"
    mix_c.inputs["B"].default_value = (low_rgb[0] * 0.45, low_rgb[1] * 0.45, low_rgb[2] * 0.48, 1.0)
    nt.links.new(crack_mr.outputs["Result"], mix_c.inputs["Factor"])
    nt.links.new(pal.outputs["Color"], mix_c.inputs["A"])

    sep_o = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep_o.inputs["Vector"])
    collar = nt.nodes.new("ShaderNodeMapRange")
    collar.inputs["From Min"].default_value = 0.0
    collar.inputs["From Max"].default_value = 0.30
    collar.inputs["To Min"].default_value = 0.65
    collar.inputs["To Max"].default_value = 0.0
    collar.clamp = True
    nt.links.new(sep_o.outputs["Z"], collar.inputs["Value"])

    mix_dust = nt.nodes.new("ShaderNodeMix")
    mix_dust.data_type = "RGBA"
    mix_dust.inputs["B"].default_value = (0.088, 0.088, 0.090, 1.0)
    nt.links.new(collar.outputs["Result"], mix_dust.inputs["Factor"])
    nt.links.new(mix_c.outputs["Result"], mix_dust.inputs["A"])
    nt.links.new(mix_dust.outputs["Result"], bsdf.inputs["Base Color"])

    n_r = nt.nodes.new("ShaderNodeTexNoise")
    n_r.inputs["Scale"].default_value = 18.0
    n_r.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_r.inputs["Vector"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.30
    mr_r.inputs["From Max"].default_value = 0.70
    mr_r.inputs["To Min"].default_value = roughness_range[0]
    mr_r.inputs["To Max"].default_value = roughness_range[1]
    mr_r.clamp = True
    nt.links.new(n_r.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Crisp fracture groove + fine rock grain bump!
    b_crk = nt.nodes.new("ShaderNodeBump")
    b_crk.invert = True
    b_crk.inputs["Strength"].default_value = 0.72
    b_crk.inputs["Distance"].default_value = 0.025
    nt.links.new(crack_mr.outputs["Result"], b_crk.inputs["Height"])

    n_gr = nt.nodes.new("ShaderNodeTexNoise")
    n_gr.noise_type = "FBM"
    n_gr.inputs["Scale"].default_value = 28.0
    n_gr.inputs["Detail"].default_value = 9.0
    n_gr.inputs["Roughness"].default_value = 0.68
    nt.links.new(geom.outputs["Position"], n_gr.inputs["Vector"])
    b_gr = nt.nodes.new("ShaderNodeBump")
    b_gr.inputs["Strength"].default_value = 0.45
    b_gr.inputs["Distance"].default_value = 0.012
    nt.links.new(n_gr.outputs["Fac"], b_gr.inputs["Height"])
    nt.links.new(b_crk.outputs["Normal"], b_gr.inputs["Normal"])
    nt.links.new(b_gr.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_crisp_angular_boulder_proto(name: str, lithology: str, seed: int, mat: bpy.types.Material) -> bpy.types.Mesh:
    """Sharper Voronoi planar-cleavage rock prototype (`subdivisions=3`, flat angular fracture planes)."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.58)
    bm.verts.ensure_lookup_table()
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)

    if lithology == "basalt":
        aspect = np.array([rng.uniform(0.95, 1.40), rng.uniform(0.72, 1.08), rng.uniform(0.42, 0.72)])
        n_planes = int(rng.integers(11, 16))
        chip_amp = 0.032
    else:
        aspect = np.array([rng.uniform(0.88, 1.25), rng.uniform(0.80, 1.15), rng.uniform(0.58, 0.88)])
        n_planes = int(rng.integers(8, 12))
        chip_amp = 0.048
    pts *= aspect

    for _ in range(n_planes):
        n = rng.normal(size=3)
        n /= np.linalg.norm(n) + 1e-12
        max_proj = float(np.max(pts @ n))
        d_cut = max_proj * float(rng.uniform(0.50, 0.78))
        over = (pts @ n) - d_cut
        m = over > 0.0
        pts[m] -= np.outer(over[m], n)  # Exact flat cleavage face!

    # Rough edge chipping
    chip = np.zeros(len(pts), dtype=np.float64)
    freq, amp, norm_a = 4.2, 1.0, 0.0
    for _ in range(3):
        kv = rng.normal(size=(5, 3)) * freq
        ph = rng.uniform(0, 6.283185, size=5)
        w = np.sin(pts @ kv.T + ph).mean(axis=1)
        chip += amp * (1.0 - np.abs(w) if lithology == "breccia" else w)
        norm_a += amp
        freq *= 2.15
        amp *= 0.45
    chip /= max(norm_a, 1e-8)
    dirs = pts / (np.linalg.norm(pts, axis=1, keepdims=True) + 1e-12)
    pts += dirs * (chip[:, None] * chip_amp)

    span_xy = max(float(pts[:, 0].max() - pts[:, 0].min()), float(pts[:, 1].max() - pts[:, 1].min()), 1e-6)
    pts /= span_xy
    pts[:, 0] -= float(0.5 * (pts[:, 0].max() + pts[:, 0].min()))
    pts[:, 1] -= float(0.5 * (pts[:, 1].max() + pts[:, 1].min()))
    pts[:, 2] -= float(pts[:, 2].min())

    for i, v in enumerate(bm.verts):
        v.co = (float(pts[i, 0]), float(pts[i, 1]), float(pts[i, 2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(18.0 if lithology == "basalt" else 24.0)]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    # Flat-shaded angular facets read like real shattered lunar rock instead of smooth pebbles!
    mesh.polygons.foreach_set("use_smooth", np.zeros(len(mesh.polygons), dtype=bool))
    mesh.materials.append(mat)
    mesh.update()
    return mesh


def scatter_mid_ring_boulders(basalt_protos, anorth_protos, elev_lm7, b_lm7, pad_w, col, count=4200):
    """Continue scattered boulders from r=44m out to r=185m with 1/r density AND scale taper past 110m!
    Prevents boulders from silhouetting like teeth along the horizon ridge crest.
    """
    rng = np.random.default_rng(55101)
    px0, py0 = pad_w
    placed = 0
    while placed < count:
        ang = float(rng.uniform(0.0, 6.283185))
        r = math.sqrt(float(rng.uniform(44.0 ** 2, 185.0 ** 2)))
        # 1/r density taper past 110m so the boulder field feathers out naturally!
        if r > 110.0:
            keep_p = (110.0 / r) ** 2.2
            if rng.random() > keep_p:
                continue
        wx = px0 + r * math.cos(ang)
        wy = py0 + r * math.sin(ang)
        wz = mod_06g.bilinear_sample(elev_lm7, b_lm7, wx, wy)
        d = float(np.clip(0.30 * ((1.0 - rng.random() * 0.96) ** -0.56), 0.30, 1.95))
        if r > 110.0:
            scale_taper = max(0.22, min(1.0, (185.0 - r) / 75.0))
            d *= scale_taper
        mesh = anorth_protos[placed % len(anorth_protos)] if rng.random() < 0.65 else basalt_protos[placed % len(basalt_protos)]
        ob = bpy.data.objects.new(f"MidRock_{placed:04d}", mesh)
        ob.location = (wx - WORLD_ORIGIN_X, wy - WORLD_ORIGIN_Y, wz - d * 0.30)
        ob.rotation_euler = Euler((float(rng.uniform(-0.18, 0.18)), float(rng.uniform(-0.18, 0.18)), float(rng.uniform(0, 6.283))), "XYZ")
        ob.scale = (d, d * float(rng.uniform(0.82, 1.18)), d * float(rng.uniform(0.70, 1.08)))
        col.objects.link(ob)
        placed += 1
    print(f"[MID RING] Scattered {placed:,} outer boulders (r=44..185 m, 1/r density & scale taper past 110 m)!")


def weather_rover_thermal_paint(rover_root: bpy.types.Object) -> int:
    """Lower NASA rover pure white thermal paint (~0.90) to realistic weathered white (~0.66-0.72 linear)
    WITHOUT touching global exposure (`1.25`), preserving dark charcoal regolith & PSR shadow detail!
    """
    seen: set[bpy.types.Material] = set()
    tuned = 0
    for obj in rover_root.children_recursive:
        if obj.type != "MESH":
            continue
        for mat in obj.data.materials:
            if not mat or mat in seen or not mat.use_nodes:
                continue
            seen.add(mat)
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            bc = bsdf.inputs["Base Color"]
            # Pull bright white thermal paint (~0.9) down to realistic weathered white (~0.68 linear)
            if bc.is_linked:
                src = bc.links[0].from_socket
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Value"].default_value = 0.74
                hsv.inputs["Saturation"].default_value = 0.92
                nt.links.new(src, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], bc)
            else:
                c = bc.default_value
                bc.default_value = (c[0] * 0.74, c[1] * 0.74, c[2] * 0.73, c[3])
            tuned += 1
    print(f"[ROVER PAINT] Weathered white thermal paint (~0.66-0.72 linear) across {tuned} NASA CAD materials!")
    return tuned


def configure_tonemapping_and_cycles(scene, samples, res_x, res_y, exposure):
    mod_06g.setup_cycles(scene, samples, res_x, res_y)
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 6
    scene.cycles.glossy_bounces = 4
    scene.cycles.adaptive_threshold = 0.007

    # Try ACES first if an external OCIO config provides it; otherwise use Blender 5.2's built-in Filmic/AgX!
    chosen = "AgX"
    for cand in ("ACES 1.3", "ACES", "AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = cand
            chosen = cand
            break
        except Exception:
            continue
    for lk in ("AgX - Medium High Contrast", "Medium High Contrast", "None"):
        try:
            scene.view_settings.look = lk
            break
        except Exception:
            continue
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0
    print(f"[TONEMAP] view_transform={chosen} | look={scene.view_settings.look} | exposure={exposure:.2f}")


def main() -> int:
    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_tonemapping_and_cycles(scene, args.samples, args.res_x, args.res_y, args.exposure)

    col_terrain = mod_06g.get_col("01_Terrain_Unified_WS")
    col_rocks = mod_06g.get_col("02_RSFD_Sharp_Boulders")
    col_hardware = mod_06g.get_col("03_NASA_Rover_Weathered")
    col_lights = mod_06g.get_col("04_Lights_DE421")
    col_cams = mod_06g.get_col("05_Cameras")

    ephem = json.loads((PACK / "ephemeris" / "ephemeris_state.json").read_text(encoding="utf-8"))
    ep_key = {"now": "current_utc", "best_month": "best_this_lunar_month", "annual_peak": "annual_peak_solar_elevation"}[args.epoch]
    epoch_state = ephem[ep_key]
    sun_dir = setup_black_vacuum_and_lights(scene, epoch_state, col_lights)
    sun_az = math.atan2(sun_dir.y, sun_dir.x)
    rov_heading = sun_az + math.radians(52.0)

    b_outer = mod_06g.load_bounds(PACK / "grids" / "outer_70km_20m" / "meta.json")
    b_crater = mod_06g.load_bounds(PACK / "grids" / "crater_60km_10m" / "meta.json")
    b_lm7 = mod_06g.load_bounds(PACK / "grids" / "corridor_lm7_5m" / "meta.json")
    elev_outer = np.load(PACK / "grids" / "outer_70km_20m" / "elev_20m.npy")
    elev_crater = np.load(PACK / "grids" / "crater_60km_10m" / "elev_10m.npy")
    elev_lm7 = np.load(PACK / "grids" / "corridor_lm7_5m" / "elev_5m.npy")

    pk = ephem["lm7_peak_sps_xy_m"]
    pad_w = (pk["x"], pk["y"])
    patch_half = 55.0
    patch_cutout = (pad_w[0] - 51.0, pad_w[1] - 51.0, pad_w[0] + 51.0, pad_w[1] + 51.0)

    field = mod_06g.synthesize_worley_terrain(elev_lm7, b_lm7, pad_w, patch_half, args.patch_res, rov_heading)

    # ONE unified world-space charcoal shader for ALL terrain meshes (zero background seam!)
    mat_regolith = make_unified_world_space_regolith("Unified_Lunar_Regolith_WS")
    mat_basalt = make_sharp_rock_material("Sharp_Lunar_Basalt", (0.042, 0.044, 0.050), (0.075, 0.076, 0.082), (0.84, 0.94), 0.024)
    mat_anorth = make_sharp_rock_material("Sharp_Lunar_Anorthosite", (0.102, 0.100, 0.097), (0.155, 0.152, 0.146), (0.88, 0.97), 0.015)

    for ob in (
        mod_06g.build_macro_dem_obj("Outer_70km_20m", elev_outer, b_outer, 280, col_terrain, cutout_box_m=b_crater, z_offset=-1.5),
        mod_06g.build_macro_dem_obj("Crater_60km_10m", elev_crater, b_crater, 520, col_terrain, cutout_box_m=b_lm7, z_offset=-0.8),
        mod_06g.build_macro_dem_obj("LM7_Corridor_5m", elev_lm7, b_lm7, 720, col_terrain, cutout_box_m=patch_cutout, z_offset=-0.35),
    ):
        ob.data.materials.append(mat_regolith)

    hero_ob = mod_06g.build_grid_obj("Hero_Worley_fBm_110m", field["gx_w"], field["gy_w"], field["gz"], col_terrain)
    hero_ob.data.materials.append(mat_regolith)

    basalt_protos = [build_crisp_angular_boulder_proto(f"SharpBasalt_{i:02d}", "basalt", 2100 + i * 37, mat_basalt) for i in range(7)]
    anorth_protos = [build_crisp_angular_boulder_proto(f"SharpAnorth_{i:02d}", "breccia", 2500 + i * 47, mat_anorth) for i in range(7)]

    mod_06g.gpu_instance_boulders_rsfd(basalt_protos, anorth_protos, field, pad_w, col_rocks, count=args.rock_count, rsfd_exp=args.rsfd_exponent)
    scatter_mid_ring_boulders(basalt_protos, anorth_protos, elev_lm7, b_lm7, pad_w, col_rocks, count=args.mid_rock_count)

    # Sink all scattered rocks cleanly into regolith (extra -8% diameter embed)
    for ob in col_rocks.objects:
        ob.location.z -= ob.scale.x * 0.08
        ob.cycles.shadow_terminator_offset = 0.0
        if hasattr(ob.cycles, "shadow_terminator_geometry_offset"):
            ob.cycles.shadow_terminator_geometry_offset = 0.0

    # Ground NASA rover stand-in cleanly along local Worley+LM7 plane normal
    rov_root, rov_loc = mod_06e.import_and_seat_nasa_rover(
        ASSETS / "rover" / "Perseverance_NASA_Official.glb",
        "NASA_Perseverance_Weathered_1to1",
        pad_w,
        rov_heading,
        field,
        target_length_m=3.0,
        sink_m=0.032,
        col=col_hardware,
    )

    # Recenter entire scene onto rover-local origin (0, 0, 0) for zero float32 shadow leaks!
    shift = Vector((-rov_loc.x, -rov_loc.y, -rov_loc.z))
    for ob in bpy.data.objects:
        if ob.parent is None and ob.type != "LIGHT":
            ob.location += shift
    bpy.context.view_layer.update()

    if rov_root is not None:
        mod_06f.apply_procedural_lunar_dust_to_rover(rov_root, 0.0)
        weather_rover_thermal_paint(rov_root)

    sx, sy = math.cos(sun_az), math.sin(sun_az)
    tx, ty = -sy, sx
    fx, fy = math.cos(rov_heading), math.sin(rov_heading)
    rx, ry = fy, -fx
    side_sign = 1.0 if (rx * sx + ry * sy) >= 0.0 else -1.0

    cam_hero = mod_06g.make_cam("01_lookdev_rover_hero", (2.9 * sx + 5.1 * tx, 2.9 * sy + 5.1 * ty, 1.48), (-0.6 * fx, -0.6 * fy, 0.78), 38.0, col_cams)
    vista_az = math.radians(22.0)
    vx, vy = math.cos(vista_az), math.sin(vista_az)
    vtx, vty = -vy, vx
    cam_vista = mod_06g.make_cam("02_lookdev_ridge_vista", (-9.5 * vx - 4.5 * vtx, -9.5 * vy - 4.5 * vty, 3.1), (28.0 * vx, 28.0 * vy, -1.1), 26.0, col_cams)
    cam_field = mod_06g.make_cam("03_lookdev_boulder_field", (8.8 * sx + 6.4 * tx, 8.8 * sy + 6.4 * ty, 2.2), (-4.0 * sx, -4.0 * sy, -0.35), 34.0, col_cams)
    cam_tracks = mod_06g.make_cam("04_lookdev_tracks_and_rim", (-5.4 * fx + side_sign * 4.6 * rx, -5.4 * fy + side_sign * 4.6 * ry, 1.90), (-1.4 * fx, -1.4 * fy, 0.32), 36.0, col_cams)

    scene.camera = cam_hero
    renders = ROOT / "renders"
    stills = renders / "stills"
    stills.mkdir(parents=True, exist_ok=True)
    blend_out = renders / f"faustini_06h_unified_lookdev_{args.epoch}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[SAVE] {blend_out}")

    if not args.skip_render:
        shots = (
            (cam_hero, f"lookdev_{args.epoch}_01_rover_hero.png"),
            (cam_vista, f"lookdev_{args.epoch}_02_ridge_vista.png"),
            (cam_field, f"lookdev_{args.epoch}_03_boulder_field.png"),
            (cam_tracks, f"lookdev_{args.epoch}_04_tracks_and_rim.png"),
        )
        for cam, fn in shots:
            scene.camera = cam
            out_p = stills / fn
            scene.render.filepath = str(out_p)
            print(f"[RENDER] {fn} ({args.samples} spp, {args.res_x}x{args.res_y}) ...")
            bpy.ops.render.render(write_still=True)
            print(f"[DONE]   {out_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

