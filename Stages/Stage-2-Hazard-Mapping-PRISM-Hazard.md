# Stage 2 — Hazard Mapping: PRISM-Hazard

> **Difficulty: Integration/Effort. Key innovation: seeing in the dark using radar.**

---

## The Core Problem

The science target floor is in **permanent shadow** — OHRC is blind exactly where the rover must operate. A purely optical hazard map has a critical hole at the most important location.

### Why the Obvious Approach Fails

**"Slope map from DEM + boulder count from OHRC + weighted-sum site score"**

Rejected because:
- Global DEMs (~10–20 m) **miss the sub-metre boulders** that actually kill landers/rovers.
- OHRC is **blind on the dark crater floor** — exactly where the rover must operate.
- A weighted-sum best pixel ignores the descent-plume contamination risk and decouples site choice from rover reachability.

---

## PRISM-Hazard: The Correct Approach

A **continuous Hazard Cost Surface** that works across both the sunlit rim AND the dark PSR floor.

### Layer 1 — Slope & Terrain Ruggedness (Macro-Hazards)

**Source data:** Any available DEM (OHRC stereo where lit, LOLA as fallback).

**The Math — Slope calculation (NumPy):**
```
slope = arctan( sqrt( (∂Z/∂x)² + (∂Z/∂y)² ) )
```

**Hard thresholds:**
- `slope > 15°` → **INFINITE cost** → hard wall for rover
- `slope > 5°` → **INFINITE cost** → hard wall for landing

**Why a rover tips at 15°:** Lunar soil at the poles is highly porous ("fairy-castle structure"). On a 10° slope, wheels slip — to move 1 m forward, wheels may need to spin 1.5 m. This is the **Slip Ratio** (Bekker terramechanics). The cost function must reflect this physically, not just geometrically.

**Bekker Terramechanics (incorporated into cost function):**
- Calculates **soil sinkage** and **drawbar pull** required to overcome shear strength of regolith at specific slope angles.
- Lunar regolith parameters from published Apollo/Luna rover-mobility studies.
- Cost of a slope pixel scales **exponentially** with angle, not linearly.

### Layer 2 — Boulder Detection in Lit Terrain (Sub-Metre Hazards)

**Source data:** OHRC (~0.25 m/pixel) — sunlit terrain only.

**Method:** Classical shadow-length detection → boulder diameter/height estimation.
- Optional: Light CNN (blob detection) if GPU time available during hackathon.

**Golombek Size-Frequency Power-Law (The Statistical Extension):**

The Golombek rock size-frequency (Cumulative Fractional Area — CFA) model is the critical tool for **predicting invisible sub-metre boulders**:

1. Count large boulders visible in OHRC.
2. Fit an **exponential decay curve** to size vs. frequency.
3. Extrapolate: predict how many invisible 0.3–0.5 m (lander-killing) boulders statistically exist per pixel.

> We aren't avoiding specific rocks — we're avoiding pixels with a **statistically high probability of containing lander-killing debris**.

**Implementation:**
```python
# Golombek CFA model
# N(>D) = k * exp(-q * D)
# where D = boulder diameter, q = decay constant, k = normalisation
# Fit k and q from observed OHRC boulder counts
# Extrapolate to sub-resolution sizes
```

### Layer 3 — SS-SFS Topography in Secondary-Lit Shadow

**Source data:** OHRC imagery of secondary-lit shadow zones (if available).

**Method:** Shape-from-Shading (SS-SFS) — recovers topographic detail from faint indirect illumination.

- Applicable only to the narrow transition zone (secondary/scattered light from crater walls).
- Not applicable to the fully doubly-shadowed floor.

### Layer 4 — DFSAR-Derived Roughness on the Dark Floor (THE KEY INNOVATION)

**Source data:** DFSAR backscatter (L-band and/or S-band).

This is the **only sensor that can see the dark crater floor**. OHRC is completely blind there.

**Method — Radar roughness proxy:**
- Extract backscatter amplitude and angular response from DFSAR over the dark floor.
- Higher backscatter variance → higher surface roughness → higher hazard cost.
- Correlate radar backscatter with boulder density using the CPR-as-rock-density relation (from Metaplan SUHM approach).

**Why this matters:** It removes the optical blind spot — the single biggest robustness gain in the entire hazard pipeline. Every optical-only approach has a hole precisely at the science target.

### Fusion into Hazard Cost Surface

Fuse all layers into a single `hazard_cost.tif`:

```python
# Pseudo-code
hazard_cost = (
    w_slope    * slope_cost      +   # Hard infinite at >15°
    w_boulder  * boulder_density +   # Golombek-extrapolated
    w_radar    * radar_roughness     # DFSAR proxy (dark floor)
)

# Also produce uncertainty raster
hazard_uncertainty = compute_uncertainty(
    dark_floor_mask,    # High uncertainty where only radar was used
    golombek_CI,        # Statistical confidence bounds from CFA
    dem_resolution      # Higher uncertainty at lower DEM res
)
```

**Outputs:**
- `hazard_cost.tif` — continuous cost surface, high = dangerous
- `hazard_uncertainty.tif` — confidence/uncertainty (high in radar-inferred dark regions)

---

## Build Specifications

### Processing Steps

1. Slope / terrain-ruggedness from any available DEM (OHRC stereo where lit).
2. Boulder detection in lit terrain (classical blob/shadow-length, or CNN if GPU time allows).
3. SS-SFS topography in secondary-lit shadow (if OHRC of shadowed area exists).
4. **DFSAR-derived roughness proxy on the dark floor** (backscatter/angular response).
5. **Golombek size-frequency power-law** to extrapolate unseen sub-metre boulders.
6. Fuse layers → `hazard_cost.tif` + `hazard_uncertainty.tif`.

### Inputs
- OHRC imagery (sunlit terrain boulder mapping)
- Any DEM (OHRC stereo or LOLA public)
- DFSAR backscatter (dark floor roughness)

### Outputs
- `hazard_cost.tif`
- `hazard_uncertainty.tif`

### Tools
- `rasterio`, `scikit-image`, `OpenCV`, `numpy`, `scipy`

---

## Fallback Plans

| Situation | Fallback |
|---|---|
| No stereo DEM / SS-SFS time | Slope from any available DEM + DFSAR-roughness proxy on floor + Golombek extrapolation; skip CNN, use classical boulder/shadow-length detection |

---

## Dependencies

| Direction | Dependency |
|---|---|
| **Consumes** | OHRC, DEM, DFSAR backscatter |
| **Feeds → PRISM-Site** | `hazard_cost.tif` used for ellipse scoring; `hazard_uncertainty.tif` down-weights risky cells |
| **Feeds → PRISM-Traverse** | Same `hazard_cost.tif` is the routing substrate for the rover path |
| **Feeds → PRISM-World** | Cost surface + boulder-density priors consumed by the terrain digital twin |

---

## Key Citations

| Ref | Citation | What it confirms |
|---|---|---|
| V9 | Kumar, A. et al. (2026). *"Sub-metre Lunar DEM Generation and Validation from Chandrayaan-2 OHRC Multi-View Imagery."* arXiv 2604.01032 | OHRC ~20–30 cm/pixel; sub-metre DEM via open-source photogrammetry |
| V2 | Sahu, C. et al. (2025). *"Secondary scattering shape from shading for precise terrain reconstruction of the lunar PSRs."* | SS-SFS topography recovery |
| V13 | Bhiravarasu et al. (2021). DFSAR characterisation | Instrument performance for roughness extraction |
