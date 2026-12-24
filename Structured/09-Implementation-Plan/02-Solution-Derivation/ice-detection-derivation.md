# Ice Detection Derivation → PRISM-Detect

**What the PS needs here:** evidence that a high-CPR floor signature is *ice* and not *rock*, with **no ground truth** available for this crater.

## Reject the obvious approach (by name)
**"Threshold CPR > 1 & DOP < 0.13 → binary ice mask."** This is the guaranteed single-LLM-pass answer and the PS literally suggests it.

Rejected because, per the mental model §1b:
- CPR > 1 is a **physical degeneracy** — CBOE (ice volume scatter) and double-bounce (blocky rock/ejecta) both produce it, and both occur on a crater floor. The threshold cannot separate them.
- DOP < 0.13 is **noise-fragile** in radiometrically dark PSRs; low DOP can be depolarization or low SNR.
- It yields **no depth information**, yet the target is explicitly *subsurface*.
- It reproduces the exact thing the PS calls the unsolved "key challenge" and fails the most-weighted evaluation criterion.

This is a *real* rejection, not a forced one: the obvious method is degenerate against the physics.

## Why PRISM-Detect is the right tool (reasoning chain)
1. **Polarimetric decomposition** (m-χ for hybrid-pol product / Yamaguchi or Cloude-Pottier for full-pol) separates volume-scattering power from double-bounce power — attacking the CPR degeneracy at its physical root. *Necessary, not optional.*
2. **L/S dual-frequency differential** adds the only available **depth** discriminator (volume-like at L but surface-like at S ⇒ buried). Directly serves the "subsurface" requirement; no single-band method can do this.
3. **Geomorphology gate** (lobate rim / low interior slope) is an **independent, non-radar** evidence axis (the verified Sinha 2026 result keyed on a lobate-rim Faustini crater). Independence is what makes the confidence non-circular.
4. **Thermal gate (<110 K)** is a free physics disqualifier — ice is not stable warmer.
5. **Output = continuous Ice Confidence Surface (not binary)** matches the no-ground-truth reality: report confidence + active rock-rejection, never "ice confirmed."

## Check against the mental model
Holds — **conditioned on the supplied data actually being dual-band and polarimetric.** If it is single-band or hybrid-only, stages 1–2 degrade gracefully via the build-start branch (see `04-Design-Decisions.md`, D1). The geomorphology gate uses OHRC/DEM where available, with a DFSAR-only fallback (D2).

## Dependencies on adjacent sub-problems
- **Feeds PRISM-Site:** high-confidence components of the Ice Confidence Surface define the plume-exclusion buffer centers and the proximity target.
- **Feeds PRISM-Volume:** volume is integrated *only* over high-confidence components — detection confidence bounds which pixels enter the volume sum.
- **Consumes (optionally):** OHRC/DEM for the geomorphology gate; a thermal/illumination layer for the thermal gate.
