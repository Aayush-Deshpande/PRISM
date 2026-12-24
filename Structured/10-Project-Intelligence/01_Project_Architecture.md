# 01 — Project Architecture

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.

## System shape

PRISM is a **five-stage pipeline** with a **feasibility feedback loop** and an **adaptive-intelligence overlay**, fed by a single **ingestion front-end**, and governed by two cross-cutting rails: **citation integrity** and **scope honesty**.

```
DFSAR + OHRC + DEM (supplied / auxiliary)
          │
   [Stage 7] Data Ingestion & Preprocessing (PDS4 → unified grid)
          │
   [1] PRISM-Detect ──► ice_confidence.tif (0–1) + depth_class.tif
          │                        │
          ├────────────────────────┼──────────────► [5] PRISM-Volume ──► ice_volume_envelope.json (P5/P50/P95)
          ▼                        ▼
   [2] PRISM-Hazard ──► hazard_cost.tif + hazard_uncertainty.tif
          │                        │
          ▼                        ▼
   [3] PRISM-Site  ◄── ice_confidence + hazard_cost + illumination
          ⇅  (feasibility loop: site not final until a route exists)
   [4] PRISM-Traverse ──► route.geojson + dwell_time.json + escape paths
          │
   (Hazard priors + Traverse physics + crater geometry)
          ▼
   [6] PRISM-World (terrain twin + ray-traced irradiance + thermal field)
          ▼
       PRISM-RL (PPO, warm-started from A* route)
          ▼
   A*-vs-RL comparative survival demo
```

## Stage 0 (foundation) — Problem Mental Model

Not a compute stage; the lens every stage is checked against. See `00_Project_Mental_Model.md`.

## Stage 7 (front-end) — Data Ingestion & Preprocessing

- **Source:** PRADAN portal (`pradan.issdc.gov.in/ch2/`). Use a **bounding-box spatial filter** on the crater coordinates — reduces 60+ zips to 2–3 relevant files. Do **not** "download all."
- **Preferred products:** DFSAR **Level-3C** (polar mosaics; CPR/DOP pre-computed) or **Level-2** (calibrated).
- **PDS4 format:** each product is a pair — heavy data file (`.img`/`.dat`/`.tif`) + lightweight `.xml` label (geographic corners, pixel resolution, calibration coefficients). **Read the XML first**; use it as a gatekeeper to discard out-of-bounds files.
- **Unified grid:** resample/reproject everything onto a common grid (OHRC ~0.25 m → DFSAR ~2 m reference) via `rasterio.warp` / GDAL.
- **Outputs:** `.npy` / GeoTIFF (rasters), `.json` (scalars), `.geojson` (vectors). A FastAPI backend is implied for serving results.

### Data products and roles

| Dataset | Resolution | Sees dark floor? | Primary use |
|---|---|---|---|
| DFSAR L-band | ~2 m | ✅ (radar) | Ice detection, dark-floor roughness, deep returns |
| DFSAR S-band | ~2 m | ✅ (radar) | Depth discrimination (vs. L) |
| OHRC | ~0.25 m | ❌ (optical) | Boulder map + DEM, sunlit terrain only |
| TMC-2 | ~5 m | ❌ | Coarse stereo DEM (slopes) |
| LOLA (public) | ~20 m | Partial | Fallback DEM |

## Stage 1 — PRISM-Detect (Ice Detection) — HARDEST

- **Reject:** CPR>1 & DOP<0.13 → binary mask (physical degeneracy; noise-fragile; no depth).
- **Method:** CPR/DOP as *candidate pre-filter only* → **polarimetric decomposition** (Yamaguchi/Cloude-Pottier full-pol; **m-χ** hybrid-pol, key identity **Wv = 1 − m**) → **L/S dual-frequency differential** (depth) → **thermal gate <110 K** (veto) → **geomorphology gate** (lobate rim / low slope, up-weight) → **fuse** into a continuous confidence surface.
- **Outputs:** `ice_confidence.tif` (0–1), `depth_class.tif` {shallow/deep}, per-evidence flag rasters.
- **Feeds:** Site (plume buffers + proximity target) and Volume (integration mask).

## Stage 2 — PRISM-Hazard (Hazard Mapping) — Integration; key innovation "eyes in the dark"

- **Reject:** DEM slope + OHRC boulders + weighted-sum (coarse DEMs miss sub-metre boulders; OHRC blind on the dark floor).
- **Layers:** slope/ruggedness (Bekker terramechanics → **exponential** slope cost) + OHRC boulder detection where lit + SS-SFS in secondary-lit shadow + **DFSAR-derived roughness on the dark floor** + **Golombek size-frequency extrapolation** (`N(>D) = k·exp(−q·D)`) for sub-resolution boulders.
- **Outputs:** `hazard_cost.tif`, `hazard_uncertainty.tif` (high where radar-inferred).
- **Feeds:** Site (scoring substrate), Traverse (routing substrate), World (priors).

## Stage 3 — PRISM-Site (Landing Site) — Integration + one genuine innovation

