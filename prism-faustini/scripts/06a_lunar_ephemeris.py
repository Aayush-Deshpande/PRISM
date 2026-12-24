#!/usr/bin/env python3
"""Compute exact time-based Sun & Earth positions in MOON_ME (DE421) over Faustini Crater.

Uses JPL DE421 (`de421.bsp`) + official NAIF lunar binary orientation kernel
(`moon_pa_de421_1900-2050.bpc` + `moon_080317.tf`) via Skyfield so every Sun/Earth
direction vector, solar elevation, angular diameter, and Earthshine phase matches
the exact `MOON_ME` South Polar Stereographic reference frame of NASA LOLA & PGDA LM7.

Coordinate Contract (identical to Phase 1B `faustini_map_pack` & Blender Z-up):
  - South Polar Stereographic projection center: lat = -90°, lon = 0° (Prime Meridian = +Y?)
    HOLD ON — verify exact axis directions directly via `pyproj`!
    In `+proj=stere +lat_0=-90 +lat_ts=-90 +lon_0=0 +R=1737400`:
      lon =   0° -> X =  0,   Y = +R_p  (+Y axis points toward 0°E!)
      lon =  90°E -> X = +R_p, Y =  0   (+X axis points toward 90°E!)
      lon = 180° -> X =  0,   Y = -R_p  (-Y axis points toward 180°!)
      lon = -90° -> X = -R_p, Y =  0    (-X axis points toward 90°W!)
    Therefore, for ANY sub-body point `(lat_deg, lon_e_deg)` (or unit vector `u` in MOON_ME):
      At the South Pole (`-90°`), local tangent East-ish `+X` = 90°E, `+Y` = 0°E, `+Z` = South-Pole UP (WAIT: inward vs outward! Outward zenith = `-Z_MOON_ME`!)
    We verify the EXACT local topocentric ENU-like unit vectors `(ex, ey, ez)` at any `(lat, lon, h)`
    by finite-differencing the EXACT `pyproj` South Polar Stereographic projection! Zero sign bugs!
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import requests
from pyproj import Transformer
from skyfield.api import Loader, PlanetaryConstants

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
R_MOON_M = 1_737_400.0
MOON_SPS_PROJ4 = "+proj=stere +lat_0=-90 +lat_ts=-90 +lon_0=0 +x_0=0 +y_0=0 +R=1737400 +units=m +no_defs"
MOON_LONLAT_PROJ4 = "+proj=longlat +R=1737400 +no_defs"

NAIF_URLS = {
    "moon_080317.tf": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/fk/satellites/moon_080317.tf",
    "moon_pa_de421_1900-2050.bpc": "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/moon_pa_de421_1900-2050.bpc",
}

SUN_RADIUS_KM = 695_700.0
EARTH_RADIUS_KM = 6_371.0
PLANET_SPECS = {
    "mercury": ("mercury", 2_439.7, (0.76, 0.73, 0.70)),
    "venus": ("venus", 6_051.8, (0.98, 0.93, 0.80)),
    "mars": ("mars", 3_389.5, (0.95, 0.56, 0.36)),
    "jupiter": ("jupiter barycenter", 69_911.0, (0.92, 0.84, 0.72)),
    "saturn": ("saturn barycenter", 58_232.0, (0.93, 0.87, 0.68)),
}

# Exact landmarks verified in Phase 1A/1B
LANDMARKS = {
    "lm7_peak": {"lat": -87.648, "lon_e": 82.063, "elev_m": 578.0},  # filled accurately from x,y below
    "faustini_center": {"lat": -87.2, "lon_e": 80.0, "elev_m": -2718.5},
    "f2_dsc": {"lat": -87.39, "lon_e": 82.31, "elev_m": -2779.0},
    "malinkin_floor": {"lat": -87.22, "lon_e": 76.84, "elev_m": -3366.0},
}


def ensure_naif_kernels(ephem_dir: Path) -> tuple[Path, Path]:
    ephem_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fname, url in NAIF_URLS.items():
        p = ephem_dir / fname
        if not p.exists() or p.stat().st_size < 1000:
            print(f"[INFO] Downloading NAIF kernel {fname} ...", flush=True)
            r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0 PRISM-Faustini/1.0"})
            r.raise_for_status()
            p.write_bytes(r.content)
            print(f"[INFO] Saved {p} ({len(r.content):,} B)", flush=True)
        paths.append(p)
    return paths[0], paths[1]


def sps_xy_to_lonlat(x_m: float, y_m: float) -> tuple[float, float]:
    tr = Transformer.from_crs(MOON_SPS_PROJ4, MOON_LONLAT_PROJ4, always_xy=True)
    lon, lat = tr.transform(x_m, y_m)
    return float(lon), float(lat)


def moon_me_body_to_sps_basis(lat_deg: float, lon_e_deg: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return unit vectors `(e_X, e_Y, e_Z)` in MOON_ME Cartesian matching South Polar Stereographic axes.

    `e_X`: direction of increasing SPS `+X` (map East/right)
    `e_Y`: direction of increasing SPS `+Y` (map Up/North)
    `e_Z`: local radial outward zenith (map +Z elevation Up!)
    Derived by exact finite difference of the proj4 transform -> zero sign errors!
    """
    fwd = Transformer.from_crs(MOON_LONLAT_PROJ4, MOON_SPS_PROJ4, always_xy=True)
    inv = Transformer.from_crs(MOON_SPS_PROJ4, MOON_LONLAT_PROJ4, always_xy=True)
    x0, y0 = fwd.transform(lon_e_deg, lat_deg)

    def ll_to_unit(lat_d: float, lon_d: float) -> np.ndarray:
        la = math.radians(lat_d)
        lo = math.radians(lon_d)
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)], dtype=np.float64)

    p0 = ll_to_unit(lat_deg, lon_e_deg)
    d = 100.0  # meters tangent step
    px = ll_to_unit(*reversed(inv.transform(x0 + d, y0)))
    py = ll_to_unit(*reversed(inv.transform(x0, y0 + d)))
    e_x = px - p0
    e_x /= np.linalg.norm(e_x)
    e_y = py - p0
    e_y /= np.linalg.norm(e_y)
    # Orthogonalize against radial zenith `e_z`
    e_z = p0 / np.linalg.norm(p0)
    e_x = e_x - np.dot(e_x, e_z) * e_z
    e_x /= np.linalg.norm(e_x)
    e_y = np.cross(e_z, e_x)
    e_y /= np.linalg.norm(e_y)
    return e_x, e_y, e_z


