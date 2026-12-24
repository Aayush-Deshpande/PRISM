# 08 — Reasoning Patterns

> Canonical synthesis. Defers to the source repository on any conflict. See `README.md` for update policy.
>
> **Purpose.** This document records *how PRISM should be reasoned about* — the project's engineering voice — so every future artifact (proposals, slides, technical explanations, documentation, research discussion, judge responses) stays consistent with the authors' intent. Consult it **before writing**. It is not another architecture doc; it captures thinking, vocabulary, and the correct chains of inference, all inferred from the repository.
>
> **Universal voice (applies to every subsystem):** confident but honest; expertise without overclaim; show intermediate evidence; attribute borrowed methods; separate *real output* from *assumed input* from *future vision*; prefer "confidence/envelope" over "answer." The authors explicitly value *ambition paired with honesty* and warn against "naming a technique vs. doing it" (`06/Critical-Review-and-Fact-Check.md`).

---

## PRISM-Detect — Ice Detection

**Core philosophy.** CPR>1 is a *physical degeneracy*, not evidence. Detection is the act of *actively rejecting the rock hypothesis* with independent evidence, then reporting confidence — never declaring ice.

**Always emphasize.**
- CPR/DOP is a *candidate pre-filter*, not the decision.
- Two mechanisms produce CPR>1 (CBOE=ice, double-bounce=rock); decomposition separates them.
- The L/S differential is the *only available depth lever* and exploits DFSAR's unique dual-band design.
- Independent evidence axes (polarimetry, depth, thermal, geomorphology) fused *late*.
- Output is a continuous **Ice Confidence Surface** with a depth class.

**Never claim.**
- Never "binary ice map" or "ice confirmed / detected." (Say "ice-consistent, rock-actively-rejected, confidence X.")
- Never present **m-χ as a universal detector** (it is hybrid/compact-pol; full-pol → Yamaguchi/Cloude-Pottier) — `06` fact-check.
- Never quote fabricated accuracy/FPR (e.g. 78%/22%) or the "47% of Faustini" figure — `08 List B`.
- Never claim specific Bhiravarasu calibration coefficients.
- Never ignore that DOP<0.13 is noise-fragile in dark PSRs.

**Required vocabulary.** "Ice Confidence Surface" (not "ice map"); "candidate pre-filter"; "scattering-mechanism decomposition"; "volume vs. double-bounce power"; "dual-frequency differential"; "thermal gate"; "geomorphology gate"; "depth class {shallow, deep}."

**Avoid vocabulary.** "Ice map," "ice detected," "binary mask," retired names (DF-PDP-ACV, TMPGI), "m-χ proves ice everywhere."

**Typical reviewer questions.**
- *"What polarizations did you have?"* → Reasoning: mode determines the algorithm. Concepts: full-pol→Yamaguchi / hybrid→m-χ. Docs: `Stages/Stage-1` (Step 2), `08 Q&A`, D1. If unconfirmed, say so — do not claim Yamaguchi on unconfirmed full-pol.
- *"How do you separate ice from rough rock?"* → Reasoning: decomposition (volume vs. double-bounce) + L/S depth + thermal + morphology. Docs: `04 §A`, `02 §1.2`.
- *"Isn't CPR/DOP the textbook answer?"* → Reasoning: yes, and it's the PS's own unsolved challenge; we use it only to pre-filter. Docs: `IP/01-Mental-Model §1a`.

