# 07 — Document Provenance Map

> Canonical evidence map. Defers to the source repository on any conflict. See `README.md` for update policy.
>
> **Purpose.** The Knowledge Graph (`02`) explains *how* concepts relate. This document explains *where* every important concept originates, so any technical statement destined for a slide, an architecture discussion, an implementation, documentation, a judge response, or a review can be traced to its authoritative source **without searching the repository**.
>
> **How to read an entry.** *Primary Source(s)* = highest-precedence definition. *Supporting* = justifies/refines/implements/exemplifies. *Confidence* = documentation maturity/consistency only (★★★★★ = defined consistently in multiple current docs; ★★★★☆ = defined clearly but with minor drift/gaps; ★★★☆☆ = present but inconsistent, historical, or partly unverified) — **never** a statement of technical correctness. *Status* = Current / Deprecated / Historical / Future Vision / Experimental.
>
> **Path key.** `00`–`09` = `Structured/` folders; `Stages/` = build guide; `IP/` = `Implementation-Plan/` (mirrored at `Structured/09-Implementation-Plan/`).

---

## MISSION & PROBLEM LAYER

### Concept: The PRISM Mission / Problem Statement (PS 8)
- **Purpose:** Detect/characterize subsurface ice in a given doubly-shadowed south-polar crater from Chandrayaan-2 DFSAR+OHRC; propose landing site, rover traverse, and ice-volume estimate.
- **Primary Sources:** `00-Overview/Problem-Statement.md` (official wording).
- **Supporting:** `07-Consolidated-KB/Master-Chronological-Knowledge-Base.md` (Stage 1); `Stages/Stage-0`; reproduced intro of `05/Comprehensive-Solution-KB.md`.
- **Related Design Decisions:** D4 (crater given → identification scoped out).
- **Related Requirements:** the whole `01/Converged-SRS-PRD.md` product overview.
- **Related Components:** all five stages map to the five PS deliverables (see `03 §cross-reference`).
- **Implementation References:** `Stages/00-Master-Index` (deliverable→stage table).
- **Historical Evolution:** stable; unchanged since project start.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** The `.pptx` at repo root is the actual submission format (an *idea submission*).

### Concept: The CPR/DOP "Trap" & Reframing
- **Purpose:** Recognize that CPR>1 & DOP<0.13 is the PS's own unsolved "key challenge," not the answer.
- **Primary Sources:** `IP/01-Mental-Model.md §1a`; `Stages/Stage-0`.
- **Supporting:** `02/Decomposition-and-Failure-Modes.md §1.2`; `00/Problem-Statement.md` (lists the criterion under "Expected Workflows").
- **Related Components:** PRISM-Detect.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** Treat as the single most important framing insight; every detection artifact should reflect it.

### Concept: Governing Philosophy — Sequential Evidence Gating + Forward Uncertainty Propagation
- **Purpose:** Keep evidence axes independent, fuse late, propagate uncertainty, output continuous/bounded results.
- **Primary Sources:** `01/Converged-SRS-PRD.md` (Architectural principle).
- **Supporting:** `05/Converged-Solution-Design.md` (integration contract); `pipeline-dependency-map.md` (edge 6).
- **Historical Evolution:** metaplan phrasing "Sequential Evidence Gating with **Scale-Aware Buffering**" (`01/SRS-and-PRD.md`) → converged "with **Forward Uncertainty Propagation**."
- **Confidence:** ★★★★★  **Status:** Current (metaplan phrasing Historical)

---

## SYSTEM & ARCHITECTURE LAYER

### Concept: PRISM (system name + 5-stage pipeline)
- **Purpose:** The single end-to-end system: Detect → Hazard → Site ⇄ Traverse → Volume, + World/RL overlay.
- **Primary Sources:** `05/Converged-Solution-Design.md`; `04/Converged-Methodology.md`.
- **Supporting:** `07/Converged-Consolidated-KB.md`; `Stages/00-Master-Index`; `IP/05-Implementation-Summary.md`.
- **Related Requirements:** FR-1…FR-13.
- **Historical Evolution:** SHADOW-HOPPER → SHADOW-SAFE → Project LITER → (SVRTA, L-SIDCS PDRs) → **PRISM** → PRISM + PRISM-RL v2.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** "PRISM" = *Polarimetric-Radiometric Ice & Site Mapper*.

