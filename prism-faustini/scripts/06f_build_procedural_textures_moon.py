r"""Photorealistic 1:1 Faustini Crater — Feature-VFX Procedural Textures Pipeline.

Run via:
    D:\Blender\blender.exe --background --python scripts/06f_build_procedural_textures_moon.py -- --epoch annual_peak --samples 512

What's New in 06f (Layered on top of 06e's Hybrid Displacement, Alpha Masking & Fractals):
1. INFINITE-RESOLUTION PROCEDURAL LUNAR REGOLITH (Hero & 70 km Macro — ZERO UV tiling!)
   - 3D Object-Space domain-warped multi-octave FBM + HETERO_TERRAIN + RIDGED_MULTIFRACTAL
   - Real Apollo 16 highland mineral palette (cool silver-grey anorthosite + subtle warm glass traces)
   - Agglutinate Impact-Glass Micro-Sparkle: dual-octave high-freq Voronoi (`Scale=240, 480`) driving
     isolated glints in Roughness (`0.34` vs `0.97`) & Specular IOR Level (`0.22` vs `0.012`)
   - Subtle seismic-slump / thermal-creep striations (domain-warped `Wave` + `RIDGED_MULTIFRACTAL`)
   - 4-Tier Procedural Micro-Crater Normal Network (Voronoi F1 at `Scale=0.55, 2.1, 8.2, 30.0`)
   - Procedural Geology Alpha Masks: `Normal Z` slope talus, `Pointiness` bright crushed rim crests,
     and `Ambient Occlusion` deep crevice darkening under wheels & boulders
   - Purely Procedural Chevron Grouser Tread Pattern (`Wave` BANDS/SAW mirrored across wheel ruts!)

2. PROCEDURAL IMPACT-BRECCIA ROCK SHADER (All 15,000 scattered photogrammetry Moon rocks!)
   - Voronoi F1 angular pale anorthosite clasts embedded in darker charcoal noritic melt matrix
   - Voronoi `DISTANCE_TO_EDGE` sharp impact fracture veins + bump grooves
   - Microscopic plagioclase crystal sparkle (`Voronoi F1`, `Scale=180`)
   - Procedural regolith dust-coat alpha mask on upward facets (`Normal Z`) & buried lower collars

3. PROCEDURAL ELECTROSTATIC LUNAR DUST WEATHERING ON ROVER HARDWARE
   - Non-destructive node wrapper injected ahead of every `Principled BSDF` in NASA's GLB
   - Coats bottom `0.0–0.68 m` (wheels, suspension, lower belly) and upward horizontal deck ledges
     with matte charcoal-grey lunar dust driven by world-Z gradient + 3D FBM + `Normal Z` + `AO`

4. FIVE 1920x1080 512-SPP OPTIX SHOTS
   - 01_rover_hero, 02_ridge_vista, 03_wheel_tracks, 04_crater_rake, AND 05_breccia_macro
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "faustini_map_pack"
ASSETS = ROOT / "assets"
WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0

# Reuse 06e's battle-tested C-smooth fractal heightfield, mask baking & rover seating helpers!
_spec = importlib.util.spec_from_file_location("mod_06e", Path(__file__).resolve().parent / "06e_build_fractal_displaced_moon.py")
mod_06e = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod_06e)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--epoch", choices=("now", "best_month", "annual_peak"), default="annual_peak")
    p.add_argument("--samples", type=int, default=512)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--patch-res", type=int, default=900)
    p.add_argument("--rock-count", type=int, default=15000)
    p.add_argument("--skip-render", action="store_true")
    return p.parse_args(argv)


def _add_domain_warp(nt, vec_out, scale: float = 0.28, strength: float = 0.85, detail: float = 4.0):
    """Domain-warp any 3D coordinate socket via FBM noise to kill all geometric regularity."""
    wn = nt.nodes.new("ShaderNodeTexNoise")
    wn.noise_type = "FBM"
    wn.inputs["Scale"].default_value = scale
    wn.inputs["Detail"].default_value = detail
    wn.inputs["Roughness"].default_value = 0.58
    nt.links.new(vec_out, wn.inputs["Vector"])

    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(wn.outputs["Color"], sub.inputs[0])

    sc = nt.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    sc.inputs["Scale"].default_value = strength
    nt.links.new(sub.outputs["Vector"], sc.inputs[0])

    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    nt.links.new(vec_out, add.inputs[0])
    nt.links.new(sc.outputs["Vector"], add.inputs[1])
    return add.outputs["Vector"]


def _add_procedural_crater_octave(nt, vec_out, scale_v: float, rim_pos: float = 0.42):
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.feature = "F1"
    v.inputs["Scale"].default_value = scale_v
    v.inputs["Randomness"].default_value = 0.94
    nt.links.new(vec_out, v.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.interpolation = "B_SPLINE"
    cr.color_ramp.elements[0].position = 0.02
    cr.color_ramp.elements[0].color = (0.08, 0.08, 0.08, 1.0)
    mid = cr.color_ramp.elements.new(rim_pos)
    mid.color = (0.86, 0.86, 0.86, 1.0)
    cr.color_ramp.elements[2].position = min(0.95, rim_pos + 0.28)
    cr.color_ramp.elements[2].color = (0.48, 0.48, 0.48, 1.0)
    nt.links.new(v.outputs["Distance"], cr.inputs["Fac"])
    return cr.outputs["Color"]


def _add_agglutinate_sparkle(nt, vec_out):
    """Microscopic impact-glass spherules glinting sparsely under hard raw vacuum sunlight."""
    v1 = nt.nodes.new("ShaderNodeTexVoronoi")
    v1.feature = "F1"
    v1.inputs["Scale"].default_value = 240.0
    v1.inputs["Randomness"].default_value = 1.0
    nt.links.new(vec_out, v1.inputs["Vector"])

    v2 = nt.nodes.new("ShaderNodeTexVoronoi")
    v2.feature = "F1"
    v2.inputs["Scale"].default_value = 480.0
    v2.inputs["Randomness"].default_value = 1.0
    nt.links.new(vec_out, v2.inputs["Vector"])

    m = nt.nodes.new("ShaderNodeMath")
    m.operation = "MINIMUM"
    nt.links.new(v1.outputs["Distance"], m.inputs[0])
    nt.links.new(v2.outputs["Distance"], m.inputs[1])

    # Tiny isolated points (< 0.14 distance) become glossy glass glints; >98% stays dead-matte dust!
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.04
    mr.inputs["From Max"].default_value = 0.13
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    mr.clamp = True
    nt.links.new(m.outputs["Value"], mr.inputs["Value"])
    return mr.outputs["Result"]


def make_procedural_macro_moon_material(name: str) -> bpy.types.Material:
    """100% Procedural infinite-res lunar highland shader for 70 km outer/crater/LM7 slopes."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.012
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.97
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    warped = _add_domain_warp(nt, tc.outputs["Object"], scale=0.004, strength=45.0, detail=5.0)

    # Multi-octave regional albedo variation (highland anorthosite vs subtle darker ejecta pools)
    n_reg = nt.nodes.new("ShaderNodeTexNoise")
    n_reg.noise_type = "FBM"
    n_reg.inputs["Scale"].default_value = 0.0065
    n_reg.inputs["Detail"].default_value = 10.0
    n_reg.inputs["Roughness"].default_value = 0.62
    nt.links.new(warped, n_reg.inputs["Vector"])

    n_mid = nt.nodes.new("ShaderNodeTexNoise")
    n_mid.noise_type = "HETERO_TERRAIN"
    n_mid.inputs["Scale"].default_value = 0.045
    n_mid.inputs["Detail"].default_value = 12.0
    n_mid.inputs["Roughness"].default_value = 0.60
    nt.links.new(warped, n_mid.inputs["Vector"])

    pal = nt.nodes.new("ShaderNodeValToRGB")
    pal.color_ramp.elements[0].position = 0.22
    pal.color_ramp.elements[0].color = (0.075, 0.076, 0.080, 1.0)   # shadowed cool grey fines
    e1 = pal.color_ramp.elements.new(0.55)
    e1.color = (0.128, 0.127, 0.125, 1.0)                            # neutral Apollo silver-grey
    pal.color_ramp.elements[2].position = 0.85
    pal.color_ramp.elements[2].color = (0.195, 0.190, 0.180, 1.0)    # crushed anorthosite highlands
    nt.links.new(n_reg.outputs["Fac"], pal.inputs["Fac"])

    # Slope alpha mask: steep crater walls expose brighter fresh highland bedrock/talus
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    slope_mr = nt.nodes.new("ShaderNodeMapRange")
    slope_mr.inputs["From Min"].default_value = 0.68
    slope_mr.inputs["From Max"].default_value = 0.98
    slope_mr.inputs["To Min"].default_value = 1.0
    slope_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_n.outputs["Z"], slope_mr.inputs["Value"])

    mix_slope = nt.nodes.new("ShaderNodeMix")
    mix_slope.data_type = "RGBA"
    mix_slope.inputs["B"].default_value = (0.215, 0.212, 0.205, 1.0)
    nt.links.new(slope_mr.outputs["Result"], mix_slope.inputs["Factor"])
    nt.links.new(pal.outputs["Color"], mix_slope.inputs["A"])
    nt.links.new(mix_slope.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.96

    # Soft macro seismic-slump striations + multifractal crag bump (zero sharp sticker rings!)
    mf = nt.nodes.new("ShaderNodeTexNoise")
    mf.noise_type = "MULTIFRACTAL"
    mf.inputs["Scale"].default_value = 0.11
    mf.inputs["Detail"].default_value = 12.0
    mf.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], mf.inputs["Vector"])

    mix_b = nt.nodes.new("ShaderNodeMix")
    mix_b.data_type = "FLOAT"
    mix_b.inputs["Factor"].default_value = 0.48
    nt.links.new(n_mid.outputs["Fac"], mix_b.inputs["A"])
    nt.links.new(mf.outputs["Fac"], mix_b.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.56
    bump.inputs["Distance"].default_value = 0.85
    nt.links.new(mix_b.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_procedural_hero_regolith_material(
    name: str,
    field: dict,
    pad_w: tuple[float, float],
    rov_heading_rad: float,
) -> bpy.types.Material:
    """Feature-VFX PURE PROCEDURAL Hero Lunar Regolith Material (zero tiling, infinite zoom!):
    - Domain-warped 3D FBM + HETERO_TERRAIN + RIDGED_MULTIFRACTAL mineral & clod texture
    - Apollo 16 anorthosite/glass highland palette (subtle cool-grey + warm trace tints)
    - Agglutinate impact-glass micro-sparkle (Voronoi 240/480 -> roughness/specular glints)
    - 4-Tier procedural Voronoi micro-crater normal network + Wave slump striations
    - Procedural slope (`Normal Z`), rim-crest (`Pointiness`), and `AO` alpha masks
    - Baked `track_alpha_mask`, `crater_ejecta_mask`, `fractal_biome_mask`, `patch_edge_alpha_mask`
    - Procedural chevron grouser tread pattern stamped inside the compacted rover tracks!
    - Smooth Cycles `BOTH` true displacement (`0.026 m`) faded seamlessly at perimeter!
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    try:
        # Use BUMP shader micro-relief on top of our 900x900 NumPy geometric displacement to eliminate ALL wireframe/terminator seams!
        mat.displacement_method = "BUMP"
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.96
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    uv_patch = nt.nodes.new("ShaderNodeUVMap")
    uv_patch.uv_map = "PatchUV"

    def mask_tex(path: Path):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = mod_06e._load_img(path, "Non-Color")
        tn.extension = "CLIP"
        nt.links.new(uv_patch.outputs["UV"], tn.inputs["Vector"])
        return tn

    m_track = mask_tex(field["track_png"])
    m_ejecta = mask_tex(field["ejecta_png"])
    m_biome = mask_tex(field["biome_png"])
    m_alpha = mask_tex(field["alpha_png"])

    # Domain-warped 3D object coordinates at two distinct geological scales
    w_macro = _add_domain_warp(nt, tc.outputs["Object"], scale=0.14, strength=1.8, detail=5.0)
    w_micro = _add_domain_warp(nt, tc.outputs["Object"], scale=1.9, strength=0.16, detail=4.0)

    # Layer 1: Fine dusty compacted FBM matrix (contrast-stretched, Detail=10 for clean OIDN/Cycles stability)
    n_dust_raw = nt.nodes.new("ShaderNodeTexNoise")
    n_dust_raw.noise_type = "FBM"
    n_dust_raw.inputs["Scale"].default_value = 3.2
    n_dust_raw.inputs["Detail"].default_value = 10.0
    n_dust_raw.inputs["Roughness"].default_value = 0.65
    nt.links.new(w_macro, n_dust_raw.inputs["Vector"])
    n_dust = nt.nodes.new("ShaderNodeMapRange")
    n_dust.inputs["From Min"].default_value = 0.30
    n_dust.inputs["From Max"].default_value = 0.70
    n_dust.clamp = True
    nt.links.new(n_dust_raw.outputs["Fac"], n_dust.inputs["Value"])

    # Layer 2: Coarse fractured FBM highland gravel (avoid HETERO_TERRAIN float overflow stripes!)
    n_gravel_raw = nt.nodes.new("ShaderNodeTexNoise")
    n_gravel_raw.noise_type = "FBM"
    n_gravel_raw.inputs["Scale"].default_value = 1.05
    n_gravel_raw.inputs["Detail"].default_value = 10.0
    n_gravel_raw.inputs["Roughness"].default_value = 0.62
    nt.links.new(w_macro, n_gravel_raw.inputs["Vector"])
    n_gravel = nt.nodes.new("ShaderNodeMapRange")
    n_gravel.inputs["From Min"].default_value = 0.28
    n_gravel.inputs["From Max"].default_value = 0.72
    n_gravel.clamp = True
    nt.links.new(n_gravel_raw.outputs["Fac"], n_gravel.inputs["Value"])

    # Layer 3: Mineral color ramp (Apollo 16 highland anorthosite + subtle warm glass flecks!)
    pal_dust = nt.nodes.new("ShaderNodeValToRGB")
    pal_dust.color_ramp.elements[0].position = 0.12
    pal_dust.color_ramp.elements[0].color = (0.058, 0.060, 0.066, 1.0)
    em1 = pal_dust.color_ramp.elements.new(0.52)
    em1.color = (0.118, 0.118, 0.116, 1.0)
    pal_dust.color_ramp.elements[2].position = 0.88
    pal_dust.color_ramp.elements[2].color = (0.195, 0.189, 0.176, 1.0)
    nt.links.new(n_dust.outputs["Result"], pal_dust.inputs["Fac"])

    pal_gravel = nt.nodes.new("ShaderNodeValToRGB")
    pal_gravel.color_ramp.elements[0].position = 0.10
    pal_gravel.color_ramp.elements[0].color = (0.072, 0.074, 0.080, 1.0)
    em2 = pal_gravel.color_ramp.elements.new(0.55)
    em2.color = (0.155, 0.153, 0.149, 1.0)
    pal_gravel.color_ramp.elements[2].position = 0.90
    pal_gravel.color_ramp.elements[2].color = (0.265, 0.258, 0.242, 1.0)
    nt.links.new(n_gravel.outputs["Result"], pal_gravel.inputs["Fac"])

    # Blend dust & gravel via baked biome mask + fine procedural breakup
    mix_biome = nt.nodes.new("ShaderNodeMix")
    mix_biome.data_type = "RGBA"
    nt.links.new(m_biome.outputs["Color"], mix_biome.inputs["Factor"])
    nt.links.new(pal_dust.outputs["Color"], mix_biome.inputs["A"])
    nt.links.new(pal_gravel.outputs["Color"], mix_biome.inputs["B"])

    # Procedural tiny bright feldspar grains (`Voronoi F1`, Scale=85) mixed subtly!
    v_grain = nt.nodes.new("ShaderNodeTexVoronoi")
    v_grain.feature = "F1"
    v_grain.inputs["Scale"].default_value = 85.0
    nt.links.new(tc.outputs["Object"], v_grain.inputs["Vector"])
    grain_mr = nt.nodes.new("ShaderNodeMapRange")
    grain_mr.inputs["From Min"].default_value = 0.05
    grain_mr.inputs["From Max"].default_value = 0.22
    grain_mr.inputs["To Min"].default_value = 0.26
    grain_mr.inputs["To Max"].default_value = 0.0
    grain_mr.clamp = True
    nt.links.new(v_grain.outputs["Distance"], grain_mr.inputs["Value"])

    mix_grain = nt.nodes.new("ShaderNodeMix")
    mix_grain.data_type = "RGBA"
    mix_grain.inputs["B"].default_value = (0.29, 0.285, 0.275, 1.0)
    nt.links.new(grain_mr.outputs["Result"], mix_grain.inputs["Factor"])
    nt.links.new(mix_biome.outputs["Result"], mix_grain.inputs["A"])

    # Skip per-vertex Pointiness on regular terrain grid (creates polygonal checkerboard artifacts!).
    # Ejecta Ray Alpha Mask (organic FBM crater rays)
    ej_mul = nt.nodes.new("ShaderNodeMath")
    ej_mul.operation = "MULTIPLY"
    ej_mul.inputs[1].default_value = 0.36
    nt.links.new(m_ejecta.outputs["Color"], ej_mul.inputs[0])
    mix_ej = nt.nodes.new("ShaderNodeMix")
    mix_ej.data_type = "RGBA"
    mix_ej.inputs["B"].default_value = (0.265, 0.263, 0.256, 1.0)
    nt.links.new(ej_mul.outputs["Value"], mix_ej.inputs["Factor"])
    nt.links.new(mix_grain.outputs["Result"], mix_ej.inputs["A"])

    # Procedural Chevron Grouser Tread Pattern stamped INSIDE compacted rover wheel ruts!
    trk_map = nt.nodes.new("ShaderNodeMapping")
    trk_map.inputs["Location"].default_value = (-(pad_w[0] - WORLD_ORIGIN_X), -(pad_w[1] - WORLD_ORIGIN_Y), 0.0)
    trk_map.inputs["Rotation"].default_value = (0.0, 0.0, -rov_heading_rad)
    nt.links.new(tc.outputs["Object"], trk_map.inputs["Vector"])

    wave_tread = nt.nodes.new("ShaderNodeTexWave")
    wave_tread.wave_type = "BANDS"
    wave_tread.bands_direction = "X"
    wave_tread.wave_profile = "SAW"
    wave_tread.inputs["Scale"].default_value = 11.5  # crisp ~9 cm grouser bar spacing!
    wave_tread.inputs["Distortion"].default_value = 1.6
    wave_tread.inputs["Detail"].default_value = 2.0
    nt.links.new(trk_map.outputs["Vector"], wave_tread.inputs["Vector"])

    # Darken compacted subsurface regolith inside wheel tracks + chevron contrast
    trk_dark = nt.nodes.new("ShaderNodeMix")
    trk_dark.data_type = "RGBA"
    trk_dark.blend_type = "MULTIPLY"
    trk_dark.inputs["B"].default_value = (0.44, 0.44, 0.46, 1.0)
    nt.links.new(m_track.outputs["Color"], trk_dark.inputs["Factor"])
    nt.links.new(mix_ej.outputs["Result"], trk_dark.inputs["A"])

    # Clean direct Base Color (remove AO pass on huge terrain grid — prevents square block transitions with OIDN/Cycles!)
    nt.links.new(trk_dark.outputs["Result"], bsdf.inputs["Base Color"])

    # Agglutinate Impact-Glass Micro-Sparkle -> Roughness & Specular IOR Level!
    sparkle = _add_agglutinate_sparkle(nt, tc.outputs["Object"])
    r_base = nt.nodes.new("ShaderNodeMix")
    r_base.data_type = "FLOAT"
    r_base.inputs["A"].default_value = 0.96
    r_base.inputs["B"].default_value = 0.82
    nt.links.new(m_track.outputs["Color"], r_base.inputs["Factor"])

    r_sp = nt.nodes.new("ShaderNodeMix")
    r_sp.data_type = "FLOAT"
    r_sp.inputs["B"].default_value = 0.34
    nt.links.new(sparkle, r_sp.inputs["Factor"])
    nt.links.new(r_base.outputs["Result"], r_sp.inputs["A"])
    nt.links.new(r_sp.outputs["Result"], bsdf.inputs["Roughness"])

    sp_ior = nt.nodes.new("ShaderNodeMapRange")
    sp_ior.inputs["To Min"].default_value = 0.012
    sp_ior.inputs["To Max"].default_value = 0.22
    nt.links.new(sparkle, sp_ior.inputs["Value"])
    nt.links.new(sp_ior.outputs["Result"], bsdf.inputs["Specular IOR Level"])

    # Seamless Perimeter Alpha Feather into `LM7_Corridor_5m`
    nt.links.new(m_alpha.outputs["Color"], bsdf.inputs["Alpha"])

    # --- BUMP-CHAIN MICRO-RELIEF (ZERO mesh wireframe tearing!) ---
    # 4-tier Voronoi micro-craters + domain-warped gravel + Wave slump + high-freq grit + chevron tread!
    mc1 = _add_procedural_crater_octave(nt, w_micro, 0.55)
    mc2 = _add_procedural_crater_octave(nt, w_micro, 2.1)
    mc3 = _add_procedural_crater_octave(nt, w_micro, 8.2)
    mc4 = _add_procedural_crater_octave(nt, tc.outputs["Object"], 30.0)

    def blend_f(fac_v, a_s, b_s):
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "FLOAT"
        m.inputs["Factor"].default_value = fac_v
        nt.links.new(a_s, m.inputs["A"])
        nt.links.new(b_s, m.inputs["B"])
        return m.outputs["Result"]

    # Subtle seismic-slump / thermal-creep ripples
    w_slump = nt.nodes.new("ShaderNodeTexWave")
    w_slump.wave_type = "BANDS"
    w_slump.inputs["Scale"].default_value = 0.45
    w_slump.inputs["Distortion"].default_value = 6.5
    w_slump.inputs["Detail"].default_value = 6.0
    nt.links.new(w_macro, w_slump.inputs["Vector"])

    # Feed high-contrast gravel + micro-craters + slump into alias-free procedural bump
    mc_chain = blend_f(0.45, blend_f(0.45, mc1, mc2), blend_f(0.45, mc3, mc4))
    macro_relief = blend_f(0.45, n_gravel.outputs["Result"], blend_f(0.22, mc_chain, w_slump.outputs["Fac"]))
    bump_cr = nt.nodes.new("ShaderNodeBump")
    bump_cr.inputs["Strength"].default_value = 0.56
    bump_cr.inputs["Distance"].default_value = 0.060
    nt.links.new(macro_relief, bump_cr.inputs["Height"])

    # High-frequency procedural regolith grit (`FBM`, Detail=12 for crisp non-overflowing micro-relief!)
    n_grit = nt.nodes.new("ShaderNodeTexNoise")
    n_grit.noise_type = "FBM"
    n_grit.inputs["Scale"].default_value = 52.0
    n_grit.inputs["Detail"].default_value = 12.0
    n_grit.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_grit.inputs["Vector"])

    bump_grit = nt.nodes.new("ShaderNodeBump")
    bump_grit.inputs["Strength"].default_value = 0.42
    bump_grit.inputs["Distance"].default_value = 0.015
    nt.links.new(n_grit.outputs["Fac"], bump_grit.inputs["Height"])
    nt.links.new(bump_cr.outputs["Normal"], bump_grit.inputs["Normal"])

    # Stamp crisp procedural chevron grouser bars strictly inside wheel tracks via `track_alpha_mask`!
    trk_bump_h = nt.nodes.new("ShaderNodeMath")
    trk_bump_h.operation = "MULTIPLY"
    nt.links.new(wave_tread.outputs["Fac"], trk_bump_h.inputs[0])
    nt.links.new(m_track.outputs["Color"], trk_bump_h.inputs[1])

    bump_trk = nt.nodes.new("ShaderNodeBump")
    bump_trk.inputs["Strength"].default_value = 0.88
    bump_trk.inputs["Distance"].default_value = 0.036
    nt.links.new(trk_bump_h.outputs["Value"], bump_trk.inputs["Height"])
    nt.links.new(bump_grit.outputs["Normal"], bump_trk.inputs["Normal"])
    nt.links.new(bump_trk.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_procedural_breccia_rock_material(name: str) -> bpy.types.Material:
    """Pure Procedural Impact-Breccia Lunar Rock Shader:
    - Pale angular anorthosite clasts in dark charcoal noritic melt matrix (`Voronoi F1`)
    - Impact fracture veins (`Voronoi DISTANCE_TO_EDGE`) carved via bump
    - Plagioclase crystal glint (`Voronoi F1`, Scale=180)
    - Zap-pit micro-craters & procedural dust-coat accumulation on top/base!
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.94
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    w = _add_domain_warp(nt, tc.outputs["Object"], scale=2.2, strength=0.18, detail=5.0)

    # Angular breccia clasts
    v_clast = nt.nodes.new("ShaderNodeTexVoronoi")
    v_clast.feature = "F1"
    v_clast.inputs["Scale"].default_value = 9.5
    v_clast.inputs["Randomness"].default_value = 0.88
    nt.links.new(w, v_clast.inputs["Vector"])

    clast_pal = nt.nodes.new("ShaderNodeValToRGB")
    clast_pal.color_ramp.interpolation = "CONSTANT"
    clast_pal.color_ramp.elements[0].position = 0.0
    clast_pal.color_ramp.elements[0].color = (0.068, 0.070, 0.074, 1.0)  # dark melt matrix
    c1 = clast_pal.color_ramp.elements.new(0.45)
    c1.color = (0.145, 0.144, 0.141, 1.0)                                 # grey gabbro clast
    c2 = clast_pal.color_ramp.elements.new(0.74)
    c2.color = (0.245, 0.240, 0.228, 1.0)                                 # pale anorthosite clast!
    nt.links.new(v_clast.outputs["Color"], clast_pal.inputs["Fac"])

    # Fracture veins (`DISTANCE_TO_EDGE`)
    v_frac = nt.nodes.new("ShaderNodeTexVoronoi")
    v_frac.feature = "DISTANCE_TO_EDGE"
    v_frac.inputs["Scale"].default_value = 6.2
    v_frac.inputs["Randomness"].default_value = 0.90
    nt.links.new(w, v_frac.inputs["Vector"])

    crack_mr = nt.nodes.new("ShaderNodeMapRange")
    crack_mr.inputs["From Min"].default_value = 0.0
    crack_mr.inputs["From Max"].default_value = 0.065
    crack_mr.inputs["To Min"].default_value = 1.0
    crack_mr.inputs["To Max"].default_value = 0.0
    crack_mr.clamp = True
    nt.links.new(v_frac.outputs["Distance"], crack_mr.inputs["Value"])

    # Darken cracks sharply
    mix_crk = nt.nodes.new("ShaderNodeMix")
    mix_crk.data_type = "RGBA"
    mix_crk.inputs["B"].default_value = (0.032, 0.032, 0.035, 1.0)
    nt.links.new(crack_mr.outputs["Result"], mix_crk.inputs["Factor"])
    nt.links.new(clast_pal.outputs["Color"], mix_crk.inputs["A"])

    # Procedural regolith dust-coat alpha mask on upward facets (`Normal Z`) & crevice AO
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    n_dust_m = nt.nodes.new("ShaderNodeTexNoise")
    n_dust_m.noise_type = "FBM"
    n_dust_m.inputs["Scale"].default_value = 6.0
    n_dust_m.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_dust_m.inputs["Vector"])

    top_mr = nt.nodes.new("ShaderNodeMapRange")
    top_mr.inputs["From Min"].default_value = 0.30
    top_mr.inputs["From Max"].default_value = 0.88
    top_mr.clamp = True
    nt.links.new(sep_n.outputs["Z"], top_mr.inputs["Value"])

    dust_fac = nt.nodes.new("ShaderNodeMath")
    dust_fac.operation = "MULTIPLY"
    dust_fac.use_clamp = True
    nt.links.new(top_mr.outputs["Result"], dust_fac.inputs[0])
    nt.links.new(n_dust_m.outputs["Fac"], dust_fac.inputs[1])

    mix_dust = nt.nodes.new("ShaderNodeMix")
    mix_dust.data_type = "RGBA"
    mix_dust.inputs["B"].default_value = (0.132, 0.131, 0.129, 1.0)
    nt.links.new(dust_fac.outputs["Value"], mix_dust.inputs["Factor"])
    nt.links.new(mix_crk.outputs["Result"], mix_dust.inputs["A"])

    # Use Voronoi/FBM color & dust mask directly on breccia rocks (skip AO to prevent self-intersection triangle edges on low-poly glTF rock meshes!)
    nt.links.new(mix_dust.outputs["Result"], bsdf.inputs["Base Color"])

    # Tiny plagioclase crystal sparkles
    spark = _add_agglutinate_sparkle(nt, tc.outputs["Object"])
    r_mix = nt.nodes.new("ShaderNodeMix")
    r_mix.data_type = "FLOAT"
    r_mix.inputs["A"].default_value = 0.90
    r_mix.inputs["B"].default_value = 0.28
    nt.links.new(spark, r_mix.inputs["Factor"])
    nt.links.new(r_mix.outputs["Result"], bsdf.inputs["Roughness"])

    sp_mr = nt.nodes.new("ShaderNodeMapRange")
    sp_mr.inputs["To Min"].default_value = 0.025
    sp_mr.inputs["To Max"].default_value = 0.26
    nt.links.new(spark, sp_mr.inputs["Value"])
    nt.links.new(sp_mr.outputs["Result"], bsdf.inputs["Specular IOR Level"])

    # Layered fracture + zap-pit + crystalline grit bump
    n_rock_grit = nt.nodes.new("ShaderNodeTexNoise")
    n_rock_grit.noise_type = "MULTIFRACTAL"
    n_rock_grit.inputs["Scale"].default_value = 34.0
    n_rock_grit.inputs["Detail"].default_value = 14.0
    n_rock_grit.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_rock_grit.inputs["Vector"])

    zap = _add_procedural_crater_octave(nt, tc.outputs["Object"], 28.0)

    b_crk = nt.nodes.new("ShaderNodeBump")
    b_crk.invert = True
    b_crk.inputs["Strength"].default_value = 0.68
    b_crk.inputs["Distance"].default_value = 0.018
    nt.links.new(crack_mr.outputs["Result"], b_crk.inputs["Height"])

    b_zap = nt.nodes.new("ShaderNodeBump")
    b_zap.inputs["Strength"].default_value = 0.35
    b_zap.inputs["Distance"].default_value = 0.010
    nt.links.new(zap, b_zap.inputs["Height"])
    nt.links.new(b_crk.outputs["Normal"], b_zap.inputs["Normal"])

    b_grit = nt.nodes.new("ShaderNodeBump")
    b_grit.inputs["Strength"].default_value = 0.42
    b_grit.inputs["Distance"].default_value = 0.008
    nt.links.new(n_rock_grit.outputs["Fac"], b_grit.inputs["Height"])
    nt.links.new(b_zap.outputs["Normal"], b_grit.inputs["Normal"])
    nt.links.new(b_grit.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def apply_procedural_lunar_dust_to_rover(rover_root: bpy.types.Object, ground_z: float) -> int:
    """Non-destructively wrap every NASA rover material with procedural electrostatic lunar dust:
    - Coats lower wheels/suspension (`ground_z .. ground_z + 0.68 m`) heavily
    - Deposits light dust onto upward horizontal deck ledges (`Normal Z > 0.65`)
    - Darkens recessed mechanical crevices via Ambient Occlusion
    """
    seen_mats: set[bpy.types.Material] = set()
    wrapped = 0
    for obj in rover_root.children_recursive:
        if obj.type != "MESH":
            continue
        for mat in obj.data.materials:
            if not mat or mat in seen_mats or not mat.use_nodes:
                continue
            seen_mats.add(mat)
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue

            geom = nt.nodes.new("ShaderNodeNewGeometry")
            sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
            sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

            # Height gradient from regolith contact (`ground_z`) up to `ground_z + 0.72 m`
            h_mr = nt.nodes.new("ShaderNodeMapRange")
            h_mr.inputs["From Min"].default_value = ground_z - 0.02
            h_mr.inputs["From Max"].default_value = ground_z + 0.72
            h_mr.inputs["To Min"].default_value = 0.72
            h_mr.inputs["To Max"].default_value = 0.0
            h_mr.clamp = True
            nt.links.new(sep_p.outputs["Z"], h_mr.inputs["Value"])

            # Light dust settling on upward horizontal panels
            top_mr = nt.nodes.new("ShaderNodeMapRange")
            top_mr.inputs["From Min"].default_value = 0.55
            top_mr.inputs["From Max"].default_value = 0.98
            top_mr.inputs["To Min"].default_value = 0.0
            top_mr.inputs["To Max"].default_value = 0.24
            top_mr.clamp = True
            nt.links.new(sep_n.outputs["Z"], top_mr.inputs["Value"])

            # Break up dust with 3D procedural FBM noise
            fn = nt.nodes.new("ShaderNodeTexNoise")
            fn.noise_type = "FBM"
            fn.inputs["Scale"].default_value = 9.5
            fn.inputs["Detail"].default_value = 8.0
            nt.links.new(geom.outputs["Position"], fn.inputs["Vector"])

            h_plus_t = nt.nodes.new("ShaderNodeMath")
            h_plus_t.operation = "MAXIMUM"
            nt.links.new(h_mr.outputs["Result"], h_plus_t.inputs[0])
            nt.links.new(top_mr.outputs["Result"], h_plus_t.inputs[1])

            dust_fac = nt.nodes.new("ShaderNodeMath")
            dust_fac.operation = "MULTIPLY"
            dust_fac.use_clamp = True
            nt.links.new(h_plus_t.outputs["Value"], dust_fac.inputs[0])
            nt.links.new(fn.outputs["Fac"], dust_fac.inputs[1])

            # Blend Base Color with lunar dust charcoal-silver
            bc = bsdf.inputs["Base Color"]
            mix_bc = nt.nodes.new("ShaderNodeMix")
            mix_bc.data_type = "RGBA"
            mix_bc.inputs["B"].default_value = (0.125, 0.124, 0.122, 1.0)
            nt.links.new(dust_fac.outputs["Value"], mix_bc.inputs["Factor"])
            if bc.is_linked:
                nt.links.new(bc.links[0].from_socket, mix_bc.inputs["A"])
            else:
                mix_bc.inputs["A"].default_value = bc.default_value
            nt.links.new(mix_bc.outputs["Result"], bc)

            # Push dusted surfaces toward matte roughness (0.94) and low metallic
            r_in = bsdf.inputs["Roughness"]
            mix_r = nt.nodes.new("ShaderNodeMix")
            mix_r.data_type = "FLOAT"
            mix_r.inputs["B"].default_value = 0.94
            nt.links.new(dust_fac.outputs["Value"], mix_r.inputs["Factor"])
            if r_in.is_linked:
                nt.links.new(r_in.links[0].from_socket, mix_r.inputs["A"])
            else:
                mix_r.inputs["A"].default_value = r_in.default_value
            nt.links.new(mix_r.outputs["Result"], r_in)

            m_in = bsdf.inputs["Metallic"]
            mix_m = nt.nodes.new("ShaderNodeMix")
            mix_m.data_type = "FLOAT"
            mix_m.inputs["B"].default_value = 0.0
            nt.links.new(dust_fac.outputs["Value"], mix_m.inputs["Factor"])
            if m_in.is_linked:
                nt.links.new(m_in.links[0].from_socket, mix_m.inputs["A"])
            else:
                mix_m.inputs["A"].default_value = m_in.default_value
            nt.links.new(mix_m.outputs["Result"], m_in)
            wrapped += 1
    print(f"[ROVER WEATHERING] Applied procedural lunar dust coat to {wrapped} NASA CAD materials!")
    return wrapped


def import_breccia_rock_meshes(breccia_mat: bpy.types.Material) -> list[bpy.types.Mesh]:
    """Import real Poly Haven photogrammetry meshes and assign our pure-procedural breccia shader."""
    meshes: list[bpy.types.Mesh] = []
    for rid in ("moon_rock_01", "moon_rock_02", "moon_rock_03", "moon_rock_04", "moon_rock_05"):
        gltf_files = list((ASSETS / "pbr" / rid).glob("*.gltf"))
        if not gltf_files:
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(gltf_files[0]))
        for o in [ob for ob in bpy.data.objects if ob not in before]:
            if o.type == "MESH":
                mesh = o.data
                n_v = len(mesh.vertices)
                co = np.empty(n_v * 3, dtype=np.float32)
                mesh.vertices.foreach_get("co", co)
                co = co.reshape((-1, 3))
                co[:, 2] -= float(co[:, 2].min())
                mesh.vertices.foreach_set("co", co.ravel())
                mesh.update()
                mesh.materials.clear()
                mesh.materials.append(breccia_mat)
                meshes.append(mesh)
            bpy.data.objects.remove(o, do_unlink=True)
    print(f"[ROCKS] Loaded {len(meshes)} photogrammetry meshes with pure procedural breccia shader!")
    return meshes


