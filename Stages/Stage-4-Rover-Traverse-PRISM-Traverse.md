# Stage 4 — Rover Traverse Planning: PRISM-Traverse

> **Difficulty: Algorithmically solved. Contribution is the thermal-death constraint + dwell-time output.**

---

## The Core Problem

The rover must drive from the sunlit landing site into the pitch-black, freezing PSR to reach the ice — and return safely. In the PSR it generates **zero solar power** and faces a **~25 K thermal sink**. The binding constraint is often **thermal survival time**, which can expire *before* the battery dies.

### Why the Obvious Approach Fails

**"A*/Dijkstra on a slope-weighted cost map → shortest safe path"**

Rejected because:
- It is **energy-agnostic**: a solar rover inside a PSR generates zero power; the shortest path can strand it in shadow with a dead battery.
- It is **thermal-agnostic**: the binding constraint is component-temperature survival time (~25 K sink), which can expire *before* the battery does. A geometric planner has no concept of this.

---

## PRISM-Traverse: The Correct Approach

### Backbone: Chance-Constrained Spatio-Temporal Planning (Lamarre)

Based on the verified published method by Lamarre & Kelly (2024) — the only real citation from the literature that exactly addresses this problem:

- Plans over **(x, y, time, state-of-charge)** with the **moving illumination field**.
- Keeps the **probability of power failure bounded** under fault/delay scenarios.
- The PS criterion "solar power constraints" is directly addressed.

> **Attribution:** The backbone is Lamarre's published method. PRISM's contribution is the **thermal-death constraint** + the **dwell-time output**. The deck must attribute it this way rather than dressing Lamarre's algorithm as original.

### Phase 1 — Global Path: 2D A* with Modified Cost Function

Run A* on `hazard_cost.tif` combined with the **time-varying illumination field**.

```python
FUNCTION calculate_traversal_cost(current_pixel, next_pixel):
    base_distance = calculate_distance(current_pixel, next_pixel)

    # 1. Kinematic Slope Penalty (Exponential — Bekker terramechanics)
    slope = calculate_gradient(next_pixel, DEM)
    IF slope > 15_degrees:
        RETURN INFINITY  # Mechanical limit of the rover
    kinematic_cost = exp(0.5 * slope)  # Exponential, not linear

    # 2. Micro-Hazard Penalty (Roughness)
    IF is_in_sunlight(next_pixel):
        hazard_cost = OHRC_Boulder_Density(next_pixel)
    ELSE:
        # DFSAR surface roughness on dark PSR floor
        hazard_cost = DFSAR_Surface_Roughness(next_pixel)

    # 3. Shadow Battery Penalty
    IF is_in_PSR(next_pixel):
        shadow_cost = 500  # Massive penalty — zero generation in shadow
    ELSE:
        shadow_cost = 0

    total_node_cost = base_distance + kinematic_cost + hazard_cost + shadow_cost
    RETURN total_node_cost
```

**Why exponential slope cost?** Lunar regolith mechanics (Bekker theory):
- Lunar soil at poles is porous ("fairy-castle structure").
- On a 10° slope, wheels slip — to move 1 m forward, wheels spin 1.5 m worth (Slip Ratio).
- Energy cost increases **exponentially** with slope steepness, not linearly.
- Use Bekker's equations: `drawbar pull ∝ exp(slip_ratio)` → `cost ∝ exp(slope)`.

**The modified cost function: `f(n) = g(n) + h(n)`**
```
g(n) = Distance(n) + Hazard(n) + ShadowPenalty(n)
h(n) = Euclidean distance to goal (heuristic)
```

### Phase 2 — Spline Reduction (Tractability)

A full 4D grid search (x, y, battery, temperature) has ~10^10 nodes → computationally explosive.

**Solution:** Convert the 2D A* path to a **1D parametric spline**.

```python
from scipy.interpolate import splprep, splev

# Fit spline to the 2D A* path
tck, u = splprep([path_x, path_y], s=0)
# Now integrate energy/thermal ODE along this 1D curve
# instead of searching a 4D grid
```

This makes the thermal/energy integration tractable without losing the thermal constraint.

### Phase 3 — 1D ODE Integration Along the Spline

Integrate two state variables along the spline path:

```python
from scipy.integrate import solve_ivp

def rover_state_ode(t, state):
    soc, temperature = state
    pos = spline_position(t)

    # Power generation (solar)
    if is_in_sunlight(pos):
        power_in = panel_area * solar_irradiance(pos, time=t)
    else:
        power_in = 0  # PSR: zero generation

    # Power consumption
    power_out = drive_power(speed, slope(pos)) + thermal_heater_power(temperature)

    # Battery SoC ODE
    d_soc = (power_in - power_out) / battery_capacity

    # Temperature ODE
    if is_in_sunlight(pos):
        d_temp = (solar_thermal_in - thermal_radiation_out) / thermal_mass
    else:
        d_temp = -thermal_loss_rate  # 25 K PSR sink: temperature drops

    return [d_soc, d_temp]

# Integrate along the spline arc-length parameter
solution = solve_ivp(rover_state_ode, [0, path_length], [initial_soc, initial_temp])
```

**Hard constraints along the integration:**
- `SoC(t) > SoC_min` → never run out of battery
- `temperature(t) > T_death` (~233 K for electronics) → never freeze

