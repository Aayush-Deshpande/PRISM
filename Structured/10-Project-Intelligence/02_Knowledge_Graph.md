# 02 — Knowledge Graph

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
> Focus: **relationships**, not summaries. How documents, concepts, and decisions connect.

## A. Vertical authority chain (what supersedes / traces to what)

```
00 Problem-Statement (ps.md)  ── authoritative challenge
        ↓ traces to
01 Converged-SRS-PRD  (FR-1…FR-13 trace to §04)          [supersedes → 01 SRS-and-PRD (metaplan, TRCM modules)]
        ↓
04 Converged-Methodology  (PRISM-Detect/Hazard/Site/Traverse/Volume)  [supersedes → the 3 method families below]
        ↓ consumed verbatim by
05 Converged-Solution-Design  (system name + data contract)   [supersedes → SHADOW-HOPPER/SHADOW-SAFE/LITER/SVRTA/L-SIDCS]
        ↓
07 Converged-Consolidated-KB  (single-source consolidation)   [supersedes → 07 Master-Chronological-KB]
        ↓ restated at build granularity by
Stages/  (Stage 0–8)  +  Implementation-Plan/ (09)  (derivations, build specs, fallbacks, design decisions, PRISM-RL-v2)
```

**Rule of thumb:** documents prefixed **"Converged-"** and the **`Stages/`** guide are current. Everything else in `04`/`05`/`07`/the metaplan `01` is retained *provenance*, not live design.

## B. The convergence map (three families → one pipeline)

Three retired families each fan into every PRISM-* method. This is the single most important non-obvious relationship in the repository.

| Retired family (source) | Its methods | What merged into PRISM |
|---|---|---|
| **Hackathon** (`04/Hybrid-Methodology-Pipeline.md`) | SICMM, DF-PDP-ACV, MS-PHS, BF-MCO, CC-ST-DWA, MM-DI | L/S differential; rock-volume subtraction; Golombek; Monte-Carlo bracketing; buffered MCDM |
| **Metaplan** (`04/Architectural-Framework.md`, `01/SRS-and-PRD.md`) | TRCM, TMPGI, SUHM, KSD\*L, DGMGI | geomorphology gate; **depth-graded compaction correction**; scale-aware buffered scoring; radar-as-rock-density |
| **LITER** (`05` KBs, via `07` consolidation) | Falsification Engine (Cloude-Pottier), Lazarus-Dive, SVRTA/L-SIDCS PDRs | **thermal gate**; **descent-plume exclusion**; 4D thermal + spline + **max-dwell** |

Per-merge rationale lives in `04/Converged-Methodology.md`; the old→new join table is `07/Converged-Consolidated-KB.md §4`.

**Proposal-name evolution (all retired as names, mechanisms preserved):**
`SHADOW-HOPPER → SHADOW-SAFE ("Trojan Horse") → Project LITER → (SVRTA, L-SIDCS PDRs) → PRISM → PRISM + PRISM-RL v2`.

## C. Failure-mode → method-justification edges (the "why")

`02-Problem-Decomposition` establishes *why the naive approach fails*, which justifies each PRISM method:

| Naive failure (folder 02) | PRISM countermeasure |
|---|---|
| CPR/DOP roughness false-positive (CBOE ≡ double-bounce) | Decomposition + L/S differential + thermal gate (Detect) |
| Single-band → no depth | L/S dual-frequency differential |
| Coarse DEM misses sub-metre boulders; OHRC blind on dark floor | DFSAR roughness "eyes in the dark" + Golombek (Hazard) |
| Static energy-agnostic A* | Power + thermal-survival planning + dwell (Traverse) |
| Non-unique constant-ε inversion; compaction-as-ice | Depth-graded baseline + rock subtraction + envelope (Volume) |
| Decoupled site/traverse | Site ⇄ Traverse feasibility loop |
| (Perplexity adds) no cross-validation / UQ / false-positive control | Forward uncertainty propagation; confidence surfaces not binaries |

