#!/usr/bin/env python3
"""Phase 1B unified grid & overlay texture baker for PRISM-Faustini.

Builds a single floating-origin, true 1:1 MOON_ME South Polar Stereographic
(R = 1,737,400.0 m, zero vertical exaggeration) map pack under
``faustini_map_pack/``:

  1. Clips ``data/processed/faustini_60km_10m.tif`` (6000 x 6000 @ 10.0 m/px,
     bounds [52000, -14000, 112000, 46000]) from ``ldem_85s_10m.lbl`` using a
     low-RAM windowed read and the raw DN * 0.5 scaling convention (NEVER
     adding OFFSET = 1737400.0 to DN), eliminating the 2.13 km LM7 overhang.
     Verifies 100.0% containment of LM7 and all key Faustini landmarks.
  2. Bakes ``grids/outer_70km_20m/`` (elev, slope, meta.json).
  3. Bakes ``grids/crater_60km_10m/`` (elev, slope, aspect, meta.json) and
     ``overlays_25m/`` (2400 x 2400 @ 25.0 m/px: 4 Diviner L3 TBOL epochs,
     3 Diviner PRP triangulated grids inside convex hull only, PSR < 110 K
     mask, DFSAR L-band east/west/union/abs_diff for all 7 bands, coverage
     code).
  4. Bakes ``grids/corridor_lm7_5m/`` (4000 x 4000 @ 5.0 m/px: LM7 DEM,
     slope, toterr, slperr, ldec, resampled DFSAR union + abs_diff + coverage
     code, resampled Diviner PRP + PSR mask, heuristic uncertainty_index_5m,
     meta.json).
  5. Bakes compact WebGL-ready PNG textures under ``textures/`` plus
     ``textures/manifest.json``.

All continuous ``float32`` ``.npy`` files use IEEE ``NaN`` for missing data.
"""

from __future__ import annotations

import argparse
import gc
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
import rasterio
from affine import Affine
from PIL import Image
from pyproj import Transformer
from rasterio.warp import Resampling, reproject
from rasterio.windows import Window, from_bounds
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import Delaunay

matplotlib.use("Agg")

# -----------------------------------------------------------------------------
# Canonical project constants (MOON_ME South Polar Stereographic, 1:1 meters)
# -----------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent

MOON_RADIUS_M = 1737400.0
MOON_SPS_PROJ4 = (
    "+proj=stere +lat_0=-90 +lat_ts=-90 +lon_0=0 "
    "+x_0=0 +y_0=0 +R=1737400 +units=m +no_defs"
)
LONLAT_MOON_PROJ4 = "+proj=longlat +R=1737400 +no_defs"

# Single shared floating origin across all Phase 1B & Phase 2 outputs
WORLD_ORIGIN_X = 82000.0
WORLD_ORIGIN_Y = 14000.0

# Expanded 60 km x 60 km crater grid eliminating the 2.13 km LM7 overhang
CLIP_60KM_BOUNDS = (52000.0, -14000.0, 112000.0, 46000.0)  # (left, bottom, right, top)
CLIP_60KM_RES_M = 10.0
CLIP_60KM_SHAPE = (6000, 6000)

OVERLAY_25M_RES_M = 25.0
OVERLAY_25M_SHAPE = (2400, 2400)

LM7_BOUNDS = (54000.0, -10000.0, 74000.0, 10000.0)
LM7_RES_M = 5.0
LM7_SHAPE = (4000, 4000)

# PDS3 LOLA & Diviner scaling constants
LOLA_SCALE_M_PER_DN = 0.5
LOLA_MISSING_DN = -32768
DIVINER_TBOL_SCALE_K_PER_DN = 0.02
DIVINER_TBOL_MISSING_DN = -32768
DIVINER_PRP_FILL = -999.0
PSR_TEMP_THRESHOLD_K = 110.0

# GeoTIFF nodata tag for newly written GeoTIFF (float32 .npy outputs ALWAYS use NaN)
GTIFF_NODATA = -9999.0

DFSAR_BANDS = ("cpr", "serd", "t_ratio", "odd", "even", "volume", "helix")
DFSAR_5M_DIFF_BANDS = ("cpr", "serd", "t_ratio")

# Extracted DFSAR filename tokens per band
DFSAR_RAW_TOKEN: dict[str, str] = {
    "cpr": "cpr",
    "serd": "srd",
    "t_ratio": "trt",
    "odd": "odd",
    "even": "evn",
    "volume": "vol",
    "helix": "hlx",
}

DIVINER_TBOL_EPOCHS = (
    ("20160111d", "dgdr_tbol_avg_pols_20160111d_240_img.lbl"),
    ("20160416n", "dgdr_tbol_avg_pols_20160416n_240_img.lbl"),
    ("20160623n", "dgdr_tbol_avg_pols_20160623n_240_img.lbl"),
    ("20160926d", "dgdr_tbol_avg_pols_20160926d_240_img.lbl"),
)

# Verification landmarks (lat_deg, lon_east_deg, optional radius_m)
LANDMARKS = {
    "faustini_center": (-87.2, 80.0, 0.0),
    "stage7_ref": (-87.2, 84.3, 0.0),
    "malinkin": (-87.22, 76.84, 0.0),
    "f2": (-87.39, 82.31, 550.0),
}


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def make_transform(bounds: tuple[float, float, float, float], res_m: float) -> Affine:
    left, _bottom, _right, top = bounds
    return Affine(res_m, 0.0, left, 0.0, -res_m, top)


def local_bounds(bounds: tuple[float, float, float, float]) -> dict[str, float]:
    left, bottom, right, top = bounds
    return {
        "left": left - WORLD_ORIGIN_X,
        "bottom": bottom - WORLD_ORIGIN_Y,
        "right": right - WORLD_ORIGIN_X,
        "top": top - WORLD_ORIGIN_Y,
    }


def bounds_dict(bounds: tuple[float, float, float, float]) -> dict[str, float]:
    left, bottom, right, top = bounds
    return {"left": left, "bottom": bottom, "right": right, "top": top}


def array_stats(arr: np.ndarray) -> dict[str, Any]:
    valid = np.isfinite(arr)
    n_total = int(arr.size)
    n_valid = int(valid.sum())
    stats: dict[str, Any] = {
        "shape": [int(s) for s in arr.shape],
        "dtype": str(arr.dtype),
        "valid_count": n_valid,
        "total_count": n_total,
        "valid_pct": round(100.0 * n_valid / n_total, 3) if n_total else 0.0,
    }
    if n_valid > 0:
        vals = arr[valid]
        stats.update(
            {
                "min": float(np.min(vals)),
                "p05": float(np.percentile(vals, 5)),
                "median": float(np.median(vals)),
                "mean": float(np.mean(vals)),
                "p95": float(np.percentile(vals, 95)),
                "max": float(np.max(vals)),
            }
        )
    else:
        stats.update({"min": None, "p05": None, "median": None, "mean": None, "p95": None, "max": None})
    return stats


def mask_stats_u8(arr: np.ndarray, codes: tuple[int, ...]) -> dict[str, Any]:
    n_total = int(arr.size)
    counts = {str(c): int((arr == c).sum()) for c in codes}
    pcts = {str(c): round(100.0 * counts[str(c)] / n_total, 3) if n_total else 0.0 for c in codes}
    return {"shape": [int(s) for s in arr.shape], "dtype": str(arr.dtype), "counts": counts, "pcts": pcts}


def save_npy(path: Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, arr)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def to_float32_nan(arr: np.ndarray, nodata: Any) -> np.ndarray:
    out = arr.astype(np.float32, copy=True)
    if nodata is not None:
        if isinstance(nodata, (float, np.floating)) and np.isnan(nodata):
            pass
        else:
            out[out == np.float32(nodata)] = np.nan
    out[~np.isfinite(out)] = np.nan
    return out


