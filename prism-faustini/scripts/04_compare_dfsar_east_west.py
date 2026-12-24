#!/usr/bin/env python3
"""Compare ISRO Chandrayaan-2 DFSAR East-look (speast) vs West-look (spwest) mosaics.

Computes for each aligned grid present (`5m` LM7 Rim A and/or `10m` Faustini 55 km):
1. Valid pixel coverage % for East-only, West-only, Combined (East OR West), and Overlap (East AND West).
2. Sub-crater F2 (-87.39 deg S, 82.31 deg E, 1.1 km diameter) coverage % across all four sets.
3. Pixel-wise disagreement `|east - west|` on overlapping valid pixels (median, p95, max, mean,
   and relative disagreement `|east - west| / (0.5*(|east|+|west|) + eps)`).
4. Saves GeoTIFFs under `data/processed/dfsar/disagreement/<label>/`:
   - `abs_diff_<band>_<label>.tif` (float32 `|east - west|`)
   - `coverage_code_<label>.tif` (uint8: 0=none, 1=east-only, 2=west-only, 3=both, from CPR band)
5. Writes summary JSON `data/processed/dfsar/east_west_comparison.json`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer

BANDS = ("cpr", "serd", "t_ratio", "odd", "even", "volume", "helix")
F2_LAT = -87.39
F2_LON = 82.31
F2_RADIUS_M = 550.0
DEFAULT_ROOT = Path(__file__).resolve().parent.parent


def find_band_tif(folder: Path, band: str) -> Path | None:
    if not folder.exists():
        return None
    matches = sorted(folder.glob(f"*_{band}_*.tif"))
    return matches[0] if matches else None


def valid_mask(arr: np.ndarray, nodata: float | None) -> np.ndarray:
    m = np.isfinite(arr)
    if nodata is not None:
        if np.isnan(nodata):
            m &= ~np.isnan(arr)
        else:
            m &= arr != nodata
    return m


def f2_circle_mask(shape: tuple[int, int], transform, crs) -> np.ndarray:
    tr = Transformer.from_crs("+proj=longlat +R=1737400 +no_defs", crs, always_xy=True)
    cx, cy = tr.transform(F2_LON, F2_LAT)
    h, w = shape
    xs = transform.c + (np.arange(w) + 0.5) * transform.a
    ys = transform.f + (np.arange(h) + 0.5) * transform.e
    # Note: for standard north-up polar stereographic transform.b == transform.d == 0
    return (xs[None, :] - cx) ** 2 + (ys[:, None] - cy) ** 2 <= F2_RADIUS_M**2


def write_gtiff(path: Path, data: np.ndarray, profile: dict[str, Any], dtype: str, nodata: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out_prof = profile.copy()
    out_prof.update(
        driver="GTiff",
        count=1,
        dtype=dtype,
        nodata=nodata,
        compress="deflate",
        tiled=True,
        blockxsize=256,
        blockysize=256,
        predictor=3 if dtype == "float32" else 2,
    )
    with rasterio.open(path, "w", **out_prof) as dst:
        dst.write(data.astype(dtype), 1)


def compare_grid(aligned_root: Path, out_root: Path, label: str) -> dict[str, Any] | None:
    east_dir = aligned_root / label / "east"
    west_dir = aligned_root / label / "west"
    if not east_dir.exists() or not west_dir.exists():
        print(f"[SKIP] {label}: missing east/ or west/ folder under {aligned_root / label}")
        return None

    grid_out = out_root / label
    results: dict[str, Any] = {"grid": label, "bands": {}, "f2_1p1km": {}}
    wrote_cov = False

    print(f"\n=== East vs West Comparison: {label} ===")
    print(f"{'Band':8s} | {'East%':>6s} | {'West%':>6s} | {'Union%':>6s} | {'Both%':>6s} | {'|E-W| med':>10s} | {'|E-W| p95':>10s} | {'F2 Union%':>9s}")
    for band in BANDS:
        ep = find_band_tif(east_dir, band)
        wp = find_band_tif(west_dir, band)
        if ep is None or wp is None:
            print(f"{band:8s} | MISSING east={ep is not None} west={wp is not None}")
            continue

        with rasterio.open(ep) as se, rasterio.open(wp) as sw:
            if se.shape != sw.shape or se.transform != sw.transform:
                raise RuntimeError(f"Grid mismatch for {band}/{label}: {se.shape} vs {sw.shape}")
            e_arr = se.read(1)
            w_arr = sw.read(1)
            em = valid_mask(e_arr, se.nodata)
            wm = valid_mask(w_arr, sw.nodata)
            union = em | wm
            both = em & wm
            total = e_arr.size

            diff = np.full(e_arr.shape, -9999.0, dtype=np.float32)
            diff_vals = np.abs(e_arr[both].astype(np.float64) - w_arr[both].astype(np.float64))
            diff[both] = diff_vals.astype(np.float32)

            # Save absolute disagreement GeoTIFF
            write_gtiff(grid_out / f"abs_diff_{band}_{label}.tif", diff, se.profile, "float32", -9999.0)

            # Save uint8 coverage code map once (from CPR if available, else first band)
            if not wrote_cov and (band == "cpr" or ep is not None):
                code = np.zeros(e_arr.shape, dtype=np.uint8)
                code[em & ~wm] = 1
                code[~em & wm] = 2
                code[both] = 3
                write_gtiff(grid_out / f"coverage_code_{label}.tif", code, se.profile, "uint8", 0)
                wrote_cov = True

            # F2 circle check
            f2m = f2_circle_mask(e_arr.shape, se.transform, se.crs)
            f2_tot = int(f2m.sum())
            f2_stats: dict[str, Any] = {"pixels_total": f2_tot}
            if f2_tot > 0:
                f2_stats.update({
                    "east_pct": round(100.0 * float(em[f2m].mean()), 2),
                    "west_pct": round(100.0 * float(wm[f2m].mean()), 2),
                    "union_pct": round(100.0 * float(union[f2m].mean()), 2),
                    "both_pct": round(100.0 * float(both[f2m].mean()), 2),
                })

            b_stats: dict[str, Any] = {
                "east_file": ep.name,
                "west_file": wp.name,
                "east_valid_pct": round(100.0 * float(em.sum()) / total, 2),
                "west_valid_pct": round(100.0 * float(wm.sum()) / total, 2),
                "union_valid_pct": round(100.0 * float(union.sum()) / total, 2),
                "overlap_valid_pct": round(100.0 * float(both.sum()) / total, 2),
                "overlap_pixels": int(both.sum()),
                "abs_diff_mean": float(diff_vals.mean()) if diff_vals.size else None,
                "abs_diff_median": float(np.median(diff_vals)) if diff_vals.size else None,
                "abs_diff_p95": float(np.percentile(diff_vals, 95)) if diff_vals.size else None,
                "abs_diff_max": float(diff_vals.max()) if diff_vals.size else None,
                "f2": f2_stats,
            }
            if diff_vals.size:
                denom = 0.5 * (np.abs(e_arr[both].astype(np.float64)) + np.abs(w_arr[both].astype(np.float64))) + 1e-12
                rel = diff_vals / denom
                b_stats["rel_diff_median"] = float(np.median(rel))
                b_stats["rel_diff_p95"] = float(np.percentile(rel, 95))

            results["bands"][band] = b_stats
            f2_u = f"{f2_stats['union_pct']:8.2f}%" if f2_tot > 0 else "   N/A   "
            med_s = f"{b_stats['abs_diff_median']:.3e}" if diff_vals.size else "N/A"
            p95_s = f"{b_stats['abs_diff_p95']:.3e}" if diff_vals.size else "N/A"
            print(
                f"{band:8s} | {b_stats['east_valid_pct']:5.2f}% | {b_stats['west_valid_pct']:5.2f}% | "
                f"{b_stats['union_valid_pct']:5.2f}% | {b_stats['overlap_valid_pct']:5.2f}% | "
                f"{med_s:>10s} | {p95_s:>10s} | {f2_u}"
            )
            if band == "cpr" or not results["f2_1p1km"]:
                results["f2_1p1km"] = f2_stats

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare DFSAR East vs West look-direction mosaics.")
    parser.add_argument("--aligned-dir", default="data/processed/dfsar/l3c_aligned")
    parser.add_argument("--out-dir", default="data/processed/dfsar/disagreement")
    parser.add_argument("--report", default="data/processed/dfsar/east_west_comparison.json")
    args = parser.parse_args()

    aligned_dir = Path(args.aligned_dir)
    if not aligned_dir.is_absolute():
        aligned_dir = DEFAULT_ROOT / aligned_dir
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = DEFAULT_ROOT / out_dir
    report_path = Path(args.report)
    if not report_path.is_absolute():
        report_path = DEFAULT_ROOT / report_path

    summary: dict[str, Any] = {"grids": {}}
    for label in ("5m", "10m"):
        res = compare_grid(aligned_dir, out_dir, label)
        if res is not None:
            summary["grids"][label] = res

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[DONE] Wrote East-vs-West report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

