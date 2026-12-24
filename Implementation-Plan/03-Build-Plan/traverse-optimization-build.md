# Build Spec — PRISM-Traverse (Traverse Optimization)

**What gets built:** a spatio-temporal, power- and thermal-aware path planner that outputs a route plus a maximum safe dwell time.

## Processing steps
1. **Global 2D A\*** on `hazard_cost.tif` combined with the time-varying illumination field → a geometrically safe, power-aware baseline path (chance-constrained per Lamarre V6/V7).
2. **Spline reduction:** convert the 2D path to a 1D parametric curve to make the energy/thermal integration tractable (avoids the ~10^10-node 4D grid).
3. **1D ODE integration along the spline** of two state variables: battery state-of-charge and component temperature, with hard constraints (SoC floor, thermal-death floor).
4. **Compute maximum safe dwell time** at the ice target and **pre-compute escape paths** back to sunlight.
5. Emit timestamped waypoints + battery/temperature time-series plots.

## Data
- **Consumes:** `hazard_cost.tif`, chosen ellipse from `landing_candidates.geojson`, illumination time-series, rover power/thermal parameters (assumed, parameterized).
- **Outputs:** `route.geojson` (timestamped waypoints) + `dwell_time.json`.

## Tools/libraries
networkx or a custom grid A*; scipy (spline fitting, ODE integration); matplotlib for the battery/temperature plots used in the deck.

## Integration check
Consumes Hazard + Site outputs and returns a feasibility verdict to Site (the ⇄ loop). Honest scope note: the chance-constrained backbone is Lamarre's published method — the contribution is the thermal-death constraint and dwell-time output, and the deck must attribute it that way. Requires an interior DEM (F2).
