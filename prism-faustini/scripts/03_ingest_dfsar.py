#!/usr/bin/env python3
"""Non-destructive drop-in ingestor for Chandrayaan-2 DFSAR data in PRISM-Faustini.

Supports two input types placed inside ``data/raw/dfsar_isro/`` (or any ``--input-dir``):
  1. Level 3C GeoTIFF polar mosaics (Odd, Even, Volume, Helix, SERD, T-Ratio, CPR, DoP, etc.):
     inspects metadata, checks full 2D projected footprint overlap against the 10 m and 5 m
     MOON_ME South Polar Stereographic target grids, and reprojects/aligns matching rasters.
  2. Raw Level 2 PDS4 ZIP archives or extracted folders:
     parses PDS4 ``.xml`` labels first (namespace-agnostic) to extract product ID, bounds,
     band (L/S), polarization mode (full-pol / compact-pol / dual-pol), resolution, and
     calibration metadata; safely extracts ZIPs into ``<out-dir>/extracted/`` (with Zip Slip
     protection, never deleting raw files); runs ``polsartools.sensors.chyaan2``
     (``import_chyaan2_fp`` for full-pol, ``import_chyaan2_cp`` for compact-pol); and aligns
     produced GeoTIFFs only if they carry a valid CRS and geotransform.

Raw inputs in ``--input-dir`` are NEVER deleted, moved, or modified.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import numpy as np
import rasterio
from affine import Affine
from pyproj import CRS, Transformer
from rasterio.warp import Resampling, reproject, transform_bounds

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Faustini Crater target geographic bounds (west/lon_min, south/lat_min, east/lon_max, north/lat_max)
FAUSTINI_BBOX_LONLAT = (65.0, -88.2, 95.0, -86.8)
STAGE7_CORE_BBOX_LONLAT = (83.5, -87.5, 85.0, -86.8)  # (-87.5 to -86.8, 83.5E to 85.0E)

# Fallback lunar south polar stereographic CRS used ONLY for approximate 2D XML bbox overlap
# diagnostics when no target reference GeoTIFF exists on disk yet. Never stamped onto rasters.
FALLBACK_MOON_SPS_PROJ = (
    "+proj=stere +lat_0=-90 +lon_0=0 +k=1 +x_0=0 +y_0=0 +R=1737400 +units=m +no_defs"
)

# Ordered pattern table so more specific tokens match before generic ones.
L3C_PRODUCT_PATTERNS: list[tuple[str, str]] = [
    ("t_ratio", r"(?:^|[_\-\s])(t[_\-\s]?ratio|tratio|t3[_\-\s]?ratio|trt)(?:$|[_\-\s.])"),
    ("serd", r"(?:^|[_\-\s])(serd|srd)(?:$|[_\-\s.])"),
    ("helix", r"(?:^|[_\-\s])(helix|hel|hlx|pc)(?:$|[_\-\s.])"),
    ("volume", r"(?:^|[_\-\s])(volume|vol|pv|fv)(?:$|[_\-\s.])"),
    ("even", r"(?:^|[_\-\s])(even|evn|dbl|double|pd|fd)(?:$|[_\-\s.])"),
    ("odd", r"(?:^|[_\-\s])(odd|sgl|single|surface|ps|fs)(?:$|[_\-\s.])"),
    ("cpr", r"(?:^|[_\-\s])cpr(?:$|[_\-\s.])"),
    ("dop", r"(?:^|[_\-\s])dop(?:$|[_\-\s.])"),
    ("alpha", r"(?:^|[_\-\s])alpha(?:$|[_\-\s.])"),
    ("entropy", r"(?:^|[_\-\s])(entropy|ent)(?:$|[_\-\s.])"),
    ("anisotropy", r"(?:^|[_\-\s])(anisotropy|aniso)(?:$|[_\-\s.])"),
    ("span", r"(?:^|[_\-\s])span(?:$|[_\-\s.])"),
    ("incidence", r"(?:^|[_\-\s])(inc|incidence|lia)(?:$|[_\-\s.])"),
    ("mask", r"(?:^|[_\-\s])(mask|valid|qual|quality|flag|shadow|layover)(?:$|[_\-\s.])"),
    ("hh", r"(?:^|[_\-\s])hh(?:$|[_\-\s.])"),
    ("hv", r"(?:^|[_\-\s])hv(?:$|[_\-\s.])"),
    ("vh", r"(?:^|[_\-\s])vh(?:$|[_\-\s.])"),
    ("vv", r"(?:^|[_\-\s])vv(?:$|[_\-\s.])"),
]

PDS4_INTERNAL_DIR_NAMES = {"calibrated", "raw", "geometry", "calibration", "browse", "document"}
POL_TOKENS_FULL = {"HH", "HV", "VH", "VV"}
POL_TOKENS_COMPACT = {"LH", "LV", "RH", "RV", "CH", "CV"}


def local_tag(tag: str) -> str:
    """Return XML tag local name without namespace URI."""
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _try_float(text: str | None) -> float | None:
    if text is None:
        return None
    s = text.strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _normalize_lon_180(lon: float) -> float:
    """Normalize longitude to [-180, 180]."""
    while lon > 180.0:
        lon -= 360.0
    while lon < -180.0:
        lon += 360.0
    return lon


def _detect_pols_from_text(text: str) -> set[str]:
    upper = text.upper()
    found: set[str] = set()
    for tok in POL_TOKENS_FULL | POL_TOKENS_COMPACT:
        if re.search(rf"(?:^|[_\-\s/]){tok}(?:$|[_\-\s/.])", upper):
            found.add(tok)
    return found


def _classify_pol_mode(pols: set[str], raw_mode_texts: list[str], name_hint: str) -> str:
    hint_blob = " ".join(raw_mode_texts + [name_hint]).lower()
    if POL_TOKENS_FULL.issubset(pols) or any(
        k in hint_blob for k in ("full-pol", "full_pol", "fullpol", "quad-pol", "quad_pol", "quadpol", "fp")
    ):
        if len(pols & POL_TOKENS_FULL) >= 3 or any(
            k in hint_blob for k in ("full-pol", "full_pol", "fullpol", "quad-pol", "quad_pol", "quadpol")
        ):
            return "full-pol"
    if (pols & POL_TOKENS_COMPACT) or any(
        k in hint_blob for k in ("compact-pol", "compact_pol", "compactpol", "hybrid-pol", "hybrid_pol", "cp")
    ):
        if ({"LH", "LV"}.issubset(pols) or {"RH", "RV"}.issubset(pols) or {"CH", "CV"}.issubset(pols)) or any(
            k in hint_blob for k in ("compact-pol", "compact_pol", "compactpol", "hybrid-pol", "hybrid_pol")
        ):
            return "compact-pol"
    if len(pols & POL_TOKENS_FULL) == 2 or any(
        k in hint_blob for k in ("dual-pol", "dual_pol", "dualpol", "dp")
    ):
        return "dual-pol"
    if len(pols) == 1 or any(k in hint_blob for k in ("single-pol", "single_pol", "singlepol", "sp")):
        return "single-pol"
    return "unknown"


def _classify_band(band_texts: list[str], freq_hz: float | None, wavelength_m: float | None, name_hint: str) -> str:
    for txt in band_texts:
        t = txt.strip().upper()
        if t in {"L", "L-BAND", "L BAND", "LSAR", "DFSRL"} or "L-BAND" in t or t.startswith("L "):
            return "L"
        if t in {"S", "S-BAND", "S BAND", "SSAR", "DFSRS"} or "S-BAND" in t or t.startswith("S "):
            return "S"
    if freq_hz is not None:
        # Handle MHz/GHz if unlabeled
        f = freq_hz
        if f < 10.0:
            f *= 1e9
        elif f < 10000.0:
            f *= 1e6
        if 1.0e9 <= f <= 2.0e9:
            return "L"
        if 2.0e9 < f <= 4.0e9:
            return "S"
    if wavelength_m is not None:
        w = wavelength_m
        if w > 1.0:  # probably cm
            w /= 100.0
        if 0.15 <= w <= 0.30:
            return "L"
        if 0.075 <= w < 0.15:
            return "S"
    low = name_hint.lower()
    if re.search(r"(?:ch2_sar_)?(l_|_l_|dfsl|lsar|lband)", low):
        return "L"
    if re.search(r"(?:ch2_sar_)?(s_|_s_|dfss|ssar|sband)", low):
        return "S"
    return "unknown"


def parse_pds4_xml(xml_bytes: bytes, source_name: str) -> dict[str, Any]:
    """Namespace-agnostic lightweight PDS4 label parser for DFSAR metadata."""
    info: dict[str, Any] = {
        "xml_source": source_name,
        "product_id": None,
        "title": None,
        "lat_min": None,
        "lat_max": None,
        "lon_min": None,
        "lon_max": None,
        "band": "unknown",
        "polarization_mode": "unknown",
        "polarizations": [],
        "pixel_resolution": {},
        "calibration": {},
        "parse_error": None,
    }
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        info["parse_error"] = str(exc)
        return info

    lat_candidates: list[float] = []
    lon_candidates: list[float] = []
    pol_found: set[str] = _detect_pols_from_text(source_name)
    raw_mode_texts: list[str] = []
    band_texts: list[str] = []
    freq_val: float | None = None
    wavelength_val: float | None = None
    file_names_in_xml: list[str] = []

    for elem in root.iter():
        tag = local_tag(elem.tag).lower()
        text = (elem.text or "").strip()
        if not text:
            continue

        if tag in {"logical_identifier", "product_id"} and info["product_id"] is None:
            info["product_id"] = text
        elif tag == "title" and info["title"] is None:
            info["title"] = text
        elif tag == "file_name":
            file_names_in_xml.append(text)
            pol_found.update(_detect_pols_from_text(text))

        # Bounding coordinates (standard PDS4 cart / isda tags and corners)
        if tag in {"south_bounding_coordinate", "minimum_latitude", "min_latitude"}:
            v = _try_float(text)
            if v is not None:
                info["lat_min"] = v
        elif tag in {"north_bounding_coordinate", "maximum_latitude", "max_latitude"}:
            v = _try_float(text)
            if v is not None:
                info["lat_max"] = v
        elif tag in {"west_bounding_coordinate", "minimum_longitude", "min_longitude"}:
            v = _try_float(text)
            if v is not None:
                info["lon_min"] = _normalize_lon_180(v)
        elif tag in {"east_bounding_coordinate", "maximum_longitude", "max_longitude"}:
            v = _try_float(text)
            if v is not None:
                info["lon_max"] = _normalize_lon_180(v)
        elif "latitude" in tag and any(
            k in tag for k in ("upper_left", "upper_right", "lower_left", "lower_right", "corner", "center")
        ):
            v = _try_float(text)
            if v is not None:
                lat_candidates.append(v)
        elif "longitude" in tag and any(
            k in tag for k in ("upper_left", "upper_right", "lower_left", "lower_right", "corner", "center")
        ):
            v = _try_float(text)
            if v is not None:
                lon_candidates.append(_normalize_lon_180(v))

        # Band / frequency / wavelength
        if tag in {"frequency_band", "radar_band", "band_name", "band", "instrument_mode_band"}:
            band_texts.append(text)
        elif tag in {"center_frequency", "radar_frequency", "carrier_frequency"}:
            freq_val = _try_float(text)
        elif tag in {"wavelength", "radar_wavelength"}:
            wavelength_val = _try_float(text)

        # Polarization
        if "polar" in tag:
            raw_mode_texts.append(text)
            pol_found.update(_detect_pols_from_text(text))
        elif tag in {"tx_pol", "rx_pol", "transmit_polarization", "receive_polarization"}:
            raw_mode_texts.append(text)

        # Pixel resolution / spacing
        if tag in {
            "output_line_spacing",
            "output_pixel_spacing",
            "pixel_resolution_range",
            "pixel_resolution_azimuth",
            "range_pixel_spacing",
            "azimuth_pixel_spacing",
            "slant_range_resolution",
            "ground_range_resolution",
            "azimuth_resolution",
            "pixel_spacing",
            "map_resolution",
        }:
            v = _try_float(text)
            info["pixel_resolution"][tag] = v if v is not None else text

        # Calibration metadata
        if tag in {
            "incidence_angle",
            "calibration_constant",
            "pulse_bandwidth",
            "calibration_status",
            "radiometric_calibration",
            "noise_equivalent_sigma0",
            "processing_level",
            "product_type",
        }:
            v = _try_float(text)
            info["calibration"][tag] = v if v is not None else text

    if info["lat_min"] is None and lat_candidates:
        info["lat_min"] = min(lat_candidates)
    if info["lat_max"] is None and lat_candidates:
        info["lat_max"] = max(lat_candidates)
    if info["lon_min"] is None and lon_candidates:
        info["lon_min"] = min(lon_candidates)
    if info["lon_max"] is None and lon_candidates:
        info["lon_max"] = max(lon_candidates)

    # Guard inverted min/max if source used reversed order
    if info["lat_min"] is not None and info["lat_max"] is not None and info["lat_min"] > info["lat_max"]:
        info["lat_min"], info["lat_max"] = info["lat_max"], info["lat_min"]

    name_hint = " ".join([source_name, info["product_id"] or "", info["title"] or ""] + file_names_in_xml)
    info["band"] = _classify_band(band_texts, freq_val, wavelength_val, name_hint)
    info["polarizations"] = sorted(pol_found)
    info["polarization_mode"] = _classify_pol_mode(pol_found, raw_mode_texts, name_hint)
    if freq_val is not None:
        info["calibration"]["center_frequency"] = freq_val
    if wavelength_val is not None:
        info["calibration"]["wavelength"] = wavelength_val
    return info


def merge_pds4_metadata(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize multiple XML labels belonging to one Level 2 archive or folder."""
    merged: dict[str, Any] = {
        "xml_count": len(records),
        "product_id": None,
        "title": None,
        "lat_min": None,
        "lat_max": None,
        "lon_min": None,
        "lon_max": None,
        "band": "unknown",
        "polarization_mode": "unknown",
        "polarizations": [],
        "pixel_resolution": {},
        "calibration": {},
        "xml_files": [r["xml_source"] for r in records],
    }
    pols: set[str] = set()
    bands: set[str] = set()
    modes: set[str] = set()
    lats_min: list[float] = []
    lats_max: list[float] = []
    lons_min: list[float] = []
    lons_max: list[float] = []

    for rec in records:
        if merged["product_id"] is None and rec.get("product_id"):
            merged["product_id"] = rec["product_id"]
        if merged["title"] is None and rec.get("title"):
            merged["title"] = rec["title"]
        if rec.get("lat_min") is not None:
            lats_min.append(rec["lat_min"])
        if rec.get("lat_max") is not None:
            lats_max.append(rec["lat_max"])
        if rec.get("lon_min") is not None:
            lons_min.append(rec["lon_min"])
        if rec.get("lon_max") is not None:
            lons_max.append(rec["lon_max"])
        if rec.get("band") and rec["band"] != "unknown":
            bands.add(rec["band"])
        if rec.get("polarization_mode") and rec["polarization_mode"] != "unknown":
            modes.add(rec["polarization_mode"])
        pols.update(rec.get("polarizations", []))
        for k, v in rec.get("pixel_resolution", {}).items():
            merged["pixel_resolution"].setdefault(k, v)
        for k, v in rec.get("calibration", {}).items():
            merged["calibration"].setdefault(k, v)

    if lats_min:
        merged["lat_min"] = min(lats_min)
    if lats_max:
        merged["lat_max"] = max(lats_max)
    if lons_min:
        merged["lon_min"] = min(lons_min)
    if lons_max:
        merged["lon_max"] = max(lons_max)

    merged["polarizations"] = sorted(pols)
    if len(bands) == 1:
        merged["band"] = next(iter(bands))
    elif len(bands) > 1:
        merged["band"] = "+".join(sorted(bands))

    if POL_TOKENS_FULL.issubset(pols) or "full-pol" in modes:
        merged["polarization_mode"] = "full-pol"
    elif ({"LH", "LV"}.issubset(pols) or {"RH", "RV"}.issubset(pols)) or "compact-pol" in modes:
        merged["polarization_mode"] = "compact-pol"
    elif len(pols & POL_TOKENS_FULL) == 2 or "dual-pol" in modes:
        merged["polarization_mode"] = "dual-pol"
    elif "single-pol" in modes:
        merged["polarization_mode"] = "single-pol"

    return merged


