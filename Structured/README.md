# PRISM — Structured Knowledge Base

This repository is a professionally organized, reorganized view of the PRISM project knowledge base: **Detection and Characterization of Subsurface Ice in Lunar South Polar Regions Using Chandrayaan-2 Radar and Imagery Data for Landing Site and Rover Traverse Planning** (ISRO Bharatiya Antariksh Hackathon 2026, Problem Statement 8).

> **Preservation guarantee.** Every document in this `Structured/` repository is a **verbatim copy** of an original file in the project root. No original content has been summarized, shortened, paraphrased, or deleted. The original files in the project root remain untouched. The only *new* material in this repository is the navigational layer: this README and the per-folder `README.md` index files, which classify and cross-reference existing content but add no project information.

---

## How to Navigate This Repository

Read the folders in numerical order for a top-to-bottom understanding of the project:

| Folder | Purpose | What lives here |
|--------|---------|-----------------|
| `00-Overview/` | What the project is and the background science | Official problem statement; ISRO DFSAR background article |
| `01-Requirements/` | What the software must do | Software Requirements Specification (SRS) & Product Requirements Document (PRD) |
| `02-Problem-Decomposition/` | Why the problem is hard | Sub-problem breakdowns, naive-approach failure modes, research scope/plan |
| `03-Literature-Review/` | What prior research exists | Per-sub-problem literature surveys with quantitative results |
| `04-Methodology-and-Synthesis/` | How the solution works | Hybrid methodologies, architectural frameworks, expanded knowledge bases |
| `05-Solution-Proposals-and-Design/` | Design explorations & proposals | Comprehensive solution KBs (approaches, Project LITER, PDR architectures) |
| `06-Reviews-and-Evaluation/` | Critique and verification | Critical proposal reviews, scoring, citation fact-check |
| `07-Consolidated-Knowledge-Base/` | Single chronological record | Master consolidated KB spanning all sources |
| `08-References-and-Supporting-Documents/` | Source papers & citations | Copies of research-paper PDFs and consolidated reference lists |

---

## Provenance Map (Original File → Structured Location)

| Original file (project root) | Structured location | Document type |
|------------------------------|---------------------|---------------|
| `ps.md` | `00-Overview/Problem-Statement.md` | Problem Statement |
| `one.md` | `00-Overview/Reference-DFSAR-Initial-Imaging-ISRO.md` | Background / Reference |
| `Lunar Ice Detection Research Metaplan (1).md` | `01-Requirements/SRS-and-PRD.md` | SRS / PRD |
| `glm2.md` | `02-Problem-Decomposition/Decomposition-and-Failure-Modes.md` | Problem Decomposition |
| `perplexity.md` | `02-Problem-Decomposition/Decomposition-Subproblems-Perplexity.md` | Problem Decomposition |
| `deep-research-report.md` | `02-Problem-Decomposition/Research-Plan-and-Scope.md` | Research Plan / Scope |
| `glm3.md` | `03-Literature-Review/Literature-Review-Per-Subproblem.md` | Literature Review |
| `hackathon_submission.md` | `04-Methodology-and-Synthesis/Hybrid-Methodology-Pipeline.md` | Methodology / Synthesis |
| `Lunar Ice Detection Research Metaplan.md` | `04-Methodology-and-Synthesis/Architectural-Framework.md` | Architecture / Methodology |
| `deep-research-report (1).md` | `04-Methodology-and-Synthesis/Expanded-Knowledge-Base.md` | Methodology / Synthesis |
| `perplexoty2.md` | `04-Methodology-and-Synthesis/Source-Grounded-Synthesis.md` | Methodology / Synthesis |
| `glm.md` | `05-Solution-Proposals-and-Design/Comprehensive-Solution-KB.md` | Design / Proposal (multi-topic) |
| `groq.md` | `05-Solution-Proposals-and-Design/Research-and-Proposal-KB.md` | Research / Proposal (multi-topic) |
| `claude.md` | `06-Reviews-and-Evaluation/Critical-Review-and-Fact-Check.md` | Review / Evaluation |
| `master-kb.md` | `07-Consolidated-Knowledge-Base/Master-Chronological-Knowledge-Base.md` | Consolidated KB |
| `*.pdf` (10 files) | `08-References-and-Supporting-Documents/Papers/` | Supporting research papers |

