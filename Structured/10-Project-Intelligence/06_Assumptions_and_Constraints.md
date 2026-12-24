# 06 — Assumptions & Constraints

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
> The rules and boundaries that any PRISM reasoning, proposal, or build must respect.

## A. Accepted design assumptions (legitimate parts of the solution)

These were once hedged for lack of formal proof; the repository now **accepts them as sound design** (see `04-Design-Decisions.md`). They are assumptions, not weaknesses — but must be *stated as parameterised inputs / sensitivity ranges*, not asserted as measured facts.

| ID | Assumption | Handling |
|---|---|---|
| A1 | **Data mode:** the supplied DFSAR cut is full-pol (or hybrid) and, ideally, dual-band (L+S), co-registered, calibrated. | One-time check at build start selects the Detect branch (full→Yamaguchi / hybrid→m-χ / single→fallback). (Flag "F1".) |
| A2 | **Auxiliary terrain:** OHRC/DEM of the crater is available for the geomorphology gate, hazard optical layers, traverse DEM, and World mesh. | If DFSAR-only: degrade gracefully to radar-roughness proxy + public/synthetic DEM, labeled as such. (Flag "F2".) |
| A3 | **Volume is inherently non-unique;** the compaction profile and mixing priors are from published lunar regolith models, not site-measured. | Report a **95% envelope** with a stated assumptions sheet; never a single number. (Flag "F3", D3.) |
| A4 | **Plume-exclusion radius** is a parameterised geometric buffer from descent-engine thrust + terrain. | Present as parameterised; grounded in Apollo 12 / Surveyor 3 precedent. |
| A5 | **Rover power/thermal + Bekker regolith coefficients** are taken from published rover-mobility studies. | Parameterised inputs; slope-energy cost explicitly `[proposed]` where uncalibrated. |
| A6 | **Traverse backbone** is Lamarre's published chance-constrained method. | Openly attributed; PRISM's contribution is the thermal-death constraint + dwell output (D5). |
| A7 | **PRISM-World + PRISM-RL** is an idea submission (simulated, calibrated to literature, not validated on this crater or hardware). | Accepted as central differentiator (D6); ship with the simulated-vs-measured caveat and an honest tier label. |
| A8 | **Doubly-shadowed identification** is scoped to the given crater; hemisphere-scale identification is production vision. | Deliberate scoping (D4). |
| A9 | **Depth window** = top ~5 m (per problem statement); DFSAR alone cannot resolve 1–3 m vs. 3–5 m sub-layers. | Assume 5 m uniformly, capped at L-band penetration; state explicitly. |

## B. Hard constraints (must hold in any output)

### Scientific honesty
- Detection output is **"ice-consistent, rock-actively-rejected, with confidence X,"** never **"ice confirmed."** No ground truth exists for this crater.
- Volume output is a **P5/P50/P95 envelope**, never a single headline number.
- Outputs are **continuous confidence surfaces**, not binary masks. Intermediate evidence layers must be **inspectable** (NFR-3).

### Engineering thresholds (as stated across Stages/build docs)
- Landing slope **< 5°**; traverse mechanical limit **≤ 15°** (INFINITE cost above).
- Ice thermal stability **< 110 K** (detection thermal gate).
- Doubly-shadowed floor **~25 K** thermal sink; component-temperature survival is a **hard** traverse constraint (often binding before battery SoC).
- Landing illumination target **> 70%** with acceptable eclipse pattern; Direct-To-Earth comms line-of-sight required.
- Volume integrated **only** over Detect's high-confidence components, **≤ 5 m** depth.

### Runtime / feasibility (NFR-2)
- Detection, hazard, and volume stages must run on the supplied cut within hackathon time on a single GPU/CPU workstation.
- Traverse uses the published Lamarre formulation (open implementations to adapt).

## C. Citation discipline (NFR-1 — non-negotiable)

- **Cite only List A** (V1–V14) of `08/Verified-Reference-List.md`. State List-A results **qualitatively** unless a real number is confirmed.
- Tag design choices as **`[proposed — our reasoning]`** (or `[proposed — based on V14 method]`), and List C as **`[unverified]`**.
- Every quantitative claim in any output/deck must trace to List A or be explicitly tagged as proposed/unverified.

