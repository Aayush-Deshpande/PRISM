# Verified Reference List (Citation Integrity Pass — Step 1)

**Status of this document:** This is the cleaned, authoritative reference list produced by live-verifying citations against real sources. It supersedes the embedded reference lists in `03-Literature-Review` and `04-Methodology-and-Synthesis` wherever they conflict.

**Verification method:** Each load-bearing citation was checked via live web search for a real title, author, venue, and resolvable identifier. Verdicts use three tags:
- **VERIFIED** — resolves to a real paper; any altered title/number has been corrected here.
- **DELETE / FABRICATED** — no real source matches as cited, or the quantitative claim is invented; the dependent claim must be demoted to "proposed/unverified — our own reasoning."
- **NEEDS VERIFICATION** — plausible and likely real, but I did not complete a live check; **must not be presented as literature-backed in the PPT until confirmed.**

**Honesty flag:** I live-verified ~15 of the most load-bearing citations. I did **not** exhaustively verify every citation in the metaplan tables or the groq compendium; those are marked NEEDS VERIFICATION rather than asserted. Do not treat a NEEDS-VERIFICATION entry as solid.

---

## A. VERIFIED — safe to cite (corrections applied)

| # | Corrected citation | Identifier | Correction vs. KB as written |
|---|---|---|---|
| V1 | O'Brien, P. & Byrne, S. (2022). **"Double Shadows at the Lunar Poles."** *Planetary Science Journal* 3:258 | adsabs 2022PSJ.....3..258O | Title was wrong ("Doubly Shadowed Regions…"). **Real numbers: doubly-shadowed area ≈ 1.47 km² (N) / 5.37 km² (S) at 30 m scale.** The KB's "~0.04% / ~600 m" is NOT in this paper — **deleted.** |
| V2 | Sahu, C. et al. (2025). **"Secondary scattering shape from shading for precise terrain reconstruction of the lunar PSRs."** | ResearchGate 388784374 (2025); related arXiv 2604.17436 | Year corrected 2023 → 2025. "Sub-meter vertical accuracy" kept qualitatively; the specific RMSE figure is NEEDS VERIFICATION. |
| V3 | Sahu, C. et al. (2025). **"Integrated Analysis of Water Ice Detection in Erlanger Crater, Lunar NORTH Pole: … Chandrayaan-1 Mini-SAR and Chandrayaan-2 DFSAR."** *Remote Sensing* 17(1):31 | mdpi.com/2072-4292/17/1/31 | **Crater is NORTH pole, not South** (KB error). Sensors are **Mini-SAR + DFSAR** (not "Mini-RF + LEND"). The "FPR 22% → 8%" figure is **fabricated — deleted.** |
| V4 | Sinha, R.K. et al. (2026). **"Subsurface ice in doubly shadowed craters as revealed by Chandrayaan-2 DFSAR."** *npj Space Exploration* | nature.com/articles/s44453-026-00038-9 (PDF in folder 08) | VERIFIED. Real result: signatures in **4 craters**, strongest in a **1.1 km Faustini crater** with lobate rim; criterion **CPR > 1 & DOP < 0.13**. The "47% of Faustini's interior" figure is **unconfirmed — flag/remove.** |
| V5 | Li, S. et al. (2018). **"Direct evidence of surface-exposed water ice in the lunar polar regions."** *PNAS* 115(36):8907 | pnas.org/content/115/36/8907 | VERIFIED (M³ + LOLA + Diviner). The "10⁻⁴% false-positive" phrasing is loosely stated — cite the multi-sensor cross-validation qualitatively. |
| V6 | Lamarre, O. & Kelly, J. (2024). **"Safe Mission-Level Path Planning for Exploration of Lunar Shadowed Regions by a Solar-Powered Rover."** | arXiv 2401.08558 | VERIFIED. Year 2025 → 2024. Chance-constrained spatio-temporal planning + stochastic reachability. |
| V7 | Lamarre, O. et al. (2023). **"Recovery Policies for Safe Exploration of Lunar PSRs by a Solar-Powered Rover."** | arXiv 2307.16786 | VERIFIED. Recovery/contingency policies. (The "72% → 94% success" figure is NEEDS VERIFICATION against the paper text.) |
| V8 | Fa, W., Wieczorek, M. & Heggy, E. (2011). **"Modeling polarimetric radar scattering from the lunar surface…"** *JGR Planets* | 10.1029/2010JE003649 | VERIFIED (real forward-model paper). Specific sensitivity numbers (CPR shifts) are NEEDS VERIFICATION against the text. |
| V9 | Kumar, A. et al. (2026). **"Sub-metre Lunar DEM Generation and Validation from Chandrayaan-2 OHRC Multi-View Imagery Using an Open-Source Pipeline."** | arXiv 2604.01032 | VERIFIED. (OHRC ~20–30 cm/pixel; sub-metre DEM via open-source photogrammetry.) |
| V10 | Peña-Asensio, E. et al. (2024). **"Evaluating potential landing sites for the Artemis III mission using a multi-criteria decision making approach."** *Acta Astronautica* | arXiv 2406.19863 | VERIFIED. **Method is GIS-MCDM + TOPSIS** — the KB's "AHP + WLC/OWA, 1247 sites, weights 0.35/0.25/0.15…" attribution is **wrong; corrected to TOPSIS** and the invented weights removed. |
| V11 | Hayne, P.O. et al. (2021). **"Micro cold traps on the Moon."** *Nature Astronomy* 5:169 | s41550-020-1198-9 / arXiv 2005.05369 (PDF in folder 08) | VERIFIED. **The KB mis-cited this as "Searching for surficial water ice… Science Advances, PMC12998505" — corrected.** Key real result: ~10–20% of cold-trap area is in micro cold traps. |
| V12 | Cao, Y. et al. (2022). **"Selection of Whole-Moon Landing Zones Based on Weights of Evidence and Fractals."** *Remote Sensing* 14(18):4623 | mdpi.com/2072-4292/14/18/4623 | VERIFIED. Subtitle "and Fractals" restored. **84% of known landing sites fall in "suitable" zones — confirmed real number.** |
| V13 | Bhiravarasu, S.S. et al. (2021). **"Chandrayaan-2 DFSAR: Performance Characterization and Initial Results."** | arXiv 2104.14259 (PDF in folder 08) | VERIFIED (earlier in project). Cite only for instrument calibration/performance — **not** for specific cross-talk coefficient values (those remain unconfirmed). |
| V14 | Raney, R.K. et al. (2012). **m-χ / m-δ decomposition for lunar hybrid-pol radar (Mini-RF).** *JGR Planets* | (Byrgius A, Goldschmidt precedent) | VERIFIED (earlier in project). This is the real anchor for the "m-δ ice-vs-rock discrimination" idea that folder-03 Paper 5 mis-attributed. |

