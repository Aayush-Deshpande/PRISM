# 05 — Glossary

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
> Terms, acronyms, artifact names, and retired names, as used in PRISM.

## Project & system names

| Term | Meaning |
|---|---|
| **PRISM** | *Polarimetric-Radiometric Ice & Site Mapper* — the current, authoritative end-to-end system. |
| **PRISM-Detect / -Hazard / -Site / -Traverse / -Volume** | The five converged pipeline stages (one method per sub-problem). |
| **PRISM-World** | Simulated terrain digital twin (mesh + ray-traced irradiance + thermal field + slip model). |
| **PRISM-RL** | PPO reinforcement-learning navigation agent trained inside PRISM-World. |
| **BAH 2026 / PS 8** | ISRO Bharatiya Antariksh Hackathon 2026, Problem Statement 8 (this challenge). |

## Retired names (provenance only — NOT current design)

| Retired name | Was | Superseded by |
|---|---|---|
| **SHADOW-HOPPER** | First home-grown architecture | PRISM pipeline |
| **SHADOW-SAFE** | "Trojan Horse" executable plan | PRISM pipeline |
| **Project LITER** | "Veteran" proposal (Lunar Ice Thermal-Engineering Reconnaissance) | PRISM pipeline |
| **SVRTA, L-SIDCS** | Two PDR (Preliminary Design Review) architecture variants | Converged-Solution-Design |
| **SICMM, DF-PDP-ACV, MS-PHS, BF-MCO, CC-ST-DWA, MM-DI** | Hackathon-family method names | PRISM-Detect/Hazard/Site/Traverse/Volume |
| **TRCM, TMPGI, SUHM, KSD\*L, DGMGI** | Metaplan-family method names | PRISM-* methods |
| **Falsification Engine, Lazarus Dive** | LITER-family mechanisms | Merged into PRISM-Detect / PRISM-Traverse |

## Instruments & data

| Term | Meaning |
|---|---|
| **DFSAR** | Chandrayaan-2 Dual-Frequency Synthetic Aperture Radar; L-band (~1.25 GHz, ~24 cm) + S-band (~2.5 GHz, ~12 cm); full/hybrid-pol; first full-polarimetry planetary SAR; L-band penetrates ~3–5 m. |
| **OHRC** | Orbiter High-Resolution Camera (~0.25 m/pixel); optical, sunlit terrain only. |
| **TMC-2** | Terrain Mapping Camera-2 (~5 m stereo) for coarse DEM. |
| **LOLA** | Lunar Orbiter Laser Altimeter (~20 m public DEM) — fallback. |
| **Mini-RF / Mini-SAR** | Earlier lunar radars (LRO / Chandrayaan-1); source of prior CPR/ice work and the PM4W method. |
| **PRADAN** | ISRO ISSDC data portal (`pradan.issdc.gov.in/ch2/`). |
| **MIDAS** | Microwave Data Analysis Software (ISRO) — DFSAR calibration. |
| **PDS4** | Planetary Data System v4 format: data file (`.img/.dat/.tif`) + `.xml` label. |
| **Level-2 / Level-3C** | DFSAR products: L2 calibrated; **L3C polar mosaics with pre-computed CPR/DOP**. |

## Radar / polarimetry

| Term | Meaning |
|---|---|
| **CPR** | Circular Polarization Ratio; **CPR > 1** indicates volumetric/multiple scattering — but is a **degeneracy** (ice CBOE *or* rocky double-bounce). |
| **DOP** | Degree of Polarization; **DOP < 0.13** suggests depolarization — but is **noise-fragile** in dark PSRs (low SNR mimics it). |
| **CBOE** | Coherent Backscatter Opposition Effect; multiple forward scatter in low-loss ice preserves same-sense polarization → high CPR (the ice mechanism). |
| **Double-bounce / dihedral** | Corner-reflector scattering off blocky rock/ejecta → also high CPR (the rock mechanism). |
| **m-χ decomposition** | Raney hybrid/compact-pol Stokes decomposition; volume power **Wv = 1 − m**; χ ellipticity separates surface/double-bounce/volume. |
| **m-δ decomposition** | Degree of polarization `m` + relative phase `δ`; the ISRO DFSAR RGB scattering composite (even/volume/odd bounce). |
| **Yamaguchi 4-component** | Full-pol decomposition into surface / double-bounce / volume / helix powers. |
| **Cloude-Pottier (H/A/α)** | Full-pol eigen-decomposition: entropy, anisotropy, mean scattering angle. |
| **L/S dual-frequency differential** | Comparing L vs. S scattering to infer depth: volume-like at L but surface-like at S ⇒ buried. |
| **σ⁰ (sigma-nought)** | Radar backscatter coefficient. |
| **SERD** | Single Bounce Eigenvalue Relative Difference (roughness discriminator; metaplan usage). |

