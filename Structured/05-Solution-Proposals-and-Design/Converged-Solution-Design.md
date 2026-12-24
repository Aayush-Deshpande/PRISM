# Converged Solution Design (Step 3)

**Status:** Authoritative system design. Supersedes the SHADOW-HOPPER / SHADOW-SAFE / Project LITER / SVRTA / L-SIDCS proposal lines. It consumes the converged methods from `04/Converged-Methodology.md` **by name** (PRISM-Detect, PRISM-Hazard, PRISM-Site, PRISM-Traverse, PRISM-Volume) with no independently-described modules and no renamed confidence maps.

## System name
**PRISM** — *Polarimetric-Radiometric Ice & Site Mapper* — a single end-to-end pipeline from Chandrayaan-2 DFSAR + OHRC to a mission product (ice map → safe landing site → survivable traverse → ice volume).

## Architecture (5 stages, single data contract)

| Stage | Method (from folder 04) | Consumes | Produces (exact artifact name) |
|-------|--------------------------|----------|--------------------------------|
| 1 | **PRISM-Detect** | DFSAR full/hybrid-pol L+S, OHRC, thermal model | **Ice Confidence Surface** (0–1 per pixel) + depth class {Shallow, Deep} |
| 2 | **PRISM-Hazard** | OHRC stereo, DFSAR backscatter, SS-SFS | **Hazard Cost Surface** (+ shadow-region uncertainty) |
| 3 | **PRISM-Site** | Ice Confidence Surface, Hazard Cost Surface, illumination time-series | **Ranked Landing Ellipse Set** (with plume clearance) |
| 4 | **PRISM-Traverse** | Hazard Cost Surface, chosen ellipse, thermal/power model | **Route + Max-Dwell-Time** + escape paths |
| 5 | **PRISM-Volume** | Ice Confidence Surface (high-confidence components) | **Ice-Volume Envelope** (95% range, m³) |

## Explicit integration contract (resolves the old disconnect)
- PRISM-Site's **plume exclusion** is computed directly from PRISM-Detect's **Ice Confidence Surface** (high-confidence components define the buffer centers). No separately-defined ice map.
- PRISM-Site does **not** finalize a site until PRISM-Traverse returns a power- and thermal-feasible route from that ellipse to the ice target. Feasibility feedback loop is part of the design, not an afterthought.
- PRISM-Volume integrates **only** over PRISM-Detect's high-confidence connected components, to the L-band penetration depth (≤5 m), with the PRISM-Volume depth-graded baseline subtracted. The volume is never computed over the whole crater floor.
- Every stage emits a **confidence/uncertainty layer**, and these propagate forward (detection confidence → site risk → traverse risk → volume error bar). This is the "uncertainty propagation" the folder-02 decomposition demanded and the old proposals lacked.

## What was retired from the old proposal lines (and why)
- **SHADOW-HOPPER / SHADOW-SAFE branding, "Falsification Engine," "Lazarus Dive," SVRTA, L-SIDCS** — retired as *names*. Their genuinely valuable mechanisms were not discarded; they were merged into the PRISM-* methods (thermal gate → PRISM-Detect; plume exclusion + Golombek + eyes-in-the-dark → PRISM-Hazard/PRISM-Site; 4D thermal + spline + max-dwell → PRISM-Traverse; Monte Carlo envelope → PRISM-Volume). See folder 04 for the per-merge rationale.
- This removes the "three answers to one question" problem flagged in the audit: there is now one system name and one method name per sub-problem.

## Demonstrability for the 30-hour build
- PRISM-Detect, PRISM-Hazard, PRISM-Volume are computable on the supplied DFSAR/OHRC cut with Python (numpy/rasterio/scikit-image) — these are the demo-able deliverables.
- PRISM-Traverse uses the published Lamarre formulation (V6) which has open implementations to adapt.
- The plume-exclusion constraint and depth-graded baseline are ~15-line additions that produce visible, defensible differences in the output map — the highest-value-per-effort differentiators.
