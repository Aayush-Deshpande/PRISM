#!/usr/bin/env python3
r"""Build & render a movie-grade, astronomically exact 1:1 Faustini Crater scene in Blender 5.2+ Cycles.

Run via:
    D:\Blender\blender.exe --background --python scripts/06b_build_faustini_blender.py -- --epoch now
    D:\Blender\blender.exe --background --python scripts/06b_build_faustini_blender.py -- --epoch annual_peak

Features:
- True 1:1 MOON_ME meters (zero vertical exaggeration), Z-up matching Blender natively:
    X_bl = x_m - 82000.0 (East)
    Y_bl = y_m - 14000.0 (North in SPS)
    Z_bl = z_m           (Elevation rel. 1,737.4 km sphere)
- Exact JPL DE421 / NAIF MOON_ME Sun & Earth direction vectors, angular diameters, and
  Earthshine phase loaded directly from `faustini_map_pack/ephemeris/ephemeris_state.json`.
- 3-tier nested terrain: 70 km outer shadow-casting horizon + 60 km crater bowl + 5 m LM7 hero corridor.
- Physically grounded lunar regolith shader (Principled BSDF + Oren-Nayar Diffuse Roughness, low
  real lunar albedo ~0.11–0.19, multi-scale micro-bump, slope-driven rock variation).
- Real DFSAR CPR-weighted angular boulder instances near LM7 Peak & hero camera sightlines.
- Cycles OptiX (RTX 4050 GPU) + AgX color management + OpenImageDenoise + 4 movie-grade hero renders.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
PACK = ROOT / "faustini_map_pack"
WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0

# Exact MOON_ME SPS bounds
OUTER_BOUNDS = (48632.0, -20253.0, 118632.0, 49747.0)  # replaced accurately from meta.json
CRATER_BOUNDS = (52000.0, -14000.0, 112000.0, 46000.0)
LM7_BOUNDS = (54000.0, -10000.0, 74000.0, 10000.0)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build movie-grade Faustini Blender Cycles scene.")
    parser.add_argument(
        "--epoch",
        choices=("now", "best_month", "annual_peak"),
        default="now",
        help="Astronomical epoch from ephemeris_state.json",
    )
    parser.add_argument("--samples", type=int, default=48, help="Base Cycles samples (hero shots use 1.3x)")
    parser.add_argument("--res-x", type=int, default=1920)
    parser.add_argument("--res-y", type=int, default=1080)
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--tag", default=None, help="Optional filename prefix tag for rendered stills")
    return parser.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_exclusively(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def setup_cycles_optix(scene: bpy.types.Scene, samples: int, res_x: int, res_y: int) -> str:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = "CPU"
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_found = False
            for dev in prefs.devices:
                if dev.type == backend:
                    dev.use = True
                    gpu_found = True
                else:
                    dev.use = False
            if gpu_found:
                chosen = backend
                break
        except Exception:
            continue

    scene.cycles.device = "GPU" if chosen != "CPU" else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    # Cinematic AgX color management (strong Apollo-like highlight roll-off)
    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            continue
    for lk in ("AgX - Punchy", "AgX - Medium High Contrast", "AgX - High Contrast", "None"):
        try:
            scene.view_settings.look = lk
            break
        except Exception:
            continue
    scene.view_settings.exposure = 1.35
    scene.view_settings.gamma = 1.0
    print(f"[INFO] Cycles backend={chosen} | samples={samples} | {res_x}x{res_y} | vt={scene.view_settings.view_transform} look={scene.view_settings.look}")
    return chosen


def load_bounds(meta_path: Path) -> tuple[float, float, float, float]:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    b = meta["bounds"] if "bounds" in meta else meta.get("bounds_m")
    if isinstance(b, dict):
        return float(b["left"]), float(b["bottom"]), float(b["right"]), float(b["top"])
    return float(b[0]), float(b[1]), float(b[2]), float(b[3])


def build_heightfield_mesh(
    name: str,
    elev: np.ndarray,
    bounds_m: tuple[float, float, float, float],
    target_res: int,
    col: bpy.types.Collection,
    cutout_box_m: tuple[float, float, float, float] | None = None,
    z_offset: float = 0.0,
    extra_slope: np.ndarray | None = None,
) -> bpy.types.Object:
    """Build a crisp Z-up MOON_ME heightfield mesh directly via NumPy + foreach_set."""
    left, bottom, right, top = bounds_m
    h_src, w_src = elev.shape
    rows = np.linspace(0, h_src - 1, target_res).round().astype(np.int32)
    cols = np.linspace(0, w_src - 1, target_res).round().astype(np.int32)
    z = elev[np.ix_(rows, cols)].astype(np.float32)
    z = np.nan_to_num(z, nan=float(np.nanmedian(elev))) + float(z_offset)

    xs = np.linspace(left, right, target_res, dtype=np.float32) - np.float32(WORLD_ORIGIN_X)
    ys = np.linspace(top, bottom, target_res, dtype=np.float32) - np.float32(WORLD_ORIGIN_Y)  # row 0 = North/top
    gx, gy = np.meshgrid(xs, ys)

    verts = np.column_stack((gx.ravel(), gy.ravel(), z.ravel())).astype(np.float32)

    # Quad indices (CCW when viewed from +Z upward!)
    rr = np.arange(target_res - 1, dtype=np.int32)
    cc = np.arange(target_res - 1, dtype=np.int32)
    r_idx, c_idx = np.meshgrid(rr, cc, indexing="ij")
    v00 = r_idx * target_res + c_idx
    v10 = v00 + target_res
    v01 = v00 + 1
    v11 = v10 + 1

    # Optionally omit interior quads covered by a higher-res nested layer (leaving 1-quad overlap skirt)
    if cutout_box_m is not None:
        cl, cb, cr, ct = cutout_box_m
        pad = 2.0 * abs(float(xs[1] - xs[0]))
        cx_world = (gx[:-1, :-1] + gx[1:, 1:]) * 0.5 + WORLD_ORIGIN_X
        cy_world = (gy[:-1, :-1] + gy[1:, 1:]) * 0.5 + WORLD_ORIGIN_Y
        keep = ~(
            (cx_world > cl + pad)
            & (cx_world < cr - pad)
            & (cy_world > cb + pad)
            & (cy_world < ct - pad)
        )
        v00, v10, v01, v11 = v00[keep], v10[keep], v01[keep], v11[keep]
    else:
        v00, v10, v01, v11 = v00.ravel(), v10.ravel(), v01.ravel(), v11.ravel()

    # Two CCW triangles per quad: (v00, v10, v01) and (v10, v11, v01) -> +Z normal!
    t1 = np.column_stack((v00, v10, v01))
    t2 = np.column_stack((v10, v11, v01))
    tris = np.vstack((t1, t2)).astype(np.int32)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.ravel())

    n_tris = len(tris)
    mesh.loops.add(n_tris * 3)
    mesh.loops.foreach_set("vertex_index", tris.ravel())
    mesh.polygons.add(n_tris)
    mesh.polygons.foreach_set("loop_start", np.arange(n_tris, dtype=np.int32) * 3)
    mesh.polygons.foreach_set("loop_total", np.full(n_tris, 3, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(n_tris, dtype=bool))

    # UV layer spanning [0, 1] x [0, 1] (top-left image = (0, 1) in Blender UV!)
    u = np.linspace(0.0, 1.0, target_res, dtype=np.float32)
    v = np.linspace(1.0, 0.0, target_res, dtype=np.float32)
    gu, gv = np.meshgrid(u, v)
    vert_uv = np.column_stack((gu.ravel(), gv.ravel())).astype(np.float32)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_layer.data.foreach_set("uv", vert_uv[tris.ravel()].ravel())

    # Optional real slope vertex color attribute for authentic rock/scree blending
    if extra_slope is not None:
        slp_s = extra_slope[np.ix_(rows, cols)].astype(np.float32)
        slp_n = np.clip(np.nan_to_num(slp_s, nan=10.0) / 35.0, 0.0, 1.0).ravel()
        vcol = mesh.color_attributes.new(name="slope_norm", type="FLOAT_COLOR", domain="POINT")
        rgba = np.column_stack((slp_n, slp_n, slp_n, np.ones_like(slp_n))).astype(np.float32)
        vcol.data.foreach_set("color", rgba.ravel())

    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    link_exclusively(obj, col)
    print(f"[MESH] {name}: {len(verts):,} verts, {n_tris:,} tris | step={abs(float(xs[1]-xs[0])):.1f} m")
    return obj


def build_lunar_regolith_material(name: str, use_slope_attr: bool = True, cpr_image_path: Path | None = None) -> bpy.types.Material:
    """Physically grounded ultra-matte lunar regolith shader (Oren-Nayar + 3-octave micro-bump)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (800, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (450, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.94
    bsdf.inputs["Specular IOR Level"].default_value = 0.06
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.85  # Oren-Nayar retroreflection!

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Object-space coordinates (true 1:1 meters!)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1000, 0)

    # Macro highland albedo variation (~0.095 dark dusty hollows to ~0.20 bright anorthosite ridges)
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-680, 260)
    noise_macro.inputs["Scale"].default_value = 0.00045
    noise_macro.inputs["Detail"].default_value = 6.0
    noise_macro.inputs["Roughness"].default_value = 0.58
    nt.links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    # Medium ejecta/gravel variation
    noise_med = nt.nodes.new("ShaderNodeTexNoise")
    noise_med.location = (-680, -20)
    noise_med.inputs["Scale"].default_value = 0.012
    noise_med.inputs["Detail"].default_value = 10.0
    noise_med.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex_coord.outputs["Object"], noise_med.inputs["Vector"])

    # Fine regolith dust grain
    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.location = (-680, -300)
    noise_fine.inputs["Scale"].default_value = 0.35
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.72
    nt.links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    # Albedo ramp (authentic neutral slightly-warm lunar grey)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-340, 260)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.090, 0.089, 0.087, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.195, 0.192, 0.188, 1.0)
    nt.links.new(noise_macro.outputs["Fac"], ramp.inputs["Fac"])

    color_out = ramp.outputs["Color"]

    # Brighten steeper crater walls slightly (exposed highland rock vs. mature dark regolith dust)
    if use_slope_attr:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "slope_norm"
        attr.location = (-340, 480)
        mix_slp = nt.nodes.new("ShaderNodeMix")
        mix_slp.data_type = "RGBA"
        mix_slp.location = (80, 320)
        mix_slp.inputs["B"].default_value = (0.245, 0.242, 0.236, 1.0)
        nt.links.new(attr.outputs["Fac"], mix_slp.inputs["Factor"])
        nt.links.new(color_out, mix_slp.inputs["A"])
        color_out = mix_slp.outputs["Result"]

    # Subtle micro-detail tint from fine noise
    mix_det = nt.nodes.new("ShaderNodeMix")
    mix_det.data_type = "RGBA"
    mix_det.blend_type = "MULTIPLY"
    mix_det.location = (240, 220)
    mix_det.inputs["Factor"].default_value = 0.28
    nt.links.new(color_out, mix_det.inputs["A"])
    ramp_med = nt.nodes.new("ShaderNodeValToRGB")
    ramp_med.location = (-340, 20)
    ramp_med.color_ramp.elements[0].position = 0.2
    ramp_med.color_ramp.elements[0].color = (0.68, 0.68, 0.68, 1.0)
    ramp_med.color_ramp.elements[1].position = 0.8
    ramp_med.color_ramp.elements[1].color = (1.12, 1.11, 1.09, 1.0)
    nt.links.new(noise_med.outputs["Fac"], ramp_med.inputs["Fac"])
    nt.links.new(ramp_med.outputs["Color"], mix_det.inputs["B"])
    nt.links.new(mix_det.outputs["Result"], bsdf.inputs["Base Color"])

    # Layered 2-stage bump: medium rocky undulations + fine dust micro-grain
    bump_med = nt.nodes.new("ShaderNodeBump")
    bump_med.location = (-60, -180)
    bump_med.inputs["Strength"].default_value = 0.32
    bump_med.inputs["Distance"].default_value = 1.6
    nt.links.new(noise_med.outputs["Fac"], bump_med.inputs["Height"])

    bump_fine = nt.nodes.new("ShaderNodeBump")
    bump_fine.location = (180, -220)
    bump_fine.inputs["Strength"].default_value = 0.26
    bump_fine.inputs["Distance"].default_value = 0.18
    nt.links.new(noise_fine.outputs["Fac"], bump_fine.inputs["Height"])
    nt.links.new(bump_med.outputs["Normal"], bump_fine.inputs["Normal"])
    nt.links.new(bump_fine.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_boulder_prototypes(col: bpy.types.Collection) -> list[bpy.types.Mesh]:
    """Create 4 angular lunar breccia boulder prototypes with realistic matte rock material."""
    mat = bpy.data.materials.new("Lunar_Boulder_Mat")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.145, 0.142, 0.139, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.90
    bsdf.inputs["Specular IOR Level"].default_value = 0.08
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.80

    rng = np.random.default_rng(42)
    meshes: list[bpy.types.Mesh] = []
    for k in range(4):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        # Anisotropic facet chipping for angular basalt/breccia silhouette
        sx, sy, sz = rng.uniform(0.8, 1.4), rng.uniform(0.7, 1.3), rng.uniform(0.45, 0.78)
        for v in bm.verts:
            p = v.co
            n = 1.0 + 0.24 * math.sin(p.x * 3.1 + k) * math.cos(p.y * 2.7 - k) + float(rng.uniform(-0.14, 0.14))
            v.co = Vector((p.x * sx * n, p.y * sy * n, p.z * sz * n))
            # Slightly flatten underside so boulder embeds naturally in regolith
            if v.co.z < -0.25:
                v.co.z *= 0.45
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"Boulder_Proto_{k}")
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = False  # crisp fractured rock facets!
        mesh.materials.append(mat)
        meshes.append(mesh)
    return meshes