If either constraint is violated, the path fails → PRISM-Site is notified to try another ellipse.

### Phase 4 — Maximum Safe Dwell Time

After finding a feasible route, compute the maximum time the rover can **remain at the ice target** before it must retreat to sunlight:

```python
def compute_max_dwell_time(path_to_ice, rover_state_at_ice):
    """
    How long can the rover stay at the ice before:
    - Battery drops below minimum, OR
    - Temperature drops below survival limit
    Returns: dwell_time in minutes
    """
    # Simulate rover parked at the ice: zero drive power, but still consuming heater power
    # Thermal sink: 25 K PSR environment
    # Escape path back to sunlight is pre-computed

    t = 0
    state = rover_state_at_ice
    while state.soc > SoC_min and state.temp > T_death:
        state = step_thermal_battery_model(state, dt=60)  # 1-min steps
        t += 60

    return t  # seconds
```

This produces the **"Maximum safe dwell time"** — a concrete, interrogable mission metric: *"Rover can spend X minutes at the ice before it must retreat to sunlight."*

### Phase 5 — Pre-Compute Escape Paths

At every checkpoint along the traverse, pre-compute escape paths back to the sunlit rim:

```python
escape_paths = {}
for checkpoint in traverse_checkpoints:
    escape_paths[checkpoint] = a_star_escape(
        start=checkpoint,
        goal=sunlit_rim,
        hazard_map=hazard_cost_tif,
        constraint='maximize_recharge_proximity'
    )
```

The rover can abort at any checkpoint and follow a guaranteed safe escape path.

---

## Real-World Operation: D* Lite (Dynamic A*)

While A* calculates the global path from orbit data, in a real mission **D* Lite (Dynamic A\*)** would be deployed onboard:

- If the rover's local cameras spot a rock that OHRC/DFSAR missed, D* Lite updates the local `hazard_cost` and recalculates a short detour instantly.
- Does NOT dump the entire global path — only locally updates the affected segment.
- This is the production-deployment extension; the hackathon demonstrates the global A* with thermal integration.

---

## Traverse Constraints Summary

| Constraint | Threshold | Type |
|---|---|---|
| Slope | `≤ 15°` | Hard mechanical limit |
| Battery SoC | `> SoC_min` at all times | Hard survival constraint |
| Component temperature | `> T_death (~233 K)` | Hard survival constraint — often binding before battery |
| Time in shadow | Minimise | Exponential cost penalty |
| Boulder hazard | From `hazard_cost.tif` | Continuous cost |

---

## Build Specifications

### Processing Steps

1. **Global 2D A\*** on `hazard_cost.tif` + time-varying illumination field → geometrically safe, power-aware baseline path (chance-constrained per Lamarre V6/V7).
2. **Spline reduction:** convert 2D path to 1D parametric curve.
3. **1D ODE integration along spline:** battery SoC and component temperature, with hard constraints.
4. **Compute maximum safe dwell time** at ice target + pre-compute escape paths back to sunlight.
5. Emit timestamped waypoints + battery/temperature time-series plots.

### Inputs
- `hazard_cost.tif` (from PRISM-Hazard)
- Chosen ellipse from `landing_candidates.geojson` (from PRISM-Site)
- Illumination time-series (solar geometry model)
- Rover power/thermal parameters (assumed/parameterised from literature)

### Outputs
- `route.geojson` — timestamped waypoints
- `dwell_time.json` — maximum safe dwell time at the ice
- Battery + temperature time-series plots (for the deck)

### Tools
- `networkx` or custom grid A*
- `scipy` (spline fitting, ODE integration)
- `matplotlib` for battery/temperature plots

---

## Fallback Plans

| Situation | Fallback |
|---|---|
| 4D/spline thermal integration slips | 2D energy-weighted A* with a hard "maximum steps in shadow" budget derived from a fixed thermal-survival time. Still demonstrates power/thermal-survival logic and yields a dwell figure. |

---

## Dependencies

| Direction | Dependency |
|---|---|
| **Consumes** | `hazard_cost.tif`; chosen ellipse from PRISM-Site; illumination time-series; rover params |
| **Feeds back → PRISM-Site** | Feasibility verdict (feasible route found / no feasible route) |
| **Feeds → PRISM-World** | Thermal/battery physics model → reused in digital twin |
| **Outputs** | `route.geojson` + `dwell_time.json` → PRISM-RL warm-start |

---

## Key Citations

| Ref | Citation | What it confirms |
|---|---|---|
| V6 | Lamarre, O. & Kelly, J. (2024). *"Safe Mission-Level Path Planning for Exploration of Lunar Shadowed Regions by a Solar-Powered Rover."* arXiv 2401.08558 | Chance-constrained spatio-temporal planning backbone |
| V7 | Lamarre, O. et al. (2023). *"Recovery Policies for Safe Exploration of Lunar PSRs by a Solar-Powered Rover."* arXiv 2307.16786 | Recovery/contingency policies |
| V8 | Fa, W., Wieczorek, M. & Heggy, E. (2011). *"Modeling polarimetric radar scattering from the lunar surface."* JGR Planets | Forward model for radar backscatter → terrain roughness |
