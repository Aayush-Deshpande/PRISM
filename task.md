Here is the exact split of what **Antigravity IDE** can download automatically right now (~4.5 to 6 GB total) versus the two portals that need a quick manual click from you:

| Dataset                                                                                     | Role in 1:1 Faustini World                                                                       | Download Mode                                                                    | Approximate Size |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------- | ---------------- |
| **NASA PGDA Product 78 (`LM7` Faustini Rim A)** (`surf`, `slp`, `toterr`, `slperr`, `ROIs`) | Orbit-adjusted 5 m/px GeoTIFF terrain, slope, and elevation uncertainty in `MOON_ME` meters      | **Auto** (Antigravity scrapes exact links from `pgda.gsfc.nasa.gov/products/78`) | ~300 to 600 MB   |
| **NASA PDS LOLA `ldem_85s_10m` + `.lbl`**                                                   | Full 1:1 42.48 km Faustini Crater topography at 10 m/px (85°S to 90°S, 30336×30336)              | **Auto** (Direct HTTP stream from PDS Geosciences)                               | ~1.84 GB         |
| **NASA PDS LOLA `ldem_80s_20m` + `.lbl`**                                                   | Outer 60+ km mountain/rim horizon shell for true low-angle polar shadows (80°S to 90°S, 20 m/px) | **Auto** (Direct HTTP stream from PDS Geosciences)                               | ~1.85 GB         |
| **NASA PDS Diviner Polar Products (`prp/`)**                                                | South Polar thermal / bolometric brightness temperatures (`TBol`, max/min temp)                  | **Auto** (Directory index fetch from PDS Geosciences)                            | ~100 to 500 MB   |
| **ISRO Chandrayaan-2 DFSAR (Level 3C Polar Mosaic / L2 Full-Pol)**                          | Subsurface radar backscatter & polarimetric rock-vs-ice uncertainty layer                        | **Manual login** (ISSDC PRADAN requires free account + captcha)                  | ~500 MB to 2 GB  |
| **KPLO ShadowCam Faustini PSR Imagery**                                                     | Optional 1.7 m/px optical texture inside dark PSR floor                                          | **Manual / Optional** (`pds.shadowcam.asu.edu`)                                  | ~200 MB to 1 GB  |

---

### Copy-Paste Prompt for Antigravity IDE

Paste the entire block below into Antigravity IDE inside an empty workspace folder (e.g., `prism-faustini`). It covers environment setup, libraries, resumable download scripts, real-data verification, and the drop-in ingestor for your manual ISRO DFSAR download.

````markdown
# Task: Set Up PRISM-Faustini Workspace & Execute Real Lunar South Pole Data Acquisition (Phase 1A)

You are setting up the local data acquisition and verification pipeline for **PRISM-Faustini**, a 1:1 true-scale Lunar South Pole digital twin and uncertainty-aware rover mission planning project centered on **Faustini Crater** (approx. 87.2°S, 77°E to 84.5°E, 42.48 km diameter) and **Faustini Rim A (LM7)**.

## Strict Engineering Rules

1. **Zero fake data:** NEVER substitute synthetic heightmaps or mock files if a download fails. Log the exact HTTP status/URL and stop cleanly for inspection.
2. **True 1:1 scale:** Preserve exact native `MOON_ME` South Polar Stereographic coordinates in meters. Do not apply vertical exaggeration or arbitrary rescaling during ingestion.
3. **Resumable downloads:** Several NASA PDS files are ~1.85 GB each. Implement HTTP streaming with `Range` resume support, `tqdm` progress bars, timeout retries, and file-size verification against `Content-Length`.
4. **Dynamic link discovery where needed:** For HTML directory indexes (PGDA Product 78 and Diviner PRP), fetch and parse the live HTML page with `beautifulsoup4` to extract exact file URLs rather than hardcoding guessed subdirectories.
5. **Hardware context:** Local machine is Windows 11 / Ubuntu Linux with 24 GB RAM and RTX 4050 (6 GB VRAM). Use windowed raster reading (`rasterio.windows`) when inspecting huge 30,400 x 30,400 LOLA `.img` files so RAM usage stays low.

---

## Step 1: Create Project Structure

Create the following directory tree:

```text
prism-faustini/
├── data/
│   ├── raw/
│   │   ├── lola_pgda_lm7/       # NASA PGDA Product 78 (5 m/px Faustini Rim A)
│   │   ├── lola_pds/            # NASA PDS LOLA 10 m/px & 20 m/px polar DEMs
│   │   ├── diviner_pds/         # NASA PDS Diviner South Pole thermal products
│   │   ├── dfsar_isro/          # Manual drop-in folder for Chandrayaan-2 DFSAR
│   │   └── shadowcam/           # Optional manual drop-in for ShadowCam Faustini tiles
│   ├── processed/               # Clipped 1:1 Faustini rasters (created in verification)
│   └── manifest.json            # Auto-generated log of URLs, byte sizes, SHA256, timestamps
├── scripts/
│   ├── 01_download_nasa_data.py
│   ├── 02_verify_and_inspect_faustini.py
│   └── 03_ingest_dfsar.py
├── requirements.txt
└── README.md
```
````

