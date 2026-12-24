# Terrain & Landing-Site Derivation → PRISM-Hazard + PRISM-Site

**What the PS needs here:** a safe, feasible landing site near the crater and a hazard map the rover can traverse — where the science target itself is in permanent darkness.

## Reject the obvious approach (by name)
**"Slope map from a DEM + boulder count from OHRC + weighted-sum site score → pick the top pixel."**

Rejected because, per the mental model §1b–§1d:
- Global DEMs (~10–20 m) **miss the sub-metre boulders** that actually kill landers/rovers.
- OHRC is **blind on the dark crater floor** — exactly where the rover must operate — so optical boulder counting has a hole precisely at the target.
- A weighted-sum "best pixel" (i) ignores that the **descent plume can destroy the ice target**, (ii) treats a landing as a pixel rather than a viable **region/ellipse**, and (iii) decouples site choice from whether the rover can actually **reach** the ice.

Valid rejection: the obvious method is blind where it matters and ignores two real failure modes.

## Why PRISM-Hazard + PRISM-Site are the right tools
**PRISM-Hazard (continuous hazard map across the light/dark boundary):**
1. OHRC stereo DEM + boulder detection **where lit**.
2. SS-SFS topography in **secondary-lit** shadow.
3. **DFSAR-derived roughness** on the **dark floor** — the only sensor that sees there. This removes the optical blind spot, the single biggest robustness gain.
4. **Golombek size-frequency power-law** to predict the unseen sub-metre boulders statistically.

**PRISM-Site (region-level, multi-criteria, coupled):**
1. **WoE prior + TOPSIS** over candidate ellipses (terrain safety, illumination time-series, ice proximity) — region scoring, not a pixel.
2. **Descent-plume contamination exclusion** — the one genuinely non-obvious idea: forbid the landing ellipse from overlapping a plume-radius buffer around high-confidence ice. Nothing simpler produces this.
3. **Traverse-feasibility coupling:** do not finalize a site until PRISM-Traverse confirms a power/thermal-feasible route exists.

## Check against the mental model
Holds, but honestly this is **integration/effort work plus one real innovation (plume exclusion)** — not a scientifically hard sub-problem (§1d rank 3). Depends on OHRC/DEM being available for the crater (Flag F2); if only DFSAR is supplied, hazard mapping leans on the radar-roughness proxy and the optical stages become future-scope.

## Dependencies on adjacent sub-problems
- **Consumes** PRISM-Detect's Ice Confidence Surface (plume buffers + proximity) and PRISM-Hazard's cost surface.
- **Feeds** PRISM-Traverse the start ellipse and the shared hazard cost surface.
- **⇄ PRISM-Traverse feedback loop:** site is provisional until a feasible route is returned (this closes the original audit disconnect).
