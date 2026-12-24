#!/usr/bin/env python3
"""
Phase 1B — Curvature-Corrected 360° Baked Horizon Shadow Map Generator
for PRISM-Faustini.

Computes exact spherical-Earth/Moon horizon elevation angles across all 360°
azimuths from low-RAM windowed reads of LOLA LDEM_80S_20M (plus near-field
5 m/px PGDA LM7 for the Rim A landing region), outputting binary horizon cubes
and JSON sidecars ready for Phase 2 Three.js shaders and Phase 3 Gymnasium
illumination physics.

Physical model
--------------
Mean lunar sphere radius: R_MOON = 1,737,400.0 m (MOON_ME).
For an observer at (x0, y0, z0) and a terrain sample at (x, y, z) separated by
horizontal distance d, the exact spherical chord elevation angle theta is:

    psi   = d / R_MOON
    theta = atan2((R_MOON + z) * cos(psi) - (R_MOON + z0),
                  (R_MOON + z) * sin(psi))

To eliminate float32 catastrophic cancellation in (R_MOON + z)*cos(psi) - (R_MOON + z0),
the numerator is evaluated in exact algebraically equivalent form:

    num = (z - z0) * cos(psi) - R_MOON * (1 - cos(psi)) - z0 * (1 - cos(psi))
    den = R_MOON * sin(psi) + z * sin(psi)
    1 - cos(psi) = 2 * sin(psi / 2)^2

which agrees with the parabolic curvature drop dz_eff = (z - z0) - d^2 / (2 * R_MOON)
to < 0.0001° for d <= 60 km while remaining exact for arbitrary height and range.

Because tan(theta) = num / den is strictly monotonic on (-90°, +90°) and den > 0
for all d > 0, the ray march tracks max(num / den) across radial steps and
applies atan() once per azimuth.

Azimuth convention (explicit & unambiguous)
-------------------------------------------
azimuth_deg in [0, 360) is measured in the MOON_ME South Polar Stereographic
(X, Y) plane counter-clockwise from +X East:

    dx = +d * cos(az_rad)
    dy = +d * sin(az_rad)   (note: raster row decreases as +Y increases)
    az_index = round(az_deg / step_deg) % n_az

Raw PDS elevation handling
--------------------------
Reads raw int16 DN from data/raw/lola_pds/ldem_80s_20m.lbl using
rasterio.windows, masks DN == -32768 to NaN, and multiplies by SCALING_FACTOR = 0.5.
OFFSET = 1737400.0 is NEVER added to height values.

Outputs (under faustini_map_pack/horizon/ by default)
-----------------------------------------------------
1. crater_horizon_60km_100m_120az.bin  (float16, 600x600x120, 86.4 MB) + .json
2. lm7_horizon_20km_50m_120az.bin      (float16, 400x400x120, 38.4 MB) + .json
3. crater_horizon_200m_72az_u8.bin     (uint8,   300x300x72,   6.5 MB) + .json
4. crater_max_horizon_deg.npy          (float32, max blocking elevation)
5. crater_sun_vis_frac_1p54deg.npy     (float32, frac of az with horizon < 1.54°)
6. lm7_sun_vis_frac_1p54deg.npy        (float32, same for LM7 Rim A)
7. horizon_diagnostics.png             (3-panel headless Agg verification plot)
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import logging
import math
import os
from pathlib import Path
import time
from typing import Any

# Configure headless matplotlib cache before importing pyplot
_DEFAULT_ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault(
    "MPLCONFIGDIR",
    str(_DEFAULT_ROOT / "data" / "processed" / ".mplcache"),
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from pyproj import CRS, Transformer
import rasterio
from rasterio.windows import Window
from scipy.ndimage import map_coordinates

LOG = logging.getLogger("prism.bake_horizon")

# ---------------------------------------------------------------------------
# Physical & projection constants (MOON_ME South Polar Stereographic)
# ---------------------------------------------------------------------------
R_MOON = 1_737_400.0
DEFAULT_SOLAR_TILT_DEG = 1.54
DEFAULT_D_MAX_M = 40_000.0
NEAR_MAX_D_M = 2_000.0

LOLA_NODATA_DN = -32768
LOLA_SCALE_FACTOR = 0.5
OFFSET_TRAP_ABS_LIMIT_M = 100_000.0

MOON_STEREO_PROJ4 = (
    "+proj=stere +lat_0=-90 +lon_0=0 +k=1 +x_0=0 +y_0=0 +R=1737400 +units=m +no_defs"
)
MOON_LONLAT_PROJ4 = "+proj=longlat +R=1737400 +no_defs"

# Target domain boxes in MOON_ME South Polar Stereographic meters:
# (left, bottom, right, top)
CRATER_BOUNDS = (52_000.0, -14_000.0, 112_000.0, 46_000.0)   # 60 km x 60 km
LM7_BOUNDS = (54_000.0, -10_000.0, 74_000.0, 10_000.0)       # 20 km x 20 km

# Wide LOLA window = CRATER_BOUNDS + 40 km margin on all sides (zero truncation)
WIDE_DEM_MARGIN_M = 40_000.0
WIDE_BOUNDS = (
    CRATER_BOUNDS[0] - WIDE_DEM_MARGIN_M,   # 12,000 m
    CRATER_BOUNDS[1] - WIDE_DEM_MARGIN_M,   # -54,000 m
    CRATER_BOUNDS[2] + WIDE_DEM_MARGIN_M,   # 152,000 m
    CRATER_BOUNDS[3] + WIDE_DEM_MARGIN_M,   # 86,000 m
)  # 140 km x 140 km

# Native 20 m/px near-field window = CRATER_BOUNDS + 2 km buffer
NEAR_20M_BUFFER_M = 2_000.0
NEAR_20M_BOUNDS = (
    CRATER_BOUNDS[0] - NEAR_20M_BUFFER_M,   # 50,000 m
    CRATER_BOUNDS[1] - NEAR_20M_BUFFER_M,   # -16,000 m
    CRATER_BOUNDS[2] + NEAR_20M_BUFFER_M,   # 114,000 m
    CRATER_BOUNDS[3] + NEAR_20M_BUFFER_M,   # 48,000 m
)  # 64 km x 64 km

# Key geographic Points of Interest (consistent with 02_verify_and_inspect_faustini.py)
FAUSTINI_CENTER_LAT = -87.2
FAUSTINI_CENTER_LON = 80.0
FAUSTINI_FLOOR_RADIUS_M = 15_000.0
FAUSTINI_F2_LAT = -87.39
FAUSTINI_F2_LON = 82.31

# Compact WebGL uint8 quantization limits
U8_MIN_DEG = 0.0
U8_MAX_DEG = 45.0


@dataclass
class DemGrid:
    """In-memory elevation grid in MOON_ME South Polar Stereographic meters."""

    name: str
    data: np.ndarray      # float32 (ny, nx), NaN = nodata
    x_min: float          # left edge of column 0
    y_max: float          # top edge of row 0
    res_m: float          # square pixel size (> 0)
    has_nans: bool

    @property
    def ny(self) -> int:
        return int(self.data.shape[0])

    @property
    def nx(self) -> int:
        return int(self.data.shape[1])

    @property
    def x_max(self) -> float:
        return self.x_min + self.nx * self.res_m

    @property
    def y_min(self) -> float:
        return self.y_max - self.ny * self.res_m

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        return (self.x_min, self.y_min, self.x_max, self.y_max)

    def world_to_pixel_f32(
        self, x: np.ndarray, y: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Convert world (x, y) meters to continuous (row, col) pixel indices."""
        col_f = ((x - self.x_min) / self.res_m - 0.5).astype(np.float32)
        row_f = ((self.y_max - y) / self.res_m - 0.5).astype(np.float32)
        return row_f, col_f

    def sample_point(self, x: float, y: float) -> float:
        """Bilinear elevation sample at a single world coordinate (m)."""
        row_f = (self.y_max - y) / self.res_m - 0.5
        col_f = (x - self.x_min) / self.res_m - 0.5
        if row_f < 0 or row_f > self.ny - 1 or col_f < 0 or col_f > self.nx - 1:
            return float("nan")
        val = map_coordinates(
            self.data,
            np.array([[row_f], [col_f]], dtype=np.float64),
            order=1,
            mode="constant",
            cval=np.nan,
            prefilter=False,
        )[0]
        return float(val)


