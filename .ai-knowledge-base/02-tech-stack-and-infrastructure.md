# Tech Stack, Datasets & Infrastructure

> **In Plain English:** Today, the PRISM folder holds ideation documents, the ISRO hackathon slide deck, and reference lunar maps—no Python code, packages, or Docker setup have been built yet. This guide lists what files currently exist, which planetary datasets the project will use, and the six-part technology stack planned to build it.

---

## 1. What Is in the Repository Today

| Location | Size | What It Is |
| --- | --- | --- |
| [`references/idea.txt.txt`](../references/idea.txt.txt) | ~13 KB | Detailed technical note defining the continuous **80°S–90°S Lunar South Pole Digital Twin**, dataset hierarchy, South Polar Stereographic coordinates, and 5-phase build roadmap. |
| [`references/[Pub] ISRO BAH 2026 _ Idea Submission Template.pptx`](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) | ~17 MB | Team Midnight Ciphers' **ISRO BAH 2026** presentation (10 slides; last updated July 1, 2026 by Aayush Deshpande) defining PRISM's dual-track workflow, validation twin, and tech stack. |
| [`assets/figures/`](../assets/figures/boundary.jpeg) | 6 JPEGs (~1.4 MB total) | Lunar South Pole reference maps and visuals: `boundary.jpeg`, `crater_metrics.jpeg`, `craters.jpeg`, `craters_2d.jpeg`, `raw_2d.jpeg`, and `solar_exposure.jpeg`. |
| [`assets/slides/`](../assets/slides/slide-07-platform-architecture.png) | 6 PNGs (~8.3 MB total) | High-resolution architecture and workflow diagrams extracted from Slides 3–8 of the PowerPoint deck (`slide-03-problem-paradigm.png` through `slide-08-tech-stack.png`). |
| [`docs/`](../docs/00-repo-audit-and-synthesis.md) & `.ai-knowledge-base/` | 8 Markdown files | Human-friendly documentation, mental models, architecture study, and AI onboarding guides. |
| `Obsidian-1.14.4.exe` *(root, git-ignored)* | ~341 MB | Local Obsidian desktop installer placed in the workspace. It is **not** part of the PRISM software and is excluded from Git via [`.gitignore`](../.gitignore). |

### Version Control Setup
PRISM uses its own dedicated `.git` repository inside `d:\Code\PRISM` (separate from any parent folder repository). The [`.gitignore`](../.gitignore) file keeps `Obsidian-1.14.4.exe`, large raw orbital rasters, 3D scene files, model checkpoints, and Python caches out of GitHub.

---

## 2. Planetary Datasets & Instruments

PRISM combines Indian (ISRO Chandrayaan-2) and international (NASA / USGS / JAXA) lunar datasets:

| Dataset / Instrument | Agency | Resolution & Role | How PRISM Uses It |
| --- | --- | --- | --- |
| **Chandrayaan-2 DFSAR** | ISRO | Dual-frequency (`L` & `S` band) full-polarimetric radar | Core subsurface ice signal: polarimetric decompositions + `CPR`/`DOP` candidate screening |
| **MIDAS** | ISRO / Calibration | Radar calibration model | Calibrates DFSAR polarimetric measurements prior to analysis |
| **Chandrayaan-2 OHRC** | ISRO | Very high-resolution panchromatic optical camera *(labeled "Hyperspectral" on Slide 7)* | Spot boulders, blocky rock ejecta, and fine crater morphology; local stereo geometry |
| **Chandrayaan-2 TMC-2** | ISRO | Terrain Mapping Camera-2 stereo | Local stereo elevation models (DEMs) |
| **LOLA South Polar DEM** | NASA GSFC / PDS | Nested elevation grids: `20 m/px` (80°S–90°S), `10 m/px` (83°S–90°S), `5 m/px` (87°S–90°S), plus uncertainty/roughness layers | Continuous polar elevation backbone and interpolation quality tracking |
| **NASA Shape-from-Shading (SfS)** | NASA GSFC | `5 m/px` enhanced DEMs across 13 Artemis III candidate areas (> 4,500 km²) | Extra fine terrain relief in prioritized landing regions |
| **LROC NAC Terrain & Imagery** | NASA / USGS | `~1–4 m/px` local stereo/SfS DEMs and optical surface imagery | Fine-scale crater geometry, boulders, and surface appearance |
| **Diviner Thermal Models** | NASA LRO | Surface brightness temperature maps | Enforces the `> 110 K` thermal rejection gate and calibrates thermal physics |
| **Kaguya & GRAIL** | JAXA / NASA | Supplemental topography and gravity context | Broad regional context in the South Pole digital twin pipeline |
| **SPICE Kernels & Solar Model** | NAIF / NASA | Ephemeris, lunar libration, and Sun/Earth vectors | Ray-traced shadows, solar power availability, and Earth line-of-sight communications |

