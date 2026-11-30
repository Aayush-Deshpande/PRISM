# Repository Audit & Strategic Synthesis

> **In Plain English:** This document is a guided tour of every original file in the PRISM workspace—the scope notes (`idea.txt.txt`), the ISRO hackathon slide deck (whose main diagrams are baked into images rather than slide text), and the six lunar South Pole maps. It ends by showing how those two halves fit together into one coherent system.

---

## 1. What Lives in This Repository

| Artifact | Size | Role & Summary |
| --- | --- | --- |
| [`references/idea.txt.txt`](../references/idea.txt.txt) | ~13 KB | Strategic scope note proposing a continuous **Lunar South Pole Digital Twin** (`80°S–90°S` + `75°S–80°S` buffer) built on NASA/USGS/JAXA datasets in South Polar Stereographic coordinates. |
| [`references/[Pub] ISRO BAH 2026 _ Idea Submission Template.pptx`](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) | ~17 MB | Team **Midnight Ciphers**' ISRO Bharatiya Antariksh Hackathon 2026 deck (10 slides; updated July 1, 2026 by Aayush Deshpande). Defines **PRISM**'s polarimetric ice proof, rock-rejection gates, and RL Digital Twin validator. |
| [`assets/figures/`](../assets/figures/boundary.jpeg) | 6 JPEGs (~1.4 MB) | Lunar South Pole reference maps & visuals: [`boundary.jpeg`](../assets/figures/boundary.jpeg), [`crater_metrics.jpeg`](../assets/figures/crater_metrics.jpeg), [`craters.jpeg`](../assets/figures/craters.jpeg), [`craters_2d.jpeg`](../assets/figures/craters_2d.jpeg), [`raw_2d.jpeg`](../assets/figures/raw_2d.jpeg), [`solar_exposure.jpeg`](../assets/figures/solar_exposure.jpeg). |
| [`assets/slides/`](../assets/slides/slide-07-platform-architecture.png) | 6 PNGs (~8.3 MB) | High-resolution architecture & workflow diagrams extracted from Slides 3–8 of the PowerPoint deck (`slide-03-problem-paradigm.png` through `slide-08-tech-stack.png`). |
| `Obsidian-1.14.4.exe` *(root, git-ignored)* | ~341 MB | Local Obsidian desktop installer. Not part of the codebase; excluded from Git via [`.gitignore`](../.gitignore). |

*(Note: `d:\Code\PRISM` has its own isolated `.git` repository so PRISM history stays separate from any parent workspace folder.)*

---

## 2. Slide-by-Slide Summary of the ISRO BAH 2026 Deck

Because Slides 3–8 store all diagrams as embedded images rather than editable text boxes, below is the full human-readable transcript of every slide.

