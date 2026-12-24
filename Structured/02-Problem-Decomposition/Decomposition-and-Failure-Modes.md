# STEP 1 — DECOMPOSE

## 1.1 PSR & Doubly-Shadowed Crater Identification from Illumination + OHRC

**Obvious/Everyone-Will-Do-This Approach:**
Use a digital elevation model (DEM) with an illumination model (e.g., SPICE kernels for Chandrayaan-2's orbit) to compute permanent shadow maps. Overlay this with OHRC imagery to visually confirm craters within PSRs, then manually or semi-automatically identify "doubly shadowed" craters as those within PSRs that are additionally shielded by their own rim or adjacent topography from secondary illumination sources (e.g., scattered light, earthshine).

**Why It's Insufficient as a Standalone Solution:**

1.  **Secondary Illumination Ambiguity:** PSR boundaries derived from pure solar illumination models are a first-order approximation. In reality, PSRs receive secondary illumination from: (a) topographically scattered sunlight (hills, crater rims), (b) earthshine, and (c) reflection from nearby illuminated crater walls 【turn1search26】. A crater floor classified as "permanently shadowed" by a solar-only model may, in fact, receive enough secondary photons to raise its temperature above the ~110K threshold required for long-term ice stability, or at least to sublimate surface frost. The "doubly shadowed" concept implicitly requires accounting for *all* illumination sources, not just direct sunlight. An OHRC image, while capable of imaging shadowed regions at unprecedented resolution 【turn0search38】, captures only the instantaneous albedo and may not distinguish between primary and secondary illumination sources without a radiative transfer model.

2.  **OHRC's Interpretive Limitation in Complete Shadow:** While OHRC can image PSRs 【turn0search38】, the signal-to-noise ratio (SNR) is extremely low. Features like small boulders or subtle albedo variations related to ice (frost vs. regolith) may be at or below the noise floor. A naive visual identification of "doubly shadowed" areas from OHRC alone would be highly subjective and prone to false negatives (missing viable ice hosts) and false positives (interpreting noise or secondary illumination effects as indicative of a unique "doubly shadowed" environment).

3.  **The "Doubly Shadowed" Definition Itself is Non-Trivial:** The problem statement uses this term as a given, but the scientific literature indicates it's a specific, complex phenomenon. It refers to craters within PSRs that are *further* shielded from secondary illumination sources by their own deep geometry or by being nested within larger depressions 【turn0search0】【turn0search4】. Identifying them requires not just a shadow map, but a *multi-source illumination model* that traces rays from the Sun, Earth, and scatterscapes from surrounding topography. A simple solar illumination model + OHRC overlay cannot perform this differentiation. The failure mode is misclassifying a "singly shadowed" but still extremely cold crater as "doubly shadowed," or vice-versa, directly impacting the scientific validity of the ice search.

## 1.2 Subsurface Ice Signature Detection from DFSAR (Radar Polarimetry)

**Obvious/Everyone-Will-Do-This Approach:**
Process the DFSAR L-band and S-band data to compute Circular Polarization Ratio (CPR) and Degree of Polarization (DOP). Apply the textbook criterion: CPR > 1 and DOP < 0.13 to identify pixels/regions as potential subsurface ice. Create a binary ice probability map.

**Why It's Insufficient as a Standalone Solution:**

1.  **CPR > 1 is Necessary but Not Sufficient – The Roughness False Positive Problem:** Elevated CPR (>1) is caused by either coherent double-bounce scattering from a smooth interface over a subsurface dielectric contrast (ice) **OR** by wavelength-scale surface roughness and/or blocky, rocky surfaces that cause multiple scattering depolarization 【turn0search15】【turn0search46】. In a PSR, both scenarios are geologically plausible. The crater floor could be rough, rocky, and ice-free, yet still exhibit CPR > 1. Applying a single CPR threshold yields an unacceptably high false positive rate for ice, as rocky ejecta and impact melts are common in polar craters 【turn0search17】. The naive approach fails to discriminate between these two fundamentally different scattering mechanisms.

2.  **DOP < 0.13 is an Empirical, Not Physics-Based, Threshold:** The DOP threshold is derived from statistical analysis of Mini-RF data for specific craters 【turn1search8】. Its physical basis is that volume scattering from a heterogeneous icy regolith tends to depolarize the signal more than surface scattering, leading to lower DOP. However, DOP is also sensitive to: (a) system noise (lower SNR in shadows artificially depresses DOP), (b) surface roughness at scales smaller than the radar wavelength, and (c) the viewing geometry (incidence angle). A fixed DOP threshold does not account for these variables. For instance, a slightly noisy but smooth icy surface might have DOP > 0.13, while a very rough, rocky, ice-free surface could have DOP < 0.13 due to extreme depolarization from multiple scattering. The failure mode is misclassifying rough terrain as ice and missing smooth ice.

3.  **Single-Frequency (L or S band) Ambiguity:** Analyzing only one frequency band provides one dielectric sensitivity depth. L-band (~23 cm) probes deeper (~5-10m) while S-band (~10 cm) is shallower (~1-3m). Ice at different depths will produce different signatures. A naive single-band analysis cannot resolve the vertical distribution of ice. Furthermore, the dielectric constant of ice vs. regolith has a frequency dependence, which a single-band CPR/DOP analysis ignores. The failure mode is being unable to distinguish between a thin layer of pure ice and a thicker layer of ice mixed with regolith.

4.  **Ignoring the Full Polarimetric Information Content:** The DFSAR is a fully polarimetric instrument. Computing only CPR and DOP throws away the rich information contained in the full scattering matrix or Stokes vector. As noted in the literature, model-based decompositions (e.g., Yamaguchi, Freeman-Durden) can separate surface, double-bounce, and volume scattering contributions 【turn0search5】【turn0search11】. The naive CPR/DOP approach is a reductionist proxy for this full decomposition. Its failure mode is an inability to explicitly identify the *double-bounce scattering mechanism*, which is the more direct physical indicator of a subsurface planar interface (ice layer). A rough rocky surface will show high volume scattering, while an ice layer should show enhanced double-bounce. The naive approach conflates these.

## 1.3 Terrain Hazard & Roughness Characterization from OHRC

**Obvious/Everyone-Will-Do-This Approach:**
Generate a slope map from the best available DEM. Use OHRC imagery to visually identify boulders and estimate their size/frequency. Classify terrain as "safe" (low slope, few boulders) or "hazardous" (high slope, many boulders).

**Why It's Insufficient as a Standalone Solution:**

1.  **DEM Resolution and Accuracy Limitation:** The global lunar DEMs (e.g., LOLA) have a spatial resolution of ~10-20 meters/pixel. Slopes derived from these will miss hazards at the meter and sub-meter scale (small grabens, boulders, rocky outcrops) that are critical for rover and lander safety. For landing site assessment, a 10m resolution DEM can underestimate the true local slope by a factor of 2 or more if the terrain has roughness at smaller scales. The OHRC has ~0.25m resolution 【turn0search38】, but deriving a *accurate* high-resolution DEM from single-stereo-pair OHRC data in a PSR is extremely challenging due to low SNR and lack of texture. The naive approach's failure mode is using a too-coarse slope map that declares an area "safe" when it is, in fact, littered with 1-2m boulders or has steep, small-scale slopes.

2.  **Boulder Detection from Imagery is Non-Trivial:** While OHRC imagery is high-resolution, automatically detecting boulders is a well-known challenge in planetary science. Boulders often have low contrast against the regolith, especially in shadows where illumination is diffuse and low 【turn0search40】. Manual counting is subjective and unscalable. Simple thresholding or edge-detection algorithms produce excessive false positives (from shadows, small craters, noise) and false negatives (from boulders merging with background). The literature notes that many boulders are unresolvable or difficult to identify at available resolutions 【turn0search40】. The naive approach's failure mode is an unreliable and unquantified boulder density map, making terrain safety scores meaningless.

3.  **Conflating Surface Roughness at Different Scales:** For rover traverse, what matters is roughness at the wheel-base scale (~0.5-1m). For radar ice detection, roughness at the radar wavelength scale (~10-23 cm) is the confounding factor. A naive approach might use the same "roughness" metric for both, but they are physically different. OHRC can characterize meter-scale roughness (boulders, slopes) but not cm-scale roughness relevant to radar. The failure mode is not being able to quantitatively link the terrain hazard map (from OHRC) to the radar scattering model's roughness parameter, leaving a gap in the ice detection confidence.

## 1.4 Landing Site Safety Scoring (Terrain + Illumination + Science Value)

**Obvious/Everyone-Will-Do-This Approach:**
Define a grid over the region outside the target PSR. For each cell, assign a score based on: low slope (from DEM), low boulder density (from OHRC), proximity to the science target (the doubly shadowed crater), and total illumination duration (from a solar illumination model). Combine scores with equal weights or a simple weighted sum. Pick the site with the highest combined score.

**Why It's Insufficient as a Standalone Solution:**

1.  **Ignoring Communication (Earth Visibility) Constraints:** A landing site must have line-of-sight to Earth for communication during descent and surface operations. The polar location means Earth is near the horizon. A site near a large crater rim might have obstructed Earth visibility for critical periods. The naive approach completely omits this mission-critical constraint. Its failure mode is selecting a scientifically ideal but operationally infeasible site.

2.  **Static vs. Dynamic Illumination & Power Constraints:** The "total illumination duration" metric is a static, averaged number. For a solar-powered lander and rover, what matters is the *temporal pattern* of illumination: length of continuous sunlit periods, frequency of eclipse periods, and the angle of incidence (affecting solar panel efficiency). A site with 60% illumination but in short, frequent bursts is worse for power management than a site with 50% illumination in one long, continuous sunlit season. The naive approach fails to capture this temporal granularity, leading to a suboptimal site for power-positive rover operations.

3.  **Arbitrary and Unjustified Weighting:** Assigning equal weights to terrain safety, illumination, and science proximity implies they are equally important, which they are not. Mission failure due to a landing crash (terrain hazard) is far worse than slightly reduced science return. The weights should be derived from a rigorous multi-criteria decision analysis (MCDA) with stakeholder-defined priorities, not ad-hoc. The naive approach's failure mode is a scoring system that cannot be defended as mission-reliable.

4.  **Disregarding Traverse Feasibility to the Science Target:** A landing site might be safe and well-illuminated but located on the opposite side of a hazardous ridge from the target PSR. The naive proximity score (straight-line distance) is meaningless if the actual traverse is geometrically impossible or energetically prohibitive. This creates a false dependency between this step and the traverse planning step.

## 1.5 Rover Traverse Path Optimization (Hazard + Power Constraints)

**Obvious/Everyone-Will-Do-This Approach:**
Use a path planning algorithm (e.g., A* or Dijkstra's) on a grid. The cost function for each cell is a weighted sum of: distance to goal, slope penalty, and boulder density penalty. Find the least-cost path from the landing site to the PSR entrance.

**Why It's Insufficient as a Standalone Solution:**

1.  **Ignoring the Fundamental Energy Constraint of Solar Power in Shadows:** This is the most critical flaw. A solar-powered rover entering a PSR will eventually deplete its batteries if it cannot periodically return to sunlight to recharge. The naive cost function is static and energy-agnostic. It might plan a direct path through a PSR that is shorter in distance but leads to certain rover failure due to power loss. The path must be a *loop* or a *dead-reckoned excursion* with a guaranteed return to sunlight, or it must incorporate the rover's energy state as a dynamic variable. The failure mode is an infeasible traverse plan that kills the mission.

2.  **No Consideration for Communication Blackouts:** Inside a PSR, line-of-sight to Earth may be lost. The rover must either have pre-programmed autonomous capabilities or be able to store data for later transmission. The naive path plan doesn't account for communication windows or the need to relay data via an orbiter, which constrains path timing and location.

3.  **Static Hazard Map vs. Dynamic Uncertainty:** The terrain hazard map (slopes, boulders) derived from orbital data has inherent uncertainties. A boulder might be hidden in shadow, or a slope might be steeper than the DEM indicates. A robust traverse plan needs to incorporate uncertainty and have contingency branches, not just follow a single pre-computed path. The naive approach provides a single, brittle path.

4.  **Ignores Slip and Mobility Models:** A slope of 15° might be traversable on compact regolith but impassable on loose, deep regolith. The naive cost function uses slope as a proxy for mobility hazard without considering the regolith's mechanical properties (which are unknown) or the rover's specific slip model. The failure mode is planning a path over a slope that looks safe but causes excessive wheel slip and rover entrapment.

## 1.6 Ice Volume Estimation from Radar Backscatter/Dielectric Models

**Obvious/Everyone-Will-Do-This Approach:**
Use a radar backscatter model (e.g., the model from 【turn0search29】) that relates the measured backscatter coefficient (σ⁰) to the dielectric constant (ε) and roughness of the surface/subsurface. Assume a two-layer model (regolith over ice). Invert the model using the DFSAR-measured σ⁰ and an assumed regolith dielectric constant to solve for the thickness of the ice layer or the ice concentration within a volume. Integrate over the identified ice-bearing region to get total volume.

**Why It's Insufficient as a Standalone Solution:**

1.  **Severe Non-Uniqueness in the Inverse Problem:** Radar backscatter is a function of *at least* three unknown parameters: the dielectric constant of the regolith (ε_r), the dielectric constant of the subsurface material (ε_i, e.g., ice), and the surface/interface roughness (rms height, correlation length). We measure one value (σ⁰) or a few polarimetric parameters at one or two frequencies. This is a heavily underdetermined system. There are infinite combinations of (ε_r, ε_i, roughness, ice thickness) that can produce the same radar signature. The naive approach "solves" this by assuming fixed values for ε_r and roughness, but these are major sources of error. The failure mode is a volume estimate that is entirely model-dependent and has unquantified error bars, likely spanning orders of magnitude.

2.  **Ignoring the Complexity of the "Ice" Target:** The subsurface material is unlikely to be a pure, homogeneous slab of ice. It is more plausibly a mixture of ice grains and regolith particles (ice-cemented regolith) with varying ice concentration, porosity, and depth distribution. The dielectric constant of this mixture is given by mixing laws (e.g., Maxwell-Garnett, Bruggeman), which depend on the geometry of the mixing. The naive two-layer model is a gross simplification. Its failure mode is misinterpreting the radar signature of a low-concentration, deep ice mixture as a high-concentration, shallow ice layer, leading to a vastly overestimated extractable resource volume.

3.  **Lack of Ground Truth for Validation:** The model requires calibration. Without in-situ data (from a mission like this rover), the assumptions in the backscatter model (e.g., the exact roughness spectrum, the validity of the small perturbation method or integral equation model used) cannot be validated. The naive approach produces a number but provides no estimate of its confidence. A judge or mission planner would rightfully ask: "How do you know your volume estimate is within a factor of 10, 100, or 1000 of the truth?" The naive approach cannot answer this.

4.  **Not Leveraging the Full DFSAR Capability:** The DFSAR's dual-frequency (L and S band) capability is key to constraining the vertical profile of dielectric constant. L-band senses deeper; S-band is more sensitive to the near-surface. The ratio or difference in their backscatter can break some of the non-uniqueness. A naive single-band or simple dual-band analysis (e.g., just comparing CPR at L and S) does not fully exploit this. The failure mode is a volume estimate with far larger uncertainty than a sophisticated joint inversion would allow.

## 1.7 Summary of Hidden/Oversimplified Sub-Problems

The official "Expected Workflows" hides or glosses over several critical, interdependent technical challenges:

*   **The "Doubly Shadowed" Definition and Identification (1.1):** Requires a multi-source illumination model beyond simple solar geometry.
*   **Radar Scattering Mechanism Disambiguation (1.2):** CPR/DOP are proxies; the core challenge is separating double-bounce (ice) from volume/rough scattering (rock).
*   **Radar-Roughness-Terrain Linkage (1.3):** The roughness that confounds ice detection is not directly measurable by OHRC and must be inferred or co-estimated.
*   **Dynamic, Mission-Level Constraints (1.4, 1.5):** Landing site and traverse planning must be coupled and consider temporal illumination/power cycles and communication, not just static maps.
*   **The Ill-Posed Nature of Volume Estimation (1.6):** Requires moving beyond simple two-layer models to probabilistic or multi-frequency joint inversions with uncertainty quantification.
*   **Data Fusion & Uncertainty Propagation (Overall):** The pipeline must not just pass maps forward but must propagate uncertainties (e.g., from ice detection confidence to traverse risk assessment) to make robust decisions.

**Pipeline Dependency Issue Identified:** The most critical interface is between **Ice Detection (1.2)** and **Traverse Planning (1.5)**. The ice detection step outputs a *probability map* or *confidence map* of ice presence, not just a binary mask. The traverse planner must use this confidence to weigh the scientific value of reaching a specific point against the hazard and energy cost. A binary "ice/no-ice" map from a naive detector provides no gradient for the planner to optimize against. The pipeline needs a translation layer that converts radar-derived ice *likelihood* into a *science utility function* for the traverse planner.