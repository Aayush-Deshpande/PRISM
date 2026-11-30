# PRISM — Lunar South Polar Subsurface Ice & Mission Intelligence Platform

> **ISRO Bharatiya Antariksh Hackathon (BAH) 2026 — Team Midnight Ciphers**  
> **Problem Statement:** *Detection and Characterization of Subsurface Ice in Lunar South Polar Regions Using Chandrayaan-2 Radar and Imagery Data for Landing Site and Rover Traverse Planning.*  
> **Project Stage:** Architecture & Specification Foundation *(Pre-implementation — see the [Implementation Playbook](docs/03-llm-implementation-playbook.md) for the build roadmap).*

---

## Why PRISM Exists

> *"Detecting a possible ice signal is the easy part — proving it is real, and reaching it with a rover that survives, is what existing approaches leave unsolved."*

![PRISM Problem Framing and Paradigm Shift](assets/slides/slide-03-problem-paradigm.png)

Existing lunar ice-mapping efforts leave three major gaps for mission planners:
1. **Ambiguous Radar Signals:** Inside Permanently Shadowed Regions (PSRs), buried boulders and rough rock ejecta mimic water-ice radar returns. A single signature cannot tell them apart.
2. **Binary Guesswork:** Traditional `ice / no-ice` maps hide uncertainty instead of quantifying how confident we actually are.
3. **Disconnected from Rover Survival:** Finding an ice candidate says nothing about whether a lander can touch down safely or whether a rover can handle slopes, shadows, extreme cold, battery limits, and Earth line-of-sight blackouts.

**PRISM** bridges that gap by pairing a **continuous Lunar South Pole Digital Twin (`80°S–90°S` + `75°S–80°S` buffer)** with a **rock-rejecting polarimetric proof engine** and an **independent reinforcement-learning mission validator**.

---

## Lunar South Pole Spatial Domain & Reference Imagery

PRISM builds on a continuous **South Polar Stereographic** metric coordinate grid covering **`80°S–90°S`** (plus a **`75°S–80°S`** outer context buffer). Rather than reconstructing only a handful of famous craters, high-resolution local patches sit nested inside one continuous polar map.

### Continuous Polar Substrate & Candidate Landing Sites

![South Polar Stereographic Shaded Relief and LOLA DEM (80°S–90°S)](assets/figures/boundary.jpeg)

*Co-registered optical shaded relief (**a**) and `LOLA DEM (km)` elevation (`-6` to `+4 km`, **b**) spanning `80°S–90°S`, labeling Shackleton (`Sha`), Shoemaker (`Sho`), Haworth (`H`), Faustini (`F`), Cabeus, Amundsen, Scott, and Schrödinger.*

| Regional Polar Topography | Sunlit Rim Candidates vs. PSR Craters |
| :---: | :---: |
| ![Broad South Polar Stereographic Topographic Relief](assets/figures/crater_metrics.jpeg) | ![LOLA DEM Candidate Sunlit Rim Sites vs PSR Craters](assets/figures/craters_2d.jpeg) |
| Continuous South Polar Stereographic relief framing major basins and ridges before local tiling (`crater_metrics.jpeg`). | Zoomed `LOLA Digital Elevation Model` (`0–40 km` scale) highlighting candidate sunlit ridge/peak sites (`SR1–3`, `SV1`, `CR1` Connecting Ridge, `GR1–2` de Gerlache, `MP1–2` Malapert $\alpha$-Peak, `LP1–3` Leibnitz $\beta$ plateau) bordering deep PSRs (`craters_2d.jpeg`). |

### 3D Terrain, Swath Coverage Gaps & Solar Cold-Trap Modeling

![3D Oblique Lunar South Pole Terrain and Named Craters](assets/figures/craters.jpeg)

*Oblique 3D color-coded elevation across major South Polar landmarks — Shackleton, Shoemaker, Haworth, Faustini, de Gerlache, Sverdrup, Amundsen, Nobile, Mons Mouton, Malapert, and Cabeus — illustrating PRISM's target continuous Interactive & Cinematic terrain model.*