def classify_look_direction(path: Path) -> str | None:
    """Detect ISRO South Pole mosaic look-direction subfolder ('east' or 'west')."""
    name = str(path).lower()
    if "speast" in name:
        return "east"
    if "spwest" in name:
        return "west"
    return None


def classify_l3c_product(path: Path) -> str:
    """Classify a Level 3C GeoTIFF mosaic by filename tokens."""
    name = path.stem.lower()
    for prod_type, pattern in L3C_PRODUCT_PATTERNS:
        if re.search(pattern, name):
            return prod_type
    return "unknown"


def inspect_geotiff(tif_path: Path) -> dict[str, Any]:
    """Inspect GeoTIFF CRS, bounds, shape, dtype, nodata, and resolution."""
    with rasterio.open(tif_path) as ds:
        dtypes = list(ds.dtypes)
        is_int = all(np.issubdtype(np.dtype(dt), np.integer) for dt in dtypes)
        has_valid_crs = ds.crs is not None
        has_non_identity_transform = ds.transform != Affine.identity()
        return {
            "path": str(tif_path),
            "crs_wkt": ds.crs.to_wkt() if ds.crs else None,
            "crs_str": ds.crs.to_string() if ds.crs else None,
            "bounds": [float(ds.bounds.left), float(ds.bounds.bottom), float(ds.bounds.right), float(ds.bounds.top)],
            "transform": list(ds.transform),
            "width": int(ds.width),
            "height": int(ds.height),
            "count": int(ds.count),
            "dtypes": dtypes,
            "is_integer": bool(is_int),
            "nodata": ds.nodata,
            "res": [float(ds.res[0]), float(ds.res[1])],
            "descriptions": list(ds.descriptions),
            "is_georeferenced": bool(has_valid_crs and has_non_identity_transform),
        }