---

## Step 2: Create Virtual Environment & Install Required Libraries

Create a Python 3.10+ virtual environment (`.venv`) and write `requirements.txt` with the following packages, then install them:

**Core Data Acquisition & Geospatial (Required Now):**

- `requests>=2.31.0`
- `beautifulsoup4>=4.12.0`
- `tqdm>=4.66.0`
- `numpy>=1.26.0`
- `scipy>=1.12.0`
- `rasterio>=1.3.10`
- `pyproj>=3.6.1`
- `shapely>=2.0.4`
- `matplotlib>=3.8.0`
- `pillow>=10.3.0`
- `polsartools` (for Chandrayaan-2 DFSAR ingestion via `polsartools.sensors.chyaan2`)

**3D Baking, Mesh Export & Downstream Simulation (Document in `requirements-sim.txt` for Phase 1B/2, install core now):**

- `trimesh`
- `pygltflib`
- `open3d`
- `gymnasium`
- `stable-baselines3`
- `onnxruntime`

Also check if `gdalinfo` / `gdal_translate` CLI tools are available in PATH. If not, ensure `rasterio` (which bundles GDAL wheels on pip) works cleanly for both `.tif` and PDS `.lbl`/`.img` files. Test `import rasterio, pyproj, polsartools` before running downloads.

---

## Step 3: Write & Run `scripts/01_download_nasa_data.py`

Build a clean CLI script with flags (`--all`, `--pgda`, `--lola`, `--diviner`, `--dry-run`) that downloads the following verified public datasets:

### A. NASA PGDA Product 78: Faustini Rim A (`LM7`, 5 m/px GeoTIFFs)

- **Source index page:** `https://pgda.gsfc.nasa.gov/products/78`
- **Action:** Fetch the HTML page, resolve all relative/absolute `href` links matching `LM7_final_adj_5mpp_` or `LM7_ROIs` (specifically target:
- `LM7_final_adj_5mpp_surf.tif` (elevation Z in meters)
- `LM7_final_adj_5mpp_slp.tif` (slope in degrees)
- `LM7_final_adj_5mpp_toterr.tif` (total Z RMS error in meters)
- `LM7_final_adj_5mpp_slperr.tif` (slope RMS error in degrees)
- `LM7_ROIs.tgz` (ROI shapefiles)
- Skip the 100 Monte Carlo `Clones` files for now unless `--include-clones` is passed.)

- **Save to:** `data/raw/lola_pgda_lm7/`

### B. NASA PDS LOLA South Polar Gridded DEMs (Full 42.48 km Crater + 60+ km Horizon Shell)

- **Base URL:** `https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/lrolol_1xxx/data/lola_gdr/polar/img/`
- **Exact files to download (both `.lbl` PDS label AND `.img` binary grid are mandatory for GDAL/Rasterio):**

1. `ldem_85s_10m.lbl` and `ldem_85s_10m.img` (10 m/px, 85°S to pole, ~1.84 GB)
2. `ldem_80s_20m.lbl` and `ldem_80s_20m.img` (20 m/px, 80°S to pole, ~1.85 GB)

- **Notes:** Verify via `HEAD` request before downloading. Support resuming partial files cleanly.
- **Save to:** `data/raw/lola_pds/`

### C. NASA PDS LRO Diviner South Polar Thermal Products

- **Primary directory URL:** `https://pds-geosciences.wustl.edu/lro/lro-l-dlre-4-rdr-v1/lrodlr_1001/data/prp/`
- **Fallback/additional URL:** `https://pds-geosciences.wustl.edu/lro/lro-l-dlre-4-rdr-v1/lrodlr_1001/data/gdr_l3/`
- **Action:** Crawl the `prp/` index page (and any South Pole subdirectories like `south/` or `sp/`), list available files matching South Polar maximum/minimum/bolometric temperature (`tmax`, `tmin`, `tbol`, `tavg` with `.img`/`.lbl` or `.tif`/`.jp2`), print their sizes, and download the South Polar thermal rasters (skip anything over 1 GB unless confirmed).
- **Save to:** `data/raw/diviner_pds/`

### D. Manifest Logging

After every successful file download, update `data/manifest.json` with:

- `dataset`, `filename`, `source_url`, `local_path`, `size_bytes`, `sha256`, `downloaded_utc`.

Run `python scripts/01_download_nasa_data.py --dry-run` first to print all resolved URLs and total expected GB, then execute `python scripts/01_download_nasa_data.py --all`.