---

## Documentation-Type Cross-Reference

Several source documents are multi-topic. This table tells you where each *type* of documentation is found, including types that are embedded inside larger files. See each folder's `README.md` for section-level pointers.

| Documentation type | Primary location(s) | Also embedded in |
|--------------------|---------------------|------------------|
| Problem Statement | `00-Overview/Problem-Statement.md` | Intro sections of `05-.../Comprehensive-Solution-KB.md` |
| Background Science | `00-Overview/Reference-DFSAR-Initial-Imaging-ISRO.md` | — |
| Requirements (SRS/PRD) | `01-Requirements/SRS-and-PRD.md` | — |
| Problem Decomposition | `02-Problem-Decomposition/` (3 docs) | `04-.../Hybrid-Methodology-Pipeline.md` (Step 1), `04-.../Architectural-Framework.md` (Step 1) |
| Literature Review | `03-Literature-Review/` | `04-.../Hybrid-Methodology-Pipeline.md` (Step 2), `04-.../Architectural-Framework.md` (Step 2), `05-.../Research-and-Proposal-KB.md` (paper compendium) |
| Methodology / Algorithms | `04-Methodology-and-Synthesis/` (4 docs) | `05-.../Comprehensive-Solution-KB.md` (Advanced Methodology), `07-.../Master-Chronological-Knowledge-Base.md` |
| Architecture / System Design | `04-.../Architectural-Framework.md`, `05-.../Comprehensive-Solution-KB.md` (Final PDR: SVRTA), `05-.../Research-and-Proposal-KB.md` (PDR: L-SIDCS) | `01-Requirements/SRS-and-PRD.md` |
| Solution Approaches / Proposals | `05-Solution-Proposals-and-Design/` | `07-.../Master-Chronological-Knowledge-Base.md` |
| Reviews / Evaluation | `06-Reviews-and-Evaluation/Critical-Review-and-Fact-Check.md` | `05-.../Comprehensive-Solution-KB.md` (Critical Review, 71/100), `05-.../Research-and-Proposal-KB.md` (Reviews v1 51/100 & v2 57/100) |
| Consolidated / Chronological | `07-Consolidated-Knowledge-Base/` | — |
| References / Supporting Docs | `08-References-and-Supporting-Documents/` | Reference lists at end of `03-`, `04-`, `05-` documents |

---

## Notes on Overlap, Duplication, and Variants

In keeping with the preservation rules, overlapping and duplicated content is **retained, not removed**. Key relationships:

- **Project LITER** (the "veteran" proposal) appears in both `05-.../Comprehensive-Solution-KB.md` and `05-.../Research-and-Proposal-KB.md`, and is consolidated in `07-.../Master-Chronological-Knowledge-Base.md`. Each retains file-specific detail.
- **The "Five Fixes" revision** and the **Final PDR architecture** appear in multiple `05-` documents and in `07-`.
- **Proposal reviews** exist as three distinct passes with different scores (39/100, 51/100, 71/100) plus a revised-version review (57/100). All are preserved; see `06-`'s README for the full map.
- **Problem decomposition** is performed independently in `glm2.md`, `perplexity.md`, and within the two `04-` synthesis frameworks. These are different decompositions and are all kept.
- **Two "(1)" variant files are distinct documents, not copies:** `deep-research-report (1).md` is an expanded knowledge base (filed in `04-`), while `Lunar Ice Detection Research Metaplan (1).md` is the SRS/PRD (filed in `01-`).
- **`07-Consolidated-Knowledge-Base/`** is itself a prior consolidation of `glm.md`, `groq.md`, and `claude.md`; it overlaps with `05-` and `06-` by design and is retained as a single-file reading path.
