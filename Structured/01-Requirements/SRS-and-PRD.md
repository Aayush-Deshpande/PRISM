# **Software Requirements Specification (SRS) & Product Requirements Document (PRD)**

**Project:** Lunar Subsurface Ice Characterization and Traverse Optimization Pipeline **Target Environment:** Lunar South Polar Region (Doubly Shadowed Craters)

## **1\. Product Overview & Architectural Philosophy**

The core objective of this software pipeline is to operationalize Chandrayaan-2 dual-frequency full-polarimetric radar (DFSAR) and optical (OHRC) data to detect subsurface volatiles and plan a survivable rover traverse.  
The fundamental architectural principle of this system is **Sequential Evidence Gating with Scale-Aware Buffering**. Collapsing radar parameters, morphology, and terrain safety into a single, unweighted pixel-matching algorithm guarantees failure in extreme lunar environments. Small-scale exact pixel agreement between different instruments (e.g., radar vs. optical spectrometer) is historically weak even when regional geological consistency is strong1. Therefore, this pipeline preserves independent evidential layers—cross-frequency polarimetry, geomorphology, shadow-state geometry, and operational hazard buffering—until the final synthesis stages.

## **2\. Functional Requirements by Sub-System**

### **2.1 Module 1: Shadow-State Geometry & Thermal Gating (TRCM)**

**Objective:** Decouple standard Permanently Shadowed Regions (PSRs) from true Doubly Shadowed Craters (DSCs).

* **Mechanism:**  
  * Ingest high-resolution orbital DEMs and conduct multi-temporal horizon ray-tracing to establish primary PSRs.  
  * Execute secondary thermal radiosity calculations to eliminate PSRs receiving excessive scattered infrared radiation from adjacent sunlit rims.  
  * **Output:** A binary Boolean mask mapping true DSC geometry where temperatures can realistically stabilize at \~25 K, acting as the absolute bounding box for the ice-search algorithm.

### **2.2 Module 2: Cross-Frequency Polarimetric Anomaly Detection (Ice Detection)**

**Objective:** Move beyond naive thresholding (CPR \> 1 and DOP \< 0.13) by utilizing cross-band stratigraphy and morphological consistency to build a high-fidelity ice confidence map.

* **Data Ingestion:** Process Chandrayaan-2 DFSAR Level-2 full-polarimetric and hybrid-polarimetric data utilizing ISRO's MIDAS software3. Extract Circular Polarization Ratio (CPR), Degree of Polarization (DOP), and the T-Ratio (for dielectric approximations)5.  
* **Mechanism (The Hybrid Logic):**  
  1. **Cross-Frequency Gating:** Compare L-band (1.25 GHz) and S-band (2.5 GHz) scattering matrices. Because L-band penetrates deeper (3 to 5 meters) and interacts with denser subsurface interfaces, scattering behavior will differ5. The algorithm evaluates the shift: regions that exhibit strong volume scattering in S-band but shift to odd-bounce/surface scattering in L-band represent a specific stratigraphic layer (e.g., thin ejecta over dense rock). Only anomalies that persist as *volumetric* across both wavelengths, or follow a specifically modeled depth-dependent attenuation, advance to the next gate.  
  2. **Shadow-State Gating:** Intersect the multi-band radar anomalies strictly with the geometry mask from Module 1\.  
  3. **Morphology Gating:** Evaluate the intersecting regions against OHRC optical morphology. The algorithm heavily weights connected radar components that align with distinct geomorphic markers, specifically lobate-rim structures or anomalous inner slopes (such as the 1.1 km wide F2 crater inside Faustini, which provides strong structural evidence of impact into an ice-rich target)6.  
  4. **Confidence Clustering:** Rather than binary yes/no pixels, the module outputs a probabilistic surface. It utilizes a spatial fuzzy buffer (similar to the 1500 m fuzzy buffer inflection point established in Mini-RF PM4W comparative studies) to generate a *scale-aware cluster confidence score*1.  
* **Output:** A probabilistically clustered Ice Confidence Surface.

### **2.3 Module 3: Radar-Informed Terrain Safety & Buffered Landing Scoring**

**Objective:** Score landing sites not just for immediate optical flatness, but for buried hazards and operational viability over time.

* **Mechanism:**  
  1. **Radar-Informed Roughness Stratification:** Because OHRC is functionally blind or artifact-heavy inside PSRs, use DFSAR as a sub-pixel roughness discriminator. The Single Bounce Eigenvalue Relative Difference (SERD) and differences between S-band and L-band backscatter are translated into a subsurface structural hazard map1. A floor that is volume-scattering dominant in both bands flags as potentially thick, blocky, and untraversable, despite looking flat in a low-resolution DEM.  
  2. **Buffered Operational Scoring:** The landing site optimizer does not search for a single "best pixel." It evaluates a *buffered operational region* (the landing ellipse \+ the immediate approach corridor).  
  3. **Morphological Constraint:** Lobate rims, while excellent indicators of subsurface ice6, imply structural instability. The algorithm strictly prohibits placing the touchdown point on a lobate rim; instead, the rim defines the *science-rich approach corridor*.  
