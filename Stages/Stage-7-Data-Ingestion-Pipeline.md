# Stage 7 — Data Ingestion & Preprocessing Pipeline

> **Before any analysis, you must correctly ingest and align the DFSAR, OHRC, and DEM datasets.**

---

## Target Region

**Faustini crater** — doubly-shadowed crater in the lunar South Polar Region:
- **Latitude:** ~87.2° S
- **Longitude:** ~84.3° E

---

## Step 1 — Download Strategy (The Bounding Box Approach)

When logging into the **PRADAN portal** to search for Chandrayaan-2 data — **do NOT click "Download All"**.

### Correct Approach

1. Select **DFSAR** and **OHRC** products.
2. Set a **Spatial Filter (Bounding Box)** in the search query for the exact latitude/longitude of the target crater.
3. For DFSAR, look specifically for:
   - **Level-2** (calibrated) — raw calibrated SAR data
   - **Level-3C** (Polar Mosaics) — **pre-calculated CPR and DOP maps already included!**
4. Spatial filtering reduces 60+ zip files down to **2–3 specific files** covering your exact target zone.

> Level-3C is preferred if available — CPR and DOP are pre-computed, saving significant processing time.

---

## Step 2 — Understanding PDS4 Format

When you unzip a selected file, you **won't find a standard .jpeg or .csv**. Space agencies format data in the **Planetary Data System version 4 (PDS4)** standard.

Every data product comes as a **pair of files**:

| File type | Extension | Description |
|---|---|---|
| **The Data File** | `.img`, `.dat`, or `.tif` | The heavy, multi-gigabyte matrix array |
| **The Label File** | `.xml` | Lightweight, human-readable metadata |

> **CRITICAL: Do not open the massive data file first.** The XML file is the key to your entire preprocessing pipeline.

### What the XML Contains

```xml
<Upper_Left_Latitude>-86.5</Upper_Left_Latitude>
<Lower_Right_Latitude>-87.8</Lower_Right_Latitude>
<Pixel_Resolution_Y>2.0</Pixel_Resolution_Y>
<Pixel_Resolution_X>2.0</Pixel_Resolution_X>
<Band_Name>L_CPR</Band_Name>
<Calibration_Coefficients>...</Calibration_Coefficients>
```

---

## Step 3 — Automated Python Preprocessing Pipeline

```python
import xml.etree.ElementTree as ET
import rasterio
from rasterio.warp import reproject, Resampling
import numpy as np
import os
import zipfile

TARGET_LAT_MIN = -87.5  # Bottom of crater region
TARGET_LAT_MAX = -86.8  # Top of crater region
TARGET_LON_MIN = 83.5
TARGET_LON_MAX = 85.0

def process_pradan_zip(zip_path, output_dir):
    """
    Automated pipeline:
    1. Parse XML to check coordinates
    2. Delete if not covering target
    3. Extract and calibrate if covering target
    4. Resample to unified grid
    5. Output aligned .npy / GeoTIFF
    """
    with zipfile.ZipFile(zip_path, 'r') as zf:
        # Find the XML label file
        xml_files = [f for f in zf.namelist() if f.endswith('.xml')]
        if not xml_files:
            return None

        # Parse XML — The Gatekeeper
        xml_content = zf.read(xml_files[0])
        tree = ET.fromstring(xml_content)

        ul_lat = float(tree.find('.//Upper_Left_Latitude').text)
        lr_lat = float(tree.find('.//Lower_Right_Latitude').text)

        # Coordinate Verification
        if not (lr_lat <= TARGET_LAT_MIN and ul_lat >= TARGET_LAT_MAX):
            print(f"Out of bounds: {zip_path} — deleting")
            os.remove(zip_path)
            return None

        # Data Extraction (Rasterio)
        img_files = [f for f in zf.namelist() if f.endswith(('.img', '.tif'))]
        for img_file in img_files:
            zf.extract(img_file, output_dir)

    return load_and_calibrate(output_dir, img_files[0])

def align_datasets(dfsar_path, ohrc_path, output_path):
    """
    Resampling (The Unified Grid):
    DFSAR: 2 m/pixel
    OHRC:  0.25 m/pixel
    Output: OHRC resampled to DFSAR grid (2 m/pixel reference)
    """
    with rasterio.open(dfsar_path) as dfsar:
        dfsar_crs = dfsar.crs
        dfsar_transform = dfsar.transform
        dfsar_shape = (dfsar.height, dfsar.width)

    with rasterio.open(ohrc_path) as ohrc:
        ohrc_data = ohrc.read(1)
        ohrc_crs = ohrc.crs
        ohrc_transform = ohrc.transform

    # Reproject and resample OHRC onto DFSAR grid
    ohrc_aligned = np.empty(dfsar_shape, dtype=np.float32)
    reproject(
        source=ohrc_data,
        destination=ohrc_aligned,
        src_transform=ohrc_transform,
        src_crs=ohrc_crs,
        dst_transform=dfsar_transform,
        dst_crs=dfsar_crs,
        resampling=Resampling.bilinear
    )

    np.save(output_path, ohrc_aligned)
    return ohrc_aligned
```

---

## Step 4 — Output Formats for Backend

**Lightweight formats** that FastAPI endpoints can instantly serve:

| Format | Use case |
|---|---|
| `.npy` (NumPy) | Fast Python-native arrays for processing |
| **GeoTIFF** | Standard geospatial format for QGIS/GDAL tools |
| `.json` | Scalar results (volume estimates, dwell times) |
| `.geojson` | Vector outputs (landing ellipses, traverse routes) |

---

## Dataset Resolution Summary

| Dataset | Resolution | Covers dark floor? | Primary use |
|---|---|---|---|
| DFSAR L-band | ~2 m/pixel | ✅ Yes (radar) | Ice detection, roughness |
| DFSAR S-band | ~2 m/pixel | ✅ Yes (radar) | Depth discrimination |
| OHRC | ~0.25 m/pixel | ❌ No (optical) | Boulder map, DEM (sunlit only) |
| TMC-2 | ~5 m/pixel | ❌ No | Coarse DEM |
| LOLA (public) | ~20 m/pixel | Partial | Fallback DEM |

---

## Tools Required

| Tool | Purpose |
|---|---|
| `MIDAS` | Calibration of raw DFSAR products (ISRO-provided) |
| `GDAL` | Geospatial transformation, re-projection |
| `rasterio` | Python raster I/O and reprojection |
| `xml.etree.ElementTree` | PDS4 XML parsing |
| `numpy` | Array mathematics |
| `scipy` | Signal processing |
| `QGIS` / `ArcGIS` | Visual validation and overlay |
| `ENVI` | Advanced SAR/hyperspectral processing |
