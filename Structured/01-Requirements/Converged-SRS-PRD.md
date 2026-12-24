# Converged SRS / PRD (Step 3)

**Status:** Authoritative requirements. Supersedes the TRCM/TMPGI/SUHM/KSD\*L/DGMGI-based SRS. Requirements trace to the converged pipeline in `04/Converged-Methodology.md` and the design in `05/Converged-Solution-Design.md`.

## Product overview
**PRISM** ingests Chandrayaan-2 DFSAR (L+S, full/hybrid-pol) and OHRC data and outputs: an ice-confidence map, a ranked safe landing-ellipse set, a survivable rover traverse with maximum safe dwell time, and a bounded subsurface-ice-volume estimate — for one doubly-shadowed crater in the lunar south polar region.

## Architectural principle
**Sequential evidence gating with forward uncertainty propagation.** Independent evidence axes (polarimetry, dual-frequency depth, geomorphology, thermal) are kept separate and combined late; every stage emits an uncertainty layer that propagates downstream. (This principle is retained from the metaplan SRS; the module names it referenced are replaced by the PRISM-* methods.)

## Functional requirements (traced)

| ID | Requirement | Traces to |
|----|-------------|-----------|
| FR-1 | Compute a polarimetric decomposition (m-χ for hybrid-pol, Yamaguchi/Cloude-Pottier for full-pol) from DFSAR; CPR>1/DOP<0.13 used only as candidate pre-filter. | PRISM-Detect (04 §A) |
| FR-2 | Apply L/S dual-frequency differential to separate buried volume scatter from surface roughness. | PRISM-Detect (04 §A.1) |
| FR-3 | Gate detections by interior morphology (lobate-rim/low-slope) and surface temperature <110 K. | PRISM-Detect (04 §A.2–A.3) |
| FR-4 | Output a continuous Ice Confidence Surface with depth class, not a binary mask. | PRISM-Detect output |
| FR-5 | Build a Hazard Cost Surface fusing OHRC stereo DEM + CNN boulders (sunlit), SS-SFS (secondary-lit), and DFSAR-derived roughness (dark PSR floor). | PRISM-Hazard (04 §B) |
| FR-6 | Predict sub-resolution boulder hazard via Golombek size-frequency power-law in unobservable shadow. | PRISM-Hazard (04 §B.2) |
| FR-7 | Rank landing ellipses by WoE prior + TOPSIS MCDM over terrain/power/ice-proximity, evaluated as buffered areas. | PRISM-Site (04 §B) |
| FR-8 | Enforce a hard descent-plume contamination exclusion buffer around high-confidence ice. | PRISM-Site (04 §B.1) |
| FR-9 | Do not finalize a landing site until PRISM-Traverse confirms a feasible route. | PRISM-Site ↔ PRISM-Traverse coupling |
| FR-10 | Plan traverse via chance-constrained spatio-temporal planning (Lamarre) with explicit battery SoC + component-temperature constraints. | PRISM-Traverse (04 §C) |
| FR-11 | Use hierarchical 2D-A*-then-1D-spline thermal integration; output maximum safe dwell time and escape paths. | PRISM-Traverse (04 §C.2–C.3) |
| FR-12 | Estimate ice volume by depth-graded, rock-corrected dielectric inversion (Maxwell-Garnett), reported as a 95% envelope. | PRISM-Volume (04 §D) |
| FR-13 | Propagate uncertainty across all stages (detection → site → traverse → volume). | Integration contract (05) |

## Non-functional requirements
- **NFR-1 (citation integrity):** every quantitative claim in outputs/PPT cites only List A of `08/Verified-Reference-List.md`; List B/C claims labelled `[proposed]`/`[unverified]`.
- **NFR-2 (runtime):** detection/hazard/volume stages must run on the supplied data cut within hackathon time on a single GPU/CPU workstation.
- **NFR-3 (defensibility):** each stage must expose the intermediate map so a judge can inspect the evidence, not just the final answer.

## Out of scope / open requirements (flagged, not hidden)
- Bekker terramechanics coefficients for the site are unmeasured — slope-energy cost is `[proposed]`.
- The "47% of Faustini interior" and similar figures are removed pending verification (see 08 List C).
