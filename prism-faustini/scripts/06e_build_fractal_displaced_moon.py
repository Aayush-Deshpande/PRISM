r"""Photorealistic 1:1 Faustini Crater — Multi-Scale Displacement, Alpha Masking & Fractal Elements.

Run via:
    D:\Blender\blender.exe --background --python scripts/06e_build_fractal_displaced_moon.py -- --epoch annual_peak --samples 512

Key Upgrades over 06d:
1. HYBRID TRUE DISPLACEMENT MAPPING
   - Macro base : Real NASA LOLA (70 km 20m, 60 km 10m) & PGDA Product 78 LM7 (5m/px), 1:1 MOON_ME
   - Mid-scale  : Baked 700x700 (~15.7 cm) NumPy geometric displacement on `Hero_Scanned_Patch_110m`:
                  * 6-octave FBM + Ridged Multifractal regolith hummocks & clods
                  * ~240 power-law equilibrium impact craters (domain-warped bowl + raised ejecta rim)
                  * Carved rover approach wheel ruts + sidewall berms + chevron grouser ripples
   - Micro-scale: True Cycles shader `BOTH` displacement blending 4K scanned `moon_01` & `moon_02`
                  height maps + `HETERO_TERRAIN` + `MULTIFRACTAL` + 3-octave `Voronoi` micro-craters
   - Seam fix   : Radial smoothstep taper of hero displacement down to 0 BEFORE patch edge alpha fade

2. TRUE ALPHA MASKING
   - Perimeter Alpha Feather (`r=45..54 m`): smooth `Principled BSDF` Alpha fade over overlapping
     `LM7_Corridor_5m` (zero hard square seam or lighting discontinuity!)
   - Baked `1024x1024` float/PNG masks (`track_alpha_mask.png`, `crater_ejecta_mask.png`,
     `fractal_biome_mask.png`) driving albedo darkening, compaction roughness, and bright crater rays
   - Slope + Height + Fractal alpha blending across fine dust (`moon_01`), rocky ejecta (`moon_02`),
     and bright crushed highland breccia (crater rim crests & steep slopes)
   - Ambient Occlusion contact darkening mask under wheels and boulders
   - Rock Dust-Coat Alpha Mask: accumulates powdery lunar regolith on rock tops and buried bases

3. FRACTAL ELEMENTS
   - Self-similar power-law cratering from 42 km Faustini down to 15 cm Voronoi micro-pits
   - Fractal-clustered rock scattering (`12,000` instanced Poly Haven photogrammetry `moon_rock_01..05`
     meshes biased onto crater rims & multi-octave FBM ejecta rays, grounded onto exact displaced Z!)
   - Sub-centimeter fractal micro-normal / grit layers for sharp close-up Hasselblad detail

4. EXACT TERRAIN-ALIGNED ROVER SEATING
   - Samples final displaced heightfield at the rover wheel footprint, aligns pitch & roll to local
     terrain plane, and seats all 6 wheels identically inside the carved chevron tracks.
   - Removes stray bundled `Icosphere` placeholder mesh from NASA's `Perseverance_NASA_Official.glb`.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "faustini_map_pack"
ASSETS = ROOT / "assets"
MASKS_DIR = ROOT / "renders" / "masks"
WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--epoch", choices=("now", "best_month", "annual_peak"), default="annual_peak")
    p.add_argument("--samples", type=int, default=512)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--patch-res", type=int, default=700)
    p.add_argument("--rock-count", type=int, default=12000)
    p.add_argument("--include-lm", action="store_true")
    p.add_argument("--skip-render", action="store_true")
    return p.parse_args(argv)


def get_col(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link_only(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def load_bounds(meta_path: Path) -> tuple[float, float, float, float]:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    b = meta["bounds"] if "bounds" in meta else meta.get("bounds_m")
    if isinstance(b, dict):
        return float(b["left"]), float(b["bottom"]), float(b["right"]), float(b["top"])
    return float(b[0]), float(b[1]), float(b[2]), float(b[3])


def bilinear_sample(grid: np.ndarray, bounds_m: tuple[float, float, float, float], x_w, y_w):
    left, bottom, right, top = bounds_m
    h, w = grid.shape
    fx = np.clip((np.asarray(x_w, dtype=np.float64) - left) / (right - left) * (w - 1), 0.0, w - 1.0001)
    fy = np.clip((top - np.asarray(y_w, dtype=np.float64)) / (top - bottom) * (h - 1), 0.0, h - 1.0001)
    c0, r0 = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    dx, dy = fx - c0, fy - r0
    z = (
        grid[r0, c0] * (1.0 - dx) + grid[r0, c0 + 1] * dx
    ) * (1.0 - dy) + (
        grid[r0 + 1, c0] * (1.0 - dx) + grid[r0 + 1, c0 + 1] * dx
    ) * dy
    return float(z) if np.ndim(z) == 0 else z


# ---------------------------------------------------------------------------
# Fast Vectorized 2D Fractal Noise & Equilibrium Lunar Cratering (NumPy)
# ---------------------------------------------------------------------------

def _hash2(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    n = ix.astype(np.uint64) * np.uint64(374761393) + iy.astype(np.uint64) * np.uint64(668265263) + np.uint64(seed * 1442695041)
    n = (n ^ (n >> np.uint64(13))) * np.uint64(1274126177)
    n = n ^ (n >> np.uint64(16))
    return (n & np.uint64(0xFFFFFF)).astype(np.float64) / float(0x1000000)


def value_noise_2d(x: np.ndarray, y: np.ndarray, seed: int) -> np.ndarray:
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(ix, iy, seed)
    b = _hash2(ix + 1, iy, seed)
    c = _hash2(ix, iy + 1, seed)
    d = _hash2(ix + 1, iy + 1, seed)
    return (a * (1.0 - ux) + b * ux) * (1.0 - uy) + (c * (1.0 - ux) + d * ux) * uy


def fbm_2d(x: np.ndarray, y: np.ndarray, octaves: int = 6, base_freq: float = 0.05, lacunarity: float = 2.08, gain: float = 0.52, seed: int = 101) -> np.ndarray:
    amp = 0.5
    freq = base_freq
    total = np.zeros_like(x, dtype=np.float64)
    norm = 0.0
    for i in range(octaves):
        # Rotate slightly per octave to break grid alignment
        ang = i * 0.57
        ca, sa = math.cos(ang), math.sin(ang)
        xr = (x * ca - y * sa) * freq
        yr = (x * sa + y * ca) * freq
        total += amp * (value_noise_2d(xr, yr, seed + i * 31) * 2.0 - 1.0)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-8)


def ridged_multifractal_2d(x: np.ndarray, y: np.ndarray, octaves: int = 5, base_freq: float = 0.09, seed: int = 409) -> np.ndarray:
    amp = 0.55
    freq = base_freq
    total = np.zeros_like(x, dtype=np.float64)
    norm = 0.0
    weight = np.ones_like(x, dtype=np.float64)
    for i in range(octaves):
        ang = i * 0.73 + 0.21
        ca, sa = math.cos(ang), math.sin(ang)
        xr = (x * ca - y * sa) * freq
        yr = (x * sa + y * ca) * freq
        n = value_noise_2d(xr, yr, seed + i * 47) * 2.0 - 1.0
        sig = 1.0 - np.abs(n)
        sig = sig * sig * weight
        weight = np.clip(sig * 1.85, 0.25, 1.0)
        total += sig * amp
        norm += amp
        freq *= 2.13
        amp *= 0.50
    return total / max(norm, 1e-8)


def synthesize_hero_patch_field(
    elev_lm7: np.ndarray,
    b_lm7: tuple[float, float, float, float],
    pad_w: tuple[float, float],
    patch_half: float,
    res: int,
    rov_heading_rad: float,
) -> dict:
    """Build exact hybrid displaced heightfield + alpha masks for the 110x110 m hero patch."""
    px0, py0 = pad_w
    xs_w = np.linspace(px0 - patch_half, px0 + patch_half, res)
    ys_w = np.linspace(py0 + patch_half, py0 - patch_half, res)
    gx_w, gy_w = np.meshgrid(xs_w, ys_w)
    lx = gx_w - px0  # local meters relative to rover center
    ly = gy_w - py0
    rad = np.hypot(lx, ly)

    # Real 1:1 LM7 5m DEM baseline
    base_z = bilinear_sample(elev_lm7, b_lm7, gx_w, gy_w).astype(np.float64)

    # Domain warp coordinates via low-freq FBM for natural lunar irregularity
    warp_x = fbm_2d(lx, ly, octaves=3, base_freq=0.045, seed=17) * 2.6
    warp_y = fbm_2d(lx, ly, octaves=3, base_freq=0.045, seed=29) * 2.6
    wx_f = lx + warp_x
    wy_f = ly + warp_y

    # Multi-octave fractal regolith hummocks + ridged breccia bumps
    fbm_macro = fbm_2d(wx_f, wy_f, octaves=6, base_freq=0.055, lacunarity=2.12, gain=0.52, seed=101)
    ridged_mid = ridged_multifractal_2d(wx_f, wy_f, octaves=5, base_freq=0.11, seed=409)
    fbm_fine = fbm_2d(lx, ly, octaves=4, base_freq=0.42, lacunarity=2.15, gain=0.50, seed=733)

    # Power-law equilibrium cratering (240 overlapping impact craters + ejecta rays!)
    rng = np.random.default_rng(202612)
    crater_dz = np.zeros_like(lx, dtype=np.float64)
    ejecta_mask = np.zeros_like(lx, dtype=np.float64)
    crater_rim_mask = np.zeros_like(lx, dtype=np.float64)

    # Curated hero foreground craters positioned near camera sightline + rover flank
    fwd_x, fwd_y = math.cos(rov_heading_rad), math.sin(rov_heading_rad)
    right_x, right_y = fwd_y, -fwd_x
    hero_craters = [
        # (offset_fwd, offset_right, radius_m, depth_ratio)
        (8.2, -5.4, 3.8, 0.21),
        (14.5, 4.2, 5.4, 0.19),
        (-9.8, 6.2, 4.2, 0.20),
        (21.0, -9.5, 7.2, 0.18),
        (4.8, 6.8, 1.8, 0.22),
        (-5.6, -7.2, 2.3, 0.21),
        (10.8, 1.5, 1.25, 0.22),
        (-13.5, -4.5, 5.8, 0.19),
    ]
    craters = []
    for of, or_, cr, dr in hero_craters:
        cx = of * fwd_x + or_ * right_x
        cy = of * fwd_y + or_ * right_y
        craters.append((cx, cy, cr, dr))

    # Procedural power-law population across patch (kept clear of rover core r < 3.4 m)
    for _ in range(280):
        u = float(rng.random())
        # Power-law diameters ~ 0.35 m to 6.5 m radius
        cr = float(np.clip(0.32 * ((1.0 - u * 0.96) ** -0.62), 0.32, 6.2))
        cx = float(rng.uniform(-44.0, 44.0))
        cy = float(rng.uniform(-44.0, 44.0))
        if math.hypot(cx, cy) < cr + 2.8:
            continue
        dr = float(rng.uniform(0.14, 0.23))
        craters.append((cx, cy, cr, dr))

    # Apply C-infinity-smooth crater bowl + raised rim + continuous ejecta ramp (ZERO vertical cliffs!)
    ejecta_fbm = 0.5 + 0.5 * fbm_2d(wx_f, wy_f, octaves=4, base_freq=0.38, seed=911)
    for cx, cy, cr, dr in craters:
        dx = lx - cx + warp_x * min(0.24, cr * 0.065)
        dy = ly - cy + warp_y * min(0.24, cr * 0.065)
        rr = np.hypot(dx, dy) / cr
        active = rr < 2.6
        if not np.any(active):
            continue
        ra = rr[active]
        depth = cr * dr
        # Smooth continuous crater profile (no np.where cliff anywhere at ra == 1.0!)
        bowl = -depth * np.exp(-(ra * ra) * 2.35)
        rim = depth * 0.42 * np.exp(-((ra - 1.05) / 0.30) ** 2)
        ejecta_env = smoothstep(0.68, 1.18, ra) * np.exp(-np.maximum(0.0, ra - 1.05) * 1.95)
        ejecta = depth * 0.14 * ejecta_env
        crater_dz[active] += bowl + rim + ejecta

        # Organic FBM-modulated fresh ejecta apron (zero synthetic flower petals!)
        fresh = min(1.0, 0.30 + 0.55 * (1.0 / (1.0 + cr * 0.30)))
        em = fresh * np.exp(-((ra - 1.08) / 0.58) ** 2) * (0.35 + 0.85 * ejecta_fbm[active])
        ejecta_mask[active] = np.maximum(ejecta_mask[active], em)
        crater_rim_mask[active] = np.maximum(crater_rim_mask[active], np.exp(-((ra - 1.05) / 0.26) ** 2))

    # Carved Rover Approach Tracks (20 m trailing path behind rover along -fwd vector!)
    # Express grid in rover-aligned frame (s = along heading, t = lateral right)
    s_coord = lx * fwd_x + ly * fwd_y
    t_coord = lx * right_x + ly * right_y
    # Slight natural gentle curve in the rover's approach track
    curve_t = 0.55 * np.sin(np.clip(-s_coord, 0.0, 26.0) * 0.14)
    t_shifted = t_coord - curve_t

    # Perseverance track width (native outer span 2.70m, wheel width 0.40m -> half_track = 1.15 * 0.965 = 1.11m)
    half_track = 1.11
    wheel_hw = 0.20
    d_left = np.abs(t_shifted + half_track)
    d_right = np.abs(t_shifted - half_track)
    d_wheel = np.minimum(d_left, d_right)

    # Active along approach behind rover (-24 m .. +1.05 m front wheel center)
    along_mask = smoothstep(-24.0, -21.0, s_coord) * (1.0 - smoothstep(0.95, 1.35, s_coord))
    rut_profile = (1.0 - smoothstep(wheel_hw * 0.58, wheel_hw * 1.08, d_wheel))
    berm_profile = np.exp(-((d_wheel - wheel_hw * 1.24) / 0.095) ** 2)
    # Periodic chevron grouser ripples matching Perseverance tread spacing (~0.11 m)
    grouser = np.sin(s_coord * (2.0 * math.pi / 0.13) + np.abs(t_shifted) * 5.0)
    track_dz = along_mask * (-0.052 * rut_profile + 0.024 * berm_profile + 0.008 * rut_profile * grouser)
    track_alpha = np.clip(along_mask * np.clip(rut_profile * 1.15 + berm_profile * 0.35, 0.0, 1.0), 0.0, 1.0)

    # Keep central rover wheelbase free of huge boulders/extreme spikes, smooth edge taper to 0 before alpha fade!
    rover_calm = smoothstep(1.8, 5.2, np.hypot(lx * 0.85, ly * 0.85))
    disp_edge_taper = 1.0 - smoothstep(33.0, 44.5, rad)  # strictly 0 by r = 44.5 m!
    alpha_edge_feather = 1.0 - smoothstep(45.5, 53.8, rad)  # overlaps LM7_Corridor_5m from 45..54 m!

    total_disp = (
        0.34 * fbm_macro * (0.35 + 0.65 * rover_calm)
        + 0.16 * (ridged_mid - 0.35) * (0.40 + 0.60 * rover_calm)
        + 0.045 * fbm_fine
        + crater_dz * (0.20 + 0.80 * rover_calm)
    ) * disp_edge_taper + track_dz * disp_edge_taper

    final_z = base_z + total_disp

    # Biome fractal mask (0 = dusty fine moon_01 swales, 1 = rocky coarse moon_02 ridges & ejecta)
    biome_mask = np.clip(
        0.5 + 0.42 * fbm_2d(lx, ly, octaves=5, base_freq=0.075, seed=557) + 0.48 * ridged_mid - 0.25 + 0.55 * ejecta_mask,
        0.0,
        1.0,
    )
    # Rock clustering fractal density field (higher on crater rims & fractal ejecta bands!)
    rock_density = np.clip(
        0.16 + 0.65 * (0.5 + 0.5 * fbm_2d(lx, ly, octaves=4, base_freq=0.11, seed=829)) ** 1.8 + 1.35 * crater_rim_mask + 0.45 * ejecta_mask,
        0.02,
        1.5,
    )

    # Save diagnostic/shader masks into renders/masks/ via Blender's native Image API (no PIL dependency!)
    MASKS_DIR.mkdir(parents=True, exist_ok=True)
    def save_u8_mask(arr: np.ndarray, fname: str) -> Path:
        p = MASKS_DIR / fname
        h_m, w_m = arr.shape
        # Flip vertically: NumPy row 0 is top; Blender image buffer row 0 is bottom!
        a = np.flipud(np.clip(arr.astype(np.float32), 0.0, 1.0))
        rgba = np.ones((h_m, w_m, 4), dtype=np.float32)
        rgba[:, :, 0] = a
        rgba[:, :, 1] = a
        rgba[:, :, 2] = a
        img = bpy.data.images.new(fname, width=w_m, height=h_m, alpha=False, float_buffer=False)
        img.colorspace_settings.name = "Non-Color"
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = str(p)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        return p

    track_png = save_u8_mask(track_alpha, "track_alpha_mask.png")
    ejecta_png = save_u8_mask(np.clip(ejecta_mask, 0.0, 1.0), "crater_ejecta_mask.png")
    biome_png = save_u8_mask(biome_mask, "fractal_biome_mask.png")
    alpha_png = save_u8_mask(alpha_edge_feather, "patch_edge_alpha_mask.png")

    print(
        f"[FRACTAL FIELD] res={res}x{res} | craters={len(craters)} | "
        f"disp_range=[{total_disp.min():.3f}, {total_disp.max():.3f}] m | "
        f"track_cov={100.0 * (track_alpha > 0.2).mean():.2f}%"
    )
    return {
        "gx_w": gx_w,
        "gy_w": gy_w,
        "gz": final_z.astype(np.float32),
        "bounds_m": (px0 - patch_half, py0 - patch_half, px0 + patch_half, py0 + patch_half),
        "rock_density": rock_density,
        "crater_rim_mask": crater_rim_mask,
        "track_png": track_png,
        "ejecta_png": ejecta_png,
        "biome_png": biome_png,
        "alpha_png": alpha_png,
        "crater_dz": crater_dz,
        "disp_edge_taper": disp_edge_taper,
        "xs_w": xs_w,
        "ys_w": ys_w,
        "rover_calm": rover_calm,
    }


def setup_cycles(scene: bpy.types.Scene, samples: int, res_x: int, res_y: int) -> None:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    backend_used = "CPU"
    for b in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = b
            prefs.get_devices()
            found = False
            for d in prefs.devices:
                if d.type == b:
                    d.use = True
                    found = True
                else:
                    d.use = False
            if found:
                backend_used = b
                break
        except Exception:
            continue

    scene.cycles.device = "GPU" if backend_used != "CPU" else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.007
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_indirect = 10.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            continue
    for lk in ("AgX - Medium High Contrast", "AgX - Punchy", "None"):
        try:
            scene.view_settings.look = lk
            break
        except Exception:
            continue
    scene.view_settings.exposure = 0.90
    scene.view_settings.gamma = 1.0
    print(f"[CYCLES] {backend_used} | {res_x}x{res_y} | {samples} spp | {scene.view_settings.view_transform} / {scene.view_settings.look}")


def _load_img(path: Path, colorspace: str) -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_macro_moon_material(name: str) -> bpy.types.Material:
    """Chalky, bone-dry, fractal-detailed macro lunar regolith (zero glossy sheen at grazing angles!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.012  # Eliminate grazing-angle plastic sheen!
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.97
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    def tiled_set(base_dir: Path, prefix: str, sc: float):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sc, sc, sc)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        def img_n(fname, cs):
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = _load_img(base_dir / fname, cs)
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            return tn

        return (
            img_n(f"{prefix}_diff_4k.jpg", "sRGB"),
            img_n(f"{prefix}_rough_4k.jpg", "Non-Color"),
            img_n(f"{prefix}_nor_gl_4k.jpg", "Non-Color"),
        )

    d1, r1, n1 = tiled_set(ASSETS / "pbr" / "moon_01", "moon_01", 0.025)
    d2, r2, n2 = tiled_set(ASSETS / "pbr" / "moon_02", "moon_02", 0.0085)

    # Fractal mask blending moon_01 & moon_02 with zero visible tiling
    fn_mask = nt.nodes.new("ShaderNodeTexNoise")
    fn_mask.noise_type = "FBM"
    fn_mask.inputs["Scale"].default_value = 0.0045
    fn_mask.inputs["Detail"].default_value = 9.0
    fn_mask.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], fn_mask.inputs["Vector"])

    # Slope alpha mask: steep crater walls expose brighter highland rock/talus
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep.inputs["Vector"])
    slope_mr = nt.nodes.new("ShaderNodeMapRange")
    slope_mr.inputs["From Min"].default_value = 0.72
    slope_mr.inputs["From Max"].default_value = 0.99
    slope_mr.inputs["To Min"].default_value = 1.32
    slope_mr.inputs["To Max"].default_value = 0.95
    nt.links.new(sep.outputs["Z"], slope_mr.inputs["Value"])

    mix_d = nt.nodes.new("ShaderNodeMix")
    mix_d.data_type = "RGBA"
    nt.links.new(fn_mask.outputs["Fac"], mix_d.inputs["Factor"])
    nt.links.new(d1.outputs["Color"], mix_d.inputs["A"])
    nt.links.new(d2.outputs["Color"], mix_d.inputs["B"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.14
    nt.links.new(slope_mr.outputs["Result"], hsv.inputs["Value"])
    # Scale base albedo down to lunar highland ~0.42
    math_v = nt.nodes.new("ShaderNodeMath")
    math_v.operation = "MULTIPLY"
    math_v.inputs[1].default_value = 0.42
    nt.links.new(slope_mr.outputs["Result"], math_v.inputs[0])
    nt.links.new(math_v.outputs["Value"], hsv.inputs["Value"])
    nt.links.new(mix_d.outputs["Result"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.96

    # Match multi-scale fractal bump on macro slopes so far hills never look smooth
    mix_n = nt.nodes.new("ShaderNodeMix")
    mix_n.data_type = "RGBA"
    nt.links.new(fn_mask.outputs["Fac"], mix_n.inputs["Factor"])
    nt.links.new(n1.outputs["Color"], mix_n.inputs["A"])
    nt.links.new(n2.outputs["Color"], mix_n.inputs["B"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.10
    nt.links.new(mix_n.outputs["Result"], nmap.inputs["Color"])

    # Fractal multifractal crags + smooth soft FBM undulations (no crisp sticker rings!)
    mf = nt.nodes.new("ShaderNodeTexNoise")
    mf.noise_type = "MULTIFRACTAL"
    mf.inputs["Scale"].default_value = 0.06
    mf.inputs["Detail"].default_value = 12.0
    mf.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], mf.inputs["Vector"])

    ht_macro = nt.nodes.new("ShaderNodeTexNoise")
    ht_macro.noise_type = "HETERO_TERRAIN"
    ht_macro.inputs["Scale"].default_value = 0.022
    ht_macro.inputs["Detail"].default_value = 10.0
    ht_macro.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], ht_macro.inputs["Vector"])

    mix_b = nt.nodes.new("ShaderNodeMix")
    mix_b.data_type = "FLOAT"
    mix_b.inputs["Factor"].default_value = 0.45
    nt.links.new(mf.outputs["Fac"], mix_b.inputs["A"])
    nt.links.new(ht_macro.outputs["Fac"], mix_b.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.68
    bump.inputs["Distance"].default_value = 0.95
    nt.links.new(mix_b.outputs["Result"], bump.inputs["Height"])
    nt.links.new(nmap.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_hero_fractal_alpha_material(name: str, field: dict) -> bpy.types.Material:
    """Hero 110x110 m lunar material with:
    - True Cycles BOTH displacement (4K moon_01+02 + HETERO_TERRAIN + MULTIFRACTAL + 3-octave Voronoi pits)
    - Alpha masking (perimeter feather + baked rover track mask + ejecta ray mask + slope/biome mask + AO)
    - High-frequency fractal grit normal layering for close-up Hasselblad crispness
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    try:
        mat.displacement_method = "BOTH"
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.015
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.96
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # UV0 = world meters (for seamless 4K PBR tiling), UV1 = [0..1] patch coordinates (for baked alpha masks!)
    uv_tile = nt.nodes.new("ShaderNodeUVMap")
    uv_tile.uv_map = "UVMap"
    uv_patch = nt.nodes.new("ShaderNodeUVMap")
    uv_patch.uv_map = "PatchUV"

    def img_patch_mask(path: Path) -> bpy.types.Node:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = _load_img(path, "Non-Color")
        tn.extension = "CLIP"
        nt.links.new(uv_patch.outputs["UV"], tn.inputs["Vector"])
        return tn

    m_track = img_patch_mask(field["track_png"])
    m_ejecta = img_patch_mask(field["ejecta_png"])
    m_biome = img_patch_mask(field["biome_png"])
    m_alpha = img_patch_mask(field["alpha_png"])

    def load_pbr_set(base_dir: Path, prefix: str, sc: float):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sc, sc, sc)
        nt.links.new(uv_tile.outputs["UV"], mp.inputs["Vector"])

        def img_n(fname, cs):
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = _load_img(base_dir / fname, cs)
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            return tn

        return (
            img_n(f"{prefix}_diff_4k.jpg", "sRGB"),
            img_n(f"{prefix}_rough_4k.jpg", "Non-Color"),
            img_n(f"{prefix}_nor_gl_4k.jpg", "Non-Color"),
            img_n(f"{prefix}_disp_2k.png", "Non-Color"),
        )

    d1, r1, n1, h1 = load_pbr_set(ASSETS / "pbr" / "moon_01", "moon_01", 0.16)
    d2, r2, n2, h2 = load_pbr_set(ASSETS / "pbr" / "moon_02", "moon_02", 0.068)

    # Combine baked biome mask + fine fractal noise for height-weighted layer alpha blending
    fn_blend = nt.nodes.new("ShaderNodeTexNoise")
    fn_blend.noise_type = "FBM"
    fn_blend.inputs["Scale"].default_value = 0.25
    fn_blend.inputs["Detail"].default_value = 8.0
    fn_blend.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], fn_blend.inputs["Vector"])

    blend_fac = nt.nodes.new("ShaderNodeMath")
    blend_fac.operation = "MULTIPLY_ADD"
    blend_fac.use_clamp = True
    blend_fac.inputs[1].default_value = 0.45
    nt.links.new(fn_blend.outputs["Fac"], blend_fac.inputs[0])
    nt.links.new(m_biome.outputs["Color"], blend_fac.inputs[2])

    def mix_rgba(fac_sock, a, b):
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        nt.links.new(fac_sock, m.inputs["Factor"])
        nt.links.new(a, m.inputs["A"])
        nt.links.new(b, m.inputs["B"])
        return m.outputs["Result"]

    # Base color blend: fine dust (moon_01) vs coarse ejecta/gravel (moon_02)
    base_col = mix_rgba(blend_fac.outputs["Value"], d1.outputs["Color"], d2.outputs["Color"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.15
    hsv.inputs["Value"].default_value = 0.43
    nt.links.new(base_col, hsv.inputs["Color"])

    # Ejecta Ray Alpha Mask: brighten fresh crater rims slightly (Apollo Highland rays)
    ej_col = nt.nodes.new("ShaderNodeMix")
    ej_col.data_type = "RGBA"
    ej_col.blend_type = "MIX"
    ej_col.inputs["B"].default_value = (0.31, 0.308, 0.305, 1.0)
    ej_mul = nt.nodes.new("ShaderNodeMath")
    ej_mul.operation = "MULTIPLY"
    ej_mul.inputs[1].default_value = 0.42
    nt.links.new(m_ejecta.outputs["Color"], ej_mul.inputs[0])
    nt.links.new(ej_mul.outputs["Value"], ej_col.inputs["Factor"])
    nt.links.new(hsv.outputs["Color"], ej_col.inputs["A"])

    # Rover Track Alpha Mask: compacted dark subsurface regolith inside wheel ruts!
    trk_col = nt.nodes.new("ShaderNodeMix")
    trk_col.data_type = "RGBA"
    trk_col.blend_type = "MULTIPLY"
    trk_col.inputs["B"].default_value = (0.48, 0.48, 0.49, 1.0)
    nt.links.new(m_track.outputs["Color"], trk_col.inputs["Factor"])
    nt.links.new(ej_col.outputs["Result"], trk_col.inputs["A"])

    # Ambient Occlusion Contact Mask: deep crevice darkening right under rocks & wheels!
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.72
    nt.links.new(trk_col.outputs["Result"], ao.inputs["Color"])
    ao_pow = nt.nodes.new("ShaderNodeGamma")
    ao_pow.inputs["Gamma"].default_value = 1.45
    nt.links.new(ao.outputs["AO"], ao_pow.inputs["Color"])
    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.70
    nt.links.new(trk_col.outputs["Result"], ao_mix.inputs["A"])
    nt.links.new(ao_pow.outputs["Color"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: ultra-matte lunar dust (~0.92-0.99), slightly smoother (0.83) in compacted wheel ruts
    r_mix = mix_rgba(blend_fac.outputs["Value"], r1.outputs["Color"], r2.outputs["Color"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["To Min"].default_value = 0.89
    mr_r.inputs["To Max"].default_value = 0.99
    nt.links.new(r_mix, mr_r.inputs["Value"])
    r_trk = nt.nodes.new("ShaderNodeMix")
    r_trk.data_type = "FLOAT"
    r_trk.inputs["B"].default_value = 0.82
    nt.links.new(m_track.outputs["Color"], r_trk.inputs["Factor"])
    nt.links.new(mr_r.outputs["Result"], r_trk.inputs["A"])
    nt.links.new(r_trk.outputs["Result"], bsdf.inputs["Roughness"])

    # Perimeter Alpha Mask: seamlessly dissolves outer patch boundary into LM7_Corridor_5m!
    nt.links.new(m_alpha.outputs["Color"], bsdf.inputs["Alpha"])

    # --- MULTI-SCALE FRACTAL MICRO-DISPLACEMENT (Cycles BOTH) ---
    disp_scan = mix_rgba(blend_fac.outputs["Value"], h1.outputs["Color"], h2.outputs["Color"])

    # Fractal HETERO_TERRAIN clods
    ht = nt.nodes.new("ShaderNodeTexNoise")
    ht.noise_type = "HETERO_TERRAIN"
    ht.inputs["Scale"].default_value = 0.65
    ht.inputs["Detail"].default_value = 12.0
    ht.inputs["Roughness"].default_value = 0.64
    ht.inputs["Lacunarity"].default_value = 2.15
    nt.links.new(tc.outputs["Object"], ht.inputs["Vector"])

    # Fractal MULTIFRACTAL crisp regolith ripples & sharp micro-edges
    mf = nt.nodes.new("ShaderNodeTexNoise")
    mf.noise_type = "MULTIFRACTAL"
    mf.inputs["Scale"].default_value = 3.2
    mf.inputs["Detail"].default_value = 14.0
    mf.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], mf.inputs["Vector"])

    # Domain-warped Voronoi micro-craters (2 shader octaves: ~1.5 m & ~0.4 m!)
    warp_n = nt.nodes.new("ShaderNodeTexNoise")
    warp_n.inputs["Scale"].default_value = 1.6
    warp_n.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], warp_n.inputs["Vector"])
    warp_add = nt.nodes.new("ShaderNodeMix")
    warp_add.data_type = "VECTOR"
    warp_add.inputs["Factor"].default_value = 0.08
    nt.links.new(tc.outputs["Object"], warp_add.inputs["A"])
    nt.links.new(warp_n.outputs["Color"], warp_add.inputs["B"])

    def micro_crater_layer(scale_v: float):
        v = nt.nodes.new("ShaderNodeTexVoronoi")
        v.feature = "F1"
        v.inputs["Scale"].default_value = scale_v
        v.inputs["Randomness"].default_value = 0.92
        nt.links.new(warp_add.outputs["Result"], v.inputs["Vector"])
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = 0.0
        cr.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1.0)
        mid = cr.color_ramp.elements.new(0.42)
        mid.color = (0.86, 0.86, 0.86, 1.0)
        cr.color_ramp.elements[2].position = 0.65
        cr.color_ramp.elements[2].color = (0.50, 0.50, 0.50, 1.0)
        nt.links.new(v.outputs["Distance"], cr.inputs["Fac"])
        return cr.outputs["Color"]

    mc1 = micro_crater_layer(0.75)
    mc2 = micro_crater_layer(2.85)

    # Keep vertex BOTH displacement smooth & Nyquist-safe (0.038 m from real 4K scans + low-freq HETERO_TERRAIN);
    # push sharp sub-12cm multifractal crags + Voronoi pits into the alias-free normal/bump chain!
    mix_h1 = nt.nodes.new("ShaderNodeMix")
    mix_h1.data_type = "FLOAT"
    mix_h1.inputs["Factor"].default_value = 0.25
    nt.links.new(disp_scan, mix_h1.inputs["A"])
    nt.links.new(ht.outputs["Fac"], mix_h1.inputs["B"])

    # Taper shader displacement to 0 at patch perimeter (using Patch Alpha mask!)
    disp_taper = nt.nodes.new("ShaderNodeMath")
    disp_taper.operation = "MULTIPLY"
    nt.links.new(mix_h1.outputs["Result"], disp_taper.inputs[0])
    nt.links.new(m_alpha.outputs["Color"], disp_taper.inputs[1])

    disp_node = nt.nodes.new("ShaderNodeDisplacement")
    disp_node.inputs["Scale"].default_value = 0.032
    disp_node.inputs["Midlevel"].default_value = 0.50
    nt.links.new(disp_taper.outputs["Value"], disp_node.inputs["Height"])
    nt.links.new(disp_node.outputs["Displacement"], out.inputs["Displacement"])

    # --- 4K SCANNED NORMAL + MICRO-CRATER + HIGH-FREQ FRACTAL GRIT BUMP ---
    # Balanced strengths prevent grazing 3.78 deg sun from clipping normal slopes to solid black speckles!
    mix_n = mix_rgba(blend_fac.outputs["Value"], n1.outputs["Color"], n2.outputs["Color"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nmap.inputs["Strength"].default_value = 0.78
    nt.links.new(mix_n, nmap.inputs["Color"])

    # Mid-scale Voronoi micro-craters + Multifractal crags as alias-free bump!
    mix_mc = nt.nodes.new("ShaderNodeMix")
    mix_mc.data_type = "FLOAT"
    mix_mc.inputs["Factor"].default_value = 0.45
    nt.links.new(mc1, mix_mc.inputs["A"])
    nt.links.new(mc2, mix_mc.inputs["B"])

    mix_micro = nt.nodes.new("ShaderNodeMix")
    mix_micro.data_type = "FLOAT"
    mix_micro.inputs["Factor"].default_value = 0.42
    nt.links.new(mix_mc.outputs["Result"], mix_micro.inputs["A"])
    nt.links.new(mf.outputs["Fac"], mix_micro.inputs["B"])

    mc_bump = nt.nodes.new("ShaderNodeBump")
    mc_bump.inputs["Strength"].default_value = 0.28
    mc_bump.inputs["Distance"].default_value = 0.032
    nt.links.new(mix_micro.outputs["Result"], mc_bump.inputs["Height"])
    nt.links.new(nmap.outputs["Normal"], mc_bump.inputs["Normal"])

    # Sub-centimeter fractal regolith grit (detail=15) for razor-sharp close-up wheel shot!
    grit_n = nt.nodes.new("ShaderNodeTexNoise")
    grit_n.noise_type = "MULTIFRACTAL"
    grit_n.inputs["Scale"].default_value = 42.0
    grit_n.inputs["Detail"].default_value = 15.0
    grit_n.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], grit_n.inputs["Vector"])

    grit_bump = nt.nodes.new("ShaderNodeBump")
    grit_bump.inputs["Strength"].default_value = 0.26
    grit_bump.inputs["Distance"].default_value = 0.008
    nt.links.new(grit_n.outputs["Fac"], grit_bump.inputs["Height"])
    nt.links.new(mc_bump.outputs["Normal"], grit_bump.inputs["Normal"])
    nt.links.new(grit_bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_heightfield(name, elev, bounds_m, res, col, cutout_box_m=None, z_offset=0.0):
    left, bottom, right, top = bounds_m
    h_src, w_src = elev.shape
    rows = np.linspace(0, h_src - 1, res).round().astype(np.int32)
    cols = np.linspace(0, w_src - 1, res).round().astype(np.int32)
    z = np.nan_to_num(elev[np.ix_(rows, cols)].astype(np.float32), nan=float(np.nanmedian(elev))) + float(z_offset)
    xs = np.linspace(left, right, res, dtype=np.float32) - np.float32(WORLD_ORIGIN_X)
    ys = np.linspace(top, bottom, res, dtype=np.float32) - np.float32(WORLD_ORIGIN_Y)
    gx, gy = np.meshgrid(xs, ys)
    verts = np.column_stack((gx.ravel(), gy.ravel(), z.ravel())).astype(np.float32)

    rr, cc = np.arange(res - 1, dtype=np.int32), np.arange(res - 1, dtype=np.int32)
    ri, ci = np.meshgrid(rr, cc, indexing="ij")
    v00, v10 = ri * res + ci, ri * res + ci + res
    v01, v11 = v00 + 1, v10 + 1
    if cutout_box_m is not None:
        cl, cb, cr, ct = cutout_box_m
        pad = 1.5 * abs(float(xs[1] - xs[0]))
        cxw = (gx[:-1, :-1] + gx[1:, 1:]) * 0.5 + WORLD_ORIGIN_X
        cyw = (gy[:-1, :-1] + gy[1:, 1:]) * 0.5 + WORLD_ORIGIN_Y
        keep = ~((cxw > cl + pad) & (cxw < cr - pad) & (cyw > cb + pad) & (cyw < ct - pad))
        v00, v10, v01, v11 = v00[keep], v10[keep], v01[keep], v11[keep]
    else:
        v00, v10, v01, v11 = v00.ravel(), v10.ravel(), v01.ravel(), v11.ravel()

    tris = np.vstack((np.column_stack((v00, v10, v01)), np.column_stack((v10, v11, v01)))).astype(np.int32)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.ravel())
    mesh.loops.add(len(tris) * 3)
    mesh.loops.foreach_set("vertex_index", tris.ravel())
    mesh.polygons.add(len(tris))
    mesh.polygons.foreach_set("loop_start", np.arange(len(tris), dtype=np.int32) * 3)
    mesh.polygons.foreach_set("loop_total", np.full(len(tris), 3, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(tris), dtype=bool))
    mesh.update(calc_edges=True)

    uv = mesh.uv_layers.new(name="UVMap")
    uv_xy = np.column_stack((verts[:, 0], verts[:, 1])).astype(np.float32)
    uv.data.foreach_set("uv", uv_xy[tris.ravel()].ravel())

    obj = bpy.data.objects.new(name, mesh)
    obj.cycles.shadow_terminator_offset = 0.08
    link_only(obj, col)
    return obj


def build_hero_patch_mesh(field: dict, col: bpy.types.Collection) -> bpy.types.Object:
    gx_w, gy_w, gz = field["gx_w"], field["gy_w"], field["gz"]
    res = gz.shape[0]
    verts = np.column_stack(((gx_w - WORLD_ORIGIN_X).ravel(), (gy_w - WORLD_ORIGIN_Y).ravel(), gz.ravel())).astype(np.float32)
    rr, cc = np.arange(res - 1, dtype=np.int32), np.arange(res - 1, dtype=np.int32)
    ri, ci = np.meshgrid(rr, cc, indexing="ij")
    v00, v10 = ri * res + ci, ri * res + ci + res
    v01, v11 = v00 + 1, v10 + 1
    tris = np.vstack((np.column_stack((v00.ravel(), v10.ravel(), v01.ravel())), np.column_stack((v10.ravel(), v11.ravel(), v01.ravel())))).astype(np.int32)

    pm = bpy.data.meshes.new("Hero_Fractal_Patch_Mesh")
    pm.vertices.add(len(verts))
    pm.vertices.foreach_set("co", verts.ravel())
    pm.loops.add(len(tris) * 3)
    pm.loops.foreach_set("vertex_index", tris.ravel())
    pm.polygons.add(len(tris))
    pm.polygons.foreach_set("loop_start", np.arange(len(tris), dtype=np.int32) * 3)
    pm.polygons.foreach_set("loop_total", np.full(len(tris), 3, dtype=np.int32))
    pm.polygons.foreach_set("use_smooth", np.ones(len(tris), dtype=bool))
    pm.update(calc_edges=True)

    t_flat = tris.ravel()
    # UV0 = world meters (seamless tiling across all scales)
    uv0 = pm.uv_layers.new(name="UVMap")
    uv0_xy = np.column_stack((verts[:, 0], verts[:, 1])).astype(np.float32)
    uv0.data.foreach_set("uv", uv0_xy[t_flat].ravel())

    # UV1 = [0..1] normalized patch UV (for baked alpha masks: tracks, ejecta, biome, perimeter feather!)
    u_lin = np.linspace(0.0, 1.0, res, dtype=np.float32)
    v_lin = np.linspace(1.0, 0.0, res, dtype=np.float32)
    ug, vg = np.meshgrid(u_lin, v_lin)
    uv1 = pm.uv_layers.new(name="PatchUV")
    uv1_xy = np.column_stack((ug.ravel(), vg.ravel())).astype(np.float32)
    uv1.data.foreach_set("uv", uv1_xy[t_flat].ravel())

    obj = bpy.data.objects.new("Hero_Scanned_Patch_110m", pm)
    obj.cycles.shadow_terminator_offset = 0.14
    if hasattr(obj.cycles, "shadow_terminator_geometry_offset"):
        obj.cycles.shadow_terminator_geometry_offset = 0.25
    link_only(obj, col)
    return obj


def import_scanned_moon_rocks() -> list[bpy.types.Mesh]:
    """Import real Poly Haven CC0 photogrammetry Moon rocks + add lunar dust-coat alpha mask shader."""
    meshes: list[bpy.types.Mesh] = []
    for rid in ("moon_rock_01", "moon_rock_02", "moon_rock_03", "moon_rock_04", "moon_rock_05"):
        gltf_files = list((ASSETS / "pbr" / rid).glob("*.gltf"))
        if not gltf_files:
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(gltf_files[0]))
        for o in [ob for ob in bpy.data.objects if ob not in before]:
            if o.type == "MESH":
                # Recenter mesh bottom to local Z=0 so every scattered rock seats cleanly onto displaced Z!
                mesh = o.data
                n_v = len(mesh.vertices)
                co = np.empty(n_v * 3, dtype=np.float32)
                mesh.vertices.foreach_get("co", co)
                co = co.reshape((-1, 3))
                z_min = float(co[:, 2].min())
                co[:, 2] -= z_min
                mesh.vertices.foreach_set("co", co.ravel())
                mesh.update()

                for m in mesh.materials:
                    if m and m.use_nodes:
                        nt = m.node_tree
                        for n in list(nt.nodes):
                            if n.type == "BSDF_PRINCIPLED":
                                n.inputs["Specular IOR Level"].default_value = 0.02
                                if "Diffuse Roughness" in n.inputs:
                                    n.inputs["Diffuse Roughness"].default_value = 0.94

                                # Dust-coat & buried-base ALPHA MASK on every photogrammetry rock!
                                geom = nt.nodes.new("ShaderNodeNewGeometry")
                                sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
                                nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

                                tc_r = nt.nodes.new("ShaderNodeTexCoord")
                                sep_o = nt.nodes.new("ShaderNodeSeparateXYZ")
                                nt.links.new(tc_r.outputs["Object"], sep_o.inputs["Vector"])

                                fn_d = nt.nodes.new("ShaderNodeTexNoise")
                                fn_d.noise_type = "FBM"
                                fn_d.inputs["Scale"].default_value = 7.5
                                fn_d.inputs["Detail"].default_value = 8.0
                                nt.links.new(tc_r.outputs["Object"], fn_d.inputs["Vector"])

                                # Top-facing dust mask + base collar dust mask
                                top_mr = nt.nodes.new("ShaderNodeMapRange")
                                top_mr.inputs["From Min"].default_value = 0.35
                                top_mr.inputs["From Max"].default_value = 0.92
                                nt.links.new(sep_n.outputs["Z"], top_mr.inputs["Value"])

                                dust_mask = nt.nodes.new("ShaderNodeMath")
                                dust_mask.operation = "MULTIPLY"
                                dust_mask.use_clamp = True
                                nt.links.new(top_mr.outputs["Result"], dust_mask.inputs[0])
                                nt.links.new(fn_d.outputs["Fac"], dust_mask.inputs[1])

                                bc = n.inputs["Base Color"]
                                if bc.is_linked:
                                    src = bc.links[0].from_socket
                                    hsv = nt.nodes.new("ShaderNodeHueSaturation")
                                    hsv.inputs["Saturation"].default_value = 0.14
                                    hsv.inputs["Value"].default_value = 0.44
                                    nt.links.new(src, hsv.inputs["Color"])
                                    mix_dust = nt.nodes.new("ShaderNodeMix")
                                    mix_dust.data_type = "RGBA"
                                    mix_dust.inputs["B"].default_value = (0.14, 0.138, 0.136, 1.0)
                                    nt.links.new(dust_mask.outputs["Value"], mix_dust.inputs["Factor"])
                                    nt.links.new(hsv.outputs["Color"], mix_dust.inputs["A"])
                                    nt.links.new(mix_dust.outputs["Result"], bc)
                                else:
                                    bc.default_value = (0.14, 0.14, 0.14, 1.0)
                meshes.append(mesh)
            bpy.data.objects.remove(o, do_unlink=True)
    print(f"[ROCKS] Loaded {len(meshes)} photogrammetry Moon rock meshes with dust-coat alpha masks!")
    return meshes


def scatter_fractal_rocks(rock_meshes: list[bpy.types.Mesh], field: dict, pad_w: tuple[float, float], col_debris: bpy.types.Collection, count: int = 12000) -> None:
    if not rock_meshes:
        return
    rng = np.random.default_rng(77123)
    px0, py0 = pad_w
    gz = field["gz"]
    b = field["bounds_m"]
    rdens = field["rock_density"]
    res = rdens.shape[0]
    L, B, R, T = b

    # Build normalized CDF over the fractal rock-density field (crater rims + ejecta rays!)
    xs_w = field["xs_w"]
    ys_w = field["ys_w"]
    gx_w, gy_w = field["gx_w"], field["gy_w"]
    r_from_center = np.hypot(gx_w - px0, gy_w - py0)
    # Bias closer to camera & rover while keeping wide crater scatter
    spatial_weight = rdens * (1.0 / (1.0 + (r_from_center / 16.0) ** 1.35))
    spatial_weight[r_from_center < 2.25] = 0.0
    spatial_weight[r_from_center > 45.0] = 0.0
    probs = spatial_weight.ravel()
    probs /= probs.sum()

    flat_idxs = rng.choice(res * res, size=count, replace=True, p=probs)
    cell_dx = (R - L) / (res - 1)
    cell_dy = (T - B) / (res - 1)

    placed = 0
    for idx in flat_idxs:
        ri = int(idx // res)
        ci = int(idx % res)
        wx = float(xs_w[ci] + rng.uniform(-0.5, 0.5) * cell_dx)
        wy = float(ys_w[ri] + rng.uniform(-0.5, 0.5) * cell_dy)
        dist = math.hypot(wx - px0, wy - py0)
        if dist < 2.2:
            continue

        # Power-law RSFD from 2.5 cm grit flakes up to 1.6 m breccia boulders
        u = float(rng.random())
        if u < 0.62:
            sc = float(rng.uniform(0.025, 0.095))   # gritty regolith flakes/pebbles
        elif u < 0.87:
            sc = float(rng.uniform(0.095, 0.24))    # angular clods
        elif u < 0.965:
            sc = float(rng.uniform(0.24, 0.55))     # cobbles
        else:
            sc = float(rng.uniform(0.55, 1.45))     # hero breccia boulders
            if dist < 7.5:
                sc = min(sc, 0.36)

        wz = bilinear_sample(gz, b, wx, wy)
        # Estimate local surface normal so flat/angular rocks tilt naturally with slopes
        dz_dx = (bilinear_sample(gz, b, wx + 0.35, wy) - bilinear_sample(gz, b, wx - 0.35, wy)) / 0.70
        dz_dy = (bilinear_sample(gz, b, wx, wy + 0.35) - bilinear_sample(gz, b, wx, wy - 0.35)) / 0.70
        n_vec = Vector((-dz_dx, -dz_dy, 1.0)).normalized()
        tilt_q = Vector((0.0, 0.0, 1.0)).rotation_difference(n_vec)

        m = rock_meshes[placed % len(rock_meshes)]
        obj = bpy.data.objects.new(f"FracRock_{placed:05d}", m)
        # Sink slightly (20-35% of scale) so every rock looks genuinely embedded in lunar dust!
        embed = sc * float(rng.uniform(0.18, 0.34))
        obj.location = (wx - WORLD_ORIGIN_X, wy - WORLD_ORIGIN_Y, wz - embed)
        yaw = Euler((float(rng.uniform(-0.18, 0.18)), float(rng.uniform(-0.18, 0.18)), float(rng.uniform(0, 6.283))), "XYZ").to_quaternion()
        obj.rotation_euler = (tilt_q @ yaw).to_euler()
        obj.scale = (sc, sc * float(rng.uniform(0.82, 1.18)), sc * float(rng.uniform(0.62, 1.02)))
        col_debris.objects.link(obj)
        placed += 1
    print(f"[ROCKS] Scattered {placed:,} fractal-clustered photogrammetry Moon rocks!")


def import_and_seat_nasa_rover(
    glb_path: Path,
    name: str,
    pad_w: tuple[float, float],
    heading_rad: float,
    field: dict,
    target_length_m: float,
    sink_m: float,
    col: bpy.types.Collection,
) -> tuple[bpy.types.Object | None, Vector]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    new_objs = [o for o in bpy.data.objects if o not in before]

    # Strip stray placeholder `Icosphere` bundled in NASA's Perseverance GLB!
    kept_objs = []
    for o in new_objs:
        nm = o.name.lower()
        has_no_mat = (o.type == "MESH" and (len(o.data.materials) == 0 or all(m is None for m in o.data.materials)))
        if o.type == "MESH" and ("icosphere" in nm or (has_no_mat and "sphere" in nm)):
            print(f"[NASA GLB] Removed stray placeholder mesh: {o.name} (verts={len(o.data.vertices)})")
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        kept_objs.append(o)

    root = bpy.data.objects.new(name, None)
    col.objects.link(root)
    for o in kept_objs:
        if o.parent is None:
            o.parent = root
        link_only(o, col)
    bpy.context.view_layer.update()

    # Measure native bounds cleanly
    mins = Vector((1e18, 1e18, 1e18))
    maxs = Vector((-1e18, -1e18, -1e18))
    for o in kept_objs:
        if o.type == "MESH":
            for corner in o.bound_box:
                wc = o.matrix_world @ Vector(corner)
                mins.x, mins.y, mins.z = min(mins.x, wc.x), min(mins.y, wc.y), min(mins.z, wc.z)
                maxs.x, maxs.y, maxs.z = max(maxs.x, wc.x), max(maxs.y, wc.y), max(maxs.z, wc.z)
    span_horiz = max(maxs.x - mins.x, maxs.y - mins.y, 1e-3)
    scale_f = target_length_m / span_horiz
    z_min_scaled = mins.z * scale_f

    # Compute exact local plane normal & average contact Z from the 4 outer wheel corners!
    gz, b = field["gz"], field["bounds_m"]
    px0, py0 = pad_w
    fx, fy = math.cos(heading_rad), math.sin(heading_rad)
    rx, ry = fy, -fx
    corners_w = []
    for ds, dt in ((1.10, -1.11), (1.10, 1.11), (-1.10, -1.11), (-1.10, 1.11)):
        wx = px0 + ds * fx + dt * rx
        wy = py0 + ds * fy + dt * ry
        wz = bilinear_sample(gz, b, wx, wy)
        corners_w.append(Vector((wx, wy, wz)))

    avg_z = sum(c.z for c in corners_w) / 4.0
    # Best-fit plane normal via cross product of opposite wheel diagonals
    d1 = corners_w[0] - corners_w[3]
    d2 = corners_w[1] - corners_w[2]
    n_plane = d2.cross(d1).normalized()
    if n_plane.z < 0:
        n_plane = -n_plane

    tilt_q = Vector((0.0, 0.0, 1.0)).rotation_difference(n_plane)
    # In Perseverance GLB, front = local -Y and rear RTG = local +Y -> add +pi/2 so -Y maps to +heading_rad!
    yaw_q = Euler((0.0, 0.0, heading_rad + math.pi * 0.5), "XYZ").to_quaternion()

    root.scale = (scale_f, scale_f, scale_f)
    root.rotation_euler = (tilt_q @ yaw_q).to_euler()
    root.location = (px0 - WORLD_ORIGIN_X, py0 - WORLD_ORIGIN_Y, avg_z - z_min_scaled - sink_m)
    print(f"[ROVER] Seated on local plane normal=({n_plane.x:.3f}, {n_plane.y:.3f}, {n_plane.z:.3f}) | avg_z={avg_z:.2f} m | sink={sink_m:.3f} m")
    return root, Vector((px0 - WORLD_ORIGIN_X, py0 - WORLD_ORIGIN_Y, avg_z))


def setup_sky_and_lights(scene, epoch_state, col_lights, col_sky):
    world = bpy.data.worlds.new("Lunar_Vacuum_Real")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun = epoch_state["sun"]
    earth = epoch_state["earth"]
    sun_dir = Vector(sun["sps_dir_vec"]).normalized()
    sd = bpy.data.lights.new("Sun_DE421", type="SUN")
    sd.energy = 14.0
    sd.color = (1.0, 0.994, 0.985)
    sd.angle = math.radians(float(sun["angular_diameter_deg"]))
    so = bpy.data.objects.new("Sun_DE421", sd)
    so.location = (0, 0, 12000)
    so.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()
    col_lights.objects.link(so)

    earth_dir = Vector(earth["sps_dir_vec"]).normalized()
    ed = bpy.data.lights.new("Earthshine_DE421", type="SUN")
    ed.energy = max(0.015, float(earth["illuminated_fraction"]) * 0.06)
    ed.color = (0.50, 0.70, 1.0)
    ed.angle = math.radians(max(1.5, float(earth["angular_diameter_deg"])))
    eo = bpy.data.objects.new("Earthshine_DE421", ed)
    eo.location = (0, 0, 12000)
    eo.rotation_euler = earth_dir.to_track_quat("Z", "Y").to_euler()
    col_lights.objects.link(eo)

    # Exact 2.05 deg Earth globe
    d_e = 110_000.0
    r_e = d_e * math.tan(math.radians(float(earth["angular_diameter_deg"]) * 0.5))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=r_e)
    eb = bpy.context.active_object
    eb.name = "Sky_Earth_DE421"
    eb.location = earth_dir * d_e
    eb.visible_shadow = False
    for p in eb.data.polygons:
        p.use_smooth = True
    em = bpy.data.materials.new("Sky_Earth_Marble")
    em.use_nodes = True
    ent = em.node_tree
    ent.nodes.clear()
    eout = ent.nodes.new("ShaderNodeOutputMaterial")
    ebsdf = ent.nodes.new("ShaderNodeBsdfPrincipled")
    ebsdf.inputs["Roughness"].default_value = 0.72
    etc = ent.nodes.new("ShaderNodeTexCoord")
    en = ent.nodes.new("ShaderNodeTexNoise")
    en.inputs["Scale"].default_value = 4.2
    en.inputs["Detail"].default_value = 8.0
    er = ent.nodes.new("ShaderNodeValToRGB")
    er.color_ramp.elements[0].position = 0.36
    er.color_ramp.elements[0].color = (0.04, 0.18, 0.58, 1.0)
    mid = er.color_ramp.elements.new(0.56)
    mid.color = (0.14, 0.36, 0.20, 1.0)
    er.color_ramp.elements[2].position = 0.66
    er.color_ramp.elements[2].color = (0.88, 0.91, 0.96, 1.0)
    ent.links.new(etc.outputs["Object"], en.inputs["Vector"])
    ent.links.new(en.outputs["Fac"], er.inputs["Fac"])
    ent.links.new(er.outputs["Color"], ebsdf.inputs["Base Color"])
    ent.links.new(ebsdf.outputs["BSDF"], eout.inputs["Surface"])
    eb.data.materials.append(em)
    link_only(eb, col_sky)


def make_cam(name, loc, tgt, lens, col, clip_end=250000.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.12
    cd.clip_end = clip_end
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(co)
    return co


def main() -> int:
    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles(scene, args.samples, args.res_x, args.res_y)

    col_terrain = get_col("01_Terrain_Displaced")
    col_rocks = get_col("02_Fractal_Rocks")
    col_hardware = get_col("03_NASA_CAD_Hardware")
    col_lights = get_col("04_Astronomical_Lights")
    col_sky = get_col("05_Celestial_Sky")
    col_cams = get_col("06_Cameras")

    ephem = json.loads((PACK / "ephemeris" / "ephemeris_state.json").read_text(encoding="utf-8"))
    ep_key = {"now": "current_utc", "best_month": "best_this_lunar_month", "annual_peak": "annual_peak_solar_elevation"}[args.epoch]
    epoch_state = ephem[ep_key]
    setup_sky_and_lights(scene, epoch_state, col_lights, col_sky)

    b_outer = load_bounds(PACK / "grids" / "outer_70km_20m" / "meta.json")
    b_crater = load_bounds(PACK / "grids" / "crater_60km_10m" / "meta.json")
    b_lm7 = load_bounds(PACK / "grids" / "corridor_lm7_5m" / "meta.json")
    elev_outer = np.load(PACK / "grids" / "outer_70km_20m" / "elev_20m.npy")
    elev_crater = np.load(PACK / "grids" / "crater_60km_10m" / "elev_10m.npy")
    elev_lm7 = np.load(PACK / "grids" / "corridor_lm7_5m" / "elev_5m.npy")

    pk = ephem["lm7_peak_sps_xy_m"]
    pad_w = (pk["x"], pk["y"])
    patch_half = 55.0

    # Inner cutout SMALLER (44 m) than patch_half (55 m) so Hero overlaps LM7_Corridor_5m across 44..55 m alpha feather!
    inner_cut = 43.0
    patch_cutout = (pad_w[0] - inner_cut, pad_w[1] - inner_cut, pad_w[0] + inner_cut, pad_w[1] + inner_cut)

    sun_dir = Vector(epoch_state["sun"]["sps_dir_vec"]).normalized()
    sun_az = math.atan2(sun_dir.y, sun_dir.x)
    rov_heading = sun_az + math.radians(52.0)

    # Synthesize hybrid displaced fractal terrain + alpha masks!
    field = synthesize_hero_patch_field(elev_lm7, b_lm7, pad_w, patch_half, args.patch_res, rov_heading)

    mat_macro = make_macro_moon_material("Scanned_Moon_Macro_Matte")
    mat_hero = make_hero_fractal_alpha_material("Scanned_Moon_Hero_Fractal_Alpha", field)

    for ob in (
        build_heightfield("Outer_70km_20m", elev_outer, b_outer, 280, col_terrain, cutout_box_m=b_crater, z_offset=-1.2),
        build_heightfield("Crater_60km_10m", elev_crater, b_crater, 520, col_terrain, cutout_box_m=b_lm7, z_offset=-0.4),
        build_heightfield("LM7_Corridor_5m", elev_lm7, b_lm7, 720, col_terrain, cutout_box_m=patch_cutout, z_offset=-0.02),
    ):
        ob.data.materials.append(mat_macro)

    hero_patch = build_hero_patch_mesh(field, col_terrain)
    hero_patch.data.materials.append(mat_hero)

    rock_meshes = import_scanned_moon_rocks()
    scatter_fractal_rocks(rock_meshes, field, pad_w, col_rocks, count=args.rock_count)

    _, rov_loc = import_and_seat_nasa_rover(
        ASSETS / "rover" / "Perseverance_NASA_Official.glb",
        "NASA_Perseverance_StandIn_1to1",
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

    # 1. Hero 3/4 profile showing grounded wheels, carved tracks trailing behind, craters & rocks
    cam_hero = make_cam(
        "01_fractal_hero_3quarter",
        loc=(rov_loc.x + 2.9 * sx + 5.1 * tx, rov_loc.y + 2.9 * sy + 5.1 * ty, rov_loc.z + 1.48),
        tgt=(rov_loc.x - 0.8 * fx, rov_loc.y - 0.8 * fy, rov_loc.z + 0.82),
        lens=38.0,
        col=col_cams,
    )
    # 2. Craterward ridge vista overlooking Faustini's pitch-black PSR with sunlit far wall!
    vista_az = math.radians(22.0)
    vx, vy = math.cos(vista_az), math.sin(vista_az)
    vtx, vty = -vy, vx
    cam_wide = make_cam(
        "02_fractal_ridge_vista",
        loc=(rov_loc.x - 9.0 * vx - 4.5 * vtx, rov_loc.y - 9.0 * vy - 4.5 * vty, rov_loc.z + 2.9),
        tgt=(rov_loc.x + 28.0 * vx, rov_loc.y + 28.0 * vy, rov_loc.z - 1.1),
        lens=26.0,
        col=col_cams,
    )
    # 3. Clean exterior sunlit view looking across the carved chevron tracks onto the rear wheels & RTG!
    # Check dot(right, sun) > 0 so camera is guaranteed on the sunlit side, ~6.8 m clear of the chassis!
    r_dot_s = rx * sx + ry * sy
    side_sign = 1.0 if r_dot_s >= 0.0 else -1.0
    cam_tracks = make_cam(
        "03_fractal_wheel_tracks",
        loc=(rov_loc.x - 5.2 * fx + side_sign * 4.4 * rx, rov_loc.y - 5.2 * fy + side_sign * 4.4 * ry, rov_loc.z + 1.85),
        tgt=(rov_loc.x - 1.4 * fx, rov_loc.y - 1.4 * fy, rov_loc.z + 0.35),
        lens=36.0,
        col=col_cams,
    )
    # 4. Sunlit grazing-angle showcase into hero crater bowl + ejecta rim alpha blend + dust-skirted rocks!
    cr_x = rov_loc.x + 8.2 * fx - 5.4 * rx
    cr_y = rov_loc.y + 8.2 * fy - 5.4 * ry
    cr_z = bilinear_sample(field["gz"], field["bounds_m"], cr_x + WORLD_ORIGIN_X, cr_y + WORLD_ORIGIN_Y)
    cam_rake = make_cam(
        "04_fractal_crater_rake",
        loc=(cr_x + 6.8 * sx + 4.4 * tx, cr_y + 6.8 * sy + 4.4 * ty, cr_z + 2.25),
        tgt=(cr_x - 1.2 * sx, cr_y - 1.2 * sy, cr_z - 0.15),
        lens=30.0,
        col=col_cams,
    )

    scene.camera = cam_hero
    renders = ROOT / "renders"
    stills = renders / "stills"
    stills.mkdir(parents=True, exist_ok=True)
    blend_out = renders / f"faustini_fractal_displaced_{args.epoch}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[SAVE] {blend_out}")

    if not args.skip_render:
        shots = (
            (cam_hero, f"fractal_{args.epoch}_01_rover_hero.png"),
            (cam_wide, f"fractal_{args.epoch}_02_ridge_vista.png"),
            (cam_tracks, f"fractal_{args.epoch}_03_wheel_tracks.png"),
            (cam_rake, f"fractal_{args.epoch}_04_crater_rake.png"),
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
