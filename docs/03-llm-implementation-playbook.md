# Implementation Playbook (How to Approach Building PRISM)

> **In Plain English:** PRISM currently has detailed specs and reference imagery, but zero lines of code. This playbook gives both engineers and AI coding agents a clear, step-by-step build order—starting with repo setup and a mandatory data coverage map before touching any 3D meshing or RL training—along with the key pitfalls to avoid.

---

## Starting Point Check

- **Code written so far:** None (`0` Python source files, tests, or dependency manifests yet).
- **Available specs & visuals:** [`references/idea.txt.txt`](../references/idea.txt.txt), [`references/[Pub] ISRO BAH 2026 _ Idea Submission Template.pptx`](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) (diagrams extracted to `assets/slides/`), and six South Pole maps in `assets/figures/`.
- **Version control:** `d:\Code\PRISM` has an isolated `.git` repository with [`.gitignore`](../.gitignore) protecting against committing `Obsidian-1.14.4.exe` (~341 MB) and large planetary rasters.

---

## Step-by-Step Build Plan

### Phase 0 — Package Setup, Core Schemas & Data Inventory _(Start Here)_

1. **Scaffold Python Project:** Create `pyproject.toml` (`src/prism/` layout), `.env.example`, and `pytest` / `ruff` / `mypy` config. Keep heavy optional packages (`bpy`, `isis3`, `asp`, `pybullet`, `torch` CUDA) in optional extras so core logic and unit tests install cleanly anywhere.
2. **Define Core Domain Models (`src/prism/core/`):** Build typed Pydantic/dataclass contracts for:
   - `DatasetInventoryItem` & `CoverageMap`
   - `PolarTileSpec` (South Polar Stereographic CRS + provenance + epistemic tier)
   - `HypothesisGateResult` (outcomes & rejection reasons for all 4 gates)
   - `MissionConstraints` (rover hardware & operational bounds, explicitly flagged as assumed defaults where appropriate)
   - `MissionIntelligencePackage` (all 5 confidence-tagged outputs)
   - `ValidationVerdict` (`APPROVE | REVISE | REJECT` + diagnostics)
3. **Build the Dataset Inventory & Coverage Map ([`idea.txt.txt`](../references/idea.txt.txt) Mandate):** Catalog `LOLA` (`20 m`/`10 m`/`5 m`), `NASA SfS` (`5 m`), `LROC NAC` (`1–4 m`), `Diviner`, `SPICE`, and Chandrayaan-2 `DFSAR` / `OHRC` / `TMC-2` footprints and resolutions **before** generating any terrain meshes or simulation worlds.

> **Phase 0 Done When:** `pytest` passes serialization, epistemic-tagging, and sample coverage-map tests.

---

### Phase 1 — Polar Geospatial Substrate (`80°S–90°S` + `75°S–80°S` Buffer)

1. **Coordinate Engine:** Implement South Polar Stereographic transforms (`GDAL` / `Rasterio`), verified with round-trip `(lat, lon) <-> (x, y)` tests right at the `-90°` pole.
2. **Nested Elevation & Interpolation Masks:** Align `20 m`, `10 m`, and `5 m` LOLA layers with explicit uncertainty and interpolation masks (tracking the `~90%` interpolated caveat), plus supplemental `5 m` SfS and `1–4 m` NAC/OHRC overlays with swath coverage masks.
3. **Causal Environment Pipeline (`src/prism/environment/`):** Compute `Terrain -> Illumination (SPICE + libration shadows) -> Thermal -> Hazard -> Traversability` with upstream lineage tracked per layer.

> **Phase 1 Done When:** Sample South Polar tiles produce physically consistent slope, shadow, thermal, and uncertainty layers with full provenance.

---

### Phase 2 — Polarimetric Ice Proof & Rock Rejection (`SCIENCE`)

1. **Calibrated DFSAR L+S Processing (`src/prism/science/`):**
   - Implement `CPR / DOP` strictly as a **candidate screening filter** (never emitting ice probability on its own).
   - Implement polarimetric decompositions: **m-χ**, **Yamaguchi**, **Freeman–Durden**, and **Cloude–Pottier**.
