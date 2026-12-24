# 02 — Problem Decomposition

Independent breakdowns of the overall challenge into technical sub-problems, each analyzing the "obvious" approach and its failure modes. These establish *why* the problem is hard before any solution is proposed.

## Contents

| Document | Source file | Description |
|----------|-------------|-------------|
| `Decomposition-and-Failure-Modes.md` | `glm2.md` | "STEP 1 — DECOMPOSE." Detailed breakdown into sub-problems (1.1 PSR & doubly-shadowed crater identification, 1.2 subsurface ice detection from DFSAR polarimetry, 1.3 terrain hazard & roughness, 1.4 landing-site safety scoring, 1.5 rover traverse optimization, 1.6 ice volume estimation, 1.7 summary of hidden/oversimplified sub-problems). For each: the obvious approach and detailed failure mechanisms. Ends with the pipeline dependency issue between ice detection and traverse planning. |
| `Decomposition-Subproblems-Perplexity.md` | `perplexity.md` | A parallel decomposition into 7 sub-problems (adding (7) cross-validation, uncertainty quantification, and false-positive control). Confirm-before-proceeding style, with explicit failure mechanisms, edge cases, required additional measurements, a meta-note on dependencies/priorities, and a caveat on tool usage/citations. |
| `Research-Plan-and-Scope.md` | `deep-research-report.md` | "Step 1: Problem Decomposition and Scope." A research-planning view: objective, data & instruments, detection metrics, advanced methods, characterization goals, validation & ground truth, challenges & uncertainties, and stakeholders/applications. |

## Notes
- These are **three independent decompositions** of the same problem from different sources; they overlap in topic but differ in framing and detail. All are preserved per the no-deletion rule.
- Additional Step-1 decompositions are embedded as the opening sections of the two synthesis frameworks in `04-Methodology-and-Synthesis/` (`Hybrid-Methodology-Pipeline.md` Step 1, and `Architectural-Framework.md` Step 1).