def compute_state(t, eph, moon_frame, site_lat: float, site_lon: float, site_elev_m: float) -> dict[str, Any]:
    moon = eph["moon"]
    sun = eph["sun"]
    earth = eph["earth"]

    # Rotation matrix ICRF -> MOON_ME at exact UTC instant `t`
    rot = moon_frame.rotation_at(t)  # (3, 3)

    # Moon center -> Sun / Earth apparent (light-time + aberration) vectors in ICRF -> MOON_ME
    ast_sun = moon.at(t).observe(sun).apparent()
    ast_earth = moon.at(t).observe(earth).apparent()
    v_sun_km = rot @ ast_sun.position.km
    v_earth_km = rot @ ast_earth.position.km

    d_sun_km = float(np.linalg.norm(v_sun_km))
    d_earth_km = float(np.linalg.norm(v_earth_km))

    # Observer position in MOON_ME (km)
    r_obs_km = (R_MOON_M + site_elev_m) / 1000.0
    la = math.radians(site_lat)
    lo = math.radians(site_lon)
    p_obs_km = r_obs_km * np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])

    # Topocentric direction vectors (from observer to Sun/Earth)
    s_topo = v_sun_km - p_obs_km
    s_dir_me = s_topo / np.linalg.norm(s_topo)
    e_topo = v_earth_km - p_obs_km
    e_dir_me = e_topo / np.linalg.norm(e_topo)

    # Express in local SPS scene basis (e_X, e_Y, e_Z) matching Blender Z-up & baked horizon map!
    e_x, e_y, e_z = moon_me_body_to_sps_basis(site_lat, site_lon)
    s_sps = np.array([np.dot(s_dir_me, e_x), np.dot(s_dir_me, e_y), np.dot(s_dir_me, e_z)])
    e_sps = np.array([np.dot(e_dir_me, e_x), np.dot(e_dir_me, e_y), np.dot(e_dir_me, e_z)])

    def vec_to_azel(v: np.ndarray) -> tuple[float, float]:
        horiz = math.hypot(float(v[0]), float(v[1]))
        el_deg = math.degrees(math.atan2(float(v[2]), horiz))
        # Exact horizon map convention: CCW from +X East in [0, 360)
        az_deg = math.degrees(math.atan2(float(v[1]), float(v[0]))) % 360.0
        return az_deg, el_deg

    def me_to_subpoint(v_me: np.ndarray) -> tuple[float, float]:
        u = v_me / np.linalg.norm(v_me)
        lat_d = math.degrees(math.asin(float(np.clip(u[2], -1.0, 1.0))))
        lon_d = math.degrees(math.atan2(float(u[1]), float(u[0])))
        return lat_d, lon_d

    sun_az, sun_el = vec_to_azel(s_sps)
    earth_az, earth_el = vec_to_azel(e_sps)
    sun_sub_lat, sun_sub_lon = me_to_subpoint(v_sun_km)
    earth_sub_lat, earth_sub_lon = me_to_subpoint(v_earth_km)

    # Angular diameters (deg)
    sun_ang_diam_deg = math.degrees(2.0 * math.asin(min(1.0, SUN_RADIUS_KM / float(np.linalg.norm(s_topo)))))
    earth_ang_diam_deg = math.degrees(2.0 * math.asin(min(1.0, EARTH_RADIUS_KM / float(np.linalg.norm(e_topo)))))

    # Illuminated fraction of Earth as seen from the Moon (phase angle = Sun-Earth-Moon)
    u_em = -v_earth_km / d_earth_km  # Earth -> Moon
    u_es = (v_sun_km - v_earth_km)
    u_es /= np.linalg.norm(u_es)
    cos_phase = float(np.clip(np.dot(u_em, u_es), -1.0, 1.0))
    earth_illum_frac = 0.5 * (1.0 + cos_phase)

    # Exact apparent directions & angular diameters of major planets from Faustini
    planets_out: dict[str, Any] = {}
    for pname, (eph_key, radius_km, rgb) in PLANET_SPECS.items():
        body = eph[eph_key]
        ast_p = moon.at(t).observe(body).apparent()
        vp_km = rot @ ast_p.position.km
        ptopo = vp_km - p_obs_km
        pdist_km = float(np.linalg.norm(ptopo))
        pdir_me = ptopo / pdist_km
        p_sps = np.array([np.dot(pdir_me, e_x), np.dot(pdir_me, e_y), np.dot(pdir_me, e_z)])
        p_az, p_el = vec_to_azel(p_sps)
        p_diam_deg = math.degrees(2.0 * math.asin(min(1.0, radius_km / pdist_km)))
        planets_out[pname] = {
            "distance_km": round(pdist_km, 0),
            "angular_diameter_arcsec": round(p_diam_deg * 3600.0, 3),
            "angular_diameter_deg": round(p_diam_deg, 6),
            "sps_azimuth_ccw_from_plus_x_deg": round(p_az, 4),
            "sps_elevation_deg": round(p_el, 4),
            "sps_dir_vec": [round(float(x), 7) for x in p_sps],
            "color_rgb": list(rgb),
            "above_mathematical_horizon": bool(p_el > 0.0),
        }

    return {
        "utc": t.utc_iso(),
        "site": {"lat_deg": round(site_lat, 5), "lon_e_deg": round(site_lon, 5), "elev_m": round(site_elev_m, 2)},
        "sun": {
            "sub_lat_deg": round(sun_sub_lat, 5),
            "sub_lon_e_deg": round(sun_sub_lon, 5),
            "distance_km": round(d_sun_km, 1),
            "angular_diameter_deg": round(sun_ang_diam_deg, 4),
            "sps_azimuth_ccw_from_plus_x_deg": round(sun_az, 4),
            "sps_elevation_deg": round(sun_el, 4),
            "sps_dir_vec": [round(float(x), 7) for x in s_sps],
        },
        "earth": {
            "sub_lat_deg": round(earth_sub_lat, 5),
            "sub_lon_e_deg": round(earth_sub_lon, 5),
            "distance_km": round(d_earth_km, 1),
            "angular_diameter_deg": round(earth_ang_diam_deg, 4),
            "illuminated_fraction": round(earth_illum_frac, 4),
            "sps_azimuth_ccw_from_plus_x_deg": round(earth_az, 4),
            "sps_elevation_deg": round(earth_el, 4),
            "sps_dir_vec": [round(float(x), 7) for x in e_sps],
        },
        "planets": planets_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute exact JPL DE421 MOON_ME lunar ephemeris.")
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--utc", default=None, help="ISO-8601 UTC timestamp (default: current UTC time).")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    ephem_dir = root / "data" / "raw" / "ephemeris"
    tf_path, bpc_path = ensure_naif_kernels(ephem_dir)

    load = Loader(str(ephem_dir))
    eph = load("de421.bsp")
    ts = load.timescale()

    pc = PlanetaryConstants()
    pc.read_text(load(str(tf_path)))
    pc.read_binary(load(str(bpc_path)))
    moon_me_frame = pc.build_frame_named("MOON_ME_DE421")

    # Resolve exact LM7 Peak coordinates from baked horizon/grid if available
    lm7_peak_xy = (67350.0, -5650.0)
    lm7_surf_path = root / "faustini_map_pack" / "grids" / "corridor_lm7_5m" / "elev_5m.npy"
    if lm7_surf_path.exists():
        z5 = np.load(lm7_surf_path)
        idx = np.unravel_index(int(np.nanargmax(z5)), z5.shape)
        lm7_peak_x = 54000.0 + (idx[1] + 0.5) * 5.0
        lm7_peak_y = 10000.0 - (idx[0] + 0.5) * 5.0
        lm7_peak_elev = float(z5[idx])
        lm7_peak_xy = (lm7_peak_x, lm7_peak_y)
    else:
        lm7_peak_elev = 579.0

    pk_lon, pk_lat = sps_xy_to_lonlat(*lm7_peak_xy)
    LANDMARKS["lm7_peak"] = {"lat": pk_lat, "lon_e": pk_lon, "elev_m": lm7_peak_elev}

    # Parse requested UTC or current clock
    if args.utc:
        dt_now = datetime.datetime.fromisoformat(args.utc.replace("Z", "+00:00"))
    else:
        dt_now = datetime.datetime.now(datetime.timezone.utc)
    t_now = ts.from_datetime(dt_now)

    now_state = compute_state(t_now, eph, moon_me_frame, pk_lat, pk_lon, lm7_peak_elev)

    # Also evaluate exact peak solar elevation over a full 366-day sweep (finds Southern Summer Solstice illumination!)
    # AND build a 29.53-day (synodic lunar day) 6-hour keyframe track centered near peak illumination!
    days = np.arange(0.0, 366.0, 0.5)
    base_dt = datetime.datetime(dt_now.year, 1, 1, tzinfo=datetime.timezone.utc)
    best_el = -90.0
    best_dt = dt_now
    for d in days:
        cand_dt = base_dt + datetime.timedelta(days=float(d))
        st = compute_state(ts.from_datetime(cand_dt), eph, moon_me_frame, pk_lat, pk_lon, lm7_peak_elev)
        if st["sun"]["sps_elevation_deg"] > best_el:
            best_el = st["sun"]["sps_elevation_deg"]
            best_dt = cand_dt
    solstice_state = compute_state(ts.from_datetime(best_dt), eph, moon_me_frame, pk_lat, pk_lon, lm7_peak_elev)

    # Also compute a second dramatic raking angle where sunlight skims right across LM7 from Faustini's east/west side
    # Sweep 1 full lunar day (29.53 days) around `now` every 6 hours (119 keyframes)
    synodic_track = []
    for h in range(0, 29 * 24 + 13, 6):
        kdt = dt_now + datetime.timedelta(hours=h)
        st = compute_state(ts.from_datetime(kdt), eph, moon_me_frame, pk_lat, pk_lon, lm7_peak_elev)
        synodic_track.append(
            {
                "utc": st["utc"],
                "sun_az_deg": st["sun"]["sps_azimuth_ccw_from_plus_x_deg"],
                "sun_el_deg": st["sun"]["sps_elevation_deg"],
                "sun_dir_vec": st["sun"]["sps_dir_vec"],
                "earth_dir_vec": st["earth"]["sps_dir_vec"],
                "earth_illum_frac": st["earth"]["illuminated_fraction"],
            }
        )

    # Also evaluate hero landmark states at `now` and `solstice`
    lm_states_now = {}
    for name, lm in LANDMARKS.items():
        lm_states_now[name] = compute_state(t_now, eph, moon_me_frame, lm["lat"], lm["lon_e"], lm["elev_m"])

    # Pick exact hero showcase timestamp: highest solar elevation on LM7 Peak during this lunar month
    best_month = max(synodic_track, key=lambda x: x["sun_el_deg"])
    best_month_dt = datetime.datetime.fromisoformat(best_month["utc"].replace("Z", "+00:00"))
    best_month_state = compute_state(ts.from_datetime(best_month_dt), eph, moon_me_frame, pk_lat, pk_lon, lm7_peak_elev)

    out_dir = root / "faustini_map_pack" / "ephemeris"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = {
        "frame": "MOON_ME_DE421 (official NAIF moon_pa_de421_1900-2050.bpc + moon_080317.tf)",
        "ephemeris": "JPL DE421 (de421.bsp)",
        "azimuth_convention": "deg in [0, 360), CCW from +X East in MOON_ME South Polar Stereographic X/Y plane",
        "lm7_peak_sps_xy_m": {"x": round(lm7_peak_xy[0], 2), "y": round(lm7_peak_xy[1], 2), "elev_m": round(lm7_peak_elev, 2)},
        "current_utc": now_state,
        "best_this_lunar_month": best_month_state,
        "annual_peak_solar_elevation": solstice_state,
        "landmarks_at_current_utc": lm_states_now,
        "synodic_track_6h": synodic_track,
    }
    out_path = out_dir / "ephemeris_state.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== Exact JPL DE421 MOON_ME Ephemeris Report ===")
    print(f"Frame       : {out['frame']}")
    print(f"LM7 Peak    : lat={pk_lat:.4f}°, lon={pk_lon:.4f}°E, elev={lm7_peak_elev:.2f} m (SPS X={lm7_peak_xy[0]:.1f}, Y={lm7_peak_xy[1]:.1f})")
    print(f"\n[NOW] {now_state['utc']}")
    print(f"  Sun   : az={now_state['sun']['sps_azimuth_ccw_from_plus_x_deg']:.2f}°, el={now_state['sun']['sps_elevation_deg']:+.3f}°, diam={now_state['sun']['angular_diameter_deg']:.4f}° (sub-solar {now_state['sun']['sub_lat_deg']:+.3f}°, {now_state['sun']['sub_lon_e_deg']:+.2f}°E)")
    print(f"  Earth : az={now_state['earth']['sps_azimuth_ccw_from_plus_x_deg']:.2f}°, el={now_state['earth']['sps_elevation_deg']:+.3f}°, illum={now_state['earth']['illuminated_fraction']*100:.1f}%, diam={now_state['earth']['angular_diameter_deg']:.3f}°")
    print(f"\n[BEST THIS LUNAR MONTH] {best_month_state['utc']}")
    print(f"  Sun   : az={best_month_state['sun']['sps_azimuth_ccw_from_plus_x_deg']:.2f}°, el={best_month_state['sun']['sps_elevation_deg']:+.3f}°")
    print(f"\n[ANNUAL PEAK] {solstice_state['utc']}")
    print(f"  Sun   : az={solstice_state['sun']['sps_azimuth_ccw_from_plus_x_deg']:.2f}°, el={solstice_state['sun']['sps_elevation_deg']:+.3f}°")
    print(f"\nWrote {out_path} ({len(synodic_track)} 6h keyframes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