def make_azimuth_convention(n_az: int) -> dict[str, Any]:
    """Return canonical azimuth metadata dictionary for JSON sidecars."""
    step_deg = 360.0 / n_az
    return {
        "n_az": int(n_az),
        "step_deg": float(step_deg),
        "range_deg": [0.0, 360.0],
        "origin": "+X East in MOON_ME South Polar Stereographic X/Y plane",
        "direction": "counter-clockwise",
        "dx_dy_formula": "dx = +d * cos(az_rad), dy = +d * sin(az_rad) (row decreases as +Y increases)",
        "index_formula": "az_index = round(az_deg / step_deg) % n_az",
        "first_az_deg": 0.0,
        "last_az_deg": float((n_az - 1) * step_deg),
    }


def make_horizon_formula_meta(observer_height_m: float) -> dict[str, Any]:
    """Return canonical spherical horizon math metadata for JSON sidecars."""
    return {
        "model": "exact_spherical_chord",
        "R_MOON_m": R_MOON,
        "observer_height_m": float(observer_height_m),
        "equation": (
            "psi = d / R_MOON; "
            "theta_deg = degrees(atan2("
            "(R_MOON + z) * cos(psi) - (R_MOON + z0 + h_obs), "
            "(R_MOON + z) * sin(psi)))"
        ),
        "cancellation_free_form": (
            "num = (z - z0_eff) * cos(psi) - R_MOON * (1 - cos(psi)) - z0_eff * (1 - cos(psi)); "
            "den = R_MOON * sin(psi) + z * sin(psi); "
            "1 - cos(psi) = 2 * sin(psi / 2)^2; "
            "theta_deg = degrees(atan(max(num / den)))"
        ),
        "parabolic_approx_note": (
            "Virtually identical to dz_eff = (z - z0_eff) - d^2 / (2 * R_MOON), "
            "theta = atan2(dz_eff, d) for d <= 60 km (diff < 0.0001 deg)."
        ),
        "polar_stereographic_scale_note": (
            "At lat=-87.2 deg, k = 2/(1+sin(|lat|)) = 1.00060 (<0.06% distance scale error)."
        ),
    }


def sanity_check_elevation(name: str, arr: np.ndarray) -> None:
    """Guard against accidentally adding PDS OFFSET=1737400.0 to heights."""
    finite = np.isfinite(arr)
    if not np.any(finite):
        return
    max_abs = float(np.max(np.abs(arr[finite])))
    if max_abs > OFFSET_TRAP_ABS_LIMIT_M:
        raise ValueError(
            f"{name} elevation magnitude ({max_abs:,.1f} m) exceeds "
            f"{OFFSET_TRAP_ABS_LIMIT_M:,.0f} m! Refusing planetary radius values "
            "(must be height relative to R_MOON = 1,737,400.0 m)."
        )


