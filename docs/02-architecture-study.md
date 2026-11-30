# Architecture Study & Target System Blueprint

> **In Plain English:** This study turns PRISM's concept slides and polar twin notes into a concrete software blueprint. It walks through the six major subsystems, defines the boundary between generating a mission plan and validating it, and lays out the exact Python package structure (`src/prism/`) we plan to build.

*Sources: [`references/idea.txt.txt`](../references/idea.txt.txt) and Slides 4–8 of [`references/[Pub] ISRO BAH 2026 _ Idea Submission Template.pptx`](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx).*

---

## 1. System Overview: Six Connected Subsystems

PRISM separates offline planetary data engineering, scientific hypothesis testing, mission planning, independent RL rehearsal, and 3D visualization into six clean modules:

```mermaid
flowchart TB
    S1["1. Data Acquisition & Inventory\n(Dataset Catalog, Coverage Map, MIDAS/ISIS3/ASP)"]
    S2["2. Polar Geospatial Core\n(80S-90S South Polar Stereographic, Nested LOLA + Uncertainty)"]
    S3["3. Environment & Science Engine\n(Causal Environment Stack + Polarimetry + 4 Rejection Gates)"]
    S4["4. Mission Planning & Packaging\n(Landing Site, A* Baseline, Mission Intelligence Package)"]
    S5["5. Independent Digital Twin Validator\n(Headless Physics + PPO Rehearsal -> APPROVE/REVISE/REJECT)"]
    S6["6. API Serving & 3D Visualization\n(FastAPI, ONNX, Open3D, Blender/USD/Unreal)"]

    S1 --> S2 --> S3 --> S4 --> S5
    S2 --> S5
    S5 -. "Validation Feedback" .-> S4
    S4 --> S6
    S5 --> S6
    S2 --> S6
```

---

## 2. Subsystem-by-Subsystem Breakdown

### Subsystem 1 — Data Acquisition, Calibration & Inventory
- **Mandatory First Step ([`idea.txt.txt`](../references/idea.txt.txt)):** Build a complete dataset catalog and **Coverage & Resolution Map** *before* creating terrain meshes or running simulations. Every entry records source URL, footprint, nominal vs. effective resolution, vertical accuracy, coordinate system, and access constraints.
- **Datasets & Calibration Tools:**
  - *ISRO Chandrayaan-2:* `DFSAR (L+S)` calibrated via `MIDAS`, `OHRC` optical imagery, and `TMC-2` stereo DEMs.
  - *NASA / USGS / JAXA:* `LOLA` (`20 m`, `10 m`, `5 m` + uncertainty/roughness), `NASA SfS` (`5 m`), `LROC NAC` (`~1–4 m`), `Diviner` thermal maps, `SPICE` ephemeris kernels, `Kaguya`, and `GRAIL`.
  - *Pre-processing:* `ISIS3` and `Ames Stereo Pipeline (ASP)` for raw orbital geometry; `GDAL` / `Rasterio` for standardized raster alignment.

