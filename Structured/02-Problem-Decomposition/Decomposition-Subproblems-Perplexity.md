Step 1 — Decomposition (detailed; do not proceed to literature search until you confirm)

Below I break the hackathon problem into distinct technical sub-problems, and for each I give: (A) a precise statement of the sub-problem, (B) the "obvious/everyone-will-do-this" approach, and (C) why that obvious approach is insufficient — with explicit failure mechanisms, edge cases, and what additional measurements or logic would be required to fix each failure. Review this decomposition and confirm it before I spend the literature search budget on the specific sub-problems below.

1) PSR and “doubly-shadowed crater” identification and geometric characterization
A. Problem statement
- From OHRC images, DEMs and illumination models, identify which small craters within the south polar PSR are truly “doubly shadowed” (no direct or indirect sunlight for long periods), map their extents, and produce per-pixel time-averaged illumination (insolation) and thermal-stability metrics for mission timescales and seasonal variations.
B. Obvious approach
- Run a solar illumination simulation using a high-resolution DEM (e.g., LRO-LOLA or a fused DEM), compute direct-sun visibility over an annual (or libration) cycle, and flag pixels with near-zero integrated insolation as PSR/doubly-shadowed; supplement with OHRC visual confirmation of persistent darkness and albedo cues.
C. Why that is insufficient (failure mechanisms and edge cases)
- DEM errors and vertical offset bias at polar latitudes: small (<10 m) elevation errors produce large shadowing differences near steep rims; this creates false-positive PSR pixels (false PSR) or false negatives. Mechanism: a rim error shifts the horizon angle and thus shadow footprint non-linearly at high incidence angles.
- Local scattering of “diffuse” illumination: even if direct solar rays never strike a pixel, scattered thermal or reflected light from adjacent illuminated slopes (or Earthshine during certain libration states) can raise temperature enough to affect volatile stability — simple direct-sun binary masks miss this. Mechanism: radiative transfer and multiple scattering off rough slopes produce non-negligible photon/thermal flux.
- Temporal sampling / libration: “doubly shadowed” is often defined on geologic timescales; an annual simulation may miss rare but mission-critical illumination windows (e.g., months-long transient illumination) or misclassify a pixel if time-domain sampling is coarse. Mechanism: aliasing of short sunlight windows into the temporal average.
- Imaging glare and sensor noise: OHRC can’t image inside PSR directly; detection relies on rim geometry seen from above — leads to ambiguous crater floor boundaries. Mechanism: imaging dynamic range and incidence geometry hide subtle lobate morphology.
- Resulting requirement: need error-quantified DEMs (uncertainty maps), physical radiative-transfer estimates of diffuse illumination/thermal flux, and temporal sampling at fine resolution; produce probabilistic PSR labels rather than binary.

2) Subsurface ice detection from DFSAR polarimetric signatures (CPR, DOP, decomposition)
A. Problem statement
- Using Chandrayaan-2 DFSAR polarimetric L- and S-band data, detect radar signatures indicative of buried/volumetric ice (top ~5m) within the doubly shadowed crater floors, separating them from rough-rock and blocky regolith.
B. Obvious approach
- Compute CPR and DOP maps from full-polarimetric DFSAR; apply thresholds (e.g., CPR>1 and DOP<0.13) to flag volumetric scattering consistent with subsurface ice; validate visually with lobate rims and morphological cues.
C. Why that is insufficient (failure mechanisms and edge cases)
- CPR ambiguity: high CPR can also come from surface or near-surface roughness, blocky ejecta, or coherent surface multiple scattering (e.g., megaregolith), especially in crater interiors where rock abundance may be high. Mechanism: surface double-bounce and dihedral features (boulder–cliff combinations) produce similar circular polarization reversal.
- DOP instability: DOP's sensitivity depends on SNR and instrument calibration; low DOP thresholding is sensitive to thermal noise, cross-talk, and calibration drift. Mechanism: receiver calibration error or residual Mueller matrix cross-coupling can artificially lower DOP.
- Frequency- and depth-sensitivity trade-offs: L-band penetrates deeper (~meters) than S-band but also interacts with blocky structure differently; a single threshold across bands ignores this variable penetration and scattering regime. Mechanism: volume scattering strength scales nonlinearly with dielectric contrast, frequency, and porosity.
- Dielectric ambiguity: scattering consistent with ice could also be due to high-porosity, low-density regolith with mineral contrasts; radar alone gives degeneracy between ice concentration and porosity/density. Mechanism: the same backscatter level can be modeled with different combinations of dielectric constant and volume fraction.
- Spatial correlation with morphology: CPR>1 pixels clustered near crater rims may reflect ejecta mixing rather than local subsurface ice; naive thresholding misattributes origin. Mechanism: ballistic emplacement of blocks increases roughness locally.
- Resulting requirement: need multi-parameter polarimetric decomposition (Cloude-Pottier, Freeman-Durden), calibration-robust DOP estimation with SNR-corrected thresholds, band-consistent modeling, and integration with geology (morphology, context) to reduce false positives; quantify detection uncertainty.

