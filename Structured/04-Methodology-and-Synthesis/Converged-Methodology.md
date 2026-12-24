# Converged Methodology (Step 2 — Single Authoritative Pipeline)

**Status:** This document supersedes the three competing method families (Hackathon SICMM/DF-PDP-ACV…, Metaplan TRCM/TMPGI/SUHM/KSD\*L/DGMGI, and the LITER/SVRTA line). Each sub-problem now has **one** converged method with **one** name, used consistently across all folders. Citations are restricted to List A of `08/Verified-Reference-List.md`; anything from List B/C is tagged `[proposed — our reasoning]` or `[unverified]`.

The four converged methods are: **PRISM-Detect** (ice), **PRISM-Hazard + PRISM-Site** (terrain/landing), **PRISM-Traverse** (path), **PRISM-Volume** (volume). Output names defined here are consumed verbatim by folder 05.

---

## Sub-problem A — Ice Detection → **PRISM-Detect**

### What each family proposed
- **Hackathon (DF-PDP-ACV):** S-band CPR>1/DOP<0.13 → **L/S dual-frequency CPR differential** as roughness de-correlation → empirical rock mask → **albedo cross-validation**.
- **Metaplan (TMPGI):** CPR/DOP threshold → **m-χ / Stokes decomposition** to separate double-bounce (rock) from volume (ice) → **OHRC geomorphology gate** (lobate rim, wall slope <10°) as confidence modifier.
- **LITER (Falsification Engine):** **Polarimetric decomposition** (m-χ primary for hybrid-pol, Yamaguchi/Cloude-Pottier for full-pol) + **thermal gate <110 K** + dual-frequency.

### Convergence decision
**Primary = full-polarimetric decomposition** (m-χ for the hybrid/compact product, Yamaguchi/Cloude-Pottier for the full-pol product), anchored to **Raney m-χ (V14)** and **Bhiravarasu DFSAR (V13)**, with the **CPR>1 / DOP<0.13** screen (Sinha, V4) as a *first-pass candidate filter only*, not the decision layer. This is the choice all three families ultimately point to, and it is the only one that survives the citation cleanup (the LITER critique already established m-χ is mode-dependent, not universal).

**Merged-in stages and why each strengthens the result:**
1. **L/S dual-frequency differential** (from Hackathon). *Why:* it actively *subtracts* the surface-roughness contribution rather than treating L and S as redundant — a region that is volume-scattering in L but surface-like in S indicates buried rather than surface scatter. This exploits DFSAR's unique dual-band capability and directly attacks the #1 failure mode (rock roughness mimicking ice CPR). Decomposition alone cannot separate *depth*; the differential adds it.
2. **Geomorphology gate** (from Metaplan). *Why:* the verified Sinha result (V4) found its strongest evidence in a lobate-rim Faustini crater — morphology is an *independent* evidence axis from radar, so gating on lobate-rim/low-slope interior raises confidence without circular reasoning. Neither the Hackathon nor LITER primary had an independent non-radar confirmer at the detection stage.
3. **Thermal gate <110 K** (from LITER). *Why:* ice is not thermally stable above ~110 K, so a high-CPR pixel in a warm spot is physically disqualified regardless of radar signature. This is a cheap, physics-based false-positive killer the other two families omitted at the detection stage.
4. **Albedo cross-validation** (from Hackathon, via Li 2018 V5) — kept as an **additive confidence booster, not a veto**. *Why:* it only works for shallow/exposed ice, so making it a veto would discard valid deep-ice candidates. Demoted to a tie-breaker.

**Discarded:** the empirical "rock CPR 2–4" thresholds that depended on the **deleted Virupakshappa citation** — removed; any rock-CPR ceiling used instead is anchored to the verified Fa 2011 (V8) forward model.

**PRISM-Detect output (consumed downstream):** a per-pixel **Ice Confidence Surface** (continuous 0–1, *not* binary) tagged with depth class {Shallow/Exposed, Deep} and the contributing evidence flags. This is the single artifact folder 05 and PRISM-Site/PRISM-Volume consume.

---

## Sub-problem B — Terrain & Landing Site → **PRISM-Hazard** + **PRISM-Site**

