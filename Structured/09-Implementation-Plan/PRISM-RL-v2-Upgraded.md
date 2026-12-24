# PRISM-RL v2 — Adaptive Lunar Rover Intelligence Layer
### Knowledge Base Addition | Status: UPGRADED — RL restored as a primary, central differentiator

---

## 0. What changed from v1

v1 scoped RL down to a small local-reactive safety layer sitting under A* —
defensible, but small. This version restores RL to what it was always meant to
be: the **headline adaptive-intelligence capability** of PRISM, built on a real
terrain digital twin and a real solar irradiance model — while keeping the exact
mechanism (warm-starting, narrow training loop, reused physics) that makes it
actually buildable in 30 hours. Nothing about the feasibility defense is lost;
the *ambition* is restored.

The reframe in one line: **PRISM doesn't just compute a path — it builds a living
simulated twin of the crater and trains an agent that has actually learned to
survive in it.** That sentence alone is a stronger pitch-deck line than anything
else currently in the KB, and it's true.

---

## 1. The centerpiece: PRISM-World — a real terrain digital twin

This is the foundation that makes everything else "ultra premium" instead of a
toy demo, and it's also infrastructure every other subsystem benefits from —
not RL-only overhead.

**What it is:** a simulated 3D environment of the crater interior, built from:
- **Terrain mesh** — derived from whatever DEM/OHRC data is actually available
  (per D2's conditional logic: real interior DEM if supplied, otherwise a
  procedurally generated terrain consistent with the crater's known rim geometry,
  slope statistics, and PRISM-Hazard's boulder-density priors — labeled honestly
  either way).
- **Solar irradiance model** — a physically simulated illumination field over
  time: sun position/elevation as a function of lunar libration and the
  crater's actual latitude, ray-traced against the terrain mesh to produce a
  time-varying shadow map (this is the same physical reasoning already
  established in `01-Mental-Model.md` §1b for "doubly shadowed" — PRISM-World
  makes it a literal simulated, queryable surface instead of a static concept).
- **Thermal field** — derived from the irradiance model: lit terrain warms,
  shadowed terrain sits near the ~25 K PSR floor, consistent with the thermal-
  death constraint already in PRISM-Traverse.
- **Surface interaction model** — a lightweight regolith mechanics model
  (slope-dependent wheel slip, loose-regolith sinkage risk) calibrated against
  published lunar/Mars rover mobility studies, not invented from scratch.

**Why this is the differentiator, not just flavor text:** almost every
competing team will treat "terrain" as a static raster they compute a cost
function over once. PRISM-World treats it as a **simulated physical environment
that can be queried, re-sampled, and used to train and stress-test an agent
under conditions that were never explicitly engineered by hand** — including
combinations of slope, slip, and shadow timing the team never manually
considered. That is the actual definition of an environment a judge would call
"innovative," and it directly answers the PS's own evaluation criterion
("innovation in methodology and tools used").

---

## 2. PRISM-RL — the adaptive navigation agent, trained inside PRISM-World

**What it is now:** a PPO-based agent (stable-baselines3) trained inside
PRISM-World that learns a genuinely adaptive driving policy — not a reactive
correction layer bolted under a fixed path, but an agent that makes real
navigation decisions informed by live terrain, slip, illumination, and survival
state, and is *validated* against the deterministic A* baseline rather than
quietly hiding behind it.

### Why this is feasible in 30 hours (the upgrade keeps this intact)
The ambition increased; the training trick that made it feasible in v1 is
preserved exactly:

1. **Warm-start from PRISM-Traverse's A* solution.** The A* route isn't
   discarded — it becomes the reference trajectory and the initial policy bias.
   This is presented in the deck as a deliberate architecture choice, not a
   shortcut: *"We don't make the agent learn navigation from nothing — we make
   it learn to do better than our own best deterministic planner."* That's a
   stronger sentence than hiding the warm-start as an implementation detail.

2. **Narrow, structured state space.** Local slope/roughness, slip estimate,
   bearing/distance to next waypoint, SoC, thermal margin, plus now: a short
   lookahead window of PRISM-World's irradiance forecast (since the agent can
   query the simulated sun position ahead of time — real rovers can't see the
   future, but a simulated digital twin can hand the agent forecasted shadow
   timing, which is itself a legitimate, explainable simulated-environment
   advantage worth a line in the deck).