### Concept: The Data Contract (shared artifacts)
- **Purpose:** Fixed artifact names/types handed between stages.
- **Primary Sources:** `05/Converged-Solution-Design.md` (stage table); `IP/02-Solution-Derivation/pipeline-dependency-map.md`.
- **Supporting:** `Stages/00-Master-Index` (artifact table); each `Stages/Stage-*` I/O sections.
- **Related Components:** all.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** Artifact names are authoritative vocabulary — use them verbatim (`ice_confidence.tif`, `ice_volume_envelope.json`, etc.).

### Concept: Site ⇄ Traverse Feasibility Loop
- **Purpose:** A landing site is not finalized until a power/thermal-feasible route exists.
- **Primary Sources:** `04/Converged-Methodology.md §B`; `pipeline-dependency-map.md` (edge 5).
- **Supporting:** `05/Converged-Solution-Design.md` (integration contract); `Stages/Stage-3` (Phase 6).
- **Related Requirements:** FR-9.
- **Related Components:** PRISM-Site, PRISM-Traverse.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** Explicitly the fix for the historical "subsystems disconnected" audit finding.

### Concept: Forward Uncertainty Propagation (as a mechanism)
- **Primary Sources:** `05/Converged-Solution-Design.md` (every stage emits uncertainty).
- **Supporting:** `pipeline-dependency-map.md` (edge 6); `02/Decomposition-Subproblems-Perplexity.md` (sub-problem 7, UQ).
- **Related Requirements:** FR-13, NFR-3.
- **Confidence:** ★★★★★  **Status:** Current

---

## DETECTION CONCEPTS (PRISM-Detect)

### Concept: CPR / DOP as Candidate Pre-Filter (not decision layer)
- **Primary Sources:** `04/Converged-Methodology.md §A`; `Stages/Stage-1` (Step 1).
- **Supporting:** `08/Verified-Reference-List.md` V4 (Sinha 2026 criterion); `02/Decomposition-and-Failure-Modes.md §1.2`.
- **Related Requirements:** FR-1.
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Ice-vs-Rock Degeneracy (CBOE vs. Double-Bounce)
- **Primary Sources:** `IP/01-Mental-Model.md §1b`; `Stages/Stage-1`.
- **Supporting:** `02/Decomposition-and-Failure-Modes.md §1.2`; `04/Architectural-Framework.md §2`.
- **Related Components:** PRISM-Detect, PRISM-Volume (rock subtraction).
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Polarimetric Decomposition (mode-dependent: Yamaguchi/Cloude-Pottier full-pol; m-χ hybrid)
- **Primary Sources:** `04/Converged-Methodology.md §A`; `Stages/Stage-1` (Step 2).
- **Supporting:** `08` V14 (Raney m-χ), V13 (Bhiravarasu); `06/Critical-Review-and-Fact-Check.md` (m-χ mode-dependency correction); `IP/03-Build-Plan/ice-detection-build.md`.
- **Related Design Decisions:** D1 (branch by product type at build start).
- **Related Requirements:** FR-1.
- **Historical Evolution:** TMPGI (m-χ/Stokes) [Metaplan] + LITER Cloude-Pottier "Falsification Engine" → converged mode-dependent decomposition. Key identity `Wv = 1 − m` surfaced in `Stages/Stage-1`.
- **Implementation References:** `IP/02-Solution-Derivation/ice-detection-derivation.md`; `IP/03-Build-Plan/ice-detection-build.md`.
- **Confidence:** ★★★★★  **Status:** Current
- **Notes:** Never present m-χ as universal — see `04_Open_Questions.md` R4.

### Concept: L/S Dual-Frequency Differential (depth discriminator)
- **Primary Sources:** `04/Converged-Methodology.md §A.1`; `Stages/Stage-1` (Step 3).
- **Supporting:** `04/Source-Grounded-Synthesis.md` (band-shift physics); `01/SRS-and-PRD.md` (cross-frequency gating).
- **Related Requirements:** FR-2.
- **Related Components:** PRISM-Detect, PRISM-Volume (rock subtraction), PRISM-Hazard (roughness).
- **Historical Evolution:** DF-PDP-ACV "roughness de-correlation" [Hackathon] → converged L/S differential.
- **Confidence:** ★★★★☆  **Status:** Current
- **Notes:** Depends on Assumption A2 (dual-band supplied); conditionally degrades (fallback in `03-Build-Plan/fallback-plans.md`).