### What each family proposed
- **Hackathon:** MS-PHS (CNN boulder detection + sub-metre stereo DEM + SS-SFS in shadow + geostatistical kriging) and BF-MCO (Bayesian Weights-of-Evidence + Fuzzy Cognitive Map).
- **Metaplan (SUHM):** OHRC slope + **radar-CPR-derived sub-pixel rock density** + insolation + weighted utility score.
- **LITER:** **Golombek rock size-frequency power-law** extrapolation + **Monte Carlo landing dispersion** + **descent-plume contamination exclusion zone** + radar-derived roughness ("eyes in the dark") for dark PSR floors.

### Convergence decision — **PRISM-Hazard** (hazard map)
**Primary = multi-source hazard synthesis:** sub-metre OHRC stereo DEM (**Kumar 2026, V9**) for slope/ruggedness in sunlit terrain + CNN boulder detection in sunlit terrain + **SS-SFS (Sahu, V2)** to recover topography in secondary-lit shadow.

**Merged-in stages and why:**
1. **Radar-derived roughness for the dark PSR floor** (LITER "eyes in the dark" + Metaplan SUHM's CPR-as-rock-density). *Why:* OHRC is blind on a doubly-shadowed floor; DFSAR is not. Using CPR/backscatter as a roughness proxy where optical fails removes the hazard-map "blind spot" that every optical-only approach has. This is the single biggest robustness gain for hazard mapping.
2. **Golombek rock size-frequency power-law** (LITER) **instead of** the Hackathon's generic "geostatistical kriging." *Why:* Golombek is the named, established, defensible model for predicting sub-resolution (lander-killing 0.3–0.5 m) boulders from the counted large ones; kriging was the weaker, less-specific version of the same idea. Chosen the stronger of two equivalents.

**PRISM-Hazard output:** a continuous **Hazard Cost Surface** over landing zone + traverse corridor, with explicit uncertainty in the radar-inferred shadow regions.

### Convergence decision — **PRISM-Site** (landing selection)
**Primary = MCDM with a data-driven prior:** **Cao Weights-of-Evidence (V12, verified, real 84% hit-rate)** to set objective terrain-safety priors + **Peña-Asensio GIS-MCDM/TOPSIS (V10, verified — corrected from the KB's wrong AHP/OWA attribution)** for multi-criteria ranking.

**Merged-in stages and why:**
1. **Descent-plume contamination exclusion zone** (LITER — *unique to this family*). *Why:* none of the other families considered that the landing itself can blow away/sublimate the very ice target (Apollo 12/Surveyor 3 precedent). Added as a **hard geometric constraint**: the landing ellipse may not overlap a plume-radius buffer around high-confidence ice from PRISM-Detect. This is the most differentiating single element in the whole pipeline and it is free to add.
2. **Scale-aware buffered evaluation** (Metaplan SRS philosophy). *Why:* it fixes the "best pixel isn't a viable region" failure — the site is scored as an ellipse + access corridor, not a pixel. Directly addresses the PM4W-style finding that pixel-level agreement is weak even when regional agreement is strong.
3. **Temporal illumination profile** (Hackathon/Metaplan both had it). *Why:* static "% sunlit" hides power-killing eclipse patterns; the score uses continuous-sunlit-period time-series.
4. **Traverse-feasibility coupling:** PRISM-Site does not finalize a site until PRISM-Traverse confirms a power-feasible route exists to the ice — closes the decoupling failure between site and path.

**Discarded:** the Fuzzy Cognitive Map (BF-MCO) as the *primary* scorer — it rested on the NEEDS-VERIFICATION Wang 2023 citation and is redundant with TOPSIS for handling trade-offs. Kept only as an optional sensitivity check, tagged `[unverified]`.

**PRISM-Site output:** a **ranked Pareto set of landing ellipses**, each with terrain-safety, power-profile, ice-proximity, and plume-clearance attributes.

---

## Sub-problem C — Traverse Optimization → **PRISM-Traverse**

### What each family proposed
- **Hackathon (CC-ST-DWA):** chance-constrained spatio-temporal A* + local DWA + recovery.
- **Metaplan (KSD\*L):** spatio-temporal D\* Lite + battery SoC + **thermal-mass "thermal sprint"** constraint.
- **LITER:** 4D (x,y,battery,temp) search + **Bekker terramechanics** edge cost + **"Lazarus-dive" max safe dwell time** + **hierarchical 2D-then-1D-spline thermal integration**.

### Convergence decision
**Primary = chance-constrained spatio-temporal planning with recovery policies — Lamarre (V6, V7, both verified, peer-reviewed, exactly this problem).** This is the most grounded option and the only one backed by real citations after Step 1; the Hackathon's CC-ST-DWA was essentially a re-description of Lamarre, so they collapse into one.

**Merged-in stages and why:**
1. **Explicit component-temperature state + thermal-survival constraint** (LITER 4D + Metaplan "thermal sprint"). *Why:* Lamarre optimizes power/illumination but not the 25 K interior thermal-death limit. In a doubly-shadowed crater the rover can have charge yet still freeze, so temperature must be an independent constraint, not folded into energy. This is a real gap in the primary that the other families correctly identified.
2. **Hierarchical 2D-A*-then-1D-spline thermal integration** (LITER Fix 4). *Why:* a full 4D grid search (x,y,battery,temp) is computationally explosive (the folder-02 decomposition flagged 10^10 nodes); running the thermal/energy ODE only along a 1D spline of the geometric path makes it tractable without losing the thermal constraint. This is the implementation strategy, adopted wholesale.
3. **"Maximum safe dwell time" output** (LITER). *Why:* it converts the plan into a concrete, presentable mission metric ("rover can spend X min at the ice before it must retreat to sunlight") that judges can interrogate.
4. **Local reactive DWA layer** (Hackathon) for unmapped-hazard avoidance, with re-plan trigger back to the global planner.
5. **Bekker terramechanics slope-energy cost** (LITER) — adopted as an edge-cost *refinement*, with lunar regolith Bekker parameters taken from published rover-mobility studies and used as parameterized inputs.

**PRISM-Traverse output:** a time-stamped, power- and thermal-feasible route consuming PRISM-Hazard's cost surface and PRISM-Site's start point, plus pre-computed escape paths and the max-dwell-time figure.

---

## Sub-problem D — Ice Volume Estimation → **PRISM-Volume**

### What each family proposed
- **Hackathon (MM-DI):** isolate volume scattering → **subtract rock-volume contribution via L/S differential** → Maxwell-Garnett mixing → iterative fit → depth integration.
- **Metaplan (DGMGI):** **depth-graded** density–dielectric relation (compaction correction) → volumetric phase-shift inversion.
- **LITER:** dielectric inversion + Maxwell-Garnett + penetration-depth + **Monte Carlo over porosity → volume *envelope* with uncertainty bounds**.

### Convergence decision
**Primary = dielectric inversion → Maxwell-Garnett mixing → ice fraction → volume, on the Fa 2011 forward model (V8, verified).**

**Merged-in stages and why each is essential (this sub-problem genuinely needs all three):**
1. **Depth-graded compaction correction** (Metaplan DGMGI). *Why:* this is the sharpest physical insight in any family — regolith porosity decreases with depth, so the *baseline* dielectric constant rises with depth even with zero ice. A constant-ε assumption misreads compaction as ice and massively overestimates volume. Without this correction the estimate is physically wrong, not just uncertain. **Non-negotiable merge.**
2. **Rock-volume subtraction via L/S differential** (Hackathon MM-DI). *Why:* blocky regolith also produces volume scattering; subtracting the rock contribution (estimated from the L/S behavior) before attributing the residual to ice prevents over-counting in naturally blocky-but-ice-poor floors.
3. **Monte Carlo uncertainty envelope + dual mixing models** (LITER + Hackathon's Maxwell-Garnett-vs-Bruggeman note). *Why:* the inverse problem is non-unique (folder-02 failure mode), so the honest output is a *bounded range*, not a single number. Running Maxwell-Garnett (spherical inclusions) and Bruggeman/Polder-van-Santen (interstitial) gives the geometry error bar; Monte Carlo over porosity/density gives the parameter error bar. Judges reward the bound; a single "X m³" is indefensible.

**PRISM-Volume output:** an **ice-volume envelope** (95% range, m³) over the high-confidence connected components of PRISM-Detect's Ice Confidence Surface, integrated to the L-band penetration depth (capped at the 5 m problem-statement window), with the depth-graded baseline subtracted.

---

## Converged pipeline data flow (one line)
**PRISM-Detect** (Ice Confidence Surface + depth class) → feeds **PRISM-Site** (plume buffer + proximity) and **PRISM-Volume** (where to integrate); **PRISM-Hazard** (Hazard Cost Surface) → feeds **PRISM-Site** and **PRISM-Traverse**; **PRISM-Site** (start ellipse) + **PRISM-Hazard** → **PRISM-Traverse** (route + max dwell), which feeds feasibility back to **PRISM-Site** before the site is finalized.
