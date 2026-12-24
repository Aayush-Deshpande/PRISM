# 05 — Implementation Summary (consolidated read-through)

Single-page reference for building the PPT. Built after 01–04 were finalized.

## The problem, in one line
Given DFSAR data of one given doubly-shadowed lunar south-polar crater, produce defensible evidence of subsurface ice and how much, plus a realistic solar-rover plan to reach it — where unambiguous ice detection is the explicitly-unsolved crux.

## Difficulty hierarchy (where the points are)
1. **Ice detection** (hardest, most-judged; physical rock-vs-ice degeneracy, no ground truth).
2. **Ice volume** (ill-posed inversion; honesty = a bounded envelope).
3. **Terrain/landing** (integration work + one real idea: plume exclusion).
4. **Traverse** (algorithmically solved; contribution is the thermal-death constraint).

## The converged pipeline (one name per sub-problem)
| Method | Rejects (obvious approach) | Core reason it's right | Output |
|---|---|---|---|
| **PRISM-Detect** | CPR>1 & DOP<0.13 binary mask | Breaks the CBOE-vs-double-bounce degeneracy via decomposition + adds depth via L/S differential + independent gates | `ice_confidence.tif` (0–1) + depth class |
| **PRISM-Hazard** | DEM slope + OHRC boulders only | Continuous hazard across light/dark using DFSAR roughness on the dark floor + Golombek extrapolation | `hazard_cost.tif` + uncertainty |
| **PRISM-Site** | weighted-sum best pixel | Region-level MCDM + **descent-plume exclusion** + traverse-feasibility coupling | `landing_candidates.geojson` |
| **PRISM-Traverse** | shortest-path A* | Power **and** thermal-survival budgeting; dwell-time output | `route.geojson` + `dwell_time.json` |
| **PRISM-Volume** | fixed-ε two-layer inversion | Depth-graded baseline (no compaction-as-ice overestimate) + rock subtraction + bracketed envelope | `ice_volume_envelope.json` (P5/P50/P95) |
| **PRISM-World + PRISM-RL** | terrain as a static raster costed once / an open-loop A* path executed blind | Builds a queryable simulated twin (terrain mesh + ray-traced solar irradiance + thermal field) and trains a PPO agent (stable-baselines3) warm-started from PRISM-Traverse's A* route across a procedural curriculum; agent makes timing/slip/stability decisions A* can't, with checkpoint-based replanning, real-time anomaly detection, and a hard anti-toppling stability constraint (action-masking safety layer on PPO), validated head-to-head against the A* baseline | trained policy + training/reward curves + ≥1 head-to-head simulated stress-test where the RL run survives a hazard the open-loop A* execution does not |

## Pipeline coupling (not just sequence)
Detect's high-confidence ice → Site's plume buffers + Volume's integration mask. Hazard → Site scoring + Traverse routing. **Site ⇄ Traverse feedback loop** (site not final until a feasible route exists). Uncertainty propagates Detect → Site → Traverse → Volume. **PRISM-World** then consumes PRISM-Hazard's cost/boulder-density priors + the crater's geometry/latitude (for the irradiance model) + PRISM-Traverse's thermal/battery physics (reused, not duplicated) to build the digital twin; **PRISM-RL** trains inside PRISM-World, warm-started from PRISM-Traverse's route, and produces the A*-vs-RL comparative survival result.

## Scope honesty (say this on a slide)
- **Built on real supplied data:** PRISM-Detect confidence map + PRISM-Volume envelope (+ static hazard). These are the centerpiece.
- **Demonstrated on assumed/auxiliary inputs:** Site, Traverse (illumination model, plume radius, interior DEM, rover params).
- **Future/production vision:** hemisphere PSR identification, onboard replanning, in-situ dielectric validation.

## Design decisions locked in (from 04-Design-Decisions)
1. **D1:** PRISM-Detect's full-pol decomposition + L/S differential is the accepted method; a one-time data check at build start picks the implementation branch (full-pol → Yamaguchi; hybrid → m-χ; single-band → fallback).
2. **D2:** OHRC/DEM-based stages degrade gracefully to DFSAR-only forms if those inputs aren't supplied — accepted conditional handling.
3. **D3:** volume is reported as a 95% envelope (the correct form for an inverse problem) — a strength, not a hedge.
4. **D4:** doubly-shadowed identification is scoped to the given crater; hemisphere-scale identification is the production extension.
5. **D5:** PRISM-Traverse openly builds on the Lamarre chance-constrained backbone; the contribution is the thermal-death constraint + dwell-time output.
6. **D6:** PRISM-World + PRISM-RL is accepted as a central differentiator; choose the build tier (1/2/3) before the deck and label it honestly.

## Citation discipline
Cite only List A of `08/Verified-Reference-List.md`. Do not re-introduce the fabricated accuracy figures or the unmatched Virupakshappa citation documented there — those are false facts, not unproven ideas.

## Differentiation standing (post-convergence + RL)
The pipeline is distinguishable from a one-prompt LLM answer in design: the descent-plume exclusion, the depth-graded volume correction, the L/S differential, and especially the PRISM-World + PRISM-RL adaptive layer (a trained-in-simulation agent that out-survives open-loop A*) are genuine differentiators. Strongest deck line: *"Every other team will hand you a path. We hand you a rover that has already survived this crater ten thousand times in simulation before it ever moves."*