* **Output:** A validated, hazard-buffered landing ellipse connected to an initial operational approach vector.

### **2.4 Module 4: Energy-Aware Kinodynamic Traverse Optimization**

**Objective:** Route the rover from the sunlit landing ellipse into the 25 K doubly shadowed crater without catastrophic power or thermal failure.

* **Mechanism:**  
  1. **Route-Risk Field Generation:** The algorithm ingests the terrain hazard map, slope map, and the Ice Confidence Surface, converting them into a continuous cost-graph.  
  2. **Science-Weighted Pathing:** The radar confidence surface itself acts as a traversal objective. If a path can route through a sub-kilometer high-confidence consistency window2 without violating slope parameters, it receives a heuristic cost reduction. The path is not merely the shortest line; it is a prioritized sequence of science states.  
  3. **Spatiotemporal Constrained Search:** The algorithm executes a 4D search where the vehicle state is defined by \[X, Y, Heading, Time, Energy Reserve\]. The traverse is fundamentally constrained by the dynamic availability of solar power along the sunlit ridges and the extreme thermal drain of the DSC interior.  
* **Output:** A time-stamped, energy-validated 4D waypoint sequence.

### **2.5 Module 5: Volumetric Bounding & Dielectric Inversion**

**Objective:** Provide a scientifically defensible envelope for subsurface ice volume within the top 5 meters, acknowledging the limitations of L-band indirect observation.

* **Mechanism:**  
  1. **Inference Chain Processing:** The system does not output a single, deceptive volume formula. It utilizes an inference chain: *Radar Observables ![][image1] Scattering Class ![][image1] Dielectric Hypothesis ![][image1] Geometric Volume Bound*.  
  2. **Dielectric Hypothesis:** The algorithm extracts the T-Ratio from the DFSAR full-polarimetric data to estimate the bulk dielectric constant5. It mathematically subtracts the expected dielectric shift caused by natural, dry regolith compaction over a 3-5 meter depth column.  
  3. **Volumetric Bounding:** The residual anomalous dielectric shift is inverted to determine an ice fraction range. The volume is calculated strictly over the area of *connected high-confidence components* (from Module 2), rather than uniformly across the entire crater floor.  
* **Output:** A bounded volume envelope (![][image2]) representing the minimum and maximum probable ice yield, heavily gated against roughness-induced false positives.

## **3\. Literature Base & Defensibility (Why This Architecture is Superior)**

A standard hackathon approach will inevitably isolate the Chandrayaan-2 parameters (CPR \> 1 and DOP \< 0.13) as a universal binary filter. This SRS pipeline defends against technical critique by anticipating and correcting the specific failure mechanisms of single-threshold logic:

1. **Defense of the Multi-Band Mechanism:** A crater floor can appear volumetric in S-band but surface-like in L-band due to varying penetration depths. By enforcing cross-frequency anomaly confirmation, this architecture successfully rejects structural "roughness" false positives that a generic CPR approach would flag as ice.  
2. **Defense of Spatial Buffering over Pixel-Matching:** The integration of a scale-aware cluster confidence matrix directly addresses the scale mismatch evidence prominent in the literature. Studies comparing Mini-RF polarimetric metrics (PM4W) against optical spectrometry (M3) demonstrate that direct pixel-to-pixel consistency is often as low as 60%, whereas clustered area consistency via a 1500-meter fuzzy buffer reliably captures the geological reality of the volatile trap1. Our architecture mirrors this by evaluating operational regions rather than singular pixels.  
3. **Defense of Morphological Gating:** By explicitly separating polarimetry from morphology until the final synthesis, the system leverages discoveries from the 2026 NPJ Space Exploration data regarding Faustini's F2 crater6. We can mathematically argue that a high radar anomaly is vastly more likely to be ice if the surrounding structure exhibits the rheological lobate-rim flow indicative of an impact into an ice-rich target, preventing a rocky ejecta field from becoming a false mission target.  
4. **Defense of the Traverse Logic:** The lunar south pole problem presents a unique operational paradox: the primary science target is located exactly where rover power and thermal survivability are worst. By embedding the radar confidence map as a route-risk objective within an energy-aware state search, this pipeline guarantees that the resulting rover traverse is not just geometrically possible, but physically survivable.

#### **Works cited**

