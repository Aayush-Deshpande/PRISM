#!/usr/bin/env python3
"""Low-RAM geospatial verification, clipping, and diagnostic plotting for PRISM-Faustini.

Verifies and inspects:
1. PDS LOLA DEMs (``data/raw/lola_pds/``):
   - ``ldem_85s_10m.lbl`` (30,336 x 30,336, 10 m/px, int16, SCALING_FACTOR=0.5, OFFSET=1737400.)
   - ``ldem_80s_20m.lbl`` (30,400 x 30,400, 20 m/px, int16, SCALING_FACTOR=0.5, OFFSET=1737400.)
   Reads ONLY pixel-aligned clipped windows (never full rasters into RAM) and explicitly
   protects against the PDS3 planetary-radius OFFSET trap so elevations are float32 meters
   above the 1737.4 km reference sphere (Faustini floor ~ -2,600 to -2,750 m, NOT ~1,734,700 m).

2. PGDA LM7 5 m/px GeoTIFFs (``data/raw/lola_pgda_lm7/``):
   - ``surf``, ``slp``, ``toterr``, ``slperr``, and optional ``ldec``.

3. Diviner Thermal Products (``data/raw/diviner_pds/``):
   - ``gdr_l3/*.lbl`` rasters (TBOL K, scale/offset/missing verified from ``.lbl`` + rasterio).
   - ``prp/dlre_prp_south.tab`` (streamed line-by-line; never loaded fully into RAM),
     filtered to the Faustini bounding box and saved to ``data/processed/diviner_faustini_prp.csv``.

Outputs:
- ``data/processed/faustini_70km_20m.tif`` (float32, deflate, tiled, native transform/CRS)
- ``data/processed/faustini_55km_10m.tif`` (float32, deflate, tiled, native transform/CRS)
- ``data/processed/diviner_faustini_prp.csv`` (if ``dlre_prp_south.tab`` is present)
- ``data/processed/diagnostics/faustini_10m_hillshade.png``
- ``data/processed/diagnostics/lm7_5m_elevation_slope.png``
- ``data/processed/verification_summary.json``
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pyproj
import rasterio
from rasterio.crs import CRS
from rasterio.windows import Window, from_bounds

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent.parent / "data" / "processed" / ".mplcache"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, Normalize

# ---------------------------------------------------------------------------
# Project layout and verified domain constants
# ---------------------------------------------------------------------------
DEFAULT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_LUNAR_RADIUS_M = 1_737_400.0
OUT_NODATA = -9999.0

# Target clip center (Faustini Crater, South Polar Stereographic projection center)
FAUSTINI_CENTER_LAT = -87.2
FAUSTINI_CENTER_LON = 80.0

# Stage-7 reference coordinate (from Stage-0/Stage-7 docs)
STAGE7_REF_LAT = -87.2
STAGE7_REF_LON = 84.3

# Malinkin crater (USGS Gazetteer of Planetary Nomenclature)
MALINKIN_LAT = -87.22
MALINKIN_LON = 76.84
MALINKIN_DIAM_KM = 8.28

# Doubly shadowed sub-crater F2 inside Faustini (PRISM Master Spec Section 4)
FAUSTINI_F2_LAT = -87.39
FAUSTINI_F2_LON = 82.31
FAUSTINI_F2_DIAM_KM = 1.1

# Clipped DEM specs (exact native pixel-aligned windows, zero resampling)
CLIP_SPECS: list[dict[str, Any]] = [
    {
        "key": "ldem_80s_20m",
        "lbl_name": "ldem_80s_20m.lbl",
        "output_name": "faustini_70km_20m.tif",
        "box_size_m": 70_000.0,
        "expected_res_m": 20.0,
        "expected_shape": (30_400, 30_400),
    },
    {
        "key": "ldem_85s_10m",
        "lbl_name": "ldem_85s_10m.lbl",
        "output_name": "faustini_55km_10m.tif",
        "box_size_m": 55_000.0,
        "expected_res_m": 10.0,
        "expected_shape": (30_336, 30_336),
    },
]

# Elevation sanity thresholds (meters relative to 1737.4 km reference sphere)
OFFSET_TRAP_ABS_LIMIT_M = 100_000.0
FAUSTINI_FLOOR_RADIUS_M = 15_000.0
FAUSTINI_FLOOR_MIN_WARN_LOW_M = -2950.0
FAUSTINI_FLOOR_MIN_WARN_HIGH_M = -2450.0

# Diviner thermal thresholds and Faustini geographic bbox
DIVINER_COLD_THRESHOLD_K = 110.0
DIVINER_GEO_LAT_MIN = -87.8
DIVINER_GEO_LAT_MAX = -86.6
DIVINER_GEO_LON_MIN = 65.0
DIVINER_GEO_LON_MAX = 95.0
DIVINER_PRP_DEFAULT_FILL = -999.0
DIVINER_PRP_DEFAULT_COLS: dict[str, int] = {
    "tri_clon": 9,
    "tri_clat": 10,
    "tri_calt": 11,
    "temp_avg": 12,
    "temp_max": 13,
    "ice_depth": 14,
}
DIVINER_PRP_REQUIRED_FIELDS = tuple(DIVINER_PRP_DEFAULT_COLS.keys())
DIVINER_GDR_DEFAULT_SCALE = 0.02
DIVINER_GDR_DEFAULT_MISSING = -32768

LM7_LAYERS: tuple[tuple[str, str, bool], ...] = (
    ("surf", "LM7_final_adj_5mpp_surf.tif", True),
    ("slp", "LM7_final_adj_5mpp_slp.tif", True),
    ("toterr", "LM7_final_adj_5mpp_toterr.tif", True),
    ("slperr", "LM7_final_adj_5mpp_slperr.tif", True),
    ("ldec", "LM7_final_adj_5mpp_ldec.tif", False),
)

LOG = logging.getLogger("verify_faustini")


# ---------------------------------------------------------------------------
# General helpers
# ---------------------------------------------------------------------------
def json_sanitize(obj: Any) -> Any:
    """Convert numpy types, Paths, and non-finite floats into strict JSON values."""
    if isinstance(obj, dict):
        return {str(k): json_sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_sanitize(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        return val if math.isfinite(val) else None
    return obj


def _parse_number(raw_val: str) -> int | float | None:
    """Extract a numeric literal from a PDS3 value string (handles units like ``0.5 <m>``)."""
    if raw_val is None:
        return None
    cleaned = re.sub(r"<[^>]*>", "", raw_val).strip().strip('"').strip("'")
    if not cleaned:
        return None
    m = re.match(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][+-]?\d+)?", cleaned)
    if not m:
        return None
    token = m.group(0).replace("D", "E").replace("d", "e")
    try:
        if any(ch in token for ch in ".eE"):
            return float(token)
        return int(token)
    except ValueError:
        return None


def _strip_pds_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)


def parse_pds3_label(lbl_path: Path) -> dict[str, Any]:
    """Parse key metadata and optional TABLE COLUMN definitions from a PDS3 ``.lbl`` file."""
    raw_text = lbl_path.read_text(encoding="utf-8", errors="replace")
    text = _strip_pds_comments(raw_text)

    kv_global: dict[str, str] = {}
    kv_by_object: dict[str, dict[str, str]] = {}
    columns: list[dict[str, str]] = []
    obj_stack: list[str] = []
    current_col: dict[str, str] | None = None

    # Handle multi-line quoted strings or simple line-by-line KEY = VALUE
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line == "END":
            continue
        if "=" not in line:
            continue
        key_raw, val_raw = line.split("=", 1)
        key = key_raw.strip().upper()
        val = val_raw.strip()

        # Accumulate simple multi-line quoted values
        if val.startswith('"') and val.count('"') == 1:
            parts = [val]
            while i < len(lines):
                nxt = lines[i].strip()
                i += 1
                parts.append(nxt)
                if '"' in nxt:
                    break
            val = " ".join(parts)

        if key == "OBJECT":
            obj_name = val.strip().strip('"').upper()
            obj_stack.append(obj_name)
            if obj_name == "COLUMN":
                current_col = {}
            elif obj_name not in kv_by_object:
                kv_by_object[obj_name] = {}
            continue

        if key == "END_OBJECT":
            closed = obj_stack.pop() if obj_stack else ""
            if closed == "COLUMN" and current_col is not None:
                columns.append(current_col)
                current_col = None
            continue

        if key in ("GROUP", "END_GROUP"):
            continue

        if current_col is not None:
            current_col[key] = val
        elif obj_stack:
            top = obj_stack[-1]
            kv_by_object.setdefault(top, {})[key] = val
        else:
            kv_global[key] = val

    def lookup(name: str, preferred_objs: tuple[str, ...] = ("IMAGE", "UNCOMPRESSED_IMAGE")) -> str | None:
        for obj_name in preferred_objs:
            if obj_name in kv_by_object and name in kv_by_object[obj_name]:
                return kv_by_object[obj_name][name]
        if name in kv_global:
            return kv_global[name]
        for obj_dict in kv_by_object.values():
            if name in obj_dict:
                return obj_dict[name]
        return None

    parsed: dict[str, Any] = {
        "path": str(lbl_path),
        "scaling_factor_raw": lookup("SCALING_FACTOR"),
        "scaling_factor": _parse_number(lookup("SCALING_FACTOR") or ""),
        "offset_raw": lookup("OFFSET"),
        "offset": _parse_number(lookup("OFFSET") or ""),
        "missing_constant_raw": lookup("MISSING_CONSTANT"),
        "missing_constant": _parse_number(lookup("MISSING_CONSTANT") or ""),
        "derived_minimum_raw": lookup("DERIVED_MINIMUM"),
        "derived_minimum": _parse_number(lookup("DERIVED_MINIMUM") or ""),
        "derived_maximum_raw": lookup("DERIVED_MAXIMUM"),
        "derived_maximum": _parse_number(lookup("DERIVED_MAXIMUM") or ""),
        "minimum_raw": lookup("MINIMUM"),
        "minimum": _parse_number(lookup("MINIMUM") or ""),
        "maximum_raw": lookup("MAXIMUM"),
        "maximum": _parse_number(lookup("MAXIMUM") or ""),
        "lines": _parse_number(lookup("LINES") or ""),
        "line_samples": _parse_number(lookup("LINE_SAMPLES") or ""),
        "sample_bits": _parse_number(lookup("SAMPLE_BITS") or ""),
        "sample_type": (lookup("SAMPLE_TYPE") or "").strip('"') or None,
        "unit": (lookup("UNIT") or "").strip('"') or None,
        "map_projection_type": (lookup("MAP_PROJECTION_TYPE", ("IMAGE_MAP_PROJECTION",)) or "").strip('"') or None,
        "map_scale_raw": lookup("MAP_SCALE", ("IMAGE_MAP_PROJECTION",)),
        "map_scale": _parse_number(lookup("MAP_SCALE", ("IMAGE_MAP_PROJECTION",)) or ""),
        "center_latitude": _parse_number(lookup("CENTER_LATITUDE", ("IMAGE_MAP_PROJECTION",)) or ""),
        "center_longitude": _parse_number(lookup("CENTER_LONGITUDE", ("IMAGE_MAP_PROJECTION",)) or ""),
        "a_axis_radius": _parse_number(lookup("A_AXIS_RADIUS", ("IMAGE_MAP_PROJECTION",)) or ""),
        "b_axis_radius": _parse_number(lookup("B_AXIS_RADIUS", ("IMAGE_MAP_PROJECTION",)) or ""),
        "c_axis_radius": _parse_number(lookup("C_AXIS_RADIUS", ("IMAGE_MAP_PROJECTION",)) or ""),
        "columns": [
            {
                "name": col.get("NAME", "").strip('"').strip(),
                "column_number": _parse_number(col.get("COLUMN_NUMBER", "")),
                "start_byte": _parse_number(col.get("START_BYTE", "")),
                "bytes": _parse_number(col.get("BYTES", "")),
                "data_type": col.get("DATA_TYPE", "").strip('"').strip(),
                "missing_constant": _parse_number(col.get("MISSING_CONSTANT", "")),
                "unit": col.get("UNIT", "").strip('"').strip(),
            }
            for col in columns
        ],
        "mentions_planetary_radius": "PLANETARY_RADIUS" in text.upper(),
        "mentions_height_formula": bool(re.search(r"HEIGHT\s*=\s*DN\s*\*\s*SCALING_FACTOR", text, re.IGNORECASE)),
    }
    return parsed


def extract_sphere_radius_m(crs: CRS | None) -> float:
    """Derive sphere radius in meters from a rasterio/pyproj CRS."""
    if crs is None:
        return DEFAULT_LUNAR_RADIUS_M
    try:
        pcrs = pyproj.CRS.from_wkt(crs.to_wkt())
        if pcrs.ellipsoid is not None and pcrs.ellipsoid.semi_major_metre:
            return float(pcrs.ellipsoid.semi_major_metre)
    except Exception:
        pass
    try:
        d = crs.to_dict()
        for key in ("R", "a"):
            if key in d and d[key]:
                return float(d[key])
    except Exception:
        pass
    return DEFAULT_LUNAR_RADIUS_M


def make_geo_to_proj_transformer(target_crs: CRS, radius_m: float) -> pyproj.Transformer:
    """Create Transformer from Moon geographic lon/lat (same sphere R) to ``target_crs``."""
    geo_crs = pyproj.CRS.from_proj4(f"+proj=longlat +R={radius_m} +no_defs +type=crs")
    dst_crs = pyproj.CRS.from_wkt(target_crs.to_wkt())
    return pyproj.Transformer.from_crs(geo_crs, dst_crs, always_xy=True)


def make_crs_transformer(src_crs: CRS, dst_crs: CRS) -> pyproj.Transformer:
    return pyproj.Transformer.from_crs(
        pyproj.CRS.from_wkt(src_crs.to_wkt()),
        pyproj.CRS.from_wkt(dst_crs.to_wkt()),
        always_xy=True,
    )


def compute_array_stats(arr: np.ndarray, valid_mask: np.ndarray | None = None) -> dict[str, Any]:
    """Compute summary statistics over valid finite pixels without copying full array unnecessarily."""
    total_px = int(arr.size)
    if valid_mask is None:
        valid = arr[np.isfinite(arr)]
    else:
        valid = arr[valid_mask & np.isfinite(arr)]
    valid_px = int(valid.size)
    if valid_px == 0:
        return {
            "total_pixels": total_px,
            "valid_pixels": 0,
            "nodata_pixels": total_px,
            "valid_pct": 0.0,
            "min": None,
            "p5": None,
            "median": None,
            "p95": None,
            "max": None,
            "mean": None,
            "std": None,
        }
    p5, p50, p95 = np.percentile(valid, [5.0, 50.0, 95.0])
    return {
        "total_pixels": total_px,
        "valid_pixels": valid_px,
        "nodata_pixels": total_px - valid_px,
        "valid_pct": 100.0 * valid_px / total_px if total_px else 0.0,
        "min": float(np.min(valid)),
        "p5": float(p5),
        "median": float(p50),
        "p95": float(p95),
        "max": float(np.max(valid)),
        "mean": float(np.mean(valid)),
        "std": float(np.std(valid)),
    }


def bounds_dict(b: Any) -> dict[str, float]:
    return {"left": float(b.left), "bottom": float(b.bottom), "right": float(b.right), "top": float(b.top)}


def box_contains_box(outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]) -> bool:
    return (
        inner[0] >= outer[0]
        and inner[1] >= outer[1]
        and inner[2] <= outer[2]
        and inner[3] <= outer[3]
    )


def box_contains_point(box: tuple[float, float, float, float], x: float, y: float) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def transform_bounds_corners(
    bounds: tuple[float, float, float, float],
    transformer: pyproj.Transformer,
    samples_per_edge: int = 8,
) -> tuple[float, float, float, float]:
    """Transform bounding box edges accurately between CRSs."""
    xmin, ymin, xmax, ymax = bounds
    xs = np.concatenate([
        np.linspace(xmin, xmax, samples_per_edge),
        np.full(samples_per_edge, xmax),
        np.linspace(xmax, xmin, samples_per_edge),
        np.full(samples_per_edge, xmin),
    ])
    ys = np.concatenate([
        np.full(samples_per_edge, ymin),
        np.linspace(ymin, ymax, samples_per_edge),
        np.full(samples_per_edge, ymax),
        np.linspace(ymax, ymin, samples_per_edge),
    ])
    tx, ty = transformer.transform(xs, ys)
    return float(np.min(tx)), float(np.min(ty)), float(np.max(tx)), float(np.max(ty))


def compute_pixel_aligned_window(
    src: rasterio.DatasetReader,
    xmin: float,
    ymin: float,
    xmax: float,
    ymax: float,
) -> tuple[Window, bool]:
    """Compute an exact native-grid pixel-aligned window clipped to raster dimensions."""
    raw_win = from_bounds(xmin, ymin, xmax, ymax, transform=src.transform)
    res_x = abs(float(src.res[0]))
    res_y = abs(float(src.res[1]))

    col_off = int(round(raw_win.col_off))
    row_off = int(round(raw_win.row_off))
    width = int(round((xmax - xmin) / res_x))
    height = int(round((ymax - ymin) / res_y))

    requested = Window(col_off=col_off, row_off=row_off, width=width, height=height)
    full = Window(col_off=0, row_off=0, width=src.width, height=src.height)
    try:
        clipped = requested.intersection(full)
    except rasterio.errors.WindowError:
        return Window(col_off=0, row_off=0, width=0, height=0), True

    was_truncated = (
        clipped.col_off != requested.col_off
        or clipped.row_off != requested.row_off
        or clipped.width != requested.width
        or clipped.height != requested.height
    )
    return clipped, was_truncated


def _normalize_lon_360(lon_deg: float) -> float:
    return lon_deg % 360.0


def _fmt_num(val: float | None, digits: int = 1) -> str:
    return "n/a" if val is None else f"{val:,.{digits}f}"


# ---------------------------------------------------------------------------
# 1. PDS LOLA DEM inspection and clipping (low-RAM + OFFSET trap protection)
# ---------------------------------------------------------------------------
def process_lola_pds(
    raw_dir: Path,
    processed_dir: Path,
    warnings_list: list[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Inspect and clip PDS LOLA ``.lbl/.img`` DEMs into float32 GeoTIFFs."""
    results: dict[str, Any] = {}
    ref_info: dict[str, Any] = {}

    if not raw_dir.exists():
        msg = f"LOLA PDS directory not found: {raw_dir}"
        LOG.warning(msg)
        warnings_list.append(msg)
        return results, ref_info

    for spec in CLIP_SPECS:
        key = spec["key"]
        lbl_path = raw_dir / spec["lbl_name"]
        if not lbl_path.exists():
            matches = sorted(raw_dir.rglob(spec["lbl_name"]))
            if matches:
                lbl_path = matches[0]
            else:
                msg = f"Missing PDS LOLA label: {raw_dir / spec['lbl_name']}"
                LOG.warning(msg)
                warnings_list.append(msg)
                results[key] = {"status": "missing", "expected_path": str(raw_dir / spec["lbl_name"])}
                continue

        img_candidate = lbl_path.with_suffix(".img")
        if not img_candidate.exists() and not lbl_path.with_suffix(".IMG").exists():
            msg = f"Missing companion PDS LOLA .img for {lbl_path.name}: {img_candidate} (skipping until download completes)"
            LOG.warning(msg)
            warnings_list.append(msg)
            results[key] = {"status": "missing_img", "expected_path": str(img_candidate)}
            continue

        LOG.info("=" * 72)
        LOG.info("Inspecting PDS LOLA DEM: %s", lbl_path)
        lbl_meta = parse_pds3_label(lbl_path)
        LOG.info(
            "  .lbl parsed: SCALING_FACTOR=%s | OFFSET=%s | MISSING_CONSTANT=%s | "
            "DERIVED_MIN=%s | DERIVED_MAX=%s | MIN=%s | MAX=%s | UNIT=%s",
            lbl_meta["scaling_factor_raw"],
            lbl_meta["offset_raw"],
            lbl_meta["missing_constant_raw"],
            lbl_meta["derived_minimum_raw"],
            lbl_meta["derived_maximum_raw"],
            lbl_meta["minimum_raw"],
            lbl_meta["maximum_raw"],
            lbl_meta["unit"],
        )

        with rasterio.open(lbl_path) as src:
            crs = src.crs
            radius_m = extract_sphere_radius_m(crs)
            res_x, res_y = abs(float(src.res[0])), abs(float(src.res[1]))
            src_scales = list(src.scales) if src.scales else []
            src_offsets = list(src.offsets) if src.offsets else []

            LOG.info(
                "  rasterio: shape=%dx%d | dtype=%s | res=%.3fx%.3f m | nodata=%s | scales=%s | offsets=%s",
                src.height,
                src.width,
                src.dtypes[0],
                res_x,
                res_y,
                src.nodata,
                src_scales,
                src_offsets,
            )
            LOG.info("  CRS sphere R=%.1f m | bounds=%s", radius_m, bounds_dict(src.bounds))

            if (src.height, src.width) != spec["expected_shape"]:
                msg = (
                    f"{key}: shape {(src.height, src.width)} differs from expected "
                    f"{spec['expected_shape']}"
                )
                LOG.warning(msg)
                warnings_list.append(msg)

            # Determine effective scale/offset (explicitly checking .lbl vs rasterio)
            lbl_scale = float(lbl_meta["scaling_factor"]) if lbl_meta["scaling_factor"] is not None else None
            rio_scale = float(src_scales[0]) if src_scales else None
            if lbl_scale is not None and rio_scale is not None and not math.isclose(lbl_scale, rio_scale, rel_tol=1e-6):
                msg = f"{key}: SCALING_FACTOR mismatch (.lbl={lbl_scale} vs rasterio={rio_scale}); using .lbl"
                LOG.warning(msg)
                warnings_list.append(msg)
            scale = lbl_scale if lbl_scale is not None else (rio_scale if rio_scale not in (None, 0.0) else 0.5)
            if lbl_scale is None and rio_scale is None:
                msg = f"{key}: SCALING_FACTOR missing in both .lbl and rasterio; falling back to 0.5"
                LOG.warning(msg)
                warnings_list.append(msg)

            lbl_offset = float(lbl_meta["offset"]) if lbl_meta["offset"] is not None else None
            rio_offset = float(src_offsets[0]) if src_offsets else None
            if lbl_offset is not None and rio_offset is not None and not math.isclose(lbl_offset, rio_offset, rel_tol=1e-6):
                msg = f"{key}: OFFSET mismatch (.lbl={lbl_offset} vs rasterio={rio_offset}); recording .lbl"
                LOG.warning(msg)
                warnings_list.append(msg)
            offset_m = lbl_offset if lbl_offset is not None else (rio_offset if rio_offset is not None else DEFAULT_LUNAR_RADIUS_M)

            if crs is None:
                msg = f"{key}: CRS is None — cannot project Faustini coordinates reliably."
                LOG.error(msg)
                warnings_list.append(msg)
                results[key] = {"status": "error", "error": msg, "lbl_metadata": lbl_meta}
                continue

            # Project verified lunar coordinates using exact sphere R from dataset CRS
            transformer = make_geo_to_proj_transformer(crs, radius_m)
            cx, cy = transformer.transform(FAUSTINI_CENTER_LON, FAUSTINI_CENTER_LAT)
            s7_x, s7_y = transformer.transform(STAGE7_REF_LON, STAGE7_REF_LAT)
            mal_x, mal_y = transformer.transform(MALINKIN_LON, MALINKIN_LAT)
            f2_x, f2_y = transformer.transform(FAUSTINI_F2_LON, FAUSTINI_F2_LAT)
            offset_dx = float(s7_x - cx)
            offset_dy = float(s7_y - cy)
            offset_dist_m = math.hypot(offset_dx, offset_dy)

            half = spec["box_size_m"] / 2.0
            req_box = (float(cx - half), float(cy - half), float(cx + half), float(cy + half))
            win, was_truncated = compute_pixel_aligned_window(src, *req_box)
            if win.width <= 0 or win.height <= 0:
                msg = f"{key}: Requested Faustini box {req_box} does not intersect raster bounds {src.bounds}"
                LOG.error(msg)
                warnings_list.append(msg)
                results[key] = {"status": "error", "error": msg}
                continue
            if was_truncated:
                msg = f"{key}: Clipped window was truncated at raster boundary (got {win.width}x{win.height} px)."
                LOG.warning(msg)
                warnings_list.append(msg)

            LOG.info(
                "  Faustini center (-87.2°, 80.0°E) -> X=%.2f m, Y=%.2f m | "
                "Stage-7 (-87.2°, 84.3°E) offset=%.1f m (dX=%.1f, dY=%.1f)",
                cx,
                cy,
                offset_dist_m,
                offset_dx,
                offset_dy,
            )
            LOG.info(
                "  Reading LOW-RAM window: col=%d row=%d w=%d h=%d (%.1f MB int16 eq.)",
                win.col_off,
                win.row_off,
                win.width,
                win.height,
                (win.width * win.height * 2) / (1024 * 1024),
            )

            # Read raw DN unmasked so we control nodata masking and OFFSET handling explicitly
            raw = src.read(1, window=win, masked=False)
            out_transform = src.window_transform(win)
            raw_dtype = raw.dtype
            raw_min = float(np.nanmin(raw)) if raw.size else None
            raw_max = float(np.nanmax(raw)) if raw.size else None
            raw_med = float(np.nanmedian(raw)) if raw.size else None
            LOG.info("  Raw read dtype=%s | min=%s median=%s max=%s", raw_dtype, raw_min, raw_med, raw_max)

            # Build nodata mask BEFORE scaling
            invalid = np.zeros(raw.shape, dtype=bool)
            nodata_candidates: list[float] = []
            if src.nodata is not None:
                nodata_candidates.append(float(src.nodata))
            if lbl_meta["missing_constant"] is not None:
                nodata_candidates.append(float(lbl_meta["missing_constant"]))
            for nd in nodata_candidates:
                invalid |= raw == nd

            if np.issubdtype(raw_dtype, np.integer):
                if raw_dtype == np.int16 and -32768 not in nodata_candidates:
                    n_sentinel = int(np.sum(raw == -32768))
                    if n_sentinel > 0:
                        msg = (
                            f"{key}: Found {n_sentinel} pixels equal to -32768 not declared as nodata; "
                            "masking as nodata (since -32768 * 0.5 = -16,384 m is non-physical)."
                        )
                        LOG.warning(msg)
                        warnings_list.append(msg)
                        invalid |= raw == -32768
                # Explicit relative height conversion: HEIGHT = DN * SCALING_FACTOR (NO OFFSET!)
                elev = raw.astype(np.float32) * np.float32(scale)
                conversion_mode = f"raw_{raw_dtype.name}_times_scale_no_offset (scale={scale})"
            else:
                invalid |= ~np.isfinite(raw)
                finite_vals = raw[~invalid]
                med_abs = float(np.abs(np.median(finite_vals))) if finite_vals.size else 0.0
                if med_abs > OFFSET_TRAP_ABS_LIMIT_M:
                    msg = (
                        f"{key}: rasterio returned float array with median |value|={med_abs:,.1f} m "
                        f"(near planetary radius OFFSET={offset_m:,.1f} m)! Subtracting OFFSET to recover "
                        "elevation relative to 1737.4 km sphere."
                    )
                    LOG.warning(msg)
                    warnings_list.append(msg)
                    elev = (raw.astype(np.float64) - offset_m).astype(np.float32)
                    conversion_mode = f"float_planetary_radius_minus_offset (offset={offset_m})"
                else:
                    msg = (
                        f"{key}: rasterio returned float array (median |val|={med_abs:,.1f} m) instead of "
                        "raw integer DN; keeping as relative elevation meters."
                    )
                    LOG.warning(msg)
                    warnings_list.append(msg)
                    elev = raw.astype(np.float32)
                    conversion_mode = "float_passthrough_relative_m"

            valid_mask = (~invalid) & np.isfinite(elev)
            full_stats = compute_array_stats(elev, valid_mask)

            # Central Faustini floor stats (circle R=15 km around (-87.2°, 80.0°E))
            # Use strided index grid to keep RAM low
            rows = np.arange(elev.shape[0], dtype=np.float64) + 0.5
            cols = np.arange(elev.shape[1], dtype=np.float64) + 0.5
            px_x = out_transform.c + cols * out_transform.a
            px_y = out_transform.f + rows * out_transform.e
            dist_sq = (px_x[None, :] - cx) ** 2 + (px_y[:, None] - cy) ** 2
            floor_mask = valid_mask & (dist_sq <= FAUSTINI_FLOOR_RADIUS_M**2)
            floor_stats = compute_array_stats(elev, floor_mask)

            # Explicit sanity checks for the PDS3 OFFSET trap and Faustini floor range
            min_e = full_stats["min"]
            max_e = full_stats["max"]
            floor_min_e = floor_stats["min"]

            offset_trap_ok = (
                min_e is not None
                and max_e is not None
                and abs(min_e) < OFFSET_TRAP_ABS_LIMIT_M
                and abs(max_e) < OFFSET_TRAP_ABS_LIMIT_M
            )
            if not offset_trap_ok:
                msg = (
                    f"{key}: FAILED OFFSET-TRAP CHECK! Elevations [{_fmt_num(min_e)}, {_fmt_num(max_e)}] m "
                    "look like planetary radius rather than meters above 1737.4 km sphere!"
                )
                LOG.error(msg)
                warnings_list.append(msg)

            floor_range_status = "fail"
            if offset_trap_ok and floor_min_e is not None:
                if FAUSTINI_FLOOR_MIN_WARN_LOW_M <= floor_min_e <= FAUSTINI_FLOOR_MIN_WARN_HIGH_M:
                    floor_range_status = "pass"
                else:
                    floor_range_status = "warn"
                    msg = (
                        f"{key}: Faustini central-15km min elevation ({floor_min_e:,.1f} m) is outside "
                        f"expected [{FAUSTINI_FLOOR_MIN_WARN_LOW_M:,.0f}, {FAUSTINI_FLOOR_MIN_WARN_HIGH_M:,.0f}] m."
                    )
                    LOG.warning(msg)
                    warnings_list.append(msg)

            LOG.info(
                "  Converted elev (m rel. 1737.4 km): full=[%s, med %s, %s] | "
                "central-15km min=%s max=%s | offset_trap_check=%s | floor_check=%s",
                _fmt_num(full_stats["min"]),
                _fmt_num(full_stats["median"]),
                _fmt_num(full_stats["max"]),
                _fmt_num(floor_stats["min"]),
                _fmt_num(floor_stats["max"]),
                "PASS" if offset_trap_ok else "FAIL",
                floor_range_status.upper(),
            )

            # Write verified float32 GeoTIFF (deflate, tiled, exact native transform & CRS)
            out_path = processed_dir / spec["output_name"]
            out_arr = np.where(valid_mask, elev, np.float32(OUT_NODATA)).astype(np.float32)
            out_bounds = rasterio.transform.array_bounds(out_arr.shape[0], out_arr.shape[1], out_transform)
            out_box = (float(out_bounds[0]), float(out_bounds[1]), float(out_bounds[2]), float(out_bounds[3]))

            profile = {
                "driver": "GTiff",
                "dtype": "float32",
                "width": int(out_arr.shape[1]),
                "height": int(out_arr.shape[0]),
                "count": 1,
                "crs": crs,
                "transform": out_transform,
                "nodata": OUT_NODATA,
                "compress": "deflate",
                "predictor": 3,
                "tiled": True,
                "blockxsize": 256,
                "blockysize": 256,
                "BIGTIFF": "IF_SAFER",
            }
            with rasterio.open(out_path, "w", **profile) as dst:
                dst.write(out_arr, 1)
                dst.set_band_description(1, "Elevation above 1737.4 km reference sphere (m)")
                dst.update_tags(
                    SOURCE_FILE=lbl_path.name,
                    ELEVATION_DATUM=f"meters above {radius_m:.1f} m reference sphere",
                    SCALING_FACTOR=str(scale),
                    PDS_OFFSET_NOT_APPLIED=str(offset_m),
                    CONVERSION_MODE=conversion_mode,
                    CENTER_LAT_DEG=str(FAUSTINI_CENTER_LAT),
                    CENTER_LON_E_DEG=str(FAUSTINI_CENTER_LON),
                )

            LOG.info("  Wrote clipped GeoTIFF: %s (%.1f MB)", out_path, out_path.stat().st_size / (1024 * 1024))

            containment = {
                "faustini_center_in_box": box_contains_point(out_box, float(cx), float(cy)),
                "stage7_ref_in_box": box_contains_point(out_box, float(s7_x), float(s7_y)),
                "malinkin_center_in_box": box_contains_point(out_box, float(mal_x), float(mal_y)),
                "faustini_f2_in_box": box_contains_point(out_box, float(f2_x), float(f2_y)),
            }

            results[key] = {
                "status": "ok" if offset_trap_ok else "fail",
                "source_lbl": str(lbl_path),
                "output_tif": str(out_path),
                "output_size_mb": round(out_path.stat().st_size / (1024 * 1024), 2),
                "crs_wkt": crs.to_wkt(),
                "crs_proj4": crs.to_proj4(),
                "sphere_radius_m": radius_m,
                "source_shape": [int(src.height), int(src.width)],
                "source_resolution_m": [res_x, res_y],
                "source_dtype": str(src.dtypes[0]),
                "source_nodata": src.nodata,
                "source_bounds": bounds_dict(src.bounds),
                "rasterio_scales": src_scales,
                "rasterio_offsets": src_offsets,
                "lbl_metadata": {k: v for k, v in lbl_meta.items() if k != "columns"},
                "effective_scale_applied": scale,
                "pds_offset_m_not_applied": offset_m,
                "conversion_mode": conversion_mode,
                "raw_window_stats": {"dtype": str(raw_dtype), "min": raw_min, "median": raw_med, "max": raw_max},
                "clipped_window": {
                    "col_off": int(win.col_off),
                    "row_off": int(win.row_off),
                    "width": int(win.width),
                    "height": int(win.height),
                    "truncated_at_edge": was_truncated,
                },
                "clipped_bounds": {
                    "left": out_box[0],
                    "bottom": out_box[1],
                    "right": out_box[2],
                    "top": out_box[3],
                },
                "clipped_transform": list(out_transform)[:6],
                "full_box_elevation_m_stats": full_stats,
                "central_15km_elevation_m_stats": floor_stats,
                "sanity_checks": {
                    "offset_trap_pass": offset_trap_ok,
                    "faustini_floor_range_status": floor_range_status,
                    "expected_floor_min_range_m": [FAUSTINI_FLOOR_MIN_WARN_LOW_M, FAUSTINI_FLOOR_MIN_WARN_HIGH_M],
                },
                "containment": containment,
                "projected_points_m": {
                    "faustini_center": {"x": float(cx), "y": float(cy)},
                    "stage7_ref": {"x": float(s7_x), "y": float(s7_y)},
                    "stage7_minus_faustini_m": {"dx": offset_dx, "dy": offset_dy, "distance_m": offset_dist_m},
                    "malinkin_center": {"x": float(mal_x), "y": float(mal_y), "diameter_km": MALINKIN_DIAM_KM},
                },
            }

            # Keep 10m CRS/box as primary reference (fallback to 20m if 10m missing)
            if key == "ldem_85s_10m" or not ref_info:
                ref_info = {
                    "source_key": key,
                    "crs": crs,
                    "radius_m": radius_m,
                    "box_m": out_box,
                    "cx": float(cx),
                    "cy": float(cy),
                    "s7_x": float(s7_x),
                    "s7_y": float(s7_y),
                    "mal_x": float(mal_x),
                    "mal_y": float(mal_y),
                    "offset_dist_m": offset_dist_m,
                }

    return results, ref_info


