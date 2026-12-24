# Stage 6 — Adaptive Intelligence: PRISM-World + PRISM-RL

> **"Every other team will hand you a path. We hand you a rover that has already survived this crater ten thousand times in simulation before it ever moves."**

---

## What This Stage Does

PRISM-Detect through PRISM-Traverse produce an optimal *plan*. PRISM-World + PRISM-RL produce an *agent that survives the plan's execution even when reality diverges from the plan*.

- **PRISM-World:** A simulated 3D terrain digital twin of the crater, with ray-traced solar irradiance and a thermal field. The infrastructure every other subsystem benefits from.
- **PRISM-RL:** A PPO-based reinforcement learning agent trained inside PRISM-World, warm-started from PRISM-Traverse's A* route, that makes adaptive real-time navigation decisions.

---

## PRISM-World — The Terrain Digital Twin

### What It Is

A simulated environment built from real data and physics:

#### Component 1 — Terrain Mesh
- **If interior DEM is supplied:** derive directly from OHRC stereo / LOLA.
- **If not:** generate a procedurally consistent terrain matching the crater's known rim geometry, slope statistics, and PRISM-Hazard's boulder-density priors.
- Label which tier is used — honestly.

#### Component 2 — Solar Irradiance Model (Ray-Traced)
- Sun position/elevation as a function of lunar libration + crater's actual latitude (87.2° S).
- Ray-traced against the terrain mesh to produce a **time-varying shadow map**.
- This is the same physical reasoning in the mental model for "doubly shadowed" — PRISM-World makes it a literal, queryable simulated surface.

#### Component 3 — Thermal Field
- Derived from the irradiance model:
  - Lit terrain warms (up to ~200–300 K on sunlit rim).
  - Shadowed terrain sits near the ~25 K PSR floor.
- Consistent with the thermal-death constraint in PRISM-Traverse.

#### Component 4 — Surface Interaction Model
- Lightweight regolith mechanics (slope-dependent wheel slip, loose-regolith sinkage risk).
- Calibrated against published lunar/Mars rover mobility studies.
- Not invented from scratch — parameterised from literature.

### Why PRISM-World Is the Differentiator

Most teams treat "terrain" as a static raster computed once. PRISM-World is a **simulated physical environment that can be queried, re-sampled, and used to train and stress-test an agent under conditions that were never explicitly engineered by hand** — including combinations of slope, slip, and shadow timing the team never manually considered.

---

## PRISM-RL — The Adaptive Navigation Agent

### What It Is

A **PPO (Proximal Policy Optimization) agent** (via `stable-baselines3`) trained inside PRISM-World.

**Not** a reactive correction layer bolted under a fixed path. An agent that makes **real navigation decisions** informed by live terrain, slip, illumination, and survival state — and is **validated against the deterministic A* baseline**.

### Why It's Feasible in 30 Hours

Four design choices keep this buildable:

#### 1. Warm-Start from PRISM-Traverse's A* Solution
The A* route isn't discarded — it becomes the **reference trajectory and initial policy bias**.

```python
# Warm-start: initialise PPO policy network to bias toward A* waypoints
# Then train to do BETTER than the A* baseline
```

> Present this as a deliberate architecture choice: *"We don't make the agent learn navigation from nothing — we make it learn to do better than our own best deterministic planner."*

#### 2. Narrow, Structured State Space

```python
state = {
    'local_slope': slope_from_DEM(current_pos),
    'slip_estimate': measured_slip_ratio,
    'bearing_to_waypoint': bearing_angle,
    'distance_to_waypoint': euclidean_distance,
    'state_of_charge': battery_soc,
    'thermal_margin': temperature - T_death,
    'irradiance_forecast': prism_world.query_shadow_forecast(current_pos, lookahead=30)  # 30-min lookahead
}
```

The **irradiance forecast** is a unique advantage of the simulated environment — real rovers can't see the future, but a digital twin can hand the agent forecasted shadow timing.

#### 3. Small Network, CPU/Light-GPU Trainable

```python
from stable_baselines3 import PPO

model = PPO(
    "MlpPolicy",
    env=PRISMWorldEnv(),
    n_steps=2048,
    batch_size=64,
    learning_rate=3e-4,
    verbose=1
)

# Warm-start policy toward A* trajectory
model.policy.load_a_star_prior(a_star_route)

# Train
model.learn(total_timesteps=500_000)
```

#### 4. Procedural Curriculum (Generalisation, Not Memorisation)

Train across many PRISM-World terrain/illumination variants:
- Slope variations
- Slip coefficient perturbations
- Shadow-timing perturbations
- Injected hazard scenarios (boulder, regolith pocket)

This produces a policy evaluated for **generalisation**, not memorisation of one crater instance.

---

## Checkpoint-Based Mission Structure

### Decompose the Traverse into Checkpoints

