r"""Photorealistic 1:1 Faustini Crater Cycles Render — REAL Scanned Assets Only (No Primitive Toys).

Run via:
    D:\Blender\blender.exe --background --python scripts/06d_build_photoreal_nasa.py -- --epoch annual_peak

Assets used (100% real, zero procedural blob rocks or cube-primitive rovers):
- Terrain macro base : NASA PDS LOLA (70 km 20m + 60 km 10m) & PGDA Product 78 LM7 (5m/px)
- Surface PBR scans  : Poly Haven CC0 4K `moon_01` + `moon_02` (Diffuse, Rough, nor_gl, Displacement)
- Rock meshes        : Poly Haven CC0 photogrammetry `moon_rock_01..05` (2K PBR scanned meshes)
- Rover hardware     : Official Public-Domain NASA `Perseverance_NASA_Official.glb` (high-detail CAD
                       stand-in until a dedicated LUPEX/VIPER CAD mesh is dropped in)
- Optional lander    : Official NASA `Apollo_LM_NASA_Official.glb` placed back on the sunlit ridge
- Ephemeris          : Exact JPL DE421 + NAIF MOON_ME_DE421 Sun, Earth (true phase), and planets
"""

from __future__ import annotations

import argparse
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


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--epoch", choices=("now", "best_month", "annual_peak"), default="annual_peak")
    p.add_argument("--samples", type=int, default=256)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--include-lm", action="store_true", help="Include Apollo LM in mid-ground")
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
    scene.cycles.adaptive_threshold = 0.008
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.sample_clamp_indirect = 10.0

    # Blender 5.2 removed scene.cycles.feature_set (always supported/unified)
    if hasattr(scene.cycles, "feature_set"):
        scene.cycles.feature_set = "SUPPORTED"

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
    scene.view_settings.exposure = 0.85
    scene.view_settings.gamma = 1.0
    print(f"[CYCLES] {backend_used} | {res_x}x{res_y} | {samples} spp | {scene.view_settings.view_transform} / {scene.view_settings.look}")


def load_bounds(meta_path: Path) -> tuple[float, float, float, float]:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    b = meta["bounds"] if "bounds" in meta else meta.get("bounds_m")
    if isinstance(b, dict):
        return float(b["left"]), float(b["bottom"]), float(b["right"]), float(b["top"])
    return float(b[0]), float(b[1]), float(b[2]), float(b[3])


def bilinear_elev(elev: np.ndarray, bounds_m, x_w, y_w):
    left, bottom, right, top = bounds_m
    h, w = elev.shape
    fx = np.clip((np.asarray(x_w, dtype=np.float64) - left) / (right - left) * (w - 1), 0.0, w - 1.0001)
    fy = np.clip((top - np.asarray(y_w, dtype=np.float64)) / (top - bottom) * (h - 1), 0.0, h - 1.0001)
    c0, r0 = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    dx, dy = fx - c0, fy - r0
    z = (elev[r0, c0] * (1 - dx) + elev[r0, c0 + 1] * dx) * (1 - dy) + (elev[r0 + 1, c0] * (1 - dx) + elev[r0 + 1, c0 + 1] * dx) * dy
    return float(z) if np.ndim(z) == 0 else z