def compute_projected_bbox_overlap(
    src_crs_wkt: str,
    src_bounds: list[float],
    target_crs_wkt: str,
    target_bounds: list[float],
) -> dict[str, Any]:
    """Compute true 2D intersection of raster bounds in the target projected CRS."""
    src_crs = CRS.from_wkt(src_crs_wkt)
    tgt_crs = CRS.from_wkt(target_crs_wkt)

    if src_crs == tgt_crs:
        sb = tuple(float(v) for v in src_bounds)
    else:
        sb = transform_bounds(src_crs, tgt_crs, *src_bounds, densify_pts=21)

    tb = tuple(float(v) for v in target_bounds)
    ix_min = max(sb[0], tb[0])
    iy_min = max(sb[1], tb[1])
    ix_max = min(sb[2], tb[2])
    iy_max = min(sb[3], tb[3])

    overlaps = (ix_min < ix_max) and (iy_min < iy_max)
    inter_area = (ix_max - ix_min) * (iy_max - iy_min) if overlaps else 0.0
    tgt_area = max((tb[2] - tb[0]) * (tb[3] - tb[1]), 0.0)
    src_area = max((sb[2] - sb[0]) * (sb[3] - sb[1]), 0.0)

    return {
        "overlaps": bool(overlaps),
        "src_bounds_in_target_crs": [float(v) for v in sb],
        "target_bounds": [float(v) for v in tb],
        "intersection_bounds": [float(ix_min), float(iy_min), float(ix_max), float(iy_max)] if overlaps else None,
        "overlap_fraction_of_target": float(inter_area / tgt_area) if tgt_area > 0 else 0.0,
        "overlap_fraction_of_src": float(inter_area / src_area) if src_area > 0 else 0.0,
    }


