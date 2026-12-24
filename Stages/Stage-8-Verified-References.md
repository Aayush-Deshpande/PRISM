# Stage 8 — Verified References & Citation Discipline

> **CRITICAL: Only cite from List A. Demote List B claims to "our own reasoning." Confirm List C before presenting as literature-backed.**

---

## Citation Discipline Rule

Every single number, claim, and threshold presented in the PPT must be either:
- Cited from **List A** (verified, real paper), OR
- Explicitly tagged as **"our proposed reasoning"** / **"[proposed — our design decision]"**

Do NOT re-introduce fabricated accuracy figures or unmatched citations. A domain judge will catch them in Q&A.

---

## List A — VERIFIED (Safe to Cite)

| Code | Citation | Key finding | Notes |
|---|---|---|---|
| **V1** | O'Brien, P. & Byrne, S. (2022). **"Double Shadows at the Lunar Poles."** *Planetary Science Journal* 3:258. adsabs: 2022PSJ.....3..258O | Real numbers: doubly-shadowed area ≈ 1.47 km² (N) / 5.37 km² (S) at 30 m scale | Title was wrong in KB; "~0.04% / ~600 m" is NOT in this paper — deleted |
| **V2** | Sahu, C. et al. (2025). **"Secondary scattering shape from shading for precise terrain reconstruction of the lunar PSRs."** ResearchGate 388784374; arXiv 2604.17436 | Sub-metre terrain reconstruction in PSRs via SS-SFS | "Sub-meter vertical accuracy" qualitative only; specific RMSE needs verification |
| **V3** | Sahu, C. et al. (2025). **"Integrated Analysis of Water Ice Detection in Erlanger Crater, Lunar NORTH Pole: Chandrayaan-1 Mini-SAR and Chandrayaan-2 DFSAR."** *Remote Sensing* 17(1):31 | Mini-SAR + DFSAR combined ice detection | **Crater is NORTH pole, not South** — do not apply directly; "FPR 22%→8%" figure is fabricated — deleted |
| **V4** | Sinha, R.K. et al. (2026). **"Subsurface ice in doubly shadowed craters as revealed by Chandrayaan-2 DFSAR."** *npj Space Exploration*. nature.com/articles/s44453-026-00038-9 | **Signatures in 4 craters; strongest in a 1.1 km Faustini crater with lobate rim; criterion CPR > 1 & DOP < 0.13** | "47% of Faustini's interior" figure is unconfirmed — flag/remove |
| **V5** | Li, S. et al. (2018). **"Direct evidence of surface-exposed water ice in the lunar polar regions."** *PNAS* 115(36):8907 | M³ + LOLA + Diviner multi-sensor cross-validation | Cite multi-sensor validation qualitatively; "10⁻⁴% false-positive" phrasing is loose |
| **V6** | Lamarre, O. & Kelly, J. (2024). **"Safe Mission-Level Path Planning for Exploration of Lunar Shadowed Regions by a Solar-Powered Rover."** arXiv 2401.08558 | Chance-constrained spatio-temporal planning backbone for PRISM-Traverse | Year corrected 2025 → 2024 |
| **V7** | Lamarre, O. et al. (2023). **"Recovery Policies for Safe Exploration of Lunar PSRs by a Solar-Powered Rover."** arXiv 2307.16786 | Recovery/contingency policies; stochastic reachability | "72% → 94% success" figure needs verification |
| **V8** | Fa, W., Wieczorek, M. & Heggy, E. (2011). **"Modeling polarimetric radar scattering from the lunar surface."** *JGR Planets* 10.1029/2010JE003649 | Physical forward model for radar-to-dielectric inversion | Cite for forward model only; specific CPR sensitivity numbers need verification |
| **V9** | Kumar, A. et al. (2026). **"Sub-metre Lunar DEM Generation and Validation from Chandrayaan-2 OHRC Multi-View Imagery Using an Open-Source Pipeline."** arXiv 2604.01032 | OHRC ~20–30 cm/pixel; sub-metre DEM via open-source photogrammetry | Verified |
| **V10** | Peña-Asensio, E. et al. (2024). **"Evaluating potential landing sites for the Artemis III mission using a multi-criteria decision making approach."** *Acta Astronautica*. arXiv 2406.19863 | **GIS-MCDM + TOPSIS** ranking | KB wrongly attributed AHP/OWA — corrected to TOPSIS; invented weights removed |
| **V11** | Hayne, P.O. et al. (2021). **"Micro cold traps on the Moon."** *Nature Astronomy* 5:169. arXiv 2005.05369 (PDF in folder 08) | ~10–20% of cold-trap area is in micro cold traps; thermal stability model | KB mis-cited this as Science Advances PMC12998505 — corrected |
| **V12** | Cao, Y. et al. (2022). **"Selection of Whole-Moon Landing Zones Based on Weights of Evidence and Fractals."** *Remote Sensing* 14(18):4623 | **84% of known landing sites fall in "suitable" WoE zones** — confirmed real number | "and Fractals" in subtitle restored |
| **V13** | Bhiravarasu, S.S. et al. (2021). **"Chandrayaan-2 DFSAR: Performance Characterization and Initial Results."** arXiv 2104.14259 (PDF in folder 08) | DFSAR instrument calibration/performance | Cite only for instrument performance — not specific cross-talk coefficient values |
| **V14** | Raney, R.K. et al. (2012). **m-χ / m-δ decomposition for lunar hybrid-pol radar (Mini-RF).** *JGR Planets* | Real anchor for m-δ ice-vs-rock discrimination | Verified in project |

