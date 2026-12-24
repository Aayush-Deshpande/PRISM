#!/usr/bin/env python3
"""Phase 1B WebGL-ready binary glTF (.glb) mesh exporter for PRISM-Faustini.

Pure Python exporter using numpy + rasterio + scipy + trimesh + pygltflib
(no Blender dependency).

Coordinate & Scale Contract (matches Phase 1B grids & Phase 2 Three.js):
- True 1:1 meter scale (zero vertical exaggeration).
- Shared floating origin in MOON_ME South Polar Stereographic meters:
    WORLD_ORIGIN_X = 82000.0
    WORLD_ORIGIN_Y = 14000.0
- Three.js right-handed Y-up transform from (x_m, y_m, z_m):
    X_3js = x_m - WORLD_ORIGIN_X      (East)
    Y_3js = z_m                       (Up, elevation relative to 1,737.4 km sphere)
    Z_3js = -(y_m - WORLD_ORIGIN_Y)   (South; looking down -Y is North-up)
- Front-face winding is CCW producing upward (+Y) outward vertex normals.
- UV convention is glTF 2.0 top-left origin (`texture.flipY = false` in Three.js):
    NW (left, top)  -> (0, 0)
    NE (right, top) -> (1, 0)
    SW (left, bot)  -> (0, 1)
    SE (right, bot) -> (1, 1)
  Note: trimesh stores OpenGL bottom-left UVs internally and flips `v -> 1 - v`
  on GLB export, so this script passes bottom-left UVs to trimesh and verifies
  the resulting raw glTF `TEXCOORD_0` values directly via pygltflib.

Exports under `<root>/faustini_map_pack/meshes/`:
1. `outer_shell_70km.glb`            (301x301 vertices, 180,000 tris)
2. `crater_bowl_60km_lod1.glb`       (251x251 vertices, 125,000 tris; falls back to
                                      `faustini_55km_10m.tif` with a warning if absent)
3. `lm7_corridor_chunks/lm7_tile_{r}_{c}.glb` (4x4 = 16 tiles, 126x126 vertices each,
                                      31,250 tris each, seamless shared edge positions
                                      AND shared continuous vertex normals)
4. `meshes_manifest.json`            (exact counts, sizes, bounds, UV/normal checks)
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pygltflib
import rasterio
import trimesh
from scipy.ndimage import distance_transform_edt, map_coordinates
from trimesh.exchange.gltf import export_glb
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial

# ---------------------------------------------------------------------------
# Shared Phase 1B / Phase 2 coordinate & material constants
# ---------------------------------------------------------------------------
DEFAULT_ROOT = Path(__file__).resolve().parent.parent

WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0
WORLD_ORIGIN_Z = 0.0

LUNAR_SPHERE_RADIUS_M = 1_737_400.0

REGOLITH_MATERIAL_NAME = "lunar_regolith_neutral"
REGOLITH_BASE_COLOR_FACTOR = [0.62, 0.62, 0.64, 1.0]
REGOLITH_METALLIC_FACTOR = 0.0
REGOLITH_ROUGHNESS_FACTOR = 0.94

DEFAULT_OUTER_RES = 301
DEFAULT_CRATER_RES = 251
DEFAULT_LM7_TILE_RES = 126
DEFAULT_LM7_GRID = 4

NORMAL_Y_MEAN_MIN = 0.5
BOUNDS_TOLERANCE_M = 0.05  # float32 tolerance at +-35 km (~0.004 m ULP)
SEAM_POS_TOLERANCE_M = 0.0
SEAM_NORMAL_TOLERANCE = 1e-5


# ---------------------------------------------------------------------------
# Coordinate & raster helpers
# ---------------------------------------------------------------------------
def moon_me_to_threejs(x_m: np.ndarray, y_m: np.ndarray, z_m: np.ndarray) -> np.ndarray:
    """Convert MOON_ME Polar Stereographic (x, y, z) meters to Three.js Y-up."""
    x3 = x_m - WORLD_ORIGIN_X
    y3 = z_m
    z3 = -(y_m - WORLD_ORIGIN_Y)
    return np.column_stack((x3, y3, z3)).astype(np.float32, copy=False)


def bounds_moon_to_threejs(
    left: float,
    bottom: float,
    right: float,
    top: float,
    elev_min: float,
    elev_max: float,
) -> dict[str, list[float]]:
    """Convert MOON_ME axis-aligned bounds to Three.js Y-up AABB."""
    # Note: Z_3js = -(y_m - WORLD_ORIGIN_Y), so y=top -> z_min, y=bottom -> z_max.
    bmin = [
        float(left - WORLD_ORIGIN_X),
        float(elev_min),
        float(-(top - WORLD_ORIGIN_Y)),
    ]
    bmax = [
        float(right - WORLD_ORIGIN_X),
        float(elev_max),
        float(-(bottom - WORLD_ORIGIN_Y)),
    ]
    return {"min": bmin, "max": bmax}


def fill_nodata_nearest(dem: np.ndarray, nodata: float | None) -> tuple[np.ndarray, int]:
    """Replace NaN/Inf/nodata cells with nearest valid neighbor elevation."""
    valid = np.isfinite(dem)
    if nodata is not None:
        if np.isnan(nodata):
            valid &= ~np.isnan(dem)
        else:
            valid &= dem != nodata

    invalid_count = int((~valid).sum())
    if invalid_count == 0:
        return dem.astype(np.float32, copy=False), 0
    if invalid_count == dem.size:
        raise ValueError("DEM contains zero valid elevation samples.")

    _, indices = distance_transform_edt(~valid, return_distances=True, return_indices=True)
    filled = dem[tuple(indices)].astype(np.float32, copy=False)
    return filled, invalid_count


def read_dem(tif_path: Path) -> tuple[np.ndarray, rasterio.Affine, rasterio.coords.BoundingBox, int, str]:
    """Read band 1 of a north-up GeoTIFF DEM and fill any nodata pixels."""
    if not tif_path.exists():
        raise FileNotFoundError(f"DEM not found: {tif_path}")

    with rasterio.open(tif_path) as ds:
        if ds.transform.b != 0.0 or ds.transform.d != 0.0:
            raise ValueError(f"Rotated raster transform not supported: {tif_path} ({ds.transform})")
        if ds.transform.a <= 0.0 or ds.transform.e >= 0.0:
            raise ValueError(
                f"Expected north-up raster (a > 0, e < 0): {tif_path} ({ds.transform})"
            )
        raw = ds.read(1)
        transform = ds.transform
        bounds = ds.bounds
        nodata = ds.nodata
        crs_str = ds.crs.to_proj4() if ds.crs else ""

    dem, filled_count = fill_nodata_nearest(raw, nodata)
    return dem, transform, bounds, filled_count, crs_str


def sample_dem_grid(
    dem: np.ndarray,
    transform: rasterio.Affine,
    bounds: rasterio.coords.BoundingBox,
    n_rows: int,
    n_cols: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bilinearly sample a DEM onto a regular grid spanning exact outer raster bounds.

    Returns (xs_1d, ys_1d, z_grid_2d) with:
      - xs_1d ascending from bounds.left to bounds.right (west -> east)
      - ys_1d descending from bounds.top to bounds.bottom (north -> south)
      - z_grid_2d shape (n_rows, n_cols), dtype float32
    """
    h, w = dem.shape
    dx = float(transform.a)
    dy = float(-transform.e)

    xs = np.linspace(float(bounds.left), float(bounds.right), n_cols, dtype=np.float64)
    ys = np.linspace(float(bounds.top), float(bounds.bottom), n_rows, dtype=np.float64)

    # Pixel centers live at (left + (col + 0.5)*dx, top - (row + 0.5)*dy).
    # Clamping to [0, dim - 1] prevents edge overshoot at the half-pixel outer rim.
    col_f = np.clip((xs - float(transform.c)) / dx - 0.5, 0.0, float(w - 1))
    row_f = np.clip((float(transform.f) - ys) / dy - 0.5, 0.0, float(h - 1))

    rr, cc = np.meshgrid(row_f, col_f, indexing="ij")
    z = map_coordinates(dem, [rr, cc], order=1, mode="nearest").astype(np.float32)
    return xs, ys, z


