# Stage 0 — Problem Understanding & Mental Model

> **The lens every other stage is checked against.** Read this first.

---

## What Is Actually Being Asked

The problem gives you **one specific doubly-shadowed crater** plus **DFSAR data of it**, and asks for five deliverables. Stripped of the suggested workflow:

> *Given radar (and imagery) of this one cold crater, give defensible evidence about whether there is subsurface ice under its floor and how much, and a realistic plan for a solar rover to physically reach that ice without dying.*

### Two consequences the "Expected Workflows" section obscures

1. **PSR / doubly-shadowed-crater identification is NOT the hackathon task.** The crater is *given*. "Map PSRs and identify doubly shadowed craters" is a full-mission activity; for 30 hours it collapses to *characterising the shadow/thermal state of the one given crater*. Building a hemisphere-scale secondary-illumination identifier is misallocated effort unless reframed as a production-vision extension.

2. **The PS gives the detection "answer key" (CPR > 1, DOP < 0.13) as a trap.** That threshold is exactly what the PS itself calls the unsolved "key challenge." Submitting it verbatim = submitting the unsolved part dressed as solved. The test is whether you understand *why it's insufficient*.

---

## Target Crater

**Faustini crater** — located in the lunar South Polar Region at approximately:
- **87.2° S Latitude**
- **84.3° E Longitude**

"Doubly shadowed" means shielded from **direct sunlight** *and* **secondary (scattered + thermal-IR) light** → floor temperature ~**25 K** vs. ~110 K. Ice is thermally stable only below 110 K.

---

## Underlying Physical/Scientific Reality

### Why CPR > 1 Is Ambiguous (The Central Physics Problem)

CPR > 1 arises from **two distinct physical mechanisms**:

| Mechanism | What it means | Both occur on a crater floor? |
|---|---|---|
| **CBOE (Coherent Backscatter Opposition Effect)** | Multiple forward scatter in low-loss water ice preserves same-sense polarization → high CPR | ✅ Yes |
| **Double-bounce / dihedral** | Bouncing off blocky rocks/ejecta corner reflections → also high CPR | ✅ Yes |

**CPR alone cannot separate ice from rock** — this is a *physical degeneracy*, not a calibration issue.

### What Breaks the Degeneracy

1. **Full polarimetric signature** (scattering-mechanism decomposition) — distinguishes *volume* scattering (ice) from *double-bounce* (rock).
2. **Dual-frequency differential** — L-band (~24 cm) penetrates meters; S-band (~12 cm) shallower. Volume-like at L but surface-like at S ⇒ *buried*, not surface roughness. This is the dataset's unique diagnostic lever.

### DOP Is Fragile in PSRs

Low DOP comes from **depolarization** (volume scattering) *and* from **low SNR**. PSR floors are dark/noisy, so a fixed 0.13 cutoff conflates physics with noise artefacts.

### Terrain Hazard Reality

Lethal hazards are **sub-metre boulders**. Global DEMs (~10–20 m) miss them. OHRC (~0.25–0.3 m) sees them only where lit — and **the science target floor is dark**, so OHRC is blind exactly where the rover must go.

### Rover Power/Thermal Reality

A solar rover in a PSR has **zero power generation** and a **~25 K thermal sink**. It runs on stored energy *and* stored heat. The binding constraint is often **thermal survival time** — shorter than the battery limit. Traverse = *dive-and-return-before-freezing*, not shortest path.

---

## What Evaluation Criteria Actually Reward

| Criterion | Superficial ask | Actually rewards |
|---|---|---|
| Scientific robustness of ice detection | "Apply CPR/DOP" | Actively rejecting the rock false-positive with independent evidence; honest confidence, not a binary map |
| Accuracy & clarity | Pretty maps | Inspectable intermediate evidence layers |
| Landing-site feasibility | A flat spot | Power/comms realism + not destroying the target on landing; a region not a pixel |
| Traverse efficiency & safety | Shortest path | Power + thermal survival budgeting; return-to-sun |
| Innovation | Buzzwords | A non-obvious combination a single LLM pass wouldn't produce |
| Clarity | Slides | A coherent pipeline where each output feeds the next |

> **Row 1 carries the most weight and scrutiny** — the PS names unambiguous detection as the open problem.

---

## Difficulty Hierarchy (Where the Points Are)

1. **HARDEST — Ice detection / rock-vs-ice disambiguation.** The named open problem; hard because the ambiguity is physical and there is **no ground truth** for this crater. Best honest output: "ice-consistent, rock-actively-rejected, with confidence," never "ice confirmed."
2. **HARD & ILL-POSED — Ice volume estimation.** Non-unique inversion (porosity/ice-fraction/roughness/depth trade off). Easy to produce a number, easy for it to be order-of-magnitude wrong. Honest deliverable: a **bounded envelope**.
3. **INTEGRATION/EFFORT — Terrain hazard & landing-site scoring.** Known CV/DEM/MCDM work. Only non-obvious idea: descent-plume exclusion.
4. **MOSTLY SOLVED ALGORITHMICALLY — Traverse optimization.** Energy/thermal-aware planning is published (Lamarre). Contribution is the thermal-death constraint + dwell-time output, not the planner.

> **Effort-allocation implication:** judging payoff is front-loaded on detection and volume honesty. Traverse and terrain are integration hours, not innovation budget.

---

## The PRISM Pipeline Overview

| Stage | Method Name | Core Output |
|---|---|---|
| Ice Detection | **PRISM-Detect** | `ice_confidence.tif` (0–1 float) + depth class |
| Hazard Mapping | **PRISM-Hazard** | `hazard_cost.tif` + `hazard_uncertainty.tif` |
| Landing Site | **PRISM-Site** | `landing_candidates.geojson` (ranked ellipses) |
| Traverse Planning | **PRISM-Traverse** | `route.geojson` + `dwell_time.json` |
| Volume Estimation | **PRISM-Volume** | `ice_volume_envelope.json` (P5/P50/P95 m³) |
| Adaptive Intelligence | **PRISM-World + PRISM-RL** | Trained policy + A*-vs-RL comparative survival |

### One-Line Data Flow

```
PRISM-Detect → (Site target + plume buffers, Volume integration mask)
PRISM-Hazard → (Site scoring substrate, Traverse routing substrate)
PRISM-Site ⇄ PRISM-Traverse (feasibility loop) → final site + route + dwell
PRISM-Volume → ice envelope over Detect's high-confidence mask
(PRISM-Hazard + PRISM-Traverse) → PRISM-World twin → PRISM-RL trained agent
```

---

## Data Products Available

| Instrument | Key Specs | Primary Use |
|---|---|---|
| **DFSAR** (Dual-Frequency SAR) | L-band & S-band, full/hybrid-pol | Ice detection, dark-floor roughness, depth discrimination |
| **OHRC** (Optical High Resolution Camera) | ~0.25 m/pixel | Boulder mapping (sunlit terrain only), DEM generation |
| **TMC-2** (Terrain Mapping Camera-2) | Stereo, ~5 m/pixel | Coarse DEM for slope analysis |
| **LOLA** (public) | ~20 m/pixel | Fallback DEM when crater-interior data absent |

---

## Scope Honesty (State This Explicitly)

- **Built on real supplied data:** PRISM-Detect confidence map + PRISM-Volume envelope + static hazard. These are the centrepiece.
- **Demonstrated on assumed/auxiliary inputs:** Site, Traverse (illumination model, plume radius, interior DEM, rover params assumed/public).
- **Future/production vision:** hemisphere PSR identification, onboard replanning, in-situ dielectric validation.