| Swath Coverage & Extreme Shadows | PSR Solar Exposure & Cold-Trap Contours |
| :---: | :---: |
| ![High-Resolution Shackleton Crater Swath Mosaic and Shadow Contrast](assets/figures/raw_2d.jpeg) | ![3D PSR Crater Solar Exposure and Cold-Trap Contours](assets/figures/solar_exposure.jpeg) |
| Monochrome Shackleton mosaic showing jagged swath boundaries (`nodata` gaps), bright sunlit inner rim walls, and pitch-black shadowed floors — motivating PRISM's mandatory **Coverage & Provenance Maps** (`raw_2d.jpeg`). | 3D PSR crater visualization showing solar-exposure / cold-trap gradients inside a shadowed floor surrounded by boulder-strewn sunlit ejecta, illustrating PRISM's `Terrain -> Illumination -> Thermal` stack and `> 110 K` thermal cutoff (`solar_exposure.jpeg`). |

---

## How PRISM Works

![PRISM Physics-Grounded Digital Lunar Replica Concept](assets/slides/slide-04-digital-lunar-replica.png)

### Five Stages of Growing Confidence

PRISM turns raw orbital ambiguity into defensible engineering decisions across five progressive stages:

![PRISM 5-Stage Progressive Evidence Validation](assets/slides/slide-05-progressive-validation.png)

> **Scientific Calibration Note:** PRISM targets subsurface ice within the **top ~5 m** of lunar regolith (Slide 4), matching Chandrayaan-2 DFSAR `L+S` penetration physics. *(The `80–90 m` text inside the Slide 5 artwork is an illustration artifact; see [Scientific Rules & Discrepancies](.ai-knowledge-base/04-execution-quirks-and-formulas.md).)*

### Dual-Track Workflow: Scientific Proof + Mission Validation

![PRISM Dual-Track Scientific Proof and Mission Validation Workflow](assets/slides/slide-06-dual-track-workflow.png)

1. **Track 1 — Scientific Proof (*Where is the ice?*):**
   - **Candidate Screen Only:** Calibrated Chandrayaan-2 `DFSAR (L+S)` `CPR / DOP` flags potential targets without claiming proof.
   - **Polarimetric Physics:** `m-χ`, `Yamaguchi`, `Freeman–Durden`, and `Cloude–Pottier` decompositions separate volume scattering from rock double-bounce.
   - **Four Rock-Rejection Gates:** Eliminates double-bounce rocks (Scattering), shallow surface roughness (L/S Frequency), zones above **`110 K`** (Thermal), and angular blocky terrain from `OHRC` / `LROC NAC` (Geomorphology).
   - **Confidence Surface:** Bayesian / Weights-of-Evidence fusion + Monte-Carlo uncertainty yields an **`Ice Confidence Surface (0–1 + Depth Class)`**.
2. **Track 2 — Mission Validation (*Can a rover survive getting there?*):**
   - **Causal Environment Stack:** `Terrain -> Illumination (Solar + Libration) -> Thermal -> Hazard -> Traversability`.
   - **Headless Physics Twin:** Models regolith slip/sinkage, solar power, thermal balance, Earth line-of-sight comms, and hazards.
   - **RL Mission Rehearsal:** `Gymnasium` + `Stable-Baselines3` `PPO`, warm-started from a `NetworkX` `A*` baseline using curriculum learning and domain randomization, produces a **Validated Traverse (+ Max Safe Dwell)**.

### Closed-Loop Platform & Independent Validator

![PRISM Layered Mission Intelligence Platform Architecture](assets/slides/slide-07-platform-architecture.png)

- **Generator (`PRISM`):** Four stacked layers (**Environment** -> **Science** -> **Planning** -> **Packaging**) bundle one confidence-tagged **Mission Intelligence Package** (`Ice Confidence Surface`, `Hazard Surface`, `Landing Site`, `Traverse Plan + Max Dwell`, `Ice-Volume Envelope`).
- **Independent Validator (`Digital Twin`):** Explicitly **`Validates — Does Not Generate`**. It stress-tests the submitted package and issues an independent **`APPROVE`**, **`REVISE`**, or **`REJECT`** verdict to the human **Mission Planner (Approver)**, along with feedback to refine PRISM.

---

