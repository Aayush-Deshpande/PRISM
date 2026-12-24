# PRISM-Faustini — Verified Paper Novelty Candidates

> **Strict filter:** This file is **not** a to-do list or engineering changelog.
> An item is only added here **after live web/literature verification** confirms it is not already standard prior art, with explicit citations to what *is* already established and a clear hypothesis/gap that must be experimentally validated before claiming in a journal paper.

---

## Candidate 1 — Dual-Look Chandrayaan-2 DFSAR (`speast` / `spwest`) Disagreement as an Epistemic Uncertainty Cost Prior for Autonomous Rover Planning
- **Literature check (checked 2026-12-25):**
  - **Already established (do NOT claim as novel):** Using Chandrayaan-2 DFSAR L/S-band `CPR`/`DOP` to map surface roughness and water-ice candidates (`ISRO / SAC`; polarimetric mapping of Faustini and doubly shadowed sub-crater `F2`). General Bayesian / Dempster-Shafer fusion of conflicting radar observations in traversability mapping.
  - **Gap found:** We found **no published lunar rover path-planning or RL paper** that quantifies **pixel-wise East-look vs. West-look DFSAR disagreement (`|E − W|`)** on the same real terrain — fused with LOLA `toterr`/`slperr` — as an **epistemic risk / active value-of-information cost field** (rather than averaging looks or asserting polarimetric ice detections).
- **Measured real-data signal in this repo (`04_compare_dfsar_east_west.py`):**
  - Single-look East (`speast`) leaves a **~30% radar blind spot** over `LM7` (`69.2%` valid).
  - East + West union boosts coverage to **`99.89%`** on `LM7`, **`94.97%–95.17%`** on Faustini `55 km`, and **`100.00%`** on `F2`.
  - Overlapping disagreement is non-trivial: `LM7` `CPR |E − W|` median **`0.0964`**, p95 **`0.3325`**; Faustini `55 km` median **`0.1050`**, p95 **`0.3573`**.
- **Required validation before claiming in paper:** Show via controlled ablation on `LM7` → `F2` that planning with `|E − W|` disagreement improves mission safety / failure avoidance or reduces epistemic uncertainty compared to (a) DEM-only slope cost and (b) single-look / averaged `CPR`.
- **Mandatory caveat:** `20250630` mosaics are L-band only at `25 m/px`; resampling onto `5 m/px` `LM7` aligns coordinates without creating `5 m` radar resolution.

---

## Candidate 2 — Uncertainty-Aware Autonomous Mission Planning Benchmark Across Real `LM7` (Faustini Rim A) → `F2` (Doubly Shadowed Sub-Crater)
- **Literature check (checked 2026-12-25):**
  - **Already established (do NOT claim as novel):** Static multi-criteria decision-making (MCDM) landing-site ranking of `LM7` (Faustini Rim A); geological/radar characterization of `F2` (doubly shadowed crater inside Faustini using DFSAR + ShadowCam); general PPO/DRL rover path planning on LRO DEMs with slope/power penalties.
  - **Gap found:** We found **no published open benchmark** coupling **both** `LM7` and `F2` inside a single `1:1` real-data loop combining LOLA `toterr`/`slperr` (`0.07–8.28 m`), seasonal Diviner `TBOL` + `prp` thermal constraints, dual-look DFSAR disagreement, and time-varying `DE421` illumination epochs — specifically evaluating Risk-Aware A* vs. uncertainty-aware RL under realistic power/thermal survival constraints.
- **Required validation before claiming in paper:** Complete reproducible benchmark runs across multiple `DE421` epochs with full baseline ablations (A*, Risk-Aware A*, PPO without uncertainty, PRISM-RL with uncertainty) and open evaluation scripts.

---

## Explicitly Rejected as Non-Novel (Verified Standard Prior Art)
Kept here solely so they are **never accidentally overclaimed** in a draft:
- Spherical-chord lunar polar horizon mapping (`Mazarico et al.`, `Gläser et al.`, `Barker et al.`).
- Seam-free multi-LOD glTF tiling & `DE421` SPICE/Skyfield solar ephemeris coupling.
- Rover-local `float32` floating-origin mitigation for grazing polar raytracing shadows (standard engine practice in UE5/Isaac Sim/Blender).
- Procedural Worley/fBm micro-craters and GPU-instanced RSFD boulder fields (established in ESA `PANGU`, `OmniLRS`, `LunarNav`, and VIPER simulation pipelines).
- Shader debugging notes (`C∞` crater ramps, `Pointiness` / `OIDN` blocking, `moon_rock_01` native scale normalization).