def _densified_lonlat_ring(lon_min: float, lat_min: float, lon_max: float, lat_max: float, n: int = 16) -> tuple[list[float], list[float]]:
    xs: list[float] = []
    ys: list[float] = []
    lons = np.linspace(lon_min, lon_max, n)
    lats = np.linspace(lat_min, lat_max, n)
    for lon in lons:
        xs.append(float(lon))
        ys.append(float(lat_min))
    for lat in lats:
        xs.append(float(lon_max))
        ys.append(float(lat))
    for lon in lons[::-1]:
        xs.append(float(lon))
        ys.append(float(lat_max))
    for lat in lats[::-1]:
        xs.append(float(lon_min))
        ys.append(float(lat))
    return xs, ys


def compute_lonlat_projected_overlap(
    lon_min: float | None,
    lat_min: float | None,
    lon_max: float | None,
    lat_max: float | None,
    target_meta: dict[str, Any] | None,
) -> dict[str, Any]:
    """Check 2D overlap of a PDS4 lat/lon bounding box against a target projected grid."""
    if None in (lon_min, lat_min, lon_max, lat_max):
        return {
            "status": "unknown_missing_xml_bounds",
            "overlaps": None,
            "note": "PDS4 XML labels did not provide complete lat/lon bounding coordinates.",
        }

    assert lon_min is not None and lat_min is not None and lon_max is not None and lat_max is not None

    if target_meta and target_meta.get("crs_wkt"):
        tgt_crs = CRS.from_wkt(target_meta["crs_wkt"])
        tgt_bounds = [float(v) for v in target_meta["bounds"]]
        estimated_crs = False
    else:
        tgt_crs = CRS.from_proj4(FALLBACK_MOON_SPS_PROJ)
        # Project Faustini reference AOI bbox into fallback SPS CRS for 2D comparison
        fx, fy = _densified_lonlat_ring(*FAUSTINI_BBOX_LONLAT)
        geo_crs = tgt_crs.geodetic_crs
        tr = Transformer.from_crs(geo_crs, tgt_crs, always_xy=True)
        px, py = tr.transform(fx, fy)
        tgt_bounds = [float(min(px)), float(min(py)), float(max(px)), float(max(py))]
        estimated_crs = True

    geo_crs = tgt_crs.geodetic_crs
    if geo_crs is None:
        return {
            "status": "unknown_no_geodetic_crs",
            "overlaps": None,
            "note": "Target CRS has no associated lunar geographic CRS for lat/lon projection.",
        }

    tr = Transformer.from_crs(geo_crs, tgt_crs, always_xy=True)
    xs, ys = _densified_lonlat_ring(lon_min, lat_min, lon_max, lat_max)
    px, py = tr.transform(xs, ys)
    sb = [float(min(px)), float(min(py)), float(max(px)), float(max(py))]

    ix_min = max(sb[0], tgt_bounds[0])
    iy_min = max(sb[1], tgt_bounds[1])
    ix_max = min(sb[2], tgt_bounds[2])
    iy_max = min(sb[3], tgt_bounds[3])
    overlaps = (ix_min < ix_max) and (iy_min < iy_max)
    inter_area = (ix_max - ix_min) * (iy_max - iy_min) if overlaps else 0.0
    tgt_area = max((tgt_bounds[2] - tgt_bounds[0]) * (tgt_bounds[3] - tgt_bounds[1]), 0.0)

    return {
        "status": "overlapping" if overlaps else "no_overlap",
        "overlaps": bool(overlaps),
        "estimated_using_fallback_moon_sps": estimated_crs,
        "xml_lonlat_bounds": [lon_min, lat_min, lon_max, lat_max],
        "src_bounds_in_target_crs": sb,
        "target_bounds": tgt_bounds,
        "intersection_bounds": [float(ix_min), float(iy_min), float(ix_max), float(iy_max)] if overlaps else None,
        "overlap_fraction_of_target": float(inter_area / tgt_area) if tgt_area > 0 else 0.0,
    }