## Six-Pillar Technology Stack

![PRISM Six-Pillar Technology Stack](assets/slides/slide-08-tech-stack.png)

| Pillar | Planned Datasets, Libraries & Tools |
| --- | --- |
| **1. Observation & Planetary Data** | Chandrayaan-2 `DFSAR (L+S)`, `OHRC`, `TMC-2`, `MIDAS`; NASA `LOLA DEM` (`20m`/`10m`/`5m`), `NASA SfS` (`5m`), `LROC NAC`, `Diviner`, `SPICE`, `Kaguya`, `GRAIL`, `ISIS3`, `Ames Stereo Pipeline` |
| **2. Polarimetry & Uncertainty** | `m-χ`, `Yamaguchi`, `Cloude–Pottier`, `Freeman–Durden`; Bayesian / Weights-of-Evidence + Monte-Carlo uncertainty (`NumPy`, `SciPy`) |
| **3. Environment Reconstruction** | `GDAL`, `Rasterio` (South Polar Stereographic CRS), `Blender`, `Geometry Nodes`, `BlenderGIS`, `Open3D`, `Unreal` (cinematic mode) |
| **4. Digital Twin Simulation** | Headless Terrain/Regolith, Thermal & Illumination Physics (`NumPy`, `SciPy`), Optional `PyBullet`, `USD` scene interchange |
| **5. Mission Rehearsal (RL)** | `Gymnasium`, `Stable-Baselines3`, `PPO`, `A* Baseline (NetworkX)`, Curriculum Learning, Domain Randomization |
| **6. Engineering & Serving** | `Python`, `PyTorch`, `CUDA`, `FastAPI`, `ONNX`, `Docker`, `Git & GitHub` |

---

## Repository Structure

```text
PRISM/
├── .gitignore                        # Excludes local installers (*.exe), raw rasters, checkpoints, caches
├── README.md                         # Visual project overview & navigation hub
├── AGENTS.md                         # AI coding agent instructions & non-negotiable invariants
├── CLAUDE.md                         # Claude Code / MCP quick entry point
├── .ai-knowledge-base/               # Persistent AI architecture & domain memory bank
│   ├── 01-architecture.md
│   ├── 02-tech-stack-and-infrastructure.md
│   ├── 03-domain-models-and-db.md
│   └── 04-execution-quirks-and-formulas.md
├── assets/
│   ├── figures/                      # Lunar South Pole terrain, DEM, mosaic & solar exposure maps
│   └── slides/                       # High-resolution PRISM architecture diagrams (Slides 3–8)
├── docs/                             # Human & LLM guides
│   ├── 00-repo-audit-and-synthesis.md
│   ├── 01-mental-models.md
│   ├── 02-architecture-study.md
│   └── 03-llm-implementation-playbook.md
└── references/                       # Founding project documents
    ├── idea.txt.txt
    └── [Pub] ISRO BAH 2026 _ Idea Submission Template.pptx
```

*(Any local desktop installer such as `Obsidian-1.14.4.exe` is excluded via `.gitignore` and stays local.)*

---

## Where to Read Next

| If You Want To... | Read This |
| --- | --- |
| **Understand the big-picture mental models** | [`docs/01-mental-models.md`](docs/01-mental-models.md) |
| **Explore the full 6-subsystem software design** | [`docs/02-architecture-study.md`](docs/02-architecture-study.md) |
| **Start writing code step by step (Phase 0–4)** | [`docs/03-llm-implementation-playbook.md`](docs/03-llm-implementation-playbook.md) |
| **See every original file & slide transcribed** | [`docs/00-repo-audit-and-synthesis.md`](docs/00-repo-audit-and-synthesis.md) |
| **Onboard an AI coding assistant** | [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md), & [`.ai-knowledge-base/`](.ai-knowledge-base/01-architecture.md) |

---

## Team Midnight Ciphers

**JSPM's Rajarshi Shahu College of Engineering** — *ISRO Bharatiya Antariksh Hackathon 2026*
- **Aayush Deshpande** — Team Leader
- **Prasad Bhalerao** — Team Member
- **Laukik Rathod** — Team Member
- **Harshal Yadav** — Team Member
