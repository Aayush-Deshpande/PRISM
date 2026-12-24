# PRISM-Faustini — Uncertainty-Aware Lunar Rover Mission Planning

**Option B:** 1:1 true-scale Lunar South Pole digital twin and uncertainty-aware autonomous rover mission planning (**Risk-Aware A\* + PyTorch PPO RL**), centered on **Faustini Crater** (~87.2°S, 41–42.48 km diameter, 664 km² PSR) and **Faustini Rim A (`LM7`)**.

> **Authoritative Spec:** [PRISM-Faustini Master Project Specification (Google Doc)](https://docs.google.com/document/d/163N11YCHJgPAzo51vrd8HvMaYto94bWGwaaaBMln6Mk/edit) — supersedes the earlier ISRO BAH 2026 hackathon slide deck and June 2026 drafts.

---

## Repository Structure

```text
PRISM/
├── README.md                  # Project overview & directory map
├── .gitignore                 # Excludes .venv, raw/processed lunar rasters, and caches
├── task.md                    # Active Phase 1A real-data acquisition task
├── prism-faustini/            # Phase 1A data pipeline (scripts, .venv, data, manifest)
├── Stages/                    # Stage-by-stage build guide (Stage 0–8)
├── Implementation-Plan/       # Derivations, design decisions, build plans, PRISM-RL v2
├── Structured/                # Consolidated knowledge base (00–10)
├── docs/
│   └── ml-notes/              # Supporting ML reference notes (Ridge, Lasso, Elastic Net)
└── assets/
    ├── slides/                # Slide exports (slide_03–slide_08 revisions, zip bundle)
    ├── concepts/              # Concept art and generated visual assets
    └── presentations/         # Deck templates and exported presentation PDF
```

> **Note:** `Stages/`, `Implementation-Plan/`, and `Structured/` are kept at the repository root to preserve Git history and internal cross-references in `Structured/10-Project-Intelligence/`.

---

## Quick Start — Phase 1A (`prism-faustini/`)

See [prism-faustini/README.md](prism-faustini/README.md) for environment details and manual ISRO DFSAR drop-in instructions.

```powershell
cd prism-faustini
.\.venv\Scripts\python.exe scripts/01_download_nasa_data.py --all --dry-run
.\.venv\Scripts\python.exe scripts/01_download_nasa_data.py --all
.\.venv\Scripts\python.exe scripts/02_verify_and_inspect_faustini.py
.\.venv\Scripts\python.exe scripts/03_ingest_dfsar.py
```

---

## Key Documentation

- [Stages/00-Master-Index.md](Stages/00-Master-Index.md) — Stage 0–8 master index and artifact contract
- [Implementation-Plan/04-Design-Decisions.md](Implementation-Plan/04-Design-Decisions.md) — Core architecture & fallback decisions
- [Structured/README.md](Structured/README.md) — Structured knowledge base guide
- [task.md](task.md) — Phase 1A Lunar South Pole acquisition plan