def scatter_cpr_weighted_boulders(
    elev_5m: np.ndarray,
    slope_5m: np.ndarray,
    cpr_5m: np.ndarray | None,
    center_xy_world: tuple[float, float],
    radius_m: float,
    count: int,
    col: bpy.types.Collection,
    exclude_xy_world: tuple[float, float] | None = None,
    exclude_radius_m: float = 12.0,
) -> int:
    """Scatter instanced angular boulders weighted by real DFSAR CPR roughness + slope."""
    left, bottom, right, top = LM7_BOUNDS
    h, w = elev_5m.shape
    cx, cy = center_xy_world
    # Build pixel window inside LM7
    c0 = max(0, int((cx - radius_m - left) / 5.0))
    c1 = min(w - 1, int((cx + radius_m - left) / 5.0))
    r0 = max(0, int((top - (cy + radius_m)) / 5.0))
    r1 = min(h - 1, int((top - (cy - radius_m)) / 5.0))
    if c1 <= c0 or r1 <= r0:
        return 0

    sub_z = elev_5m[r0:r1, c0:c1]
    sub_slp = np.nan_to_num(slope_5m[r0:r1, c0:c1], nan=10.0)
    if cpr_5m is not None:
        sub_cpr = np.nan_to_num(cpr_5m[r0:r1, c0:c1], nan=0.25)
    else:
        sub_cpr = np.full_like(sub_z, 0.25)

    # Weight = real radar CPR + modest slope boost (rocky rims shed regolith!), zero boulders on extreme cliffs
    weights = np.clip(sub_cpr, 0.05, 1.5) * (0.6 + np.clip(sub_slp / 20.0, 0.0, 1.5))
    weights[~np.isfinite(sub_z) | (sub_slp > 38.0)] = 0.0
    w_flat = weights.ravel()
    total_w = float(w_flat.sum())
    if total_w <= 0.0:
        return 0
    probs = w_flat / total_w

    rng = np.random.default_rng(1337)
    chosen = rng.choice(len(probs), size=count, replace=True, p=probs)
    protos = make_boulder_prototypes(col)

    sw = sub_z.shape[1]
    placed = 0
    for idx in chosen:
        rr = int(idx // sw)
        cc = int(idx % sw)
        gr = r0 + rr
        gc = c0 + cc
        abs_x = left + (gc + float(rng.uniform(0.0, 1.0))) * 5.0
        abs_y = top - (gr + float(rng.uniform(0.0, 1.0))) * 5.0
        if exclude_xy_world is not None and math.hypot(abs_x - exclude_xy_world[0], abs_y - exclude_xy_world[1]) < exclude_radius_m:
            continue
        wx = abs_x - WORLD_ORIGIN_X
        wy = abs_y - WORLD_ORIGIN_Y
        wz = float(elev_5m[gr, gc])
        if not math.isfinite(wz):
            continue
        scale = float(rng.lognormal(mean=0.25, sigma=0.58))
        scale = min(max(scale, 0.55), 5.8)
        obj = bpy.data.objects.new(f"Boulder_{placed:04d}", protos[placed % len(protos)])
        obj.location = (wx, wy, wz - scale * 0.14)  # partially embedded in dust!
        obj.rotation_euler = Euler(
            (float(rng.uniform(-0.22, 0.22)), float(rng.uniform(-0.22, 0.22)), float(rng.uniform(0, 2 * math.pi))),
            "XYZ",
        )
        obj.scale = (scale, scale, scale)
        col.objects.link(obj)
        placed += 1
    print(f"[BOULDERS] Scattered {placed:,} DFSAR CPR-weighted lunar boulders within r={radius_m:.0f} m of LM7 Peak")
    return placed


def setup_vacuum_world(scene: bpy.types.Scene) -> None:
    """True lunar vacuum: pitch-black sky + subtle pinpoint distant stars (zero atmosphere)."""
    world = bpy.data.worlds.new("Lunar_Vacuum_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (450, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (220, 0)
    bg.inputs["Strength"].default_value = 1.0

    # Subtle pinpoint starfield via high-threshold Voronoi F1 distance
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-680, 0)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-440, 0)
    vor.inputs["Scale"].default_value = 320.0
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 0)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (2.8, 3.0, 3.5, 1.0)
    ramp.color_ramp.elements[1].position = 0.055
    ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_astronomical_lights(epoch_state: dict, col: bpy.types.Collection) -> None:
    """Exact DE421 SUN + real phase-scaled EARTHSHINE lights in MOON_ME Z-up frame."""
    sun_info = epoch_state["sun"]
    earth_info = epoch_state["earth"]

    # Primary solar lamp (shines along local -Z -> local +Z points TOWARD Sun!)
    sun_dir = Vector(sun_info["sps_dir_vec"]).normalized()
    sun_data = bpy.data.lights.new("Sun_DE421", type="SUN")
    sun_data.energy = 16.0
    sun_data.color = (1.0, 0.992, 0.975)
    sun_data.angle = math.radians(float(sun_info["angular_diameter_deg"]))
    sun_obj = bpy.data.objects.new("Sun_DE421", sun_data)
    sun_obj.location = (0.0, 0.0, 12000.0)
    sun_obj.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()
    col.objects.link(sun_obj)

    # Subtle cool-blue Earthshine fill directed straight from real Earth at this UTC instant
    earth_dir = Vector(earth_info["sps_dir_vec"]).normalized()
    earth_data = bpy.data.lights.new("Earthshine_DE421", type="SUN")
    earth_data.energy = max(0.012, float(earth_info["illuminated_fraction"]) * 0.055)
    earth_data.color = (0.50, 0.69, 1.0)
    earth_data.angle = math.radians(max(1.5, float(earth_info["angular_diameter_deg"])))
    earth_obj = bpy.data.objects.new("Earthshine_DE421", earth_data)
    earth_obj.location = (0.0, 0.0, 12000.0)
    earth_obj.rotation_euler = earth_dir.to_track_quat("Z", "Y").to_euler()
    col.objects.link(earth_obj)

    print(
        f"[LIGHT] UTC={epoch_state['utc']} | Sun az={sun_info['sps_azimuth_ccw_from_plus_x_deg']:.2f}°, "
        f"el={sun_info['sps_elevation_deg']:+.3f}°, diam={sun_info['angular_diameter_deg']:.4f}° | "
        f"Earth el={earth_info['sps_elevation_deg']:+.2f}°, illum={earth_info['illuminated_fraction']*100:.1f}%"
    )