1. The Miniature Radio Frequency instrument's (Mini-RF) global observations of Earth's Moon | Request PDF \- ResearchGate, [https://www.researchgate.net/publication/266397269\_The\_Miniature\_Radio\_Frequency\_instrument's\_Mini-RF\_global\_observations\_of\_Earth's\_Moon](https://www.researchgate.net/publication/266397269_The_Miniature_Radio_Frequency_instrument's_Mini-RF_global_observations_of_Earth's_Moon)  
2. Shallow subsurface water-ice distribution in the lunar south polar region: analysis based on Mini-RF and multi-metrics \- Taylor & Francis, [https://www.tandfonline.com/doi/abs/10.1080/10095020.2025.2526678](https://www.tandfonline.com/doi/abs/10.1080/10095020.2025.2526678)  
3. Official website of Visualisation of Earth Observation Data and Archival System, Space Applications Center, Indian Space Research Organization, Government of India, [https://vedas.sac.gov.in/](https://vedas.sac.gov.in/)  
4. Microwave Data Analysis Software (MIDAS) \- NSIL, [https://www.nsilindia.co.in/sites/default/files/u1/3.26Microwave%20Data%20Analysis%20Software%20(MIDAS).pdf](https://www.nsilindia.co.in/sites/default/files/u1/3.26Microwave%20Data%20Analysis%20Software%20\(MIDAS\).pdf)  
5. ISRO Offers Advanced Data Products for Deeper Understanding of the Lunar Polar Region, [https://www.isro.gov.in/Lunar\_Polar\_Region.html](https://www.isro.gov.in/Lunar_Polar_Region.html)  
6. (PDF) Subsurface ice in doubly shadowed craters as revealed by Chandrayaan-2 dual frequency synthetic aperture radar \- ResearchGate, [https://www.researchgate.net/publication/404613895\_Subsurface\_ice\_in\_doubly\_shadowed\_craters\_as\_revealed\_by\_Chandrayaan-2\_dual\_frequency\_synthetic\_aperture\_radar](https://www.researchgate.net/publication/404613895_Subsurface_ice_in_doubly_shadowed_craters_as_revealed_by_Chandrayaan-2_dual_frequency_synthetic_aperture_radar)  
7. Chandrayaan-2 Dual Frequency Synthetic Aperture Radar (DFSAR) Observations Reveal Subsurface Ice in Lunar South Polar Regions \- ISRO, [https://www.isro.gov.in/Chandrayaan2\_Dual\_Frequency\_Synthetic\_Aperture\_Radar.html](https://www.isro.gov.in/Chandrayaan2_Dual_Frequency_Synthetic_Aperture_Radar.html)  
8. Full article: Shallow subsurface water-ice distribution in the lunar south polar region: analysis based on Mini-RF and multi-metrics \- Taylor & Francis, [https://www.tandfonline.com/doi/full/10.1080/10095020.2025.2526678](https://www.tandfonline.com/doi/full/10.1080/10095020.2025.2526678)

[image1]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABUAAAAZCAYAAADe1WXtAAAAfklEQVR4XmNgGAWjYMCBLBB3AzEHugQlgB+INwOxJroEpaAciqkOzIBYBV0QGfAAsSQZ+BEQJwExJwMWUMEAUUAq/g/Er4A4noFKgBuI+xhwuJIcwALEU4GYEV2CXAAycCEQe6BLUAKkGSDpVARdghLACsRCDFT0+igYBQQAAC92Ft8h9ZYxAAAAAElFTkSuQmCC>

[image2]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABoAAAAaCAYAAACpSkzOAAABgElEQVR4Xu2VvyuFURjHH6GE/Ep+RIlFJgqDQlaDxcpmsMhgUYos/gNlVCSLkkF3YMDEogxGJSkhNgoD36/nnLfjcQev+16l3k99eu95zjn3/Hif516Rf0gjnIcTsML0JcYIfIeTwWc+E6cBzsFm0cVeYN+XEXngCK7AYtuRFKVwGe7AatOXF8bhHeyxHblSBNfgLWyH3fAJ7sOyYFxElWkXZomxXef6PCVwF56JJkM/fIOzwZiIUfgAM7AGTsEr+OpilbAXXsNHeA8HPmcqXfAQTsNTuCpZTsMv2RLdAfP/HC6IZg03wNg63Hbjm+AlPHBtD8fzvdSbeMQwHBSdeAPbgr4Z0YV4Qk+H6Ol5Xb+Ck+0L5EmfRa/NMya6+GIQiwUnL5nYhehV1ro2M2xTcqx8LsRrDGH2bMAC124VTYhj0Xcb+/eM78VeG3fPemBdeJgwXJwp3CKazrEYku95z5rxO/d0ilb9HjwJ4j+GBRgWoafcBkQLlP89fKakpPwhH6EvQ3kxo52KAAAAAElFTkSuQmCC>