# ---------------------------------------------------------------------------
# Mesh construction & glTF export helpers
# ---------------------------------------------------------------------------
def build_grid_faces(n_rows: int, n_cols: int) -> np.ndarray:
    """Build CCW triangle indices producing +Y upward normals in Three.js Y-up.

    Grid vertex layout (r north->south, c west->east):
      v00 = (r,   c)   [NW]    v01 = (r,   c+1) [NE]
      v10 = (r+1, c)   [SW]    v11 = (r+1, c+1) [SE]

    In Three.js Y-up (X=East, Y=Up, Z=South):
      Tri 1: (v00, v10, v01) -> (v10-v00) x (v01-v00) = (+Z) x (+X) = +Y
      Tri 2: (v10, v11, v01) -> (v11-v10) x (v01-v10) = (+X) x (+X-Z) = +Y
    """
    n_verts = n_rows * n_cols
    idx_dtype = np.uint16 if n_verts < 65535 else np.uint32

    r = np.arange(n_rows - 1, dtype=np.uint32)
    c = np.arange(n_cols - 1, dtype=np.uint32)
    rr, cc = np.meshgrid(r, c, indexing="ij")
    v00 = (rr * n_cols + cc).ravel()
    v10 = v00 + n_cols
    v01 = v00 + 1
    v11 = v10 + 1

    tri1 = np.column_stack((v00, v10, v01))
    tri2 = np.column_stack((v10, v11, v01))
    return np.vstack((tri1, tri2)).astype(idx_dtype, copy=False)