### Concept: Thermal Gate (<110 K)
- **Primary Sources:** `04/Converged-Methodology.md §A.3`; `Stages/Stage-1` (Step 4).
- **Supporting:** `08` V11 (Hayne 2021 cold traps); `04/Architectural-Framework.md §1` (25 K vs 110 K).
- **Related Requirements:** FR-3.
- **Historical Evolution:** LITER "thermal gate" → converged.
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Geomorphology Gate (lobate rim / low slope, independent axis)
- **Primary Sources:** `04/Converged-Methodology.md §A.2`; `Stages/Stage-1` (Step 5).
- **Supporting:** `08` V4 (Sinha 2026 lobate-rim Faustini crater); `01/SRS-and-PRD.md` Module 2 (morphology gating, F2 crater).
- **Related Requirements:** FR-3.
- **Historical Evolution:** TMPGI geomorphology gate [Metaplan] → converged.
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** Depends on A2 (OHRC/DEM available).

### Concept: Ice Confidence Surface (continuous 0–1 output)
- **Primary Sources:** `04/Converged-Methodology.md §A output`; `05/Converged-Solution-Design.md`.
- **Supporting:** `Stages/Stage-1`; `pipeline-dependency-map.md`.
- **Related Requirements:** FR-4.
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Never binary; never "ice confirmed."

---

## HAZARD & LANDING CONCEPTS (PRISM-Hazard + PRISM-Site)

### Concept: "Eyes in the Dark" — DFSAR Roughness on the Dark Floor
- **Primary Sources:** `04/Converged-Methodology.md §B (PRISM-Hazard)`; `Stages/Stage-2` (Layer 4).
- **Supporting:** `01/SRS-and-PRD.md` Module 3 (radar-informed roughness / SERD); `04/Source-Grounded-Synthesis.md`.
- **Related Requirements:** FR-5.
- **Historical Evolution:** LITER "eyes in the dark" + Metaplan SUHM CPR-as-rock-density → converged.
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** Single biggest hazard-map robustness gain.

### Concept: Golombek Size-Frequency Extrapolation (sub-resolution boulders)
- **Primary Sources:** `04/Converged-Methodology.md §B.2`; `Stages/Stage-2` (Layer 2).
- **Supporting:** `06/Critical-Review-and-Fact-Check.md` (Golombek exposure point — must show the curve fit); `07/Master-Chronological-KB.md §5.4`.
- **Related Requirements:** FR-6.
- **Historical Evolution:** LITER Golombek (replaced Hackathon "geostatistical kriging").
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** Formula `N(>D)=k·exp(−q·D)` (`Stages/Stage-2`).

### Concept: Bekker Terramechanics (exponential slope cost)
- **Primary Sources:** `Stages/Stage-2` / `Stages/Stage-4`; `07/Master-Chronological-KB.md §5.5`.
- **Supporting:** `04/Converged-Methodology.md §C` (adopted as edge-cost refinement).
- **Related Components:** PRISM-Hazard, PRISM-Traverse, PRISM-World (slip model).
- **Confidence:** ★★★☆☆  **Status:** Current  **Notes:** Coefficients `[proposed]`/unmeasured (A5); slope-energy cost flagged in `01/Converged-SRS-PRD.md` out-of-scope.

### Concept: SS-SFS (secondary-lit shadow topography)
- **Primary Sources:** `04/Converged-Methodology.md §B`; `Stages/Stage-2` (Layer 3).
- **Supporting:** `08` V2 (Sahu 2025 SS-SFS).
- **Confidence:** ★★★★☆  **Status:** Current

### Concept: Descent-Plume Contamination Exclusion (the key landing innovation)
- **Primary Sources:** `04/Converged-Methodology.md §B (PRISM-Site).1`; `Stages/Stage-3` (Phase 2).
- **Supporting:** `06/Critical-Review-and-Fact-Check.md` (Fix 5, Apollo 12/Surveyor 3); `06/Converged-Pipeline-Review.md` (objection 3).
- **Related Requirements:** FR-8.
- **Historical Evolution:** LITER-unique → converged (unchanged).
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Radius is a parameterised buffer (A4); "single most differentiating element."

