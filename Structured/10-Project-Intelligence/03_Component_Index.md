# 03 — Component Index

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
> Per-subsystem quick reference: purpose, rejected approach, method, I/O, fallback, key citations, source files.

---

## PRISM-Detect — Ice Detection  ★ HARDEST / most-judged

- **Purpose:** produce a continuous ice-confidence surface with active rock rejection and depth class, on the supplied DFSAR cut.
- **Rejects:** CPR>1 & DOP<0.13 binary mask (physical degeneracy; noise-fragile; no depth).
- **Method (ordered):** CPR/DOP candidate pre-filter → polarimetric decomposition (Yamaguchi/Cloude-Pottier full-pol; **m-χ** hybrid-pol, `Wv = 1 − m`) → **L/S dual-frequency differential** (depth) → **thermal gate <110 K** (hard veto) → **geomorphology gate** (lobate rim / slope <10°, up-weight, non-circular) → fuse to continuous confidence.
- **Inputs:** DFSAR L+S full/hybrid-pol (required); OHRC/DEM (optional, for geomorphology gate); thermal/illumination layer (optional).
- **Outputs:** `ice_confidence.tif` (0–1), `depth_class.tif` {shallow/deep}, per-evidence flag rasters.
- **Feeds:** Site (plume buffers + proximity), Volume (integration mask).
- **Fallback:** single-band/hybrid-only → m-χ + CPR/DOP + thermal/geomorphology gate, *state the lost depth lever*; decomposition fails → CPR/DOP + m–δ scatter plot + thermal gate.
- **Key citations:** V4 Sinha 2026 (Faustini lobate-rim result; CPR>1 & DOP<0.13), V14 Raney 2012 (m-χ ice-vs-rock), V13 Bhiravarasu 2021 (instrument), V5 Li 2018 (multi-sensor cross-val), V11 Hayne 2021 (thermal cold traps).
- **Source:** `Stages/Stage-1`, `Implementation-Plan/02-Solution-Derivation/ice-detection-derivation.md`, `03-Build-Plan/ice-detection-build.md`, `04/Converged-Methodology.md §A`.
- **Confidence interpretation:** >0.8 high (→ volume + plume buffers); 0.5–0.8 moderate; <0.5 excluded. Never "ice confirmed."

---

## PRISM-Hazard — Hazard Mapping  ◆ Integration; innovation = "eyes in the dark"

- **Purpose:** continuous hazard cost surface across sunlit rim AND dark PSR floor, with uncertainty.
- **Rejects:** DEM slope + OHRC boulders + weighted sum (misses sub-metre boulders; blind on dark floor).
- **Method (layers):** slope/ruggedness with **Bekker** exponential slope cost + OHRC boulder detection where lit + SS-SFS in secondary-lit shadow + **DFSAR-derived roughness on the dark floor** + **Golombek CFA** `N(>D)=k·exp(−q·D)` for sub-resolution boulders → fuse.
- **Inputs:** OHRC, any DEM (OHRC stereo / LOLA), DFSAR backscatter.
- **Outputs:** `hazard_cost.tif`, `hazard_uncertainty.tif` (high where radar-inferred).
- **Feeds:** Site (scoring), Traverse (routing), World (cost/boulder priors).
- **Fallback:** no stereo DEM / SS-SFS time → slope from any DEM + DFSAR-roughness proxy + Golombek; classical boulder/shadow-length detection instead of CNN.
- **Key citations:** V9 Kumar 2026 (OHRC sub-metre DEM), V2 Sahu 2025 (SS-SFS), V13 Bhiravarasu 2021.
- **Source:** `Stages/Stage-2`, `02-Solution-Derivation/terrain-landing-site-derivation.md`, `03-Build-Plan/terrain-landing-site-build.md`, `04 §B`.

---

## PRISM-Site — Landing Site Selection  ◆ Integration + one genuine innovation

