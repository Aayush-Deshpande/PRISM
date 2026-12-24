# Fallback Plans (degraded-but-defensible per sub-problem)

For each sub-problem, the safe degraded version if the primary method proves infeasible mid-hackathon. Each fallback still survives judge questioning.

## PRISM-Detect
- **If data is single-band or hybrid-pol only (loses L/S differential):** run m-χ decomposition on the available product + CPR/DOP + thermal/geomorphology gating. Present as "decomposition-based rock-vs-ice discrimination" and **explicitly state the lost depth lever.**
- **If decomposition libraries/calibration fail:** CPR + DOP + an m–δ scatter plot with rock/ice clustering and the thermal gate. Still strictly better than a raw CPR>1 threshold, and you can explain why.

## PRISM-Hazard
- **If no stereo DEM / SS-SFS time:** slope from any available DEM + DFSAR-roughness proxy on the floor + Golombek extrapolation; skip the CNN, use classical boulder/shadow-length detection.

## PRISM-Site
- **If the WoE+TOPSIS stack slips:** simple constrained scoring — slope < limit AND plume-clear AND illumination > threshold AND nearest-to-ice. Still encodes the plume-exclusion innovation, which is the part that matters.

## PRISM-Traverse
- **If 4D/spline thermal integration slips:** 2D energy-weighted A* with a hard "maximum steps in shadow" budget derived from a fixed thermal-survival time. Still demonstrates the power/thermal-survival logic and yields a dwell figure.

## PRISM-Volume
- **If the full inversion slips:** area × depth × literature ice-fraction **range** (e.g., 10–30%), reported as a range with the depth-graded-compaction caveat stated. **Never a single point number.**

## Cross-cutting fallback principle
If forced to degrade, protect the two highest-judged outputs first — the **detection confidence map** and the **honest volume envelope**. Traverse and landing can degrade to "logic demonstrated on assumed inputs" without much scoring loss, because they are integration/effort sub-problems, not the scientific crux.