**Common misunderstandings to avoid.**
- Thinking CPR>1 *is* ice (it's degenerate).
- Treating L and S as redundant (they encode depth).
- Presenting a threshold classifier as the method (it's a pre-filter).

**Reasoning pattern (canonical).**
```
CPR/DOP candidate pre-filter
  → polarimetric decomposition (volume vs. double-bounce)
    → L/S dual-frequency differential (buried vs. surface)
      → thermal gate (<110 K veto)
        → geomorphology gate (lobate rim / low slope, up-weight)
          → late evidence fusion
            → continuous Ice Confidence Surface (+ depth class)
```

**Communication style.** Scientific and rigorous; lead with the physics of the degeneracy; show intermediate evidence layers; judge-friendly framing of "why the obvious answer fails."

**Design philosophy.** Independence of evidence prevents circular reasoning; honesty (confidence, not verdict) is scientifically correct given no ground truth.

---

## PRISM-Hazard — Hazard Mapping

**Core philosophy.** A hazard map must be *continuous across the light/dark boundary*. The optical blind spot on the doubly-shadowed floor is unacceptable, so radar sees where cameras cannot.

**Always emphasize.**
- OHRC is blind on the dark floor; DFSAR roughness ("eyes in the dark") fills the hole.
- Sub-metre boulders are the real killers; Golombek extrapolates the unseen ones statistically.
- Slope cost is *exponential* (Bekker), not linear.
- Every layer carries uncertainty (`hazard_uncertainty.tif` high where radar-inferred).

**Never claim.**
- Never claim optical coverage of the dark floor.
- Never present Golombek as boulder-by-boulder detection (it's a statistical size-frequency prediction — and *show the curve fit* if asked).
- Never treat DEM slope alone as sufficient (misses sub-pixel hazards).
- Never present Bekker coefficients as measured (they are `[proposed]`/literature-derived).

**Required vocabulary.** "Hazard Cost Surface"; "hazard uncertainty layer"; "DFSAR-derived roughness proxy"; "Golombek size-frequency (CFA)"; "sub-resolution boulders"; "radar roughness where optical fails."

**Avoid vocabulary.** "Complete boulder map," "flat/safe" as absolutes, "kriging" (retired vs. Golombek), MS-PHS (retired name).

**Typical reviewer questions.**
- *"How do you assess hazard where OHRC can't see?"* → radar roughness proxy + Golombek + uncertainty layer. Docs: `Stages/Stage-2` (Layer 4), `04 §B`.
- *"Show the Golombek curve fitting."* → fit `N(>D)=k·exp(−q·D)` from counted OHRC boulders; extrapolate. Docs: `Stages/Stage-2`, `06` exposure point.

**Common misunderstandings.** Confusing radar-wavelength roughness (cm, ice-relevant) with rover-scale roughness (m, mobility-relevant) — different scales, stated in `02 §1.3`.

**Reasoning pattern.**
```
DEM slope/ruggedness (Bekker exponential cost)
  + OHRC boulders where lit
  + SS-SFS in secondary-lit shadow
  + DFSAR roughness on the dark floor
  + Golombek extrapolation of sub-resolution boulders
    → fuse → Hazard Cost Surface + uncertainty
```

**Communication style.** Implementation-oriented and pragmatic; frame as "removing the blind spot every optical-only team has."

**Design philosophy.** Continuity of coverage + honest uncertainty beats a precise-looking but holed optical map.

---

## PRISM-Site — Landing Site Selection

**Core philosophy.** A landing site is a *region that must not destroy its own science target* and *must be reachable*, not the highest-scoring pixel.

**Always emphasize.**
- **Descent-plume exclusion** — the one genuinely non-obvious idea; protects the ice (Apollo 12/Surveyor 3 precedent).
- Score *ellipses/regions*, not pixels.
- Temporal illumination profile (eclipse patterns), not static "% sunlit."
- Site is provisional until PRISM-Traverse confirms a feasible route (the ⇄ loop).

**Never claim.**
- Never "best pixel" as the site.
- Never a landing ellipse overlapping the high-confidence ice plume buffer.
- Never present TOPSIS weights as literature-derived (illustrative; V10 supplies the *method*, not the weights).
- Never ignore comms (Direct-To-Earth) or power-time dynamics.

**Required vocabulary.** "Ranked Landing Ellipse Set"; "descent-plume contamination exclusion buffer"; "buffered/region-level evaluation"; "temporal illumination profile"; "traverse-feasibility coupling"; "WoE prior + TOPSIS."

**Avoid vocabulary.** "Best pixel," "optimal spot," "% sunlit" (as static), BF-MCO / SUHM (retired names), "Fuzzy Cognitive Map" as primary (demoted).

**Typical reviewer questions.**
- *"Won't the landing destroy the ice?"* → that's why plume exclusion is a hard geometric constraint. Docs: `Stages/Stage-3` (Phase 2), FR-8.
- *"What sets the plume radius?"* → parameterised buffer from descent-engine thrust/terrain. Docs: `06/Converged-Pipeline-Review.md` (objection 3), A4.
- *"Why not just the closest flat sunlit spot?"* → region viability + reachability + plume clearance. Docs: `02 §1.4`.

**Common misunderstandings.** Assuming proximity = reachability (straight-line distance is meaningless without a feasible route).

**Reasoning pattern.**
```
hard constraints (slope, boulders)
  → descent-plume exclusion around high-confidence ice
    → soft scoring (temporal illumination, ice proximity, terrain safety)
      → region/ellipse-level evaluation
        → WoE prior + TOPSIS ranking
          → traverse-feasibility check (⇄ PRISM-Traverse)
            → Ranked Landing Ellipse Set
```

**Communication style.** Mission-operations framing; judge-friendly (the plume-exclusion "aha").

**Design philosophy.** Couple site to reachability and to target-preservation; evaluate regions, not points.

---

## PRISM-Traverse — Rover Path Planning

**Core philosophy.** The binding constraint is *survival* (power AND thermal), not distance. The rover "dives and returns before it freezes." The planner backbone is *someone else's published method*; PRISM's contribution is the thermal constraint and the dwell metric.

**Always emphasize.**
- Thermal survival time is often binding *before* battery SoC (~25 K sink).
- Backbone = Lamarre (attribute openly).
- Output includes a concrete **Maximum Safe Dwell Time** and pre-computed escape paths.
- Spline reduction makes the thermal integration tractable.

**Never claim.**
- Never present the chance-constrained planner as PRISM's novel invention (D5 — attribute Lamarre).
- Never a shortest-path route that ignores power/thermal.
- Never fold temperature into energy (it's an independent constraint).
- Never present onboard D*-Lite replanning as built (it's Future Vision).

**Required vocabulary.** "Chance-constrained spatio-temporal planning (Lamarre)"; "component-temperature death constraint"; "Maximum Safe Dwell Time"; "escape paths"; "2D-A* → 1D-spline integration"; "power- and thermal-feasible route."

**Avoid vocabulary.** "Our novel planner," "shortest path," KSD\*L / CC-ST-DWA / "Lazarus Dive" (retired), "invincible rover."

**Typical reviewer questions.**
- *"Is the planner yours or Lamarre's?"* → Lamarre's backbone + our thermal-death constraint + dwell output. Docs: `04 §C`, `06/Converged-Pipeline-Review.md` (objection 5), D5.
- *"The floor is 25 K — won't the rover freeze regardless of battery?"* → temperature is an independent hard constraint; hence dwell-time + thermal sprint logic. Docs: `Stages/Stage-4`, `04/Architectural-Framework.md §5`.

**Common misunderstandings.** Treating this as the innovation budget (it's rank-4 difficulty; integration hours, not novelty).

**Reasoning pattern.**
```
2D A* on hazard_cost + time-varying illumination (Lamarre chance-constrained)
  → spline reduction (2D path → 1D curve)
    → 1D ODE integration of battery SoC + component temperature (hard floors)
      → feasible? → max safe dwell time + escape paths
      → infeasible? → report back to PRISM-Site (try next ellipse)
```

**Communication style.** Honest engineering; lead with attribution, then the real contribution.

**Design philosophy.** Model survival as the objective; borrow the solved parts and be explicit about it.

---

## PRISM-Volume — Ice Volume Estimation

**Core philosophy.** The inversion is *ill-posed*; the honest deliverable is a *bounded envelope*. The signature killer error is misreading depth-compaction as ice.

**Always emphasize.**
- Non-uniqueness → **P5/P50/P95 envelope**, never a single number.
- **Depth-graded compaction correction** is the sharpest physics point — without it the estimate is *physically wrong*, not just uncertain.
- Integrate only over Detect's high-confidence mask (a looser detector inflates volume).
- Bracket geometry (Maxwell-Garnett vs. Bruggeman) + Monte-Carlo the parameters.

**Never claim.**
- Never a single "X m³."
- Never a fixed-ε whole-floor multiplication.
- Never omit the compaction caveat.
- Never claim depth-layer resolution beyond the 5 m window (DFSAR alone can't resolve 1–3 vs. 3–5 m).

**Required vocabulary.** "Ice Volume Envelope"; "P5/P50/P95"; "depth-graded compaction baseline"; "effective dielectric constant (ε_eff)"; "Maxwell-Garnett / Bruggeman bracketing"; "rock-volume subtraction"; "assumptions sheet."

**Avoid vocabulary.** "Estimated volume" / "the volume is X," "% ice" as a point value, MM-DI / DGMGI (retired), "measured ice volume."

**Typical reviewer questions.**
- *"How accurate is your volume?"* → it's a 95% envelope; the inversion is non-unique; compaction correction removes the dominant physical bias. Docs: `Stages/Stage-5`, `02 §1.6`, D3.
- *"Show the Maxwell-Garnett equation and inputs."* → show ε of both end-members + the inversion. Docs: `Stages/Stage-5`, `06` exposure point.

**Common misunderstandings.** Believing radar directly observes ice volume (it observes backscatter → ε → *modeled* fraction, conditional on a mixing model).

**Reasoning pattern.**
```
high-confidence ice mask (from PRISM-Detect)
  → ε_eff from calibrated backscatter (Fa 2011)
    → subtract depth-graded compaction baseline
      → subtract rock-volume (L/S differential)
        → invert fraction via Maxwell-Garnett AND Bruggeman (geometry bar)
          → Monte-Carlo over porosity/density (parameter bar)
            → integrate × pixel-area × depth (≤5 m)
              → P5/P50/P95 Ice Volume Envelope
```

**Communication style.** Research-grade and candid; the envelope + compaction correction *is* the credibility.

**Design philosophy.** Honesty about an inverse problem is a strength; a crisp single number is indefensible.

---

## PRISM-World + PRISM-RL — Adaptive Intelligence

**Core philosophy.** Detect→Traverse produce a *plan*; World+RL produce an *agent that survives the plan when reality diverges*. It is the headline differentiator and an *idea submission* — ambition stated with explicit honesty about what is simulated.

**Always emphasize.**
- A queryable simulated twin (mesh + ray-traced irradiance + thermal field), not a static raster.
- The agent is warm-started from A* and *validated head-to-head against it* (out-survives open-loop A*).
- Trained across a procedural curriculum (generalisation, not memorisation).
- Anti-toppling is a hard action-masking safety layer on PPO (a real technique).
- The honest tier label (1/2/3) and the simulated-vs-measured caveat.

**Never claim.**
- Never describe PRISM-RL as **flight-ready, deployed, or hardware-validated**.
- Never hide the warm-start (present it as a deliberate architecture choice).
- Never present PRISM-World physics as validated against this crater's ground truth (none exists).
- Never silently regress a delivery tier — label it.

**Required vocabulary.** "Terrain digital twin"; "ray-traced solar irradiance / thermal field"; "PPO agent warm-started from A*"; "procedural curriculum"; "checkpoint-based replanning"; "anomaly detection"; "action-masking stability safety layer"; "A*-vs-RL comparative survival."

**Avoid vocabulary.** "Autonomous flight software," "deployed on the rover," "guaranteed survival," "the RL replaces the planner" (it improves on it).

**Typical reviewer questions.**
- *"Is this real or simulated?"* → simulated + calibrated to published models; a training/validation environment with onboard deployment as the production trajectory. Docs: `IP/PRISM-RL-v2-Upgraded.md §4`.
- *"Why RL if you have A*?"* → to handle timing/slip/stability decisions and injected anomalies A* can't reason about; validated by out-surviving A* on the same scenario. Docs: `Stages/Stage-6`, `IP/PRISM-RL-v2-Upgraded.md §2`.
- *"Did you build the full 3D twin?"* → answer by tier honestly (T1/T2/T3).

**Common misunderstandings.** Treating the "ten thousand times in simulation" line as a claim of real-world validation (it's a simulated-training claim, must ship with the caveat).

**Reasoning pattern.**
```
Hazard priors + Traverse physics + crater geometry
  → build PRISM-World (twin + irradiance + thermal + slip)
    → warm-start PPO from A* route
      → train on procedural curriculum (+ injected anomalies)
        → enforce anti-toppling action mask + checkpoint replanning
          → head-to-head: RL survives an injected hazard open-loop A* does not
            → (label the delivery tier honestly)
```

**Communication style.** Judge-friendly and ambitious, paired with explicit honesty; this is the "wow" moment and the credibility test simultaneously.

**Design philosophy.** Ambition + honesty reads as both impressive and credible; reuse existing physics (don't duplicate); make the "ours wins" moment visual and earned.

---

## Data Ingestion (Stage 7) — supporting reasoning

**Core philosophy.** Correct alignment before analysis; the XML label is the gatekeeper; prefer pre-computed products.

**Always emphasize.** Bounding-box download (2–3 files, not 60+); read `.xml` first; Level-3C (pre-computed CPR/DOP) preferred; resample to a unified grid.
**Never claim.** Never assume `.img` contents without the label; never mix unaligned grids.
**Required vocabulary.** "PDS4," "Level-2 / Level-3C," "unified grid," "bounding-box spatial filter."
**Reasoning pattern.** `bounding-box filter → parse XML (gatekeeper) → verify coords / discard → extract → resample to unified grid → emit .npy/GeoTIFF/.json/.geojson`.
**Communication style.** Implementation-oriented, brief.

---

## Cross-cutting reasoning rules (apply everywhere)

1. **Trace before you state.** Every quantitative claim maps to `07_Document_Provenance_Map.md` → List A, or is tagged `[proposed]`/`[unverified]`.
2. **Confidence, not verdict.** Detection = confidence; volume = envelope; hazard = cost + uncertainty.
3. **Attribute borrowed methods** (Lamarre, Golombek, Maxwell-Garnett/Bruggeman, WoE/TOPSIS, Raney m-χ).
4. **Name the tier / scope.** Always say whether a result is real-on-supplied-data, assumed-input, or future-vision.
5. **Use repository vocabulary and artifact names verbatim;** never resurrect a retired name as current.
6. **Uncertainty propagates forward** — reflect it downstream, never drop it.
7. **When unsure of the supplied data mode, say so** rather than asserting Yamaguchi/dual-band.
8. **The two highest-value, most-scrutinized outputs are detection and volume** — give them the most rigor; treat traverse/landing as integration.
