# 04 — Methodology and Synthesis

The technical heart of the project: how raw Chandrayaan-2 data becomes ice detections, landing sites, traverse plans, and volume estimates. These documents synthesize the literature into concrete, named hybrid methods and end-to-end pipelines.

## Contents

| Document | Source file | Description |
|----------|-------------|-------------|
| `Hybrid-Methodology-Pipeline.md` | `hackathon_submission.md` | Full 5-step submission: Step 1 problem decomposition; Step 2 literature search (22 references in tables); Step 3 synthesis into six named hybrid methods — **SICMM** (Secondary-Illumination-Constrained Morphological Masking), **DF-PDP-ACV** (Dual-Frequency Polarimetric Depth Profiling with Albedo Cross-Validation), **MS-PHS** (Multi-Scale Photogrammetric Hazard Synthesis), **BF-MCO** (Bayesian-Fuzzy Multi-Criteria Optimization), **CC-ST-DWA** (Chance-Constrained Spatio-Temporal DWA), **MM-DI** (Multi-Mechanism Dielectric Inversion); Step 4 integrated pipeline with interfaces/dependencies; Step 5 defensibility check; and an Executive Summary. Each hybrid method includes mechanism, why-it's-non-obvious, failure mode fixed, and a judge's Q&A. |
| `Architectural-Framework.md` | `Lunar Ice Detection Research Metaplan.md` | "Advanced Architectural Framework for Subsurface Ice Characterization and Traverse Optimization." Step 1 decompose (6 sub-problems with failure modes), Step 2 literature search (per-sub-problem paper tables), Step 3 synthesis into named hybrids — **TRCM** (Thermo-Radiometric Ray-Cast Masking), **TMPGI** (Tri-Modal Polarimetric-Geomorphic Inversion), **SUHM** (Spatiotemporal Utility & Hazard Mapping), **KSD\*L** (Kinodynamic Solar-D\* Lite), **DGMGI** (Depth-Graded Maxwell-Garnett Inversion). |
| `Expanded-Knowledge-Base.md` | `deep-research-report (1).md` | "Expanded Knowledge Base: Chandrayaan-2 Lunar South Pole Mission." Source-grounded detail for each subsystem — ice detection via DFSAR polarimetry & imaging, terrain & landing-site assessment, rover traverse optimization, ice volume estimation, and the integration pipeline — each with Mechanism, Edge Cases, Quantitative Criteria/Values, and Differentiation. |
| `Source-Grounded-Synthesis.md` | `perplexoty2.md` | An expanded synthesis built strictly from sources already surfaced (Chandrayaan-2 DFSAR performance paper, 2022 DFSAR polarimetric analysis, 2026 Nature/npj doubly-shadowed-crater result, 2025 Mini-RF PM4W paper, ISRO DFSAR pages, ESA POLINSAR material). Covers ice detection, terrain/landing site, traverse optimization, ice volume estimation, the integration pipeline, and "why this is harder to copy," with inline source links. |

## Notes
- These four documents present **alternative and overlapping** methodologies (different named method sets: SICMM/… vs. TRCM/…). They are complementary explorations and are all preserved.
- The hybrid method names defined here are referenced by the requirements document in `01-Requirements/SRS-and-PRD.md` (e.g., TRCM as Module 1).
- Step-1 decomposition and Step-2 literature content embedded in these files overlaps with `02-Problem-Decomposition/` and `03-Literature-Review/`; this overlap is intentional and retained.
