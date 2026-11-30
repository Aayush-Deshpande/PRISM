# System Architecture Overview

> **In Plain English:** PRISM is currently in its design and planning phase (no code has been written yet). It combines a continuous 3D map of the lunar South Pole with a two-part decision engine: one side proves *where subsurface ice is likely to exist* (while actively ruling out rocks), and an independent Digital Twin simulator proves *whether a rover can actually land, survive the cold and darkness, and reach that ice*.

*Primary sources: [Project Scope Notes (idea.txt.txt)](../references/idea.txt.txt) and the [ISRO BAH 2026 Idea Submission Deck](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) (Slides 1–10; diagram images in [`assets/slides/`](../assets/slides/slide-07-platform-architecture.png)).*

---

## 1. The Big Picture: Two Blueprints, One Platform

PRISM brings together two complementary pieces of the project design:

1. **The Polar Map Foundation ([`idea.txt.txt`](../references/idea.txt.txt)):**
   A continuous, metric-accurate digital model of the entire lunar South Pole (**80°S–90°S**, plus a **75°S–80°S** outer ring for orbital approach context). Rather than zooming in on just one crater, it stitches multi-resolution terrain, illumination, temperature, and uncertainty layers into one unified polar database supporting **Scientific**, **Interactive**, and **Cinematic** views.

2. **The Mission Intelligence & Validation Engine (Slides 4–7):**
   A four-layer platform (**Environment -> Science -> Planning -> Packaging**) that turns orbital sensor data into a single **Mission Intelligence Package**. That package is then handed to an **Independent Digital Twin Validator**—a physics-grounded simulation authority that *validates plans without generating them*, returning a clear **`APPROVE`**, **`REVISE`**, or **`REJECT`** verdict to human mission planners.

---

## 2. How Everything Connects

```mermaid
flowchart TB
    Inputs["Orbital Data & Rover Constraints\n(DFSAR, OHRC, LOLA, SPICE, Battery/Thermal Limits)"]
    Geo["Polar Geospatial Database\n(80S-90S South Polar Stereographic + Uncertainty)"]

    subgraph PRISM["PRISM Platform (Generates Candidate Plans)"]
        direction TB
        Env["1. Environment: Terrain, Shadows, Temperature, Hazards"]
        Sci["2. Science: Radar Physics + 4 Rock-Rejection Gates + Confidence"]
        Plan["3. Planning: Landing Site + A* Traverse Route"]
        Pack["4. Packaging: Confidence-Tagged Deliverable"]
        Env --> Sci --> Plan --> Pack
    end

    Package["Mission Intelligence Package\n(Ice Confidence, Hazards, Landing Site, Traverse + Dwell, Volume)"]

    subgraph Twin["Digital Twin Validator (Validates Only — Does Not Generate)"]
        direction TB
        Sim["Headless Physics + PPO Rehearsal Engine\n(Regolith, Solar/Shadow, Thermal, Rover Mobility)"]
        Verdict["Mission Readiness Verdict:\nAPPROVE / REVISE / REJECT"]
        Sim --> Verdict
    end

    Human["Mission Planner (Human Approver)"]

    Inputs --> Geo --> Env
    Inputs --> Sim
    Pack --> Package --> Sim
    Verdict --> Human
    Verdict -. "Validation Feedback refines confidence & route" .-> PRISM
```

---

## 3. The Dual-Track Workflow (Slide 6)

Instead of treating ice detection and rover survival as separate problems, PRISM solves them in two parallel tracks that converge into actionable mission intelligence:

```mermaid
flowchart LR
    subgraph TrackA["Track 1: Scientific Proof (Where is the ice?)"]
        direction TB
        S1["1. Candidate Screen\nCalibrated DFSAR L+S; CPR/DOP flags possibilities only"]
        S2["2. Scattering Physics\nm-chi, Yamaguchi, Freeman-Durden, Cloude-Pottier"]
        S3["3. Rock-Rejection Gates\nEliminate double-bounce rock, surface roughness, >110 K heat, blocky terrain"]
        S4["4. Confidence Surface\nBayesian / Weights-of-Evidence + Monte-Carlo uncertainty (0-1 + depth class)"]
        S1 --> S2 --> S3 --> S4
    end

    subgraph TrackB["Track 2: Mission Validation (Can we reach it safely?)"]
        direction TB
        M1["1. Environment Stack\nTerrain -> Illumination -> Thermal -> Hazard -> Traversability"]
        M2["2. Physics Digital Twin\nRegolith mechanics, battery SoC, thermal balance, Earth comms"]
        M3["3. RL Mission Rehearsal\nA* warm-start + PPO across thousands of randomized runs"]
        M4["4. Validated Traverse\nSafest energy-feasible path + max safe dwell time"]
        M1 --> M2 --> M3 --> M4
    end

    Final["Actionable Mission Intelligence\n(Where to go + How to survive getting there)"]
    S4 --> Final
    M4 --> Final
```

---

## 4. Five Stages of Growing Confidence (Slide 5)

PRISM is built around a progressive evidence funnel where uncertainty narrows at every step:

| Stage | Name | What Happens Here | Key Output |
| --- | --- | --- | --- |
| **1** | **Observation** *(Reality)* | Collect raw, ambiguous radar (`DFSAR`), optical (`OHRC`), and terrain measurements. | Calibrated multi-source observations |
| **2** | **Environmental Characterization** *(Knowledge)* | Reconstruct slopes, boulders, sunlight/shadows, and temperature before judging any ice signal. | Characterized environment layers |
| **3** | **Scientific Evidence** *(Confidence)* | Decompose radar scattering, run all 4 rock-rejection gates, and bound uncertainty. | Graded `Ice Confidence Surface` + volume bounds |
| **4** | **Mission Validation** *(Mission)* | Stress-test candidate landing sites and traverses in the physics Digital Twin using RL. | Surviving plans (weak ones revised or rejected) |
| **5** | **Mission Decisions** *(Execution)* | Present validated, traceable options to mission planners. | Decision-grade landing & traverse plan |

---

## 5. Four Guiding Engineering Principles (Slide 7)

Every part of PRISM will uphold four cross-cutting rules:

1. **Scientific Traceability:** Every final landing site or confidence score must trace cleanly back to the exact input data tiles and physical gate results that produced it.
2. **Uncertainty Propagation:** Never throw away error bars or pretend interpolated pixels are direct measurements; carry uncertainty forward from raw data into final bounds.
3. **Continuous Constraint Enforcement:** Battery, thermal limits, Earth line-of-sight, terrain slope, and boulders apply during both planning and validation.
4. **Physical Calibration & Honesty:** Clearly distinguish results derived from real orbital data from assumed hardware baselines and simulated RL rollouts.

---

## 6. Architecture Decisions Still to Be Made

Because no source code exists yet, the team still needs to finalize:
- **Module & Service Layout:** How offline geospatial pipelines (`GDAL`, `ISIS3`, `Ames Stereo Pipeline`), RL training (`PyTorch`, `Stable-Baselines3`), and `FastAPI` endpoints share data on disk or via APIs.
- **Raster Storage Format:** Whether the polar map database stores tiles as Cloud-Optimized GeoTIFFs (`COG`) or chunked `Zarr` arrays, and how containers (`Docker`) will be structured.
- **3D Scene Interchange:** How the headless simulation meshes connect to `Blender` / `Open3D` / `USD` / `Unreal` for interactive and cinematic visualization.