def build_celestial_sky_objects(epoch_state: dict, col: bpy.types.Collection) -> None:
    """Place Sun, Earth (true phase!), and DE421 planets in the black sky at exact true angular sizes."""
    sun_info = epoch_state["sun"]
    earth_info = epoch_state["earth"]

    # 1. Exact Sun disk (0.54 deg angular diameter, d=120 km)
    d_sun = 120_000.0
    r_sun = d_sun * math.tan(math.radians(float(sun_info["angular_diameter_deg"]) * 0.5))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r_sun)
    sun_ball = bpy.context.active_object
    sun_ball.name = "Sky_Sun_DE421"
    sun_ball.location = Vector(sun_info["sps_dir_vec"]).normalized() * d_sun
    sun_ball.visible_shadow = False
    mat_sun = bpy.data.materials.new("Sky_Sun_Emissive")
    mat_sun.use_nodes = True
    nt = mat_sun.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.99, 0.96, 1.0)
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.985, 0.95, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 95.0
    sun_ball.data.materials.append(mat_sun)
    link_exclusively(sun_ball, col)

    # 2. Exact Earth globe (~2.05 deg angular diameter, d=110 km) — lit directly by Sun_DE421 for true phase!
    d_earth = 110_000.0
    r_earth = d_earth * math.tan(math.radians(float(earth_info["angular_diameter_deg"]) * 0.5))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=r_earth)
    earth_ball = bpy.context.active_object
    earth_ball.name = "Sky_Earth_DE421"
    earth_ball.location = Vector(earth_info["sps_dir_vec"]).normalized() * d_earth
    earth_ball.visible_shadow = False
    for p in earth_ball.data.polygons:
        p.use_smooth = True
    mat_earth = bpy.data.materials.new("Sky_Earth_Marble")
    mat_earth.use_nodes = True
    ent = mat_earth.node_tree
    ent.nodes.clear()
    eout = ent.nodes.new("ShaderNodeOutputMaterial")
    ebsdf = ent.nodes.new("ShaderNodeBsdfPrincipled")
    ebsdf.inputs["Roughness"].default_value = 0.72
    ebsdf.inputs["Specular IOR Level"].default_value = 0.18
    etc = ent.nodes.new("ShaderNodeTexCoord")
    en = ent.nodes.new("ShaderNodeTexNoise")
    en.inputs["Scale"].default_value = 4.2
    en.inputs["Detail"].default_value = 8.0
    eramp = ent.nodes.new("ShaderNodeValToRGB")
    eramp.color_ramp.elements[0].position = 0.36
    eramp.color_ramp.elements[0].color = (0.04, 0.18, 0.56, 1.0)  # deep ocean blue
    e_mid = eramp.color_ramp.elements.new(0.56)
    e_mid.color = (0.14, 0.36, 0.20, 1.0)  # subtle continents
    eramp.color_ramp.elements[2].position = 0.66
    eramp.color_ramp.elements[2].color = (0.88, 0.91, 0.96, 1.0)  # white cloud bands
    ent.links.new(etc.outputs["Object"], en.inputs["Vector"])
    ent.links.new(en.outputs["Fac"], eramp.inputs["Fac"])
    ent.links.new(eramp.outputs["Color"], ebsdf.inputs["Base Color"])
    ent.links.new(ebsdf.outputs["BSDF"], eout.inputs["Surface"])
    earth_ball.data.materials.append(mat_earth)
    link_exclusively(earth_ball, col)

    # 3. Visible major planets (exact DE421 directions; optical 1-px PSF minimum size so sub-arcmin planets render crisply)
    d_p = 135_000.0
    min_vis_r = d_p * math.tan(math.radians(0.06 / 2.0))  # ~1 px crisp point source at 1080p
    for pname, pinfo in epoch_state.get("planets", {}).items():
        true_r = d_p * math.tan(math.radians(float(pinfo["angular_diameter_deg"]) * 0.5))
        r_draw = max(true_r, min_vis_r)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=r_draw)
        pball = bpy.context.active_object
        pball.name = f"Sky_Planet_{pname.capitalize()}"
        pball.location = Vector(pinfo["sps_dir_vec"]).normalized() * d_p
        pball.visible_shadow = False
        pmat = bpy.data.materials.new(f"Sky_{pname}_Mat")
        pmat.use_nodes = True
        pbsdf = next(n for n in pmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        rgb = tuple(pinfo["color_rgb"]) + (1.0,)
        pbsdf.inputs["Base Color"].default_value = rgb
        pbsdf.inputs["Emission Color"].default_value = rgb
        pbsdf.inputs["Emission Strength"].default_value = 18.0
        pball.data.materials.append(pmat)
        link_exclusively(pball, col)
        print(
            f"[SKY] {pname.capitalize():8s}: az={pinfo['sps_azimuth_ccw_from_plus_x_deg']:6.2f}°, "
            f"el={pinfo['sps_elevation_deg']:+6.2f}°, true={pinfo['angular_diameter_arcsec']:.2f}\""
        )
    print(f"[SKY] Sun disk r={r_sun:.1f} m ({sun_info['angular_diameter_deg']:.4f}°) | Earth globe r={r_earth:.1f} m ({earth_info['angular_diameter_deg']:.4f}°)")


def make_lupex_rover_proxy(
    x_bl: float, y_bl: float, z_bl: float, heading_rad: float, col: bpy.types.Collection
) -> bpy.types.Object:
    """True 1:1 LUPEX-class rover placeholder (1.6m L x 1.2m W x 0.55m body, 1.65m mast cam)."""
    parent = bpy.data.objects.new("Rover_Proxy_LUPEX_1to1", None)
    parent.location = (x_bl, y_bl, z_bl)
    parent.rotation_euler = Euler((0.0, 0.0, heading_rad), "XYZ")
    col.objects.link(parent)

    mat_gold = bpy.data.materials.new("Rover_MLI_Gold")
    mat_gold.use_nodes = True
    gb = next(n for n in mat_gold.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    gb.inputs["Base Color"].default_value = (0.85, 0.62, 0.16, 1.0)
    gb.inputs["Metallic"].default_value = 0.92
    gb.inputs["Roughness"].default_value = 0.34

    mat_dark = bpy.data.materials.new("Rover_Chassis_Dark")
    mat_dark.use_nodes = True
    db = next(n for n in mat_dark.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    db.inputs["Base Color"].default_value = (0.12, 0.13, 0.15, 1.0)
    db.inputs["Metallic"].default_value = 0.65
    db.inputs["Roughness"].default_value = 0.52

    def add_box(nm: str, size: tuple[float, float, float], loc: tuple[float, float, float], mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = nm
        o.scale = size
        o.location = loc
        o.data.materials.append(mat)
        link_exclusively(o, col)
        o.parent = parent

    # Chassis deck (ground clearance 0.35m, body 0.55m tall -> top at 0.90m)
    add_box("Rover_Chassis", (1.60, 1.20, 0.55), (0.0, 0.0, 0.625), mat_gold)
    # 4 wheels (0.42m diam, 0.22m wide) resting flush at z=0.0
    for wx in (-0.62, 0.62):
        for wy in (-0.72, 0.72):
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.21, depth=0.22, location=(wx, wy, 0.21), rotation=(math.pi / 2, 0, 0))
            wh = bpy.context.active_object
            wh.name = f"Rover_Wheel_{wx:+.1f}_{wy:+.1f}"
            wh.data.materials.append(mat_dark)
            link_exclusively(wh, col)
            wh.parent = parent
    # Camera mast (top at exact 1.65m above regolith!)
    add_box("Rover_Mast_Pole", (0.08, 0.08, 0.75), (0.55, 0.0, 1.275), mat_dark)
    add_box("Rover_Cam_Head", (0.24, 0.36, 0.16), (0.58, 0.0, 1.65), mat_gold)
    # Solar panel wing angled low for South Polar grazing sunlight
    add_box("Rover_Solar_Wing", (1.10, 1.45, 0.04), (-0.15, 0.0, 1.05), mat_dark)
    return parent


def make_camera(
    name: str,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    lens_mm: float,
    col: bpy.types.Collection,
    clip_end: float = 250000.0,
) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.5
    cam_data.clip_end = clip_end
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam_obj)
    return cam_obj


def sample_elev_at_world(elev: np.ndarray, bounds_m: tuple[float, float, float, float], wx_bl: float, wy_bl: float) -> float:
    left, bottom, right, top = bounds_m
    xm = wx_bl + WORLD_ORIGIN_X
    ym = wy_bl + WORLD_ORIGIN_Y
    h, w = elev.shape
    c = int(np.clip((xm - left) / (right - left) * (w - 1), 0, w - 1))
    r = int(np.clip((top - ym) / (top - bottom) * (h - 1), 0, h - 1))
    val = float(elev[r, c])
    return val if math.isfinite(val) else 0.0


def main() -> int:
    args = parse_args()
    clear_scene()
    scene = bpy.context.scene
    setup_cycles_optix(scene, args.samples, args.res_x, args.res_y)
    setup_vacuum_world(scene)

    col_terrain = get_or_create_collection("01_Terrain")
    col_boulders = get_or_create_collection("02_Boulders_CPR")
    col_lights = get_or_create_collection("03_Astronomical_Lights")
    col_cams = get_or_create_collection("04_Cameras")
    col_sky = get_or_create_collection("05_Celestial_Sky")
    col_rover = get_or_create_collection("06_Rover_Proxy_1to1")

    # Load exact JPL DE421 MOON_ME ephemeris state
    ephem_path = PACK / "ephemeris" / "ephemeris_state.json"
    ephem_all = json.loads(ephem_path.read_text(encoding="utf-8"))
    epoch_key = {
        "now": "current_utc",
        "best_month": "best_this_lunar_month",
        "annual_peak": "annual_peak_solar_elevation",
    }[args.epoch]
    epoch_state = ephem_all[epoch_key]
    setup_astronomical_lights(epoch_state, col_lights)
    build_celestial_sky_objects(epoch_state, col_sky)

    # Load verified bounds from sub-manifests
    b_outer = load_bounds(PACK / "grids" / "outer_70km_20m" / "meta.json")
    b_crater = load_bounds(PACK / "grids" / "crater_60km_10m" / "meta.json")
    b_lm7 = load_bounds(PACK / "grids" / "corridor_lm7_5m" / "meta.json")

    elev_outer = np.load(PACK / "grids" / "outer_70km_20m" / "elev_20m.npy")
    elev_crater = np.load(PACK / "grids" / "crater_60km_10m" / "elev_10m.npy")
    slope_crater = np.load(PACK / "grids" / "crater_60km_10m" / "slope_deg_10m.npy")
    elev_lm7 = np.load(PACK / "grids" / "corridor_lm7_5m" / "elev_5m.npy")
    slope_lm7 = np.load(PACK / "grids" / "corridor_lm7_5m" / "slope_deg_5m.npy")
    cpr_path = PACK / "grids" / "corridor_lm7_5m" / "dfsar_union_cpr_5m.npy"
    cpr_lm7 = np.load(cpr_path) if cpr_path.exists() else None

    # Build 3-tier 1:1 terrain (zero z-fighting via interior cutouts!)
    mat_regolith = build_lunar_regolith_material("Lunar_Regolith_Mat", use_slope_attr=True)

    obj_outer = build_heightfield_mesh(
        "Outer_70km_20m", elev_outer, b_outer, target_res=320, col=col_terrain,
        cutout_box_m=b_crater, z_offset=-1.2,
    )
    obj_crater = build_heightfield_mesh(
        "Crater_60km_10m", elev_crater, b_crater, target_res=560, col=col_terrain,
        cutout_box_m=b_lm7, z_offset=-0.4, extra_slope=slope_crater,
    )
    obj_lm7 = build_heightfield_mesh(
        "LM7_Corridor_5m", elev_lm7, b_lm7, target_res=800, col=col_terrain,
        z_offset=0.0, extra_slope=slope_lm7,
    )
    for ob in (obj_outer, obj_crater, obj_lm7):
        ob.data.materials.append(mat_regolith)

    # Locate exact LM7 Peak & F2 in Blender coords
    pk_info = ephem_all["lm7_peak_sps_xy_m"]
    pk_x = pk_info["x"] - WORLD_ORIGIN_X
    pk_y = pk_info["y"] - WORLD_ORIGIN_Y
    pk_z = sample_elev_at_world(elev_lm7, b_lm7, pk_x, pk_y)

    # Sub-crater F2 (-87.39, 82.31) -> verified SPS (78445.7, 10592.3)
    f2_x = 78445.7 - WORLD_ORIGIN_X
    f2_y = 10592.3 - WORLD_ORIGIN_Y
    f2_z = sample_elev_at_world(elev_crater, b_crater, f2_x, f2_y)

    # Faustini basin center & Malinkin
    fc_x, fc_y = 83632.1 - WORLD_ORIGIN_X, 14746.6 - WORLD_ORIGIN_Y
    fc_z = sample_elev_at_world(elev_crater, b_crater, fc_x, fc_y)

    # Exact 1:1 LUPEX rover pad near sunlit LM7 Peak (clear 12 m boulder exclusion zone!)
    rov_pad_world_x = pk_info["x"] - 40.0
    rov_pad_world_y = pk_info["y"] - 30.0
    rov_pad_x = rov_pad_world_x - WORLD_ORIGIN_X
    rov_pad_y = rov_pad_world_y - WORLD_ORIGIN_Y
    rov_pad_z = sample_elev_at_world(elev_lm7, b_lm7, rov_pad_x, rov_pad_y)
    # Orient rover facing slightly northeast across Faustini abyss
    rov_heading = math.atan2(fc_y - rov_pad_y, fc_x - rov_pad_x)
    make_lupex_rover_proxy(rov_pad_x, rov_pad_y, rov_pad_z, rov_heading, col_rover)

    # Scatter real DFSAR CPR-weighted lunar boulders around LM7 Peak (excluding rover pad!)
    scatter_cpr_weighted_boulders(
        elev_lm7, slope_lm7, cpr_lm7,
        center_xy_world=(pk_info["x"], pk_info["y"]),
        radius_m=950.0,
        count=1800,
        col=col_boulders,
        exclude_xy_world=(rov_pad_world_x, rov_pad_world_y),
        exclude_radius_m=12.0,
    )

    # 5 Movie-grade 1080p cameras (including true 1:1 rover-follow + sky Earth/Sun shot!)
    cam_orbital = make_camera(
        "01_orbital_faustini",
        location=(fc_x - 32000.0, fc_y - 44000.0, 29000.0),
        target=(fc_x + 1000.0, fc_y - 1000.0, fc_z + 300.0),
        lens_mm=38.0,
        col=col_cams,
    )
    cam_ridge = make_camera(
        "02_lm7_ridge_hero",
        location=(pk_x - 380.0, pk_y - 310.0, pk_z + 75.0),
        target=(fc_x + 1500.0, fc_y + 1000.0, fc_z + 500.0),
        lens_mm=28.0,
        col=col_cams,
    )
    cam_f2 = make_camera(
        "03_f2_abyss",
        location=(f2_x - 5200.0, f2_y - 4600.0, f2_z + 3400.0),
        target=(fc_x + 2500.0, fc_y + 7000.0, fc_z + 1800.0),
        lens_mm=26.0,
        col=col_cams,
    )
    # Classic third-person chase camera trailing 5.2 m behind true 1:1 LUPEX rover at 2.1 m eye height!
    hx, hy = math.cos(rov_heading), math.sin(rov_heading)
    cam_rover_follow = make_camera(
        "04_rover_follow_1to1",
        location=(rov_pad_x - 5.2 * hx, rov_pad_y - 5.2 * hy, rov_pad_z + 2.1),
        target=(rov_pad_x + 80.0 * hx, rov_pad_y + 80.0 * hy, rov_pad_z + 0.5),
        lens_mm=28.0,
        col=col_cams,
    )
    # Sky framing camera perched behind the rover pointing straight at real Earth + Sun on the horizon!
    earth_v = Vector(epoch_state["earth"]["sps_dir_vec"]).normalized()
    sun_v = Vector(epoch_state["sun"]["sps_dir_vec"]).normalized()
    sky_mid = (earth_v + sun_v).normalized()
    cam_sky = make_camera(
        "05_earth_sun_sky_1to1",
        location=(rov_pad_x - 4.8 * sky_mid.x, rov_pad_y - 4.8 * sky_mid.y, rov_pad_z + 1.85),
        target=(rov_pad_x + 1200.0 * sky_mid.x, rov_pad_y + 1200.0 * sky_mid.y, rov_pad_z + 1200.0 * max(0.03, sky_mid.z)),
        lens_mm=50.0,
        col=col_cams,
    )

    scene.camera = cam_rover_follow

    # Save master .blend
    renders_dir = ROOT / "renders"
    stills_dir = renders_dir / "stills"
    stills_dir.mkdir(parents=True, exist_ok=True)
    tag = args.tag or args.epoch
    blend_path = renders_dir / f"faustini_hero_{tag}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[SAVE] Saved master scene: {blend_path}")

    if not args.skip_render:
        render_plan = [
            (cam_orbital, f"{tag}_01_orbital_faustini.png", args.samples),
            (cam_ridge, f"{tag}_02_lm7_ridge_hero.png", int(args.samples * 1.3)),
            (cam_f2, f"{tag}_03_f2_abyss.png", args.samples),
            (cam_rover_follow, f"{tag}_04_rover_follow_1to1.png", int(args.samples * 1.3)),
            (cam_sky, f"{tag}_05_earth_sun_sky_1to1.png", args.samples),
        ]
        for cam, fname, smp in render_plan:
            scene.camera = cam
            scene.cycles.samples = smp
            out_png = stills_dir / fname
            scene.render.filepath = str(out_png)
            print(f"[RENDER] {fname} ({smp} samples) ...")
            bpy.ops.render.render(write_still=True)
            print(f"[DONE]   {out_png}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