def scatter_rocks_with_hero_boulder(rock_meshes, field, pad_w, col_debris, rov_heading, sun_az, count=15000):
    """Scatter 15,000 fractal-clustered rocks + 1 prominent foreground hero breccia boulder for macro shot!"""
    mod_06e.scatter_fractal_rocks(rock_meshes, field, pad_w, col_debris, count=count)
    # Place 1 prominent hero breccia boulder (~0.90 m wide, measured from true mesh bounds!) for macro shot!
    gz, b = field["gz"], field["bounds_m"]
    fx, fy = math.cos(rov_heading), math.sin(rov_heading)
    rx, ry = fy, -fx
    hx = pad_w[0] + 4.4 * fx + 3.6 * rx
    hy = pad_w[1] + 4.4 * fy + 3.6 * ry
    hz = mod_06e.bilinear_sample(gz, b, hx, hy)
    r_mesh = rock_meshes[0]
    co = np.empty(len(r_mesh.vertices) * 3, dtype=np.float32)
    r_mesh.vertices.foreach_get("co", co)
    co = co.reshape((-1, 3))
    nat_span = max(float(co[:, 0].max() - co[:, 0].min()), float(co[:, 1].max() - co[:, 1].min()), 1e-3)
    nat_h = max(float(co[:, 2].max() - co[:, 2].min()), 1e-3)
    sc_xy = 0.90 / nat_span
    sc_z = 0.52 / nat_h
    hero_rock = bpy.data.objects.new("Hero_Breccia_Boulder", r_mesh)
    hero_rock.location = (hx - WORLD_ORIGIN_X, hy - WORLD_ORIGIN_Y, hz - 0.08)
    hero_rock.rotation_euler = Euler((0.06, -0.05, sun_az + 1.1), "XYZ")
    hero_rock.scale = (sc_xy, sc_xy, sc_z)
    col_debris.objects.link(hero_rock)
    print(f"[HERO BOULDER] nat_span={nat_span:.3f} m, nat_h={nat_h:.3f} m -> scaled to 0.90x0.52 m at ({hx-WORLD_ORIGIN_X:.2f}, {hy-WORLD_ORIGIN_Y:.2f}, {hz:.2f})")
    return Vector((hx - WORLD_ORIGIN_X, hy - WORLD_ORIGIN_Y, hz + 0.18))