3) Terrain hazard and surface roughness characterization from OHRC/DEM
A. Problem statement
- From OHRC high-resolution imagery and DEM-derived slopes, estimate rover-scale hazards: slopes, boulder density and size distribution, fines vs bedrock exposures, and small-scale roughness relevant to rover traversal and landing touchdown (tens of cm to meters).
B. Obvious approach
- Compute slope, aspect, and curvature from DEM; segment OHRC images to detect boulders via edge detection / blob analysis; create risk layers (slope>15°, boulder density>threshold).
C. Why that is insufficient (failure mechanisms and edge cases)
- DEM resolution vs hazard scale mismatch: available DEMs (LOLA, and fusion products) often have ~10s of meters per pixel; rover hazards (boulders, 0.5–3 m) are sub-pixel and invisible in DEM slopes. Mechanism: aliasing — unresolved roughness appears as noisy small slope changes or is entirely missed.
- Optical shadowing in OHRC: boulder detection relies on illuminated shadows; for PSRs/near-rim areas variable illumination prevents consistent detection. Mechanism: lack of direct illumination inside PSR means OHRC has no data on crater floor or boulders; rim-observed boulders may not represent floor.
- False positives from texture and outcrops: rocky outcrops with fractures create features that standard segmentation marks as boulders but are non-traversable slopes rather than discrete obstacles. Mechanism: segmentation conflates texture with discrete obstacle geometry.
- Ground-truth absence: there are few validated per-site datasets mapping boulder size distribution to image/radar signatures for polar craters; models lack calibration. Mechanism: lack of labeled training data and in-situ validation.
- Resulting requirement: fuse multi-source proxies for small-scale roughness (polarimetric radar-derived roughness metrics such as SERD / T-ratio, multi-angle OHRC when available, shadow-cast statistics from rim illumination, and stereo sub-pixel roughness estimation methods) and produce probabilistic hazard maps with explicit scales and detection limits.

4) Landing-site safety scoring and scientific-value balancing
A. Problem statement
- Given ice probability maps, hazard maps, illumination/time-to-charge constraints, and communication/terrain constraints, score candidate landing sites for safety and science value and select one landing ellipse.
B. Obvious approach
- Define weighted sum score = w1*(ice probability) - w2*(hazard metric) + w3*(illumination availability) and pick site with max score subject to slope and roughness constraints; produce a static ellipse.
C. Why that is insufficient (failure mechanisms and edge cases)
- Nonlinear hazard thresholds: certain hazards are binary (e.g., cliff or deep crater) and cannot be penalized linearly; additive scoring may hide unacceptable localized features within an otherwise good average. Mechanism: averaging over ellipse area masks local show-stoppers.
- Time-varying power constraints: illumination is not constant; a site with short daily sunlight but a nearby local peak enabling occasional power may be preferable to a uniformly dark site, which a static weighted sum might not capture. Mechanism: different mission power strategies (RTG vs solar) require different constraints.
- Landing ellipse interaction with traverse: scoring only landing safety ignores traverse feasibility to target; best-scored landing site may require an infeasible traverse across hazardous terrain. Mechanism: decoupled optimization creates infeasible mission plans.
- Need to consider mission constraints explicitly: glide range, landing accuracy, communication geometry (line-of-sight to orbiter or Earth), and contingency plans. Mechanism: operational constraints may disqualify otherwise optimal sites.
- Resulting requirement: use a constrained multi-objective optimization or Pareto frontier approach with hard constraints (localized hazard thresholds) and linked traverse feasibility (see next sub-problem).

5) Rover traverse path optimization under hazard and power constraints
A. Problem statement
- Plan a safe, energy-feasible path from the chosen landing ellipse to the target doubly-shadowed crater and back (if required), minimizing risk and mission time while guaranteeing power/survival constraints (e.g., solar charging windows, thermal limits) and avoiding show-stopper hazards.
B. Obvious approach
- Build a cost surface combining hazard probability, slope, and energy cost (slope-dependent energy) and run A*/Dijkstra or an optimal-control shortest-path solver to find the min-cost path.
C. Why that is insufficient (failure mechanisms and edge cases)
- Uncertainty propagation: hazards and ice locations are probabilistic — deterministic path planning ignores risk of encountering unforeseen obstacles, which in a PSR can be mission-ending. Mechanism: single-route plans lack replanning strategy or contingency.
- Power-time coupling and windows: energy availability depends on time-of-day along traverse (sunlighting windows along path), and shortest path length may cross long dark valleys with zero recharge potential. Mechanism: energy model must be time-expanded (state = position + time + battery level); naive static cost fails.
- Localization and perception gaps: parts of traverse cross regions with low map confidence (e.g., inside PSR or below imaging coverage), requiring exploration-planning vs pre-planned path. Mechanism: planning must include sensing actions and expect partial observability.
- Terrain scale mismatch: cost surfaces derived from coarse layers may hide sub-meter obstacles that cause path failure; there's need for site-specific motion primitives and probabilistic traversal risk models. Mechanism: micro-hazard causes immobilization yet is undetected.
- Resulting requirement: use stochastic/time-expanded planning (POMDP-like or risk-bounded MDP), include charging windows (time-dependent costs), plan for online replanning with local perception and safe fallback zones; quantify mission success probability.