def build_trimesh_uvs(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Build per-vertex UVs in trimesh/OpenGL bottom-left convention.

    trimesh flips `v -> 1.0 - v` on GLB export, producing glTF 2.0 top-left UVs:
      NW (left, top)  -> trimesh (0, 1) -> glTF TEXCOORD_0 (0, 0)
      NE (right, top) -> trimesh (1, 1) -> glTF TEXCOORD_0 (1, 0)
      SW (left, bot)  -> trimesh (0, 0) -> glTF TEXCOORD_0 (0, 1)
      SE (right, bot) -> trimesh (1, 0) -> glTF TEXCOORD_0 (1, 1)
    """
    left = float(xs[0])
    right = float(xs[-1])
    top = float(ys[0])
    bottom = float(ys[-1])

    u = (xs - left) / (right - left)
    v_opengl = (ys - bottom) / (top - bottom)
    vv, uu = np.meshgrid(v_opengl, u, indexing="ij")
    return np.column_stack((uu.ravel(), vv.ravel())).astype(np.float32, copy=False)


def compute_grid_vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Compute smooth unit vertex normals matching trimesh's grid orientation."""
    tmp = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    normals = np.asarray(tmp.vertex_normals, dtype=np.float32).copy()
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, np.where(lengths > 1e-12, lengths, 1.0))
    return normals


def make_regolith_material() -> PBRMaterial:
    """Create neutral lunar regolith PBR material for exported terrain meshes."""
    return PBRMaterial(
        name=REGOLITH_MATERIAL_NAME,
        baseColorFactor=REGOLITH_BASE_COLOR_FACTOR,
        metallicFactor=REGOLITH_METALLIC_FACTOR,
        roughnessFactor=REGOLITH_ROUGHNESS_FACTOR,
        doubleSided=False,
    )


def build_grid_mesh(
    xs: np.ndarray,
    ys: np.ndarray,
    z: np.ndarray,
    faces: np.ndarray | None = None,
    vertex_normals: np.ndarray | None = None,
) -> trimesh.Trimesh:
    """Create a non-processed regular-grid Trimesh in Three.js Y-up coords."""
    n_rows, n_cols = z.shape
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    vertices = moon_me_to_threejs(xx.ravel(), yy.ravel(), z.ravel())
    if faces is None:
        faces = build_grid_faces(n_rows, n_cols)
    if vertex_normals is None:
        vertex_normals = compute_grid_vertex_normals(vertices, faces)

    uvs = build_trimesh_uvs(xs, ys)
    visual = TextureVisuals(uv=uvs, material=make_regolith_material())

    mesh = trimesh.Trimesh(
        vertices=vertices,
        faces=faces,
        vertex_normals=vertex_normals,
        visual=visual,
        process=False,
    )
    return mesh


def enforce_exact_pbr_metadata(glb_path: Path) -> None:
    """Ensure exact float32 PBR factors and generator tag via pygltflib.

    trimesh quantizes baseColorFactor through uint8 internally; overwriting the
    material JSON fields ensures exact IEEE values [0.62, 0.62, 0.64, 1.0].
    """
    gltf = pygltflib.GLTF2().load(str(glb_path))
    if gltf.asset is None:
        gltf.asset = pygltflib.Asset(version="2.0")
    gltf.asset.generator = "PRISM-Faustini 05c_bake_meshes.py"

    if not gltf.materials:
        gltf.materials = [pygltflib.Material()]

    for mat in gltf.materials:
        mat.name = REGOLITH_MATERIAL_NAME
        mat.doubleSided = False
        mat.pbrMetallicRoughness = pygltflib.PbrMetallicRoughness(
            baseColorFactor=list(REGOLITH_BASE_COLOR_FACTOR),
            metallicFactor=float(REGOLITH_METALLIC_FACTOR),
            roughnessFactor=float(REGOLITH_ROUGHNESS_FACTOR),
        )

    gltf.save_binary(str(glb_path))


