# Domain Models & Data Architecture

> **In Plain English:** PRISM has not defined Python classes or database tables yet. This document describes the five core "things" (data structures and bundles) the system works with—from stacked lunar map tiles to the final Mission Intelligence Package and its `APPROVE / REVISE / REJECT` assessment—and flags the exact schemas we still need to write.

---

## 1. How Data Flows Through PRISM

```mermaid
flowchart LR
    Tile["Polar Map Tile\n(Elevation, Imagery, Uncertainty, Provenance)"]
    Radar["Radar & Thermal Inputs\n(Calibrated DFSAR L+S, Diviner, OHRC)"]
    Gates["4 Rock-Rejection Gates\n(Scattering, L/S Freq, >110 K, Morphology)"]
    Ice["Ice Confidence Surface\n(0-1 Score + Depth Class + Bounds)"]
    Twin["Digital Twin World\n(Terrain, Shadows, Thermal, Rover Physics)"]
    Pkg["Mission Intelligence Package\n(5 Confidence-Tagged Deliverables)"]
    Verdict["Validation Verdict\n(APPROVE / REVISE / REJECT)"]

    Tile --> Twin
    Tile --> Gates
    Radar --> Gates --> Ice
    Ice --> Pkg
    Twin --> Pkg
    Pkg --> Verdict
    Twin --> Verdict
```

---

## 2. The Five Core Domain Entities

### 1. Polar Geospatial Tile & Coverage Map
*Where the terrain and map layers live ([`idea.txt.txt`](../references/idea.txt.txt)).*

- **Geographic Coverage:** Covers **80°S–90°S** continuously as the primary domain, plus **75°S–80°S** as an outer context ring.
- **Coordinate System:** Internally uses a metric **South Polar Stereographic** grid centered on the South Pole so distances, slopes, and shadows never distort near -90°.
- **Nested Elevation Stack:** Combines `20 m/px` (80°S–90°S), `10 m/px` (83°S–90°S), and `5 m/px` (87°S–90°S) LOLA elevation data with `5 m/px` NASA Shape-from-Shading patches and `1–4 m/px` local stereo (`LROC NAC`, `OHRC`, `TMC-2`) where available.
- **Layers Stored per Tile:**
  - *Elevation* (meters relative to lunar reference sphere, e.g., the `-6` to `+4 km` relief shown in [`boundary.jpeg`](../assets/figures/boundary.jpeg)).
  - *Optical Imagery* (acknowledging jagged swath boundaries and unmapped black `nodata` regions as seen in [`raw_2d.jpeg`](../assets/figures/raw_2d.jpeg)).
  - *Uncertainty & Interpolation Mask* (critical because ~90% of pixels in some `5 m` LOLA DEMs are interpolated).
  - *Provenance* (which spacecraft, instrument, effective resolution, and calibration tool produced each cell).
  - *Coverage & Resolution Map* (required before any terrain modeling starts).
  - *Landmark Overlay* (optional catalog of named craters and candidate rim sites like `SR1–3`, `CR1`, `GR1–2`, `MP1–2`, and `LP1–3` shown in [`craters.jpeg`](../assets/figures/craters.jpeg) and [`craters_2d.jpeg`](../assets/figures/craters_2d.jpeg)).

> **Open Schema Design (Not Yet in Code):** Exact tile dimensions, raster storage format (`COG` vs `Zarr`), `nodata` sentinel values, and exact WKT2 coordinate definition.

---

### 2. Radar Candidate & Hypothesis Elimination Record
*How PRISM separates real subsurface ice from rock look-alikes (Slides 5–6).*