### Subsystem 2 — Polar Geospatial Core (`80°S–90°S` + `75°S–80°S` Buffer)
- **Metric Polar Coordinates:** Everything runs internally in **South Polar Stereographic** meters `(x, y)` centered at `90°S` (preserving source coordinate transforms for ingest and export).
- **Two-Tier Multi-Resolution Pyramid:**
  - *Continuous Polar Base:* `75°S–80°S` context buffer + continuous `80°S–90°S` terrain built from `20 m` -> `10 m` (`83°S–90°S`) -> `5 m` (`87°S–90°S`) LOLA grids, always paired with **interpolation and uncertainty masks** (respecting NASA's `~90%` interpolation warning on `5 m` LOLA products).
  - *High-Res Overlays:* `5 m` SfS, `1–4 m` NAC/OHRC/TMC-2, and `DFSAR` swaths layered with explicit coverage masks (preventing jagged swath edges like [`raw_2d.jpeg`](../assets/figures/raw_2d.jpeg) from silently turning into invalid terrain).

### Subsystem 3 — PRISM Environment & Scientific Proof (`ENVIRONMENT` + `SCIENCE`)
1. **Environment Intelligence:** Executes the causal physical pipeline `Terrain -> Illumination (SPICE + libration shadows) -> Thermal -> Hazard -> Traversability`, computing slopes, roughness, Earth line-of-sight masks, and solar exposure contours (as visualized in [`solar_exposure.jpeg`](../assets/figures/solar_exposure.jpeg)).
2. **Polarimetric Physics:**
   - Uses `CPR / DOP` strictly as a **Candidate Screen Only**.
   - Runs four decompositions on calibrated `DFSAR L+S`: **m-χ**, **Yamaguchi**, **Freeman–Durden**, and **Cloude–Pottier** ($H$, $A$, $\bar{\alpha}$).
3. **Four Rock-Rejection Gates:** Eliminates double-bounce rocks (Scattering), shallow roughness mimics (L/S Frequency), zones warmer than **`110 K`** (Thermal), and angular rocky outcrops from `OHRC`/`NAC` (Geomorphology).
4. **Confidence & Volume Estimation:** Combines surviving evidence with **Bayesian / Weights-of-Evidence** fusion and **Monte-Carlo uncertainty** (`NumPy`/`SciPy`) to output a continuous **`Ice Confidence Surface (0–1 + Depth Class)`** and bounded **`Ice-Volume Envelope`**.

### Subsystem 4 — Mission Decision Synthesis & Packaging (`PLANNING` + `PACKAGING`)
- **Planning:** Selects landing candidates balancing safe slopes, boulder risk, sunlit power/comms rims (like the candidate rim sites marked in [`craters_2d.jpeg`](../assets/figures/craters_2d.jpeg)), and reachability to high-confidence ice targets; synthesizes baseline routes via **`NetworkX` `A*`** under mission constraints (`Battery`, `Thermal`, `Comms`, `Slope`, `Hazards`).
- **Packaging:** Bundles five confidence-tagged deliverables into one immutable **Mission Intelligence Package**: `Ice Confidence Surface`, `Hazard Surface`, `Landing Site`, `Traverse Plan + Max Dwell`, and `Ice-Volume Envelope`.

### Subsystem 5 — Independent Digital Twin Validator
- **Design Contract:** **`Validates — Does Not Generate`** (Slide 7).
- **Headless Physics Twin:** Built in fast `NumPy`/`SciPy` (with optional `PyBullet`) modeling regolith slip/sinkage, solar shadow ray-casting, rover thermal balance, battery state-of-charge, Earth comms, and hazard collisions.
- **RL Mission Rehearsal:** Wraps the physics twin in **`Gymnasium`** and runs **`Stable-Baselines3` `PPO`** (warm-started from `A*` with **Curriculum Learning** and **Domain Randomization**) across thousands of randomized traverses to stress-test survivability and **Max Safe Dwell**.
- **Verdict Engine:** Issues **`APPROVE`**, **`REVISE`**, or **`REJECT`** to the human **Mission Planner (Approver)** alongside structured **Validation Feedback** back to PRISM.

### Subsystem 6 — Serving, Portability & 3D Visualization
- **APIs & Portable Models:** `FastAPI` services backed by `PyTorch` / `ONNX` exports and `Docker` containers.
- **Three Exploration Modes ([`idea.txt.txt`](../references/idea.txt.txt)):**
  1. *Scientific:* Analytical raster/vector layers (confidence, uncertainty, interpolation masks, polarimetry).
  2. *Interactive:* Rover traverse playback, coordinate inspection, terrain profiling.
  3. *Cinematic:* Photorealistic low-angle lunar lighting and shadows in **`Blender` / `BlenderGIS` / `Geometry Nodes` / `Open3D` / `USD`** (and optionally `Unreal`), cleanly decoupled from RL training loops.

---

## 3. Target Repository Layout (Proposed Blueprint)

The workspace currently holds docs, slides, and reference visuals (greenfield). As implementation begins, code will organize under:

```text
PRISM/
├── README.md                       # Visual project overview & navigation hub
├── AGENTS.md / CLAUDE.md           # AI agent instructions & scientific invariants
├── .gitignore                      # Excludes Obsidian-1.14.4.exe, raw rasters, checkpoints
├── pyproject.toml                  # Python dependencies & optional heavy extras
├── Dockerfile                      # Reproducible compute + GDAL/CUDA environment
├── .env.example                    # Local data paths, SPICE kernels, optional PDS creds
├── .ai-knowledge-base/             # Persistent AI architecture & domain memory bank
├── assets/
│   ├── figures/                    # Lunar South Pole terrain, DEM & solar visuals
│   └── slides/                     # Extracted PRISM architecture diagrams (Slides 3–8)
├── docs/                           # Mental models, audit, architecture study, playbook
├── references/                     # Founding specs (idea.txt.txt, ISRO BAH 2026 PPTX)
├── configs/                        # CRS specs, rover hardware defaults, RL curriculum configs
├── data/                           # (Git-ignored raw/interim rasters; small inventory tracked)
│   ├── inventory/                  # Dataset catalog & coverage/resolution maps
│   ├── raw/
│   └── processed/
├── src/prism/
│   ├── core/                       # Config, domain schemas, epistemic tags, provenance
│   ├── data_ingest/                # PGDA/PDS/ISRO ingest, MIDAS/ISIS3/ASP wrappers, coverage map
│   ├── geospatial/                 # South Polar Stereographic CRS, nested DEM pyramid, masks
│   ├── environment/                # Slope, roughness, SPICE illumination, thermal & hazard layers
│   ├── science/                    # Polarimetry, 4 rock-rejection gates, Bayesian/MC confidence
│   ├── planning/                   # Landing site scoring, A* baseline, package bundler
│   ├── digital_twin/               # Headless physics (regolith, solar, thermal, battery, comms)
│   ├── rehearsal/                  # Gymnasium env, SB3 PPO, curriculum, Verdict engine
│   ├── visualization/              # Open3D / BlenderGIS / USD scene exporters
│   └── api/                        # FastAPI service + ONNX inference runtime
└── tests/                          # Unit, physics-invariant, CRS, and end-to-end validation tests
```

---

## 4. Open Architectural Decisions to Lock in Phase 0

1. **Exact Lunar Polar Stereographic WKT2:** Confirm spherical radius (`1737.4 km`) and central meridian (`lon_0 = 0`, `lat_0 = -90`) matching NASA LOLA PGDA products.
2. **Raster Storage Standard:** Choose Cloud-Optimized GeoTIFF (`COG`) vs. chunked `Zarr` for multi-band elevation, polarimetry, and uncertainty cubes across `80°S–90°S`.
3. **DFSAR Data Access & Proxy Fixtures:** Document how local calibrated Chandrayaan-2 DFSAR products are loaded and build small synthetic/proxy fixtures tagged *Demonstrated on assumed inputs* for fast offline CI.
4. **Baseline Rover Specs:** Lock nominal rover mass, battery capacity (Wh), solar panel area, max safe slope (deg), thermal survival limits (K), and comms elevation mask in `configs/`.
5. **Subsurface Depth Classes:** Define discrete depth bins inside the `Top ~5 m` DFSAR envelope.