---

## List B — DELETE / FABRICATED (Do NOT Use)

| As cited | Problem | Action |
|---|---|---|
| **Virupakshappa, K. (2026), "Empirical Evaluation of S-band Radar Polarimetric Response," PSJ ae6fa4** | No matching lunar paper found; only terrestrial weather-radar papers exist | **DELETE.** Rock CPR 2–4 thresholds it supports must be demoted to "proposed/unverified" unless re-anchored to Fa (2011) |
| **"Scattering mechanism-based algorithm for improved mapping of water-ice deposits…" (2015), "78% accuracy, 22% FPR"** | Title does not resolve to a real publication; the 78%/22% figures are invented. Real underlying technique is Raney m-χ/m-δ (V14) | **DELETE the fake citation and the numbers.** Keep the m-δ decision-tree *idea* tagged "based on Raney m-χ (V14) — our reasoning." |
| **All fabricated accuracy/precision figures**: AP 0.72→0.58, F1 0.87, Pd>0.35/Pv<0.4, H 0.5–0.7, ε'=1.93^ρ with RMSE 0.3, ±0.8 m / ±15% LUT uncertainties, "FPR 22%→8%", "28% energy reduction", "72%→94%"| Generic-titled, no URLs, suspiciously clean numbers | **STRIP completely.** Where the underlying real paper exists, cite the verified version from List A and state results qualitatively. |

---

## List C — NEEDS VERIFICATION (Do Not Cite as Literature-Backed Until Confirmed)

| Citation | Status |
|---|---|
| Lucey, P. et al. (2026), "Impact of DEM Resolution on Illumination and Thermal Stability," *AJ* — "1 m DEMs find 15% more cold traps / 5.85 m RMSE" | Plausible; not live-verified |
| Barker, M. et al. (2025), "Luminance Within Lunar PSRs," *JASS* | Not verified |
| Singh, R. et al. (2024), "Automated Lunar Crater Identification with Chandrayaan-2 TMC-2," *Remote Sensing* — "86.91% accuracy" | Not verified |
| Mishra, S.K. et al. (2023), "Age estimation and boulder population analysis … OHRC," *PSS* — ">8500 boulders, down to 0.75 m" | Not verified |
| Wang, Y. et al. (2023), "Selection of Lunar South Pole Landing Site … Fuzzy Cognitive Maps." | Not verified; the Fuzzy Cognitive Map approach was demoted to optional sensitivity check |
| Fa, W. et al. (2010), "Modeling radar scattering from icy lunar regoliths," *JGR* 10.1029/2009JE003368 | Likely real; verify before citing specific numbers |

---

## Papers Confirmed in `08-References/Papers/` Folder

| Filename | Maps to |
|---|---|
| `s44453-026-00038-9*.pdf` | Sinha 2026 (V4) ✅ |
| `2104.14259v1*.pdf` | Bhiravarasu 2021 (V13) ✅ |
| `2005.05369v1.pdf` | Hayne 2021 "Micro cold traps" (V11) ✅ |
| `161-Umesh_POLINSAR_MONDAY_KHATI.pdf` | ESA POLINSAR DFSAR polarimetry presentation (verify bibliographic form) |
| `049.pdf`, `20140016774.pdf`, `science_results_from_ch-2.pdf`, `SVRTA_Essential_Papers_and_Links.pdf` | Supporting — identify before citing |

---

## Additional High-Value References (From Our Research)

| Citation | Key claim | URL |
|---|---|---|
| Taylor & Francis Online (2025) — *"Shallow subsurface water-ice distribution in the lunar south..."* | PM4W multi-metric polarimetric method; validates m-χ + terrain + temperature approach | https://www.tandfonline.com/doi/full/10.1080/10095020.2025.2526678 |
| ResearchGate 353969122 — *"Dielectric Constant Estimation of Lunar Surface Using Mini-RF and Chandrayaan-2 SAR Data"* | Direct ε estimation from SAR — supports Stage 2 of PRISM-Volume | https://www.researchgate.net/publication/353969122 |
| arXiv 2104.14259 — *"Chandrayaan-2 Dual-Frequency SAR (DFSAR): Performance Characterization and Initial Results"* | DFSAR characterisation (same as V13) | https://arxiv.org/abs/2104.14259 |

---

## Common Gotchas for Q&A

| Question a judge might ask | Correct answer |
|---|---|
| "What polarizations did you have in the DFSAR data?" | Need to check the supplied product; if full-pol (HH/HV/VH/VV) → Yamaguchi; if hybrid/compact-pol → m-χ. Do not claim Yamaguchi if full-pol data wasn't confirmed. |
| "Show the Golombek curve fitting" | Must show the actual curve-fitting from OHRC boulder counts, not just cite the name. |
| "Show the Maxwell-Garnett equation and inputs" | Must show the equation, the dielectric constant of both end-members, and the inversion calculation. "12% ice" without this is indefensible. |
| "What is the 47% figure for Faustini?" | That figure is **unconfirmed**. The Sinha 2026 paper confirmed signatures in 4 craters; the area percentage needs verification. |
| "How accurate is your volume estimate?" | It is a **95% envelope (P5–P95)**, not a single number, because the inversion is non-unique. The compaction correction prevents the most common physical error. |
