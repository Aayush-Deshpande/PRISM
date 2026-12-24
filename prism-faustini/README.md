# prism-faustini

Data ingestion, inspection, and verification workspace for the Faustini crater lunar south pole dataset.

## Directory Layout

```text
prism-faustini/
├── data/
│   ├── raw/
│   │   ├── lola_pgda_lm7/   # LOLA PGDA LM7 DEM/slope/illumination products
│   │   ├── lola_pds/        # LOLA PDS archives
│   │   ├── diviner_pds/     # Diviner PDS thermal products
│   │   ├── dfsar_isro/      # Chandrayaan-2 DFSAR polarimetric SAR data (ISRO)
│   │   └── shadowcam/       # ShadowCam optical PSR imagery
│   └── processed/
│       └── diagnostics/     # Diagnostic plots, stats, and verification outputs
├── scripts/
│   ├── 01_download_nasa_data.py
│   ├── 02_verify_and_inspect_faustini.py
│   └── 03_ingest_dfsar.py
├── requirements.txt         # Phase 1A ingestion & inspection dependencies
├── requirements-sim.txt     # Phase 1B/2 downstream packages (not installed yet)
└── .venv/                   # Python 3.12 virtual environment
```

## Environment Setup

Created with Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
# On Windows without MSVC Build Tools, install a prebuilt GDAL wheel first for polsartools:
.\.venv\Scripts\python.exe -m pip install https://github.com/cgohlke/geospatial-wheels/releases/download/v2026.11.14/gdal-3.13.3-cp312-cp312-win_amd64.whl
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

To activate in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Scripts

- `scripts/01_download_nasa_data.py` — Downloads raw NASA datasets (LOLA PGDA LM7, LOLA PDS, Diviner PDS, and ShadowCam products) into `data/raw/`.
- `scripts/02_verify_and_inspect_faustini.py` — Verifies downloaded files, inspects CRS/transforms/coverage over Faustini crater, and generates outputs under `data/processed/diagnostics/`.
- `scripts/03_ingest_dfsar.py` — Ingests Chandrayaan-2 DFSAR data from `data/raw/dfsar_isro/` (using `polsartools` where applicable).