def export_mesh_glb(mesh: trimesh.Trimesh, out_path: Path, node_name: str) -> int:
    """Export a single Trimesh to a binary .glb file and return file size in bytes."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    scene.add_geometry(mesh, node_name=node_name, geom_name=node_name)
    glb_bytes = export_glb(scene, include_normals=True, unitize_normals=True)
    out_path.write_bytes(glb_bytes)
    enforce_exact_pbr_metadata(out_path)
    return int(out_path.stat().st_size)


# ---------------------------------------------------------------------------
# glTF binary verification helpers
# ---------------------------------------------------------------------------
def read_gltf_accessor_f32(
    gltf: pygltflib.GLTF2,
    blob: bytes,
    accessor_idx: int,
) -> np.ndarray:
    """Read a FLOAT (componentType=5126) accessor directly from a GLB binary blob."""
    accessor = gltf.accessors[accessor_idx]
    if accessor.componentType != pygltflib.FLOAT:
        raise AssertionError(
            f"Accessor {accessor_idx} expected FLOAT (5126), got {accessor.componentType}"
        )
    n_comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[accessor.type]
    bv = gltf.bufferViews[accessor.bufferView]
    offset = (bv.byteOffset or 0) + (accessor.byteOffset or 0)
    stride = bv.byteStride or (n_comp * 4)

    if stride == n_comp * 4:
        arr = np.frombuffer(
            blob,
            dtype="<f4",
            count=accessor.count * n_comp,
            offset=offset,
        )
        return arr.reshape(accessor.count, n_comp)

    out = np.empty((accessor.count, n_comp), dtype=np.float32)
    for i in range(accessor.count):
        out[i] = np.frombuffer(blob, dtype="<f4", count=n_comp, offset=offset + i * stride)
    return out


def verify_glb(
    glb_path: Path,
    expected_rows: int,
    expected_cols: int,
    expected_bounds_moon: tuple[float, float, float, float],
    expected_elev_minmax: tuple[float, float],
) -> dict[str, Any]:
    """Reload a .glb via trimesh + pygltflib and assert geometry/normal/UV/bounds checks."""
    expected_verts = expected_rows * expected_cols
    expected_tris = 2 * (expected_rows - 1) * (expected_cols - 1)
    left, bottom, right, top = expected_bounds_moon
    elev_min_exp, elev_max_exp = expected_elev_minmax

    # 1. Reload with trimesh
    loaded = trimesh.load(str(glb_path), force="mesh", process=False)
    verts = np.asarray(loaded.vertices, dtype=np.float64)
    faces = np.asarray(loaded.faces)
    normals = np.asarray(loaded.vertex_normals, dtype=np.float64)

    if verts.size == 0 or faces.size == 0:
        raise AssertionError(f"{glb_path}: empty vertices or faces")
    if verts.shape[0] != expected_verts:
        raise AssertionError(
            f"{glb_path}: expected {expected_verts} vertices, got {verts.shape[0]}"
        )
    if faces.shape[0] != expected_tris:
        raise AssertionError(
            f"{glb_path}: expected {expected_tris} faces, got {faces.shape[0]}"
        )
    if not np.all(np.isfinite(verts)):
        raise AssertionError(f"{glb_path}: NaN or Inf found in vertex positions")
    if not np.all(np.isfinite(normals)):
        raise AssertionError(f"{glb_path}: NaN or Inf found in vertex normals")

    normal_y_mean = float(normals[:, 1].mean())
    normal_y_min = float(normals[:, 1].min())
    if normal_y_mean <= NORMAL_Y_MEAN_MIN:
        raise AssertionError(
            f"{glb_path}: mean vertex normal Y={normal_y_mean:.4f} <= {NORMAL_Y_MEAN_MIN}"
        )

    # Bounding box check in Three.js Y-up
    vmin = verts.min(axis=0)
    vmax = verts.max(axis=0)
    exp_3js = bounds_moon_to_threejs(left, bottom, right, top, elev_min_exp, elev_max_exp)
    exp_min = np.array(exp_3js["min"], dtype=np.float64)
    exp_max = np.array(exp_3js["max"], dtype=np.float64)

    min_err = np.abs(vmin - exp_min)
    max_err = np.abs(vmax - exp_max)
    if np.any(min_err > BOUNDS_TOLERANCE_M) or np.any(max_err > BOUNDS_TOLERANCE_M):
        raise AssertionError(
            f"{glb_path}: bounds mismatch! "
            f"got min={vmin.tolist()} max={vmax.tolist()}, "
            f"expected min={exp_min.tolist()} max={exp_max.tolist()}"
        )

    # 2. Verify raw glTF TEXCOORD_0 top-left convention & PBR material
    gltf = pygltflib.GLTF2().load(str(glb_path))
    blob = gltf.binary_blob()
    prim = gltf.meshes[0].primitives[0]

    if prim.attributes.NORMAL is None:
        raise AssertionError(f"{glb_path}: missing NORMAL attribute in glTF primitive")
    if prim.attributes.TEXCOORD_0 is None:
        raise AssertionError(f"{glb_path}: missing TEXCOORD_0 attribute in glTF primitive")

    raw_uv = read_gltf_accessor_f32(gltf, blob, prim.attributes.TEXCOORD_0)
    if not np.all(np.isfinite(raw_uv)):
        raise AssertionError(f"{glb_path}: NaN/Inf in raw TEXCOORD_0")

    uv_nw = raw_uv[0]  # (r=0, c=0) -> NW
    uv_ne = raw_uv[expected_cols - 1]  # (r=0, c=max) -> NE
    uv_sw = raw_uv[(expected_rows - 1) * expected_cols]  # (r=max, c=0) -> SW
    uv_se = raw_uv[expected_rows * expected_cols - 1]  # (r=max, c=max) -> SE

    if not (
        np.allclose(uv_nw, [0.0, 0.0], atol=1e-5)
        and np.allclose(uv_ne, [1.0, 0.0], atol=1e-5)
        and np.allclose(uv_sw, [0.0, 1.0], atol=1e-5)
        and np.allclose(uv_se, [1.0, 1.0], atol=1e-5)
    ):
        raise AssertionError(
            f"{glb_path}: unexpected glTF TEXCOORD_0 corners: "
            f"NW={uv_nw}, NE={uv_ne}, SW={uv_sw}, SE={uv_se}"
        )

    return {
        "vertices": int(verts.shape[0]),
        "triangles": int(faces.shape[0]),
        "normal_y_mean": round(normal_y_mean, 6),
        "normal_y_min": round(normal_y_min, 6),
        "normal_y_check_passed": True,
        "bounds_threejs_y_up_m": {
            "min": [round(float(x), 4) for x in vmin],
            "max": [round(float(x), 4) for x in vmax],
        },
        "bounds_moon_me_m": {
            "left": round(float(vmin[0] + WORLD_ORIGIN_X), 4),
            "right": round(float(vmax[0] + WORLD_ORIGIN_X), 4),
            "bottom": round(float(WORLD_ORIGIN_Y - vmax[2]), 4),
            "top": round(float(WORLD_ORIGIN_Y - vmin[2]), 4),
        },
        "elevation_min_m": round(float(vmin[1]), 4),
        "elevation_max_m": round(float(vmax[1]), 4),
        "uv_min": [round(float(raw_uv[:, 0].min()), 6), round(float(raw_uv[:, 1].min()), 6)],
        "uv_max": [round(float(raw_uv[:, 0].max()), 6), round(float(raw_uv[:, 1].max()), 6)],
        "uv_nw_se_verified": True,
    }


def verify_lm7_seams(
    tile_paths: dict[tuple[int, int], Path],
    grid_n: int,
    tile_res: int,
) -> dict[str, Any]:
    """Assert zero geometric cracks and continuous normals across all shared tile edges."""
    loaded_pos: dict[tuple[int, int], np.ndarray] = {}
    loaded_nrm: dict[tuple[int, int], np.ndarray] = {}
    for key, path in tile_paths.items():
        gltf = pygltflib.GLTF2().load(str(path))
        blob = gltf.binary_blob()
        prim = gltf.meshes[0].primitives[0]
        loaded_pos[key] = read_gltf_accessor_f32(gltf, blob, prim.attributes.POSITION).reshape(
            tile_res, tile_res, 3
        )
        loaded_nrm[key] = read_gltf_accessor_f32(gltf, blob, prim.attributes.NORMAL).reshape(
            tile_res, tile_res, 3
        )

    edges_checked = 0
    max_pos_err = 0.0
    max_nrm_err = 0.0

    # Horizontal neighbors (left tile right edge == right tile left edge)
    for r in range(grid_n):
        for c in range(grid_n - 1):
            p_err = float(np.max(np.abs(loaded_pos[(r, c)][:, -1] - loaded_pos[(r, c + 1)][:, 0])))
            n_err = float(np.max(np.abs(loaded_nrm[(r, c)][:, -1] - loaded_nrm[(r, c + 1)][:, 0])))
            max_pos_err = max(max_pos_err, p_err)
            max_nrm_err = max(max_nrm_err, n_err)
            edges_checked += 1

    # Vertical neighbors (top tile bottom edge == bottom tile top edge)
    for r in range(grid_n - 1):
        for c in range(grid_n):
            p_err = float(np.max(np.abs(loaded_pos[(r, c)][-1, :] - loaded_pos[(r + 1, c)][0, :])))
            n_err = float(np.max(np.abs(loaded_nrm[(r, c)][-1, :] - loaded_nrm[(r + 1, c)][0, :])))
            max_pos_err = max(max_pos_err, p_err)
            max_nrm_err = max(max_nrm_err, n_err)
            edges_checked += 1

    if max_pos_err > SEAM_POS_TOLERANCE_M:
        raise AssertionError(
            f"LM7 tile seam crack detected: max_pos_err={max_pos_err} m > {SEAM_POS_TOLERANCE_M} m"
        )
    if max_nrm_err > SEAM_NORMAL_TOLERANCE:
        raise AssertionError(
            f"LM7 tile normal seam detected: max_nrm_err={max_nrm_err} > {SEAM_NORMAL_TOLERANCE}"
        )

    return {
        "edges_checked": edges_checked,
        "max_pos_error_m": max_pos_err,
        "max_normal_error": round(max_nrm_err, 8),
        "passed": True,
    }


# ---------------------------------------------------------------------------
# Export pipelines
# ---------------------------------------------------------------------------
def export_single_dem_mesh(
    name: str,
    tif_path: Path,
    out_path: Path,
    map_pack_dir: Path,
    res: int,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Sample a single DEM GeoTIFF onto a regular grid, export GLB, and verify."""
    print(f"[mesh] {name}: loading {tif_path.name} -> {res}x{res} vertices...")
    dem, transform, bounds, filled_count, crs_str = read_dem(tif_path)
    xs, ys, z = sample_dem_grid(dem, transform, bounds, res, res)

    mesh = build_grid_mesh(xs, ys, z)
    file_bytes = export_mesh_glb(mesh, out_path, node_name=name)

    stats = verify_glb(
        out_path,
        expected_rows=res,
        expected_cols=res,
        expected_bounds_moon=(bounds.left, bounds.bottom, bounds.right, bounds.top),
        expected_elev_minmax=(float(z.min()), float(z.max())),
    )

    span_x = float(bounds.right - bounds.left)
    span_y = float(bounds.top - bounds.bottom)
    entry: dict[str, Any] = {
        "name": name,
        "path": out_path.relative_to(map_pack_dir).as_posix(),
        "source_tif": tif_path.as_posix(),
        "source_shape_hw": [int(dem.shape[0]), int(dem.shape[1])],
        "source_crs_proj4": crs_str,
        "grid_rows": res,
        "grid_cols": res,
        "span_m": [round(span_x, 3), round(span_y, 3)],
        "vertex_spacing_m": [
            round(span_x / (res - 1), 4),
            round(span_y / (res - 1), 4),
        ],
        "file_bytes": file_bytes,
        "file_mb": round(file_bytes / (1024.0 * 1024.0), 4),
        "nodata_filled_count": filled_count,
        **stats,
    }
    if extra_meta:
        entry.update(extra_meta)

    print(
        f"  -> {out_path.name}: {stats['vertices']:,} verts, {stats['triangles']:,} tris, "
        f"{file_bytes / 1e6:.2f} MB, mean normal.y={stats['normal_y_mean']:.4f}"
    )
    return entry