- **Purpose:** ranked landing ellipses that are safe, powered, comms-viable, reachable, and do not destroy the ice.
- **Rejects:** best-pixel weighted sum (ignores plume contamination; pixel ≠ region; decoupled from reachability).
- **Method:** hard constraints (slope <5°, boulders) → **descent-plume contamination exclusion buffer** around high-confidence ice → soft scoring (temporal illumination profile, ice proximity, terrain safety) → **ellipse/region-level** evaluation → **WoE prior + TOPSIS** ranking → **traverse-feasibility coupling**.
- **Inputs:** `ice_confidence.tif`, `hazard_cost.tif`, illumination model, DEM.
- **Outputs:** `landing_candidates.geojson` (ranked ellipses; plume clearance; feasibility verdict).
- **Fallback:** WoE+TOPSIS slips → simple constrained scoring (slope<limit AND plume-clear AND illumination>threshold AND nearest-to-ice), still keeping plume exclusion.
- **Key citations:** V12 Cao 2022 (WoE, 84% hit-rate), V10 Peña-Asensio 2024 (GIS-MCDM/**TOPSIS**), V9 Kumar 2026.
- **Innovation note:** descent-plume exclusion is the single most differentiating element; Apollo 12 / Surveyor 3 precedent; radius is a parameterised buffer.
- **Source:** `Stages/Stage-3`, derivation/build as above, `04 §B (PRISM-Site)`.

---

## PRISM-Traverse — Rover Path Planning  ○ Published backbone + PRISM constraint

- **Purpose:** power- and thermal-feasible route into the dark crater and back, plus a maximum-safe-dwell figure.
- **Rejects:** static A*/Dijkstra shortest path (energy- and thermal-agnostic).
- **Method:** Lamarre chance-constrained spatio-temporal backbone (attributed) → global 2D A* on `hazard_cost` + time-varying illumination (exponential slope cost; heavy shadow penalty) → **spline reduction** (2D path → 1D curve) → **1D ODE integration** of battery SoC + component temperature with hard floors → **max safe dwell time** + pre-computed escape paths.
- **Inputs:** `hazard_cost.tif`, chosen ellipse, illumination time-series, rover power/thermal params (assumed/parameterised).
- **Outputs:** `route.geojson` (timestamped), `dwell_time.json`, battery/temperature plots.
- **Feeds back:** feasibility verdict → Site. **Feeds:** World (physics reused), RL (route = warm-start).
- **Fallback:** 4D/spline slips → 2D energy-weighted A* with fixed max-shadow-steps budget; still yields a dwell figure.
- **Production extension:** onboard **D\*-Lite** reactive replanning.
- **Key citations:** V6 Lamarre & Kelly 2024, V7 Lamarre 2023, V8 Fa 2011 (roughness forward model).
- **Attribution discipline:** backbone is Lamarre's; PRISM's contribution = thermal-death constraint + dwell output. Say so.
- **Source:** `Stages/Stage-4`, derivation/build files, `04 §C`.

---

## PRISM-Volume — Ice Volume Estimation  ★ HARD & ILL-POSED

- **Purpose:** a defensible bounded ice-volume estimate over the top ~5 m, only where ice is high-confidence.
- **Rejects:** fixed-ε two-layer inversion × area × 5 m (non-unique; compaction-as-ice overestimate).
- **Method (over Detect's high-conf mask):** backscatter → **ε_eff** (Fa 2011) → **depth-graded compaction baseline subtraction** → **rock-volume subtraction via L/S** → **Maxwell-Garnett vs. Bruggeman** bracketing → **Monte-Carlo** over porosity/density → integrate fraction × pixel-area × depth (≤5 m).
- **Inputs:** `ice_confidence.tif` high-conf mask, calibrated DFSAR backscatter, published compaction/porosity profiles.
- **Outputs:** `ice_volume_envelope.json` (P5/P50/P95 m³) + assumptions sheet.
- **Fallback:** full inversion slips → area × depth × literature ice-fraction **range** (e.g. 10–30%) with the compaction caveat. **Never a single number.**
- **Key citations:** V8 Fa 2011, V4 Sinha 2026; (supporting) direct ε-from-SAR estimation, PM4W 2025 multi-metric method.
- **Physics anchor:** depth-graded compaction correction is the sharpest single physics insight — without it the estimate is physically wrong, not merely uncertain.
- **Source:** `Stages/Stage-5`, derivation/build files, `04 §D`.

---

## PRISM-World — Terrain Digital Twin  △ Differentiator infrastructure (idea submission)

- **Purpose:** a queryable simulated environment to train/stress-test the rover, and shared infrastructure for other subsystems.
- **Components:** terrain mesh (real interior DEM if supplied, else procedurally consistent with rim geometry + Hazard priors) + **ray-traced solar irradiance** (libration + 87.2° S) + **thermal field** (~25 K shadow / warm rim) + regolith slip/sinkage model.
- **Inputs:** Hazard cost/boulder priors, crater geometry/latitude, Traverse thermal/battery physics (reused).
- **Outputs:** simulation environment object (training substrate for RL).
- **Source:** `Stages/Stage-6`, `Implementation-Plan/PRISM-RL-v2-Upgraded.md`.

---

## PRISM-RL — Adaptive Navigation Agent  △ Headline differentiator (idea submission)

- **Purpose:** an agent that survives plan execution when reality diverges — out-surviving open-loop A*.
- **Method:** PPO (`stable-baselines3`) **warm-started from A\* route**, narrow structured state (slope, slip, bearing/distance, SoC, thermal margin, irradiance forecast), small network, **procedural curriculum**; **checkpoint-based replanning**; **real-time anomaly detection** (slip / thermal-power / **stability**); hard **anti-toppling action-masking safety layer**; three-tier anomaly response (micro-correct / reroute / retreat).
- **Inputs:** PRISM-World (training env), Traverse route (warm-start/reference).
- **Outputs:** trained policy + reward curves + ≥1 head-to-head A*-vs-RL survival scenario.
- **Delivery tiers:** T1 (3D mesh + trained agent + demo) / T2 (2D grid twin, same loop) / T3 (architecture + partial curves). Label the tier honestly.
- **Source:** `Stages/Stage-6`, `Implementation-Plan/PRISM-RL-v2-Upgraded.md`, `04/05` accept it as central differentiator (D6).

---

## Stage 7 — Data Ingestion & Preprocessing  ▶ First task

- **Purpose:** turn PRADAN PDS4 products into an aligned, analysis-ready unified grid.
- **Method:** bounding-box download (Level-3C preferred, then Level-2) → parse `.xml` label first (gatekeeper) → coordinate-verify/discard → extract `.img/.tif` → resample/reproject to unified grid (OHRC→DFSAR ~2 m) → emit `.npy`/GeoTIFF/`.json`/`.geojson`.
- **Tools:** `xml.etree.ElementTree`, `rasterio`/GDAL, MIDAS (raw calibration only), QGIS/ENVI (validation).
- **Source:** `Stages/Stage-7`.

---

## Cross-reference: PS deliverables → components

| Problem-statement deliverable | PRISM component(s) |
|---|---|
| Identify/map subsurface ice regions | PRISM-Detect |
| Radar polarimetric ice-vs-rock discrimination | PRISM-Detect |
| Terrain + illumination → landing site | PRISM-Hazard + PRISM-Site |
| Optimal rover traverse | PRISM-Traverse (+ PRISM-RL) |
| Ice volume in top ~5 m | PRISM-Volume |

## Design decisions (locked)

- **D1:** Detect full-pol decomposition + L/S differential; one-time data-check branch (full→Yamaguchi / hybrid→m-χ / single→fallback).
- **D2:** OHRC/DEM stages degrade gracefully to DFSAR-only forms.
- **D3:** volume as a 95% envelope (correct form for an inverse problem, not a hedge).
- **D4:** doubly-shadowed identification scoped to the given crater; hemisphere-scale is production extension.
- **D5:** Traverse backbone = Lamarre (attributed); contribution = thermal-death constraint + dwell.
- **D6:** PRISM-World + PRISM-RL accepted as central differentiator; pick tier before the deck, label honestly.
- **Hard line:** never reintroduce fabricated figures / the Virupakshappa citation (see `06_Assumptions_and_Constraints.md`).