def compute_horn_gradients(
    elev: np.ndarray, dx: float, dy: float
) -> tuple[np.ndarray, np.ndarray]:
    """Compute true 1:1 eastward (dz_dx) and northward (dz_dy_north) gradients.

    Uses Horn's 3x3 weighted finite-difference kernel on a north-up grid
    (row index increases southward, col index increases eastward), with edge
    replication on the outer 1-pixel frame. Pixels whose center is NaN or
    that lack finite 3x3 stencil neighbors fall back to axial central/one-sided
    differences where possible, otherwise NaN.
    """
    h, w = elev.shape
    z = elev.astype(np.float64, copy=False)
    padded = np.pad(z, 1, mode="edge")

    a = padded[0:h, 0:w]
    b = padded[0:h, 1 : w + 1]
    c = padded[0:h, 2 : w + 2]
    d = padded[1 : h + 1, 0:w]
    e = padded[1 : h + 1, 1 : w + 1]
    f = padded[1 : h + 1, 2 : w + 2]
    g = padded[2 : h + 2, 0:w]
    hh = padded[2 : h + 2, 1 : w + 1]
    i = padded[2 : h + 2, 2 : w + 2]

    dz_dx = ((c + 2.0 * f + i) - (a + 2.0 * d + g)) / (8.0 * dx)
    dz_dy_north = ((a + 2.0 * b + c) - (g + 2.0 * hh + i)) / (8.0 * dy)

    # Fallback on interior NaN-adjacent valid pixels using axial differences
    center_ok = np.isfinite(e)
    horn_bad = center_ok & (~np.isfinite(dz_dx) | ~np.isfinite(dz_dy_north))
    if np.any(horn_bad):
        west = d[horn_bad]
        east = f[horn_bad]
        north = b[horn_bad]
        south = hh[horn_bad]
        ctr = e[horn_bad]

        gx = np.full(ctr.shape, np.nan, dtype=np.float64)
        both_x = np.isfinite(east) & np.isfinite(west)
        only_e = np.isfinite(east) & ~np.isfinite(west)
        only_w = ~np.isfinite(east) & np.isfinite(west)
        gx[both_x] = (east[both_x] - west[both_x]) / (2.0 * dx)
        gx[only_e] = (east[only_e] - ctr[only_e]) / dx
        gx[only_w] = (ctr[only_w] - west[only_w]) / dx

        gy = np.full(ctr.shape, np.nan, dtype=np.float64)
        both_y = np.isfinite(north) & np.isfinite(south)
        only_n = np.isfinite(north) & ~np.isfinite(south)
        only_s = ~np.isfinite(north) & np.isfinite(south)
        gy[both_y] = (north[both_y] - south[both_y]) / (2.0 * dy)
        gy[only_n] = (north[only_n] - ctr[only_n]) / dy
        gy[only_s] = (ctr[only_s] - south[only_s]) / dy

        dz_dx[horn_bad] = gx
        dz_dy_north[horn_bad] = gy

    dz_dx[~center_ok] = np.nan
    dz_dy_north[~center_ok] = np.nan
    return dz_dx.astype(np.float32), dz_dy_north.astype(np.float32)


