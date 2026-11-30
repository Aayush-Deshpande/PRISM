# Scientific Rules, Quirks & Spec Reconciliation

> **In Plain English:** Lunar South Pole data is full of traps—polar coordinates break down near -90°, rocks look like ice on simple radar screens, high-res DEMs are mostly interpolated, and the two founding documents disagree on a couple of details. This document records every scientific rule, gotcha, and discrepancy so neither humans nor LLMs get tripped up.

---

## 1. Non-Negotiable Scientific Thresholds & Rules

1. **Thermal Survival Cutoff (`> 110 K` -> Reject):**
   In lunar vacuum, exposed or ultra-shallow water ice sublimates rapidly above roughly **110 K**. Any zone exceeding `110 K` fails the thermal gate on Slide 6 and is rejected as a rock look-alike. _(Future refinement should separate diurnal surface peaks from damped subsurface temperatures across the top ~5 m.)_
2. **Subsurface Sounding Depth (`Top ~5 m`):**
   Chandrayaan-2 DFSAR operates at L-band (~1.25 GHz, ~24 cm wavelength) and S-band (~2.5 GHz, ~12 cm wavelength), probing roughly the **top ~5 meters** of dry lunar regolith (as labeled on Slide 4).
3. **`CPR / DOP` Is Only a Screening Tool:**
   High Circular Polarization Ratio (`CPR`) can be caused either by volume scattering in ice _or_ by rough, blocky crater ejecta acting like corner reflectors. Slide 6 therefore forbids treating `CPR / DOP` as ice proof—it only flags candidates for full decomposition and the four rock-rejection gates.
4. **Confidence Instead of Binary Labels:**
   Because no ground-truth drill core exists at these craters, PRISM emits an **`Ice Confidence Surface (0–1 + Depth Class)`** computed via Bayesian / Weights-of-Evidence fusion and Monte-Carlo uncertainty—never a binary `ice / not-ice` verdict.
5. **Spatial Scope (`80°S–90°S` + `75°S–80°S` Buffer):**
   All terrain layers align on a continuous South Polar cap (`80°S–90°S`) surrounded by a `75°S–80°S` approach buffer.

---

## 2. Four Real-World Data Traps (Gotchas)

1. **The 90% Interpolation Trap in `5 m` LOLA DEMs ([`idea.txt.txt`](../references/idea.txt.txt)):**
   LOLA laser altimeter tracks leave gaps between orbits, so NASA notes that roughly **90% of pixels in some 5 m polar LOLA products are interpolated** rather than directly measured. Calculating slope or boulder hazards without checking the **LOLA uncertainty and measurement-density layers** creates dangerous false confidence.
2. **The Sub-1-Metre Data Gap (`84°S–90°S`):**
   NASA flags sub-1-metre terrain with under 10 cm vertical error across `84°S–90°S` as an unsolved data gap. Wheel-scale boulder hazards cannot be guaranteed everywhere deterministically—they must be handled probabilistically via uncertainty bounds and RL Domain Randomization.
3. **Simulation Is Not Crater Ground Truth (Slides 4 & 6):**
   The slide deck explicitly notes: _"The digital replica and RL validation are simulated and calibrated to published models. Demonstrated in simulation, not validated against this crater's ground truth."_ Every output must carry an honest epistemic tag:
   - **Built on supplied data**
   - **Demonstrated on assumed inputs**
   - **Production vision (Simulated)**
4. **Build the Data Inventory Before Modeling ([`idea.txt.txt`](../references/idea.txt.txt)):**
   Do not jump straight into generating terrain meshes or training RL agents. First map out every available dataset's actual footprint, nominal vs. effective resolution, vertical error, CRS, and gaps.

---

## 3. Architectural Quirks to Respect in Code

1. **Why `A*` Warm-Starts `PPO` (Slides 6 & 8):**
   Training `PPO` from scratch across kilometer-scale lunar craters with sparse goals and strict battery/thermal/comms limits rarely converges. PRISM first solves a deterministic `NetworkX` **`A*` baseline** on static traversability costs to establish a viable corridor, then refines and stress-tests it with **`PPO`**, **Curriculum Learning**, and **Domain Randomization**.
2. **Keep RL Physics Headless (Never Tie RL to Blender):**
   RL rehearsal requires **thousands of simulated traverses** (Slide 6). Physics loops must run fast and headless in `NumPy`/`SciPy` (or optional `PyBullet`), exporting finished paths and terrains via `USD` or GeoTIFF to `Blender` / `Unreal` solely for visual inspection and rendering.
3. **Stay in South Polar Stereographic Coordinates:**
   Latitude/longitude grids shrink toward zero width near `-90°` and break slope and distance math. Compute all geometry, illumination rays, and rover physics in metric South Polar Stereographic `(x, y)` coordinates, keeping source CRS info only for import/export provenance.

---

## 4. Resolving Conflicts Between Source Documents

Carefully comparing [`idea.txt.txt`](../references/idea.txt.txt) and the [PPTX deck](../references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) reveals **three discrepancies** that should not be copied blindly into code:

| Discrepancy                                            | Where It Appears                    | What Conflicts                                                                                                                                                                                       | How PRISM Resolves It                                                                                                                                                                                                                                         |
| ------------------------------------------------------ | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1. Radar Depth (`~5 m` vs `80–90 m`)**               | Slide 4 vs Slide 5 artwork          | Slide 4 correctly labels `Candidate Subsurface Ice Top ~5 m`. Slide 5's illustrative graphic prints `0–10 ns` alongside `Potential Ice (80–90 m)` and `occulted ice volume`.                         | **Follow Slide 4 (`Top ~5 m`).** A `10 ns` radar echo in dry regolith ($\varepsilon_r \approx 3$) is under ~1 m deep, and DFSAR L-band penetrates only a few meters—not 80–90 m. Treat Slide 5's `80–90 m` text as an illustration artifact.                  |
| **2. OHRC Description (`Hyperspectral` vs Optical)**   | Slide 7 vs Slide 6/8                | Slide 7 prints `OHRC Hyperspectral`, while Slides 4 and 6 use OHRC for boulders and high-res optical geomorphology.                                                                                  | **Use OHRC strictly as high-resolution panchromatic optical/stereo imagery** (~0.25–0.32 m). If hyperspectral infrared water bands are added later, add Chandrayaan-2 `IIRS` as its own separate layer rather than mislabeling OHRC.                          |
| **3. Geographic Scope (Whole Pole vs Crater Patches)** | `idea.txt.txt` vs PPTX Slides 4 & 6 | `idea.txt.txt` forbids focusing only on selected craters and demands continuous `80°S–90°S` coverage. Meanwhile, Chandrayaan-2 DFSAR/OHRC swaths and RL rover traverses operate over finite patches. | **Use a Two-Tier Spatial Model:** maintain one continuous `80°S–90°S` LOLA/regional base with explicit coverage masks, and instantiate high-resolution `DFSAR + OHRC + RL` mission rehearsal tiles inside that continuous map wherever sensor swaths overlap. |