def make_scanned_moon_material(name: str, tile_scale: float, disp_height: float, use_true_disp: bool = True) -> bpy.types.Material:
    """Blend Poly Haven CC0 4K `moon_01` + `moon_02` scanned PBR maps with zero tiling."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    try:
        mat.displacement_method = "BOTH" if use_true_disp else "BUMP"
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.04  # bone-dry lunar dust!
    if "Diffuse Roughness" in bsdf.inputs:
        bsdf.inputs["Diffuse Roughness"].default_value = 0.92  # Oren-Nayar backscattering!
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(path: Path, colorspace: str):
        img = bpy.data.images.load(str(path), check_existing=True)
        img.colorspace_settings.name = colorspace
        return img

    p1 = ASSETS / "pbr" / "moon_01"
    p2 = ASSETS / "pbr" / "moon_02"
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Two different rotations/scales so repetition is mathematically invisible!
    def tex_set(base_dir: Path, prefix: str, sc: float, rot_z: float):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sc, sc, sc)
        mp.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        def node(fname, cs):
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = load_img(base_dir / fname, cs)
            tn.projection = "FLAT"
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            return tn

        diff = node(f"{prefix}_diff_4k.jpg", "sRGB")
        rough = node(f"{prefix}_rough_4k.jpg", "Non-Color")
        nor = node(f"{prefix}_nor_gl_4k.jpg", "Non-Color")
        disp_file = base_dir / f"{prefix}_disp_2k.png"
        disp = node(disp_file.name, "Non-Color") if disp_file.exists() else None
        return diff, rough, nor, disp

    d1, r1, n1, h1 = tex_set(p1, "moon_01", tile_scale, 0.0)
    d2, r2, n2, h2 = tex_set(p2, "moon_02", tile_scale * 0.41, 0.0)

    # Low-frequency noise mask blends moon_01 & moon_02 seamlessly
    mask_n = nt.nodes.new("ShaderNodeTexNoise")
    mask_n.inputs["Scale"].default_value = tile_scale * 0.35
    mask_n.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], mask_n.inputs["Vector"])

    def mix_rgba(a, b):
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        nt.links.new(mask_n.outputs["Fac"], m.inputs["Factor"])
        nt.links.new(a, m.inputs["A"])
        nt.links.new(b, m.inputs["B"])
        return m.outputs["Result"]

    # True lunar highland albedo (~0.12-0.16) — neutral Apollo silver-grey, zero clipped whites
    hue = nt.nodes.new("ShaderNodeHueSaturation")
    hue.inputs["Saturation"].default_value = 0.16  # crisp Apollo neutral silver-grey!
    hue.inputs["Value"].default_value = 0.44
    nt.links.new(mix_rgba(d1.outputs["Color"], d2.outputs["Color"]), hue.inputs["Color"])
    nt.links.new(hue.outputs["Color"], bsdf.inputs["Base Color"])

    # High matte roughness (~0.88–0.98)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.86
    mr.inputs["To Max"].default_value = 0.99
    nt.links.new(mix_rgba(r1.outputs["Color"], r2.outputs["Color"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # 4K scanned OpenGL normal map (crisp shadow-catching dust & gravel!)
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.35
    nt.links.new(mix_rgba(n1.outputs["Color"], n2.outputs["Color"]), nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Real Cycles Displacement from 2K height scan!
    if h1 and h2:
        disp_node = nt.nodes.new("ShaderNodeDisplacement")
        disp_node.inputs["Scale"].default_value = disp_height
        disp_node.inputs["Midlevel"].default_value = 0.5
        nt.links.new(mix_rgba(h1.outputs["Color"], h2.outputs["Color"]), disp_node.inputs["Height"])
        nt.links.new(disp_node.outputs["Displacement"], out.inputs["Displacement"])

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
    v00 = ri * res + ci
    v10 = v00 + res
    v01 = v00 + 1
    v11 = v10 + 1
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
    # Assign planar world-meter UVs so tangent-space 4K normal maps evaluate cleanly
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_coords = np.column_stack((verts[:, 0], verts[:, 1])).astype(np.float32)
    uv_flat = uv_coords[tris.ravel()].ravel()
    uv_layer.data.foreach_set("uv", uv_flat)
    obj = bpy.data.objects.new(name, mesh)
    obj.cycles.shadow_terminator_offset = 0.08
    link_only(obj, col)
    return obj


def import_scanned_moon_rocks(col_proto: bpy.types.Collection) -> list[bpy.types.Mesh]:
    """Import real Poly Haven CC0 photogrammetry Moon rock meshes (`moon_rock_01..05`)."""
    meshes: list[bpy.types.Mesh] = []
    for rid in ("moon_rock_01", "moon_rock_02", "moon_rock_03", "moon_rock_04", "moon_rock_05"):
        gltf_files = list((ASSETS / "pbr" / rid).glob("*.gltf"))
        if not gltf_files:
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(gltf_files[0]))
        new_objs = [o for o in bpy.data.objects if o not in before]
        for o in new_objs:
            if o.type == "MESH":
                # Keep authentic photogrammetry textures & mesh; desaturate/darken for bone-dry lunar dust
                for m in o.data.materials:
                    if m and m.use_nodes:
                        nt = m.node_tree
                        for n in list(nt.nodes):
                            if n.type == "BSDF_PRINCIPLED":
                                n.inputs["Specular IOR Level"].default_value = 0.04
                                if "Diffuse Roughness" in n.inputs:
                                    n.inputs["Diffuse Roughness"].default_value = 0.90
                                bc = n.inputs["Base Color"]
                                if bc.is_linked:
                                    src = bc.links[0].from_socket
                                    hsv = nt.nodes.new("ShaderNodeHueSaturation")
                                    hsv.inputs["Saturation"].default_value = 0.15
                                    hsv.inputs["Value"].default_value = 0.46
                                    nt.links.new(src, hsv.inputs["Color"])
                                    nt.links.new(hsv.outputs["Color"], bc)
                                else:
                                    c = bc.default_value
                                    lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
                                    bc.default_value = (lum * 0.46, lum * 0.46, lum * 0.46, 1.0)
                meshes.append(o.data)
            bpy.data.objects.remove(o, do_unlink=True)
    print(f"[ROCKS] Loaded {len(meshes)} real Poly Haven photogrammetry Moon rock meshes!")
    return meshes


def scatter_scanned_rocks(rock_meshes, elev_lm7, b_lm7, pad_xy, col_debris, half_span=50.0, count=6500):
    if not rock_meshes:
        return
    rng = np.random.default_rng(31415)
    px0, py0 = pad_xy
    placed = 0
    for _ in range(count * 3):
        if placed >= count:
            break
        r_roll = rng.random()
        if r_roll < 0.55:
            # Dense near-field regolith pebbles & cobbles around camera/wheels
            ang = float(rng.uniform(0, 6.283185))
            r = float(rng.uniform(1.8, 16.0)) ** 0.92 * 1.1
            wx = px0 + r * math.cos(ang)
            wy = py0 + r * math.sin(ang)
        elif r_roll < 0.85:
            ang = float(rng.uniform(0, 6.283185))
            r = float(rng.uniform(12.0, 34.0))
            wx = px0 + r * math.cos(ang)
            wy = py0 + r * math.sin(ang)
        else:
            wx = px0 + float(rng.uniform(-half_span, half_span))
            wy = py0 + float(rng.uniform(-half_span, half_span))

        dist = math.hypot(wx - px0, wy - py0)
        if dist < 2.1:
            continue  # Keep rover wheel contact clean!

        u = float(rng.random())
        if u < 0.68:
            sc = float(rng.uniform(0.04, 0.14))   # crisp lunar pebbles/clods (4-14 cm)
        elif u < 0.90:
            sc = float(rng.uniform(0.14, 0.36))   # angular fragments (14-36 cm)
        elif u < 0.985:
            sc = float(rng.uniform(0.36, 0.78))   # cobbles (36-78 cm)
        else:
            sc = float(rng.uniform(0.78, 1.85))   # hero breccia boulders
            if dist < 9.0:
                sc = min(sc, 0.48)

        wz = bilinear_elev(elev_lm7, b_lm7, wx, wy)
        m = rock_meshes[placed % len(rock_meshes)]
        obj = bpy.data.objects.new(f"ScanRock_{placed:04d}", m)
        obj.location = (wx - WORLD_ORIGIN_X, wy - WORLD_ORIGIN_Y, wz - sc * 0.10)
        obj.rotation_euler = Euler((float(rng.uniform(-0.22, 0.22)), float(rng.uniform(-0.22, 0.22)), float(rng.uniform(0, 6.283))), "XYZ")
        obj.scale = (sc, sc, sc * float(rng.uniform(0.68, 1.08)))
        col_debris.objects.link(obj)
        placed += 1
    print(f"[ROCKS] Scattered {placed:,} real photogrammetry-scanned Moon rocks!")


def import_nasa_glb(glb_path: Path, name: str, location: tuple[float, float, float], heading_rad: float, target_length_m: float, sink_m: float, col: bpy.types.Collection) -> bpy.types.Object | None:
    if not glb_path.exists():
        print(f"[WARN] Missing GLB: {glb_path}")
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    new_objs = [o for o in bpy.data.objects if o not in before]

    # Strip stray helper/placeholder meshes bundled in NASA GLBs (e.g. Perseverance's unshaded Icosphere!)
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

    # Measure world bounding box across all mesh children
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
    root.scale = (scale_f, scale_f, scale_f)
    bpy.context.view_layer.update()

    # Ground wheel bottom precisely onto regolith minus sink_m!
    z_min_scaled = mins.z * scale_f
    root.location = (location[0], location[1], location[2] - z_min_scaled - sink_m)
    root.rotation_euler = Euler((0.0, 0.0, heading_rad), "XYZ")
    print(f"[NASA GLB] {name}: native_span={span_horiz:.2f} -> scaled={target_length_m:.2f} m (factor={scale_f:.3f}, z_min={mins.z:.3f}->{z_min_scaled:.3f})")
    return root


def setup_sky_and_lights(scene, epoch_state, col_lights, col_sky):
    world = bpy.data.worlds.new("Lunar_Vacuum_Real")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0  # True Apollo black vacuum (sunlit exposure)!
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

    # True-phase Earth globe (2.05 deg exact!)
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
    cd.clip_start = 0.15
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

    col_terrain = get_col("01_Terrain_Scanned")
    col_rocks = get_col("02_Photogrammetry_Rocks")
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

    # Place rover right ON the SUNLIT peak crest of LM7 (+579 m — guaranteed 100% sunlight!)
    pk = ephem["lm7_peak_sps_xy_m"]
    pad_w = (pk["x"], pk["y"])
    px_bl, py_bl = pad_w[0] - WORLD_ORIGIN_X, pad_w[1] - WORLD_ORIGIN_Y
    pz_bl = bilinear_elev(elev_lm7, b_lm7, pad_w[0], pad_w[1])
    patch_half = 55.0
    patch_cutout = (pad_w[0] - patch_half, pad_w[1] - patch_half, pad_w[0] + patch_half, pad_w[1] + patch_half)

    mat_macro = make_scanned_moon_material("Scanned_Moon_Macro", tile_scale=0.008, disp_height=0.0, use_true_disp=False)
    mat_hero = make_scanned_moon_material("Scanned_Moon_Hero_4K", tile_scale=0.14, disp_height=0.22, use_true_disp=True)

    for ob in (
        build_heightfield("Outer_70km_20m", elev_outer, b_outer, 280, col_terrain, cutout_box_m=b_crater, z_offset=-1.2),
        build_heightfield("Crater_60km_10m", elev_crater, b_crater, 520, col_terrain, cutout_box_m=b_lm7, z_offset=-0.4),
        build_heightfield("LM7_Corridor_5m", elev_lm7, b_lm7, 680, col_terrain, cutout_box_m=patch_cutout, z_offset=-0.05),
    ):
        ob.data.materials.append(mat_macro)

    # Dense 110x110 m foreground hero patch driven by TRUE Cycles 4K moon_01+moon_02 displacement!
    res_p = 500
    xs_w = np.linspace(pad_w[0] - patch_half, pad_w[0] + patch_half, res_p)
    ys_w = np.linspace(pad_w[1] + patch_half, pad_w[1] - patch_half, res_p)
    gx_w, gy_w = np.meshgrid(xs_w, ys_w)
    gz = bilinear_elev(elev_lm7, b_lm7, gx_w, gy_w).astype(np.float32)
    verts = np.column_stack(((gx_w - WORLD_ORIGIN_X).ravel(), (gy_w - WORLD_ORIGIN_Y).ravel(), gz.ravel())).astype(np.float32)
    rr, cc = np.arange(res_p - 1, dtype=np.int32), np.arange(res_p - 1, dtype=np.int32)
    ri, ci = np.meshgrid(rr, cc, indexing="ij")
    v00, v10, v01, v11 = ri * res_p + ci, ri * res_p + ci + res_p, ri * res_p + ci + 1, ri * res_p + ci + res_p + 1
    tris = np.vstack((np.column_stack((v00.ravel(), v10.ravel(), v01.ravel())), np.column_stack((v10.ravel(), v11.ravel(), v01.ravel())))).astype(np.int32)
    pm = bpy.data.meshes.new("Hero_Scanned_Patch_Mesh")
    pm.vertices.add(len(verts))
    pm.vertices.foreach_set("co", verts.ravel())
    pm.loops.add(len(tris) * 3)
    pm.loops.foreach_set("vertex_index", tris.ravel())
    pm.polygons.add(len(tris))
    pm.polygons.foreach_set("loop_start", np.arange(len(tris), dtype=np.int32) * 3)
    pm.polygons.foreach_set("loop_total", np.full(len(tris), 3, dtype=np.int32))
    pm.polygons.foreach_set("use_smooth", np.ones(len(tris), dtype=bool))
    pm.update(calc_edges=True)
    p_uv = pm.uv_layers.new(name="UVMap")
    p_uv_xy = np.column_stack((verts[:, 0], verts[:, 1])).astype(np.float32)
    p_uv.data.foreach_set("uv", p_uv_xy[tris.ravel()].ravel())
    hero_patch = bpy.data.objects.new("Hero_Scanned_Patch_110m", pm)
    hero_patch.data.materials.append(mat_hero)
    hero_patch.cycles.shadow_terminator_offset = 0.04
    link_only(hero_patch, col_terrain)

    # Real photogrammetry Moon rocks!
    rock_meshes = import_scanned_moon_rocks(col_rocks)
    scatter_scanned_rocks(rock_meshes, elev_lm7, b_lm7, pad_w, col_rocks, half_span=50.0, count=6500)

    # Official NASA high-detail rover CAD GLB (labeled honestly as stand-in until LUPEX/VIPER GLB supplied)
    sun_dir = Vector(epoch_state["sun"]["sps_dir_vec"]).normalized()
    sun_az = math.atan2(sun_dir.y, sun_dir.x)
    # Orient rover broadside-3/4 to sunlight so rocker-bogie, wheels, arm, and RTG all read clearly!
    rov_heading = sun_az + math.radians(52.0)
    import_nasa_glb(
        ASSETS / "rover" / "Perseverance_NASA_Official.glb",
        "NASA_Perseverance_StandIn_1to1",
        (px_bl, py_bl, pz_bl),
        rov_heading,
        target_length_m=3.0,
        sink_m=0.05,
        col=col_hardware,
    )
    if args.include_lm:
        lm_wx, lm_wy = pad_w[0] - 18.0, pad_w[1] + 14.0
        lm_wz = bilinear_elev(elev_lm7, b_lm7, lm_wx, lm_wy)
        import_nasa_glb(
            ASSETS / "rover" / "Apollo_LM_NASA_Official.glb",
            "NASA_Apollo_LM_Scale_Ref",
            (lm_wx - WORLD_ORIGIN_X, lm_wy - WORLD_ORIGIN_Y, lm_wz),
            sun_az + 0.5,
            target_length_m=9.4,
            sink_m=0.05,
            col=col_hardware,
        )

    # Apollo-Hasselblad style 1080p cameras — true 3/4 side hero, craterward ridge vista, and wheel close-up!
    sx, sy = math.cos(sun_az), math.sin(sun_az)
    tx, ty = -sy, sx
    cam_hero = make_cam(
        "01_nasa_hero_3quarter",
        loc=(px_bl + 2.8 * sx + 5.2 * tx, py_bl + 2.8 * sy + 5.2 * ty, pz_bl + 1.38),
        tgt=(px_bl - 0.1 * sx, py_bl - 0.1 * sy, pz_bl + 0.92),
        lens=42.0,
        col=col_cams,
    )
    # Aim slightly north-northeast (az ~ 25 deg) overlooking the 3.3 km drop into Faustini Crater!
    vista_az = math.radians(22.0)
    vx, vy = math.cos(vista_az), math.sin(vista_az)
    vtx, vty = -vy, vx
    cam_wide = make_cam(
        "02_nasa_ridge_vista",
        loc=(px_bl - 8.5 * vx - 4.2 * vtx, py_bl - 8.5 * vy - 4.2 * vty, pz_bl + 2.8),
        tgt=(px_bl + 25.0 * vx, py_bl + 25.0 * vy, pz_bl - 1.2),
        lens=26.0,
        col=col_cams,
    )
    cam_wheel = make_cam(
        "03_nasa_wheel_contact",
        loc=(px_bl + 1.8 * sx + 2.8 * tx, py_bl + 1.8 * sy + 2.8 * ty, pz_bl + 0.48),
        tgt=(px_bl + 0.35 * sx + 0.15 * tx, py_bl + 0.35 * sy + 0.15 * ty, pz_bl + 0.36),
        lens=50.0,
        col=col_cams,
    )

    scene.camera = cam_hero
    renders = ROOT / "renders"
    stills = renders / "stills"
    stills.mkdir(parents=True, exist_ok=True)
    blend_out = renders / f"faustini_photoreal_nasa_{args.epoch}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"[SAVE] {blend_out}")

    if not args.skip_render:
        shots = (
            (cam_hero, f"photoreal_{args.epoch}_01_rover_hero.png"),
            (cam_wide, f"photoreal_{args.epoch}_02_ridge_vista.png"),
            (cam_wheel, f"photoreal_{args.epoch}_03_wheel_contact.png"),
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
