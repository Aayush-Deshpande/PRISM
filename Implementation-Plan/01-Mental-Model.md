# 01 — Mental Model of the Problem (Step 1)

Built by re-reading the original problem statement (`00-Overview/Problem-Statement.md`) fresh, before consulting the converged KB. This is the lens every derivation is checked against.

## 1a. What is actually being asked (stripped of the PS's suggested workflow)

The PS supplies **one specific doubly shadowed crater** plus **DFSAR data of it**, and asks for five deliverables. Core ask, reduced:

> *Given radar (and imagery) of this one cold crater, give defensible evidence about whether there is subsurface ice under its floor and how much, and a realistic plan for a solar rover to physically reach that ice without dying.*

Two consequences the "Expected Workflows" section obscures:

1. **PSR / doubly-shadowed-crater identification is NOT the hackathon task.** The crater is *given*. "Map PSRs and identify doubly shadowed craters" is a full-mission activity; for 30 hours it collapses to *characterizing the shadow/thermal state of the one given crater*. Building a hemisphere-scale secondary-illumination identifier is misallocated effort unless reframed.
2. **The PS gives the detection "answer key" (CPR > 1, DOP < 0.13) as a trap.** That threshold is exactly what the PS itself calls the unsolved "key challenge." Submitting it = submitting the unsolved part dressed as solved. The test is whether you understand *why it's insufficient*.

## 1b. Underlying physical/scientific reality (reasoned)

- **Why CPR > 1 is ambiguous (central physics):** it arises from (i) Coherent Backscatter Opposition Effect — multiple forward scatter in low-loss water ice preserves same-sense polarization → high CPR; and (ii) double-bounce/dihedral off blocky rocks/ejecta → also high CPR. Both occur on a crater floor. CPR alone cannot separate ice from rock — a physical degeneracy, not a calibration issue.
- **What breaks the degeneracy:** the full polarimetric signature (scattering-mechanism decomposition) distinguishes volume vs. double-bounce; and two frequencies discriminate depth — L (~24 cm) penetrates ~meters, S (~12 cm) shallower. Volume-like at L but surface-like at S ⇒ buried, not surface roughness. This dual-band differential is the dataset's unique diagnostic lever.
- **DOP is fragile in PSRs:** low DOP comes from depolarization (volume) *and* from low SNR. PSR floors are dark/noisy, so a fixed 0.13 cutoff conflates physics with noise.
- **Illumination geometry:** "doubly shadowed" = shielded from direct sun *and* secondary (scattered + thermal-IR) light → ~25 K vs. ~110 K. Establishes ice plausibility; for the given crater it's context, not a search.
- **Terrain hazard reality:** lethal hazards are sub-metre boulders. Global DEMs (~10–20 m) miss them; OHRC (~0.25–0.3 m) sees them only where lit — and the science target floor is dark, so OHRC is blind exactly where the rover must go.
- **Rover power/thermal reality:** a solar rover in a PSR has zero generation and a ~25 K sink. It runs on stored energy *and* stored heat; the binding constraint is often **thermal survival time**, shorter than the battery limit. Traverse = dive-and-return-before-freezing, not shortest path.

## 1c. What evaluation criteria actually reward

| Criterion | Superficial ask | Actually rewards |
|---|---|---|
| Scientific robustness of ice detection | "Apply CPR/DOP" | Actively rejecting the rock false-positive with independent evidence; honest confidence, not a binary map |
| Accuracy & clarity | Pretty maps | Inspectable intermediate evidence layers |
| Landing-site feasibility | A flat spot | Power/comms realism + not destroying the target on landing; a region not a pixel |
| Traverse efficiency & safety | Shortest path | Power + thermal survival budgeting; return-to-sun |
| Innovation | Buzzwords | A non-obvious combination a single LLM pass wouldn't produce |
| Clarity | Slides | A coherent pipeline where each output feeds the next |

Row 1 carries the most weight and scrutiny — the PS names unambiguous detection as the open problem.

## 1d. Where the difficulty is concentrated (honest hierarchy)

1. **HARDEST — ice detection / rock-vs-ice disambiguation.** The named open problem; hard because the ambiguity is physical and there is **no ground truth** for this crater. Best honest output: "ice-consistent, rock-actively-rejected, with confidence," never "ice confirmed."
2. **HARD & ILL-POSED — ice volume estimation.** Non-unique inversion (porosity/ice-fraction/roughness/depth trade off). Easy to produce a number, easy for it to be order-of-magnitude wrong. Honest deliverable: a bounded envelope.
3. **INTEGRATION/EFFORT — terrain hazard & landing-site scoring.** Known CV/DEM/MCDM work. Only non-obvious idea: descent-plume exclusion.
4. **MOSTLY SOLVED ALGORITHMICALLY — traverse optimization.** Energy/thermal-aware planning is published (Lamarre). Contribution is the thermal-death constraint + dwell-time output, not the planner.

**Effort-allocation implication:** judging payoff is front-loaded on detection and volume honesty. Traverse and terrain are integration hours, not innovation budget. A plan that lavishes novelty on the planner and treats detection as "apply CPR/DOP" optimizes the wrong end.