def align_geotiff_to_target(
    src_path: Path,
    target_meta: dict[str, Any],
    out_path: Path,
    is_mask: bool,
    dry_run: bool,
) -> dict[str, Any]:
    """Reproject and align a georeferenced GeoTIFF onto a target MOON_ME SPS grid."""
    src_meta = inspect_geotiff(src_path)
    if not src_meta["is_georeferenced"]:
        return {
            "target_path": target_meta["path"],
            "out_path": str(out_path),
            "status": "skipped_not_georeferenced",
            "warning": (
                f"{src_path.name} has no valid CRS/geotransform (raw slant-range SAR requires "
                "terrain correction / geocoding before alignment onto target grids)."
            ),
        }

    overlap = compute_projected_bbox_overlap(
        src_meta["crs_wkt"],
        src_meta["bounds"],
        target_meta["crs_wkt"],
        target_meta["bounds"],
    )
    if not overlap["overlaps"]:
        return {
            "target_path": target_meta["path"],
            "out_path": str(out_path),
            "status": "skipped_no_2d_overlap",
            "overlap": overlap,
        }

    resampling = Resampling.nearest if is_mask else Resampling.bilinear
    if dry_run:
        return {
            "target_path": target_meta["path"],
            "out_path": str(out_path),
            "status": "dry_run_would_align",
            "resampling": resampling.name,
            "overlap": overlap,
        }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(src_path) as src:
        dst_crs = CRS.from_wkt(target_meta["crs_wkt"])
        dst_transform = Affine(*target_meta["transform"])
        dst_width = target_meta["width"]
        dst_height = target_meta["height"]

        if is_mask:
            dst_dtype = src.dtypes[0]
            dst_nodata = src.nodata if src.nodata is not None else 0
            predictor = 2
        else:
            dst_dtype = "float32"
            dst_nodata = float(src.nodata) if src.nodata is not None else -9999.0
            predictor = 3

        profile = {
            "driver": "GTiff",
            "height": dst_height,
            "width": dst_width,
            "count": src.count,
            "dtype": dst_dtype,
            "crs": dst_crs,
            "transform": dst_transform,
            "nodata": dst_nodata,
            "tiled": True,
            "compress": "DEFLATE",
            "predictor": predictor,
            "BIGTIFF": "IF_SAFER",
        }

        with rasterio.open(out_path, "w", **profile) as dst:
            for band_idx in range(1, src.count + 1):
                src_arr = src.read(band_idx)
                dst_arr = np.full((dst_height, dst_width), dst_nodata, dtype=dst_dtype)
                reproject(
                    source=src_arr,
                    destination=dst_arr,
                    src_transform=src.transform,
                    src_crs=src.crs,
                    src_nodata=src.nodata,
                    dst_transform=dst_transform,
                    dst_crs=dst_crs,
                    dst_nodata=dst_nodata,
                    resampling=resampling,
                )
                dst.write(dst_arr, band_idx)
                if src.descriptions and band_idx - 1 < len(src.descriptions) and src.descriptions[band_idx - 1]:
                    dst.set_band_description(band_idx, src.descriptions[band_idx - 1])

    return {
        "target_path": target_meta["path"],
        "out_path": str(out_path),
        "status": "aligned",
        "resampling": resampling.name,
        "dtype": dst_dtype,
        "nodata": dst_nodata,
        "overlap": overlap,
    }


def safe_extract_zip(zip_path: Path, extract_root: Path) -> Path:
    """Safely extract a ZIP archive with Zip Slip protection without deleting the original."""
    dest_dir = (extract_root / zip_path.stem).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    extract_root_resolved = extract_root.resolve()
    if extract_root_resolved not in dest_dir.parents and dest_dir != extract_root_resolved:
        raise ValueError(f"Unsafe extraction destination: {dest_dir}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            raw_name = member.filename.replace("\\", "/")
            pure = PurePosixPath(raw_name)
            if pure.is_absolute() or ".." in pure.parts or re.match(r"^[A-Za-z]:", raw_name):
                raise ValueError(f"Refusing Zip Slip path '{member.filename}' in {zip_path.name}")

            # Skip Unix symlinks to prevent link-based traversal
            unix_mode = (member.external_attr >> 16) & 0o170000
            if unix_mode == 0o120000:
                print(f"[WARN] Skipping symlink entry '{member.filename}' in {zip_path.name}")
                continue

            target_path = (dest_dir / Path(*pure.parts)).resolve()
            if dest_dir not in target_path.parents and target_path != dest_dir:
                raise ValueError(f"Resolved member path escapes extraction root: {member.filename}")

            if member.is_dir():
                target_path.mkdir(parents=True, exist_ok=True)
                continue

            target_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member, "r") as src_stream, open(target_path, "wb") as dst_stream:
                while chunk := src_stream.read(1024 * 1024):
                    dst_stream.write(chunk)

    return dest_dir


def find_pds4_bundle_root(search_root: Path) -> Path | None:
    """Locate the root directory containing ``data/calibrated/*/*sli*.xml`` for polsartools."""
    if any(search_root.glob("data/calibrated/*/*sli*.xml")):
        return search_root
    for xml_path in sorted(search_root.rglob("*.xml")):
        parts = [p.lower() for p in xml_path.parts]
        if "data" in parts and "calibrated" in parts:
            idx = len(parts) - 1 - parts[::-1].index("data")
            candidate = Path(*xml_path.parts[:idx])
            if any(candidate.glob("data/calibrated/*/*sli*.xml")):
                return candidate
    return None


def inspect_zip_xmls(zip_path: Path) -> list[dict[str, Any]]:
    """Inspect PDS4 XML labels directly inside a ZIP archive before extraction."""
    records: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        xml_names = sorted(n for n in zf.namelist() if n.lower().endswith(".xml") and not n.endswith("/"))
        for name in xml_names:
            with zf.open(name, "r") as fh:
                records.append(parse_pds4_xml(fh.read(), f"{zip_path.name}::{name}"))
    return records


def inspect_folder_xmls(folder: Path) -> list[dict[str, Any]]:
    """Inspect PDS4 XML labels inside an extracted folder."""
    records: list[dict[str, Any]] = []
    for xml_path in sorted(folder.rglob("*.xml")):
        records.append(parse_pds4_xml(xml_path.read_bytes(), str(xml_path)))
    return records