# ---------------------------------------------------------------------------
# 2. PGDA LM7 5 m/px GeoTIFF inspection
# ---------------------------------------------------------------------------
def find_lm7_layer(lm7_dir: Path, token: str, preferred_name: str) -> Path | None:
    """Locate an LM7 GeoTIFF by exact preferred name, short name, or bounded suffix."""
    exact = lm7_dir / preferred_name
    if exact.exists():
        return exact
    short = lm7_dir / f"{token}.tif"
    if short.exists():
        return short
    pattern = re.compile(rf"(?:^|[_\-]){re.escape(token)}\.tif$", re.IGNORECASE)
    matches = sorted(p for p in lm7_dir.rglob("*.tif") if pattern.search(p.name))
    return matches[0] if matches else None


def inspect_lm7(
    lm7_dir: Path,
    lola_results: dict[str, Any],
    ref_info: dict[str, Any],
    warnings_list: list[str],
) -> tuple[dict[str, Any], dict[str, Path], tuple[float, float, float, float] | None]:
    """Verify PGDA LM7 5 m/px GeoTIFFs and check containment inside Faustini clipped boxes."""
    summary: dict[str, Any] = {"layers": {}, "alignment_ok": None, "containment_in_lola_boxes": {}}
    layer_paths: dict[str, Path] = {}
    lm7_bounds_in_ref: tuple[float, float, float, float] | None = None

    if not lm7_dir.exists():
        msg = f"PGDA LM7 directory not found: {lm7_dir}"
        LOG.warning(msg)
        warnings_list.append(msg)
        summary["status"] = "missing"
        return summary, layer_paths, lm7_bounds_in_ref

    LOG.info("=" * 72)
    LOG.info("Inspecting PGDA LM7 5 m/px GeoTIFFs in %s", lm7_dir)

    shapes_transforms: list[tuple[tuple[int, int], tuple[float, ...], str]] = []
    for token, preferred_name, required in LM7_LAYERS:
        path = find_lm7_layer(lm7_dir, token, preferred_name)
        if path is None:
            level = LOG.warning if required else LOG.info
            msg = f"LM7 layer '{token}' not found (expected {preferred_name})"
            level("  %s", msg)
            if required:
                warnings_list.append(msg)
            summary["layers"][token] = {"status": "missing", "expected_name": preferred_name}
            continue

        layer_paths[token] = path
        with rasterio.open(path) as src:
            crs = src.crs
            res_x, res_y = abs(float(src.res[0])), abs(float(src.res[1]))
            b = src.bounds
            raw_box = (float(b.left), float(b.bottom), float(b.right), float(b.top))
            shapes_transforms.append(((src.height, src.width), tuple(src.transform)[:6], crs.to_wkt() if crs else ""))

            # Compute stats safely (full read if <= 120M px, else block-sampled)
            npx = src.height * src.width
            if npx <= 120_000_000:
                arr = src.read(1, masked=False)
                valid = np.isfinite(arr)
                if src.nodata is not None:
                    valid &= arr != src.nodata
                stats = compute_array_stats(arr, valid)
                stats_mode = "exact_full_array"
            else:
                # Strided low-RAM sampling for unexpectedly huge GeoTIFFs
                stride = int(math.ceil(math.sqrt(npx / 25_000_000)))
                arr = src.read(
                    1,
                    out_shape=(max(1, src.height // stride), max(1, src.width // stride)),
                    masked=False,
                )
                valid = np.isfinite(arr)
                if src.nodata is not None:
                    valid &= arr != src.nodata
                stats = compute_array_stats(arr, valid)
                stats_mode = f"strided_subsample_x{stride}"

            LOG.info(
                "  %s (%s): shape=%dx%d | res=%.3fx%.3f m | dtype=%s | min=%s med=%s max=%s | valid=%.2f%%",
                token,
                path.name,
                src.height,
                src.width,
                res_x,
                res_y,
                src.dtypes[0],
                _fmt_num(stats["min"], 2),
                _fmt_num(stats["median"], 2),
                _fmt_num(stats["max"], 2),
                stats["valid_pct"],
            )

            if token == "surf" and stats["min"] is not None and abs(stats["min"]) > OFFSET_TRAP_ABS_LIMIT_M:
                msg = f"LM7 surf min elevation ({stats['min']:,.1f} m) looks like planetary radius, not height!"
                LOG.warning(msg)
                warnings_list.append(msg)

            layer_info: dict[str, Any] = {
                "status": "ok",
                "path": str(path),
                "shape": [int(src.height), int(src.width)],
                "resolution_m": [res_x, res_y],
                "dtype": str(src.dtypes[0]),
                "nodata": src.nodata,
                "crs_wkt": crs.to_wkt() if crs else None,
                "crs_proj4": crs.to_proj4() if crs else None,
                "sphere_radius_m": extract_sphere_radius_m(crs),
                "bounds": bounds_dict(b),
                "transform": list(src.transform)[:6],
                "stats_mode": stats_mode,
                "stats": stats,
            }
            summary["layers"][token] = layer_info

            # Project LM7 primary bounds into LOLA boxes for containment verification
            if token == "surf" or (lm7_bounds_in_ref is None and token in ("slp", "toterr")):
                if crs is not None and ref_info.get("crs") is not None:
                    tr = make_crs_transformer(crs, ref_info["crs"])
                    lm7_bounds_in_ref = transform_bounds_corners(raw_box, tr)
                else:
                    lm7_bounds_in_ref = raw_box

                for lola_key, lola_entry in lola_results.items():
                    if lola_entry.get("status") not in ("ok", "fail") or "clipped_bounds" not in lola_entry:
                        continue
                    cb = lola_entry["clipped_bounds"]
                    lola_box = (cb["left"], cb["bottom"], cb["right"], cb["top"])
                    if crs is not None and lola_entry.get("crs_wkt"):
                        tr_lola = make_crs_transformer(crs, CRS.from_wkt(lola_entry["crs_wkt"]))
                        lm7_in_lola = transform_bounds_corners(raw_box, tr_lola)
                    else:
                        lm7_in_lola = raw_box
                    inside = box_contains_box(lola_box, lm7_in_lola)
                    summary["containment_in_lola_boxes"][lola_key] = {
                        "lm7_bounds_in_lola_crs": {
                            "left": lm7_in_lola[0],
                            "bottom": lm7_in_lola[1],
                            "right": lm7_in_lola[2],
                            "top": lm7_in_lola[3],
                        },
                        "fully_inside_clipped_box": inside,
                    }
                    LOG.info("  LM7 Rim A fully inside %s clipped box: %s", lola_key, inside)

    if len(shapes_transforms) >= 2:
        ref_shape, ref_tr, _ = shapes_transforms[0]
        aligned = all(s == ref_shape and all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(t, ref_tr)) for s, t, _ in shapes_transforms[1:])
        summary["alignment_ok"] = aligned
        if not aligned:
            msg = "LM7 layers do not share identical shape/transform grids!"
            LOG.warning(msg)
            warnings_list.append(msg)

    summary["status"] = "ok" if layer_paths else "missing"
    return summary, layer_paths, lm7_bounds_in_ref


# ---------------------------------------------------------------------------
# 3. Diviner thermal products (GDR L3 rasters + streamed PRP table)
# ---------------------------------------------------------------------------
def inspect_diviner_gdr_l3(
    diviner_dir: Path,
    ref_info: dict[str, Any],
    warnings_list: list[str],
) -> dict[str, Any]:
    """Inspect Diviner GDR L3 ``.lbl`` rasters (TBOL K) using low-RAM windowed reads."""
    gdr_dir = diviner_dir / "gdr_l3"
    lbl_files: list[Path] = []
    if gdr_dir.exists():
        lbl_files = sorted(gdr_dir.rglob("*.lbl"))
    else:
        lbl_files = sorted(
            p for p in diviner_dir.rglob("*.lbl")
            if "prp" not in p.parts and "dlre_prp" not in p.name.lower()
        )

    if not lbl_files:
        LOG.info("No Diviner GDR L3 .lbl rasters found under %s", diviner_dir)
        return {"status": "missing", "files": []}

    LOG.info("=" * 72)
    LOG.info("Inspecting %d Diviner GDR L3 raster(s)", len(lbl_files))
    out_files: list[dict[str, Any]] = []

    for lbl_path in lbl_files:
        lbl_meta = parse_pds3_label(lbl_path)
        try:
            with rasterio.open(lbl_path) as src:
                crs = src.crs
                radius_m = extract_sphere_radius_m(crs)
                res_x, res_y = abs(float(src.res[0])), abs(float(src.res[1]))
                src_scales = list(src.scales) if src.scales else []
                src_offsets = list(src.offsets) if src.offsets else []

                scale = (
                    float(lbl_meta["scaling_factor"])
                    if lbl_meta["scaling_factor"] is not None
                    else (float(src_scales[0]) if src_scales else DIVINER_GDR_DEFAULT_SCALE)
                )
                offset = (
                    float(lbl_meta["offset"])
                    if lbl_meta["offset"] is not None
                    else (float(src_offsets[0]) if src_offsets else 0.0)
                )
                missing = (
                    float(lbl_meta["missing_constant"])
                    if lbl_meta["missing_constant"] is not None
                    else (float(src.nodata) if src.nodata is not None else float(DIVINER_GDR_DEFAULT_MISSING))
                )

                LOG.info(
                    "  %s: shape=%dx%d | res=%.2fx%.2f | dtype=%s | scale=%s | offset=%s | missing=%s",
                    lbl_path.name,
                    src.height,
                    src.width,
                    res_x,
                    res_y,
                    src.dtypes[0],
                    scale,
                    offset,
                    missing,
                )

                # Compute Faustini clipping window in Diviner CRS
                if crs is None:
                    msg = f"Diviner GDR L3 {lbl_path.name}: CRS is None; skipping Faustini clip."
                    LOG.warning(msg)
                    warnings_list.append(msg)
                    out_files.append({"path": str(lbl_path), "status": "error", "error": msg})
                    continue

                if ref_info.get("crs") is not None and ref_info.get("box_m") is not None:
                    tr = make_crs_transformer(ref_info["crs"], crs)
                    div_box = transform_bounds_corners(ref_info["box_m"], tr)
                else:
                    geo_tr = make_geo_to_proj_transformer(crs, radius_m)
                    div_box = transform_bounds_corners(
                        (DIVINER_GEO_LON_MIN, DIVINER_GEO_LAT_MIN, DIVINER_GEO_LON_MAX, DIVINER_GEO_LAT_MAX),
                        geo_tr,
                    )

                win, truncated = compute_pixel_aligned_window(src, *div_box)
                if win.width <= 0 or win.height <= 0:
                    msg = f"Diviner GDR L3 {lbl_path.name}: Faustini box {div_box} does not overlap raster."
                    LOG.warning(msg)
                    warnings_list.append(msg)
                    out_files.append({"path": str(lbl_path), "status": "no_overlap"})
                    continue

                raw = src.read(1, window=win, masked=False)
                invalid = (raw == missing) | (~np.isfinite(raw) if np.issubdtype(raw.dtype, np.floating) else False)
                if np.issubdtype(raw.dtype, np.integer):
                    tbol = raw.astype(np.float32) * np.float32(scale) + np.float32(offset)
                else:
                    tbol = raw.astype(np.float32)
                    # Guard against unscaled float raw DN
                    finite_vals = tbol[~invalid]
                    if finite_vals.size and float(np.median(finite_vals)) > 500.0:
                        msg = (
                            f"Diviner GDR L3 {lbl_path.name}: median float value > 500 K; "
                            f"applying scale={scale}, offset={offset}."
                        )
                        LOG.warning(msg)
                        warnings_list.append(msg)
                        tbol = tbol * np.float32(scale) + np.float32(offset)

                valid_mask = (~invalid) & np.isfinite(tbol)
                stats = compute_array_stats(tbol, valid_mask)
                valid_vals = tbol[valid_mask]
                pct_lt_110 = float(100.0 * np.sum(valid_vals < DIVINER_COLD_THRESHOLD_K) / valid_vals.size) if valid_vals.size else None

                LOG.info(
                    "    Faustini window %dx%d (truncated=%s): TBOL min=%s med=%s max=%s K | %%<110K=%s%%",
                    win.width,
                    win.height,
                    truncated,
                    _fmt_num(stats["min"], 2),
                    _fmt_num(stats["median"], 2),
                    _fmt_num(stats["max"], 2),
                    _fmt_num(pct_lt_110, 2),
                )

                out_files.append({
                    "path": str(lbl_path),
                    "status": "ok",
                    "crs_wkt": crs.to_wkt(),
                    "crs_proj4": crs.to_proj4(),
                    "resolution": [res_x, res_y],
                    "shape": [int(src.height), int(src.width)],
                    "dtype": str(src.dtypes[0]),
                    "nodata": src.nodata,
                    "rasterio_scales": src_scales,
                    "rasterio_offsets": src_offsets,
                    "effective_scale": scale,
                    "effective_offset": offset,
                    "effective_missing": missing,
                    "lbl_metadata": {k: v for k, v in lbl_meta.items() if k != "columns"},
                    "window": {
                        "col_off": int(win.col_off),
                        "row_off": int(win.row_off),
                        "width": int(win.width),
                        "height": int(win.height),
                        "truncated": truncated,
                    },
                    "tbol_k_stats": stats,
                    "pct_pixels_lt_110k": pct_lt_110,
                })
        except Exception as exc:
            msg = f"Failed to inspect Diviner GDR L3 {lbl_path.name}: {exc}"
            LOG.warning(msg)
            warnings_list.append(msg)
            out_files.append({"path": str(lbl_path), "status": "error", "error": str(exc)})

    return {"status": "ok", "files": out_files}


def _resolve_prp_columns(
    tab_path: Path,
    lbl_path: Path | None,
) -> tuple[dict[str, int], bool, str, set[float], str]:
    """Resolve 0-based column indices, header presence, delimiter, and fill values for PRP table."""
    col_map: dict[str, int] = {}
    fill_values: set[float] = {DIVINER_PRP_DEFAULT_FILL}
    source = "default_indices_9_to_14"

    # 1. Try PDS3 .lbl TABLE COLUMN definitions
    if lbl_path is not None and lbl_path.exists():
        lbl_meta = parse_pds3_label(lbl_path)
        lbl_cols: dict[str, int] = {}
        for col in lbl_meta["columns"]:
            name = col["name"].lower()
            cnum = col["column_number"]
            if name and cnum is not None:
                lbl_cols[name] = int(cnum) - 1  # PDS3 COLUMN_NUMBER is 1-based
            if name in DIVINER_PRP_REQUIRED_FIELDS and col["missing_constant"] is not None:
                fill_values.add(float(col["missing_constant"]))
        if all(f in lbl_cols for f in DIVINER_PRP_REQUIRED_FIELDS):
            col_map = {f: lbl_cols[f] for f in DIVINER_PRP_REQUIRED_FIELDS}
            source = f"pds3_lbl ({lbl_path.name})"

    # 2. Peek first non-empty line to detect delimiter & header row
    has_header = False
    delimiter = ","
    with tab_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            delimiter = "," if "," in stripped else "whitespace"
            tokens = [t.strip().strip('"') for t in (stripped.split(",") if delimiter == "," else stripped.split())]
            # Check if first line is a header (contains alphabetic field names)
            if any(re.search(r"[a-zA-Z_]{3,}", tok) for tok in tokens):
                has_header = True
                hdr_map = {tok.lower(): idx for idx, tok in enumerate(tokens)}
                if all(f in hdr_map for f in DIVINER_PRP_REQUIRED_FIELDS):
                    col_map = {f: hdr_map[f] for f in DIVINER_PRP_REQUIRED_FIELDS}
                    source = "csv_header_row"
            break

    if not col_map:
        col_map = dict(DIVINER_PRP_DEFAULT_COLS)

    return col_map, has_header, delimiter, fill_values, source


def _parse_prp_float(token: str, fill_values: set[float]) -> float:
    s = token.strip()
    if not s:
        return math.nan
    try:
        v = float(s)
    except ValueError:
        return math.nan
    if not math.isfinite(v):
        return math.nan
    for fv in fill_values:
        if math.isclose(v, fv, rel_tol=0.0, abs_tol=1e-6):
            return math.nan
    return v


def _summarize_prp_subset(
    temp_avg: np.ndarray,
    temp_max: np.ndarray,
    ice_depth: np.ndarray,
) -> dict[str, Any]:
    n = int(temp_avg.size)
    if n == 0:
        return {"triangle_count": 0}

    def temp_stats(arr: np.ndarray) -> dict[str, Any]:
        valid = arr[np.isfinite(arr)]
        base = compute_array_stats(arr, np.isfinite(arr))
        base["pct_lt_110k"] = (
            float(100.0 * np.sum(valid < DIVINER_COLD_THRESHOLD_K) / valid.size) if valid.size else None
        )
        return base

    ice_valid = ice_depth[np.isfinite(ice_depth)]
    ice_stats = compute_array_stats(ice_depth, np.isfinite(ice_depth))
    ice_stats["pct_le_1m"] = float(100.0 * np.sum(ice_valid <= 1.0) / ice_valid.size) if ice_valid.size else None
    ice_stats["pct_eq_0m"] = float(100.0 * np.sum(ice_valid == 0.0) / ice_valid.size) if ice_valid.size else None

    return {
        "triangle_count": n,
        "temp_avg_k": temp_stats(temp_avg),
        "temp_max_k": temp_stats(temp_max),
        "ice_depth_m": ice_stats,
    }


def inspect_diviner_prp(
    diviner_dir: Path,
    processed_dir: Path,
    ref_info: dict[str, Any],
    warnings_list: list[str],
    line_limit: int | None = None,
) -> dict[str, Any]:
    """Stream Diviner ``dlre_prp_south.tab`` line-by-line, filter to Faustini, and save compact CSV."""
    tab_path = diviner_dir / "prp" / "dlre_prp_south.tab"
    if not tab_path.exists():
        matches = sorted(diviner_dir.rglob("dlre_prp_south.tab"))
        if matches:
            tab_path = matches[0]
        else:
            LOG.info("Diviner PRP table not found under %s", diviner_dir)
            return {"status": "missing", "expected_path": str(tab_path)}

    lbl_candidate = tab_path.with_suffix(".lbl")
    lbl_path = lbl_candidate if lbl_candidate.exists() else None
    if lbl_path is None:
        lbl_matches = sorted(tab_path.parent.glob("*.lbl"))
        lbl_path = lbl_matches[0] if lbl_matches else None

    col_map, has_header, delimiter, fill_values, mapping_source = _resolve_prp_columns(tab_path, lbl_path)
    LOG.info("=" * 72)
    LOG.info(
        "Streaming Diviner PRP table: %s (%.1f MB)",
        tab_path,
        tab_path.stat().st_size / (1024 * 1024),
    )
    LOG.info(
        "  Column mapping (%s): %s | header=%s | delimiter=%s | fill=%s",
        mapping_source,
        col_map,
        has_header,
        delimiter,
        sorted(fill_values),
    )

    idx_lon = col_map["tri_clon"]
    idx_lat = col_map["tri_clat"]
    idx_alt = col_map["tri_calt"]
    idx_tavg = col_map["temp_avg"]
    idx_tmax = col_map["temp_max"]
    idx_ice = col_map["ice_depth"]
    max_req_idx = max(col_map.values())

    lons: list[float] = []
    lats: list[float] = []
    alts: list[float] = []
    t_avgs: list[float] = []
    t_maxs: list[float] = []
    ice_ds: list[float] = []

    total_rows = 0
    skipped_short = 0

    with tab_path.open("r", encoding="utf-8", errors="replace") as fh:
        first_data_seen = False
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            if not first_data_seen:
                first_data_seen = True
                if has_header:
                    continue

            total_rows += 1
            if line_limit is not None and total_rows > line_limit:
                total_rows -= 1
                break

            if total_rows % 1_000_000 == 0:
                LOG.info("  ... streamed %d lines (%d in Faustini geo bbox so far)", total_rows, len(lons))

            if '"' in stripped and delimiter == ",":
                parts = next(csv.reader([stripped]))
            elif delimiter == ",":
                parts = stripped.split(",")
            else:
                parts = stripped.split()

            if len(parts) <= max_req_idx:
                skipped_short += 1
                continue

            try:
                lat = float(parts[idx_lat])
                lon_raw = float(parts[idx_lon])
            except ValueError:
                continue

            if not (DIVINER_GEO_LAT_MIN <= lat <= DIVINER_GEO_LAT_MAX):
                continue
            lon_360 = _normalize_lon_360(lon_raw)
            if not (DIVINER_GEO_LON_MIN <= lon_360 <= DIVINER_GEO_LON_MAX):
                continue

            lons.append(lon_360)
            lats.append(lat)
            alts.append(_parse_prp_float(parts[idx_alt], fill_values))
            t_avgs.append(_parse_prp_float(parts[idx_tavg], fill_values))
            t_maxs.append(_parse_prp_float(parts[idx_tmax], fill_values))
            ice_ds.append(_parse_prp_float(parts[idx_ice], fill_values))

    lon_arr = np.asarray(lons, dtype=np.float64)
    lat_arr = np.asarray(lats, dtype=np.float64)
    alt_arr = np.asarray(alts, dtype=np.float32)
    tavg_arr = np.asarray(t_avgs, dtype=np.float32)
    tmax_arr = np.asarray(t_maxs, dtype=np.float32)
    ice_arr = np.asarray(ice_ds, dtype=np.float32)

    # Project kept triangles to South Polar Stereographic X/Y (matches LOLA 10m if available)
    radius_m = float(ref_info.get("radius_m", DEFAULT_LUNAR_RADIUS_M))
    if ref_info.get("crs") is not None:
        proj_crs = ref_info["crs"]
    else:
        proj_crs = CRS.from_proj4(
            f"+proj=stere +lat_0=-90 +lon_0=0 +k=1 +x_0=0 +y_0=0 +R={radius_m} +units=m +no_defs"
        )
    transformer = make_geo_to_proj_transformer(proj_crs, radius_m)
    if lon_arr.size:
        xs, ys = transformer.transform(lon_arr, lat_arr)
        cx, cy = transformer.transform(FAUSTINI_CENTER_LON, FAUSTINI_CENTER_LAT)
        in_55km = (np.abs(xs - cx) <= 27_500.0) & (np.abs(ys - cy) <= 27_500.0)
    else:
        xs = np.array([], dtype=np.float64)
        ys = np.array([], dtype=np.float64)
        in_55km = np.array([], dtype=bool)

    # Write compact filtered CSV (blank cells for masked/NaN values)
    out_csv = processed_dir / "diviner_faustini_prp.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as out_fh:
        writer = csv.writer(out_fh)
        writer.writerow([
            "tri_clon", "tri_clat", "tri_calt", "temp_avg", "temp_max",
            "ice_depth", "x_m", "y_m", "in_55km_box",
        ])
        for i in range(lon_arr.size):
            writer.writerow([
                f"{lon_arr[i]:.6f}",
                f"{lat_arr[i]:.6f}",
                "" if not math.isfinite(float(alt_arr[i])) else f"{alt_arr[i]:.2f}",
                "" if not math.isfinite(float(tavg_arr[i])) else f"{tavg_arr[i]:.2f}",
                "" if not math.isfinite(float(tmax_arr[i])) else f"{tmax_arr[i]:.2f}",
                "" if not math.isfinite(float(ice_arr[i])) else f"{ice_arr[i]:.4f}",
                f"{xs[i]:.2f}",
                f"{ys[i]:.2f}",
                int(in_55km[i]),
            ])

    geo_stats = _summarize_prp_subset(tavg_arr, tmax_arr, ice_arr)
    box55_stats = _summarize_prp_subset(tavg_arr[in_55km], tmax_arr[in_55km], ice_arr[in_55km])

    LOG.info(
        "  Streamed %d rows (skipped_short=%d) | geo bbox triangles=%d | in 55km box=%d",
        total_rows,
        skipped_short,
        lon_arr.size,
        int(np.sum(in_55km)),
    )
    if geo_stats.get("triangle_count", 0) > 0:
        LOG.info(
            "  geo bbox temp_avg: min=%s med=%s max=%s K (%%<110K=%s%%) | temp_max: min=%s med=%s max=%s K",
            _fmt_num(geo_stats["temp_avg_k"]["min"], 2),
            _fmt_num(geo_stats["temp_avg_k"]["median"], 2),
            _fmt_num(geo_stats["temp_avg_k"]["max"], 2),
            _fmt_num(geo_stats["temp_avg_k"]["pct_lt_110k"], 2),
            _fmt_num(geo_stats["temp_max_k"]["min"], 2),
            _fmt_num(geo_stats["temp_max_k"]["median"], 2),
            _fmt_num(geo_stats["temp_max_k"]["max"], 2),
        )
        LOG.info(
            "  geo bbox ice_depth: valid=%.2f%% | min=%s med=%s max=%s m (%%<=1m=%s%%)",
            geo_stats["ice_depth_m"]["valid_pct"],
            _fmt_num(geo_stats["ice_depth_m"]["min"], 3),
            _fmt_num(geo_stats["ice_depth_m"]["median"], 3),
            _fmt_num(geo_stats["ice_depth_m"]["max"], 3),
            _fmt_num(geo_stats["ice_depth_m"]["pct_le_1m"], 2),
        )
    LOG.info("  Wrote filtered PRP CSV: %s (%.2f MB)", out_csv, out_csv.stat().st_size / (1024 * 1024))

    if skipped_short > 0:
        msg = f"Diviner PRP: skipped {skipped_short} short/malformed rows."
        LOG.warning(msg)
        warnings_list.append(msg)

    return {
        "status": "ok",
        "source_tab": str(tab_path),
        "source_lbl": str(lbl_path) if lbl_path else None,
        "output_csv": str(out_csv),
        "column_mapping_source": mapping_source,
        "column_indices_0based": col_map,
        "fill_values_masked": sorted(fill_values),
        "rows_streamed": total_rows,
        "rows_skipped_short": skipped_short,
        "line_limit_applied": line_limit,
        "geo_bbox_deg": {
            "lat_min": DIVINER_GEO_LAT_MIN,
            "lat_max": DIVINER_GEO_LAT_MAX,
            "lon_min_e": DIVINER_GEO_LON_MIN,
            "lon_max_e": DIVINER_GEO_LON_MAX,
        },
        "geo_bbox_stats": geo_stats,
        "box_55km_stats": box55_stats,
    }


# ---------------------------------------------------------------------------
# 4. Diagnostic plotting (headless Agg backend)
# ---------------------------------------------------------------------------
def _compute_dual_hillshade(
    elev: np.ndarray,
    dx_m: float,
    dy_m: float,
    az1_deg: float = 315.0,
    alt1_deg: float = 12.0,
    az2_deg: float = 45.0,
    alt2_deg: float = 18.0,
    w1: float = 0.75,
) -> np.ndarray:
    """Compute a physically scaled low-angle dual-illumination Lambertian hillshade."""
    valid = np.isfinite(elev)
    if not np.any(valid):
        return np.zeros_like(elev, dtype=np.float32)
    fill_val = float(np.median(elev[valid]))
    z = np.where(valid, elev, fill_val).astype(np.float32)

    dz_dy_row, dz_dx_col = np.gradient(z, abs(dy_m), abs(dx_m))
    # North-up raster: increasing row index goes SOUTH, so dz/dy_north = -dz_dy_row
    nx = -dz_dx_col
    ny = dz_dy_row
    nz = np.ones_like(z, dtype=np.float32)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= norm
    ny /= norm
    nz /= norm

    def shade_from(az_deg: float, alt_deg: float) -> np.ndarray:
        az = math.radians(az_deg)
        alt = math.radians(alt_deg)
        lx = math.cos(alt) * math.sin(az)
        ly = math.cos(alt) * math.cos(az)
        lz = math.sin(alt)
        s = nx * lx + ny * ly + nz * lz
        return np.clip(s, 0.0, 1.0)

    hs = w1 * shade_from(az1_deg, alt1_deg) + (1.0 - w1) * shade_from(az2_deg, alt2_deg)
    hs[~valid] = np.nan
    return hs.astype(np.float32)


def plot_faustini_10m_hillshade(
    tif_path: Path,
    out_png: Path,
    ref_info: dict[str, Any],
    lm7_bounds_in_ref: tuple[float, float, float, float] | None,
    lola_entry: dict[str, Any] | None,
) -> str | None:
    """Generate ``faustini_10m_hillshade.png`` with subtle elevation tinting & key markers."""
    if not tif_path.exists():
        LOG.warning("Skipping hillshade plot — file missing: %s", tif_path)
        return None

    with rasterio.open(tif_path) as src:
        res_x, res_y = abs(float(src.res[0])), abs(float(src.res[1]))
        b = src.bounds
        # Decimate strictly for plot rendering so 5500x5500 stays fast & low-RAM
        max_dim = 2800
        stride = max(1, int(math.ceil(max(src.height, src.width) / max_dim)))
        out_h = max(1, src.height // stride)
        out_w = max(1, src.width // stride)
        elev = src.read(1, out_shape=(out_h, out_w), masked=False).astype(np.float32)
        if src.nodata is not None:
            elev[elev == src.nodata] = np.nan
        dx_m = (b.right - b.left) / out_w
        dy_m = (b.top - b.bottom) / out_h
        crs = src.crs

    cx = ref_info.get("cx", (b.left + b.right) / 2.0)
    cy = ref_info.get("cy", (b.bottom + b.top) / 2.0)
    extent_km = [
        (b.left - cx) / 1000.0,
        (b.right - cx) / 1000.0,
        (b.bottom - cy) / 1000.0,
        (b.top - cy) / 1000.0,
    ]

    valid = np.isfinite(elev)
    vmin = float(np.nanpercentile(elev[valid], 1.0)) if np.any(valid) else -3000.0
    vmax = float(np.nanpercentile(elev[valid], 99.0)) if np.any(valid) else 1000.0
    hs = _compute_dual_hillshade(elev, dx_m, dy_m)

    cmap = matplotlib.colormaps["terrain"]
    norm = Normalize(vmin=vmin, vmax=vmax, clip=True)
    rgb_elev = cmap(norm(np.where(valid, elev, vmin)))[..., :3]
    # Softly tint hillshade with elevation color (keeps crater walls sharp!)
    hs_clean = np.where(valid, hs, 0.25)[..., None]
    # Contrast stretch slightly on low-angle shade
    hs_stretched = np.clip((hs_clean - 0.10) / 0.85, 0.0, 1.0)
    blended = np.clip(rgb_elev * (0.35 + 0.85 * hs_stretched) * 0.55 + hs_stretched * 0.45, 0.0, 1.0)
    blended[~valid] = 0.15

    fig, ax = plt.subplots(figsize=(10.2, 8.8), dpi=220)
    ax.imshow(blended, origin="upper", extent=extent_km, interpolation="bilinear")
    ax.set_aspect("equal", adjustable="box")

    # Colorbar for elevation (m)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.042, pad=0.025)
    cbar.set_label("Elevation above 1737.4 km sphere (m)", fontsize=10)

    # Marker: Faustini center (-87.2°S, 80.0°E)
    ax.plot(0.0, 0.0, marker="+", markersize=12, markeredgewidth=2.0, color="#00ffff", zorder=6)
    ax.plot(0.0, 0.0, marker="o", markersize=6, fillstyle="none", markeredgewidth=1.4, color="#00ffff", zorder=6)
    ax.annotate(
        "Faustini Center\n(-87.2°S, 80.0°E)",
        xy=(0.0, 0.0),
        xytext=(1.6, 1.6),
        color="white",
        fontsize=7.8,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="black", alpha=0.65, edgecolor="#00ffff", lw=0.7),
        zorder=7,
    )

    # Marker: Stage-7 reference (-87.2°S, 84.3°E)
    if crs is not None:
        tr = make_geo_to_proj_transformer(crs, extract_sphere_radius_m(crs))
        s7_x, s7_y = tr.transform(STAGE7_REF_LON, STAGE7_REF_LAT)
        mal_x, mal_y = tr.transform(MALINKIN_LON, MALINKIN_LAT)
        f2_x, f2_y = tr.transform(FAUSTINI_F2_LON, FAUSTINI_F2_LAT)
    else:
        s7_x, s7_y = ref_info.get("s7_x", cx), ref_info.get("s7_y", cy)
        mal_x, mal_y = ref_info.get("mal_x", cx), ref_info.get("mal_y", cy)
        f2_x, f2_y = cx, cy

    s7_dx_km, s7_dy_km = (s7_x - cx) / 1000.0, (s7_y - cy) / 1000.0
    ax.plot(s7_dx_km, s7_dy_km, marker="^", markersize=7.5, color="#ffcc00", markeredgecolor="black", markeredgewidth=0.7, zorder=6)
    ax.annotate(
        "Stage-7 Ref\n(-87.2°S, 84.3°E)",
        xy=(s7_dx_km, s7_dy_km),
        xytext=(s7_dx_km + 1.4, s7_dy_km - 3.6),
        color="#ffe87a",
        fontsize=7.4,
        bbox=dict(boxstyle="round,pad=0.2", facecolor="black", alpha=0.65, edgecolor="#ffcc00", lw=0.7),
        zorder=7,
    )

    # Marker: Malinkin crater (USGS Gazetteer)
    mal_dx_km, mal_dy_km = (mal_x - cx) / 1000.0, (mal_y - cy) / 1000.0
    mal_circ = mpatches.Circle(
        (mal_dx_km, mal_dy_km),
        radius=MALINKIN_DIAM_KM / 2.0,
        fill=False,
        edgecolor="#ff99ff",
        linestyle="--",
        linewidth=1.1,
        zorder=5,
    )
    ax.add_patch(mal_circ)
    ax.text(
        mal_dx_km,
        mal_dy_km + MALINKIN_DIAM_KM / 2.0 + 0.7,
        f"Malinkin\n(D={MALINKIN_DIAM_KM:.1f} km)",
        color="#ffccff",
        fontsize=6.8,
        ha="center",
        va="bottom",
        bbox=dict(boxstyle="round,pad=0.15", facecolor="black", alpha=0.5, edgecolor="none"),
        zorder=7,
    )

    # Marker: Doubly shadowed sub-crater F2 (Master Spec Section 4)
    if crs is not None:
        f2_dx_km, f2_dy_km = (f2_x - cx) / 1000.0, (f2_y - cy) / 1000.0
        f2_circ = mpatches.Circle(
            (f2_dx_km, f2_dy_km),
            radius=FAUSTINI_F2_DIAM_KM / 2.0,
            fill=False,
            edgecolor="#66ff99",
            linestyle="-",
            linewidth=1.3,
            zorder=6,
        )
        ax.add_patch(f2_circ)
        ax.text(
            f2_dx_km,
            f2_dy_km - FAUSTINI_F2_DIAM_KM / 2.0 - 0.7,
            f"F2 DSC\n(-87.39°S, 82.31°E)",
            color="#aaffcc",
            fontsize=6.5,
            ha="center",
            va="top",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="black", alpha=0.55, edgecolor="#66ff99", lw=0.6),
            zorder=7,
        )

    # Overlay: exact LM7 Rim A 5 m/px bounding box
    if lm7_bounds_in_ref is not None:
        lx0, ly0, lx1, ly1 = lm7_bounds_in_ref
        rect = mpatches.Rectangle(
            ((lx0 - cx) / 1000.0, (ly0 - cy) / 1000.0),
            (lx1 - lx0) / 1000.0,
            (ly1 - ly0) / 1000.0,
            fill=False,
            edgecolor="#ff4444",
            linewidth=1.8,
            linestyle="-",
            zorder=6,
            label="LM7 Rim A (5 m/px)",
        )
        ax.add_patch(rect)
        ax.text(
            (lx0 - cx) / 1000.0,
            (ly1 - cy) / 1000.0 + 0.6,
            "LM7 Rim A (5 m/px)",
            color="#ff8080",
            fontsize=7.3,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="black", alpha=0.65, edgecolor="#ff4444", lw=0.7),
            zorder=7,
        )

    # Build informative title & caption
    full_min = full_max = floor_min = floor_max = None
    if lola_entry:
        fs = lola_entry.get("full_box_elevation_m_stats", {})
        cs = lola_entry.get("central_15km_elevation_m_stats", {})
        full_min, full_max = fs.get("min"), fs.get("max")
        floor_min, floor_max = cs.get("min"), cs.get("max")
    else:
        full_min = float(np.nanmin(elev[valid])) if np.any(valid) else None
        full_max = float(np.nanmax(elev[valid])) if np.any(valid) else None

    ax.set_xlabel("South Polar Stereographic ΔX from center (km, 1:1)", fontsize=10)
    ax.set_ylabel("South Polar Stereographic ΔY from center (km, 1:1)", fontsize=10)
    ax.set_title(
        "Faustini Crater — LOLA LDEM 10 m/px Synthetic Low-Angle Hillshade (55 × 55 km)",
        fontsize=11.5,
        fontweight="bold",
        pad=10,
    )
    ax.grid(color="white", alpha=0.18, linestyle=":", linewidth=0.6)

    caption = (
        f"Native scale: {res_x:.1f} m/px (display stride ×{stride}) | "
        f"Dual illumination: az 315°/alt 12° (75%) + az 45°/alt 18° (25%)\n"
        f"Box min/max: [{_fmt_num(full_min)}, {_fmt_num(full_max)}] m | "
        f"Central 15 km min/max (incl. Malinkin): [{_fmt_num(floor_min)}, {_fmt_num(floor_max)}] m"
    )
    fig.text(0.5, 0.014, caption, ha="center", va="bottom", fontsize=7.8, color="#333333")
    fig.subplots_adjust(left=0.09, right=0.88, bottom=0.105, top=0.92)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    LOG.info("Saved diagnostic plot: %s", out_png)
    return str(out_png)