---

## Step 4: Write & Run `scripts/02_verify_and_inspect_faustini.py`

Once downloads complete, write and run a verification script that:

1. Opens `LM7_final_adj_5mpp_surf.tif`, `ldem_85s_10m.lbl`, `ldem_80s_20m.lbl`, and the downloaded Diviner files using `rasterio` (use windowed reads for the giant `.img` files; never load all 30,400 x 30,400 pixels into RAM at once).
2. Prints CRS, pixel resolution (in meters), exact bounding boxes, nodata values, and raw min/max elevation in meters (note: for LOLA PDS `int16` `.img`, confirm whether GDAL auto-applies the `0.5 m/DN` scaling factor from the `.lbl` file and verify values against Faustini's known floor depth of ~-2,600 m to -2,750 m).
3. Computes the exact South Polar Stereographic X/Y bounding box in meters covering:

- **Full Faustini Horizon Box:** 70 km x 70 km centered on Faustini Crater (`lat=-87.2°, lon=80.0°E`) clipped cleanly from `ldem_80s_20m.lbl` and `ldem_85s_10m.lbl`.
- Saves verified 1:1 clipped GeoTIFFs into `data/processed/`:
- `faustini_70km_20m.tif` (float32 meters, true elevation)
- `faustini_55km_10m.tif` (float32 meters, true elevation)

4. Generates two diagnostic preview PNGs in `data/processed/diagnostics/`:

- `faustini_10m_hillshade.png` (low-angle synthetic hillshade showing the full 42.48 km crater, Malinkin crater, and Rim A overlap box)
- `lm7_5m_elevation_slope.png` (side-by-side elevation, slope, and `toterr` uncertainty map of Faustini Rim A)

---

## Step 5: Prepare Manual Drop-In Ingestor for ISRO Chandrayaan-2 DFSAR (`scripts/03_ingest_dfsar.py`)

Because ISRO ISSDC PRADAN requires manual browser authentication, do NOT attempt to automate login. Instead:

1. Write `data/raw/dfasar_isro/README_MANUAL_DOWNLOAD.md` with clear instructions pointing to:

- `https://pradan.issdc.gov.in/ch2/protected/browse.xhtml?id=sar` (download)
- `https://chmapbrowse.issdc.gov.in/MapBrowse/` (visual inspection)
- Target bounding box: Lat `-88.2°` to `-86.8°`, Lon `65°E` to `95°E` (Faustini Crater), requesting DFSAR Level 3C Polar Mosaics (Odd, Even, Volume, Helix, SERD, T-Ratio) and/or L-band full-polarimetric Level 2 strips covering Faustini.
- Also note `https://pds.shadowcam.asu.edu/` for optional ShadowCam Faustini PSR tiles inside `data/raw/shadowcam/`.

2. Write `scripts/03_ingest_dfsar.py` so that whenever ZIPs or GeoTIFFs are placed inside `data/raw/dfasar_isro/`, running the script automatically:

- Detects whether files are Level 3C GeoTIFF mosaics or raw Level 2 PDS4 ZIP archives (using `polsartools.sensors.chyaan2` for raw L2 strips if present).
- Reprojects and aligns them onto the exact `faustini_55km_10m.tif` and `LM7_final_adj_5mpp_surf.tif` `MOON_ME` South Polar Stereographic grid via `rasterio.warp.reproject`.

---

## Final Deliverable From This Run

Report back with:

1. Confirmation of installed packages and environment status.
2. Summary table of all downloaded files with exact disk sizes from `data/manifest.json`.
3. Printed elevation sanity checks (confirming Faustini floor depth is around -2,600 m to -2,750 m in meters, proving scale factor parsing is accurate).
4. Paths to the generated diagnostic hillshade PNGs.

```

---

### Your 2-Minute Manual Action (While Antigravity Downloads NASA Data)
While Antigravity IDE pulls the ~4.5 GB NASA stack automatically, open **`[https://pradan.issdc.gov.in/ch2/protected/browse.xhtml?id=sar](https://pradan.issdc.gov.in/ch2/protected/browse.xhtml?id=sar)`** in your browser, filter by **DFSAR**, draw a box over **86.8°S to 88.2°S, 65°E to 95°E** (Faustini Crater), and download the **Level 3C Polar Mosaics** (or a single L-band full-pol Level 2 strip covering Faustini) straight into `data/raw/dfasar_isro/`.

Once Antigravity finishes downloading and outputs those two diagnostic hillshade PNGs (`faustini_10m_hillshade.png` and `lm7_5m_elevation_slope.png`), tell me the elevation min/max numbers it prints and we will move straight into **Stage 2: Baking the 1:1 Faustini Blender `.glb` shells + 360° Horizon Shadow Map**.

```
