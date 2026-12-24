# 04 — Open Questions, Ambiguities & Risks

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
> These are **held, not resolved.** Update an entry's status when the repository (or the user) resolves it.

## A. External unknowns (block full certainty; resolve at build start)

| ID | Question | Impact | Status |
|---|---|---|---|
| Q1 | Is the supplied DFSAR cut **full-pol or hybrid/compact-pol**? | Selects Detect branch (Yamaguchi vs. m-χ). | Open — "check at build start" (D1) |
| Q2 | Is the cut **dual-band (L+S) and co-registered**, or single-band? | Enables/disables the L/S differential — the headline depth lever. | Open — fallback defined |
| Q3 | Is an **interior DEM / OHRC of the dark floor** supplied? | Geomorphology gate, hazard optical layers, traverse DEM, World mesh all depend on it. | Open — degrades to DFSAR-only / synthetic terrain (D2) |
| Q4 | Exact **identity/coordinates of the given crater**. | Grounds illumination model, thermal state, and all geospatial outputs. | Partially resolved — Stages layer asserts Faustini sub-crater ≈87.2° S, 84.3° E; not reconciled with "crater is given, identification out of scope" |

## B. Internal contradictions / tensions (reconcilable, but note them)

| ID | Tension | Notes |
|---|---|---|
| C1 | **Crater scope:** "identification out of scope, crater given" (Mental-Model, D4) vs. Stages asserting Faustini 87.2° S/84.3° E as the concrete target. | Reconcilable (the given crater *is* the Faustini sub-crater), but never stated outright. |
| C2 | **Architectural-principle wording:** "Sequential Evidence Gating with **Scale-Aware Buffering**" (metaplan `01/SRS-and-PRD.md`) vs. "with **Forward Uncertainty Propagation**" (`01/Converged-SRS-PRD.md`). | Same spirit; only the converged phrasing is authoritative. |
| C3 | **Data assumption** stated as *accepted* (full-pol, dual-band, co-registered) yet simultaneously flagged as *unknown to verify*. | Accepted contradiction, resolved by fallbacks. |
| C4 | **Retired method names still present** (SICMM/TRCM/DF-PDP-ACV/…, SHADOW-HOPPER/LITER/SVRTA/L-SIDCS) alongside the converged PRISM names. | Deliberately retained as provenance; a reader could mistake a retired name for current design. Only PRISM-* is live. |

## C. Documentation defects

| ID | Defect | Detail |
|---|---|---|
| D-1 | **Dangling reference.** `02-Solution-Derivation/*` files cite `04-Flagged-Issues.md` (flags **F1/F2/F3**), which does not exist. | Evidently renamed/folded into `04-Design-Decisions.md`; the F1/F2/F3 labels persist without a resolvable target. F1=data-mode assumption, F2=OHRC/DEM availability, F3=volume envelope/compaction-profile assumption. |
| D-2 | **Duplicate implementation-plan trees.** Top-level `Implementation-Plan/` and `Structured/09-Implementation-Plan/` mirror each other. | Divergence/staleness risk if one is edited alone. |
| D-3 | **Empty `03-Literature-Review`.** Its per-paper file was deleted for fabricated numbers; only a README redirect remains. | Literature substance now lives in `04` and `08`. |
| D-4 | **Duplicate PDFs** in `08/Papers/` (3× Sinha 2026, 2× Bhiravarasu 2021). | Retained per no-deletion rule; harmless. |

## D. Citation / factual risks (governed by `08` List B/C — must stay flagged)

| ID | Item | Action |
|---|---|---|
| R1 | **List B fabrications:** 78%/22% FPR, AP 0.72→0.58, F1 0.87, "FPR 22%→8%", "28% energy reduction", "72%→94%", "47% of Faustini interior", Virupakshappa 2026 citation, O'Brien's altered numbers. | **Never reintroduce.** Use real O'Brien values: 1.47 km² (N) / 5.37 km² (S) at 30 m. |
| R2 | **Erlanger crater (V3)** is **NORTH pole**, sensors **Mini-SAR + DFSAR** (not South / not Mini-RF+LEND); "FPR 22%→8%" fabricated. | Do not apply directly to the South-pole target. |
| R3 | **Bhiravarasu 2021 (V13):** cite instrument existence/performance only — **not** specific cross-talk/calibration coefficient values. | Prevents "fabricated provenance." |
| R4 | **m-χ is mode-dependent** (full-pol → Yamaguchi/Cloude-Pottier; hybrid → m-χ), not a universal detector. | State the mode-dependent framing. |
| R5 | **List C unverified** (Lucey 2026, Barker 2025, Singh 2024 "86.91%", Mishra 2023 ">8500 boulders", Wang 2023 FCM, Zhang 2024 internally-inconsistent volume, Chen 2025, Fa 2010, and the metaplan pre-2015 classics). | Do not present as literature-backed until confirmed. |
| R6 | **Residual numbers in older docs** (Expanded-KB: CPR up to 5.0, ε′≈3.3; Master-Chronological: Li "6 wt%", PM4W "60%/11%/1500 m", LITER "4,200–11,800 m³", "22 min dwell"). | Treat as illustrative/older-line; verify against List A/C before quoting. |

## E. Scientific / methodological risks (accepted design, restated)

| ID | Risk |
|---|---|
| S1 | **No ground truth** for this crater → detection ceiling is "ice-consistent, rock-rejected"; volume must be an envelope. |
| S2 | **Parameterised inputs** (plume radius, depth-compaction profile, Bekker coefficients, rover power/thermal params) are model-derived assumptions, not measured; some explicitly `[proposed]`. |
| S3 | **PRISM-World + PRISM-RL is unbuilt vision** (idea submission) — simulated/calibrated, not validated against this crater or hardware. Strong pitch line, must ship with the simulated-vs-measured caveat and honest tier label. |
| S4 | **The original LITER trap:** "a script, not a system" (scored 39/100). Finalist bar: ≥1 populated map on the real dataset + a working prototype + a real reference list. Avoid naming techniques without implementing/showing them. |

## F. Resolved / decided (kept for context; do not reopen without cause)

- Volume reported as **P5/P50/P95 envelope** — decided (D3), a strength not a hedge.
- Traverse backbone **openly attributed to Lamarre** — decided (D5).
- Doubly-shadowed identification **scoped to the given crater** — decided (D4).
- Fuzzy Cognitive Map (BF-MCO) **demoted** to optional sensitivity check (rested on unverified Wang 2023).
- The "three answers to one question" problem **resolved** by convergence to one PRISM-* name per sub-problem.

## G. Questions for the user (would sharpen downstream work)

1. Confirm the **supplied-data spec** (Q1–Q3) and the **target crater** (Q4).
2. Confirm the **presentation format/audience** for the eventual deliverable (idea-submission deck length, sections, judging rubric).
3. Confirm the intended **PRISM-RL delivery tier** (1/2/3) so scope-honesty framing can be fixed.
