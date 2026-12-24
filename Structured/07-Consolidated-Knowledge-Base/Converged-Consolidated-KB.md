# Converged Consolidated Knowledge Base (Step 3)

**Status:** True single-source consolidation of the *converged* project — reflects all sub-problems and the citation cleanup, not just one of the three original lines. Supersedes the LITER-only master KB.

## 1. Problem
Detect/characterize subsurface ice in a doubly-shadowed lunar south-polar crater from Chandrayaan-2 DFSAR + OHRC; translate to a safe landing site, a survivable rover traverse, and a bounded ice-volume estimate. (Full statement: `00-Overview/Problem-Statement.md`.)

## 2. Why the naive approach fails (per sub-problem)
- **Ice detection:** CPR>1/DOP<0.13 alone confuses rough rock with ice (roughness false positive); single-band ignores depth. (`02`)
- **Terrain/landing:** coarse DEMs miss sub-metre boulders; OHRC is blind on dark floors; static "best pixel" ignores power-time dynamics and traverse feasibility. (`02`)
- **Traverse:** static A* is energy/thermal-agnostic — routes a solar rover to power/thermal death in shadow. (`02`)
- **Volume:** constant-dielectric two-layer inversion is non-unique and misreads depth compaction as ice → gross overestimate. (`02`)

## 3. Converged methods (one per sub-problem — full detail in `04`)
- **PRISM-Detect** — polarimetric decomposition (m-χ/Yamaguchi) + L/S dual-frequency differential + geomorphology gate + <110 K thermal gate + albedo tie-break → **Ice Confidence Surface**.
- **PRISM-Hazard** — OHRC stereo DEM + CNN boulders + SS-SFS + DFSAR-roughness for dark floors + Golombek sub-resolution extrapolation → **Hazard Cost Surface**.
- **PRISM-Site** — WoE prior + TOPSIS MCDM, buffered-area scoring, **descent-plume exclusion**, traverse-feasibility coupling → **Ranked Landing Ellipse Set**.
- **PRISM-Traverse** — chance-constrained spatio-temporal planning (Lamarre) + battery + component-temperature constraints + 2D→1D-spline thermal integration → **Route + Max-Dwell-Time**.
- **PRISM-Volume** — depth-graded, rock-corrected Maxwell-Garnett dielectric inversion + Monte Carlo → **Ice-Volume Envelope (95%)**.

## 4. Merge provenance (what came from where)
Each converged method is a deliberate merge across the three retired families; the per-merge reasoning is in `04`. Summary of the non-obvious merges that add value:
- Thermal gate (LITER) → PRISM-Detect.
- L/S differential (Hackathon) + geomorphology gate (Metaplan) → PRISM-Detect.
- Eyes-in-the-dark radar roughness (LITER) + Golombek (LITER) → PRISM-Hazard.
- Descent-plume exclusion (LITER, unique) + buffered MCDM (Metaplan/Hackathon) → PRISM-Site.
- Thermal-state + spline reduction + max-dwell (LITER/Metaplan) on Lamarre primary (Hackathon/verified) → PRISM-Traverse.
- Depth-graded compaction correction (Metaplan) + rock subtraction (Hackathon) + Monte Carlo envelope (LITER) → PRISM-Volume.

## 5. Citation status
Cite only `08/Verified-Reference-List.md` List A (O'Brien V1, Sahu V2/V3, Sinha V4, Li V5, Lamarre V6/V7, Fa V8, Kumar V9, Peña-Asensio V10, Hayne V11, Cao V12, Bhiravarasu V13, Raney V14). Fabricated numbers (78%/22% FPR, AP 0.72, etc.) and the Virupakshappa citation are deleted. List C remains unverified.

## 6. Standing
The converged pipeline is distinguishable from a first-pass LLM answer: the descent-plume exclusion, the depth-graded volume correction, the L/S differential, the eyes-in-the-dark radar roughness, and the **PRISM-World + PRISM-RL adaptive-intelligence layer** are accepted differentiators. The headline build deliverables are the real detection map / volume envelope on the supplied crater plus the PRISM-RL A*-vs-RL comparative-survival demo.