---

## 3. Planned Six-Pillar Technology Stack

Taken from Slide 8 of the submission deck and [`idea.txt.txt`](../references/idea.txt.txt):

1. **Planetary Observation & Pre-Processing**
   - *Instruments & Calibration:* Chandrayaan-2 DFSAR (L+S), OHRC, TMC-2, MIDAS, LOLA, Diviner, Kaguya, GRAIL, SPICE.
   - *Data Tools:* USGS `ISIS3` and NASA `Ames Stereo Pipeline (ASP)` for raw orbital geometry and stereo DEM generation.
2. **Polarimetric Radar Science & Uncertainty**
   - *Decompositions:* `m-χ`, `Yamaguchi`, `Freeman–Durden`, and `Cloude–Pottier`.
   - *Statistical Modeling:* Bayesian / Weights-of-Evidence fusion and Monte-Carlo uncertainty propagation using `NumPy` and `SciPy`.
3. **Geospatial Processing & 3D Environment**
   - *Geospatial Core:* `GDAL` and `Rasterio` operating in South Polar Stereographic coordinates.
   - *3D & Cinematic Reconstruction:* `Blender`, `Blender Geometry Nodes`, `BlenderGIS`, `Open3D`, and optionally `Unreal Engine`.
4. **Digital Twin & Physics Simulation**
   - *Headless Physics:* Lightweight `NumPy` / `SciPy` models (with optional `PyBullet`) for regolith traction/slip, thermal behavior, shadows, rover kinematics, and collisions.
   - *Scene Interchange:* `USD` (Universal Scene Description) to pass terrain and trajectories cleanly to 3D renderers.
5. **Mission Rehearsal & Reinforcement Learning**
   - *Planning & RL:* `NetworkX` (`A*` baseline) warm-starting `Gymnasium` + `Stable-Baselines3` (`PPO`), trained with **Curriculum Learning** and **Domain Randomization**.
6. **Engineering, Serving & AI Workflow**
   - *Core Runtime:* `Python`, `PyTorch`, `CUDA` GPU acceleration, `FastAPI`, `ONNX` (portable model inference), `Docker`, and `Git / GitHub`.
   - *Development Workflow:* Repository-aware engineering assisted by `Claude Code + MCP`, automated docs, and unit/integration testing.

---

## 4. Infrastructure Still Missing (To Build in Phase 0)

Before writing modeling or RL code, the project still needs:
- **Python Environment & Dependencies:** A `pyproject.toml` (or Conda `environment.yml`) cleanly separating core Python libraries from heavy optional tools like `GDAL`, `ISIS3`, `PyBullet`, and `Blender`.
- **Containerization & Config:** A `Dockerfile` and `.env.example` specifying local paths for large planetary rasters and SPICE kernels.
- **Automated Testing:** A `pytest` suite, linter/type-checker (`ruff`, `mypy`), and CI workflow so physical invariants are tested on every change.
