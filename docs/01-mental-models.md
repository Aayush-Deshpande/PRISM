# Core Mental Models for PRISM

> **In Plain English:** Before writing a single function, any human engineer or AI assistant working on PRISM needs to adopt eight core habits of thought. Together, they prevent the most common traps in lunar remote sensing and robotics simulation: overclaiming radar results, letting an AI planner grade its own homework, or breaking coordinate math at the South Pole.

*Derived from [`references/idea.txt.txt`](../references/idea.txt.txt) and the [ISRO BAH 2026 Submission Deck](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx).*

---

## 1. Think in Confidence Surfaces, Never Binary Answers
- **The Old Trap:** Labeling pixels simply `Ice = True` or `Ice = False` whenever a radar metric spikes.
- **The PRISM Way:** Without an actual drill sample on the Moon, orbital sensors cannot deliver 100% certainty. Every ice estimate is a **continuous confidence score (`0` to `1`) paired with a depth class, uncertainty bounds, and full data provenance**.
- **Rule of Thumb:** Carry `(value, uncertainty, provenance)` through every scientific layer. Never flatten a science map into a `yes/no` mask unless an explicit physical rule disproves ice (see Mental Model 2).

---

## 2. Falsify First — Active Rock-Rejection Gates
- **Why It Matters:** Inside Permanently Shadowed Regions (PSRs), buried boulders and rough crater ejecta bounce radar waves back in ways that mimic subsurface water ice. Passing a positive radar screen (`CPR / DOP`) is easy—ruling out rocks is the real science.
- **The PRISM Way:** `CPR / DOP` is **only a candidate screen** to nominate interesting spots. Every nominated spot must survive four independent attempts to *disprove* it using physics:
  1. **Scattering Gate:** Does polarimetric decomposition (`m-χ`, `Yamaguchi`, `Freeman–Durden`, `Cloude–Pottier`) show rock-like double-bounce scattering instead of volume scattering? -> **Reject.**
  2. **Frequency (L/S) Gate:** Does comparing L-band vs. S-band penetration show shallow surface roughness rather than buried ice? -> **Reject.**
  3. **Thermal Gate:** Does the area ever exceed **`110 K`** (too warm for water ice to survive sublimation)? -> **Reject.**
  4. **Geomorphology Gate:** Do crisp `OHRC` or `LROC NAC` optical images show blocky, angular rocky terrain? -> **Reject.**
- **Rule of Thumb:** Build each gate as an independent, auditable filter and record *which* gate eliminated each rejected candidate.

---

## 3. Keep the Planner and Validator Strictly Separate
- **Why It Matters:** If a route planner checks safety using the exact same simplified assumptions it used to plan the route, it will rubber-stamp dangerous missions.
- **The PRISM Way:** **PRISM generates; the Digital Twin validates—and never generates.**
  - **PRISM** (`Environment -> Science -> Planning -> Packaging`) produces one sealed **Mission Intelligence Package**.
  - The **Digital Twin Independent Validation Authority** rehearses that package from scratch inside coupled physics and RL simulations, emitting **`APPROVE`**, **`REVISE`**, or **`REJECT`** plus feedback on *why* a plan failed.
- **Rule of Thumb:** Never share mutable solver state or shortcut approximations between `planning/` and `rehearsal/`/`digital_twin/`.

---

## 4. Respect the Causal Environment Chain
- **Why It Matters:** Sunlight, surface temperature, slopes, hazards, and rover energy are physically coupled—not independent layers you can swap carelessly.
- **The PRISM Way:** Compute environmental properties in strict causal order:

```text
Terrain (DEM)  ──►  Illumination (Solar + Libration)  ──►  Thermal State  ──►  Hazards  ──►  Traversability
```

- **Rule of Thumb:** Treat the environment pipeline as a reproducible DAG: updating a DEM automatically invalidates downstream shadows, temperatures, hazards, and traverse costs.

---

## 5. Build One Continuous Polar Cap (`80°S–90°S`), Not Isolated Crater Islands
- **Why It Matters:** Reconstructing only Shackleton Crater or a handful of landing sites destroys regional continuity and hides data gaps. At the same time, ultra-high-resolution imagery (`1–5 m/px`) only exists in scattered patches.
- **The PRISM Way:**
  - Anchor the world on a continuous **`80°S–90°S` South Polar Stereographic foundation** (plus a `75°S–80°S` outer buffer) built from nested `LOLA` DEMs (`20 m`, `10 m`, `5 m`).
  - Explicitly track **nominal grid spacing vs. real measured density** (NASA notes `~90%` of pixels in some `5 m` polar LOLA products are interpolated, and `< 1 m` sub-decimeter data across `84°S–90°S` remains an open gap).
  - Overlay `5 m` NASA SfS, `1–4 m` LROC NAC, and Chandrayaan-2 `DFSAR` / `OHRC` / `TMC-2` swaths wherever they exist, using explicit coverage masks so unmapped pixels are never mistaken for flat ground.

---

## 6. Do All Geometry in South Polar Stereographic Coordinates
- **Why It Matters:** Standard latitude/longitude grids pinch together violently near `-90°`, corrupting distances, slopes, aspect angles, and shadow rays right where the mission happens.
- **The PRISM Way:** Reproject all internal rasters, physics grids, illumination ray-casters, and RL rover coordinates into **South Polar Stereographic** metric `(x, y)` coordinates centered at `90°S`, preserving source CRS metadata strictly for data ingest and export.

---

## 7. Pair Deterministic `A*` With Curriculum `PPO`
- **Why It Matters:** Pure reinforcement learning starting from zero fails in vast lunar craters with sparse science goals and hard battery/thermal cutoffs. Conversely, static `A*` on a 2D map misses wheel slip, moving shadows, and terrain uncertainty.
- **The PRISM Way:**
  1. Generate a deterministic **`NetworkX` `A*` baseline** on nominal traversability costs to find viable corridors.
  2. Warm-start **`Stable-Baselines3` `PPO`** inside `Gymnasium`, training across a **Procedural Curriculum** (gradually increasing slope, shadow, and hazard difficulty) and **Domain Randomization** (varying regolith traction, unmodeled rocks, and lighting drift) to discover a **Validated Traverse + Max Safe Dwell**.

---

## 8. Be Honest About What Is Real Data vs. Simulation—And Keep Physics Headless
- **Three Epistemic Tiers (Never Mix Them Silently):**
  1. **Built on supplied data:** Real calibrated orbital radar, imagery, topography, and thermal measurements.
  2. **Demonstrated on assumed inputs:** Reasonable default parameters (like placeholder rover specs) when real hardware/local layers are unavailable.
  3. **Production vision (Simulated):** Physics Digital Twin and RL validation calibrated to published models—never presented as ground-truth field proof.
- **Headless Physics vs. 3D Rendering:** RL validation runs thousands of episodes; keep simulation fast and headless in `NumPy` / `SciPy` (or optional `PyBullet`), exporting completed terrains and paths via `USD` / GeoTIFF to `Blender` or `Unreal` strictly for interactive and cinematic visualization.