### Slide 1 & Slide 2 — Team & Problem Statement
- **Event:** Bharatiya Antariksh Hackathon 2026 (ISRO / Hack2Skill).
- **Problem Statement:** *"Detection and Characterization of Subsurface Ice in Lunar South Polar Regions Using Chandrayaan-2 Radar and Imagery Data for Landing Site and Rover Traverse Planning."*
- **Team Midnight Ciphers** (JSPM's Rajarshi Shahu College of Engineering):
  - **Aayush Deshpande** (Team Leader)
  - **Prasad Bhalerao**, **Laukik Rathod**, **Harshal Yadav** (Team Members)

### Slide 3 — Why Existing Approaches Fall Short ([`slide-03-problem-paradigm.png`](../assets/slides/slide-03-problem-paradigm.png))
> *"Detecting a possible ice signal is the easy part — proving it is real, and reaching it with a rover that survives, is what existing approaches leave unsolved."*

- **Ambiguous Evidence:** Radar signals inside Permanently Shadowed Regions (PSRs) look remarkably similar for buried ice and ordinary rock—one signature alone cannot tell them apart.
- **Decision Gap:** Binary `ice / no-ice` maps give planners no sense of certainty.
- **Mission Disconnect:** Finding an ice candidate does not prove you can land safely or drive a rover there and back alive.
- **PRISM's Shift:** Move from *single-sensor binary detection* -> **multi-source evidence validation**, **quantified confidence**, and **mission-ready landing & traverse decisions**.

### Slide 4 — The Digital Lunar Replica ([`slide-04-digital-lunar-replica.png`](../assets/slides/slide-04-digital-lunar-replica.png))
> *"Unlike conventional ice mappers, PRISM stress-tests every mission decision inside a physics-grounded digital replica of the crater before it is trusted."*

- **Crater Scene Elements:** Orbital radar (`DFSAR`), orbital optical imager (`OHRC`), low-angle sunlight, sunlit rim (power & Earth line-of-sight), candidate landing site, Permanently Shadowed Region (`PSR`), boulder & slope hazards, candidate subsurface ice (`Top ~5 m`), and energy/thermal rover traverse constraints.
- **4-Step Loop (*Iterate & Refine*):** `1. Mission Planner` (sets goals & constraints) -> `2. Digital Lunar Replica` -> `3. Mission Validation` (RL stress-testing) -> `4. Validated Mission Decision` (survivable, constraint-satisfying, resource-aware plan).
- **Honest Epistemic Badges:**
  - *Built on supplied data* -> Scientific Confidence & Operational Readiness.
  - *Demonstrated on assumed inputs* -> Placeholder engineering baselines where ground truth is absent.
  - *Production vision (Simulated)* -> Digital Twin & RL validation (*"Simulated & calibrated — not validated against this crater's ground truth"*).

### Slide 5 — Five-Stage Evidence Funnel ([`slide-05-progressive-validation.png`](../assets/slides/slide-05-progressive-validation.png))
PRISM turns noisy orbital returns into trusted decisions across five progressive stages where uncertainty steadily drops:
1. **Observation** *(Reality)*: Raw DFSAR, OHRC, terrain, and illumination inputs.
2. **Environmental Characterization** *(Knowledge)*: Understand slopes, lighting, temperature, and hazards *before* judging ice.
3. **Scientific Evidence** *(Confidence)*: Confidence-scored ice probability and bounded volume.
4. **Mission Validation** *(Mission)*: Rehearse candidate plans inside the Digital Twin; refine or reject weak ones.
5. **Mission Decisions** *(Execution)*: Deliver a defensible landing site, traverse, and resource plan.

### Slide 6 — Dual-Track Technical Workflow ([`slide-06-dual-track-workflow.png`](../assets/slides/slide-06-dual-track-workflow.png))
- **Track 1 — Scientific Proof (*Proving the ice*):**
  1. Calibrated `DFSAR L+S` observation with **`CPR / DOP` restricted to Candidate Screen Only**.
  2. Polarimetric scattering physics: **m-χ**, **Yamaguchi**, **Freeman–Durden**, and **Cloude–Pottier** decompositions.
  3. **Hypothesis Elimination (*reject every rock explanation*):**
     - *Scattering:* Reject double-bounce rock signatures.
     - *Frequency (L/S):* Reject surface roughness inconsistent with buried ice.
     - *Thermal:* Reject `> 110 K` zones where ice cannot survive.
     - *Geomorphology:* Reject blocky / angular rock terrain.
  4. Fuse surviving evidence via Bayesian / Weights-of-Evidence + Monte-Carlo uncertainty into an **`Ice Confidence Surface (0–1 + Depth Class)`** (*Confidence, not a verdict; No ground truth*).
- **Track 2 — Mission Validation (*Proving the mission*):**
  1. Reconstruct the environment in causal order: `Terrain -> Illumination -> Thermal -> Hazard -> Traversability`.
  2. Build a physics-grounded **Digital Twin** (regolith mechanics, energy & thermal physics).
  3. Run thousands of simulated traverses under Battery, Thermal, Comms, Slope, and Hazard constraints using **`PPO` RL warm-started from an `A*` baseline** with procedural curriculum.
  4. Output a **Validated Traverse (+ Max Safe Dwell)**.

### Slide 7 — Layered Platform Architecture ([`slide-07-platform-architecture.png`](../assets/slides/slide-07-platform-architecture.png))
- **Generator (`PRISM`):** Four stacked layers (**Environment** -> **Science** -> **Planning** -> **Packaging**) produce **one integrated, confidence-tagged Mission Intelligence Package** (`Ice Confidence Surface`, `Hazard Surface`, `Landing Site`, `Traverse Plan + Max Dwell`, `Ice-Volume Envelope`).
- **Independent Validator (`Digital Twin`):** Explicitly **`Validates — Does Not Generate`**. Its Mission Rehearsal Engine tests the package across Terrain Physics, Illumination, Thermal Behaviour, Rover Mobility, and Hazard Simulation, emitting **`APPROVE` | `REVISE` | `REJECT`** to the human **Mission Planner (Approver)** and feeding **Validation Feedback** back into PRISM.

### Slide 8 — Six-Pillar Stack & Slides 9–10
- Details the 6 technology pillars (see [`.ai-knowledge-base/02-tech-stack-and-infrastructure.md`](../.ai-knowledge-base/02-tech-stack-and-infrastructure.md)) plus an AI-assisted **Engineering Workflow** (`Repository-Aware Development`, `Claude Code + MCP`, `Automated Documentation`, `Testing & Validation`, `Refactoring & Optimization`).
- Slide 9 leaves `Estimated implementation cost (optional):` blank; Slide 10 is the closing `THANK YOU` slide.

---

## 3. What the Six Reference Figures Show

1. **Co-Registered Polar Grid ([`boundary.jpeg`](../assets/figures/boundary.jpeg), [`crater_metrics.jpeg`](../assets/figures/crater_metrics.jpeg)):** Shaded-relief optical imagery and `LOLA DEM (km)` elevation (`-6` to `+4 km`) aligned across `80°S–90°S` in South Polar Stereographic coordinates (`Sha`, `Sho`, `H`, `F`, `Cabeus`, `Amundsen`, `Scott`, `Schrödinger`).
2. **Sunlit Rims Next to Deep PSRs ([`craters_2d.jpeg`](../assets/figures/craters_2d.jpeg)):** Zoomed LOLA DEM (`0–40 km` scale) pinpointing candidate sunlit ridge/peak sites (`SR1–SR3`, `SV1`, `CR1` Connecting Ridge, `GR1–GR2` de Gerlache, `MP1–MP2` Malapert $\alpha$-Peak, `LP1–LP3` Leibnitz $\beta$ plateau) directly bordering permanently shadowed craters.
3. **3D Continuous Terrain Context ([`craters.jpeg`](../assets/figures/craters.jpeg)):** Oblique 3D elevation map naming major South Polar craters and massifs (`Shackleton`, `Mons Mouton`, `Malapert`, `Cabeus`, `Nobile`, `Amundsen`, `Haworth`, `Shoemaker`, `Faustini`, `de Gerlache`).
4. **Swath `nodata` Borders & Extreme Shadows ([`raw_2d.jpeg`](../assets/figures/raw_2d.jpeg), [`solar_exposure.jpeg`](../assets/figures/solar_exposure.jpeg)):** High-resolution orbital mosaics end abruptly along jagged swath borders (`nodata` gaps), and low-angle sunlight casts blinding rims beside pitch-black PSR cold traps—showing visually why coverage maps and causal `Illumination -> Thermal` modeling are essential.

---

## 4. Putting the Two Founding Specs Together

| Topic | `idea.txt.txt` (Polar Twin Scope) | ISRO BAH 2026 Deck (PRISM) | Unified Approach |
| --- | --- | --- | --- |
| **Mission** | Continuous, multi-resolution `80°S–90°S` lunar South Pole digital twin | Polarimetric ice proof + confidence scoring + RL mission validation | **PRISM runs on top of the continuous `80°S–90°S` Digital Twin substrate** |
| **Geography** | Whole `80°S–90°S` cap (+ `75°S–80°S` buffer); no cherry-picking craters | Crater-scale PSR / landing-site / traverse validation | **Two-tier map:** continuous `80°S–90°S` base with coverage masks + high-res `DFSAR/OHRC/RL` patches inside |
| **Datasets** | LOLA (20m/10m/5m), LROC NAC, NASA SfS (5m), Diviner, Kaguya, GRAIL, SPICE | Chandrayaan-2 DFSAR (L+S), OHRC, TMC-2, MIDAS, LOLA, Diviner | Combine global/polar elevation & thermal context with Chandrayaan-2 radar & local stereo |
| **First Step** | Build **Dataset Inventory + Coverage Map** *before* modeling | Calibrate sensors & characterize environment first | **Phase 0/1 strictly maps data coverage and gaps before terrain meshing or RL** |