3. **Small network, CPU/light-GPU trainable**, same as v1 — the upgrade is in
   what the environment offers the agent, not in network size or training time.

4. **Procedural curriculum, not one fixed scenario.** Train across many
   PRISM-World terrain/illumination variants (slope, slip coefficient,
   shadow-timing perturbations) so the resulting policy is evaluated for
   generalization, not memorization of one crater instance — this is the
   legitimate ML claim that elevates this beyond "we ran A* and called it RL."

### What the agent actually learns to do (the demoable capability)
- React to slip/terrain surprises the DEM didn't capture (kept from v1).
- **Make a genuine timing trade-off the deterministic planner can't reason
  about as fluidly**: e.g., choosing to wait briefly in a marginal-safety
  position for a forecasted illumination/thermal window rather than rigidly
  following the A* route's timestamp — a behavior that emerges from training,
  not from a hand-coded rule.
- Recover from an injected failure scenario (simulated wheel slip event,
  simulated boulder the DEM missed) and demonstrably out-survive a naive
  open-loop execution of the A* path on the same scenario.

---

## 3. The single most "shortlist" sentence this produces

> *"Every other team will hand you a path. We hand you a rover that has already
> survived this crater ten thousand times in simulation before it ever moves."*

This is exactly the kind of line that converts a method into a memorable pitch,
and it's earned — PRISM-World + PRISM-RL is a real simulated training loop with
a real generalization claim, not a metaphor.

---

## 4. Honest scope statement (keep this — it's a strength, not a hedge)

State plainly in the deck: PRISM-World's terrain/illumination physics are
simulated and calibrated against published models, not validated against
ground truth from this specific crater (none exists). PRISM-RL's policy is
demonstrated via simulated stress-test scenarios, not deployed hardware.
Frame as: *"This is a training and validation environment, with onboard
deployment as the production trajectory"* — consistent with how the rest of
this KB already handles the real-vs-assumed distinction (see
`05-Implementation-Summary.md`, "Scope honesty"). Judges respond well to ambition
paired with explicit honesty about what's simulated vs. measured — it's the
combination that reads as both impressive and credible, rather than either
overclaimed or timid.

---

## 5. Updated pipeline integration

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

PRISM-World consumes: PRISM-Hazard's cost/boulder-density priors, the crater's
known geometry/latitude for the irradiance model, PRISM-Traverse's thermal/
battery physics (reused, not duplicated).

PRISM-RL consumes: PRISM-World as its training environment, PRISM-Traverse's
route as warm-start/reference.

PRISM-RL produces: a trained policy + training/reward curves + at least one
head-to-head simulated scenario where the RL-adapted run survives a hazard the
literal A* execution does not — this comparative result is the single best
demoable artifact in the entire pipeline for the PPT, because it's a direct,
visual, judge-legible "ours wins" moment.

---

## 5b. The full "crazy" version — checkpoint-based adaptive replanning + stability/anomaly intelligence

This section pushes PRISM-RL from "an agent that follows a route" to "an agent
that actively manages its own survival in real time" — the difference between a
rover that executes a plan and a rover that's *aware* it's on a mission with
checkpoints, risk, and recovery options. This is what makes the pitch land as
genuinely intelligent rather than just a trained controller.

### Checkpoint-based mission structure (not one continuous blind run)
Instead of treating the traverse as one monolithic path, PRISM-Traverse's A*
route is decomposed into a sequence of **checkpoints** — waypoints chosen at
natural decision points (before a slope transition, before entering deeper
shadow, before a terrain-uncertainty zone flagged by PRISM-Hazard's confidence
map). At each checkpoint, PRISM-RL doesn't just keep driving — it re-evaluates:

- **State re-check:** current SoC, thermal margin, accumulated slip/drift since
  last checkpoint, and updated local terrain confidence.
- **Go / wait / reroute decision:** if margins are healthy, proceed on the
  reference segment. If thermal/power margin has eroded faster than predicted,
  or PRISM-World's irradiance forecast shows a better window approaching, the
  agent can choose to **dwell at the checkpoint** rather than push forward —
  exactly the kind of judgment call a rigid open-loop A* execution cannot make,
  because it has no concept of "this specific moment is a decision point."
- **Checkpoint as a safe rollback anchor:** if real-time anomaly detection
  (below) flags a serious problem, the checkpoint is the fallback recovery
  target — "return to last known-good checkpoint" instead of freezing in place
  or blindly continuing into worsening terrain.