6) Ice volume estimation in top ~5 meters using radar backscatter + dielectric modeling
A. Problem statement
- Using DFSAR backscatter (L/S bands), polarimetric decompositions, and geologic context, estimate the ice fraction and volume within the upper ~5 meters of regolith inside the target crater and produce uncertainty bounds.
B. Obvious approach
- Translate radar backscatter to dielectric constant using empirical or analytic models; assume a two-component mixture (regolith + pure ice), invert a radiative transfer or effective-medium model to derive ice mass fraction; multiply by bulk density and crater-excavated volume to get mass/volume.
C. Why that is insufficient (failure mechanisms and edge cases)
- Non-uniqueness of inversion: the same backscatter/polarimetric signature can be produced by combinations of porosity, ice fraction, grain size, and rock content. Mechanism: many-to-one mapping from physical state (dielectric mixing model) to radar observables.
- Vertical layering and heterogeneous mixing: radar response mixes contributions from surficial desiccated layer over ice-rich patches; simple homogeneous mixing models bias estimates. Mechanism: shallow dry “lag” can mask volumetric signature or reduce backscatter from deeper ice layers, changing effective penetration depth.
- Unknown ice grain geometry and purity: effective medium mixing (Maxwell-Garnett vs Bruggeman) selection matters; assuming pure ice may overestimate ice volume if volatiles are mixed with regolith or present as pore ice. Mechanism: dielectric constant of mixture depends strongly on inclusion geometry and connectivity.
- Calibration and penetration depth uncertainties: penetration depth depends on loss tangent (frequency, temperature), which at 25K in PSR will differ substantially from lab room-temperature values; using nominal loss tangents gives biased depth estimates. Mechanism: temperature dependence of dielectric properties of ice/regolith.
- Resulting requirement: use a layered radiative transfer forward model with parameterized layering and porosity, perform Bayesian inversion (MCMC) to obtain posterior distributions over ice fraction and depth, integrate multi-frequency (L + S) constraints to reduce degeneracy, and propagate DEM-constrained volume geometry.

7) Cross-validation, uncertainty quantification, and false-positive control
A. Problem statement
- Produce detection confidence per-pixel and per-feature, quantify false-positive risk, and provide hypothesis tests / validation where ground truth is absent.
B. Obvious approach
- Cross-check radar-based ice zones against morphological cues and known control regions (e.g., crater interiors where ice is unlikely); report simple confusion matrix from selected control samples.
C. Why that is insufficient (failure mechanisms and edge cases)
- Lack of ground truth: no in situ measurements at these specific craters means validation via Earth-orbiter datasets has limited discriminative power. Mechanism: biases in control samples across latitudes and terrain types.
- Covariate shift across datasets: models calibrated on Mini-RF or LRO observations may not apply to DFSAR polarimetry at different frequencies/resolutions. Mechanism: instrument-dependent sensitivities change thresholds and decompositions.
- Statistical overconfidence: threshold-based classification with no full posterior leads to over-confident claims that judges will challenge. Mechanism: unquantified instrument and model uncertainties.
- Resulting requirement: develop synthetic forward models to simulate expected radar/polarimetric responses for a wide range of parameter combinations to compute detection ROC curves, inject instrument noise and calibration uncertainty, and report posterior-based confidence intervals and mission success probabilities.

Meta-note on dependencies and priorities
- Several sub-problems are strongly coupled: (2) ice detection and (6) ice-volume estimation share the radar forward model and need multi-frequency fusion; (1) PSR identification is a prerequisite for (2) because thermal environment affects dielectric properties; (3) hazard mapping needs additional radar-derived roughness proxies to make up for OHRC blind spots; (5) path planning must consume uncertainty outputs from (3) and (2) in a time-aware way.
- Before I spend the search budget, confirm that this sub-problem list matches what you want researched. If you'd like me to add/remove/merge any sub-problems (e.g., explicitly include orbiter-communication geometry, thermal modeling for rover survival, or radar calibration and instrument Mueller-matrix correction as its own sub-problem), say so now. Once you confirm, I will run targeted literature searches for 5–7 concrete papers per confirmed sub-problem (Step 2), list them with full details (method, quantitative results), and then proceed to the deep synthesis steps you asked for. 

Caveat on tool usage and citations
- Per the research plan I will use Chandrayaan-2 DFSAR/ISRO/PRL reports and recent peer-reviewed articles as primary sources; confirm that you want emphasis on the most recent Chandrayaan-2 DFSAR literature (2025–2026), or if I should widen the scope to include Mini-RF, LRO, and terrestrial polarimetric radar studies for subsurface ice analogs as well.