Each candidate location moves through four clear stages:
1. **Candidate Screen (`CPR / DOP`):** Circular Polarization Ratio and Degree of Polarization flag interesting spots—**strictly as a screening filter**, never as final proof.
2. **Scattering Decompositions:** Computes `m-χ`, `Yamaguchi`, `Freeman–Durden`, and `Cloude–Pottier` features from calibrated `DFSAR L+S`.
3. **Four Independent Rock-Rejection Gates:**
   - **Scattering Gate:** Rejects dominant double-bounce radar returns (classic signature of rocks and dihedral crater walls).
   - **Frequency (L/S) Gate:** Rejects shallow surface-roughness responses that do not match buried subsurface volume scattering.
   - **Thermal Gate:** Rejects zones warmer than **`110 K`**, where water ice cannot remain stable against sublimation.
   - **Geomorphology Gate:** Rejects blocky or angular rocky terrain visible in high-res `OHRC` / `LROC NAC` imagery.
4. **Confidence Estimation:** Combines surviving evidence via Bayesian / Weights-of-Evidence fusion and Monte-Carlo uncertainty sampling into a `0–1` score plus a `Depth Class`.

> **Open Schema Design (Not Yet in Code):** Exact depth-class intervals within the `Top ~5 m` envelope, polarimetric input tensor format, and prior/likelihood parameters for Bayesian fusion.

---

### 3. Mission Intelligence Package *(The Main Output)*
*PRISM's single, integrated, confidence-tagged deliverable handed to the validator (Slide 7).*

It bundles **five tightly coupled artifacts**:

| Deliverable | What It Contains | Key Guarantees |
| --- | --- | --- |
| **Ice Confidence Surface** | Spatial map (`0–1` score + Depth Class) | *Confidence, not a verdict*; carries error bounds & provenance |
| **Hazard Surface** | Spatial landing & driving risk map | Captures slopes, boulders, shadow zones, and terrain uncertainty |
| **Landing Site** | Recommended touchdown point + safety margin | Balances flat terrain, sunlit power/comms access, and reachability |
| **Traverse Plan + Max Dwell** | Energy-feasible path + safe science stop duration | Satisfies battery, thermal, Earth line-of-sight, slope, and hazard limits |
| **Ice-Volume Envelope** | Bounded subsurface ice estimate | Reports a range (low/mid/high) rather than false single-number precision |

> **Open Schema Design (Not Yet in Code):** Exact JSON/GeoPackage/GeoTIFF bundle manifest, confidence-tag fields, and epistemic status metadata.

---

### 4. Digital Twin World & Rover Simulation State
*The physics-grounded virtual testbed used to rehearse the mission (Slides 4, 6, 7, 8).*

Combines four headless physical sub-models:
- **Terrain & Regolith Physics:** Slope geometry, wheel sinkage, slip, and rolling resistance based on published lunar regolith models.
- **Illumination & Shadow Model:** Low-angle sunlight ray-casting driven by solar latitude and lunar libration, identifying sunlit rims, PSRs, and Earth line-of-sight windows.
- **Thermal Behavior:** Surface and rover temperature evolution over time.
- **Rover Mobility & Energy:** Kinematics, hazard collisions, battery state-of-charge (`SoC`), and solar panel charging.

This world is exposed as a **`Gymnasium` RL environment**, where **`Stable-Baselines3` (`PPO`)** policies—warm-started from a **`NetworkX` `A*`** path—rehearse thousands of traverses under **Curriculum Learning** and **Domain Randomization**.

> **Open Schema Design (Not Yet in Code):** Concrete rover specs (mass, battery Wh, max climbable slope, speed, thermal limits), plus the Gymnasium observation/action/reward definitions.

---

### 5. Validation Verdict & Feedback Loop
*Independent go/no-go grading from the Digital Twin (Slide 7).*

- **Strict Rule:** The Digital Twin **validates—it does not generate** mission plans.
- **Workflow:** It ingests a frozen `Mission Intelligence Package` and `Mission Constraints`, stress-tests the plan across randomized lunar conditions, and outputs **`APPROVE`**, **`REVISE`**, or **`REJECT`** along with failure diagnostics (such as battery depletion or slope breach locations). That verdict goes to the human **Mission Planner (Approver)** and loops back as **Validation Feedback** to refine PRISM.

> **Open Schema Design (Not Yet in Code):** Quantitative pass/fail thresholds (e.g., required survival rate across randomized rollouts) separating `APPROVE`, `REVISE`, and `REJECT`.