### Concept: WoE Prior + TOPSIS MCDM (region/ellipse ranking)
- **Primary Sources:** `04/Converged-Methodology.md §B (PRISM-Site)`; `Stages/Stage-3` (Phase 5).
- **Supporting:** `08` V12 (Cao WoE, 84%), V10 (Peña-Asensio TOPSIS — corrected from AHP/OWA).
- **Related Requirements:** FR-7.
- **Historical Evolution:** BF-MCO (WoE + Fuzzy Cognitive Map) [Hackathon] → FCM demoted (rested on unverified Wang 2023) → WoE+TOPSIS.
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** TOPSIS weights shown in `Stages/Stage-3` are illustrative, not from V10.

### Concept: Buffered/Region-Level Evaluation (not "best pixel")
- **Primary Sources:** `04/Converged-Methodology.md §B.2`; `01/SRS-and-PRD.md` Module 3.
- **Supporting:** `04/Source-Grounded-Synthesis.md` (PM4W 1500 m fuzzy buffer rationale).
- **Confidence:** ★★★★☆  **Status:** Current

---

## TRAVERSE CONCEPTS (PRISM-Traverse)

### Concept: Chance-Constrained Spatio-Temporal Planning (backbone)
- **Primary Sources:** `04/Converged-Methodology.md §C`; `Stages/Stage-4`.
- **Supporting:** `08` V6/V7 (Lamarre 2024/2023); `06/Converged-Pipeline-Review.md` (objection 5).
- **Related Requirements:** FR-10.
- **Related Design Decisions:** D5 (attributed to Lamarre; contribution is the thermal constraint + dwell).
- **Historical Evolution:** Hackathon CC-ST-DWA + Metaplan KSD\*L collapsed into Lamarre-backbone.
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Backbone is *published, not novel* — always attribute.

### Concept: Component-Temperature Death Constraint (thermal survival)
- **Primary Sources:** `04/Converged-Methodology.md §C.1`; `Stages/Stage-4` (Phase 3).
- **Supporting:** `IP/01-Mental-Model.md §1b` (thermal often binding before battery); `IP/02-Solution-Derivation/traverse-optimization-derivation.md`.
- **Related Requirements:** FR-10, FR-11.
- **Historical Evolution:** LITER 4D + Metaplan "thermal sprint" → converged constraint.
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Hierarchical 2D-A* → 1D-Spline Thermal Integration
- **Primary Sources:** `04/Converged-Methodology.md §C.2`; `Stages/Stage-4` (Phases 2–3).
- **Supporting:** `IP/03-Build-Plan/traverse-optimization-build.md` (avoids ~10^10-node 4D grid).
- **Related Requirements:** FR-11.
- **Historical Evolution:** LITER "Fix 4" → converged.
- **Confidence:** ★★★★☆  **Status:** Current

### Concept: Maximum Safe Dwell Time (output metric)
- **Primary Sources:** `04/Converged-Methodology.md §C.3`; `Stages/Stage-4` (Phase 4).
- **Supporting:** `IP/05-Implementation-Summary.md` (`dwell_time.json`).
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Onboard D*-Lite Reactive Replanning
- **Primary Sources:** `Stages/Stage-4` ("Real-World Operation"); `07/Master-Chronological-KB.md §5.3`.
- **Related Components:** PRISM-Traverse (production extension).
- **Confidence:** ★★★★☆  **Status:** Future Vision  **Notes:** Not built for hackathon; distinct from the global A* demo.

---

## VOLUME CONCEPTS (PRISM-Volume)

### Concept: Non-Unique Inversion → Bounded Envelope (P5/P50/P95)
- **Primary Sources:** `04/Converged-Methodology.md §D`; `Stages/Stage-5`.
- **Supporting:** `02/Decomposition-and-Failure-Modes.md §1.6`; `IP/02-Solution-Derivation/ice-volume-estimation-derivation.md`.
- **Related Requirements:** FR-12.
- **Related Design Decisions:** D3 (envelope is the correct form, not a hedge).
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Never a single number.

### Concept: Depth-Graded Compaction Baseline Subtraction (sharpest physics point)
- **Primary Sources:** `04/Converged-Methodology.md §D.1`; `Stages/Stage-5` (Stage 3).
- **Supporting:** `08` V8 (Fa 2011); `01/SRS-and-PRD.md` Module 5 (subtract dry-compaction dielectric shift).
- **Related Requirements:** FR-12.
- **Historical Evolution:** Metaplan DGMGI → converged ("non-negotiable merge").
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Profile is a stated assumption (A3/"F3").