Three independent decompositions exist (`glm2` = 6 sub-problems, `perplexity` = 7 incl. UQ, `deep-research` = research-plan view); all retained. The `02-Solution-Derivation/*` files then *reject the obvious approach by name* and derive each converged method.

## D. Citation governance (cross-cutting rail)

```
06 Critical-Review-and-Fact-Check  (39/100 brutal review; m-χ mode-dependency; "cite existence not coefficients")
        ↓ produced
08 Verified-Reference-List  (List A verified / List B fabricated-deleted / List C unverified)  ── governs ALL claims
        ↓ enforced by
Stage-8 + NFR-1 (01) + citation-discipline notes in 04/05/07 + "one hard line" (04-Design-Decisions D-rule)
        ↑ re-scored by
06 Converged-Pipeline-Review  (defensibility of the converged pipeline, per judge objection)
```

- **List A (safe, V1–V14):** O'Brien & Byrne 2022; Sahu 2025 (×2: SS-SFS; Erlanger NORTH pole); Sinha 2026; Li 2018; Lamarre 2024/2023; Fa 2011; Kumar 2026; Peña-Asensio 2024 (TOPSIS); Hayne 2021; Cao 2022; Bhiravarasu 2021; Raney 2012.
- **List B (delete):** Virupakshappa 2026; fake 2015 "78%/22%" paper; all fabricated precision figures.
- **List C (unverified):** flagged; do not present as literature-backed.

## E. Data-flow / interface graph

Edges (artifact handed off), matching the data contract in `05` and `pipeline-dependency-map`:

- Detect →(high-conf components)→ Site (plume buffers + proximity) **and** Volume (integration mask)
- Hazard →(`hazard_cost.tif`)→ Site (scoring) **and** Traverse (routing); `hazard_uncertainty.tif` → Site (down-weight)
- Site ⇄ Traverse (feasibility loop; site final only when a route exists)
- Uncertainty propagates Detect → Site → Traverse → Volume (cross-cutting)
- (Hazard priors + Traverse physics + crater geometry) → World → RL (warm-started by Traverse's route)

## F. Reasoning path for a maintainer (five-hop provenance)

To defend or change any claim, walk the chain:
```
Stage/build file (what to build)
  → 02-Solution-Derivation (why this method is right)
    → 02-Problem-Decomposition (why the naive method fails)
      → 08 Verified-Reference-List (is the citation real / List A?)
        → 04-Design-Decisions D1–D6 (is this accepted design, or a "never reintroduce" item?)
```

## G. Concept dependency (foundational → derived)

- **Foundational:** doubly-shadowed thermal state (~25 K) → ice thermal stability (<110 K); DFSAR full-pol + dual-band capability; CPR/CBOE physics.
- **Depends on foundational:** polarimetric decomposition, L/S differential, dielectric inversion.
- **Depends on detection:** volume integration mask, plume-exclusion buffers, site proximity.
- **Depends on hazard + site + traverse:** the World twin, then the RL agent.
- **Depends on everything (governance):** citation discipline, scope-honesty partition, uncertainty propagation.

## H. Document family clusters (for navigation)

- **Overview/science:** `00` (Problem-Statement, DFSAR background).
- **Decomposition family:** `02` (glm2, perplexity, deep-research) + Step-1 sections embedded in `04` frameworks.
- **Methodology family:** `04` (Converged + Hybrid + Architectural + Expanded + Source-Grounded).
- **Proposal/design family:** `05` (Converged + Comprehensive-KB [glm] + Research-and-Proposal-KB [groq]) → consolidated in `07`.
- **Review family:** `06` (Critical-Review [claude]) + embedded reviews in `05` (71/100, 51/100, 57/100) + brutal 39/100.
- **Reference family:** `08` (Verified-Reference-List + Papers/ PDFs).
- **Implementation family:** `Implementation-Plan/` and `Structured/09-Implementation-Plan/` (duplicate trees) + `Stages/`.
