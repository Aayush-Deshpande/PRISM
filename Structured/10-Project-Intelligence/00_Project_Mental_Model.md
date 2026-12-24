# 00 — Project Mental Model

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.

## What PRISM is

**PRISM** — *Polarimetric-Radiometric Ice & Site Mapper* — is a single end-to-end pipeline that ingests **Chandrayaan-2 DFSAR** (Dual-Frequency SAR, L+S band, full/hybrid-polarimetric) and **OHRC** (Orbiter High-Resolution Camera) data for **one given doubly-shadowed crater** in the lunar south polar region, and produces:

1. an **Ice Confidence Surface** (continuous 0–1 per pixel, with depth class),
2. a **Hazard Cost Surface** (continuous, spanning sunlit and dark terrain, with uncertainty),
3. a **Ranked Landing Ellipse Set** (with descent-plume clearance),
4. a **survivable rover Traverse + Maximum Safe Dwell Time** (power- and thermal-feasible),
5. a bounded **Ice-Volume Envelope** (P5/P50/P95, m³), and
6. an adaptive **PRISM-World + PRISM-RL** layer (a simulated terrain twin plus a trained agent that out-survives the deterministic plan).

The target crater is identified in the newest layer as a **~1.1 km lobate-rim crater within Faustini (≈87.2° S, 84.3° E)** — the same crater in which Sinha et al. (2026) reported the strongest subsurface-ice signature.

## Why it exists

PRISM is a submission for the **ISRO Bharatiya Antariksh Hackathon (BAH) 2026, Problem Statement 8**: *"Detection and Characterization of Subsurface Ice in Lunar South Polar Regions Using Chandrayaan-2 Radar and Imagery Data for Landing Site and Rover Traverse Planning."* The concrete deliverable is an **idea submission** (a slide deck; the `.pptx` template sits at the repo root).

The mission-level motivation: enable ISRU (in-situ resource utilization) and future ISRO robotic/human missions by locating and quantifying water ice, and advancing planetary radar remote sensing.

## The core intellectual insight (the reframing)

The problem statement *suggests* the detection criterion **CPR > 1 and DOP < 0.13**. The authors recognized this as a **trap**: that threshold is exactly what the problem statement itself calls the unsolved "key challenge." Submitting it verbatim submits the unsolved problem dressed as solved. The real task is to understand *why it is insufficient* and to break the underlying physical degeneracies.

**The central physics:** CPR > 1 is a **physical degeneracy** — it arises from *both*
- **CBOE** (Coherent Backscatter Opposition Effect): multiple forward scattering in low-loss water ice preserves same-sense polarization → high CPR (ice), and
- **double-bounce / dihedral**: corner reflections off blocky rocks/ejecta → also high CPR (rock).

Both occur on a crater floor, so CPR alone cannot separate ice from rock. This is not a calibration issue; it is fundamental. Likewise, **DOP < 0.13 is noise-fragile** in radiometrically dark PSRs (low DOP can mean volume scattering *or* low SNR).

**What breaks the degeneracy** (PRISM's levers):
- **Polarimetric decomposition** (Yamaguchi/Cloude-Pottier for full-pol; Raney **m-χ** for hybrid-pol) separates volume scattering (ice) from double-bounce (rock).
- **L/S dual-frequency differential** is the only available *depth* discriminator: volume-like at L (~24 cm, penetrates meters) but surface-like at S (~12 cm, shallower) ⇒ *buried*, not surface roughness.
- **Thermal gate (<110 K)**: ice is not stable warmer — a free physics veto.
- **Geomorphology gate** (lobate rim, low interior slope): an *independent, non-radar* evidence axis.

## Governing architectural philosophy

**Sequential evidence gating with forward uncertainty propagation.** (Earlier metaplan phrasing: "…with scale-aware buffering." The converged phrasing above is authoritative.)

- Keep independent evidence axes — polarimetry, dual-frequency depth, geomorphology, thermal — **separate**, and combine them **late**.
- Every stage emits an **uncertainty layer** that propagates downstream (detection confidence → site risk → traverse margin → volume error bar).
- Outputs are **continuous confidence surfaces and bounded envelopes**, never binary masks or single "true" numbers.

## Difficulty hierarchy (where the evaluation points are)

1. **HARDEST — Ice detection (PRISM-Detect).** The named open problem; the ice-vs-rock ambiguity is physical and there is **no ground truth** for this crater. Honest output: *"ice-consistent, rock-actively-rejected, with confidence X,"* never *"ice confirmed."*
2. **HARD & ILL-POSED — Ice volume (PRISM-Volume).** Non-unique inversion (porosity, ice fraction, roughness, depth all trade off). Honest output: a **bounded envelope**, never a single number.
3. **INTEGRATION + ONE INNOVATION — Terrain/landing (PRISM-Hazard + PRISM-Site).** Mostly known CV/DEM/MCDM work; the one genuinely non-obvious idea is **descent-plume contamination exclusion**.
4. **MOSTLY SOLVED — Traverse (PRISM-Traverse).** The chance-constrained planner is published (Lamarre); PRISM's contribution is the **thermal-death constraint + dwell-time output**, not the planner.

**Effort implication:** judging payoff is front-loaded on detection and volume honesty. Traverse and terrain are integration hours, not innovation budget. The **PRISM-World + PRISM-RL** layer is the accepted headline *differentiator*.

## What the evaluation criteria actually reward

| Criterion | Superficial reading | What actually scores |
|---|---|---|
| Scientific robustness of detection | "Apply CPR/DOP" | Actively rejecting the rock false-positive with independent evidence; honest confidence |
| Accuracy & clarity | Pretty maps | Inspectable intermediate evidence layers |
| Landing-site feasibility | A flat spot | Power/comms realism + not destroying the ice on landing; a region, not a pixel |
| Traverse efficiency & safety | Shortest path | Power **and** thermal-survival budgeting; return-to-sun |
| Innovation | Buzzwords | A non-obvious combination a single LLM pass wouldn't produce |
| Clarity | Slides | A coherent pipeline where each output feeds the next |

## Scope honesty (state explicitly in any output)

- **Built on real supplied data:** PRISM-Detect confidence map + PRISM-Volume envelope + static hazard. **The centerpiece.**
- **Demonstrated on assumed / auxiliary inputs:** PRISM-Site and PRISM-Traverse (illumination model, plume radius, interior DEM, rover power/thermal params).
- **Future / production vision (NOT claimed as built):** hemisphere-scale PSR + doubly-shadowed-crater identification (secondary-illumination ray-casting), onboard reactive replanning, in-situ dielectric validation, multi-crater ISRU ranking.

## Stakeholders

ISRO (primary — mission planning, ISRU siting), the broader lunar-exploration community (NASA/Artemis-adjacent, commercial landers), and the hackathon evaluation panel (domain judges who will probe citations and claimed-vs-implemented techniques in Q&A).

## One-line identity

> *"Every other team will hand you a path. We hand you a rover that has already survived this crater ten thousand times in simulation before it ever moves."*

This is the project's headline pitch line, earned by the PRISM-World + PRISM-RL layer, and is true only when paired with the honest simulated-vs-measured caveat.