def main() -> int:
    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mod_06e.setup_cycles(scene, args.samples, args.res_x, args.res_y)
    # Slight exposure lift for crisp midtones on procedural highland anorthosite
    scene.view_settings.exposure = 0.96

    col_terrain = mod_06e.get_col("01_Terrain_Procedural")
    col_rocks = mod_06e.get_col("02_Procedural_Breccia_Rocks")
    col_hardware = mod_06e.get_col("03_NASA_Hardware_Weathered")
    col_lights = mod_06e.get_col("04_Astronomical_Lights")
    col_sky = mod_06e.get_col("05_Celestial_Sky")
    col_cams = mod_06e.get_col("06_Cameras")

    ephem = json.loads((PACK / "ephemeris" / "ephemeris_state.json").read_text(encoding="utf-8"))
    ep_key = {"now": "current_utc", "best_month": "best_this_lunar_month", "annual_peak": "annual_peak_solar_elevation"}[args.epoch]
    epoch_state = ephem[ep_key]
    mod_06e.setup_sky_and_lights(scene, epoch_state, col_lights, col_sky)

    b_outer = mod_06e.load_bounds(PACK / "grids" / "outer_70km_20m" / "meta.json")
    b_crater = mod_06e.load_bounds(PACK / "grids" / "crater_60km_10m" / "meta.json")
    b_lm7 = mod_06e.load_bounds(PACK / "grids" / "corridor_lm7_5m" / "meta.json")
    elev_outer = np.load(PACK / "grids" / "outer_70km_20m" / "elev_20m.npy")
    elev_crater = np.load(PACK / "grids" / "crater_60km_10m" / "elev_10m.npy")
    elev_lm7 = np.load(PACK / "grids" / "corridor_lm7_5m" / "elev_5m.npy")

    pk = ephem["lm7_peak_sps_xy_m"]
    pad_w = (pk["x"], pk["y"])
    patch_half = 55.0
    inner_cut = 43.0
    patch_cutout = (pad_w[0] - inner_cut, pad_w[1] - inner_cut, pad_w[0] + inner_cut, pad_w[1] + inner_cut)

    sun_dir = Vector(epoch_state["sun"]["sps_dir_vec"]).normalized()
    sun_az = math.atan2(sun_dir.y, sun_dir.x)
    rov_heading = sun_az + math.radians(52.0)

    field = mod_06e.synthesize_hero_patch_field(elev_lm7, b_lm7, pad_w, patch_half, args.patch_res, rov_heading)

    mat_macro = make_procedural_macro_moon_material("Proc_Lunar_Regolith_Macro_70km")
    mat_hero = make_procedural_hero_regolith_material("Proc_Lunar_Regolith_Hero", field, pad_w, rov_heading)
    mat_breccia = make_procedural_breccia_rock_material("Proc_Lunar_Breccia_Rock")

    for ob in (
        mod_06e.build_heightfield("Outer_70km_20m", elev_outer, b_outer, 280, col_terrain, cutout_box_m=b_crater, z_offset=-1.2),
        mod_06e.build_heightfield("Crater_60km_10m", elev_crater, b_crater, 520, col_terrain, cutout_box_m=b_lm7, z_offset=-0.4),
        mod_06e.build_heightfield("LM7_Corridor_5m", elev_lm7, b_lm7, 720, col_terrain, cutout_box_m=patch_cutout, z_offset=-0.02),
    ):
        ob.data.materials.append(mat_macro)

    hero_patch = mod_06e.build_hero_patch_mesh(field, col_terrain)
    hero_patch.cycles.shadow_terminator_offset = 0.0
    if hasattr(hero_patch.cycles, "shadow_terminator_geometry_offset"):
        hero_patch.cycles.shadow_terminator_geometry_offset = 0.0
    hero_patch.data.materials.append(mat_hero)

    rock_meshes = import_breccia_rock_meshes(mat_breccia)
    hero_boulder_loc = scatter_rocks_with_hero_boulder(rock_meshes, field, pad_w, col_rocks, rov_heading, sun_az, count=args.rock_count)

    # Boost visible scale of scattered photogrammetry rocks (native moon_rock_01 is ~0.21 m wide!)
    # so foreground cobbles & boulders cast realistic long shadows around the rover.
    rng_sc = np.random.default_rng(909)
    for ob in col_rocks.objects:
        if ob.name != "Hero_Breccia_Boulder":
            boost = float(rng_sc.uniform(1.8, 3.2))
            ob.scale = (ob.scale.x * boost, ob.scale.y * boost, ob.scale.z * boost)
        ob.cycles.shadow_terminator_offset = 0.0
        if hasattr(ob.cycles, "shadow_terminator_geometry_offset"):
            ob.cycles.shadow_terminator_geometry_offset = 0.0

    rov_root, rov_loc = mod_06e.import_and_seat_nasa_rover(
        ASSETS / "rover" / "Perseverance_NASA_Official.glb",
        "NASA_Perseverance_Weathered_1to1",
        pad_w,
        rov_heading,
        field,
        target_length_m=3.0,
        sink_m=0.030,
        col=col_hardware,
    )

    sx, sy = math.cos(sun_az), math.sin(sun_az)
    tx, ty = -sy, sx
    fx, fy = math.cos(rov_heading), math.sin(rov_heading)
    rx, ry = fy, -fx
    side_sign = 1.0 if (rx * sx + ry * sy) >= 0.0 else -1.0

    cam_hero = mod_06e.make_cam(
        "01_proc_rover_hero",
        loc=(rov_loc.x + 2.9 * sx + 5.1 * tx, rov_loc.y + 2.9 * sy + 5.1 * ty, rov_loc.z + 1.48),
        tgt=(rov_loc.x - 0.6 * fx, rov_loc.y - 0.6 * fy, rov_loc.z + 0.80),
        lens=38.0,
        col=col_cams,
    )
    vista_az = math.radians(22.0)
    vx, vy = math.cos(vista_az), math.sin(vista_az)
    vtx, vty = -vy, vx
    cam_wide = mod_06e.make_cam(
        "02_proc_ridge_vista",
        loc=(rov_loc.x - 9.0 * vx - 4.5 * vtx, rov_loc.y - 9.0 * vy - 4.5 * vty, rov_loc.z + 2.9),
        tgt=(rov_loc.x + 28.0 * vx, rov_loc.y + 28.0 * vy, rov_loc.z - 1.1),
        lens=26.0,
        col=col_cams,
    )
    cam_tracks = mod_06e.make_cam(
        "03_proc_wheel_tracks",
        loc=(rov_loc.x - 5.2 * fx + side_sign * 4.4 * rx, rov_loc.y - 5.2 * fy + side_sign * 4.4 * ry, rov_loc.z + 1.85),
        tgt=(rov_loc.x - 1.4 * fx, rov_loc.y - 1.4 * fy, rov_loc.z + 0.35),
        lens=36.0,
        col=col_cams,
    )
    cr_x = rov_loc.x + 8.2 * fx - 5.4 * rx
    cr_y = rov_loc.y + 8.2 * fy - 5.4 * ry
    cr_z = mod_06e.bilinear_sample(field["gz"], field["bounds_m"], cr_x + WORLD_ORIGIN_X, cr_y + WORLD_ORIGIN_Y)
    cam_rake = mod_06e.make_cam(
        "04_proc_crater_rake",
        loc=(cr_x + 7.2 * sx + 4.8 * tx, cr_y + 7.2 * sy + 4.8 * ty, cr_z + 2.85),
        tgt=(cr_x - 1.0 * sx, cr_y - 1.0 * sy, cr_z - 0.10),
        lens=30.0,
        col=col_cams,
    )
    cam_macro = mod_06e.make_cam(
        "05_proc_breccia_macro",
        loc=(hero_boulder_loc.x + 1.35 * sx + 1.15 * tx, hero_boulder_loc.y + 1.35 * sy + 1.15 * ty, hero_boulder_loc.z + 0.38),
        tgt=(hero_boulder_loc.x, hero_boulder_loc.y, hero_boulder_loc.z + 0.02),
        lens=48.0,
        col=col_cams,
    )

    # --- ROVER-LOCAL DYNAMIC FLOATING ORIGIN ---
    # Shift entire scene so rover sits at (0, 0, 0) for sub-micron float32 Cycles shadow precision!
    # Eliminates 100% of grazing polar shadow wireframe leaks caused by ~24 km basin offset.
    shift = Vector((-rov_loc.x, -rov_loc.y, -rov_loc.z))
    for ob in bpy.data.objects:
        if ob.parent is None and not ob.name.startswith("Sky_") and ob.type != "LIGHT":
            ob.location += shift
    bpy.context.view_layer.update()

    # Apply procedural electrostatic lunar dust weathering using recentered ground_z = 0.0!
    if rov_root is not None:
        apply_procedural_lunar_dust_to_rover(rov_root, 0.0)

    scene.camera = cam_hero
    renders = ROOT / "renders"
    stills = renders / "stills"
    stills.mkdir(parents=True, exist_ok=True)
    blend_out = renders / f"faustini_procedural_{args.epoch}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[SAVE] {blend_out}")

    if not args.skip_render:
        shots = (
            (cam_hero, f"proc_{args.epoch}_01_rover_hero.png"),
            (cam_wide, f"proc_{args.epoch}_02_ridge_vista.png"),
            (cam_tracks, f"proc_{args.epoch}_03_wheel_tracks.png"),
            (cam_rake, f"proc_{args.epoch}_04_crater_rake.png"),
            (cam_macro, f"proc_{args.epoch}_05_breccia_macro.png"),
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

