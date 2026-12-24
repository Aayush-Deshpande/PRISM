# Stage 3 — Landing Site Selection: PRISM-Site

> **Difficulty: Integration/Effort + one genuine innovation — descent-plume exclusion.**

---

## The Core Problem

You cannot land inside the doubly-shadowed crater — no sunlight to power the lander, thermal shock destroys electronics. You need to land on the sunlit rim or a nearby illuminated plateau, but **the site must satisfy thermal, power, communication, and rover-access constraints simultaneously**, AND must not destroy the ice target you just found.

### Why the Obvious Approach Fails

**"Slope map from DEM + boulder count from OHRC + weighted-sum site score → pick the top pixel"**

Rejected because:
1. **The descent plume can destroy the ice target.** Landing rockets heat, blast, and sublimate the surface. If the landing ellipse overlaps the ice, you destroy the science target before the rover ever moves. This is the Apollo 12/Surveyor 3 precedent — landing blast altered surface composition in the direct zone.
2. **A "best pixel" is not a viable region.** A site must be scored as a viable landing ellipse (~100–200 m radius), not as an individual pixel that may be surrounded by hazards.
3. **Site choice is decoupled from rover reachability.** Picking the "best" site ignores whether the rover can actually reach the ice from there.

---

## PRISM-Site: The Correct Approach

### The Concept: Multi-Criteria Decision Analysis (MCDA)

A site must satisfy **thermal, power, and communication constraints** simultaneously:
- `> 70%` annual sunlight (temporal illumination profile, not a static snapshot)
- Direct-To-Earth (DTE) communication visibility
- Slopes `< 5°`
- Zero major boulders
- **Not within the plume contamination exclusion zone** around the ice

### Phase 1 — Hard Constraints (Kill Switches)

```python
FOR EACH pixel in candidate zone:
    slope = calculate_gradient(DEM_pixel)
    IF slope > 5_degrees:
        CONTINUE  # Hard discard
    IF OHRC_boulder_detected(pixel) == TRUE:
        CONTINUE  # Hard discard
    IF pixel_in_plume_exclusion_zone(pixel, ice_confidence_tif):
        CONTINUE  # CRITICAL: protects the ice target
```

### Phase 2 — Descent-Plume Contamination Exclusion (THE KEY INNOVATION)

This is the **single most differentiating element** in PRISM-Site — nothing simpler produces it.

**The physics:**
- A descent engine generates a supersonic exhaust plume that scours the surface and ejects material sideways in a cone.
- The plume can heat, blast, and sublimate surficial ice deposits.
- The contamination radius is typically **hundreds of metres** depending on engine thrust and terrain geometry.

**Implementation:**
```python
# Compute exclusion buffer around every high-confidence ice pixel
plume_radius = estimate_plume_contamination_radius(engine_params, terrain_slope)
exclusion_zone = buffer(ice_confidence_tif > 0.8, radius=plume_radius)

# Hard constraint: landing ellipse must NOT overlap exclusion_zone
IF expand_to_ellipse(candidate_pixel).intersects(exclusion_zone):
    REJECT candidate
```

### Phase 3 — Soft Scoring (Weighted Boolean Intersection)

For candidates that pass hard constraints, score with:

```python
FUNCTION find_optimal_landing_ellipse(grid_map):
    best_score = -INFINITY
    landing_site = NULL

    FOR EACH pixel IN grid_map:
        # Hard constraints already applied above

        # Soft constraint 1: Temporal illumination (NOT just a static % — use time-series)
        sunlight_score = get_annual_illumination_timeseries(pixel)
        # Penalise eclipse patterns that would cut power mid-traverse

        # Soft constraint 2: Ice proximity (shorter drive = less battery used in dark)
        distance_to_target = euclidean_distance(pixel, target_ice_centroid)
        distance_score = 1.0 / distance_to_target

        # Soft constraint 3: Terrain safety (from PRISM-Hazard)
        safety_score = 1.0 - normalise(hazard_cost.tif[pixel])

        # Weighted total (weights from MCDM analysis)
        total_score = (sunlight_score * 0.5) + (distance_score * 0.3) + (safety_score * 0.2)

        IF total_score > best_score:
            best_score = total_score
            landing_site = pixel

    RETURN expand_to_ellipse(landing_site)
```

### Phase 4 — Region-Level Evaluation (Ellipse Scoring, Not Pixel Scoring)

Scores are evaluated over the **landing ellipse area** (~100–200 m radius), not a single pixel.

