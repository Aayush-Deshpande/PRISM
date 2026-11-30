# Agent Onboarding & Project Rules (`AGENTS.md`)

Welcome to **PRISM** (`d:\Code\PRISM`), the ISRO Bharatiya Antariksh Hackathon 2026 project by Team **Midnight Ciphers**. This file gives AI coding assistants and engineers the essential ground rules before writing code.

---

## 1. Current Workspace Snapshot

- **Stage:** Pre-implementation specification phase (no `src/`, `tests/`, `pyproject.toml`, or `Dockerfile` exists yet).
- **Source Artifacts:**
  - [`references/idea.txt.txt`](references/idea.txt.txt) — Continuous `80°S–90°S` (+ `75°S–80°S` buffer) Lunar South Pole Digital Twin scope.
  - [`references/[Pub] ISRO BAH 2026 _ Idea Submission Template.pptx`](references/%5BPub%5D%20ISRO%20BAH%202026%20_%20Idea%20Submission%20Template.pptx) — PRISM architecture, dual-track workflow, and 6-pillar tech stack (Slides 3–8 extracted to `assets/slides/` and transcribed in [`docs/00-repo-audit-and-synthesis.md`](docs/00-repo-audit-and-synthesis.md)).
  - Reference maps in [`assets/figures/`](assets/figures/boundary.jpeg) (`boundary.jpeg`, `crater_metrics.jpeg`, `craters.jpeg`, `craters_2d.jpeg`, `raw_2d.jpeg`, `solar_exposure.jpeg`).
  - `Obsidian-1.14.4.exe` — Local ~341 MB desktop installer in root, excluded via [`.gitignore`](.gitignore). **Do not commit or delete without asking.**
- **Version Control:** `d:\Code\PRISM` has its own isolated `.git` repository (separate from parent `d:\Code\.git`).

---

## 2. Recommended Reading Order Before Coding

1. [`docs/01-mental-models.md`](docs/01-mental-models.md) — The 8 foundational principles behind PRISM.
2. [`docs/03-llm-implementation-playbook.md`](docs/03-llm-implementation-playbook.md) — Step-by-step build sequence (Phase 0–4) and anti-patterns.
3. [`docs/02-architecture-study.md`](docs/02-architecture-study.md) — Proposed `src/prism/` modules and open design decisions.
4. [`.ai-knowledge-base/01-architecture.md`](.ai-knowledge-base/01-architecture.md) — Technical memory bank (`01` through `04`).

---

## 3. Eight Rules You Must Never Break

1. **No Binary Ice Maps:** Always output an `Ice Confidence Surface (0–1 + Depth Class)` with uncertainty bounds and provenance. Treat `CPR / DOP` strictly as a **Candidate Screen Only**.
2. **Enforce All Four Rock-Rejection Gates:** Before fusing confidence, test candidates independently for:
   - *Scattering:* Reject double-bounce rock signatures (`m-χ`, Yamaguchi, Freeman–Durden, Cloude–Pottier).
   - *Frequency (L/S):* Reject surface roughness inconsistent with buried ice.
   - *Thermal:* Reject areas warmer than `110 K`.
   - *Geomorphology:* Reject blocky/angular rock terrain (`OHRC` / `LROC NAC`).
3. **Keep Generator and Validator Separate:** PRISM generates the **Mission Intelligence Package**; the Digital Twin **validates and does NOT generate**, returning `APPROVE`, `REVISE`, or `REJECT`.
4. **Use South Polar Stereographic Coordinates Everywhere Internally:** Never compute slopes, distances, shadow rays, or RL states in `(lat, lon)` near `-90°`.
5. **Preserve the Continuous `80°S–90°S` Substrate & Coverage Masks:** Track NASA's `~90%` interpolation caveat on `5 m` LOLA DEMs, and build the **Dataset Inventory + Coverage Map before terrain modeling**.
6. **Keep RL Physics Headless:** Run `NumPy`/`SciPy` (optional `PyBullet`) `Gymnasium` + `PPO` loops independently of `Blender` / `USD` / `Unreal` rendering.
7. **Tag Epistemic Status Honestly:** Label outputs as *Built on supplied data*, *Demonstrated on assumed inputs*, or *Production vision (Simulated)*.
8. **Avoid Two Known Source Typos:**
   - Target the **`Top ~5 m`** radar sounding depth (Slide 4), not Slide 5's illustrative `80–90 m` label.
   - Treat **`OHRC`** as high-resolution panchromatic optical/stereo imagery, not hyperspectral (Slide 7 prints *OHRC Hyperspectral*).

---

## 4. Keeping Docs in Sync

Whenever you implement modules, schemas, or formulas, update [`.ai-knowledge-base/`](.ai-knowledge-base/01-architecture.md) with the exact file paths, class names, and test commands—and never claim tests passed unless you actually ran them.
