# Stage 5 — Ice Volume Estimation: PRISM-Volume

> **Difficulty: HARD & ILL-POSED. The honest output is a bounded envelope, not a single number.**

---

## The Core Problem

Estimating ice volume from radar backscatter is a **non-unique inversion problem**. Porosity, ice fraction, surface roughness, and depth all trade off to produce the same backscatter measurement. Any single assumed-ε solution hides this fundamental ambiguity.

### Why the Obvious Approach Fails

**"Assume a two-layer model, a fixed regolith dielectric constant, invert backscatter → ice thickness/fraction → × area × 5 m"**

Rejected because:
1. The inversion is **non-unique** — the same backscatter can come from many different combinations of ice fraction, porosity, and roughness.
2. **Regolith porosity decreases with depth (compaction)** — so the *baseline* dielectric constant rises with depth even with **zero ice**. A constant-ε assumption **misreads compaction as ice and massively overestimates volume.**

> The compaction insight is the **sharpest single physics point in the entire project**. Without it, the estimate is physically wrong — not merely uncertain.

---

## PRISM-Volume: The Correct Approach (4 Stages)

### Stage 1 — Detect Ice-Bearing Pixels (Gate: Use PRISM-Detect Output)

Do NOT estimate volume everywhere. Only operate on **high-confidence ice pixels** from PRISM-Detect:

```python
high_confidence_mask = ice_confidence.tif > 0.8

# Only these pixels enter the volume sum
# A looser detector directly inflates the volume estimate
```

This coupling is critical: detection confidence bounds which pixels enter the volume integration.

### Stage 2 — Estimate Effective Dielectric Constant (ε_eff)

Instead of jumping directly to "ice percentage," first estimate the **effective dielectric constant** of every detected pixel from calibrated DFSAR backscatter.

**Dielectric constant of key materials:**
| Material | Dielectric constant ε |
|---|---|
| Water ice (pure) | ~3.1 |
| Dry lunar soil (typical) | ~2.5–3.5 |
| Dry lunar soil (dense/compacted) | Higher end of range |

**Method:** Invert calibrated DFSAR backscatter using the Fa et al. (2011) forward model (V8 — verified):

```
DFSAR backscatter (σ°)
        ↓
Fa 2011 forward model (physical radar scattering model)
        ↓
Effective dielectric constant ε_eff per pixel
```

There are already papers showing how to estimate the **lunar dielectric constant directly from Chandrayaan-2 / DFSAR SAR data**, not by guessing it.

### Stage 3 — Depth-Graded Baseline Subtraction (THE CRITICAL CORRECTION)

Before attributing any dielectric shift to ice, subtract the **compaction-driven natural rise** in dielectric constant with depth.

**The physics:**
- Lunar regolith compacts with depth → porosity decreases → baseline ε rises.
- If a measured ε_eff > ε_baseline(depth), the excess is attributable to ice.
- If no compaction correction: ANY depth increase in ε is misread as ice. **This is the physical error that kills naive approaches.**

```python
def depth_graded_baseline(depth_m):
    """
    ε_baseline rises with depth due to compaction.
    Parameterised from Apollo/Luna regolith samples.
    """
    # From published lunar regolith compaction models
    porosity = porosity_0 * exp(-depth_m / compaction_length_scale)
    epsilon_baseline = epsilon_grain * (1 - porosity) + epsilon_air * porosity
    return epsilon_baseline

# The ice-attributable signal
delta_epsilon = epsilon_eff - depth_graded_baseline(depth_m=5)  # Top 5 m

# Only positive delta_epsilon → ice candidate
```

### Stage 4 — Rock-Volume Subtraction via L/S Differential

Blocky regolith also produces volume scattering (double-bounce mimics volume scatter in some conditions). Remove this contribution before attributing the residual to ice.

```python
# Volume-scatter signal at L-band
Pv_L = volume_scatter_power(L_band_decomposition)

# Volume-scatter signal at S-band
Pv_S = volume_scatter_power(S_band_decomposition)

# If volume-like at both L and S → likely rock (not depth-dependent)
# If volume-like at L, surface-like at S → likely ice (depth-dependent)
rock_volume_contribution = estimate_rock_scatter(Pv_L, Pv_S)

# Ice-attributed volume scatter
Pv_ice = Pv_L - rock_volume_contribution
```

### Stage 5 — Mixing Model Bracketing (Geometry Error Bar)

Now apply **two mixing models** to bracket the geometry uncertainty:

#### Maxwell-Garnett (Spherical Inclusions)
```
ε_eff = ε_host + 3f·ε_host·(ε_ice - ε_host) / (ε_ice + 2ε_host - f(ε_ice - ε_host))
```
Assumes spherical ice grains embedded in regolith host matrix.

#### Bruggeman / Polder–van Santen (Interstitial)
```
f·(ε_ice - ε_eff)/(ε_ice + 2ε_eff) + (1-f)·(ε_host - ε_eff)/(ε_host + 2ε_eff) = 0
```
Assumes ice fills pore spaces between regolith grains.

**The correct chain:**
```
Radar → Dielectric Constant (ε_eff) → Mixing Model → Ice Volume Fraction
```
NOT:
```
Radar → Maxwell-Garnett directly  ✗
```

The two models give different ice fractions for the same ε_eff — this spread is the **geometry error bar**.

### Stage 6 — Monte Carlo Uncertainty Envelope

