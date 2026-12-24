# Traverse Optimization Derivation → PRISM-Traverse

**What the PS needs here:** a route from the landing site into the dark crater (and back) that does not run out of power or freeze, under "terrain hazards and solar power constraints."

## Reject the obvious approach (by name)
**"A*/Dijkstra on a slope-weighted cost map → shortest safe path."**

Rejected because, per the mental model §1b:
- It is **energy-agnostic**: a solar rover inside a PSR generates zero power; the shortest path can strand it in shadow with a dead battery.
- It is **thermal-agnostic**: the binding constraint is often **component-temperature survival time** (~25 K sink), which can expire *before* the battery does. A geometric planner has no concept of this.

Valid rejection: the obvious planner optimizes distance while the real constraint is survival time in darkness.

## Why PRISM-Traverse is the right tool
1. **Chance-constrained spatio-temporal planning** (Lamarre, real/published — verified V6/V7) as the backbone: plans over (x, y, time, state-of-charge) with the moving illumination field, and keeps the probability of power failure bounded under fault delays.
2. **Explicit component-temperature survival constraint** layered on top — because Lamarre optimizes power/illumination but not the 25 K thermal-death limit, which §1b identifies as frequently the *binding* constraint.
3. **Hierarchical 2D-A* → 1D-spline thermal integration** to keep the otherwise-explosive 4D search tractable (folder 02 flagged ~10^10 nodes for naive 4D).
4. **"Maximum safe dwell time" output** — a concrete, interrogable mission number ("rover can sit at the ice for X min before it must retreat to sunlight").

## Honest check against the mental model
This is the **least novel** sub-problem (§1d rank 4). The backbone is a published method. The defensible contribution is the **thermal-death constraint + dwell-time output**, *not* the planner itself — and the plan must say so rather than dressing Lamarre's algorithm as original. Also depends on a crater-interior DEM (Flag F2); if absent, the route is a methodology demonstration on partly-synthetic terrain, which must be stated.

## Dependencies on adjacent sub-problems
- **Consumes** PRISM-Hazard's cost surface, PRISM-Site's chosen ellipse, an illumination time-series, and rover power/thermal parameters.
- **Feeds back** a feasibility verdict to PRISM-Site (a site is not final until a route exists).
- Indirectly anchored to PRISM-Detect, since the route's destination is Detect's high-confidence ice.
