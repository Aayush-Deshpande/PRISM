# 04 — Design Decisions & Build Notes (accepted)

These are the design positions of the converged PRISM pipeline. Items that were previously hedged purely for lack of formal proof are **accepted here as legitimate design decisions** — the ideas are sound and form part of the proposed solution. The only things still treated as "confirm/avoid" are (a) one-time data checks at build start and (b) genuinely false data that must not be re-introduced (the fabricated figures documented in `08/Verified-Reference-List.md`).

## D1 — PRISM-Detect: full-pol decomposition + L/S dual-frequency differential (ACCEPTED)
The detection method — polarimetric decomposition (m-χ / Yamaguchi / Cloude-Pottier) plus the L/S dual-frequency differential for depth discrimination — is an accepted, physically sound core method. **Build note (one-time check, not a flag):** on receipt, inspect the supplied DFSAR product and branch by what's present — full-pol → Yamaguchi; hybrid/compact → m-χ; single-band → the radar-discrimination fallback in `03-Build-Plan/fallback-plans.md`. The idea stands either way; the branch just picks the implementation.

## D2 — Auxiliary terrain inputs (OHRC/DEM) — accepted with graceful degradation
PRISM-Hazard, PRISM-Detect's geomorphology gate, and PRISM-Traverse use OHRC/DEM where available. **Build note:** if the supplied cut is DFSAR-only, those stages degrade gracefully (DFSAR-roughness proxy on the dark floor; coarse public DEM such as LOLA, or a procedurally generated interior terrain consistent with the crater's geometry — labeled as such). This conditional handling is part of the design, not a defect.

## D3 — PRISM-Volume: depth-graded, rock-corrected dielectric inversion (ACCEPTED)
The depth-graded compaction correction + rock-volume subtraction + Maxwell-Garnett/Bruggeman bracketing is the accepted volume method. It is reported as a **95% envelope** because that is the scientifically correct form for an inverse problem — this is a strength of the method, not a hedge. The compaction profile and mixing priors are taken from published lunar regolith models.

## D4 — Scope of doubly-shadowed-crater identification (ACCEPTED scoping)
The crater is given, so for the hackathon PRISM characterizes the given crater's shadow/thermal state, and full hemisphere-scale PSR identification (secondary-illumination ray-casting) is presented as the production-scale extension. This is a deliberate, correct scoping decision.

## D5 — PRISM-Traverse: chance-constrained spatio-temporal planning + thermal-death constraint (ACCEPTED)
The planning backbone follows the published chance-constrained spatio-temporal formulation (Lamarre, V6/V7); PRISM's contribution is the explicit component-temperature survival constraint, the hierarchical 2D→1D-spline tractability approach, and the maximum-safe-dwell-time output. Attributing the backbone openly makes the contribution clearer and stronger.

## D6 — PRISM-World + PRISM-RL: adaptive intelligence layer (ACCEPTED as a central differentiator)
PRISM-World (terrain digital twin + ray-traced solar irradiance/thermal field) and PRISM-RL (PPO agent warm-started from PRISM-Traverse, procedural curriculum, checkpoint-based replanning, real-time anomaly detection, hard anti-toppling stability constraint via an action-masking safety layer) are accepted as a legitimate, well-reasoned proposed differentiator — no citation or feasibility proof required, it is an idea submission.
**Build note (tier choice, not a flag):** pick the delivery tier before building the deck, per `PRISM-RL-v2-Upgraded.md` §6 —
- **Tier 1:** 3D terrain mesh + ray-traced irradiance + trained PPO agent + comparative survival demo.
- **Tier 2:** 2D grid twin + simplified irradiance, same RL loop — still delivers the "trained-in-simulation beats open-loop A*" result.
- **Tier 3:** present the full architecture (MDP, environment design, reward function) + any partial training curves as the production-vision centerpiece.
Label the tier honestly on the slide; an honest Tier 2 beats an unlabeled half-finished Tier 1.

## The one hard line we keep
Do **not** re-introduce the fabricated quantitative figures or the unmatched citation flagged in `08/Verified-Reference-List.md` (the invented accuracy/FPR numbers, the Virupakshappa entry, O'Brien's altered numbers, the Erlanger-pole error). Those are not "ideas lacking proof" — they are incorrect facts, and a domain judge will catch them. Everything else above is accepted as the design.
