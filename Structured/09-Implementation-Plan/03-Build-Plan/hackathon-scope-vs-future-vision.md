# Hackathon Scope vs. Future / Full-Mission Vision

An explicit split. Judges respect a clear "this is what we built in 30 hours / this is the production vision" distinction; blurring them invites the "did you actually do this?" question.

## Buildable in 30 hours on the supplied DFSAR cut (the demo spine — real data, real output)
- **PRISM-Detect core:** polarimetric decomposition + CPR/DOP + (if dual-band) L/S differential + thermal/geomorphology gating → a real Ice Confidence Surface on the supplied crater. **This is the centerpiece and gets the most effort (it's the hardest, most-judged sub-problem).**
- **PRISM-Volume envelope:** dielectric inversion → P5/P50/P95 ice-volume range over the high-confidence mask, with the depth-graded caveat. Real numbers from real data, honestly bounded.
- **PRISM-Hazard (static part):** slope/roughness from whatever DEM/imagery is provided + DFSAR-roughness proxy on the floor.

## Buildable but partly assumed / simulated (state this honestly)
- **PRISM-Site:** needs an illumination model (compute from DEM or simulate) and uses an assumed plume radius. The MCDM + plume-exclusion logic is real; some inputs are parameterized.
- **PRISM-Traverse:** needs an interior DEM that may be partly synthetic; rover power/thermal/Bekker parameters are assumed. Demonstrates the power/thermal logic and dwell-time output on plausible parameters.

## Production / full-mission vision (explicitly NOT claimed as built)
- Hemisphere-scale PSR + doubly-shadowed-crater identification (secondary-illumination ray-casting) — the given crater makes this unnecessary for the hackathon.
- Onboard D*-Lite reactive replanning during the live traverse.
- In-situ dielectric validation (lander instrument) to close the volume non-uniqueness.
- Multi-crater ISRU site ranking across the south pole.

## One-line framing for the deck
"On the supplied DFSAR crater we produced an ice-confidence map and a bounded ice-volume estimate (real outputs); the landing-site, traverse, and full-pole identification layers are demonstrated on assumed/auxiliary inputs and scale to the production mission."