def run_polsartools(bundle_root: Path, pol_mode: str, out_subdir: Path) -> dict[str, Any]:
    """Run ``polsartools.sensors.chyaan2`` for full-pol (T3) or compact-pol (C2) DFSAR."""
    from polsartools.sensors.chyaan2 import import_chyaan2_cp, import_chyaan2_fp

    out_subdir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "bundle_root": str(bundle_root),
        "pol_mode": pol_mode,
        "matrix": None,
        "out_dir": str(out_subdir),
        "produced_tifs": [],
        "status": "skipped",
        "warning": None,
    }

    if pol_mode == "full-pol":
        hh = list(bundle_root.glob("data/calibrated/*/*sli*_hh_*.tif"))
        if not hh:
            result["status"] = "skipped_missing_expected_hh_tif"
            result["warning"] = (
                f"Expected full-pol calibrated HH GeoTIFF under {bundle_root}/data/calibrated/*/*sli*_hh_*.tif "
                "was not found."
            )
            return result
        result["matrix"] = "T3"
        import_chyaan2_fp(str(bundle_root), mat="T3", fmt="tif", out_dir=str(out_subdir))
        mat_dir = out_subdir / "T3"
        produced = sorted(list(mat_dir.glob("*.tif")) + list(mat_dir.glob("*.tiff")))
        result["produced_tifs"] = [str(p) for p in produced]
        result["status"] = "converted" if produced else "completed_no_tifs_found"
        return result

    if pol_mode == "compact-pol":
        xml_cp = list(bundle_root.glob("data/calibrated/*/ch2_sar_*sli*.xml"))
        lh = list(bundle_root.glob("data/calibrated/*/*sli*_lh_*.tif"))
        if not xml_cp or not lh:
            result["status"] = "skipped_missing_expected_cp_files"
            result["warning"] = (
                "polsartools import_chyaan2_cp requires data/calibrated/*/ch2_sar_*sli*.xml "
                "and *sli*_lh_*.tif (expected layout not found)."
            )
            return result
        result["matrix"] = "C2"
        import_chyaan2_cp(str(bundle_root), mat="C2", fmt="tif", out_dir=str(out_subdir))
        mat_dir = out_subdir / "C2"
        produced = sorted(list(mat_dir.glob("*.tif")) + list(mat_dir.glob("*.tiff")))
        result["produced_tifs"] = [str(p) for p in produced]
        result["status"] = "converted" if produced else "completed_no_tifs_found"
        return result

    result["status"] = "skipped_unsupported_pol_mode"
    result["warning"] = (
        f"Detected polarization mode '{pol_mode}'. polsartools.sensors.chyaan2 only provides "
        "import_chyaan2_fp (full-pol) and import_chyaan2_cp (compact-pol)."
    )
    return result


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def discover_inputs(input_dir: Path, out_dir: Path) -> dict[str, list[Path]]:
    """Discover ZIP archives, PDS4 folders, and standalone Level 3C GeoTIFF mosaics."""
    zips: list[Path] = []
    xml_dirs: set[Path] = set()
    all_tifs: list[Path] = []

    for item in sorted(input_dir.rglob("*")):
        if _is_within(item, out_dir) and item.resolve() != input_dir.resolve():
            continue
        if item.is_file():
            suf = item.suffix.lower()
            if suf == ".zip":
                zips.append(item)
            elif suf in {".tif", ".tiff"}:
                all_tifs.append(item)
            elif suf == ".xml":
                xml_dirs.add(item.parent)

    # Collapse nested XML directories into top-level PDS4 bundle roots inside input_dir
    pds4_folders: list[Path] = []
    for d in sorted(xml_dirs):
        orig_parts = d.relative_to(input_dir).parts
        parts = [p.lower() for p in orig_parts]
        candidate = d
        for marker in ("data", "geometry", "calibration", "browse", "document"):
            if marker in parts:
                idx = parts.index(marker)
                candidate = input_dir.joinpath(*orig_parts[:idx]) if idx > 0 else input_dir
                break
        if candidate not in pds4_folders:
            # Skip if already inside an earlier candidate (unless it's input_dir itself with mixed L3C)
            if not any(prev != input_dir and _is_within(candidate, prev) for prev in pds4_folders):
                pds4_folders.append(candidate)

    # Standalone L3C GeoTIFFs: exclude files located inside PDS4 internal subdirectories
    l3c_tifs: list[Path] = []
    for tif in all_tifs:
        rel_parts = [p.lower() for p in tif.relative_to(input_dir).parts[:-1]]
        if any(part in PDS4_INTERNAL_DIR_NAMES for part in rel_parts):
            continue
        l3c_tifs.append(tif)

    return {
        "zips": zips,
        "pds4_folders": pds4_folders,
        "l3c_tifs": l3c_tifs,
    }


