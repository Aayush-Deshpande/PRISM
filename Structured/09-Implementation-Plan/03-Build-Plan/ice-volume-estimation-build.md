# Build Spec — PRISM-Volume (Ice Volume Estimation)

**What gets built:** a dielectric-inversion script that returns a bounded ice-volume envelope, not a single number.

## Processing steps
1. **Estimate effective dielectric constant ε_eff** from calibrated backscatter over PRISM-Detect's high-confidence ice mask.
2. **Depth-graded baseline subtraction:** apply an ε(depth) compaction profile so densification with depth is not mistaken for ice. *(Profile uses published lunar regolith relations — see D3.)*
3. **Rock-volume subtraction** using the L/S differential to remove blocky-regolith volume scatter before attributing residual to ice.
4. **Mixing-model bracketing:** invert ice volume fraction with Maxwell-Garnett (spherical inclusions) and Bruggeman (interstitial) to bound geometry uncertainty.
5. **Monte-Carlo** over porosity/density priors → distribution of volume fraction.
6. **Integrate** fraction × pixel-area × depth (capped at L-band penetration, ≤5 m) over the high-confidence mask → P5/P50/P95 envelope.

## Data
- **Consumes:** `ice_confidence.tif` (high-confidence mask), DFSAR backscatter, Fa-2011 (V8) forward relations.
- **Outputs:** `ice_volume_envelope.json` (P5/P50/P95 m³) + an assumptions sheet listing every prior.

## Tools/libraries
numpy/scipy; a simple Monte-Carlo loop (or emcee); matplotlib for the envelope/sensitivity plot.

## Integration check
Consumes only Detect's high-confidence mask, as specified in the dependency map. Output is an envelope by design — the correct form for an inverse problem (D3).
