# 10 — Project Intelligence (Persistent Knowledge Layer)

This folder is **not** part of the original PRISM project documentation. It is a synthesized, canonical reference layer produced *after* processing the entire repository (folders `00`–`09`, the top-level `Implementation-Plan/`, and the `Stages/` build guide). It captures a coherent, internally consistent mental model of PRISM so that any future engineer — or future AI session — can understand the project by reading this folder *before* diving into the source documents.

## Purpose

- **Persistent memory.** Store the validated understanding of PRISM so reasoning does not restart from zero each session.
- **Canonical reference.** Serve as the authoritative starting point for proposal generation, architecture validation, implementation planning, and technical discussion — unless superseded by newer content in the source repository.
- **Onboarding accelerator.** Let a new contributor grasp what PRISM is, why each subsystem exists, how data flows, and what is real vs. assumed vs. future-vision, quickly and correctly.

## Why it exists

The PRISM repository is a **record of convergence**, not a flat design. It contains three retired competing method families, several superseded proposal lines (SHADOW-HOPPER → SHADOW-SAFE → Project LITER, with SVRTA and L-SIDCS PDR variants), multiple problem decompositions, a citation-integrity cleanup that deleted fabricated numbers, and a newest build-oriented `Stages/` layer. Understanding it requires knowing which documents supersede which, what merged into what, and what must never be reintroduced. This folder distills that into a stable synthesis so the reasoning does not have to be re-derived every time.

## How it differs from the original documentation

| Original documentation (`00`–`09`, `Stages/`, `Implementation-Plan/`) | This layer (`10-Project-Intelligence/`) |
|---|---|
| Authored by the project team; the single source of truth | Synthesized by reading all of it; a derived, secondary view |
| Preserves historical evolution, duplication, and retired lines verbatim | Reconciles that history into one current mental model |
| Spread across many files and abstraction levels | Consolidated, cross-referenced, navigable in one place |
| Authoritative on facts and intent | Authoritative on *understanding*; always defers to source on conflict |

**Precedence rule:** if this layer ever conflicts with the source repository, the **source wins**. Update this layer to match; never edit source files to match this layer.

## Files in this folder

| File | Contents |
|---|---|
| `README.md` | This file — purpose, scope, update policy |
| `00_Project_Mental_Model.md` | What PRISM is, why it exists, the governing philosophy, difficulty hierarchy, scope-honesty split |
| `01_Project_Architecture.md` | The 5-stage pipeline + feedback loop + RL overlay, the data contract, and the ingestion front-end |
| `02_Knowledge_Graph.md` | How documents, concepts, and decisions connect; the convergence map; provenance chains |
| `03_Component_Index.md` | Per-subsystem reference: purpose, method, inputs/outputs, fallbacks, key citations, source files |
| `04_Open_Questions.md` | Ambiguities, contradictions, dangling references, unverified items, and risks (held, not resolved) |
| `05_Glossary.md` | Domain, method, and project-specific terms and artifact names |
| `06_Assumptions_and_Constraints.md` | Accepted design assumptions, hard constraints, citation discipline, and the "never reintroduce" list |

## Update Policy (living documents)

These are **living documents**. When the repository evolves — new files added, documents modified, architecture changed, implementation advanced, requirements updated — **do not recreate these files**. Instead:

1. **Preserve** validated knowledge that still holds.
2. **Integrate** new information into the relevant sections.
3. **Update only the affected sections** — do not rewrite whole files needlessly.
4. **Maintain consistency** across all eight files (a change in architecture likely touches `01`, `02`, `03`, and possibly `06`).
5. **Remove obsolete information** when it is genuinely superseded (and note the supersession if it aids future readers).
6. **Re-synchronize** so every document reflects the current repository state.

### Which documents to update on common changes

| When this changes in the repo… | Update these intelligence files |
|---|---|
| Problem statement / mission scope | `00`, `04`, `06` |
| Requirements (SRS/PRD) | `00`, `03`, `06` |
| Methodology / a subsystem method | `01`, `02`, `03` |
| Pipeline data contract / artifact names | `01`, `02`, `03`, `05` |
| Citations / verified reference list | `02`, `03`, `06`, `04` |
| Implementation / build plan / fallbacks | `03`, `06` |
| New ambiguity, contradiction, or resolved question | `04` (and the source-of-truth file it concerns) |
| New terminology or renamed component | `05` (and every file that used the old term) |

## Provenance note

This layer was built from a full read of: `00-Overview`, `01-Requirements` (Converged-SRS-PRD + the superseded metaplan SRS), `02-Problem-Decomposition` (all three decompositions), `03-Literature-Review` (redirect), `04-Methodology-and-Synthesis` (Converged + the retired Hackathon/Metaplan/Expanded/Source-Grounded frameworks), `05-Solution-Proposals-and-Design` (Converged + historical proposal KBs via the consolidated record), `06-Reviews-and-Evaluation`, `07-Consolidated-Knowledge-Base`, `08-References-and-Supporting-Documents` (Verified-Reference-List), `09-Implementation-Plan` / top-level `Implementation-Plan/` (mental model, derivations, build specs, fallbacks, design decisions, PRISM-RL-v2), and the `Stages/` build guide (Stage 0–8). Last synchronized against the repository at creation of this folder.