## Terrain, thermal, physics

| Term | Meaning |
|---|---|
| **PSR** | Permanently Shadowed Region (no direct sunlight). |
| **Doubly-shadowed crater (DSC)** | Shielded from direct sun **and** secondary (scattered + thermal-IR) light → floor ~25 K vs. ~110 K. |
| **110 K threshold** | Upper limit for long-term water-ice thermal stability (the thermal gate). |
| **~25 K** | Typical doubly-shadowed floor temperature (the thermal sink for the rover). |
| **Lobate rim** | Rounded/flow-like crater rim morphology; associated with impact into ice-rich target (geomorphology gate cue). |
| **Golombek size-frequency (CFA)** | Rock size-frequency power law `N(>D)=k·exp(−q·D)` to predict sub-resolution boulders. |
| **Bekker terramechanics** | Wheel–soil model; slope energy cost scales **exponentially** (slip/sinkage in porous "fairy-castle" regolith). |
| **SS-SFS** | Secondary-Scattering Shape-from-Shading; recovers topography from faint indirect illumination. |
| **Descent-plume contamination** | Landing-engine exhaust scours/sublimates surface ice (Apollo 12 / Surveyor 3 precedent) → exclusion buffer. |
| **Maxwell-Garnett** | Dielectric mixing model, spherical inclusions (ice grains in host). |
| **Bruggeman / Polder–van Santen** | Dielectric mixing model, interstitial/random geometry. |
| **Depth-graded compaction correction** | Subtracting the depth-rising baseline ε (porosity decreases with depth) so compaction is not misread as ice. |
| **ε_eff / ε′ / ε″** | Effective / real / imaginary dielectric constant. |
| **Maximum safe dwell time** | How long the rover can sit at the ice before battery/temperature forces retreat. |
| **Thermal sprint / Lazarus dive** (retired framing) | Timed dark excursion with return to sunlight before thermal death. |

## Methods, algorithms, ML

| Term | Meaning |
|---|---|
| **A\*** | Heuristic shortest-path search (global planner backbone). |
| **D\* Lite** | Dynamic replanner for onboard, real-time hazard updates (production extension). |
| **Chance-constrained spatio-temporal planning** | Lamarre's method: plan over (x,y,time,SoC) with bounded failure probability. |
| **TOPSIS** | Multi-criteria ranking by distance from ideal/anti-ideal (landing-site ranking). |
| **WoE (Weights of Evidence)** | Bayesian data-driven terrain-safety prior (Cao 2022). |
| **MCDM / MCDA** | Multi-Criteria Decision Making/Analysis. |
| **PPO** | Proximal Policy Optimization (the RL algorithm; via `stable-baselines3`). |
| **Action masking / safety layer** | Hard constraint on RL policy actions (anti-toppling stability enforcement). |
| **Warm-start** | Initialising the RL policy toward the A* reference trajectory. |
| **Monte-Carlo envelope** | Sampling priors to produce a bounded (P5/P50/P95) estimate. |

## Artifacts (the data contract)

| Artifact | Meaning |
|---|---|
| `ice_confidence.tif` | Per-pixel ice confidence 0–1 (PRISM-Detect). |
| `depth_class.tif` | {shallow/deep} class per pixel (PRISM-Detect). |
| `hazard_cost.tif` / `hazard_uncertainty.tif` | Continuous hazard cost + its uncertainty (PRISM-Hazard). |
| `landing_candidates.geojson` | Ranked landing ellipses with attributes (PRISM-Site). |
| `route.geojson` / `dwell_time.json` | Timestamped route + max dwell (PRISM-Traverse). |
| `ice_volume_envelope.json` | {P5,P50,P95} m³ (PRISM-Volume). |

## Citation tags

| Tag | Meaning |
|---|---|
| **List A (V1–V14)** | Verified, safe to cite. |
| **List B** | Fabricated/deleted — never use. |
| **List C** | Plausible but unverified — do not present as literature-backed. |
| **`[proposed — our reasoning]`** | A design decision, not a literature claim. |
