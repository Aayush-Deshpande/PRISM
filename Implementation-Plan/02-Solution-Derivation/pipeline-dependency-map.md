# Pipeline Dependency Map (actual interfaces, not sequence)

This is the real data-flow coupling, with the exact artifact handed off at each edge. It matches the data contract in `05-Solution-Proposals-and-Design/Converged-Solution-Design.md`.

## Artifacts (the shared "contract")
- **Ice Confidence Surface** — `ice_confidence.tif` (float 0–1) + `depth_class.tif` {shallow/deep} — produced by PRISM-Detect.
- **Hazard Cost Surface** — `hazard_cost.tif` + `hazard_uncertainty.tif` — produced by PRISM-Hazard.
- **Ranked Landing Ellipse Set** — `landing_candidates.geojson` — produced by PRISM-Site.
- **Route + Max-Dwell** — `route.geojson` + `dwell_time.json` — produced by PRISM-Traverse.
- **Ice-Volume Envelope** — `ice_volume_envelope.json` (P5/P50/P95) — produced by PRISM-Volume.
- **Terrain Digital Twin + Irradiance/Thermal Field** — simulated PRISM-World environment (terrain mesh + time-varying ray-traced shadow map + thermal field) — produced by PRISM-World.
- **Trained Adaptive Policy + Comparative Survival Result** — trained PPO policy + training/reward curves + ≥1 head-to-head A*-vs-RL simulated stress-test — produced by PRISM-RL.

## Edges (what actually depends on what)
1. **PRISM-Detect → PRISM-Site.** The *high-confidence connected components* of `ice_confidence.tif` are the centers of the descent-plume exclusion buffers and the proximity target for scoring. Without the confidence surface, Site has no target to be near or to protect.
2. **PRISM-Detect → PRISM-Volume.** Volume integrates **only** over high-confidence components of `ice_confidence.tif`. Detection confidence directly bounds which pixels enter the volume sum — a looser detector inflates the volume.
3. **PRISM-Hazard → PRISM-Site.** Ellipses are scored on `hazard_cost.tif`; `hazard_uncertainty.tif` (high in dark/radar-inferred regions) down-weights risky cells.
4. **PRISM-Hazard → PRISM-Traverse.** The same cost surface is the routing substrate.
5. **PRISM-Site ⇄ PRISM-Traverse (feedback loop, not a forward pass).** Site proposes a ranked ellipse; Traverse attempts a power/thermal-feasible route from it to the ice; if none exists, that ellipse is rejected and the next candidate is tried. The site is **not finalized** until a feasible route returns. *This loop is the fix for the original audit's "subsystems disconnected" finding.*
6. **Uncertainty propagation (cross-cutting).** Confidence/uncertainty flows forward: detection confidence → site risk weighting → traverse risk margin → volume error bar. A low-confidence ice pixel must not anchor a landing buffer or inflate the volume envelope.
7. **PRISM-Hazard + PRISM-Traverse → PRISM-World.** PRISM-World consumes PRISM-Hazard's cost/boulder-density priors and PRISM-Traverse's thermal/battery physics (reused, not duplicated), plus the crater's known geometry/latitude for the solar irradiance model, to build the simulated terrain digital twin and time-varying shadow/thermal field.
8. **PRISM-World + PRISM-Traverse → PRISM-RL.** PRISM-RL consumes PRISM-World as its training environment and PRISM-Traverse's A* route as warm-start/reference trajectory; it produces a trained policy, training/reward curves, and ≥1 head-to-head simulated scenario where the RL-adapted run survives a hazard the literal open-loop A* execution does not.

## One-line flow
PRISM-Detect → (Site target + plume buffers, Volume integration mask); PRISM-Hazard → (Site scoring substrate, Traverse routing substrate); PRISM-Site ⇄ PRISM-Traverse (feasibility loop) → final site + route + dwell; PRISM-Volume → ice envelope over Detect's high-confidence mask; (PRISM-Hazard + PRISM-Traverse) → PRISM-World twin → PRISM-RL trained agent → A*-vs-RL comparative survival result.

## Conditional input handling (accepted design)
PRISM-Detect's geomorphology gate and PRISM-Hazard's optical stages use OHRC/DEM of the crater where available. If the supplied sample is **DFSAR-only**, those stages degrade gracefully to radar-only forms — accepted conditional handling, see `04-Design-Decisions.md` D2.