def export_lm7_corridor_chunks(
    tif_path: Path,
    chunks_dir: Path,
    map_pack_dir: Path,
    grid_n: int,
    tile_res: int,
) -> dict[str, Any]:
    """Export grid_n x grid_n seamless tiled LOD GLBs for the LM7 20x20 km corridor."""
    global_res = grid_n * (tile_res - 1) + 1
    print(
        f"[mesh] lm7_corridor_chunks: loading {tif_path.name} -> "
        f"{grid_n}x{grid_n} tiles of {tile_res}x{tile_res} (global {global_res}x{global_res})..."
    )
    dem, transform, bounds, filled_count, crs_str = read_dem(tif_path)
    xs_all, ys_all, z_all = sample_dem_grid(dem, transform, bounds, global_res, global_res)

    # Compute continuous vertex normals on the global grid ONCE so adjacent tiles
    # share bit-for-bit identical POSITION and NORMAL along every seam edge.
    yy_all, xx_all = np.meshgrid(ys_all, xs_all, indexing="ij")
    verts_all = moon_me_to_threejs(xx_all.ravel(), yy_all.ravel(), z_all.ravel())
    faces_all = build_grid_faces(global_res, global_res)
    normals_all = compute_grid_vertex_normals(verts_all, faces_all).reshape(
        global_res, global_res, 3
    )
    del verts_all, faces_all, xx_all, yy_all

    # Shared face topology for every tile
    tile_faces = build_grid_faces(tile_res, tile_res)
    step = tile_res - 1
    total_span_x = float(bounds.right - bounds.left)
    total_span_y = float(bounds.top - bounds.bottom)
    tile_span_x = total_span_x / grid_n
    tile_span_y = total_span_y / grid_n

    chunks_dir.mkdir(parents=True, exist_ok=True)
    tiles_meta: list[dict[str, Any]] = []
    tile_paths: dict[tuple[int, int], Path] = {}
    total_bytes = 0
    total_tris = 0
    total_verts_exported = 0

    for r in range(grid_n):
        r0 = r * step
        r1 = r0 + tile_res
        ys_t = ys_all[r0:r1]
        for c in range(grid_n):
            c0 = c * step
            c1 = c0 + tile_res
            xs_t = xs_all[c0:c1]
            z_t = z_all[r0:r1, c0:c1]
            nrm_t = normals_all[r0:r1, c0:c1].reshape(-1, 3)

            tile_id = f"lm7_tile_{r}_{c}"
            out_path = chunks_dir / f"{tile_id}.glb"
            mesh = build_grid_mesh(xs_t, ys_t, z_t, faces=tile_faces, vertex_normals=nrm_t)
            file_bytes = export_mesh_glb(mesh, out_path, node_name=tile_id)

            t_left, t_right = float(xs_t[0]), float(xs_t[-1])
            t_top, t_bottom = float(ys_t[0]), float(ys_t[-1])
            stats = verify_glb(
                out_path,
                expected_rows=tile_res,
                expected_cols=tile_res,
                expected_bounds_moon=(t_left, t_bottom, t_right, t_top),
                expected_elev_minmax=(float(z_t.min()), float(z_t.max())),
            )

            tile_paths[(r, c)] = out_path
            total_bytes += file_bytes
            total_tris += stats["triangles"]
            total_verts_exported += stats["vertices"]

            # UV sub-rectangle within the full LM7 20x20 km raster (glTF top-left)
            uv_parent = {
                "u_min": round((t_left - bounds.left) / total_span_x, 6),
                "u_max": round((t_right - bounds.left) / total_span_x, 6),
                "v_min": round(1.0 - (t_top - bounds.bottom) / total_span_y, 6),
                "v_max": round(1.0 - (t_bottom - bounds.bottom) / total_span_y, 6),
            }

            tiles_meta.append(
                {
                    "id": tile_id,
                    "row": r,
                    "col": c,
                    "path": out_path.relative_to(map_pack_dir).as_posix(),
                    "file_bytes": file_bytes,
                    "file_mb": round(file_bytes / (1024.0 * 1024.0), 4),
                    "uv_bounds_in_parent_raster": uv_parent,
                    **stats,
                }
            )

    seam_report = verify_lm7_seams(tile_paths, grid_n=grid_n, tile_res=tile_res)
    print(
        f"  -> {grid_n * grid_n} tiles exported: {total_tris:,} total tris, "
        f"{total_bytes / 1e6:.2f} MB total, "
        f"seams checked={seam_report['edges_checked']} "
        f"(max pos err={seam_report['max_pos_error_m']} m, "
        f"max nrm err={seam_report['max_normal_error']})"
    )

    elev_min = float(z_all.min())
    elev_max = float(z_all.max())
    return {
        "directory": chunks_dir.relative_to(map_pack_dir).as_posix(),
        "source_tif": tif_path.as_posix(),
        "source_shape_hw": [int(dem.shape[0]), int(dem.shape[1])],
        "source_crs_proj4": crs_str,
        "grid_rows": grid_n,
        "grid_cols": grid_n,
        "tile_count": grid_n * grid_n,
        "tile_vertex_res": tile_res,
        "global_vertex_res": global_res,
        "tile_span_m": [round(tile_span_x, 3), round(tile_span_y, 3)],
        "vertex_spacing_m": [
            round(tile_span_x / (tile_res - 1), 4),
            round(tile_span_y / (tile_res - 1), 4),
        ],
        "unique_vertices_total": global_res * global_res,
        "total_vertices_exported": total_verts_exported,
        "total_triangles": total_tris,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024.0 * 1024.0), 4),
        "nodata_filled_count": filled_count,
        "shared_positions_across_seams": True,
        "shared_normals_across_seams": True,
        "seam_verification": seam_report,
        "overall_bounds_moon_me_m": {
            "left": float(bounds.left),
            "bottom": float(bounds.bottom),
            "right": float(bounds.right),
            "top": float(bounds.top),
        },
        "overall_bounds_threejs_y_up_m": bounds_moon_to_threejs(
            bounds.left, bounds.bottom, bounds.right, bounds.top, elev_min, elev_max
        ),
        "elevation_min_m": round(elev_min, 4),
        "elevation_max_m": round(elev_max, 4),
        "tiles": tiles_meta,
    }


