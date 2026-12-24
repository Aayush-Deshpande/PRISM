# PRISM — Master Index
### Detection and Characterization of Subsurface Ice in Lunar South Polar Regions
**Chandrayaan-2 Hackathon | 30-Hour Plan**

---

## The One-Line Pitch

> *"Every other team will hand you a path. We hand you a rover that has already survived this crater ten thousand times in simulation before it ever moves."*

---

## Pipeline Overview

```
DFSAR + OHRC + DEM (input data)
          ↓
[Stage 7] Data Ingestion & Preprocessing
          ↓
[Stage 1] PRISM-Detect   → ice_confidence.tif (0-1) + depth_class.tif
          ↓              ↘
[Stage 2] PRISM-Hazard   → hazard_cost.tif + hazard_uncertainty.tif
          ↓              ↘
[Stage 3] PRISM-Site     ← ice_confidence.tif + hazard_cost.tif
          ⇅ (feasibility loop)
[Stage 4] PRISM-Traverse → route.geojson + dwell_time.json
          ↓
[Stage 5] PRISM-Volume   → ice_volume_envelope.json (P5/P50/P95 m³)
          ↓
[Stage 6] PRISM-World + PRISM-RL → trained policy + A*-vs-RL survival demo
```

---

## Stage Files

| File | Stage | Method | Difficulty |
|---|---|---|---|
| [Stage 0](Stage-0-Problem-Mental-Model.md) | Problem Understanding | Mental Model | Foundation |
| [Stage 1](Stage-1-Ice-Detection-PRISM-Detect.md) | Ice Detection | PRISM-Detect | **HARDEST** |
| [Stage 2](Stage-2-Hazard-Mapping-PRISM-Hazard.md) | Hazard Mapping | PRISM-Hazard | Integration |
| [Stage 3](Stage-3-Landing-Site-PRISM-Site.md) | Landing Site | PRISM-Site | Integration + Innovation |
| [Stage 4](Stage-4-Rover-Traverse-PRISM-Traverse.md) | Traverse Planning | PRISM-Traverse | Published backbone |
| [Stage 5](Stage-5-Volume-Estimation-PRISM-Volume.md) | Volume Estimation | PRISM-Volume | **HARD & ILL-POSED** |
| [Stage 6](Stage-6-Adaptive-Intelligence-PRISM-RL.md) | Adaptive Intelligence | PRISM-World + PRISM-RL | **DIFFERENTIATOR** |
| [Stage 7](Stage-7-Data-Ingestion-Pipeline.md) | Data Ingestion | PDS4 + Rasterio Pipeline | First task |
| [Stage 8](Stage-8-Verified-References.md) | References | Citation Discipline | **READ BEFORE PPT** |

---

## Output Artifacts Contract

| Artifact | Type | Produced by | Consumed by |
|---|---|---|---|
| `ice_confidence.tif` | Float raster (0–1) | PRISM-Detect | PRISM-Site (plume buffer), PRISM-Volume (mask) |
| `depth_class.tif` | Category raster {shallow/deep} | PRISM-Detect | PRISM-Site, PRISM-Volume |
| `hazard_cost.tif` | Float raster | PRISM-Hazard | PRISM-Site (scoring), PRISM-Traverse (routing) |
| `hazard_uncertainty.tif` | Float raster | PRISM-Hazard | PRISM-Site (down-weighting) |
| `landing_candidates.geojson` | Vector (ranked ellipses) | PRISM-Site | PRISM-Traverse (start point) |
| `route.geojson` | Vector (timestamped waypoints) | PRISM-Traverse | PRISM-RL (warm-start) |
| `dwell_time.json` | JSON scalar | PRISM-Traverse | PPT presentation |
| `ice_volume_envelope.json` | JSON {P5, P50, P95 m³} | PRISM-Volume | PPT presentation |
| PRISM-World environment | Simulation object | PRISM-World | PRISM-RL training |
| Trained PPO policy | ML model | PRISM-RL | A*-vs-RL comparison |

---

## The 5 Deliverables vs. PRISM Stages

| Problem Statement Deliverable | PRISM Stage |
|---|---|
| Identify and map potential subsurface ice-bearing regions | Stage 1 (PRISM-Detect) |
| Radar polarimetric signatures to distinguish ice from rocky terrain | Stage 1 (PRISM-Detect) |
| Integrate terrain + illumination → propose landing site | Stages 2+3 (PRISM-Hazard + PRISM-Site) |
| Design optimal rover traverse path | Stage 4 (PRISM-Traverse) + Stage 6 (PRISM-RL) |
| Estimate volume of subsurface ice within top ~5 m | Stage 5 (PRISM-Volume) |

---

## Key Design Decisions

| Decision | Choice | Why |
|---|---|---|
| **D1** | Full-pol → Yamaguchi; hybrid → m-χ | One-time data check at build start; method is sound either way |
| **D2** | Graceful degradation if no OHRC/DEM | DFSAR-roughness proxy + coarse public DEM as fallback |
| **D3** | Volume as 95% envelope, not a single number | Scientifically correct for non-unique inversion; judges reward honesty |
| **D4** | Crater given; no hemisphere-scale PSR mapping | Correct scoping for 30-hour hackathon |
| **D5** | Lamarre backbone attributed openly | Contribution is thermal-death constraint + dwell-time, not the planner |
| **D6** | PRISM-World + PRISM-RL as central differentiator | Choose tier (1/2/3) before building deck; label honestly |

---

## Differentiation — What Makes This Not a One-LLM-Pass Answer

| Feature | Why it's genuinely differentiating |
|---|---|
| **Descent-plume exclusion** | Nothing simpler produces it; free to add; directly protects science target |
| **Depth-graded volume correction** | Without it, the estimate is physically wrong — not just uncertain |
| **L/S dual-frequency differential** | The only available depth discriminator; exploits DFSAR's unique capability |
| **PRISM-World + PRISM-RL** | Trained-in-simulation agent that out-survives open-loop A* |
| **Thermal-death constraint on traverse** | Correctly identifies temperature as the binding constraint, not battery |
| **Honest bounded volume envelope** | Scientifically credible; single numbers are indefensible for this inversion |

---

## Fallback Priority Order

If time runs short, protect these outputs **first**:

1. **`ice_confidence.tif`** — the detection confidence map (most-judged)
2. **`ice_volume_envelope.json`** — the honest volume envelope
3. `landing_candidates.geojson` — landing site
4. `route.geojson` — traverse route
5. PRISM-RL — if time allows; gracefully degrade to Tier 2 or Tier 3

> Traverse and landing can degrade to "logic demonstrated on assumed inputs" without much scoring loss — they are integration sub-problems, not the scientific crux.

---

## Citation Rule

**ONLY cite from Stage 8 List A.** Everything else is:
- `[proposed — our reasoning]` for design decisions
- `[proposed — based on V14 method]` for derived approaches
- **NEVER** cite fabricated accuracy figures or unmatched papers