def plot_lm7_panels(
    layer_paths: dict[str, Path],
    lm7_summary: dict[str, Any],
    out_png: Path,
) -> str | None:
    """Generate 3-panel side-by-side LM7 Rim A figure (Elevation, Slope, Total Z RMS Error)."""
    panel_specs = [
        ("surf", "Elevation (surf)", "m", "terrain", False),
        ("slp", "Slope (slp)", "deg", "magma", True),
        ("toterr", "Total Z RMS Uncertainty (toterr)", "m", "viridis", True),
    ]
    if not any(tok in layer_paths for tok, *_ in panel_specs):
        LOG.info("Skipping LM7 diagnostic plot — no surf/slp/toterr GeoTIFFs found.")
        return None

    fig, axes = plt.subplots(1, 3, figsize=(15.6, 5.8), dpi=220, sharex=True, sharey=True)
    shared_extent_km: list[float] | None = None

    for ax, (token, title, unit, cmap_name, pct_stretch) in zip(axes, panel_specs):
        path = layer_paths.get(token)
        if path is None or not path.exists():
            ax.set_facecolor("#202020")
            ax.text(0.5, 0.5, f"{token}\nnot present", transform=ax.transAxes, ha="center", va="center", color="#cccccc", fontsize=11)
            ax.set_title(title, fontsize=10.5, fontweight="bold")
            continue

        with rasterio.open(path) as src:
            b = src.bounds
            res_x = abs(float(src.res[0]))
            max_dim = 2200
            stride = max(1, int(math.ceil(max(src.height, src.width) / max_dim)))
            out_h = max(1, src.height // stride)
            out_w = max(1, src.width // stride)
            arr = src.read(1, out_shape=(out_h, out_w), masked=False).astype(np.float32)
            if src.nodata is not None:
                arr[arr == src.nodata] = np.nan
            arr[~np.isfinite(arr)] = np.nan
            cx, cy = (b.left + b.right) / 2.0, (b.bottom + b.top) / 2.0
            extent_km = [
                (b.left - cx) / 1000.0,
                (b.right - cx) / 1000.0,
                (b.bottom - cy) / 1000.0,
                (b.top - cy) / 1000.0,
            ]
            if shared_extent_km is None:
                shared_extent_km = extent_km

        valid = np.isfinite(arr)
        if np.any(valid):
            if pct_stretch:
                vmin = float(np.nanpercentile(arr[valid], 1.0))
                vmax = float(np.nanpercentile(arr[valid], 99.0))
                if vmin == vmax:
                    vmin, vmax = float(np.nanmin(arr[valid])), float(np.nanmax(arr[valid]))
            else:
                vmin = float(np.nanmin(arr[valid]))
                vmax = float(np.nanmax(arr[valid]))
        else:
            vmin, vmax = 0.0, 1.0

        cmap = matplotlib.colormaps[cmap_name].copy()
        cmap.set_bad(color="#1f1f1f")

        if token == "surf" and np.any(valid):
            ls = LightSource(azdeg=315, altdeg=20)
            rgb = ls.shade(
                np.where(valid, arr, vmin),
                cmap=cmap,
                vmin=vmin,
                vmax=vmax,
                blend_mode="soft",
                vert_exag=1.0,
            )
            rgb[~valid] = 0.12
            ax.imshow(rgb, origin="upper", extent=extent_km, interpolation="bilinear")
            sm = plt.cm.ScalarMappable(cmap=cmap, norm=Normalize(vmin=vmin, vmax=vmax))
            sm.set_array([])
            cbar = fig.colorbar(sm, ax=ax, fraction=0.046, pad=0.03)
        else:
            im = ax.imshow(arr, origin="upper", extent=extent_km, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="bilinear")
            cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)

        cbar.set_label(unit, fontsize=9)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(color="white", alpha=0.22, linestyle=":", linewidth=0.5)

        st = lm7_summary.get("layers", {}).get(token, {}).get("stats", {})
        stretch_note = " | color p1–p99" if pct_stretch else ""
        ax.set_title(
            f"{title} ({res_x:.1f} m/px)\n"
            f"min={_fmt_num(st.get('min'), 2)}  med={_fmt_num(st.get('median'), 2)}  max={_fmt_num(st.get('max'), 2)} {unit}{stretch_note}",
            fontsize=8.7,
            fontweight="bold",
            pad=7,
        )
        ax.set_xlabel("ΔX from LM7 center (km)", fontsize=9)

    axes[0].set_ylabel("ΔY from LM7 center (km)", fontsize=9)
    fig.suptitle(
        "PGDA LOLA LM7 5 m/px — Faustini Rim A Verification (Elevation, Slope & Z Uncertainty)",
        fontsize=12,
        fontweight="bold",
        y=0.98,
    )
    fig.subplots_adjust(left=0.055, right=0.965, bottom=0.12, top=0.84, wspace=0.24)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    LOG.info("Saved diagnostic plot: %s", out_png)
    return str(out_png)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Low-RAM verification, pixel-aligned clipping, and diagnostic plotting "
            "for PRISM-Faustini NASA LOLA & Diviner datasets."
        )
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Project root directory containing data/raw and data/processed (default: parent of scripts/).",
    )
    parser.add_argument(
        "--skip-plots",
        action="store_true",
        help="Skip generating diagnostic PNG plots under data/processed/diagnostics/.",
    )
    parser.add_argument(
        "--diviner-prp-limit",
        type=int,
        default=None,
        help="Optional max number of data rows to stream from dlre_prp_south.tab (for quick tests).",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose debug logging.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    root = args.root.resolve()
    raw_lola_pds = root / "data" / "raw" / "lola_pds"
    raw_lm7 = root / "data" / "raw" / "lola_pgda_lm7"
    raw_diviner = root / "data" / "raw" / "diviner_pds"
    processed_dir = root / "data" / "processed"
    diag_dir = processed_dir / "diagnostics"
    summary_path = processed_dir / "verification_summary.json"

    processed_dir.mkdir(parents=True, exist_ok=True)
    diag_dir.mkdir(parents=True, exist_ok=True)

    warnings_list: list[str] = []
    LOG.info("PRISM-Faustini verification root: %s", root)

    # 1. PDS LOLA DEMs (clip to 70 km @ 20 m/px and 55 km @ 10 m/px)
    lola_results, ref_info = process_lola_pds(raw_lola_pds, processed_dir, warnings_list)

    # 2. PGDA LM7 5 m/px GeoTIFFs
    lm7_summary, lm7_paths, lm7_bounds_in_ref = inspect_lm7(raw_lm7, lola_results, ref_info, warnings_list)

    # 3. Diviner thermal products (GDR L3 rasters + streamed PRP table)
    diviner_gdr = inspect_diviner_gdr_l3(raw_diviner, ref_info, warnings_list)
    diviner_prp = inspect_diviner_prp(
        raw_diviner,
        processed_dir,
        ref_info,
        warnings_list,
        line_limit=args.diviner_prp_limit,
    )

    # 4. Diagnostic plots
    outputs: dict[str, Any] = {
        "clipped_70km_20m_tif": lola_results.get("ldem_80s_20m", {}).get("output_tif"),
        "clipped_55km_10m_tif": lola_results.get("ldem_85s_10m", {}).get("output_tif"),
        "diviner_faustini_prp_csv": diviner_prp.get("output_csv"),
        "faustini_10m_hillshade_png": None,
        "lm7_5m_elevation_slope_png": None,
        "verification_summary_json": str(summary_path),
    }
    if not args.skip_plots:
        LOG.info("=" * 72)
        LOG.info("Generating diagnostic plots...")
        tif_10m = processed_dir / "faustini_55km_10m.tif"
        outputs["faustini_10m_hillshade_png"] = plot_faustini_10m_hillshade(
            tif_10m,
            diag_dir / "faustini_10m_hillshade.png",
            ref_info,
            lm7_bounds_in_ref,
            lola_results.get("ldem_85s_10m"),
        )
        outputs["lm7_5m_elevation_slope_png"] = plot_lm7_panels(
            lm7_paths,
            lm7_summary,
            diag_dir / "lm7_5m_elevation_slope.png",
        )
    else:
        LOG.info("Skipping diagnostic plots (--skip-plots).")

    # Overall status
    has_fail = any(v.get("status") == "fail" for v in lola_results.values())
    if has_fail:
        overall_status = "FAIL"
    elif warnings_list:
        overall_status = "WARN"
    else:
        overall_status = "OK"

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall_status,
        "project_root": str(root),
        "reference_coordinates": {
            "faustini_center_deg": {"lat": FAUSTINI_CENTER_LAT, "lon_e": FAUSTINI_CENTER_LON},
            "stage7_ref_deg": {"lat": STAGE7_REF_LAT, "lon_e": STAGE7_REF_LON},
            "malinkin_usgs_deg": {
                "lat": MALINKIN_LAT,
                "lon_e": MALINKIN_LON,
                "diameter_km": MALINKIN_DIAM_KM,
            },
            "faustini_f2_dsc_deg": {
                "lat": FAUSTINI_F2_LAT,
                "lon_e": FAUSTINI_F2_LON,
                "diameter_km": FAUSTINI_F2_DIAM_KM,
            },
            "reference_crs_source": ref_info.get("source_key"),
            "sphere_radius_m": ref_info.get("radius_m", DEFAULT_LUNAR_RADIUS_M),
            "stage7_minus_faustini_distance_m": ref_info.get("offset_dist_m"),
        },
        "lola_pds": lola_results,
        "lola_pgda_lm7": lm7_summary,
        "diviner_pds": {
            "gdr_l3": diviner_gdr,
            "prp": diviner_prp,
        },
        "outputs": outputs,
        "warnings": warnings_list,
    }

    summary_path.write_text(json.dumps(json_sanitize(summary), indent=2), encoding="utf-8")
    LOG.info("=" * 72)
    LOG.info("Wrote verification summary: %s (overall_status=%s, warnings=%d)", summary_path, overall_status, len(warnings_list))
    return 1 if has_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