- A pixel that passes all checks but sits in a 200m asteroid ejecta field is rejected.
- The whole ellipse must satisfy the constraints.

### Phase 5 — TOPSIS / WoE Multi-Criteria Ranking

Apply **Weights of Evidence (WoE)** to set objective terrain-safety priors + **TOPSIS** for multi-criteria ranking of the ellipse candidates.

- **WoE (Cao et al. 2022):** statistical model showing 84% of known safe landing sites fall in "suitable" zones by terrain metrics → use this as the objective prior.
- **TOPSIS:** rank candidates by normalised distance from ideal (best on all criteria) and anti-ideal (worst on all criteria).

```python
# TOPSIS ranking over candidate ellipses
from scipy.spatial.distance import euclidean

criteria_matrix = [
    [sunlight, safety, ice_proximity, plume_clearance]
    for each ellipse candidate
]

# Weighted normalised decision matrix
# Distance from ideal solution → rank
candidates_ranked = topsis(criteria_matrix, weights=[0.5, 0.2, 0.2, 0.1])
```

### Phase 6 — Traverse-Feasibility Coupling (THE FEEDBACK LOOP)

**The site is NOT finalised until PRISM-Traverse confirms a feasible route exists.**

```
PRISM-Site proposes top candidate ellipse
        ↓
PRISM-Traverse checks: can a power/thermal-feasible route exist from this ellipse to the ice?
        ↓ No feasible route
Reject this ellipse → try next ranked candidate
        ↓ Feasible route confirmed
Finalise landing site
```

This feedback loop closes the subsystem-decoupling failure that every simpler approach has.

---

## Landing Site Criteria Summary

| Criterion | Hard Threshold | Why |
|---|---|---|
| Slope | `< 5°` | Lander stability margin |
| Boulder density | Zero major boulders | Touchdown safety |
| Plume exclusion | Ellipse must clear ice buffer | Preserves science target |
| Annual sunlight | `> 70%` | Power for lander + communication relay |
| Eclipse patterns | No long continuous blackouts | Continuous power for rover traverse |
| DTE comms | Line-of-sight to Earth | Mission communications |

---

## Build Specifications

### Processing Steps

1. Generate candidate ellipses on safe-ish, illuminated terrain near the crater.
2. **Descent-plume exclusion:** forbid overlap with plume-radius buffer around high-confidence ice.
3. Score each ellipse: WoE prior + TOPSIS over (terrain safety, illumination time-series, ice proximity) — evaluated over ellipse area.
4. For top candidates, **call PRISM-Traverse** for feasibility check; reject infeasible; finalise ranked set.

### Inputs
- `ice_confidence.tif` (from PRISM-Detect)
- `hazard_cost.tif` (from PRISM-Hazard)
- Illumination model (long-term solar geometry)
- DEM for slope calculations

### Outputs
- `landing_candidates.geojson` — ranked ellipses with attributes:
  - Terrain safety score
  - Illumination profile
  - Ice proximity
  - Plume clearance distance
  - Feasibility verdict from PRISM-Traverse

### Tools
- `numpy`, `pandas`, `geopandas`, `shapely`

---

## Fallback Plans

| Situation | Fallback |
|---|---|
| WoE+TOPSIS stack slips | Simple constrained scoring: slope < limit AND plume-clear AND illumination > threshold AND nearest-to-ice. Still encodes the plume-exclusion innovation — the part that matters. |

---

## Dependencies

| Direction | Dependency |
|---|---|
| **Consumes** | `ice_confidence.tif` (plume buffers + proximity); `hazard_cost.tif` (scoring substrate); illumination model |
| **Feeds ⇄ PRISM-Traverse** | Proposes start ellipse; receives feasibility verdict; rejected if no route exists |
| **Outputs** | `landing_candidates.geojson` → PRISM-Traverse start point |

---

## Key Citations

| Ref | Citation | What it confirms |
|---|---|---|
| V12 | Cao, Y. et al. (2022). *"Selection of Whole-Moon Landing Zones Based on Weights of Evidence and Fractals."* Remote Sensing 14(18):4623 | 84% of known landing sites fall in "suitable" WoE zones — real number |
| V10 | Peña-Asensio, E. et al. (2024). *"Evaluating potential landing sites for the Artemis III mission using GIS-MCDM + TOPSIS."* Acta Astronautica | TOPSIS as the ranking method |
| V9 | Kumar et al. (2026). OHRC sub-metre DEM | Slope maps for the landing zone |
