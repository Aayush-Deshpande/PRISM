# Stage 1 — Ice Detection: PRISM-Detect

> **Difficulty: HARDEST. Most-judged sub-problem. Physical rock-vs-ice degeneracy. No ground truth.**

---

## The Core Problem

CPR > 1 is a **physical degeneracy**: both CBOE (ice volume scattering) and double-bounce (blocky rock/ejecta) produce it. Both occur on a crater floor. A CPR+DOP threshold cannot separate ice from rock — this is not a calibration issue.

### Why the Obvious Approach Fails

**"Threshold CPR > 1 & DOP < 0.13 → binary ice mask"** is the guaranteed single-LLM-pass answer, and the PS literally suggests it.

**Rejected because:**
- CPR > 1 is a physical degeneracy (CBOE vs. double-bounce).
- DOP < 0.13 is noise-fragile in radiometrically dark PSRs — low DOP can be depolarisation OR low SNR.
- It yields **no depth information**, yet the target is explicitly *subsurface*.
- It reproduces the exact thing the PS calls the unsolved "key challenge."

---

## PRISM-Detect: The Correct Approach

### Step 1 — Candidate Filter (CPR + DOP Screen)

Apply CPR > 1 and DOP < 0.13 as a **first-pass candidate filter only** — not the decision layer.

- **Source:** Sinha et al. (2026), *npj Space Exploration* — strongest verified result: signatures in 4 craters, strongest in a 1.1 km Faustini crater with lobate rim.
- **Purpose:** narrow the pixel space, not classify ice.

### Step 2 — Scattering Mechanism Decomposition (The Core)

**Mode-dependent — inspect the DFSAR product first:**

| Data mode | Algorithm |
|---|---|
| Full-polarimetric (HH, HV, VH, VV) | **Yamaguchi 4-component** or **Cloude-Pottier H/α** decomposition |
| Hybrid/compact-pol | **m-χ (Raney)** decomposition using Stokes vector |
| Single-band only (fallback) | m–δ scatter plot + CPR/DOP + thermal gate |

#### Yamaguchi 4-Component Decomposition (Full-Pol)

Splits backscattered energy into:

| Component | Physical meaning | Ice vs Rock |
|---|---|---|
| **Surface scattering (Ps)** | Bounce off flat surfaces (Bragg) | Dominant on flat regolith |
| **Double-bounce (Pd)** | 90° corner reflections from boulders | HIGH in rock fields |
| **Volume scattering (Pv)** | Randomised scatter inside porous media | HIGH in ice/dust mixtures |
| **Helix scattering (Ph)** | Asymmetric scatter | Minor discriminator |

> **Key discriminator:** High Pv / Low Pd → ice candidate. High Pd / Low Pv → boulder field.

#### m-χ Decomposition (Hybrid-Pol)

Uses the **Stokes Vector (S1, S2, S3, S4)** to extract:

**m — Degree of Polarization**
- Range: `0` to `1`
- m → 0: wave is completely depolarised (volume/chaotic scatter) → **ice signature**
- m → 1: wave is organised (surface or double-bounce) → **rock signature**

**χ (Chi) — Ellipticity angle**
- Range: `-45°` to `+45°`
- χ negative (→ -45°): spin shifted once → **Surface (Bragg) scattering** (flat regolith)
- χ positive (→ +45°): spin shifted twice → **Double-Bounce scattering** (rocks/boulders)
- χ near 0°: intense internal scattering → **Volume scattering** (ice)

**Scattering power formulas:**

| Component | Formula |
|---|---|
| Surface scattering (Ws) | `½ (1 − m·sin(2χ))` |
| Double-Bounce (Wd) | `½ (1 + m·sin(2χ))` |
| **Volume scattering (Wv)** | **`1 − m`** |

> **Key insight:** `Wv = 1 − m`. A radar wave entering porous ice-bearing regolith bounces off ice crystal interfaces hundreds of times → exits completely unorganised → **m plummets toward 0 → Wv approaches 1**.

### Step 3 — L/S Dual-Frequency Differential (Depth Discriminator)

This is the **unique capability** of DFSAR: it has both L-band (~24 cm) and S-band (~12 cm).

| Band | Penetration depth | What it sees |
|---|---|---|
| L-band | Several metres | Subsurface returns |
| S-band | Shallower | Near-surface returns |

**The differential rule:**
- **Volume-like at L, Surface-like at S** → buried scatterer (subsurface ice). ✅
- **Volume-like at both** → could be surface roughness, not depth.
- **Surface-like at both** → flat regolith, no ice signal.

This is the only available depth discriminator — no single-band method can do this.

### Step 4 — Thermal Gate (`< 110 K`)

Ice is not thermally stable above ~110 K. Apply as a **physics-based hard veto**:

- Source: modelled surface temperature from crater geometry + illumination model (Hayne 2021 micro-cold-traps).
- Any high-CPR pixel above 110 K → **physically disqualified**, regardless of radar signature.
- Free to apply, computationally cheap, removes thermally warm false positives.

### Step 5 — Geomorphology Gate (Independent Non-Radar Confirmer)