### Concept: Rock-Volume Subtraction via L/S Differential
- **Primary Sources:** `04/Converged-Methodology.md §D.2`; `Stages/Stage-5` (Stage 4).
- **Historical Evolution:** Hackathon MM-DI → converged.
- **Confidence:** ★★★★☆  **Status:** Current

### Concept: Maxwell-Garnett vs. Bruggeman Bracketing + Monte-Carlo Envelope
- **Primary Sources:** `04/Converged-Methodology.md §D.3`; `Stages/Stage-5` (Stages 5–6).
- **Supporting:** `06/Critical-Review-and-Fact-Check.md` (Maxwell-Garnett exposure point — show the equation + end-members).
- **Confidence:** ★★★★☆  **Status:** Current

### Concept: Effective Dielectric Estimation from SAR (not assumed ε)
- **Primary Sources:** `Stages/Stage-5` (Stage 2); `08` V8 (Fa 2011).
- **Supporting:** ResearchGate 353969122 (direct ε from Mini-RF/DFSAR — supporting ref, `Stages/Stage-8`).
- **Confidence:** ★★★☆☆  **Status:** Current  **Notes:** Supporting ref is not List A; keep qualitative.

---

## ADAPTIVE-INTELLIGENCE CONCEPTS (PRISM-World + PRISM-RL)

### Concept: PRISM-World (terrain digital twin)
- **Primary Sources:** `IP/PRISM-RL-v2-Upgraded.md §1`; `Stages/Stage-6`.
- **Supporting:** `IP/05-Implementation-Summary.md`; `pipeline-dependency-map.md` (edges 7–8).
- **Related Design Decisions:** D6.
- **Historical Evolution:** Approach-2 "NASA Simulator" idea (`07 §2.2`) → scoped down in RL v1 → restored in RL v2.
- **Confidence:** ★★★★☆  **Status:** Future Vision / Experimental (idea submission)  **Notes:** Simulated + calibrated, not validated on this crater.

### Concept: PRISM-RL (PPO agent, warm-started, curriculum, action-masking safety)
- **Primary Sources:** `IP/PRISM-RL-v2-Upgraded.md §2, §5b`; `Stages/Stage-6`.
- **Supporting:** `06/Converged-Pipeline-Review.md` (accepted as differentiator); `IP/04-Design-Decisions.md` D6.
- **Related Components:** PRISM-Traverse (warm-start), PRISM-World (training env).
- **Historical Evolution:** RL "discussed, not recommended" in early KB (`05 README`, `07 §5.3`) → RL v1 local layer → **RL v2 central differentiator**.
- **Confidence:** ★★★★☆  **Status:** Future Vision / Experimental
- **Notes:** Anti-toppling = action-masking on PPO (legitimate technique). Never describe as flight-ready/deployed. Tier 1/2/3 delivery must be labeled.

### Concept: Checkpoint Replanning + Real-Time Anomaly Detection
- **Primary Sources:** `IP/PRISM-RL-v2-Upgraded.md §5b`; `Stages/Stage-6`.
- **Confidence:** ★★★★☆  **Status:** Future Vision / Experimental

---

## DATA & PROCESS CONCEPTS

### Concept: PDS4 Ingestion + Bounding-Box Download + Unified Grid
- **Primary Sources:** `Stages/Stage-7`; `07/Master-Chronological-KB.md §4.4–4.5`.
- **Supporting:** `05/Comprehensive-Solution-KB.md` (research insights / download strategy).
- **Related Components:** feeds all stages.
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** Prefer Level-3C (pre-computed CPR/DOP); read `.xml` first.

### Concept: DFSAR Instrument Capability (L+S, full-pol, ~3–5 m L penetration)
- **Primary Sources:** `00/Reference-DFSAR-Initial-Imaging-ISRO.md`; `08` V13 (Bhiravarasu 2021).
- **Supporting:** `04/Source-Grounded-Synthesis.md`; PDFs `2104.14259v1*.pdf`.
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** Cite V13 for performance only, NOT specific calibration coefficients (R3).