def load_lola_dem_grids(
    lola_lbl_path: Path,
    wide_bounds: tuple[float, float, float, float] = WIDE_BOUNDS,
    near_bounds: tuple[float, float, float, float] = NEAR_20M_BOUNDS,
    strip_rows: int = 500,
) -> tuple[DemGrid, DemGrid]:
    """
    Stream the wide 140 km x 140 km window from ldem_80s_20m.lbl in strips,
    producing:
      - near_20m: native 20 m/px grid covering near_bounds (64x64 km, ~41 MB)
      - far_40m : NaN-aware 2x2 block-averaged 40 m/px grid covering wide_bounds (140x140 km, ~49 MB)
    """
    if not lola_lbl_path.exists():
        raise FileNotFoundError(f"LOLA label not found: {lola_lbl_path}")
    if strip_rows % 2 != 0:
        raise ValueError("strip_rows must be even for exact 2x2 block averaging.")

    t0 = time.perf_counter()
    LOG.info("Reading wide LOLA window from %s", lola_lbl_path)
    with rasterio.open(lola_lbl_path) as ds:
        tr = ds.transform
        res = float(tr.a)
        if abs(res - 20.0) > 1e-6 or abs(tr.e + 20.0) > 1e-6 or tr.b != 0 or tr.d != 0:
            raise ValueError(f"Unexpected LOLA transform: {tr!r}")

        left, bottom, right, top = wide_bounds
        ds_b = ds.bounds
        if left < ds_b.left or bottom < ds_b.bottom or right > ds_b.right or top > ds_b.top:
            raise ValueError(
                f"Wide window {wide_bounds} exceeds LOLA raster bounds {ds_b}."
            )

        col_off_f = (left - tr.c) / res
        row_off_f = (tr.f - top) / res
        width_f = (right - left) / res
        height_f = (top - bottom) / res

        col_off = int(round(col_off_f))
        row_off = int(round(row_off_f))
        width = int(round(width_f))
        height = int(round(height_f))
        if width % 2 != 0 or height % 2 != 0:
            raise ValueError(f"Wide window pixel size ({height}, {width}) must be even.")

        # Pixel-aligned bounds inside the wide window for the native 20 m near-field
        n_left, n_bottom, n_right, n_top = near_bounds
        nc0 = int(round((n_left - left) / res))
        nc1 = int(round((n_right - left) / res))
        nr0 = int(round((top - n_top) / res))
        nr1 = int(round((top - n_bottom) / res))
        if not (0 <= nc0 < nc1 <= width and 0 <= nr0 < nr1 <= height):
            raise ValueError(
                f"Near-field window {near_bounds} is not contained in wide window {wide_bounds}."
            )

        near_arr = np.empty((nr1 - nr0, nc1 - nc0), dtype=np.float32)
        far_arr = np.empty((height // 2, width // 2), dtype=np.float32)

        n_nodata = 0
        for r_start in range(0, height, strip_rows):
            r_end = min(r_start + strip_rows, height)
            n_r = r_end - r_start
            win = Window(col_off, row_off + r_start, width, n_r)
            dn = ds.read(1, window=win)
            nodata_mask = dn == LOLA_NODATA_DN
            n_nodata += int(nodata_mask.sum())

            elev = dn.astype(np.float32)
            elev *= LOLA_SCALE_FACTOR
            if np.any(nodata_mask):
                elev[nodata_mask] = np.nan
            sanity_check_elevation("LOLA ldem_80s_20m strip", elev)

            # Extract overlapping rows for native 20 m near-field
            ov0 = max(r_start, nr0)
            ov1 = min(r_end, nr1)
            if ov0 < ov1:
                near_arr[ov0 - nr0 : ov1 - nr0, :] = elev[
                    ov0 - r_start : ov1 - r_start, nc0:nc1
                ]

            # NaN-aware 2x2 block average for 40 m far-field
            b = elev.reshape(n_r // 2, 2, width // 2, 2)
            finite = np.isfinite(b)
            cnt = finite.sum(axis=(1, 3))
            s = np.where(finite, b, 0.0).sum(axis=(1, 3), dtype=np.float32)
            far_arr[r_start // 2 : r_end // 2, :] = np.where(
                cnt > 0, s / np.maximum(cnt, 1), np.nan
            )

    near_has_nans = bool(np.isnan(near_arr).any())
    far_has_nans = bool(np.isnan(far_arr).any())
    near_grid = DemGrid(
        name="ldem_80s_20m_near",
        data=near_arr,
        x_min=float(n_left),
        y_max=float(n_top),
        res_m=20.0,
        has_nans=near_has_nans,
    )
    far_grid = DemGrid(
        name="ldem_80s_20m_strided40m",
        data=far_arr,
        x_min=float(left),
        y_max=float(top),
        res_m=40.0,
        has_nans=far_has_nans,
    )
    LOG.info(
        "Loaded LOLA in %.2fs | near 20m %s [%.1f, %.1f] m (nans=%s) | "
        "far 40m %s [%.1f, %.1f] m (nans=%s, raw nodata=%d)",
        time.perf_counter() - t0,
        near_arr.shape,
        float(np.nanmin(near_arr)),
        float(np.nanmax(near_arr)),
        near_has_nans,
        far_arr.shape,
        float(np.nanmin(far_arr)),
        float(np.nanmax(far_arr)),
        far_has_nans,
        n_nodata,
    )
    return near_grid, far_grid


def load_lm7_dem_grid(lm7_path: Path) -> DemGrid:
    """Load the 5 m/px PGDA LM7 surf GeoTIFF into a float32 DemGrid."""
    if not lm7_path.exists():
        raise FileNotFoundError(f"LM7 DEM not found: {lm7_path}")
    t0 = time.perf_counter()
    with rasterio.open(lm7_path) as ds:
        tr = ds.transform
        res = float(tr.a)
        if abs(tr.e + res) > 1e-6 or tr.b != 0 or tr.d != 0:
            raise ValueError(f"Unexpected LM7 transform: {tr!r}")
        arr = ds.read(1).astype(np.float32, copy=False)
        nodata = ds.nodata
        if nodata is not None and np.isfinite(nodata):
            arr = np.where(arr == nodata, np.nan, arr)
    sanity_check_elevation("PGDA LM7 surf", arr)
    has_nans = bool(np.isnan(arr).any())
    grid = DemGrid(
        name="LM7_final_adj_5mpp_surf",
        data=arr,
        x_min=float(tr.c),
        y_max=float(tr.f),
        res_m=res,
        has_nans=has_nans,
    )
    LOG.info(
        "Loaded LM7 in %.2fs | shape=%s res=%.1fm bounds=%s elev=[%.1f, %.1f] m (nans=%s)",
        time.perf_counter() - t0,
        arr.shape,
        res,
        grid.bounds,
        float(np.nanmin(arr)),
        float(np.nanmax(arr)),
        has_nans,
    )
    return grid


def build_radial_steps(
    d_min_near_m: float,
    near_max_d_m: float,
    d_max_m: float,
    n_near_log: int,
    n_far_log: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build non-uniform radial step arrays (near_steps_m, far_steps_m):
      - Fine linear seed close to the observer where atan(dz/d) is most sensitive
      - Log/geom-spaced steps spanning out to near_max_d_m and d_max_m
    """
    linear_seed = np.array(
        [d_min_near_m * k for k in (1, 2, 3, 4, 5) if d_min_near_m * k < near_max_d_m],
        dtype=np.float64,
    )
    near_start = float(linear_seed[-1]) if linear_seed.size else d_min_near_m
    if near_max_d_m <= near_start:
        near_steps = linear_seed
    else:
        near_log = np.geomspace(near_start, near_max_d_m, num=max(2, n_near_log))
        near_steps = np.unique(np.concatenate([linear_seed, near_log]))

    if d_max_m <= near_max_d_m:
        far_steps = np.empty(0, dtype=np.float64)
    else:
        far_all = np.geomspace(near_max_d_m, d_max_m, num=max(2, n_far_log + 1))
        far_steps = far_all[1:]  # exclude duplicate near_max_d_m

    return near_steps, far_steps


def compute_horizon_cube(
    label: str,
    target_bounds: tuple[float, float, float, float],
    out_res_m: float,
    n_az: int,
    near_dem: DemGrid,
    far_dem: DemGrid,
    near_steps_m: np.ndarray,
    far_steps_m: np.ndarray,
    near_fallback_dem: DemGrid | None = None,
    observer_height_m: float = 0.0,
    solar_tilt_deg: float = DEFAULT_SOLAR_TILT_DEG,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Vectorized CPU ray-march computing a full 360° curvature-corrected horizon cube.

    Returns
    -------
    horizon_f16   : float16 array (ny, nx, n_az) in degrees
    max_h_f32     : float32 array (ny, nx) max blocking elevation across azimuths
    sun_vis_f32   : float32 array (ny, nx) fraction of azimuths < solar_tilt_deg
    z0_f32        : float32 array (ny, nx) observer terrain elevation (m)
    """
    left, bottom, right, top = target_bounds
    nx = int(round((right - left) / out_res_m))
    ny = int(round((top - bottom) / out_res_m))
    if abs(nx * out_res_m - (right - left)) > 1e-3 or abs(ny * out_res_m - (top - bottom)) > 1e-3:
        raise ValueError(
            f"{label}: bounds {target_bounds} not evenly divisible by res {out_res_m} m."
        )

    # Validate far-field DEM covers target_bounds + d_max margin
    d_max_m = float(far_steps_m[-1]) if far_steps_m.size else float(near_steps_m[-1])
    margin_w = left - far_dem.x_min
    margin_e = far_dem.x_max - right
    margin_s = bottom - far_dem.y_min
    margin_n = far_dem.y_max - top
    min_margin = min(margin_w, margin_e, margin_s, margin_n)
    if min_margin < d_max_m - 1e-3:
        raise ValueError(
            f"{label}: far DEM margin ({min_margin:,.0f} m) < d_max ({d_max_m:,.0f} m)! "
            f"Margins W/E/S/N = {margin_w:,.0f}/{margin_e:,.0f}/{margin_s:,.0f}/{margin_n:,.0f} m."
        )

    # Observer pixel center coordinates in MOON_ME meters
    xs = left + (np.arange(nx, dtype=np.float64) + 0.5) * out_res_m
    ys = top - (np.arange(ny, dtype=np.float64) + 0.5) * out_res_m
    x0_grid, y0_grid = np.meshgrid(xs, ys)

    # Precompute continuous base pixel coords for each DEM (float32 keeps RAM low)
    row0_near, col0_near = near_dem.world_to_pixel_f32(x0_grid, y0_grid)
    row0_far, col0_far = far_dem.world_to_pixel_f32(x0_grid, y0_grid)
    if near_fallback_dem is not None:
        row0_fb, col0_fb = near_fallback_dem.world_to_pixel_f32(x0_grid, y0_grid)
    else:
        row0_fb = col0_fb = None

    # Observer terrain elevation z0 sampled bilinearly at cell centers
    z0 = np.empty((ny, nx), dtype=np.float32)
    coords_init = np.stack([row0_near, col0_near], axis=0)
    map_coordinates(
        near_dem.data,
        coords_init,
        order=1,
        mode="constant",
        cval=np.nan,
        prefilter=False,
        output=z0,
    )
    if near_fallback_dem is not None and np.isnan(z0).any():
        z0_fb = np.empty((ny, nx), dtype=np.float32)
        map_coordinates(
            near_fallback_dem.data,
            np.stack([row0_fb, col0_fb], axis=0),
            order=1,
            mode="constant",
            cval=np.nan,
            prefilter=False,
            output=z0_fb,
        )
        miss = ~np.isfinite(z0)
        z0[miss] = z0_fb[miss]
    del coords_init

    z0_eff = z0 + np.float32(observer_height_m)
    valid_z0 = np.isfinite(z0_eff)

    # Precompute exact spherical chord trig constants per step (float64 scalars!)
    def _precompute_steps(steps_m: np.ndarray) -> list[tuple[float, float, float, float, float, float]]:
        out: list[tuple[float, float, float, float, float, float]] = []
        for d in steps_m:
            df = float(d)
            psi = df / R_MOON
            cos_p = math.cos(psi)
            sin_p = math.sin(psi)
            one_minus_cos = 2.0 * math.sin(0.5 * psi) ** 2
            curv_drop_ref = R_MOON * one_minus_cos
            horiz_ref = R_MOON * sin_p
            out.append((df, cos_p, sin_p, one_minus_cos, curv_drop_ref, horiz_ref))
        return out

    near_pre = _precompute_steps(near_steps_m)
    far_pre = _precompute_steps(far_steps_m)

    # Output & reusable scratch buffers (keeps peak RAM minimal)
    horizon_f16 = np.full((ny, nx, n_az), np.nan, dtype=np.float16)
    max_h_f32 = np.full((ny, nx), -np.inf, dtype=np.float32)
    sun_vis_count = np.zeros((ny, nx), dtype=np.uint16)
    n_finite_az = np.zeros((ny, nx), dtype=np.uint16)

    coords_buf = np.empty((2, ny, nx), dtype=np.float32)
    z_buf = np.empty((ny, nx), dtype=np.float32)
    z_fb_buf = np.empty((ny, nx), dtype=np.float32) if near_fallback_dem is not None else None
    num_buf = np.empty((ny, nx), dtype=np.float32)
    den_buf = np.empty((ny, nx), dtype=np.float32)
    max_slope = np.empty((ny, nx), dtype=np.float32)

    az_step_deg = 360.0 / n_az
    inv_near_res = 1.0 / near_dem.res_m
    inv_far_res = 1.0 / far_dem.res_m
    inv_fb_res = (1.0 / near_fallback_dem.res_m) if near_fallback_dem is not None else 0.0
    rad2deg = np.float32(180.0 / math.pi)
    solar_tan = np.float32(math.tan(math.radians(solar_tilt_deg)))

    t_start = time.perf_counter()
    log_every = max(1, n_az // 10)
    LOG.info(
        "[%s] Starting bake: shape=(%d, %d, %d) res=%.1fm | near=%d steps (<=%.0fm, %.1fm DEM) | "
        "far=%d steps (<=%.0fm, %.1fm DEM) | margins W/E/S/N = %.1f/%.1f/%.1f/%.1f km",
        label,
        ny,
        nx,
        n_az,
        out_res_m,
        len(near_pre),
        float(near_steps_m[-1]) if near_steps_m.size else 0.0,
        near_dem.res_m,
        len(far_pre),
        d_max_m,
        far_dem.res_m,
        margin_w / 1000.0,
        margin_e / 1000.0,
        margin_s / 1000.0,
        margin_n / 1000.0,
    )

    for az_idx in range(n_az):
        az_deg = az_idx * az_step_deg
        az_rad = math.radians(az_deg)
        # CCW from +X East: dx = +d*cos(az), dy = +d*sin(az) (row decreases as +Y increases)
        ux = math.cos(az_rad)
        uy = math.sin(az_rad)

        max_slope.fill(-np.inf)

        # Near-field march
        for df, cos_p, sin_p, one_minus_cos, curv_drop_ref, horiz_ref in near_pre:
            dx = df * ux
            dy = df * uy
            coords_buf[0] = row0_near - np.float32(dy * inv_near_res)
            coords_buf[1] = col0_near + np.float32(dx * inv_near_res)
            map_coordinates(
                near_dem.data,
                coords_buf,
                order=1,
                mode="constant",
                cval=np.nan,
                prefilter=False,
                output=z_buf,
            )
            if near_fallback_dem is not None and np.isnan(z_buf).any():
                coords_buf[0] = row0_fb - np.float32(dy * inv_fb_res)
                coords_buf[1] = col0_fb + np.float32(dx * inv_fb_res)
                map_coordinates(
                    near_fallback_dem.data,
                    coords_buf,
                    order=1,
                    mode="constant",
                    cval=np.nan,
                    prefilter=False,
                    output=z_fb_buf,
                )
                miss = ~np.isfinite(z_buf)
                z_buf[miss] = z_fb_buf[miss]

            # num = (z - z0_eff)*cos(psi) - R_MOON*(1-cos(psi)) - z0_eff*(1-cos(psi))
            np.subtract(z_buf, z0_eff, out=num_buf)
            num_buf *= np.float32(cos_p)
            num_buf -= np.float32(curv_drop_ref)
            num_buf -= z0_eff * np.float32(one_minus_cos)

            # den = R_MOON*sin(psi) + z*sin(psi)
            np.multiply(z_buf, np.float32(sin_p), out=den_buf)
            den_buf += np.float32(horiz_ref)

            # slope = num / den
            np.divide(num_buf, den_buf, out=num_buf)
            valid = np.isfinite(num_buf)
            if valid.all():
                np.maximum(max_slope, num_buf, out=max_slope)
            else:
                np.maximum(max_slope, num_buf, out=max_slope, where=valid)

        # Far-field march
        for df, cos_p, sin_p, one_minus_cos, curv_drop_ref, horiz_ref in far_pre:
            dx = df * ux
            dy = df * uy
            coords_buf[0] = row0_far - np.float32(dy * inv_far_res)
            coords_buf[1] = col0_far + np.float32(dx * inv_far_res)
            map_coordinates(
                far_dem.data,
                coords_buf,
                order=1,
                mode="constant",
                cval=np.nan,
                prefilter=False,
                output=z_buf,
            )

            np.subtract(z_buf, z0_eff, out=num_buf)
            num_buf *= np.float32(cos_p)
            num_buf -= np.float32(curv_drop_ref)
            num_buf -= z0_eff * np.float32(one_minus_cos)

            np.multiply(z_buf, np.float32(sin_p), out=den_buf)
            den_buf += np.float32(horiz_ref)

            np.divide(num_buf, den_buf, out=num_buf)
            valid = np.isfinite(num_buf)
            if valid.all():
                np.maximum(max_slope, num_buf, out=max_slope)
            else:
                np.maximum(max_slope, num_buf, out=max_slope, where=valid)

        valid_az = valid_z0 & np.isfinite(max_slope)
        if np.any(valid_az):
            np.arctan(max_slope, out=den_buf)
            den_buf *= rad2deg
            den_buf[~valid_az] = np.nan
            horizon_f16[:, :, az_idx] = den_buf.astype(np.float16)

            np.maximum(max_h_f32, den_buf, out=max_h_f32, where=valid_az)
            n_finite_az[valid_az] += 1
            sun_vis_count[valid_az & (max_slope < solar_tan)] += 1

        if (az_idx + 1) % log_every == 0 or (az_idx + 1) == n_az:
            elapsed = time.perf_counter() - t_start
            eta = elapsed * (n_az - (az_idx + 1)) / (az_idx + 1)
            LOG.info(
                "[%s] Azimuth %d/%d (%.1f°) | elapsed=%.1fs | ETA=%.1fs",
                label,
                az_idx + 1,
                n_az,
                az_deg,
                elapsed,
                eta,
            )

    max_h_f32 = np.where(n_finite_az > 0, max_h_f32, np.nan).astype(np.float32)
    sun_vis_f32 = np.where(
        n_finite_az > 0,
        sun_vis_count.astype(np.float32) / np.maximum(n_finite_az.astype(np.float32), 1.0),
        np.nan,
    ).astype(np.float32)

    return horizon_f16, max_h_f32, sun_vis_f32, z0


def build_compact_u8_horizon(
    horizon_f16: np.ndarray,
    spatial_factor: int = 2,
    n_az_out: int = 72,
    min_deg: float = U8_MIN_DEG,
    max_deg: float = U8_MAX_DEG,
) -> np.ndarray:
    """
    Downsample a (H, W, n_az_in) float16 horizon cube to compact WebGL uint8:
      - spatial_factor x spatial_factor NaN-aware block averaging
      - circular linear interpolation across azimuth onto n_az_out uniform bins
      - linear quantization [min_deg, max_deg] -> [0..255] (negative angles clamped to 0)
    """
    ny, nx, n_az_in = horizon_f16.shape
    if ny % spatial_factor != 0 or nx % spatial_factor != 0:
        raise ValueError(
            f"Shape ({ny}, {nx}) not evenly divisible by spatial_factor={spatial_factor}."
        )
    ny_out = ny // spatial_factor
    nx_out = nx // spatial_factor

    step_in = 360.0 / n_az_in
    step_out = 360.0 / n_az_out
    out_u8 = np.zeros((ny_out, nx_out, n_az_out), dtype=np.uint8)
    inv_span = 255.0 / (max_deg - min_deg)

    def _spatial_mean(slice_f16: np.ndarray) -> np.ndarray:
        s = slice_f16.astype(np.float32)
        b = s.reshape(ny_out, spatial_factor, nx_out, spatial_factor)
        finite = np.isfinite(b)
        cnt = finite.sum(axis=(1, 3))
        acc = np.where(finite, b, 0.0).sum(axis=(1, 3), dtype=np.float32)
        return np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)

    # Cache spatial means so each input azimuth slice is reduced at most once
    cache: dict[int, np.ndarray] = {}

    def _get_reduced(idx: int) -> np.ndarray:
        idx_mod = idx % n_az_in
        if idx_mod not in cache:
            cache[idx_mod] = _spatial_mean(horizon_f16[:, :, idx_mod])
        return cache[idx_mod]

    for k in range(n_az_out):
        az_deg = k * step_out
        pos = az_deg / step_in
        i0 = int(math.floor(pos))
        frac = float(pos - i0)
        a0 = _get_reduced(i0)
        if frac < 1e-6:
            interp = a0
        else:
            a1 = _get_reduced(i0 + 1)
            f0 = np.isfinite(a0)
            f1 = np.isfinite(a1)
            interp = np.where(
                f0 & f1,
                (1.0 - frac) * a0 + frac * a1,
                np.where(f0, a0, np.where(f1, a1, np.nan)),
            )

        q = np.where(
            np.isfinite(interp),
            np.round(np.clip(interp, min_deg, max_deg) * inv_span - min_deg * inv_span),
            0.0,
        )
        out_u8[:, :, k] = np.clip(q, 0.0, 255.0).astype(np.uint8)

    return out_u8


def compute_array_stats(arr: np.ndarray) -> dict[str, float | int | None]:
    """Compute summary stats on finite elements of an array."""
    finite = np.isfinite(arr)
    n_valid = int(finite.sum())
    if n_valid == 0:
        return {"n_valid": 0, "min": None, "max": None, "mean": None, "p5": None, "p50": None, "p95": None}
    vals = arr[finite].astype(np.float32)
    p5, p50, p95 = np.percentile(vals, [5.0, 50.0, 95.0])
    return {
        "n_valid": n_valid,
        "min": round(float(vals.min()), 4),
        "max": round(float(vals.max()), 4),
        "mean": round(float(vals.mean()), 4),
        "p5": round(float(p5), 4),
        "p50": round(float(p50), 4),
        "p95": round(float(p95), 4),
    }


def sample_skyline_at_xy(
    horizon_f16: np.ndarray,
    max_h_f32: np.ndarray,
    sun_vis_f32: np.ndarray,
    z0_f32: np.ndarray,
    bounds: tuple[float, float, float, float],
    res_m: float,
    x: float,
    y: float,
) -> dict[str, Any]:
    """Extract nearest-cell skyline curve and stats at world (x, y)."""
    left, bottom, right, top = bounds
    ny, nx, n_az = horizon_f16.shape
    col = int(np.clip(math.floor((x - left) / res_m), 0, nx - 1))
    row = int(np.clip(math.floor((top - y) / res_m), 0, ny - 1))
    cx = left + (col + 0.5) * res_m
    cy = top - (row + 0.5) * res_m
    return {
        "requested_xy_m": [round(float(x), 1), round(float(y), 1)],
        "grid_cell_row_col": [row, col],
        "cell_center_xy_m": [round(float(cx), 1), round(float(cy), 1)],
        "elev_m": round(float(z0_f32[row, col]), 2) if np.isfinite(z0_f32[row, col]) else None,
        "max_horizon_deg": round(float(max_h_f32[row, col]), 3) if np.isfinite(max_h_f32[row, col]) else None,
        "sun_vis_frac": round(float(sun_vis_f32[row, col]), 4) if np.isfinite(sun_vis_f32[row, col]) else None,
        "skyline_deg": horizon_f16[row, col, :].astype(np.float32),
    }


def extract_diagnostic_sites(
    crater_horizon: np.ndarray,
    crater_max_h: np.ndarray,
    crater_sun_vis: np.ndarray,
    crater_z0: np.ndarray,
    crater_res_m: float,
    lm7_horizon: np.ndarray,
    lm7_max_h: np.ndarray,
    lm7_sun_vis: np.ndarray,
    lm7_z0: np.ndarray,
    lm7_res_m: float,
) -> dict[str, dict[str, Any]]:
    """Locate LM7 Rim A peak, Faustini PSR floor minimum, Faustini center, and F2."""
    tr = Transformer.from_crs(
        CRS.from_proj4(MOON_LONLAT_PROJ4),
        CRS.from_proj4(MOON_STEREO_PROJ4),
        always_xy=True,
    )
    fc_x, fc_y = tr.transform(FAUSTINI_CENTER_LON, FAUSTINI_CENTER_LAT)
    f2_x, f2_y = tr.transform(FAUSTINI_F2_LON, FAUSTINI_F2_LAT)

    # LM7 Rim A peak inside the LM7 baked grid
    lm7_peak_rc = np.unravel_index(int(np.nanargmax(lm7_z0)), lm7_z0.shape)
    lm7_peak_x = LM7_BOUNDS[0] + (lm7_peak_rc[1] + 0.5) * lm7_res_m
    lm7_peak_y = LM7_BOUNDS[3] - (lm7_peak_rc[0] + 0.5) * lm7_res_m

    # Faustini PSR floor minimum within 15 km of crater center
    ny, nx = crater_z0.shape
    xs = CRATER_BOUNDS[0] + (np.arange(nx, dtype=np.float64) + 0.5) * crater_res_m
    ys = CRATER_BOUNDS[3] - (np.arange(ny, dtype=np.float64) + 0.5) * crater_res_m
    xg, yg = np.meshgrid(xs, ys)
    floor_mask = np.isfinite(crater_z0) & (
        (xg - fc_x) ** 2 + (yg - fc_y) ** 2 <= FAUSTINI_FLOOR_RADIUS_M ** 2
    )
    masked_z = np.where(floor_mask, crater_z0, np.inf)
    floor_rc = np.unravel_index(int(np.argmin(masked_z)), masked_z.shape)
    floor_x = float(xs[floor_rc[1]])
    floor_y = float(ys[floor_rc[0]])

    return {
        "lm7_peak": sample_skyline_at_xy(
            lm7_horizon, lm7_max_h, lm7_sun_vis, lm7_z0, LM7_BOUNDS, lm7_res_m, lm7_peak_x, lm7_peak_y
        ),
        "faustini_floor_min": sample_skyline_at_xy(
            crater_horizon, crater_max_h, crater_sun_vis, crater_z0, CRATER_BOUNDS, crater_res_m, floor_x, floor_y
        ),
        "faustini_center": sample_skyline_at_xy(
            crater_horizon, crater_max_h, crater_sun_vis, crater_z0, CRATER_BOUNDS, crater_res_m, fc_x, fc_y
        ),
        "faustini_f2": sample_skyline_at_xy(
            crater_horizon, crater_max_h, crater_sun_vis, crater_z0, CRATER_BOUNDS, crater_res_m, f2_x, f2_y
        ),
    }


def strip_skyline_for_json(sites: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Return a JSON-serializable summary copy of diagnostic_sites without raw skyline arrays."""
    out: dict[str, dict[str, Any]] = {}
    for k, v in sites.items():
        out[k] = {fk: fv for fk, fv in v.items() if fk != "skyline_deg"}
    return out


def plot_horizon_diagnostics(
    out_path: Path,
    crater_max_h: np.ndarray,
    crater_sun_vis: np.ndarray,
    sites: dict[str, dict[str, Any]],
    solar_tilt_deg: float,
    quick: bool,
) -> None:
    """Create a 3-panel headless Agg verification figure."""
    extent_km = [
        CRATER_BOUNDS[0] / 1000.0,
        CRATER_BOUNDS[2] / 1000.0,
        CRATER_BOUNDS[1] / 1000.0,
        CRATER_BOUNDS[3] / 1000.0,
    ]
    lm7_rect_x = LM7_BOUNDS[0] / 1000.0
    lm7_rect_y = LM7_BOUNDS[1] / 1000.0
    lm7_rect_w = (LM7_BOUNDS[2] - LM7_BOUNDS[0]) / 1000.0
    lm7_rect_h = (LM7_BOUNDS[3] - LM7_BOUNDS[1]) / 1000.0

    fig = plt.figure(figsize=(18, 5.8), dpi=150)
    gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1.05, 1.1], wspace=0.28)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2], projection="polar")

    def _overlay_features(ax: plt.Axes) -> None:
        rect = mpatches.Rectangle(
            (lm7_rect_x, lm7_rect_y),
            lm7_rect_w,
            lm7_rect_h,
            fill=False,
            edgecolor="#00e5ff",
            linewidth=1.5,
            linestyle="-",
            label="LM7 Rim A (20 km)",
        )
        ax.add_patch(rect)
        for key, label, color, marker in [
            ("lm7_peak", "LM7 Peak", "#ffd54f", "^"),
            ("faustini_floor_min", "Floor Min", "#ff5252", "v"),
            ("faustini_f2", "F2 (PSR)", "#ff4081", "o"),
        ]:
            px, py = sites[key]["cell_center_xy_m"]
            ax.scatter(
                px / 1000.0,
                py / 1000.0,
                s=42,
                c=color,
                marker=marker,
                edgecolors="black",
                linewidths=0.6,
                zorder=5,
                label=label,
            )
        ax.set_xlabel("MOON_ME X [km] (+East)")
        ax.set_ylabel("MOON_ME Y [km] (+North)")

    # Panel 1: Max blocking horizon angle
    vmax_h = float(np.nanpercentile(crater_max_h, 99.0)) if np.isfinite(crater_max_h).any() else 30.0
    im1 = ax1.imshow(
        crater_max_h,
        extent=extent_km,
        origin="upper",
        cmap="magma",
        vmin=0.0,
        vmax=max(5.0, vmax_h),
    )
    _overlay_features(ax1)
    ax1.set_title("Max Blocking Horizon Angle [deg]\n(Curvature-Corrected, 360°)")
    cb1 = fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04)
    cb1.set_label("deg")
    ax1.legend(loc="upper right", fontsize=7.5, framealpha=0.85)

    # Panel 2: Sunlight availability fraction at 1.54 deg
    im2 = ax2.imshow(
        crater_sun_vis,
        extent=extent_km,
        origin="upper",
        cmap="inferno",
        vmin=0.0,
        vmax=1.0,
    )
    _overlay_features(ax2)
    ax2.set_title(f"Solar Visibility Fraction (horizon < {solar_tilt_deg:.2f}°)\nSunlit Rim A vs. Dark Faustini PSR")
    cb2 = fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04)
    cb2.set_label("Fraction of 360° azimuths")

    # Panel 3: Polar horizon skyline comparison
    ax3.set_theta_zero_location("E")
    ax3.set_theta_direction(1)
    curves = [
        ("lm7_peak", "LM7 Peak", "#e65100", "-", 2.0),
        ("faustini_floor_min", "Faustini Floor Min", "#1565c0", "-", 1.8),
        ("faustini_f2", "F2 Sub-crater", "#ad1457", "--", 1.8),
    ]
    all_vals: list[np.ndarray] = []
    for key, label, color, ls, lw in curves:
        sky = sites[key]["skyline_deg"]
        all_vals.append(sky[np.isfinite(sky)])
        n_az = sky.shape[0]
        theta = np.linspace(0.0, 2.0 * math.pi, n_az + 1, endpoint=True)
        r = np.append(sky, sky[0])
        vis = sites[key]["sun_vis_frac"]
        elev = sites[key]["elev_m"]
        vis_txt = f"{100.0 * vis:.0f}%" if vis is not None else "n/a"
        elev_txt = f"{elev:+.0f} m" if elev is not None else "n/a"
        ax3.plot(
            theta,
            r,
            color=color,
            linestyle=ls,
            linewidth=lw,
            label=f"{label} ({elev_txt}, vis={vis_txt})",
        )

    theta_ring = np.linspace(0.0, 2.0 * math.pi, 361)
    ax3.plot(theta_ring, np.zeros_like(theta_ring), color="gray", linewidth=0.9, linestyle=":")
    ax3.plot(
        theta_ring,
        np.full_like(theta_ring, solar_tilt_deg),
        color="#f9a825",
        linewidth=1.5,
        linestyle="--",
        label=f"Sun max ({solar_tilt_deg:.2f}°)",
    )
    if all_vals and any(v.size for v in all_vals):
        cat = np.concatenate([v for v in all_vals if v.size])
        rmin = min(-2.0, math.floor(float(np.min(cat))) - 0.5)
        rmax = max(10.0, math.ceil(float(np.max(cat)) / 2.0) * 2.0 + 1.0)
    else:
        rmin, rmax = -2.0, 20.0
    ax3.set_ylim(rmin, rmax)
    ax3.set_xticks(np.deg2rad([0, 45, 90, 135, 180, 225, 270, 315]))
    ax3.set_xticklabels(["0°\n+X E", "45°", "90°\n+Y N", "135°", "180°\n-X W", "225°", "270°\n-Y S", "315°"], fontsize=7.5)
    ax3.set_title("Polar Horizon Skyline [deg]\n(CCW from +X East)", pad=18)
    ax3.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), fontsize=7.8, ncol=1, framealpha=0.9)

    mode_tag = " [QUICK SMOKE TEST]" if quick else ""
    fig.suptitle(
        f"PRISM-Faustini Curvature-Corrected Baked Horizon Diagnostics{mode_tag}",
        fontsize=13,
        fontweight="bold",
        y=0.99,
    )
    fig.savefig(out_path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    LOG.info("Saved diagnostic plot: %s", out_path)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Write formatted UTF-8 JSON sidecar."""
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Phase 1B curvature-corrected 360° baked horizon shadow map generator "
            "for PRISM-Faustini."
        )
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=_DEFAULT_ROOT,
        help=f"Project root directory containing data/raw (default: {_DEFAULT_ROOT})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help=(
            "Output directory for horizon binaries and sidecars. Defaults to "
            "<root>/faustini_map_pack/horizon (or .../horizon_quick with --quick)."
        ),
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help=(
            "Run a fast reduced-resolution smoke test (600m/24az crater, 250m/24az LM7, "
            "d_max=20km) writing to faustini_map_pack/horizon_quick/ by default."
        ),
    )
    parser.add_argument(
        "--d-max",
        type=float,
        default=DEFAULT_D_MAX_M,
        help=f"Maximum ray-march distance in meters (default: {DEFAULT_D_MAX_M:.0f}; max 40000).",
    )
    parser.add_argument(
        "--observer-height",
        type=float,
        default=0.0,
        help="Observer height above local terrain in meters (default: 0.0).",
    )
    parser.add_argument(
        "--solar-tilt",
        type=float,
        default=DEFAULT_SOLAR_TILT_DEG,
        help=f"Lunar polar solar max elevation angle in degrees (default: {DEFAULT_SOLAR_TILT_DEG:.2f}).",
    )
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )
    args = parse_args()
    root = args.root.resolve()

    lola_lbl = root / "data" / "raw" / "lola_pds" / "ldem_80s_20m.lbl"
    lm7_tif = root / "data" / "raw" / "lola_pgda_lm7" / "LM7_final_adj_5mpp_surf.tif"
    if args.out_dir is not None:
        out_dir = args.out_dir.resolve()
    else:
        folder = "horizon_quick" if args.quick else "horizon"
        out_dir = root / "faustini_map_pack" / folder
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.quick:
        crater_res_m = 600.0
        lm7_res_m = 250.0
        n_az = 24
        u8_n_az = 12
        d_max_m = min(float(args.d_max), 20_000.0)
        crater_near_steps, crater_far_steps = build_radial_steps(40.0, NEAR_MAX_D_M, d_max_m, 16, 28)
        lm7_near_steps, lm7_far_steps = build_radial_steps(20.0, NEAR_MAX_D_M, d_max_m, 18, 28)
        LOG.info("Running in --quick smoke-test mode -> %s", out_dir)
    else:
        crater_res_m = 100.0
        lm7_res_m = 50.0
        n_az = 120
        u8_n_az = 72
        d_max_m = float(args.d_max)
        if d_max_m > WIDE_DEM_MARGIN_M:
            raise ValueError(
                f"--d-max ({d_max_m:,.0f} m) exceeds WIDE_DEM_MARGIN_M ({WIDE_DEM_MARGIN_M:,.0f} m)."
            )
        crater_near_steps, crater_far_steps = build_radial_steps(20.0, NEAR_MAX_D_M, d_max_m, 36, 92)
        lm7_near_steps, lm7_far_steps = build_radial_steps(10.0, NEAR_MAX_D_M, d_max_m, 40, 92)

    t_total = time.perf_counter()
    near_20m, far_40m = load_lola_dem_grids(lola_lbl)
    lm7_5m = load_lm7_dem_grid(lm7_tif)

    # 1. Crater 60 km x 60 km horizon map (100 m/px, 120 az full bake)
    t_c = time.perf_counter()
    crater_h, crater_max_h, crater_sun_vis, crater_z0 = compute_horizon_cube(
        label="crater_60km",
        target_bounds=CRATER_BOUNDS,
        out_res_m=crater_res_m,
        n_az=n_az,
        near_dem=near_20m,
        far_dem=far_40m,
        near_steps_m=crater_near_steps,
        far_steps_m=crater_far_steps,
        near_fallback_dem=None,
        observer_height_m=args.observer_height,
        solar_tilt_deg=args.solar_tilt,
    )
    crater_runtime_s = time.perf_counter() - t_c

    # 2. LM7 Rim A 20 km x 20 km high-res horizon map (50 m/px, 5 m near + 40 m far)
    t_l = time.perf_counter()
    lm7_h, lm7_max_h, lm7_sun_vis, lm7_z0 = compute_horizon_cube(
        label="lm7_20km",
        target_bounds=LM7_BOUNDS,
        out_res_m=lm7_res_m,
        n_az=n_az,
        near_dem=lm7_5m,
        far_dem=far_40m,
        near_steps_m=lm7_near_steps,
        far_steps_m=lm7_far_steps,
        near_fallback_dem=near_20m,
        observer_height_m=args.observer_height,
        solar_tilt_deg=args.solar_tilt,
    )
    lm7_runtime_s = time.perf_counter() - t_l

    # 3. Compact WebGL uint8 crater binary (200 m/px, 72 az full bake)
    t_u = time.perf_counter()
    crater_u8 = build_compact_u8_horizon(
        crater_h,
        spatial_factor=2,
        n_az_out=u8_n_az,
        min_deg=U8_MIN_DEG,
        max_deg=U8_MAX_DEG,
    )
    u8_runtime_s = time.perf_counter() - t_u

    # Extract diagnostic sites (LM7 peak, Faustini floor min, center, F2)
    sites = extract_diagnostic_sites(
        crater_h,
        crater_max_h,
        crater_sun_vis,
        crater_z0,
        crater_res_m,
        lm7_h,
        lm7_max_h,
        lm7_sun_vis,
        lm7_z0,
        lm7_res_m,
    )
    sites_json = strip_skyline_for_json(sites)

    # Save raw binaries & verification numpy products
    crater_bin = out_dir / "crater_horizon_60km_100m_120az.bin"
    crater_json = out_dir / "crater_horizon_60km_100m_120az.json"
    lm7_bin = out_dir / "lm7_horizon_20km_50m_120az.bin"
    lm7_json = out_dir / "lm7_horizon_20km_50m_120az.json"
    u8_bin = out_dir / "crater_horizon_200m_72az_u8.bin"
    u8_json = out_dir / "crater_horizon_200m_72az_u8.json"

    crater_h.tofile(crater_bin)
    lm7_h.tofile(lm7_bin)
    crater_u8.tofile(u8_bin)

    np.save(out_dir / "crater_max_horizon_deg.npy", crater_max_h)
    np.save(out_dir / "crater_sun_vis_frac_1p54deg.npy", crater_sun_vis)
    np.save(out_dir / "lm7_sun_vis_frac_1p54deg.npy", lm7_sun_vis)

    # Sidecar metadata JSONs
    base_crs = {
        "name": "MOON_ME South Polar Stereographic",
        "proj4": MOON_STEREO_PROJ4,
        "R_MOON_m": R_MOON,
        "units": "meter",
    }
    formula_meta = make_horizon_formula_meta(args.observer_height)
    az_meta = make_azimuth_convention(n_az)
    az_u8_meta = make_azimuth_convention(u8_n_az)

    write_json(
        crater_json,
        {
            "product": "crater_horizon_60km_100m_120az",
            "quick_mode": bool(args.quick),
            "filename": crater_bin.name,
            "dtype": "float16",
            "units": "degrees",
            "shape": list(crater_h.shape),
            "axis_order": ["row_north_to_south", "col_west_to_east", "azimuth_ccw_from_plus_x_east"],
            "memory_order": "C",
            "byte_length": int(crater_h.nbytes),
            "nodata": "NaN",
            "crs": base_crs,
            "bounds_m": {
                "left": CRATER_BOUNDS[0],
                "bottom": CRATER_BOUNDS[1],
                "right": CRATER_BOUNDS[2],
                "top": CRATER_BOUNDS[3],
            },
            "transform": [crater_res_m, 0.0, CRATER_BOUNDS[0], 0.0, -crater_res_m, CRATER_BOUNDS[3]],
            "resolution_m": crater_res_m,
            "pixel_center_convention": "x = left + (col + 0.5) * res_m; y = top - (row + 0.5) * res_m",
            "azimuth_convention": az_meta,
            "horizon_formula": formula_meta,
            "dem_sources": {
                "wide_lola_lbl": "data/raw/lola_pds/ldem_80s_20m.lbl",
                "wide_window_bounds_m": list(WIDE_BOUNDS),
                "near_field": {"resolution_m": 20.0, "bounds_m": list(NEAR_20M_BOUNDS), "max_dist_m": NEAR_MAX_D_M},
                "far_field": {"resolution_m": 40.0, "bounds_m": list(WIDE_BOUNDS), "max_dist_m": d_max_m},
                "scaling_note": "raw DN * 0.5 with DN == -32768 masked to NaN (OFFSET=1737400.0 NOT added)",
            },
            "radial_sampling": {
                "d_min_m": float(crater_near_steps[0]),
                "near_max_d_m": float(crater_near_steps[-1]),
                "d_max_m": float(d_max_m),
                "n_near_steps": int(crater_near_steps.size),
                "n_far_steps": int(crater_far_steps.size),
                "n_total_steps": int(crater_near_steps.size + crater_far_steps.size),
            },
            "solar_tilt_deg": float(args.solar_tilt),
            "stats": {
                "horizon_deg": compute_array_stats(crater_h),
                "max_horizon_deg": compute_array_stats(crater_max_h),
                "sun_vis_frac_1p54deg": compute_array_stats(crater_sun_vis),
                "runtime_s": round(crater_runtime_s, 2),
            },
            "diagnostic_sites": sites_json,
        },
    )

    write_json(
        lm7_json,
        {
            "product": "lm7_horizon_20km_50m_120az",
            "quick_mode": bool(args.quick),
            "filename": lm7_bin.name,
            "dtype": "float16",
            "units": "degrees",
            "shape": list(lm7_h.shape),
            "axis_order": ["row_north_to_south", "col_west_to_east", "azimuth_ccw_from_plus_x_east"],
            "memory_order": "C",
            "byte_length": int(lm7_h.nbytes),
            "nodata": "NaN",
            "crs": base_crs,
            "bounds_m": {
                "left": LM7_BOUNDS[0],
                "bottom": LM7_BOUNDS[1],
                "right": LM7_BOUNDS[2],
                "top": LM7_BOUNDS[3],
            },
            "transform": [lm7_res_m, 0.0, LM7_BOUNDS[0], 0.0, -lm7_res_m, LM7_BOUNDS[3]],
            "resolution_m": lm7_res_m,
            "pixel_center_convention": "x = left + (col + 0.5) * res_m; y = top - (row + 0.5) * res_m",
            "azimuth_convention": az_meta,
            "horizon_formula": formula_meta,
            "dem_sources": {
                "near_field": {
                    "source": "data/raw/lola_pgda_lm7/LM7_final_adj_5mpp_surf.tif",
                    "resolution_m": 5.0,
                    "bounds_m": list(LM7_BOUNDS),
                    "max_dist_m": NEAR_MAX_D_M,
                    "edge_fallback": "data/raw/lola_pds/ldem_80s_20m.lbl (20 m/px near-field window)",
                },
                "far_field": {
                    "source": "data/raw/lola_pds/ldem_80s_20m.lbl",
                    "resolution_m": 40.0,
                    "bounds_m": list(WIDE_BOUNDS),
                    "max_dist_m": d_max_m,
                },
                "scaling_note": "LM7 surf already in meters relative to R_MOON; LOLA raw DN * 0.5",
            },
            "radial_sampling": {
                "d_min_m": float(lm7_near_steps[0]),
                "near_max_d_m": float(lm7_near_steps[-1]),
                "d_max_m": float(d_max_m),
                "n_near_steps": int(lm7_near_steps.size),
                "n_far_steps": int(lm7_far_steps.size),
                "n_total_steps": int(lm7_near_steps.size + lm7_far_steps.size),
            },
            "solar_tilt_deg": float(args.solar_tilt),
            "stats": {
                "horizon_deg": compute_array_stats(lm7_h),
                "max_horizon_deg": compute_array_stats(lm7_max_h),
                "sun_vis_frac_1p54deg": compute_array_stats(lm7_sun_vis),
                "runtime_s": round(lm7_runtime_s, 2),
            },
            "diagnostic_sites": sites_json,
        },
    )

    u8_res_m = crater_res_m * 2.0
    write_json(
        u8_json,
        {
            "product": "crater_horizon_200m_72az_u8",
            "quick_mode": bool(args.quick),
            "filename": u8_bin.name,
            "dtype": "uint8",
            "units": "quantized_degrees",
            "shape": list(crater_u8.shape),
            "axis_order": ["row_north_to_south", "col_west_to_east", "azimuth_ccw_from_plus_x_east"],
            "memory_order": "C",
            "byte_length": int(crater_u8.nbytes),
            "derived_from": crater_bin.name,
            "crs": base_crs,
            "bounds_m": {
                "left": CRATER_BOUNDS[0],
                "bottom": CRATER_BOUNDS[1],
                "right": CRATER_BOUNDS[2],
                "top": CRATER_BOUNDS[3],
            },
            "transform": [u8_res_m, 0.0, CRATER_BOUNDS[0], 0.0, -u8_res_m, CRATER_BOUNDS[3]],
            "resolution_m": u8_res_m,
            "pixel_center_convention": "x = left + (col + 0.5) * res_m; y = top - (row + 0.5) * res_m",
            "azimuth_convention": az_u8_meta,
            "horizon_formula": formula_meta,
            "quantization": {
                "min_deg": U8_MIN_DEG,
                "max_deg": U8_MAX_DEG,
                "negative_angles_clamped_to": 0.0,
                "nodata_mapped_to": 0,
                "encode": "uint8(round(clamp(deg, 0.0, 45.0) / 45.0 * 255.0))",
                "decode": "deg = (u8 / 255.0) * 45.0",
            },
            "runtime_s": round(u8_runtime_s, 2),
        },
    )

    # 4. 3-panel headless Agg verification plot
    plot_horizon_diagnostics(
        out_dir / "horizon_diagnostics.png",
        crater_max_h,
        crater_sun_vis,
        sites,
        args.solar_tilt,
        quick=args.quick,
    )

    LOG.info(
        "Done in %.2fs | Outputs written to %s | crater=%.2f MB, lm7=%.2f MB, u8=%.2f MB",
        time.perf_counter() - t_total,
        out_dir,
        crater_bin.stat().st_size / 1e6,
        lm7_bin.stat().st_size / 1e6,
        u8_bin.stat().st_size / 1e6,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
