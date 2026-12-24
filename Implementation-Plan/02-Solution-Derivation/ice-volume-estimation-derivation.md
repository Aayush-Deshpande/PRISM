# Ice Volume Estimation Derivation → PRISM-Volume

**What the PS needs here:** "estimate the volume of subsurface ice within the top ~5 m" — a number, while the radar→volume inversion is fundamentally ill-posed.

## Reject the obvious approach (by name)
**"Assume a two-layer model, a fixed regolith dielectric constant, invert backscatter → ice thickness/fraction → × area × 5 m."**

Rejected because, per the mental model §1d:
- The inversion is **non-unique** — porosity, ice fraction, surface/interface roughness, and depth all trade off to produce the same backscatter. A single assumed-ε solution hides this.
- Critically, **regolith porosity decreases with depth** (compaction), so the *baseline* dielectric constant rises with depth even with zero ice. A constant-ε assumption **misreads compaction as ice and overestimates volume.** This is the sharpest physical error the obvious method makes.

Valid rejection — and the compaction point is the strongest single physics insight in the project.

## Why PRISM-Volume is the right tool
1. **Depth-graded dielectric baseline** — subtract the compaction-driven ε(depth) so natural densification is not counted as ice. *Non-negotiable; without it the estimate is physically wrong, not merely uncertain.*
2. **Rock-volume subtraction via L/S differential** — remove the volume-scatter contribution of blocky regolith before attributing the residual to ice.
3. **Maxwell-Garnett vs. Bruggeman bracketing + Monte-Carlo over porosity/density** — converts the non-uniqueness into an explicit error bar instead of a false-precision number.
4. **Output = 95% volume envelope**, integrated only over PRISM-Detect's high-confidence ice, capped at L-band penetration (≤5 m).

## Honest check against the mental model
Holds **directionally**, but the depth-graded profile and mixing parameters are **not measured for this site** → the deliverable must be an **envelope with stated assumptions**, never a headline single number (Flag F3). This is consistent with the KB. This sub-problem is rank-2 hardest precisely because honesty (a range) is scientifically correct while a crisp number would be indefensible.

## Dependencies on adjacent sub-problems
- **Consumes** PRISM-Detect's high-confidence ice mask (where to integrate) and DFSAR backscatter.
- **Independent of** PRISM-Site/PRISM-Traverse (volume is a science product, not a routing input), but shares the detection confidence that gates which pixels count.