- Check local DEM/OHRC for **lobate-rim morphology** and **low interior wall slope** (< 10°).
- Lobate rims are associated with ice-bearing crater morphology (Sinha 2026 keyed on exactly this).
- This is an **independent evidence axis from radar** — it cannot be circular reasoning with the radar signal.
- **Apply as an upweighting modifier, not a veto.**

### Step 6 — Fuse into Continuous Ice Confidence Surface

Do NOT produce a binary map. Output:

- **`ice_confidence.tif`** — float 0–1 per pixel, reflecting all evidence layers combined.
- **`depth_class.tif`** — {Shallow/Exposed, Deep/Buried} tag per high-confidence pixel.
- Per-evidence flag rasters for the PPT (show the intermediate layers).

---

## Detection Flow Summary

```
CPR > 1 & DOP < 0.13
        ↓ [candidate filter only]
Polarimetric Decomposition (m-χ or Yamaguchi)
  → Volume scattering Wv vs Double-Bounce Wd ratio
        ↓
L/S Dual-Frequency Differential
  → Volume-like at L, Surface-like at S? → BURIED flag
        ↓
Thermal Gate: T < 110 K?
  → No → DISCARD
        ↓
Geomorphology Gate: lobate rim + low slope?
  → Yes → UP-WEIGHT confidence
        ↓
OUTPUT: ice_confidence.tif (0-1) + depth_class.tif
```

---

## What the Output Means

| Confidence score | Interpretation |
|---|---|
| > 0.8 | High-confidence ice candidate — enter volume estimation + plume exclusion buffers |
| 0.5–0.8 | Moderate — flagged for detailed review, may be mixed regolith |
| < 0.5 | Low — likely rocky terrain or noise; excluded from volume integration |

> **Never output "ice confirmed." Always output "ice-consistent, rock-actively-rejected, with confidence X."**

---

## Build Specifications

### Python Pipeline Steps

```python
# Step 1: Ingest & calibrate DFSAR product
# Use MIDAS (if calibration of raw product needed) or direct rasterio read of PDS4/GeoTIFF
# Confirm: polarization mode (full-pol / hybrid / single-band) and bands (L, S, or both)

# Step 2: Derive Stokes / coherency matrix per pixel
# → CPR, DOP, child params m, δ (or χ)

# Step 3: Scattering decomposition
# m-χ (hybrid-pol): scipy + custom Stokes math
# Yamaguchi / Cloude-Pottier (full-pol): PyPolSAR or custom

# Step 4: L/S dual-frequency differential (if both bands co-registered)
# Flag pixels volume-like at L but surface-like at S → BURIED

# Step 5: Thermal gate — mask T >= 110 K

# Step 6: Geomorphology gate — up-weight lobate-rim / low-slope interiors

# Step 7: Fuse → confidence score per pixel
# Tag each pixel {shallow, deep}
```

### Inputs
- Supplied DFSAR cut (L & S, full/hybrid-pol)
- Optional: OHRC / DEM for geomorphology gate
- Optional: Thermal/illumination layer

### Outputs
- `ice_confidence.tif` (float 0–1)
- `depth_class.tif`
- Per-evidence flag rasters

### Tools
- `numpy`, `scipy`, `rasterio`, `GDAL`
- `MIDAS` (only if calibration of raw product needed)
- `matplotlib` for m–δ scatter/decomposition plots for the deck

---

## Fallback Plans

| Situation | Fallback |
|---|---|
| **Data is single-band or hybrid-pol only** (loses L/S differential) | Run m-χ decomposition + CPR/DOP + thermal/geomorphology gate. Explicitly state the lost depth lever. |
| **Decomposition libraries/calibration fail** | CPR + DOP + an m–δ scatter plot with rock/ice clustering + thermal gate. Still strictly better than a raw CPR>1 threshold. |

---

## Dependencies (What Feeds This Stage, What This Feeds)

| Direction | Dependency |
|---|---|
| **Consumes** | Supplied DFSAR (required); OHRC/DEM (optional); thermal layer (optional) |
| **Feeds → PRISM-Site** | High-confidence components of `ice_confidence.tif` → centres of descent-plume exclusion buffers + proximity target for scoring |
| **Feeds → PRISM-Volume** | `ice_confidence.tif` high-confidence mask → only these pixels enter the volume sum |

---

## Key Citations

| Ref | Citation | What it confirms |
|---|---|---|
| V4 | Sinha, R.K. et al. (2026). *"Subsurface ice in doubly shadowed craters as revealed by Chandrayaan-2 DFSAR."* npj Space Exploration | Real result in Faustini; lobate-rim morphology key |
| V13 | Bhiravarasu, S.S. et al. (2021). *"Chandrayaan-2 DFSAR: Performance Characterization and Initial Results."* arXiv 2104.14259 | Instrument calibration/performance |
| V14 | Raney, R.K. et al. (2012). m-χ / m-δ decomposition for lunar hybrid-pol radar. *JGR Planets* | Anchor for m-χ ice-vs-rock discrimination |
| V5 | Li, S. et al. (2018). *"Direct evidence of surface-exposed water ice in the lunar polar regions."* PNAS 115(36):8907 | Multi-sensor cross-validation (M³ + LOLA + Diviner) |
| V11 | Hayne, P.O. et al. (2021). *"Micro cold traps on the Moon."* Nature Astronomy 5:169 | Thermal cold-trap model |