- **Reject:** best-pixel weighted sum (ignores plume contamination; a pixel isn't a viable region; decoupled from reachability).
- **Method:** hard constraints (slope, boulders) → **descent-plume contamination exclusion buffer** around high-confidence ice (Apollo 12 / Surveyor 3 precedent) → soft scoring over temporal illumination + ice proximity + terrain safety → **region/ellipse-level** evaluation → **WoE prior + TOPSIS** ranking → **traverse-feasibility coupling**.
- **Outputs:** `landing_candidates.geojson` (ranked ellipses + plume clearance + feasibility verdict).

## Stage 4 — PRISM-Traverse (Rover Path) — Published backbone + PRISM's constraint

- **Reject:** static A*/Dijkstra (energy- and thermal-agnostic; strands a solar rover in shadow / lets it freeze).
- **Backbone:** Lamarre chance-constrained spatio-temporal planning (V6/V7, openly attributed).
- **PRISM contribution:** explicit **component-temperature death constraint** (often binding before battery, ~25 K sink) + **hierarchical 2D-A* → 1D-spline** ODE integration (avoids ~10¹⁰-node 4D grid) + **Maximum Safe Dwell Time** output + pre-computed escape paths. Slope cost exponential (Bekker); shadow cells heavily penalised.
- **Outputs:** `route.geojson` (timestamped), `dwell_time.json`, battery/temperature time-series.
- **Feeds back:** feasibility verdict to Site (the ⇄ loop).
- **Production extension:** onboard **D\*-Lite** reactive replanning (not built for the hackathon).

## Stage 5 — PRISM-Volume (Ice Volume) — HARD & ILL-POSED

- **Reject:** fixed-ε two-layer inversion × area × 5 m (non-unique; misreads depth compaction as ice).
- **Method (over Detect's high-confidence mask only):** backscatter → **effective dielectric ε_eff** (Fa 2011 forward model) → **depth-graded compaction baseline subtraction** (the sharpest physics point) → **rock-volume subtraction via L/S** → **Maxwell-Garnett vs. Bruggeman** bracketing → **Monte-Carlo** over porosity/density → integrate fraction × pixel-area × depth (≤5 m).
- **Outputs:** `ice_volume_envelope.json` (P5/P50/P95 m³) + assumptions sheet. **Never a single number.**

## Stage 6 — PRISM-World + PRISM-RL (Adaptive Intelligence) — DIFFERENTIATOR

- **PRISM-World:** simulated terrain twin = terrain mesh (real interior DEM if supplied, else procedurally consistent with rim geometry + Hazard priors) + **ray-traced solar irradiance** (sun position vs. libration + 87.2° S latitude) + **thermal field** (lit warms, shadow ~25 K) + regolith slip/sinkage model (calibrated to published rover-mobility studies).
- **PRISM-RL:** PPO agent (`stable-baselines3`), **warm-started from PRISM-Traverse's A\* route**, trained on a **procedural curriculum** (slope/slip/shadow-timing/injected-hazard variants). Features include a short **irradiance forecast** lookahead (legitimate simulated-twin advantage). Adds **checkpoint-based replanning**, **real-time anomaly detection** (slip / thermal-power / **stability**), and a hard **anti-toppling action-masking safety layer** on top of PPO.
- **Output:** trained policy + reward curves + ≥1 head-to-head scenario where the RL run survives a hazard the open-loop A* execution does not.
- **Delivery tiers (choose and label honestly):** Tier 1 (3D mesh + ray-traced irradiance + trained agent + demo); Tier 2 (2D grid twin + simplified irradiance + same RL loop); Tier 3 (full MDP/reward/architecture + partial curves as production-vision).

## The data contract (shared artifacts)

| Artifact | Type | Produced by | Consumed by |
|---|---|---|---|
| `ice_confidence.tif` | float raster 0–1 | Detect | Site (plume/proximity), Volume (mask) |
| `depth_class.tif` | category {shallow/deep} | Detect | Site, Volume |
| `hazard_cost.tif` | float raster | Hazard | Site (scoring), Traverse (routing) |
| `hazard_uncertainty.tif` | float raster | Hazard | Site (down-weighting) |
| `landing_candidates.geojson` | ranked ellipses | Site | Traverse (start point) |
| `route.geojson` | timestamped waypoints | Traverse | RL (warm-start) |
| `dwell_time.json` | scalar (min) | Traverse | Presentation |
| `ice_volume_envelope.json` | {P5,P50,P95 m³} | Volume | Presentation |
| PRISM-World env | simulation object | World | RL (training) |
| Trained PPO policy | ML model | RL | A*-vs-RL comparison |

## Integration contract (the couplings that matter)

1. **Detect → Site & Volume:** high-confidence connected components of `ice_confidence.tif` define plume-buffer centers, the proximity target, and the volume-integration mask. A looser detector inflates both the buffer and the volume.
2. **Hazard → Site & Traverse:** the same cost surface scores ellipses and routes the rover; `hazard_uncertainty.tif` down-weights radar-inferred dark cells.
3. **Site ⇄ Traverse (feedback loop):** a site is provisional until a power/thermal-feasible route is returned; otherwise the next ranked ellipse is tried. *This closes the historical "subsystems disconnected" audit finding.*
4. **Uncertainty propagation (cross-cutting):** confidence flows forward end-to-end.
5. **(Hazard + Traverse + geometry) → World → RL:** priors and physics are **reused, not duplicated**.

## Fallback / degradation priority

If time runs short, protect outputs in this order: **(1) `ice_confidence.tif`, (2) `ice_volume_envelope.json`**, (3) landing, (4) route, (5) RL (degrade Tier 1→2→3, labeled). Per-subsystem fallbacks exist (e.g. single-band → m-χ + gates without the L/S lever; WoE+TOPSIS → simple constrained scoring that still keeps plume exclusion; 4D thermal → 2D A* with a fixed max-shadow-steps budget; full inversion → area×depth×literature ice-fraction *range*). Traverse and landing may degrade to "logic demonstrated on assumed inputs" with little scoring loss; detection and volume may not.

## Tech stack

Python: `numpy`, `scipy`, `rasterio`, `GDAL`, `scikit-image`, `OpenCV`, `pandas`, `geopandas`, `shapely`, `networkx`, `stable-baselines3`, `gymnasium`; `matplotlib`/`pyvista`/`open3d` for visuals; `MIDAS` only if raw DFSAR calibration is needed; QGIS/ArcGIS/ENVI for validation.
