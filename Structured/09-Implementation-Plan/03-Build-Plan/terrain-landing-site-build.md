# Build Spec — PRISM-Hazard + PRISM-Site (Terrain & Landing)

## PRISM-Hazard
**What gets built:** a hazard-fusion script producing a continuous cost surface across the light/dark boundary.

**Processing steps**
1. Slope / terrain-ruggedness from any available DEM (OHRC stereo where lit).
2. Boulder detection in lit terrain (classical blob/shadow-length, or a light CNN if GPU time allows).
3. SS-SFS topography in secondary-lit shadow (if OHRC of shadowed area exists).
4. **DFSAR-derived roughness proxy on the dark floor** (backscatter/angular response) — the only sensor that sees there.
5. **Golombek size-frequency power-law** to extrapolate unseen sub-metre boulders into unobservable shadow.
6. Fuse layers → `hazard_cost.tif` + `hazard_uncertainty.tif` (uncertainty high in radar-inferred regions).

- **Consumes:** OHRC, DEM, DFSAR backscatter. **Outputs:** `hazard_cost.tif`, `hazard_uncertainty.tif`.
- **Tools:** rasterio, scikit-image, OpenCV, numpy/scipy.

## PRISM-Site
**What gets built:** an MCDM scorer over candidate landing ellipses with a hard plume constraint and a traverse-feasibility callback.

**Processing steps**
1. Generate candidate ellipses on safe-ish, illuminated terrain near the crater.
2. **Descent-plume exclusion:** forbid overlap with a plume-radius buffer around high-confidence ice (`ice_confidence.tif`).
3. Score each ellipse: WoE prior + TOPSIS over (terrain safety from `hazard_cost`, illumination time-series, ice proximity), evaluated over the ellipse area (not a pixel).
4. For top candidates, **call PRISM-Traverse** for a feasibility check; reject ellipses with no feasible route; finalize the ranked set.

- **Consumes:** `ice_confidence.tif`, `hazard_cost.tif`, illumination model. **Outputs:** `landing_candidates.geojson` (ranked ellipses + attributes incl. plume clearance).
- **Tools:** numpy/pandas, geopandas, shapely.

## Integration check
Outputs match the contract; PRISM-Site consumes Detect + Hazard and couples to Traverse exactly as in `02-Solution-Derivation/pipeline-dependency-map.md`. Optical stages depend on OHRC/DEM availability (D2).