### Concept: Target Crater (Faustini sub-crater ≈87.2° S, 84.3° E)
- **Primary Sources:** `Stages/Stage-0`, `Stages/Stage-7`.
- **Supporting:** `08` V4 (Sinha 2026 — 1.1 km lobate-rim Faustini crater); `07/Master-Chronological-KB.md §4.4`.
- **Confidence:** ★★★☆☆  **Status:** Current  **Notes:** Tension with "crater is given / identification out of scope" (D4) — see `04_Open_Questions.md` C1/Q4.

---

## GOVERNANCE CONCEPTS

### Concept: Citation Discipline (List A / B / C)
- **Primary Sources:** `08/Verified-Reference-List.md`; `Stages/Stage-8`.
- **Supporting:** `06/Critical-Review-and-Fact-Check.md` (the fact-check that produced it); `IP/04-Design-Decisions.md` ("one hard line").
- **Related Requirements:** NFR-1.
- **Confidence:** ★★★★★  **Status:** Current  **Notes:** See `06_Assumptions_and_Constraints.md §C–E`.

### Concept: Scope-Honesty Partition (real / assumed / future)
- **Primary Sources:** `IP/03-Build-Plan/hackathon-scope-vs-future-vision.md`; `IP/05-Implementation-Summary.md`.
- **Supporting:** `Stages/Stage-0`; `06/Converged-Pipeline-Review.md`.
- **Confidence:** ★★★★★  **Status:** Current

### Concept: Genericness / Defensibility Self-Assessment
- **Primary Sources:** `06/Converged-Pipeline-Review.md` (Step 4 re-check).
- **Supporting:** `04/Hybrid-Methodology-Pipeline.md` (Step 5 defensibility); `06/Critical-Review-and-Fact-Check.md` (39/100 brutal review).
- **Confidence:** ★★★★☆  **Status:** Current  **Notes:** Review scores (39/51/71/57) are pass-specific; map in `06 README`.

---

## RETIRED / HISTORICAL CONCEPTS (provenance only — do not present as current)

| Concept | Was | Primary Source | Superseded by | Status |
|---|---|---|---|---|
| SHADOW-HOPPER / SHADOW-SAFE | First architecture / "Trojan Horse" plan | `05/Comprehensive-Solution-KB.md`; `07 §2` | PRISM pipeline | Historical |
| Project LITER | "Veteran" proposal | `05` KBs; `07 §7` | PRISM pipeline | Historical |
| SVRTA / L-SIDCS | PDR architecture variants | `05/Comprehensive-`/`Research-and-Proposal-KB.md` | `05/Converged-Solution-Design.md` | Historical |
| SICMM, DF-PDP-ACV, MS-PHS, BF-MCO, CC-ST-DWA, MM-DI | Hackathon-family methods | `04/Hybrid-Methodology-Pipeline.md` | PRISM-* methods | Historical |
| TRCM, TMPGI, SUHM, KSD\*L, DGMGI | Metaplan-family methods | `04/Architectural-Framework.md`; `01/SRS-and-PRD.md` | PRISM-* methods | Historical |
| Falsification Engine, Lazarus Dive | LITER mechanisms | `07 §7.2` | PRISM-Detect / -Traverse | Historical |
| Fuzzy Cognitive Map (BF-MCO scorer) | Landing trade-off scorer | `04/Hybrid-Methodology-Pipeline.md` | WoE+TOPSIS (FCM optional sensitivity only) | Deprecated |

---

## Provenance quick-lookup (concept → primary file)

| To defend a claim about… | Go first to… |
|---|---|
| Why CPR/DOP is insufficient | `02/Decomposition-and-Failure-Modes.md §1.2`, `IP/01-Mental-Model.md §1b` |
| The converged method for any sub-problem | `04/Converged-Methodology.md` |
| The system/data contract | `05/Converged-Solution-Design.md`, `pipeline-dependency-map.md` |
| How to build a stage | `Stages/Stage-1..7`, `IP/03-Build-Plan/*` |
| Whether a citation is safe | `08/Verified-Reference-List.md`, `Stages/Stage-8` |
| Whether a claim is a design decision | `IP/04-Design-Decisions.md` (D1–D6) |
| A requirement ID | `01/Converged-SRS-PRD.md` (FR/NFR) |
| Merge provenance (old→new) | `07/Converged-Consolidated-KB.md §4` |