def compute_slope_and_aspect(
    elev: np.ndarray, dx: float, dy: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return (slope_deg, aspect_deg) float32; aspect is compass [0, 360) downhill."""
    dz_dx, dz_dy_north = compute_horn_gradients(elev, dx, dy)
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy_north))
    slope_deg = np.degrees(slope_rad).astype(np.float32)

    # Downhill vector in (East, North) is (-dz_dx, -dz_dy_north).
    # Compass azimuth clockwise from North=0: atan2(East, North) mod 360.
    aspect_deg = (np.degrees(np.arctan2(-dz_dx, -dz_dy_north)) % 360.0).astype(np.float32)
    invalid = ~np.isfinite(slope_deg)
    aspect_deg[invalid] = np.nan
    return slope_deg, aspect_deg


def reproject_array(
    src_arr: np.ndarray,
    src_transform: Affine,
    src_crs: Any,
    dst_shape: tuple[int, int],
    dst_transform: Affine,
    dst_crs: Any,
    resampling: Resampling,
    src_nodata: Any = np.nan,
    dst_nodata: Any = np.nan,
) -> np.ndarray:
    dst = np.full(dst_shape, dst_nodata, dtype=np.float32 if np.issubdtype(src_arr.dtype, np.floating) else src_arr.dtype)
    reproject(
        source=src_arr,
        destination=dst,
        src_transform=src_transform,
        src_crs=src_crs,
        src_nodata=src_nodata,
        dst_transform=dst_transform,
        dst_crs=dst_crs,
        dst_nodata=dst_nodata,
        resampling=resampling,
        num_threads=2,
    )
    return dst


def read_padded_window_as_float32(
    path: Path,
    target_bounds: tuple[float, float, float, float],
    pad_m: float,
    scale: float = 1.0,
    missing_const: float | None = None,
) -> tuple[np.ndarray, Affine, Any]:
    """Low-RAM windowed read of a potentially huge raster covering target_bounds + pad_m."""
    left, bottom, right, top = target_bounds
    with rasterio.open(path) as src:
        win = from_bounds(
            left - pad_m,
            bottom - pad_m,
            right + pad_m,
            top + pad_m,
            transform=src.transform,
        )
        # Snap to integer pixel bounds and clamp to dataset dimensions
        col0 = max(0, int(math.floor(win.col_off)))
        row0 = max(0, int(math.floor(win.row_off)))
        col1 = min(src.width, int(math.ceil(win.col_off + win.width)))
        row1 = min(src.height, int(math.ceil(win.row_off + win.height)))
        if col1 <= col0 or row1 <= row0:
            raise RuntimeError(f"Target bounds {target_bounds} do not intersect {path}")
        int_win = Window(col0, row0, col1 - col0, row1 - row0)
        raw = src.read(1, window=int_win, masked=False)
        wt = src.window_transform(int_win)
        crs = src.crs
        src_nodata = src.nodata

    out = raw.astype(np.float32)
    invalid = ~np.isfinite(out)
    if missing_const is not None:
        invalid |= raw == missing_const
    if src_nodata is not None and not (isinstance(src_nodata, (float, np.floating)) and np.isnan(src_nodata)):
        invalid |= raw == src_nodata
    if scale != 1.0:
        out *= np.float32(scale)
    out[invalid] = np.nan
    return out, wt, crs


def find_raw_dfsar_tif(extracted_root: Path, look: str, band: str) -> Path:
    token = DFSAR_RAW_TOKEN[band]
    look_tag = f"sp{look}"  # "speast" or "spwest"
    candidates = sorted(
        p
        for p in extracted_root.rglob("*.tif")
        if look_tag in p.name.lower() and f"_d_{token}_" in p.name.lower()
    )
    if not candidates:
        raise FileNotFoundError(f"Could not find raw DFSAR tif for look={look} band={band} under {extracted_root}")
    if len(candidates) > 1:
        raise RuntimeError(f"Ambiguous raw DFSAR tifs for look={look} band={band}: {candidates}")
    return candidates[0]


def find_aligned_5m_tif(folder: Path, band: str) -> Path:
    matches = sorted(folder.glob(f"*_{band}_*.tif"))
    if not matches:
        raise FileNotFoundError(f"Could not find aligned 5m DFSAR tif for band={band} under {folder}")
    if len(matches) > 1:
        raise RuntimeError(f"Ambiguous aligned 5m DFSAR tifs for band={band}: {matches}")
    return matches[0]


def verify_containment(bounds: tuple[float, float, float, float]) -> dict[str, Any]:
    left, bottom, right, top = bounds
    lm_l, lm_b, lm_r, lm_t = LM7_BOUNDS
    lm7_inside = (lm_l >= left) and (lm_b >= bottom) and (lm_r <= right) and (lm_t <= top)

    tr = Transformer.from_crs(LONLAT_MOON_PROJ4, MOON_SPS_PROJ4, always_xy=True)
    lm_checks: dict[str, Any] = {}
    for name, (lat, lon, rad_m) in LANDMARKS.items():
        x, y = tr.transform(lon, lat)
        inside_pt = (left <= x <= right) and (bottom <= y <= top)
        inside_circle = (
            (left <= x - rad_m)
            and (x + rad_m <= right)
            and (bottom <= y - rad_m)
            and (y + rad_m <= top)
        )
        lm_checks[name] = {
            "lat_deg": lat,
            "lon_east_deg": lon,
            "radius_m": rad_m,
            "x_m": round(float(x), 3),
            "y_m": round(float(y), 3),
            "x_local_m": round(float(x - WORLD_ORIGIN_X), 3),
            "y_local_m": round(float(y - WORLD_ORIGIN_Y), 3),
            "contained": bool(inside_pt and inside_circle),
        }

    all_ok = bool(lm7_inside and all(v["contained"] for v in lm_checks.values()))
    return {
        "lm7_corridor": {
            "bounds": bounds_dict(LM7_BOUNDS),
            "margins_m": {
                "west": lm_l - left,
                "south": lm_b - bottom,
                "east": right - lm_r,
                "north": top - lm_t,
            },
            "contained_100pct": bool(lm7_inside),
        },
        "landmarks": lm_checks,
        "all_contained": all_ok,
    }


# -----------------------------------------------------------------------------
# Texture rendering helpers
# -----------------------------------------------------------------------------
def save_rgb_png(path: Path, rgb_u8: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb_u8, mode="RGB").save(path, format="PNG", optimize=True)


def save_rgba_png(path: Path, rgba_u8: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba_u8, mode="RGBA").save(path, format="PNG", optimize=True)


def render_colormap_rgba(
    arr: np.ndarray,
    cmap_name: str,
    vmin: float | None = None,
    vmax: float | None = None,
    transparent_nodata: bool = True,
    bg_rgb: tuple[int, int, int] = (0, 0, 0),
) -> tuple[np.ndarray, float, float]:
    valid = np.isfinite(arr)
    if vmin is None or vmax is None:
        if np.any(valid):
            lo, hi = np.percentile(arr[valid], [2.0, 98.0])
            vmin = float(lo) if vmin is None else vmin
            vmax = float(hi) if vmax is None else vmax
        else:
            vmin, vmax = 0.0, 1.0
    if vmax <= vmin:
        vmax = vmin + 1e-6

    norm = np.clip((arr - vmin) / (vmax - vmin), 0.0, 1.0)
    norm = np.where(valid, norm, 0.0)
    cmap = matplotlib.colormaps[cmap_name]
    rgba = (cmap(norm) * 255.0).round().astype(np.uint8)
    if transparent_nodata:
        rgba[~valid, 3] = 0
    else:
        rgba[~valid, 0] = bg_rgb[0]
        rgba[~valid, 1] = bg_rgb[1]
        rgba[~valid, 2] = bg_rgb[2]
        rgba[~valid, 3] = 255
    return rgba, float(vmin), float(vmax)


def render_hillshade_rgb(
    elev: np.ndarray, dx: float, dy: float, az_deg: float = 315.0, alt_deg: float = 30.0
) -> np.ndarray:
    """True 1:1 Lambertian hillshade (zero vertical exaggeration)."""
    dz_dx, dz_dy_north = compute_horn_gradients(elev, dx, dy)
    valid = np.isfinite(dz_dx) & np.isfinite(dz_dy_north)

    # Unit surface normal in (East, North, Up)
    nx = -dz_dx
    ny = -dz_dy_north
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    az_rad = math.radians(az_deg)
    alt_rad = math.radians(alt_deg)
    lx = math.cos(alt_rad) * math.sin(az_rad)
    ly = math.cos(alt_rad) * math.cos(az_rad)
    lz = math.sin(alt_rad)

    shade = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    shade = np.where(valid, shade, 0.0)
    gray = (shade * 255.0).round().astype(np.uint8)
    return np.stack([gray, gray, gray], axis=-1)


def render_normal_map_rgb(elev: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Tangent-space OpenGL/Three.js normal map (+X East, +Y North, +Z Up)."""
    dz_dx, dz_dy_north = compute_horn_gradients(elev, dx, dy)
    valid = np.isfinite(dz_dx) & np.isfinite(dz_dy_north)

    nx = -dz_dx
    ny = -dz_dy_north
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx = np.where(valid, nx * inv_len, 0.0)
    ny = np.where(valid, ny * inv_len, 0.0)
    nz = np.where(valid, nz * inv_len, 1.0)

    r = np.clip((nx * 0.5 + 0.5) * 255.0, 0.0, 255.0).round().astype(np.uint8)
    g = np.clip((ny * 0.5 + 0.5) * 255.0, 0.0, 255.0).round().astype(np.uint8)
    b = np.clip((nz * 0.5 + 0.5) * 255.0, 0.0, 255.0).round().astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def resample_to_size(
    arr: np.ndarray,
    bounds: tuple[float, float, float, float],
    out_size: int,
    resampling: Resampling = Resampling.average,
) -> tuple[np.ndarray, float]:
    left, bottom, right, top = bounds
    src_h, src_w = arr.shape
    src_t = Affine((right - left) / src_w, 0.0, left, 0.0, -(top - bottom) / src_h, top)
    dst_res = (right - left) / out_size
    dst_t = Affine(dst_res, 0.0, left, 0.0, -dst_res, top)
    out = reproject_array(
        arr.astype(np.float32, copy=False),
        src_t,
        MOON_SPS_PROJ4,
        (out_size, out_size),
        dst_t,
        MOON_SPS_PROJ4,
        resampling=resampling,
        src_nodata=np.nan,
        dst_nodata=np.nan,
    )
    return out, float(dst_res)


# -----------------------------------------------------------------------------
# Pipeline stages
# -----------------------------------------------------------------------------
def clip_faustini_60km_tif(lola_lbl: Path, out_tif: Path) -> tuple[np.ndarray, Affine, dict[str, Any]]:
    """Clip 6000x6000 @ 10m/px GeoTIFF from ldem_85s_10m.lbl using raw DN * 0.5."""
    print("\n[1/5] Clipping faustini_60km_10m.tif from ldem_85s_10m.lbl ...")
    containment = verify_containment(CLIP_60KM_BOUNDS)
    if not containment["all_contained"]:
        raise RuntimeError(f"60km clip box failed containment check: {json.dumps(containment, indent=2)}")

    left, bottom, right, top = CLIP_60KM_BOUNDS
    with rasterio.open(lola_lbl) as src:
        scale = src.scales[0] if src.scales else LOLA_SCALE_M_PER_DN
        if abs(scale - LOLA_SCALE_M_PER_DN) > 1e-9:
            raise RuntimeError(f"Unexpected LOLA scale {scale} in {lola_lbl} (expected {LOLA_SCALE_M_PER_DN})")

        win = from_bounds(left, bottom, right, top, transform=src.transform)
        # Ensure exact integer window alignment (zero sub-pixel shift)
        col_off = round(win.col_off)
        row_off = round(win.row_off)
        width = round(win.width)
        height = round(win.height)
        if abs(win.col_off - col_off) > 1e-6 or abs(win.row_off - row_off) > 1e-6:
            raise RuntimeError(f"Non-integer window offset on {lola_lbl}: {win}")
        if (height, width) != CLIP_60KM_SHAPE:
            raise RuntimeError(f"Unexpected clipped shape {(height, width)} (expected {CLIP_60KM_SHAPE})")

        int_win = Window(col_off, row_off, width, height)
        # CRITICAL: masked=False, NEVER add OFFSET = 1737400.0 to DN!
        raw = src.read(1, window=int_win, masked=False)
        wt = src.window_transform(int_win)
        crs = src.crs

    missing_mask = raw == LOLA_MISSING_DN
    n_missing = int(missing_mask.sum())
    elev = raw.astype(np.float32) * np.float32(LOLA_SCALE_M_PER_DN)
    elev[missing_mask] = np.nan

    # Write GeoTIFF using -9999.0 nodata (consistent with faustini_70km_20m.tif)
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    tif_data = np.where(np.isfinite(elev), elev, np.float32(GTIFF_NODATA)).astype(np.float32)
    profile = {
        "driver": "GTiff",
        "height": CLIP_60KM_SHAPE[0],
        "width": CLIP_60KM_SHAPE[1],
        "count": 1,
        "dtype": "float32",
        "crs": crs,
        "transform": wt,
        "nodata": GTIFF_NODATA,
        "compress": "deflate",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
        "predictor": 3,
    }
    with rasterio.open(out_tif, "w", **profile) as dst:
        dst.write(tif_data, 1)
    del tif_data

    stats = array_stats(elev)
    print(
        f"  Wrote {out_tif.name}: {elev.shape}, missing_dn(-32768)={n_missing}, "
        f"elev min/med/max = {stats['min']:.2f} / {stats['median']:.2f} / {stats['max']:.2f} m"
    )
    print(
        f"  LM7 contained 100.0%: {containment['lm7_corridor']['contained_100pct']} "
        f"(margins m: {containment['lm7_corridor']['margins_m']})"
    )
    for k, v in containment["landmarks"].items():
        print(f"  Landmark {k:16s}: contained={v['contained']} ({v['x_m']:.1f}, {v['y_m']:.1f})")

    return elev, wt, containment


def bake_outer_70km_20m(src_tif: Path, out_dir: Path) -> None:
    print("\n[2/5] Baking grids/outer_70km_20m/ ...")
    out_dir.mkdir(parents=True, exist_ok=True)
    with rasterio.open(src_tif) as src:
        raw = src.read(1, masked=False)
        elev = to_float32_nan(raw, src.nodata)
        bounds = (src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top)
        res_x, res_y = float(abs(src.res[0])), float(abs(src.res[1]))
        transform = src.transform
        crs_proj4 = src.crs.to_proj4() if src.crs else MOON_SPS_PROJ4

    slope_deg, _ = compute_slope_and_aspect(elev, res_x, res_y)
    save_npy(out_dir / "elev_20m.npy", elev)
    save_npy(out_dir / "slope_deg_20m.npy", slope_deg)

    e_stats = array_stats(elev)
    s_stats = array_stats(slope_deg)
    meta = {
        "grid_name": "outer_70km_20m",
        "source_raster": str(src_tif.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "crs_proj4": crs_proj4,
        "moon_radius_m": MOON_RADIUS_M,
        "world_origin_m": {"x": WORLD_ORIGIN_X, "y": WORLD_ORIGIN_Y},
        "bounds_m": bounds_dict(bounds),
        "bounds_local_m": local_bounds(bounds),
        "resolution_m": [res_x, res_y],
        "shape_hw": [int(elev.shape[0]), int(elev.shape[1])],
        "transform": list(transform)[:6],
        "nodata_convention": {"float32_npy": "IEEE NaN"},
        "vertical_datum": "meters relative to 1,737,400.0 m reference sphere (DN * 0.5, no OFFSET added)",
        "vertical_exaggeration": 1.0,
        "slope_method": "Horn 3x3 finite difference using exact pixel spacing (true 1:1)",
        "layers": {
            "elev_20m.npy": e_stats,
            "slope_deg_20m.npy": s_stats,
        },
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_json(out_dir / "meta.json", meta)
    print(
        f"  elev_20m: {e_stats['min']:.2f} / {e_stats['median']:.2f} / {e_stats['max']:.2f} m | "
        f"slope_deg_20m: med={s_stats['median']:.2f} deg, p95={s_stats['p95']:.2f} deg"
    )
    del elev, slope_deg
    gc.collect()


def bake_diviner_prp_25m(
    prp_csv: Path,
    dst_shape: tuple[int, int],
    dst_transform: Affine,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Triangulate real Diviner PRP triangles once; interpolate inside convex hull ONLY."""
    print("  Triangulating Diviner PRP CSV (no extrapolation outside convex hull) ...")
    df = pd.read_csv(prp_csv)
    pts = df[["x_m", "y_m"]].to_numpy(dtype=np.float64)
    temp_avg_vals = df["temp_avg"].to_numpy(dtype=np.float64, copy=True)
    temp_max_vals = df["temp_max"].to_numpy(dtype=np.float64, copy=True)
    ice_depth_vals = df["ice_depth"].to_numpy(dtype=np.float64, copy=True)

    # Mask explicit fill sentinel (-999.0) and non-finite values -> NaN
    temp_avg_vals[~np.isfinite(temp_avg_vals) | (temp_avg_vals <= DIVINER_PRP_FILL)] = np.nan
    temp_max_vals[~np.isfinite(temp_max_vals) | (temp_max_vals <= DIVINER_PRP_FILL)] = np.nan
    ice_depth_vals[~np.isfinite(ice_depth_vals) | (ice_depth_vals <= DIVINER_PRP_FILL)] = np.nan

    tri = Delaunay(pts)
    h, w = dst_shape
    xs = dst_transform.c + (np.arange(w, dtype=np.float64) + 0.5) * dst_transform.a
    ys = dst_transform.f + (np.arange(h, dtype=np.float64) + 0.5) * dst_transform.e
    grid_x, grid_y = np.meshgrid(xs, ys)

    # Keeping NaNs inside the shared triangulation prevents false interpolation
    # across warm sunlit triangles where ice_depth is undefined.
    tavg_grid = LinearNDInterpolator(tri, temp_avg_vals, fill_value=np.nan)(grid_x, grid_y).astype(np.float32)
    tmax_grid = LinearNDInterpolator(tri, temp_max_vals, fill_value=np.nan)(grid_x, grid_y).astype(np.float32)
    ice_grid = LinearNDInterpolator(tri, ice_depth_vals, fill_value=np.nan)(grid_x, grid_y).astype(np.float32)

    psr_mask = np.full(dst_shape, 255, dtype=np.uint8)
    valid_t = np.isfinite(tavg_grid)
    psr_mask[valid_t] = (tavg_grid[valid_t] < PSR_TEMP_THRESHOLD_K).astype(np.uint8)

    info = {
        "source_csv": str(prp_csv.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "source_triangles": int(len(df)),
        "source_finite_counts": {
            "temp_avg": int(np.isfinite(temp_avg_vals).sum()),
            "temp_max": int(np.isfinite(temp_max_vals).sum()),
            "ice_depth": int(np.isfinite(ice_depth_vals).sum()),
        },
        "interpolation_method": (
            "scipy.spatial.Delaunay + LinearNDInterpolator strictly inside data convex hull "
            "(no extrapolation; NaN vertices preserved to avoid interpolating ice across warm gaps)"
        ),
        "native_resolution_note": (
            "Diviner PRP points are ~400-500 m native triangle spacing interpolated onto 25.0 m/px grid; "
            "NOT native 25 m thermal imagery."
        ),
    }
    return tavg_grid, tmax_grid, ice_grid, psr_mask, info


def bake_crater_60km_10m(
    elev_10m: np.ndarray,
    transform_10m: Affine,
    containment: dict[str, Any],
    out_dir: Path,
    diviner_l3_dir: Path,
    prp_csv: Path,
    dfsar_extracted_dir: Path,
    textures_dir: Path,
    tex_manifest: dict[str, Any],
) -> None:
    print("\n[3/5] Baking grids/crater_60km_10m/ and overlays_25m/ ...")
    out_dir.mkdir(parents=True, exist_ok=True)
    ov_dir = out_dir / "overlays_25m"
    ov_dir.mkdir(parents=True, exist_ok=True)

    slope_deg, aspect_deg = compute_slope_and_aspect(elev_10m, CLIP_60KM_RES_M, CLIP_60KM_RES_M)
    save_npy(out_dir / "elev_10m.npy", elev_10m)
    save_npy(out_dir / "slope_deg_10m.npy", slope_deg)
    save_npy(out_dir / "aspect_deg_10m.npy", aspect_deg)

    layer_stats: dict[str, Any] = {
        "elev_10m.npy": array_stats(elev_10m),
        "slope_deg_10m.npy": array_stats(slope_deg),
        "aspect_deg_10m.npy": array_stats(aspect_deg),
    }
    print(
        f"  elev_10m: {layer_stats['elev_10m.npy']['min']:.2f} / "
        f"{layer_stats['elev_10m.npy']['median']:.2f} / {layer_stats['elev_10m.npy']['max']:.2f} m"
    )
    del slope_deg, aspect_deg
    gc.collect()

    # Compact 2048x2048 terrain textures directly from the 60 km elevation grid
    print("  Rendering crater_60km 2048x2048 WebGL textures ...")
    elev_2k, res_2k = resample_to_size(elev_10m, CLIP_60KM_BOUNDS, 2048, Resampling.average)
    slope_2k, _ = compute_slope_and_aspect(elev_2k, res_2k, res_2k)

    rgba_e, vmin_e, vmax_e = render_colormap_rgba(elev_2k, "cividis", transparent_nodata=False)
    save_rgb_png(textures_dir / "crater_60km_elev.png", rgba_e[:, :, :3])
    tex_manifest["textures"]["crater_60km_elev.png"] = {
        "size": [2048, 2048], "mode": "RGB", "cmap": "cividis", "vmin": vmin_e, "vmax": vmax_e,
        "source": "grids/crater_60km_10m/elev_10m.npy", "unit": "m",
    }

    rgba_s, vmin_s, vmax_s = render_colormap_rgba(slope_2k, "inferno", vmin=0.0, vmax=45.0, transparent_nodata=False)
    save_rgb_png(textures_dir / "crater_60km_slope.png", rgba_s[:, :, :3])
    tex_manifest["textures"]["crater_60km_slope.png"] = {
        "size": [2048, 2048], "mode": "RGB", "cmap": "inferno", "vmin": vmin_s, "vmax": vmax_s,
        "source": "grids/crater_60km_10m/slope_deg_10m.npy", "unit": "deg",
    }

    hs_2k = render_hillshade_rgb(elev_2k, res_2k, res_2k, az_deg=315.0, alt_deg=30.0)
    save_rgb_png(textures_dir / "crater_60km_hillshade.png", hs_2k)
    tex_manifest["textures"]["crater_60km_hillshade.png"] = {
        "size": [2048, 2048], "mode": "RGB", "azimuth_deg": 315.0, "altitude_deg": 30.0,
        "source": "grids/crater_60km_10m/elev_10m.npy", "vertical_exaggeration": 1.0,
    }

    nrm_2k = render_normal_map_rgb(elev_2k, res_2k, res_2k)
    save_rgb_png(textures_dir / "crater_60km_normal.png", nrm_2k)
    tex_manifest["textures"]["crater_60km_normal.png"] = {
        "size": [2048, 2048], "mode": "RGB", "convention": "OpenGL tangent-space (+X East, +Y North, +Z Up)",
        "source": "grids/crater_60km_10m/elev_10m.npy", "spacing_m": res_2k, "vertical_exaggeration": 1.0,
    }
    del elev_2k, slope_2k, rgba_e, rgba_s, hs_2k, nrm_2k
    gc.collect()

    # Overlays @ exact 25.0 m/px (2400 x 2400)
    ov_transform = make_transform(CLIP_60KM_BOUNDS, OVERLAY_25M_RES_M)
    ov_stats: dict[str, Any] = {}

    # 1) Diviner L3 TBOL (4 seasonal epochs, native 240 m/px bilinearly reprojected to 25 m/px)
    print("  Reprojecting 4 Diviner L3 TBOL epochs (native 240 m/px -> 25 m/px) ...")
    for epoch, fname in DIVINER_TBOL_EPOCHS:
        lbl_path = diviner_l3_dir / fname
        with rasterio.open(lbl_path) as s_chk:
            scale = s_chk.scales[0] if s_chk.scales else DIVINER_TBOL_SCALE_K_PER_DN
            if abs(scale - DIVINER_TBOL_SCALE_K_PER_DN) > 1e-9:
                raise RuntimeError(f"Unexpected Diviner scale {scale} in {lbl_path}")
        src_arr, src_t, src_crs = read_padded_window_as_float32(
            lbl_path,
            CLIP_60KM_BOUNDS,
            pad_m=2000.0,
            scale=DIVINER_TBOL_SCALE_K_PER_DN,
            missing_const=DIVINER_TBOL_MISSING_DN,
        )
        dst_arr = reproject_array(
            src_arr,
            src_t,
            src_crs,
            OVERLAY_25M_SHAPE,
            ov_transform,
            MOON_SPS_PROJ4,
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        out_name = f"diviner_tbol_{epoch}.npy"
        save_npy(ov_dir / out_name, dst_arr)
        ov_stats[out_name] = array_stats(dst_arr)
        print(
            f"    {out_name}: min/med/max = "
            f"{ov_stats[out_name]['min']:.2f} / {ov_stats[out_name]['median']:.2f} / {ov_stats[out_name]['max']:.2f} K"
        )
        del src_arr, dst_arr

    # 2) Diviner PRP (triangulated inside convex hull only)
    tavg_25, tmax_25, ice_25, psr_25, prp_info = bake_diviner_prp_25m(prp_csv, OVERLAY_25M_SHAPE, ov_transform)
    save_npy(ov_dir / "diviner_prp_temp_avg.npy", tavg_25)
    save_npy(ov_dir / "diviner_prp_temp_max.npy", tmax_25)
    save_npy(ov_dir / "diviner_prp_ice_depth.npy", ice_25)
    save_npy(ov_dir / "psr_cold_mask_110k.npy", psr_25)
    ov_stats["diviner_prp_temp_avg.npy"] = array_stats(tavg_25)
    ov_stats["diviner_prp_temp_max.npy"] = array_stats(tmax_25)
    ov_stats["diviner_prp_ice_depth.npy"] = array_stats(ice_25)
    ov_stats["psr_cold_mask_110k.npy"] = mask_stats_u8(psr_25, (0, 1, 255))
    print(
        f"    diviner_prp_temp_avg: valid={ov_stats['diviner_prp_temp_avg.npy']['valid_pct']:.2f}%, "
        f"PSR<110K={ov_stats['psr_cold_mask_110k.npy']['pcts']['1']:.2f}%"
    )

    # Render 1024x1024 Diviner textures
    tavg_1k, _ = resample_to_size(tavg_25, CLIP_60KM_BOUNDS, 1024, Resampling.bilinear)
    rgba_t, vmin_t, vmax_t = render_colormap_rgba(tavg_1k, "magma", vmin=40.0, vmax=200.0, transparent_nodata=True)
    save_rgba_png(textures_dir / "crater_60km_temp_avg.png", rgba_t)
    tex_manifest["textures"]["crater_60km_temp_avg.png"] = {
        "size": [1024, 1024], "mode": "RGBA", "cmap": "magma", "vmin": vmin_t, "vmax": vmax_t,
        "source": "grids/crater_60km_10m/overlays_25m/diviner_prp_temp_avg.npy", "unit": "K",
    }

    # Transparent RGBA PSR overlay (< 110 K)
    psr_1k_f = np.where(psr_25 == 255, np.nan, psr_25.astype(np.float32))
    psr_1k, _ = resample_to_size(psr_1k_f, CLIP_60KM_BOUNDS, 1024, Resampling.nearest)
    psr_rgba = np.zeros((1024, 1024, 4), dtype=np.uint8)
    cold = np.isfinite(psr_1k) & (psr_1k >= 0.5)
    psr_rgba[cold] = (56, 189, 248, 175)
    save_rgba_png(textures_dir / "crater_60km_psr_110k.png", psr_rgba)
    tex_manifest["textures"]["crater_60km_psr_110k.png"] = {
        "size": [1024, 1024], "mode": "RGBA", "color_rgba": [56, 189, 248, 175],
        "condition": f"temp_avg < {PSR_TEMP_THRESHOLD_K} K",
        "source": "grids/crater_60km_10m/overlays_25m/psr_cold_mask_110k.npy",
    }
    del tavg_25, tmax_25, ice_25, psr_25, tavg_1k, rgba_t, psr_1k_f, psr_1k, psr_rgba
    gc.collect()

    # 3) DFSAR L-band full-pol east/west/union/abs_diff (native 25 m/px)
    print("  Reprojecting DFSAR L-band full-pol (7 bands x east/west/union/abs_diff @ 25 m/px) ...")
    for band in DFSAR_BANDS:
        east_path = find_raw_dfsar_tif(dfsar_extracted_dir, "east", band)
        west_path = find_raw_dfsar_tif(dfsar_extracted_dir, "west", band)

        e_src, e_t, e_crs = read_padded_window_as_float32(east_path, CLIP_60KM_BOUNDS, pad_m=500.0)
        east_25 = reproject_array(
            e_src, e_t, e_crs, OVERLAY_25M_SHAPE, ov_transform, MOON_SPS_PROJ4,
            resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan,
        )
        del e_src

        w_src, w_t, w_crs = read_padded_window_as_float32(west_path, CLIP_60KM_BOUNDS, pad_m=500.0)
        west_25 = reproject_array(
            w_src, w_t, w_crs, OVERLAY_25M_SHAPE, ov_transform, MOON_SPS_PROJ4,
            resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan,
        )
        del w_src

        em = np.isfinite(east_25)
        wm = np.isfinite(west_25)
        both = em & wm

        union_25 = np.full(OVERLAY_25M_SHAPE, np.nan, dtype=np.float32)
        union_25[em & ~wm] = east_25[em & ~wm]
        union_25[~em & wm] = west_25[~em & wm]
        union_25[both] = 0.5 * (east_25[both] + west_25[both])

        diff_25 = np.full(OVERLAY_25M_SHAPE, np.nan, dtype=np.float32)
        diff_25[both] = np.abs(east_25[both] - west_25[both])

        save_npy(ov_dir / f"dfsar_east_{band}.npy", east_25)
        save_npy(ov_dir / f"dfsar_west_{band}.npy", west_25)
        save_npy(ov_dir / f"dfsar_union_{band}.npy", union_25)
        save_npy(ov_dir / f"dfsar_abs_diff_{band}.npy", diff_25)

        ov_stats[f"dfsar_east_{band}.npy"] = array_stats(east_25)
        ov_stats[f"dfsar_west_{band}.npy"] = array_stats(west_25)
        ov_stats[f"dfsar_union_{band}.npy"] = array_stats(union_25)
        ov_stats[f"dfsar_abs_diff_{band}.npy"] = array_stats(diff_25)

        if band == "cpr":
            cov = np.zeros(OVERLAY_25M_SHAPE, dtype=np.uint8)
            cov[em & ~wm] = 1
            cov[~em & wm] = 2
            cov[both] = 3
            save_npy(ov_dir / "coverage_code_u8.npy", cov)
            ov_stats["coverage_code_u8.npy"] = mask_stats_u8(cov, (0, 1, 2, 3))
            del cov

            cpr_u_1k, _ = resample_to_size(union_25, CLIP_60KM_BOUNDS, 1024, Resampling.average)
            rgba_cu, vmin_cu, vmax_cu = render_colormap_rgba(cpr_u_1k, "plasma", vmin=0.0, vmax=1.0, transparent_nodata=True)
            save_rgba_png(textures_dir / "crater_60km_cpr_union.png", rgba_cu)
            tex_manifest["textures"]["crater_60km_cpr_union.png"] = {
                "size": [1024, 1024], "mode": "RGBA", "cmap": "plasma", "vmin": vmin_cu, "vmax": vmax_cu,
                "source": "grids/crater_60km_10m/overlays_25m/dfsar_union_cpr.npy", "unit": "dimensionless",
            }

            cpr_d_1k, _ = resample_to_size(diff_25, CLIP_60KM_BOUNDS, 1024, Resampling.average)
            rgba_cd, vmin_cd, vmax_cd = render_colormap_rgba(cpr_d_1k, "magma", vmin=0.0, vmax=0.5, transparent_nodata=True)
            save_rgba_png(textures_dir / "crater_60km_cpr_diff.png", rgba_cd)
            tex_manifest["textures"]["crater_60km_cpr_diff.png"] = {
                "size": [1024, 1024], "mode": "RGBA", "cmap": "magma", "vmin": vmin_cd, "vmax": vmax_cd,
                "source": "grids/crater_60km_10m/overlays_25m/dfsar_abs_diff_cpr.npy", "unit": "dimensionless",
            }
            del cpr_u_1k, cpr_d_1k, rgba_cu, rgba_cd

        print(
            f"    {band:8s}: union={ov_stats[f'dfsar_union_{band}.npy']['valid_pct']:5.2f}%, "
            f"east={ov_stats[f'dfsar_east_{band}.npy']['valid_pct']:5.2f}%, "
            f"west={ov_stats[f'dfsar_west_{band}.npy']['valid_pct']:5.2f}%"
        )
        del east_25, west_25, union_25, diff_25
    gc.collect()

    meta = {
        "grid_name": "crater_60km_10m",
        "source_raster": "data/processed/faustini_60km_10m.tif",
        "source_pds_label": "data/raw/lola_pds/ldem_85s_10m.lbl",
        "crs_proj4": MOON_SPS_PROJ4,
        "moon_radius_m": MOON_RADIUS_M,
        "world_origin_m": {"x": WORLD_ORIGIN_X, "y": WORLD_ORIGIN_Y},
        "bounds_m": bounds_dict(CLIP_60KM_BOUNDS),
        "bounds_local_m": local_bounds(CLIP_60KM_BOUNDS),
        "resolution_m": [CLIP_60KM_RES_M, CLIP_60KM_RES_M],
        "shape_hw": list(CLIP_60KM_SHAPE),
        "transform": list(transform_10m)[:6],
        "nodata_convention": {
            "float32_npy": "IEEE NaN",
            "psr_cold_mask_110k.npy": "uint8 (0=not_cold, 1=temp_avg<110K, 255=no_data)",
            "coverage_code_u8.npy": "uint8 (0=none, 1=east_only, 2=west_only, 3=both_looks)",
        },
        "vertical_datum": "meters relative to 1,737,400.0 m reference sphere (DN * 0.5, no OFFSET added)",
        "vertical_exaggeration": 1.0,
        "containment_verification": containment,
        "layers_10m": layer_stats,
        "overlays_25m": {
            "resolution_m": [OVERLAY_25M_RES_M, OVERLAY_25M_RES_M],
            "shape_hw": list(OVERLAY_25M_SHAPE),
            "transform": list(ov_transform)[:6],
            "native_resolution_notes": {
                "dfsar": "Native 25.0 m/px L-band full-pol Chandrayaan-2 DFSAR mosaics (2025-06-30 east & west looks).",
                "diviner_tbol": "Native 240.0 m/px LRO Diviner L3 bolometric temperature bilinearly reprojected to 25.0 m/px.",
                "diviner_prp": prp_info["native_resolution_note"],
            },
            "diviner_prp_info": prp_info,
            "dfsar_union_rule": "Arithmetic mean where both east and west valid, else single valid look, else NaN.",
            "layers": ov_stats,
        },
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_json(out_dir / "meta.json", meta)


def bake_corridor_lm7_5m(
    lm7_dir: Path,
    dfsar_5m_aligned_dir: Path,
    dfsar_5m_diff_dir: Path,
    crater_ov_25m_dir: Path,
    out_dir: Path,
    textures_dir: Path,
    tex_manifest: dict[str, Any],
) -> None:
    print("\n[4/5] Baking grids/corridor_lm7_5m/ ...")
    out_dir.mkdir(parents=True, exist_ok=True)
    layer_stats: dict[str, Any] = {}

    # 1) LM7 core rasters (native 5.0 m/px, exact 4000x4000)
    lm7_files = (
        ("elev_5m.npy", "LM7_final_adj_5mpp_surf.tif"),
        ("slope_deg_5m.npy", "LM7_final_adj_5mpp_slp.tif"),
        ("toterr_m_5m.npy", "LM7_final_adj_5mpp_toterr.tif"),
        ("slperr_deg_5m.npy", "LM7_final_adj_5mpp_slperr.tif"),
        ("ldec_5m.npy", "LM7_final_adj_5mpp_ldec.tif"),
    )
    elev_5m = None
    toterr_5m = None
    lm7_transform = None
    lm7_bounds = LM7_BOUNDS
    lm7_crs_proj4 = MOON_SPS_PROJ4

    for out_name, src_name in lm7_files:
        src_path = lm7_dir / src_name
        with rasterio.open(src_path) as src:
            if src.shape != LM7_SHAPE:
                raise RuntimeError(f"Unexpected LM7 shape {src.shape} in {src_path}")
            arr = to_float32_nan(src.read(1, masked=False), src.nodata)
            if lm7_transform is None:
                lm7_transform = src.transform
                lm7_bounds = (src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top)
                lm7_crs_proj4 = src.crs.to_proj4() if src.crs else MOON_SPS_PROJ4
        save_npy(out_dir / out_name, arr)
        layer_stats[out_name] = array_stats(arr)
        print(
            f"  {out_name:28s}: min/med/max = "
            f"{layer_stats[out_name]['min']:.3f} / {layer_stats[out_name]['median']:.3f} / {layer_stats[out_name]['max']:.3f}"
        )
        if out_name == "elev_5m.npy":
            elev_5m = arr
        elif out_name == "toterr_m_5m.npy":
            toterr_5m = arr
        else:
            del arr

    assert elev_5m is not None and toterr_5m is not None and lm7_transform is not None

    # Render LM7 1024x1024 core terrain textures
    print("  Rendering lm7_5m 1024x1024 terrain textures ...")
    elev_1k, res_1k = resample_to_size(elev_5m, lm7_bounds, 1024, Resampling.average)
    slope_1k, _ = compute_slope_and_aspect(elev_1k, res_1k, res_1k)
    toterr_1k, _ = resample_to_size(toterr_5m, lm7_bounds, 1024, Resampling.average)

    rgba_e, vmin_e, vmax_e = render_colormap_rgba(elev_1k, "cividis", transparent_nodata=False)
    save_rgb_png(textures_dir / "lm7_5m_elev.png", rgba_e[:, :, :3])
    tex_manifest["textures"]["lm7_5m_elev.png"] = {
        "size": [1024, 1024], "mode": "RGB", "cmap": "cividis", "vmin": vmin_e, "vmax": vmax_e,
        "source": "grids/corridor_lm7_5m/elev_5m.npy", "unit": "m",
    }
    rgba_s, vmin_s, vmax_s = render_colormap_rgba(slope_1k, "inferno", vmin=0.0, vmax=45.0, transparent_nodata=False)
    save_rgb_png(textures_dir / "lm7_5m_slope.png", rgba_s[:, :, :3])
    tex_manifest["textures"]["lm7_5m_slope.png"] = {
        "size": [1024, 1024], "mode": "RGB", "cmap": "inferno", "vmin": vmin_s, "vmax": vmax_s,
        "source": "grids/corridor_lm7_5m/slope_deg_5m.npy", "unit": "deg",
    }
    rgba_te, vmin_te, vmax_te = render_colormap_rgba(toterr_1k, "magma", vmin=0.0, vmax=2.0, transparent_nodata=False)
    save_rgb_png(textures_dir / "lm7_5m_toterr.png", rgba_te[:, :, :3])
    tex_manifest["textures"]["lm7_5m_toterr.png"] = {
        "size": [1024, 1024], "mode": "RGB", "cmap": "magma", "vmin": vmin_te, "vmax": vmax_te,
        "source": "grids/corridor_lm7_5m/toterr_m_5m.npy", "unit": "m",
    }
    nrm_1k = render_normal_map_rgb(elev_1k, res_1k, res_1k)
    save_rgb_png(textures_dir / "lm7_5m_normal.png", nrm_1k)
    tex_manifest["textures"]["lm7_5m_normal.png"] = {
        "size": [1024, 1024], "mode": "RGB", "convention": "OpenGL tangent-space (+X East, +Y North, +Z Up)",
        "source": "grids/corridor_lm7_5m/elev_5m.npy", "spacing_m": res_1k, "vertical_exaggeration": 1.0,
    }
    elev_valid_mask = np.isfinite(elev_5m)
    del elev_5m, elev_1k, slope_1k, toterr_1k, rgba_e, rgba_s, rgba_te, nrm_1k
    gc.collect()

    # 2) DFSAR union (7 bands) + abs_diff (cpr, serd, t_ratio) + coverage_code_u8
    print("  Baking resampled DFSAR 5m layers (native 25 m/px resampled to 5 m/px grid) ...")
    east_dir = dfsar_5m_aligned_dir / "east"
    west_dir = dfsar_5m_aligned_dir / "west"
    for band in DFSAR_BANDS:
        ep = find_aligned_5m_tif(east_dir, band)
        wp = find_aligned_5m_tif(west_dir, band)
        with rasterio.open(ep) as se, rasterio.open(wp) as sw:
            e_arr = to_float32_nan(se.read(1, masked=False), se.nodata)
            w_arr = to_float32_nan(sw.read(1, masked=False), sw.nodata)
        em = np.isfinite(e_arr)
        wm = np.isfinite(w_arr)
        both = em & wm
        union = np.full(LM7_SHAPE, np.nan, dtype=np.float32)
        union[em & ~wm] = e_arr[em & ~wm]
        union[~em & wm] = w_arr[~em & wm]
        union[both] = 0.5 * (e_arr[both] + w_arr[both])

        out_name = f"dfsar_union_{band}_5m.npy"
        save_npy(out_dir / out_name, union)
        layer_stats[out_name] = array_stats(union)

        if band == "cpr":
            cpr_u_1k, _ = resample_to_size(union, lm7_bounds, 1024, Resampling.average)
            rgba_cu, vmin_cu, vmax_cu = render_colormap_rgba(cpr_u_1k, "plasma", vmin=0.0, vmax=1.0, transparent_nodata=True)
            save_rgba_png(textures_dir / "lm7_5m_cpr_union.png", rgba_cu)
            tex_manifest["textures"]["lm7_5m_cpr_union.png"] = {
                "size": [1024, 1024], "mode": "RGBA", "cmap": "plasma", "vmin": vmin_cu, "vmax": vmax_cu,
                "source": "grids/corridor_lm7_5m/dfsar_union_cpr_5m.npy",
                "native_resolution_note": "Native 25 m/px DFSAR resampled to 5 m/px grid",
            }
            del cpr_u_1k, rgba_cu
        del e_arr, w_arr, union

    abs_diff_cpr = None
    for band in DFSAR_5M_DIFF_BANDS:
        dp = dfsar_5m_diff_dir / f"abs_diff_{band}_5m.tif"
        with rasterio.open(dp) as sd:
            d_arr = to_float32_nan(sd.read(1, masked=False), sd.nodata)
        out_name = f"dfsar_abs_diff_{band}_5m.npy"
        save_npy(out_dir / out_name, d_arr)
        layer_stats[out_name] = array_stats(d_arr)
        if band == "cpr":
            abs_diff_cpr = d_arr
            cpr_d_1k, _ = resample_to_size(d_arr, lm7_bounds, 1024, Resampling.average)
            rgba_cd, vmin_cd, vmax_cd = render_colormap_rgba(cpr_d_1k, "magma", vmin=0.0, vmax=0.5, transparent_nodata=True)
            save_rgba_png(textures_dir / "lm7_5m_cpr_diff.png", rgba_cd)
            tex_manifest["textures"]["lm7_5m_cpr_diff.png"] = {
                "size": [1024, 1024], "mode": "RGBA", "cmap": "magma", "vmin": vmin_cd, "vmax": vmax_cd,
                "source": "grids/corridor_lm7_5m/dfsar_abs_diff_cpr_5m.npy",
                "native_resolution_note": "Native 25 m/px DFSAR resampled to 5 m/px grid",
            }
            del cpr_d_1k, rgba_cd
        else:
            del d_arr

    cov_path = dfsar_5m_diff_dir / "coverage_code_5m.tif"
    with rasterio.open(cov_path) as sc:
        cov_u8 = sc.read(1, masked=False).astype(np.uint8)
    save_npy(out_dir / "coverage_code_u8_5m.npy", cov_u8)
    layer_stats["coverage_code_u8_5m.npy"] = mask_stats_u8(cov_u8, (0, 1, 2, 3))
    print(
        f"    coverage_code_u8_5m: none={layer_stats['coverage_code_u8_5m.npy']['pcts']['0']}%, "
        f"east={layer_stats['coverage_code_u8_5m.npy']['pcts']['1']}%, "
        f"west={layer_stats['coverage_code_u8_5m.npy']['pcts']['2']}%, "
        f"both={layer_stats['coverage_code_u8_5m.npy']['pcts']['3']}%"
    )

    # 3) Resample Diviner PRP from 25 m/px crater overlay to exact 5 m/px LM7 grid
    print("  Resampling Diviner PRP overlays (from 25 m/px hull grid -> 5 m/px LM7 grid) ...")
    ov_25_transform = make_transform(CLIP_60KM_BOUNDS, OVERLAY_25M_RES_M)
    for var in ("temp_avg", "temp_max", "ice_depth"):
        src_25 = np.load(crater_ov_25m_dir / f"diviner_prp_{var}.npy")
        dst_5 = reproject_array(
            src_25, ov_25_transform, MOON_SPS_PROJ4,
            LM7_SHAPE, lm7_transform, MOON_SPS_PROJ4,
            resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan,
        )
        out_name = f"diviner_prp_{var}_5m.npy"
        save_npy(out_dir / out_name, dst_5)
        layer_stats[out_name] = array_stats(dst_5)
        if var == "temp_avg":
            psr_5 = np.full(LM7_SHAPE, 255, dtype=np.uint8)
            valid_t = np.isfinite(dst_5)
            psr_5[valid_t] = (dst_5[valid_t] < PSR_TEMP_THRESHOLD_K).astype(np.uint8)
            save_npy(out_dir / "psr_cold_mask_110k_5m.npy", psr_5)
            layer_stats["psr_cold_mask_110k_5m.npy"] = mask_stats_u8(psr_5, (0, 1, 255))
            del psr_5
        del src_25, dst_5

    # 4) Heuristic engineering composite uncertainty_index_5m in [0, 1]
    assert abs_diff_cpr is not None
    single_look_or_gap = (cov_u8 != 3).astype(np.float32)
    term_toterr = np.where(np.isfinite(toterr_5m), np.clip(toterr_5m / 2.0, 0.0, 1.0), 1.0).astype(np.float32)
    term_cpr_diff = np.where(np.isfinite(abs_diff_cpr), np.clip(abs_diff_cpr / 0.35, 0.0, 1.0), 0.0).astype(np.float32)
    uncertainty = np.clip(
        0.40 * term_toterr + 0.40 * term_cpr_diff + 0.20 * single_look_or_gap,
        0.0,
        1.0,
    ).astype(np.float32)
    uncertainty[~elev_valid_mask] = np.nan

    save_npy(out_dir / "uncertainty_index_5m.npy", uncertainty)
    layer_stats["uncertainty_index_5m.npy"] = array_stats(uncertainty)
    print(
        f"  uncertainty_index_5m (HEURISTIC): min/med/p95/max = "
        f"{layer_stats['uncertainty_index_5m.npy']['min']:.3f} / "
        f"{layer_stats['uncertainty_index_5m.npy']['median']:.3f} / "
        f"{layer_stats['uncertainty_index_5m.npy']['p95']:.3f} / "
        f"{layer_stats['uncertainty_index_5m.npy']['max']:.3f}"
    )

    unc_1k, _ = resample_to_size(uncertainty, lm7_bounds, 1024, Resampling.average)
    rgba_u, vmin_u, vmax_u = render_colormap_rgba(unc_1k, "inferno", vmin=0.0, vmax=1.0, transparent_nodata=True)
    save_rgba_png(textures_dir / "lm7_5m_uncertainty.png", rgba_u)
    tex_manifest["textures"]["lm7_5m_uncertainty.png"] = {
        "size": [1024, 1024], "mode": "RGBA", "cmap": "inferno", "vmin": vmin_u, "vmax": vmax_u,
        "source": "grids/corridor_lm7_5m/uncertainty_index_5m.npy",
        "note": "Heuristic engineering composite in [0, 1], NOT a calibrated probability.",
    }
    del toterr_5m, abs_diff_cpr, cov_u8, single_look_or_gap, term_toterr, term_cpr_diff, uncertainty, unc_1k, rgba_u
    gc.collect()

    meta = {
        "grid_name": "corridor_lm7_5m",
        "source_dir": "data/raw/lola_pgda_lm7",
        "crs_proj4": lm7_crs_proj4,
        "moon_radius_m": MOON_RADIUS_M,
        "world_origin_m": {"x": WORLD_ORIGIN_X, "y": WORLD_ORIGIN_Y},
        "bounds_m": bounds_dict(lm7_bounds),
        "bounds_local_m": local_bounds(lm7_bounds),
        "resolution_m": [LM7_RES_M, LM7_RES_M],
        "shape_hw": list(LM7_SHAPE),
        "transform": list(lm7_transform)[:6],
        "nodata_convention": {
            "float32_npy": "IEEE NaN",
            "psr_cold_mask_110k_5m.npy": "uint8 (0=not_cold, 1=temp_avg<110K, 255=no_data)",
            "coverage_code_u8_5m.npy": "uint8 (0=none, 1=east_only, 2=west_only, 3=both_looks)",
        },
        "vertical_datum": "meters relative to 1,737,400.0 m reference sphere",
        "vertical_exaggeration": 1.0,
        "native_resolution_notes": {
            "lm7_dem_and_errors": "Native 5.0 m/px NASA PGDA LOLA LM7 final adjusted products.",
            "dfsar_5m_layers": (
                "Native 25.0 m/px Chandrayaan-2 DFSAR L-band full-pol products resampled to 5.0 m/px grid; "
                "DO NOT interpret as native 5 m radar resolution."
            ),
            "diviner_prp_5m_layers": (
                "Interpolated from 12,605 native Diviner PRP triangles (~400-500 m spacing) onto 25.0 m/px "
                "inside convex hull, then bilinearly resampled to 5.0 m/px grid; NOT native 5 m thermal data."
            ),
        },
        "uncertainty_index_definition": {
            "is_calibrated_probability": False,
            "classification": "heuristic engineering composite in [0, 1]",
            "formula": (
                "0.40 * clip(toterr_m / 2.0, 0, 1) + "
                "0.40 * clip(abs_diff_cpr / 0.35, 0, 1) + "
                "0.20 * single_look_or_gap_flag"
            ),
            "missing_term_policy": (
                "single_look_or_gap_flag = 1 where coverage_code != 3 else 0; "
                "if abs_diff_cpr is NaN (single-look or gap), diff term contributes 0.0 (penalized by 0.20 flag); "
                "if toterr_m is NaN on a valid elev pixel, toterr term contributes 1.0; "
                "output is NaN wherever elev_5m is NaN."
            ),
        },
        "layers": layer_stats,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_json(out_dir / "meta.json", meta)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bake unified Phase 1B grids and WebGL textures for PRISM-Faustini.")
    parser.add_argument("--out-dir", default="faustini_map_pack", help="Output map pack directory")
    args = parser.parse_args()

    out_root = Path(args.out_dir)
    if not out_root.is_absolute():
        out_root = PROJECT_ROOT / out_root

    lola_lbl = PROJECT_ROOT / "data/raw/lola_pds/ldem_85s_10m.lbl"
    faustini_70km_tif = PROJECT_ROOT / "data/processed/faustini_70km_20m.tif"
    faustini_60km_tif = PROJECT_ROOT / "data/processed/faustini_60km_10m.tif"
    diviner_l3_dir = PROJECT_ROOT / "data/raw/diviner_pds/gdr_l3"
    prp_csv = PROJECT_ROOT / "data/processed/diviner_faustini_prp.csv"
    dfsar_extracted_dir = PROJECT_ROOT / "data/processed/dfsar/extracted"
    dfsar_5m_aligned_dir = PROJECT_ROOT / "data/processed/dfsar/l3c_aligned/5m"
    dfsar_5m_diff_dir = PROJECT_ROOT / "data/processed/dfsar/disagreement/5m"
    lm7_dir = PROJECT_ROOT / "data/raw/lola_pgda_lm7"

    grids_dir = out_root / "grids"
    textures_dir = out_root / "textures"
    textures_dir.mkdir(parents=True, exist_ok=True)

    tex_manifest: dict[str, Any] = {
        "world_origin_m": {"x": WORLD_ORIGIN_X, "y": WORLD_ORIGIN_Y},
        "crs_proj4": MOON_SPS_PROJ4,
        "moon_radius_m": MOON_RADIUS_M,
        "vertical_exaggeration": 1.0,
        "textures": {},
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }

    print("=================================================================")
    print("PRISM-Faustini Phase 1B Grid & Texture Baker (05a_bake_grids.py)")
    print(f"Floating origin: ({WORLD_ORIGIN_X}, {WORLD_ORIGIN_Y}) m  [MOON_ME SPS]")
    print(f"Output pack:     {out_root}")
    print("=================================================================")

    elev_10m, transform_10m, containment = clip_faustini_60km_tif(lola_lbl, faustini_60km_tif)
    bake_outer_70km_20m(faustini_70km_tif, grids_dir / "outer_70km_20m")
    bake_crater_60km_10m(
        elev_10m,
        transform_10m,
        containment,
        grids_dir / "crater_60km_10m",
        diviner_l3_dir,
        prp_csv,
        dfsar_extracted_dir,
        textures_dir,
        tex_manifest,
    )
    del elev_10m
    gc.collect()

    bake_corridor_lm7_5m(
        lm7_dir,
        dfsar_5m_aligned_dir,
        dfsar_5m_diff_dir,
        grids_dir / "crater_60km_10m/overlays_25m",
        grids_dir / "corridor_lm7_5m",
        textures_dir,
        tex_manifest,
    )

    print("\n[5/5] Writing textures/manifest.json ...")
    write_json(textures_dir / "manifest.json", tex_manifest)
    print(f"[DONE] Baked {len(tex_manifest['textures'])} textures and all 3 unified grid tiers into {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