```python
import numpy as np

n_samples = 10_000
ice_volumes = []

for _ in range(n_samples):
    # Sample from prior distributions
    porosity = np.random.uniform(0.30, 0.55)      # Lunar regolith range
    ice_density = np.random.uniform(0.85, 0.93)   # g/cm³
    epsilon_soil = np.random.uniform(2.5, 3.5)    # Dry regolith range
    depth = 5.0  # Top 5 m (problem statement)

    # Compute ice fraction via both mixing models
    f_mg = maxwell_garnett_invert(epsilon_eff, epsilon_soil, 3.1)
    f_br = bruggeman_invert(epsilon_eff, epsilon_soil, 3.1)

    # Sample uniformly between the two model predictions (geometry uncertainty)
    f_ice = np.random.uniform(min(f_mg, f_br), max(f_mg, f_br))

    # Volume integration over high-confidence mask
    pixel_area = pixel_resolution ** 2  # m²
    pixel_volume = pixel_area * depth   # m³
    ice_volume = pixel_volume * f_ice
    ice_volumes.append(sum_over_high_conf_pixels(ice_volume, mask))

# Report as P5/P50/P95 envelope
P5  = np.percentile(ice_volumes, 5)
P50 = np.percentile(ice_volumes, 50)
P95 = np.percentile(ice_volumes, 95)
```

### Stage 7 — Integrate and Report

**Final formula per detected ice pixel:**
```
Pixel Volume = Pixel Area × 5 m
Ice Volume   = Pixel Volume × Ice Fraction
Total Ice    = Σ (Ice Volume of every high-confidence pixel)
```

**Output: P5/P50/P95 volume envelope (m³)**

> **Never report a single "X m³" number.** A single number is indefensible for a non-unique inversion. An honest bounded envelope is scientifically correct AND impresses judges.

---

## What Depth to Use

The problem statement says: **"within the top ~5 meters"**

```
Depth = 5 m
```

There is insufficient evidence that DFSAR alone can resolve separate depth layers of 1–3 m vs 3–5 m independently. Assume 5 m uniformly, state this assumption explicitly in the output.

**L-band penetration depth check:** L-band (~24 cm) can penetrate several metres into cold, dry regolith. The 5 m cap is within the expected penetration range for ice-bearing regolith.

---

## Additional Finding: PM4W Method (2025)

A 2025 paper proposes a **multi-metric polarimetric method (PM4W)** that combines:
- Radar scattering metrics
- Terrain roughness
- Illumination models
- Temperature data

Instead of relying only on CPR — validating the exact multi-gate approach taken in PRISM-Detect and PRISM-Volume.

> Citation: Taylor & Francis Online — *"Shallow subsurface water-ice distribution in the lunar south..."* https://www.tandfonline.com/doi/full/10.1080/10095020.2025.2526678

---

## Build Specifications

### Processing Steps

1. **Estimate ε_eff** from calibrated backscatter over PRISM-Detect's high-confidence ice mask.
2. **Depth-graded baseline subtraction:** apply ε(depth) compaction profile so densification with depth is not mistaken for ice.
3. **Rock-volume subtraction** using L/S differential to remove blocky-regolith volume scatter.
4. **Mixing-model bracketing:** invert ice volume fraction with Maxwell-Garnett and Bruggeman/Polder-van-Santen.
5. **Monte Carlo** over porosity/density priors → distribution of volume fraction.
6. **Integrate** fraction × pixel-area × depth (capped at 5 m) over the high-confidence mask → P5/P50/P95 envelope.

### Inputs
- `ice_confidence.tif` (high-confidence mask from PRISM-Detect)
- Calibrated DFSAR backscatter
- Fa 2011 (V8) forward model relations
- Published lunar regolith compaction/porosity profiles

### Outputs
- `ice_volume_envelope.json` — {P5, P50, P95 in m³}
- An **assumptions sheet** listing every prior (porosity range, depth, mixing model choice)

### Tools
- `numpy`, `scipy`
- Simple Monte Carlo loop (or `emcee` for MCMC)
- `matplotlib` for the envelope/sensitivity plot

---

## Fallback Plans

| Situation | Fallback |
|---|---|
| Full inversion slips | Area × depth × literature ice-fraction **range** (e.g., 10–30%), reported as a range with the depth-graded-compaction caveat stated. **Never a single point number.** |

---

## Dependencies

| Direction | Dependency |
|---|---|
| **Consumes** | `ice_confidence.tif` high-confidence mask (from PRISM-Detect); DFSAR backscatter |
| **Independent of** | PRISM-Site / PRISM-Traverse (volume is a science product, not a routing input) |
| **Shares** | Detection confidence that gates which pixels count |

---

## Key Citations

| Ref | Citation | What it confirms |
|---|---|---|
| V8 | Fa, W., Wieczorek, M. & Heggy, E. (2011). *"Modeling polarimetric radar scattering from the lunar surface."* JGR Planets 10.1029/2010JE003649 | Physical forward model for dielectric inversion |
| V4 | Sinha et al. (2026). *"Subsurface ice in doubly shadowed craters."* npj Space Exploration | CPR/DOP criteria; observed signatures in Faustini |
| — | ResearchGate 353969122 — *"Dielectric Constant Estimation of Lunar Surface Using Mini-RF and Chandrayaan-2 SAR Data"* | Direct ε estimation from SAR (not guessing it) |
