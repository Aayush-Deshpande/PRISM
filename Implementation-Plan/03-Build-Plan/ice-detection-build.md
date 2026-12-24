# Build Spec — PRISM-Detect (Ice Detection)

**What gets built:** a Python radar-polarimetry pipeline that turns the DFSAR product into a continuous ice-confidence raster with active rock rejection.

## Processing steps
1. **Ingest & calibrate** the DFSAR product (MIDAS or direct read of the supplied PDS4/GeoTIFF). Confirm polarization mode (full-pol vs hybrid/compact) and bands present (L, S, or both).
2. **Derive Stokes / coherency matrix** per pixel → CPR, DOP, and child parameters m, δ.
3. **Scattering decomposition:** m-χ (hybrid-pol) or Yamaguchi / Cloude-Pottier (full-pol) → surface / double-bounce / volume powers.
4. **L/S dual-frequency differential** (if both bands, co-registered): flag pixels volume-like at L but surface-like at S as *buried* scatterers.
5. **Thermal gate:** mask pixels with modeled surface T ≥ 110 K.
6. **Geomorphology gate:** up-weight interiors with lobate-rim / low-slope morphology (needs OHRC/DEM).
7. **Fuse** into a continuous confidence score; tag each pixel {shallow, deep}.

## Data
- **Consumes:** supplied DFSAR cut (L & S full/hybrid-pol); optional OHRC/DEM (geomorphology); thermal/illumination layer.
- **Outputs:** `ice_confidence.tif` (float 0–1), `depth_class.tif`, per-evidence flag rasters.

## Tools/libraries
numpy, scipy, rasterio/GDAL; MIDAS (only if calibration of the raw product is needed); matplotlib for the m–δ scatter/decomposition plots used in the deck.

## Integration check
Output names match the data contract in `05/Converged-Solution-Design.md` and feed PRISM-Site (plume/proximity) and PRISM-Volume (integration mask). No mismatch, except the geomorphology-gate input dependency (see F2).