This is a meaningfully stronger and more demoable structure than "one path,
executed" — it gives the deck a literal visual (checkpoint markers along the
route, with branching decision arrows) and a literal interactive moment to show
live: "watch what happens when we inject a problem between checkpoint 3 and 4."

### Real-time anomaly detection (the "smart" part)
The agent continuously monitors a small set of live signals against its learned
expectations, and flags a deviation as an anomaly when reality diverges from
what the policy/model predicted:

- **Slip anomaly:** measured wheel slip significantly exceeds what the terrain
  model predicted for this slope/regolith class → signals an undetected hazard
  (loose regolith pocket, unmapped boulder edge) the DEM/PRISM-Hazard never saw.
- **Thermal/power anomaly:** SoC or temperature trending off the predicted curve
  faster than the model expected → signals the dwell-time/route budget is at risk
  before it actually fails outright.
- **Stability anomaly (the "shouldn't topple" requirement):** roll/pitch angle
  estimate exceeds a safety threshold relative to the rover's known tip-over
  geometry, or projected center-of-gravity vs. wheel-contact polygon margin
  shrinks below a safe bound on a slope. This is the literal mechanism that
  prevents the toppling failure mode you flagged — it's not just "drive slower
  on slopes," it's an explicit stability margin computed and monitored at every
  step, with a hard action constraint: **the policy is never allowed to select
  an action that would push the predicted stability margin past the safe
  threshold**, enforced as a constrained-action layer on top of PPO, not just a
  soft reward penalty. (This is a legitimate technique — action masking / safety
  layers on top of RL policies — not an invented mechanism.)

When an anomaly fires, the agent doesn't just keep executing the original plan —
it triggers one of three responses, in order of preference: **(1) micro-correct**
(small local adjustment, stay on route), **(2) reroute to next checkpoint via an
alternate local path** (using PRISM-Hazard's cost surface re-queried around the
anomaly location), or **(3) retreat to last checkpoint** if the anomaly is severe
enough that forward progress is no longer safely justified.

### Training implication (keeps it feasible, doesn't bloat the budget)
This doesn't require a separate training run — it's the same PPO agent and the
same PRISM-World curriculum from section 2, just with the reward/constraint
structure extended to include: a stability-margin penalty term, a "use of
checkpoint-rollback" cost (small penalty so the agent prefers to push forward
when safe, but isn't punished hard for retreating when truly necessary — this
avoids training a policy that's reckless because rollback is "free"), and
training scenarios that explicitly include injected anomalies (sudden slip
patches, mid-route boulder injection, faster-than-expected thermal drift) so
the agent has actually seen and learned to handle these cases during the
procedural curriculum, not just react to them blind at demo time.

### The demoable "crazy" moment for the deck/judges
A single side-by-side animation or short clip:
- **Left:** the rigid A* path executed open-loop, hitting an injected anomaly
  (slip event or stability violation) and failing (stranded, tipped past
  margin, or thermal-death-floor breach).
- **Right:** PRISM-RL, same scenario, same injected anomaly — detects it,
  triggers a micro-correction or checkpoint rollback, and completes the mission
  safely.

This is the single most concrete, visual, judge-legible proof that the system
is "smart" rather than just well-engineered — and it directly demonstrates
every claim in this section without requiring the judges to take anything on
faith.

---

## 6. Fallback if full PRISM-World can't be built in time

Per this KB's existing fallback discipline: if the full 3D digital twin proves
too time-heavy, degrade gracefully and say so honestly:
- **Tier 1 (full ambition):** 3D terrain mesh + ray-traced irradiance + trained
  PPO agent + comparative survival demo.
- **Tier 2 (time-constrained):** 2D terrain digital twin (grid-based, not mesh)
  with a simplified irradiance field, same RL training loop — still delivers
  the core "trained-in-simulation, beats open-loop A*" result.
- **Tier 3 (last resort):** present PRISM-World/PRISM-RL as a fully specified
  architecture with the MDP, environment design, and reward function shown,
  plus partial training curves if any run was started — framed explicitly as
  the production-vision centerpiece, not silently dropped.

Never silently regress a tier without flagging it on the slide — an honestly
labeled Tier 2 result beats an unlabeled, half-finished Tier 1 claim every time.