---

## B. DELETE / FABRICATED — remove and demote dependent claims

| As cited | Problem | Action |
|---|---|---|
| **Virupakshappa, K. (2026), "Empirical Evaluation of S-band Radar Polarimetric Response," PSJ ae6fa4** (folder 04 ref 8) | No matching lunar paper found; search returns only terrestrial weather-radar S-band papers. | **DELETE.** The "rock CPR 2–4 / maria <0.5" thresholds it supports must be demoted to "proposed/unverified" unless re-anchored to Campbell (2012) or Fa (2011). |
| **"Scattering mechanism-based algorithm for improved mapping of water-ice deposits…" (2015), "78% accuracy, 22% FPR"** (folder 03 Paper 5) | Title does not resolve to a real publication; the 78%/22% figures are invented. The real underlying technique is Raney m-χ/m-δ (V14). | **DELETE the fake citation and the 78%/22% numbers.** Keep the m-δ decision-tree *idea* tagged "based on Raney m-χ (V14) — our reasoning." |
| **All folder-03 (`glm3.md`) specific accuracy/precision figures**: AP 0.72→0.58, F1 0.87, Pd>0.35/Pv<0.4, H 0.5–0.7, ε'=1.93^ρ with RMSE 0.3, ±0.8 m / ±15% LUT uncertainties, "FPR 22%→8%", "28% energy reduction", "72%→94%" | Generic-titled, no URLs, suspiciously clean numbers that recur across "different" papers. These are the **fabricated quantitative layer.** | **STRIP the fake precision.** Where the underlying real paper exists (e.g., the DFSAR polarimetry, the VRT model, the traverse planners), cite the verified version (A-list) and state results qualitatively unless a real number is confirmed. |
| KB references with no resolvable form (folder-03 "Paper N" with generic titles and no link) | Unverifiable as written. | Treat as **NEEDS VERIFICATION at best**; do not cite numbers from them. |