2. **Four Independent Rock-Rejection Gates:**
   - `ScatteringGate` (eliminates double-bounce rocks)
   - `FrequencyLSGate` (eliminates shallow surface roughness mimics)
   - `ThermalGate` (eliminates `> 110 K` zones)
   - `GeomorphologyGate` (eliminates blocky/angular terrain from `OHRC` / `NAC`)
3. **Confidence & Volume Estimation:** Combine surviving evidence via Bayesian / Weights-of-Evidence fusion and Monte-Carlo sampling (`NumPy` / `SciPy`) to output **`Ice Confidence Surface (0–1 + Depth Class)`** and **`Ice-Volume Envelope`**.

> **Phase 2 Done When:** Physics-invariant tests prove synthetic corner-reflector rock targets and warm (`> 110 K`) pixels are rejected while confidence surfaces preserve bounded uncertainty.

---

### Phase 3 — Mission Planning & Independent Digital Twin Validation

1. **Planning & Packaging (`src/prism/planning/`):** Implement landing-site scoring, a **`NetworkX` `A*` baseline** route synthesizer under `MissionConstraints`, and the **`MissionIntelligencePackage`** bundler.
2. **Headless Digital Twin (`src/prism/digital_twin/`):** Build fast `NumPy` / `SciPy` (optional `PyBullet`) models for regolith slip/sinkage, solar charging, thermal balance, Earth line-of-sight comms, and hazards.
3. **RL Rehearsal & Verdict Engine (`src/prism/rehearsal/`):** Wrap the twin in **`Gymnasium`**, train/validate **`Stable-Baselines3` `PPO`** warm-started from `A*` using **Curriculum Learning** and **Domain Randomization**, and emit **`APPROVE` | `REVISE` | `REJECT`** + **Max Safe Dwell** without sharing mutable shortcuts with `planning/`.

> **Phase 3 Done When:** An intentionally risky plan (e.g., excessive slope or depleted battery inside a PSR) receives `REJECT` or `REVISE` with clear diagnostics, while a feasible route earns `APPROVE`.

---

### Phase 4 — API Serving, Model Export & 3D Twin Visualization

1. **FastAPI + ONNX (`src/prism/api/`):** Expose endpoints for querying polar tiles, running confidence inference, inspecting Mission Intelligence Packages, and launching twin validations.
2. **3D Visualization (`src/prism/visualization/`):** Export terrains, hazards, confidence surfaces, and validated paths via `Open3D`, `Blender` / `BlenderGIS` / `Geometry Nodes`, and `USD` for **Scientific**, **Interactive**, and **Cinematic** exploration—completely decoupled from RL training speed.
3. **Docker Packaging:** Provide a reproducible `Dockerfile` for headless science and simulation workloads.

---

## Common Traps to Avoid (Checklist for Humans & LLMs)

| Never Do This                                    | Do This Instead                                                                              |
| ------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| Treat `CPR / DOP` spikes as proven ice           | Restrict `CPR / DOP` to candidate screening; require all 4 rejection gates                   |
| Output binary `ice / not-ice` maps               | Emit `0–1` confidence + depth class + uncertainty bounds + provenance                        |
| Trust `5 m` LOLA slopes blindly                  | Check LOLA uncertainty & point-density masks (`~90%` interpolated caveat)                    |
| Copy Slide 5's illustrative `80–90 m` label      | Follow Slide 4's `Top ~5 m` DFSAR L/S sounding envelope                                      |
| Describe `OHRC` as hyperspectral                 | Use `OHRC` for high-res panchromatic optical/stereo; add `IIRS` separately if needed         |
| Run RL inside Blender or Unreal                  | Run thousands of RL rollouts in headless `NumPy`/`SciPy`; export `USD` for visuals           |
| Let the Digital Twin plan its own routes         | Enforce `Validates — Does Not Generate`; keep `planning/` and `rehearsal/` isolated          |
| Build for one crater and ignore the pole         | Anchor on continuous `80°S–90°S` South Polar Stereographic coordinates                       |
| Mix real data and simulated assumptions silently | Tag every output: _Built on supplied data_, _Demonstrated on assumed inputs_, or _Simulated_ |