def resolve_crater_bowl_tif(processed_dir: Path) -> tuple[Path, bool]:
    """Prefer faustini_60km_10m.tif, falling back cleanly to faustini_55km_10m.tif."""
    tif_60 = processed_dir / "faustini_60km_10m.tif"
    if tif_60.exists():
        return tif_60, False

    tif_55 = processed_dir / "faustini_55km_10m.tif"
    if tif_55.exists():
        warnings.warn(
            f"{tif_60.name} not found; falling back to {tif_55.name} for crater_bowl_60km_lod1.glb",
            RuntimeWarning,
            stacklevel=2,
        )
        return tif_55, True

    raise FileNotFoundError(f"Neither {tif_60} nor {tif_55} exists.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bake Phase 1B WebGL-ready .glb terrain meshes for PRISM-Faustini."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="PRISM-Faustini project root directory.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional override output directory (default: <root>/faustini_map_pack/meshes).",
    )
    parser.add_argument(
        "--outer-res",
        type=int,
        default=DEFAULT_OUTER_RES,
        help="Grid vertex resolution per side for outer_shell_70km.glb (default: 301).",
    )
    parser.add_argument(
        "--crater-res",
        type=int,
        default=DEFAULT_CRATER_RES,
        help="Grid vertex resolution per side for crater_bowl_60km_lod1.glb (default: 251).",
    )
    parser.add_argument(
        "--lm7-tile-res",
        type=int,
        default=DEFAULT_LM7_TILE_RES,
        help="Grid vertex resolution per side for each LM7 tile (default: 126).",
    )
    parser.add_argument(
        "--lm7-grid",
        type=int,
        default=DEFAULT_LM7_GRID,
        help="Number of LM7 tiles per axis (default: 4 -> 4x4 = 16 tiles).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    processed_dir = root / "data" / "processed"
    map_pack_dir = root / "faustini_map_pack"
    meshes_dir = args.out_dir.resolve() if args.out_dir else (map_pack_dir / "meshes")

    for flag, val in (
        ("--outer-res", args.outer_res),
        ("--crater-res", args.crater_res),
        ("--lm7-tile-res", args.lm7_tile_res),
    ):
        if val < 2:
            raise ValueError(f"{flag} must be >= 2, got {val}")
    if args.lm7_grid < 1:
        raise ValueError(f"--lm7-grid must be >= 1, got {args.lm7_grid}")

    outer_tif = processed_dir / "faustini_70km_20m.tif"
    crater_tif, crater_used_fallback = resolve_crater_bowl_tif(processed_dir)
    lm7_tif = root / "data" / "raw" / "lola_pgda_lm7" / "LM7_final_adj_5mpp_surf.tif"

    meshes_dir.mkdir(parents=True, exist_ok=True)
    # Use map_pack_dir if meshes_dir lives inside it, otherwise meshes_dir.parent.
    rel_base = map_pack_dir if meshes_dir.is_relative_to(map_pack_dir) else meshes_dir.parent

    outer_meta = export_single_dem_mesh(
        name="outer_shell_70km",
        tif_path=outer_tif,
        out_path=meshes_dir / "outer_shell_70km.glb",
        map_pack_dir=rel_base,
        res=args.outer_res,
    )

    crater_meta = export_single_dem_mesh(
        name="crater_bowl_60km_lod1",
        tif_path=crater_tif,
        out_path=meshes_dir / "crater_bowl_60km_lod1.glb",
        map_pack_dir=rel_base,
        res=args.crater_res,
        extra_meta={"used_fallback_55km": crater_used_fallback},
    )

    lm7_meta = export_lm7_corridor_chunks(
        tif_path=lm7_tif,
        chunks_dir=meshes_dir / "lm7_corridor_chunks",
        map_pack_dir=rel_base,
        grid_n=args.lm7_grid,
        tile_res=args.lm7_tile_res,
    )

    total_bytes = outer_meta["file_bytes"] + crater_meta["file_bytes"] + lm7_meta["total_bytes"]
    total_triangles = outer_meta["triangles"] + crater_meta["triangles"] + lm7_meta["total_triangles"]
    total_verts_exported = (
        outer_meta["vertices"] + crater_meta["vertices"] + lm7_meta["total_vertices_exported"]
    )
    all_checks_passed = (
        outer_meta["normal_y_check_passed"]
        and crater_meta["normal_y_check_passed"]
        and lm7_meta["seam_verification"]["passed"]
        and all(t["normal_y_check_passed"] for t in lm7_meta["tiles"])
    )

    manifest = {
        "generated_by": "05c_bake_meshes.py",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "coordinate_contract": {
            "scale": "1:1 meters (zero vertical exaggeration)",
            "crs_source": "MOON_ME South Polar Stereographic (meters, R=1737400)",
            "lunar_sphere_radius_m": LUNAR_SPHERE_RADIUS_M,
            "world_origin_moon_me_m": {
                "x": WORLD_ORIGIN_X,
                "y": WORLD_ORIGIN_Y,
                "z": WORLD_ORIGIN_Z,
            },
            "threejs_transform": {
                "X_3js": f"x_m - {WORLD_ORIGIN_X} (East)",
                "Y_3js": "z_m (Up, elevation relative to 1,737.4 km sphere)",
                "Z_3js": f"-(y_m - {WORLD_ORIGIN_Y}) (South; looking down -Y is North-up)",
            },
            "handedness": "right-handed Y-up",
            "front_face_winding": "CCW outward/upward (+Y normal)",
        },
        "uv_convention": {
            "spec": "glTF 2.0 top-left origin",
            "threejs_flip_y": False,
            "u_formula": "(x - mesh_left) / (mesh_right - mesh_left)",
            "v_gltf_formula": "1.0 - (y - mesh_bottom) / (mesh_top - mesh_bottom)",
            "corners": {
                "NW": [0.0, 0.0],
                "NE": [1.0, 0.0],
                "SW": [0.0, 1.0],
                "SE": [1.0, 1.0],
            },
            "note": (
                "trimesh uses OpenGL bottom-left UVs internally and flips v -> 1.0 - v "
                "on GLB export; Three.js GLTFLoader expects texture.flipY = false for north-up PNGs."
            ),
        },
        "material": {
            "name": REGOLITH_MATERIAL_NAME,
            "baseColorFactor": REGOLITH_BASE_COLOR_FACTOR,
            "metallicFactor": REGOLITH_METALLIC_FACTOR,
            "roughnessFactor": REGOLITH_ROUGHNESS_FACTOR,
            "doubleSided": False,
        },
        "meshes": {
            "outer_shell_70km": outer_meta,
            "crater_bowl_60km_lod1": crater_meta,
            "lm7_corridor_chunks": lm7_meta,
        },
        "totals": {
            "file_count": 2 + lm7_meta["tile_count"],
            "total_bytes": total_bytes,
            "total_mb": round(total_bytes / (1024.0 * 1024.0), 4),
            "total_triangles": total_triangles,
            "total_vertices_exported": total_verts_exported,
            "all_checks_passed": all_checks_passed,
        },
    }

    manifest_path = meshes_dir / "meshes_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"[done] Wrote {manifest_path} | {manifest['totals']['file_count']} GLBs, "
        f"{manifest['totals']['total_triangles']:,} tris, "
        f"{manifest['totals']['total_mb']:.2f} MB | all_checks_passed={all_checks_passed}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