---

## C. NEEDS VERIFICATION — do NOT present as literature-backed until checked

These are plausibly real but were not live-verified in this pass. **Flagged, not trusted.**

- Lucey, P. et al. (2026), "Impact of DEM Resolution on Illumination and Thermal Stability," *AJ* — and its "1 m DEMs find 15% more cold traps / 5.85 m RMSE" figure.
- Barker, M. et al. (2025), "Luminance Within Lunar PSRs," *JASS*.
- Singh, R. et al. (2024), "Automated Lunar Crater Identification with Chandrayaan-2 TMC-2," *Remote Sensing* (PMC11001988) — "86.91% accuracy."
- Mishra, S.K. et al. (2023), "Age estimation and boulder population analysis … OHRC," *PSS* — ">8500 boulders, down to 0.75 m."
- Ostrogovich, L. et al. (2026), "AI-assisted hazard detection for safe lunar landing," *Astrodynamics* — "95%+ boulder detection, <100 ms."
- Wang, Y. et al. (2023), "Selection of Lunar South Pole Landing Site … Fuzzy Cognitive Maps."
- **Zhang, L. et al. (2024), "A Dynamic Illumination-Constrained Spatio-Temporal A* Algorithm," *Remote Sensing* 18(2):310** — the volume number (RS vol. 18 = 2026, not 2024) is internally inconsistent; **suspicious, verify carefully.**
- Chen, F.Y. et al. (2025), "Energy-Efficient Local Path Planning … Fuzzy Logic," *TGIS*.
- Fa, W. et al. (2010), "Modeling radar scattering from icy lunar regoliths," *JGR* (10.1029/2009JE003368).
- Metaplan citation tables (Mazarico 2011, Paige 2010, Williams 2024 ShadowCam, Schörghofer & Williams 2020, Glaser 2018, Campbell 2012, Boyce 2020, Putrevu 2020, Thomson 2012, Barker 2016, Devanathan 2020, Fassett 2018, Ghent 2014, De Rosa 2012, Wu 2020, Mahanti 2016, Cunningham 2022, Speyerer 2016, Hewitt 2023, Otten 2015, Fa & Eke 2018, Heggy 2020, Zimmerman 2012) — **most of the pre-2015 ones are real classics, but each must be confirmed before its specific numbers are quoted.**
- groq compendium (Kumar 2022 ASR; Kochar 2023 Icarus; Sharma 2023 Icarus; Singh 2022 ASR) — likely real DFSAR-polarimetry papers but not re-verified here.

---

## D. Supporting-document PDFs in `Papers/` confirmed to map to real papers
- `s44453-026-00038-9*.pdf` → Sinha 2026 (V4) ✅
- `2104.14259v1*.pdf` → Bhiravarasu 2021 (V13) ✅
- `2005.05369v1.pdf` → **Hayne "Micro cold traps on the Moon" (V11)** ✅ (this resolves the mis-citation in C/A)
- `161-Umesh_POLINSAR_MONDAY_KHATI.pdf` → ESA POLINSAR DFSAR polarimetry presentation (NEEDS VERIFICATION of exact bibliographic form)
- `049.pdf`, `2005…`, `20140016774.pdf`, `science_results_from_ch-2.pdf`, `SVRTA_Essential_Papers_and_Links.pdf` → supporting; identify before citing.

**Step 1 gate:** The citation base is now usable **only if** the PPT cites exclusively from List A, demotes List B claims to "our own reasoning," and either confirms or omits List C. Proceeding to Step 2 on that basis.