def _resolve_cli_path(raw: str, default_raw: str) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    if raw == default_raw:
        return PROJECT_ROOT / p
    return Path.cwd() / p


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Non-destructive Chandrayaan-2 DFSAR ingestor for PRISM-Faustini."
    )
    parser.add_argument(
        "--input-dir",
        default="data/raw/dfsar_isro",
        help="Input directory containing manual DFSAR downloads (default: data/raw/dfsar_isro)",
    )
    parser.add_argument(
        "--out-dir",
        default="data/processed/dfsar",
        help="Output directory for aligned products, extracted work files, and report JSON "
        "(default: data/processed/dfsar)",
    )
    parser.add_argument(
        "--target-10m",
        default="data/processed/faustini_55km_10m.tif",
        help="Reference 10 m/px MOON_ME South Polar Stereographic grid "
        "(default: data/processed/faustini_55km_10m.tif)",
    )
    parser.add_argument(
        "--target-5m",
        default="data/raw/lola_pgda_lm7/LM7_final_adj_5mpp_surf.tif",
        help="Reference 5 m/px MOON_ME South Polar Stereographic grid "
        "(default: data/raw/lola_pgda_lm7/LM7_final_adj_5mpp_surf.tif)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect inputs and report planned actions without extracting ZIPs, running polsartools, or writing outputs.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    input_dir = _resolve_cli_path(args.input_dir, "data/raw/dfsar_isro")
    out_dir = _resolve_cli_path(args.out_dir, "data/processed/dfsar")
    target_10m_path = _resolve_cli_path(args.target_10m, "data/processed/faustini_55km_10m.tif")
    target_5m_path = _resolve_cli_path(args.target_5m, "data/raw/lola_pgda_lm7/LM7_final_adj_5mpp_surf.tif")

    readme_hint = input_dir / "README_MANUAL_DOWNLOAD.md"
    if not input_dir.exists():
        print(
            f"[INFO] Input directory does not exist yet: {input_dir}\n"
            f"       Follow manual download instructions in: {readme_hint}"
        )
        return 0

    discovered = discover_inputs(input_dir, out_dir)
    if not discovered["zips"] and not discovered["pds4_folders"] and not discovered["l3c_tifs"]:
        print(
            f"[INFO] No DFSAR GeoTIFFs, ZIP archives, or PDS4 folders found in {input_dir}.\n"
            f"       ISRO ISSDC PRADAN requires a free manual account + captcha.\n"
            f"       See instructions in: {readme_hint}"
        )
        return 0

    # Inspect target reference grids if present
    targets: dict[str, dict[str, Any]] = {}
    for label, tpath in (("10m", target_10m_path), ("5m", target_5m_path)):
        if tpath.exists():
            try:
                targets[label] = inspect_geotiff(tpath)
                print(f"[INFO] Loaded target {label} grid: {tpath}")
            except Exception as exc:
                print(f"[WARN] Failed to inspect target {label} grid ({tpath}): {exc}")
        else:
            print(f"[INFO] Target {label} grid not present yet (skipping alignment to it): {tpath}")

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dry_run": bool(args.dry_run),
        "input_dir": str(input_dir),
        "out_dir": str(out_dir),
        "target_grids": {k: {"path": v["path"], "bounds": v["bounds"], "crs_str": v["crs_str"], "res": v["res"]} for k, v in targets.items()},
        "detected_modes_summary": {
            "l3c_mosaic_count": 0,
            "l2_full_pol_count": 0,
            "l2_compact_pol_count": 0,
            "l2_dual_pol_count": 0,
            "l2_other_or_unknown_count": 0,
        },
        "l3c_mosaics": [],
        "pds4_archives_and_folders": [],
        "warnings": [],
    }

    # --- Case 1: Level 3C GeoTIFF mosaics ---
    for tif_path in discovered["l3c_tifs"]:
        print(f"[L3C] Inspecting {tif_path.name} ...")
        prod_type = classify_l3c_product(tif_path)
        meta = inspect_geotiff(tif_path)
        is_mask = prod_type == "mask" or meta["is_integer"]
        entry: dict[str, Any] = {
            "file": str(tif_path),
            "product_type": prod_type,
            "mode_flag": "l3c_mosaic",
            "is_integer_mask": is_mask,
            "metadata": {k: v for k, v in meta.items() if k != "crs_wkt"},
            "alignments": {},
        }
        report["detected_modes_summary"]["l3c_mosaic_count"] += 1

        if not meta["is_georeferenced"]:
            msg = f"L3C candidate {tif_path.name} has no valid CRS/geotransform; skipping alignment."
            print(f"[WARN] {msg}")
            entry["warning"] = msg
            report["warnings"].append(msg)
        else:
            look_dir = classify_look_direction(tif_path)
            entry["look_direction"] = look_dir
            for label, tmeta in targets.items():
                sub = (out_dir / "l3c_aligned" / label / look_dir) if look_dir else (out_dir / "l3c_aligned" / label)
                out_tif = sub / f"{tif_path.stem}_{prod_type}_{label}.tif"
                align_res = align_geotiff_to_target(
                    src_path=tif_path,
                    target_meta=tmeta,
                    out_path=out_tif,
                    is_mask=is_mask,
                    dry_run=args.dry_run,
                )
                entry["alignments"][label] = align_res
                print(f"       -> [{label}] {align_res['status']}: {out_tif.name}")
                if align_res.get("warning"):
                    report["warnings"].append(align_res["warning"])

        report["l3c_mosaics"].append(entry)

    # --- Case 2: Raw Level 2 PDS4 ZIP archives & extracted folders ---
    l2_items: list[tuple[str, Path]] = [("zip", p) for p in discovered["zips"]] + [
        ("folder", p) for p in discovered["pds4_folders"]
    ]
    extract_root = out_dir / "extracted"
    primary_target = targets.get("10m") or targets.get("5m")

    for kind, item_path in l2_items:
        print(f"[L2-{kind.upper()}] Inspecting PDS4 XML labels in {item_path.name} ...")
        try:
            xml_records = inspect_zip_xmls(item_path) if kind == "zip" else inspect_folder_xmls(item_path)
        except Exception as exc:
            msg = f"Failed to inspect XML labels in {item_path}: {exc}"
            print(f"[WARN] {msg}")
            report["warnings"].append(msg)
            report["pds4_archives_and_folders"].append({"source": str(item_path), "kind": kind, "error": msg})
            continue

        xml_summary = merge_pds4_metadata(xml_records)
        pol_mode = xml_summary["polarization_mode"]
        if pol_mode == "full-pol":
            report["detected_modes_summary"]["l2_full_pol_count"] += 1
        elif pol_mode == "compact-pol":
            report["detected_modes_summary"]["l2_compact_pol_count"] += 1
        elif pol_mode == "dual-pol":
            report["detected_modes_summary"]["l2_dual_pol_count"] += 1
        else:
            report["detected_modes_summary"]["l2_other_or_unknown_count"] += 1

        overlap_info = compute_lonlat_projected_overlap(
            xml_summary.get("lon_min"),
            xml_summary.get("lat_min"),
            xml_summary.get("lon_max"),
            xml_summary.get("lat_max"),
            primary_target,
        )

        entry = {
            "source": str(item_path),
            "kind": kind,
            "mode_flag": f"l2_{pol_mode.replace('-', '_')}",
            "pds4_metadata": xml_summary,
            "bbox_overlap": overlap_info,
            "extracted_dir": None,
            "polsartools": None,
            "alignments": {},
        }

        if overlap_info.get("overlaps") is False:
            msg = f"PDS4 item {item_path.name} does not overlap the target Faustini footprint."
            print(f"[WARN] {msg}")
            report["warnings"].append(msg)
            report["pds4_archives_and_folders"].append(entry)
            continue

        if args.dry_run:
            entry["polsartools"] = {
                "status": "dry_run_would_extract_and_convert" if kind == "zip" else "dry_run_would_convert",
                "expected_pol_mode": pol_mode,
            }
            print(f"       -> [dry-run] mode={pol_mode}, band={xml_summary['band']}, overlap={overlap_info['status']}")
            report["pds4_archives_and_folders"].append(entry)
            continue

        # Safely extract ZIPs into work directory (original ZIP is NEVER deleted or modified)
        work_root = item_path
        if kind == "zip":
            try:
                work_root = safe_extract_zip(item_path, extract_root)
                entry["extracted_dir"] = str(work_root)
                print(f"       -> Extracted safely to {work_root} (original ZIP preserved)")
            except Exception as exc:
                msg = f"Safe extraction failed for {item_path}: {exc}"
                print(f"[ERROR] {msg}")
                entry["error"] = msg
                report["warnings"].append(msg)
                report["pds4_archives_and_folders"].append(entry)
                continue

        bundle_root = find_pds4_bundle_root(work_root)
        if bundle_root is None:
            derived_tifs = sorted(
                p for p in work_root.rglob("*.tif")
                if "derived" in [part.lower() for part in p.relative_to(work_root).parts]
            )
            if derived_tifs:
                print(
                    f"       -> Detected ISRO Derived / L4-MOSAIC archive ({len(derived_tifs)} GeoTIFFs); "
                    "routing to mosaic alignment path."
                )
                entry["mode_flag"] = "l4_derived_mosaic_zip"
                entry["derived_geotiffs"] = [str(p) for p in derived_tifs]
                for tif_path in derived_tifs:
                    prod_type = classify_l3c_product(tif_path)
                    meta = inspect_geotiff(tif_path)
                    is_mask = prod_type == "mask" or meta["is_integer"]
                    m_entry: dict[str, Any] = {
                        "file": str(tif_path),
                        "source_archive": str(item_path),
                        "product_type": prod_type,
                        "mode_flag": "l4_derived_mosaic",
                        "is_integer_mask": is_mask,
                        "metadata": {k: v for k, v in meta.items() if k != "crs_wkt"},
                        "alignments": {},
                    }
                    report["detected_modes_summary"]["l3c_mosaic_count"] += 1
                    if not meta["is_georeferenced"]:
                        msg = f"Derived mosaic {tif_path.name} has no valid CRS/geotransform; skipping alignment."
                        print(f"[WARN] {msg}")
                        m_entry["warning"] = msg
                        report["warnings"].append(msg)
                    else:
                        look_dir = classify_look_direction(tif_path)
                        m_entry["look_direction"] = look_dir
                        for label, tmeta in targets.items():
                            sub = (out_dir / "l3c_aligned" / label / look_dir) if look_dir else (out_dir / "l3c_aligned" / label)
                            out_tif = sub / f"{tif_path.stem}_{prod_type}_{label}.tif"
                            align_res = align_geotiff_to_target(
                                src_path=tif_path,
                                target_meta=tmeta,
                                out_path=out_tif,
                                is_mask=is_mask,
                                dry_run=args.dry_run,
                            )
                            m_entry["alignments"][label] = align_res
                            print(f"       -> [{prod_type}/{label}] {align_res['status']}: {out_tif.name}")
                            if align_res.get("warning"):
                                report["warnings"].append(align_res["warning"])
                    report["l3c_mosaics"].append(m_entry)
                report["pds4_archives_and_folders"].append(entry)
                continue

            msg = (
                f"No polsartools-compatible DFSAR bundle root (data/calibrated/*/*sli*.xml) "
                f"found under {work_root}."
            )
            print(f"[WARN] {msg}")
            entry["polsartools"] = {"status": "skipped_bundle_layout_not_found", "warning": msg}
            report["warnings"].append(msg)
            report["pds4_archives_and_folders"].append(entry)
            continue

        safe_stem = re.sub(r"[^A-Za-z0-9_.\-]+", "_", item_path.stem)
        polsar_out = out_dir / "polsartools" / safe_stem
        try:
            ps_res = run_polsartools(bundle_root, pol_mode, polsar_out)
        except Exception as exc:
            msg = f"polsartools conversion failed for {item_path.name}: {exc}"
            print(f"[ERROR] {msg}")
            ps_res = {"status": "error", "warning": msg, "produced_tifs": []}
        entry["polsartools"] = ps_res
        if ps_res.get("warning"):
            print(f"[WARN] {ps_res['warning']}")
            report["warnings"].append(ps_res["warning"])

        # Align produced GeoTIFFs ONLY if they are genuinely georeferenced
        for prod_tif_str in ps_res.get("produced_tifs", []):
            prod_tif = Path(prod_tif_str)
            prod_meta = inspect_geotiff(prod_tif)
            if not prod_meta["is_georeferenced"]:
                msg = (
                    f"Produced SAR matrix TIFF '{prod_tif.name}' has no CRS/geotransform. "
                    "Raw slant-range DFSAR products require terrain correction / geocoding "
                    "before alignment onto MOON_ME target grids (no CRS was fabricated)."
                )
                print(f"[WARN] {msg}")
                entry["alignments"][prod_tif.name] = {"status": "skipped_not_georeferenced", "warning": msg}
                report["warnings"].append(msg)
                continue

            per_target: dict[str, Any] = {}
            for label, tmeta in targets.items():
                out_tif = out_dir / "l2_aligned" / safe_stem / label / f"{prod_tif.stem}_{label}.tif"
                per_target[label] = align_geotiff_to_target(
                    src_path=prod_tif,
                    target_meta=tmeta,
                    out_path=out_tif,
                    is_mask=prod_meta["is_integer"],
                    dry_run=args.dry_run,
                )
            entry["alignments"][prod_tif.name] = per_target

        report["pds4_archives_and_folders"].append(entry)

    report_path = out_dir / "dfsar_ingest_report.json"
    if args.dry_run:
        print(f"\n[DRY-RUN] Summary (report NOT written; would write {report_path}):")
        print(json.dumps(report["detected_modes_summary"], indent=2))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n[DONE] Wrote ingest report to {report_path}")
    print(json.dumps(report["detected_modes_summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