### List A (safe to cite)
V1 O'Brien & Byrne 2022 (Double Shadows; 1.47 km² N / 5.37 km² S) · V2 Sahu 2025 (SS-SFS) · V3 Sahu 2025 (Erlanger **NORTH** pole; Mini-SAR+DFSAR) · V4 Sinha 2026 (DFSAR doubly-shadowed craters; Faustini lobate-rim; CPR>1 & DOP<0.13) · V5 Li 2018 (PNAS surface ice) · V6 Lamarre & Kelly 2024 · V7 Lamarre 2023 · V8 Fa 2011 (forward model) · V9 Kumar 2026 (OHRC sub-metre DEM) · V10 Peña-Asensio 2024 (GIS-MCDM/TOPSIS) · V11 Hayne 2021 (micro cold traps) · V12 Cao 2022 (WoE; 84% hit-rate) · V13 Bhiravarasu 2021 (DFSAR characterization) · V14 Raney 2012 (m-χ).

## D. The "never reintroduce" list (List B — incorrect facts, not unproven ideas)

A domain judge will catch these; they are false, not merely unproven:
- **Virupakshappa (2026)** "S-band Radar Polarimetric Response" citation — no such lunar paper.
- Fake **2015 "scattering mechanism" paper** and its **"78% accuracy / 22% FPR."**
- Fabricated precision: **AP 0.72→0.58, F1 0.87, Pd>0.35/Pv<0.4, H 0.5–0.7, ε′=1.93^ρ RMSE 0.3, ±0.8 m/±15% LUT, "FPR 22%→8%", "28% energy reduction", "72%→94%."**
- **"47% of Faustini's interior"** (unconfirmed) — remove.
- **O'Brien's altered numbers** ("~0.04% / ~600 m") — use the real 1.47/5.37 km².
- Do **not** claim specific **Bhiravarasu calibration/cross-talk coefficient values** (cite the paper's existence/performance only).
- Do **not** frame **m-χ as a universal detector** (it is hybrid/compact-pol; full-pol → Yamaguchi/Cloude-Pottier).
- Erlanger is **NORTH pole** — do not apply its result directly to the South-pole target.

## E. List C (unverified — do not present as literature-backed)

Lucey 2026 · Barker 2025 · Singh 2024 ("86.91%") · Mishra 2023 (">8500 boulders") · Wang 2023 (Fuzzy Cognitive Maps — the FCM/BF-MCO approach was demoted to optional) · Zhang 2024 (internally inconsistent volume/year) · Chen 2025 · Fa 2010 · the metaplan pre-2015 classics (Mazarico, Paige, Williams ShadowCam, Campbell 2012, Boyce, Putrevu, Thomson, Barker 2016, Devanathan, Fassett, Ghent, De Rosa, Wu, Mahanti, Cunningham, Speyerer, Hewitt, Otten, Fa & Eke, Heggy, Zimmerman). Confirm each before quoting its specific numbers.

## F. Scope-honesty partition (state on a slide)

| Tier | Components | Framing |
|---|---|---|
| **Real output on supplied data** | PRISM-Detect confidence map, PRISM-Volume envelope, static PRISM-Hazard | The centerpiece; most-judged. |
| **Demonstrated on assumed/auxiliary inputs** | PRISM-Site, PRISM-Traverse (illumination model, plume radius, interior DEM, rover params) | Logic real; some inputs parameterised. |
| **Production vision (NOT claimed as built)** | Hemisphere PSR/DSC identification, onboard D*-Lite replanning, in-situ dielectric validation, multi-crater ISRU ranking | Explicitly future. |

## G. Effort & fallback constraints

- **Effort allocation:** front-load detection and volume honesty; traverse and terrain are integration hours, not innovation budget; PRISM-RL is the headline differentiator.
- **Fallback priority (if time short):** protect **`ice_confidence.tif`** then **`ice_volume_envelope.json`** first; landing/traverse may degrade to "logic on assumed inputs"; RL degrades Tier 1→2→3 — **never silently regress a tier; label it.**
- **Anti-pattern to avoid (the LITER trap):** naming a technique ≠ implementing it. A finalist needs ≥1 populated map on the real dataset, a working prototype, and a real reference list. Overclaiming and getting caught in Q&A is worse than a modest, fully defensible pitch.

## H. Meta-constraint on this intelligence layer

- The **source repository wins** on any conflict; update this layer to match, never the reverse.
- Treat these documents as **authoritative persistent memory** for reasoning, proposal generation, architecture validation, and implementation planning — **unless superseded by newer repository content.**