PRISM-Traverse's A* route is decomposed into **checkpoint waypoints** at natural decision points:
- Before a slope transition
- Before entering deeper shadow
- Before a terrain-uncertainty zone flagged by PRISM-Hazard's confidence map

### At Each Checkpoint, PRISM-RL Re-Evaluates

```python
def checkpoint_decision(state_at_checkpoint):
    soc = state.battery_soc
    thermal_margin = state.temperature - T_death
    accumulated_slip = state.slip_since_last_checkpoint

    # Check forecasted illumination window
    next_shadow_window = prism_world.query_shadow_forecast()

    if thermal_margin > SAFE_MARGIN and soc > SoC_THRESHOLD:
        return 'PROCEED'  # Healthy margins, continue on reference segment
    elif next_shadow_window.better_in_30min:
        return 'DWELL'    # Wait briefly for a better thermal/power window
    else:
        return 'RETREAT'  # Return to last checkpoint (rollback anchor)
```

This is a behavior that **emerges from training** — not a hand-coded rule. A rigid open-loop A* execution cannot do this.

---

## Real-Time Anomaly Detection

The agent monitors live signals against its learned expectations:

### 1. Slip Anomaly
```
measured_slip >> terrain_model_predicted_slip
→ Undetected hazard (loose regolith pocket, unmapped boulder edge)
```

### 2. Thermal/Power Anomaly
```
SoC or temperature trending off predicted curve faster than model expected
→ Dwell-time/route budget at risk before actual failure
```

### 3. Stability Anomaly (Anti-Toppling Constraint)
```
roll/pitch estimate > stability threshold
OR projected CoG vs. wheel-contact polygon margin shrinks below safe bound
→ ACTION MASKING: policy CANNOT select any action that would push stability
   margin past the safe threshold
```

This is **action masking on top of PPO** — a legitimate, published technique — not a soft reward penalty. The rover is mechanically prevented from tipping.

### Three-Tier Response to Anomalies

1. **Micro-correct** — small local adjustment, stay on route.
2. **Reroute to next checkpoint** via alternate local path (re-querying PRISM-Hazard's cost surface around the anomaly location).
3. **Retreat to last checkpoint** if anomaly is severe enough.

---

## The Demoable Moment (The Slide That Wins)

A side-by-side animation or short clip:

| Left: A* Open-Loop | Right: PRISM-RL |
|---|---|
| Rigid A* path executed blind | Same starting conditions |
| Hits injected anomaly (slip event or stability violation) | Detects anomaly in real-time |
| **FAILS** — stranded, tipped past margin, or thermal-death | Triggers micro-correction or checkpoint rollback |
| | **Completes the mission safely** |

This is the single most concrete, visual, judge-legible proof that the system is "smart" rather than just well-engineered.

---

## Updated Pipeline Integration

```
PRISM-Detect → PRISM-Volume
       ↓
PRISM-Hazard ──┐
               ├─→ PRISM-World (terrain digital twin + solar irradiance model)
PRISM-Site ⇄ PRISM-Traverse (A* baseline route + reference trajectory)
                                    ↓
                        PRISM-RL (trained inside PRISM-World,
                          warm-started from PRISM-Traverse)
                                    ↓
            [demonstrated: simulated stress-test recovery + A*-vs-RL
                          comparative survival result]
```

**PRISM-World consumes:**
- PRISM-Hazard's cost/boulder-density priors
- Crater's known geometry/latitude (for irradiance model)
- PRISM-Traverse's thermal/battery physics (reused, not duplicated)

**PRISM-RL produces:**
- Trained policy
- Training/reward curves
- ≥1 head-to-head simulated scenario where the RL-adapted run survives a hazard the literal A* execution does not

---

## Build Tiers (Pick Honestly Before the Deck)

| Tier | What Gets Built | Claim |
|---|---|---|
| **Tier 1 (Full)** | 3D terrain mesh + ray-traced irradiance + trained PPO agent + comparative survival demo | Full PRISM-World + PRISM-RL |
| **Tier 2 (Time-constrained)** | 2D terrain digital twin (grid-based) + simplified irradiance field + same RL training loop | Still delivers "trained-in-simulation beats open-loop A*" |
| **Tier 3 (Last resort)** | Full MDP + environment design + reward function shown + any partial training curves | Production-vision centerpiece, honestly labeled |

> **Never silently regress a tier.** An honestly labeled Tier 2 result beats an unlabeled, half-finished Tier 1 claim every time.

---

## Build Specifications

### Inputs
- PRISM-Hazard cost surface + boulder-density priors
- Crater geometry/latitude (for solar model)
- PRISM-Traverse route (warm-start reference)
- Rover power/thermal parameters

### Outputs
- Trained PPO policy
- Training + reward curves
- `rl_vs_astar_comparison.mp4` or equivalent visual

### Tools
- `stable-baselines3` (PPO)
- `gymnasium` or custom environment class
- `numpy`, `scipy` (terrain/physics simulation)
- `matplotlib` / `pyvista` / `open3d` (optional visualisation)
