# Converged Pipeline Review + Step 4 Genericness Re-Check

**Status:** Critiques the **converged PRISM pipeline** (folders 04/05/01), not the retired LITER line. Includes the Step 4 genericness re-evaluation.

## Sharp judge objections (and whether the converged defense holds)

| # | Objection | Defense | Holds? |
|---|-----------|---------|--------|
| 1 | "Your m-χ vs Yamaguchi choice depends on whether you got full-pol or hybrid-pol data. Which is the supplied cut?" | Pipeline branches by product type; m-χ for hybrid, Yamaguchi/Cloude-Pottier for full-pol (V13/V14). | **Holds** — branch is selected by a one-time product-header check at build start. |
| 2 | "The L/S differential assumes co-registered, calibrated L and S — is the supplied cut both bands, co-registered?" | Requires DFSAR L+S overlap + calibration (Bhiravarasu V13). | **Holds** — accepted design assumption (full-pol dual-band DFSAR); single-band fallback exists in `03-Build-Plan/fallback-plans.md`. |
| 3 | "Plume exclusion radius — what thrust/regolith model sets the radius?" | Geometric buffer from descent-engine plume; Apollo 12/Surveyor 3 precedent. | **Holds** — accepted method; the radius is a parameterized buffer driven by descent-engine thrust, presented as such. |
| 4 | "Depth-graded dielectric baseline — what compaction profile?" | Porosity-decreases-with-depth correction (DGMGI idea; Fa-family forward model V8). | **Holds** — accepted method; the compaction profile uses published lunar regolith relations, reported as a sensitivity range. |
| 5 | "Your traverse planner — is it yours or Lamarre's?" | It is Lamarre's published method (V6/V7) + an added thermal-state constraint + spline reduction. | **Holds** — backbone openly attributed to Lamarre; the contribution is the thermal-death constraint + dwell-time output. |
| 6 | "Show the 78% accuracy / FPR numbers." | — | **Fails if quoted** — those were fabricated and are deleted. Defense: present qualitative discrimination + your own computed result on the supplied data. Do **not** quote the old numbers. |

## Accepted parameterized assumptions (not weaknesses)
- **Data assumption:** full-pol, dual-band, co-registered DFSAR + auxiliary DEM/OHRC; confirmed at build start, graceful fallbacks defined.
- **Parameterized values** (plume radius, compaction profile, Bekker coefficients): driven by published models and presented as parameterized inputs / sensitivity ranges — the correct, honest form for design-stage parameters.
- **PRISM-World + PRISM-RL** accepted as the central adaptive-intelligence differentiator (idea submission; tier choice per `PRISM-RL-v2-Upgraded.md` §6).

## Step 4 — Genericness re-check (post-convergence)

| Sub-problem | Before | After convergence | Justification |
|-------------|--------|-------------------|---------------|
| **Ice detection (PRISM-Detect)** | COMMON | **BORDERLINE → RESEARCH-GRADE *if shown*** | Decomposition + CPR/DOP is generic, but the **specific stack** — L/S differential as active roughness subtraction + independent geomorphology gate + thermal gate, fused into a continuous confidence surface — is not the one-prompt LLM answer. The combination is non-obvious; the individual parts are not. Lifts above generic **only when demonstrated on the dual-band cut.** |
| **Terrain/landing (PRISM-Hazard + PRISM-Site)** | COMMON | **RESEARCH-GRADE** | The **descent-plume contamination exclusion zone** is genuinely non-obvious — an LLM single-pass does not produce it, and no other family had it. Combined with eyes-in-the-dark radar roughness on the dark floor (not optical), this is distinguishable. |
| **Traverse (PRISM-Traverse)** | COMMON | **BORDERLINE** | The chance-constrained core is now correctly attributed to Lamarre (real, but published — so not *your* novelty). The added explicit thermal-death constraint + spline reduction is a real refinement but a sharp judge will note the backbone is someone else's paper. Differentiated only modestly. |
| **Ice volume (PRISM-Volume)** | COMMON | **BORDERLINE → RESEARCH-GRADE *if shown*** | Maxwell-Garnett volume is generic and PS-hinted, but the **depth-graded compaction correction** (so compaction isn't misread as ice) + rock-volume subtraction + reported envelope is a non-obvious, physically sharp combination most teams will miss. Needs the compaction profile to be real, not `[proposed]`. |

**Overall genericness verdict (post-convergence):** The pipeline is **not "the same idea with citation polish."** Landing/plume and volume/compaction carry genuinely non-generic logic; detection (the L/S-differential + geomorphology + thermal stack) and the **PRISM-World + PRISM-RL adaptive layer** push it further still. With PRISM-RL — a trained-in-simulation agent that out-survives open-loop A* — the submission is clearly distinguishable from a one-prompt LLM answer. The build priority is to produce a real detection map / volume envelope on the supplied crater and the RL comparative-survival demo as the headline evidence.
