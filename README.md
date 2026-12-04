# 🌲 FCD × CHM Forest Canopy Fusion Pipeline

**Automated Optical Forest Canopy Density (Rikimaru FCD) & Canopy Height Model (ETH CHM 10m) Fusion for False-Positive Crop/Grass Filtering**  
*(ระบบประมวลผลและผสานความหนาแน่นเรือนยอดป่าไม้ FCD ร่วมกับแบบจำลองความสูงเรือนยอด CHM 10 เมตร เพื่อคัดกรองหญ้าสูงและพืชไร่)*

Optical-only vegetation indices (such as NDVI or FCD) frequently misclassify dense tall grasses, sugarcane, corn, and upland agricultural crops as forest canopy during the wet-to-cool transition season. This open-source pipeline fuses **Sentinel-2 L2A Rikimaru FCD (10m)** with a **Canopy Height Model (ETH Global CHM 10m)** on an exact pixel-aligned grid to filter out vegetation shorter than **5 meters** (FAO / DNP forest definition), improving field validation accuracy.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A["AOI GeoJSON<br/>Chiang Mai"] --> B{"Execution Mode"}
    B -->|--mode stac| C["Planetary Computer STAC<br/>Sentinel-2 L2A · SCL Cloud Mask<br/>Remove BOA_ADD_OFFSET -1000"]
    B -->|--mode demo| D["Synthetic Chiang Mai<br/>S2 + CHM Demo Generator"]
    C --> E["Rikimaru FCD 10m<br/>AVI · BI · SI → VD · SSI → FCD<br/>OOM-Safe Windowed Processing"]
    D --> E
    F["External ETH CHM 10m<br/>GeoTIFF"] --> G["Exact Pixel-Grid Alignment<br/>rasterio.warp Bilinear Snap"]
    E --> H["FCD × CHM Fusion Engine<br/>Filter False Positives: FCD ≥ 20% & CHM < 5m"]
    G --> H
    D --> H
    H --> I["Outputs<br/>Fused GeoTIFF · CSV (ha / Rai / km²)<br/>4-Panel Map · Benchmark JSON"]
```

---

## 🗺️ Sample Outputs (Demo Mode — 900 ha / 5,625 Rai)

### 1. 4-Panel Spatial Comparison (Raw FCD vs. CHM vs. Filtered Crops vs. Final Forest)
![FCD x CHM Fusion Map](docs/images/fcd_chm_fusion_map.png)

### 2. Classification Area Breakdown (Hectares & Thai Rai)
![Area Breakdown Chart](docs/images/area_breakdown_chart.png)

| Class ID | Classification | Area (ha) | Area (Thai Rai) | Share (%) |
| :---: | :--- | :---: | :---: | :---: |
| `0` | Non-Forest / Bare / Water | 80.2 | 501.3 | 8.9% |
| `1` | **False-Positive Filtered (Tall Grass / Crops: FCD ≥ 20%, CHM < 5m)** | **221.0** | **1,381.3** | **24.6%** |
| `2` | Open Forest (FCD 20–50%, CHM ≥ 5m) | 121.7 | 760.6 | 13.5% |
| `3` | Moderately Dense Forest (FCD 50–75%, CHM ≥ 5m) | 323.1 | 2,019.4 | 35.9% |
| `4` | Dense Forest (FCD > 75%, CHM ≥ 5m) | 154.0 | 962.5 | 17.1% |

---

## ✨ Engineering Highlights

* **OOM-Safe Large-Raster Processing**: Uses GDAL decimated reads (`out_shape`) for global `p1–p99` percentile calibration and `rasterio.block_windows()` for tiled FCD export—preventing RAM spikes on provincial-scale 10m rasters.
* **Sentinel-2 Baseline ≥ 04.00 Radiometric Accuracy**: Automatically subtracts `BOA_ADD_OFFSET = 1000` and masks clouds/shadows/cirrus via Scene Classification Layer (`SCL`) before computing median composites.
* **100% Pixel-Grid Alignment (`src/align_chm.py`)**: Automatically reprojects and snaps any external CHM GeoTIFF (ETH Global CHM 10m, Meta/WRI 1m, or LiDAR CHM) to match the exact CRS, affine transform, and pixel grid of the FCD raster.
* **Dual-Unit Area Reporting**: Exports area summaries in **Hectares (ha)**, **Thai Rai (ไร่; 1 ha = 6.25 rai)**, and **Square Kilometers ($\text{km}^2$)**.
* **CI/CD & Automated Testing**: Verified with unit tests (`tests/`) and GitHub Actions (`.github/workflows/ci.yml`).

---

## 📁 Project Structure

```text
fcd-chm-forest-fusion/
├── .github/workflows/
│   └── ci.yml                          # GitHub Actions CI (Unit Tests)
├── config/
│   ├── aoi_chiangmai_sample.geojson    # Doi Suthep–Pui / Mae Rim study zone
│   └── pipeline_config.yaml            # Fusion & Sentinel-2 thresholds
├── docs/images/
│   ├── fcd_chm_fusion_map.png          # 4-panel sample fusion map
│   └── area_breakdown_chart.png        # Area summary bar chart
├── src/
│   ├── ingest_s2.py                    # Free Planetary Computer STAC + Demo generator
│   ├── compute_fcd.py                  # Rikimaru FCD (AVI, BI, SI -> VD, SSI -> FCD)
│   ├── align_chm.py                    # Pixel-grid snapping for ETH CHM GeoTIFF
│   ├── fuse_fcd_chm.py                 # FCD × CHM fusion matrix & Rai/ha summary
│   ├── visualize.py                    # 4-panel map & bar chart generator
│   ├── benchmark.py                    # Runtime & Peak RAM profiler
│   └── main.py                         # Unified CLI
├── tests/
│   ├── test_fcd.py                     # Unit tests for Rikimaru FCD bounds & NoData
│   └── test_fusion.py                  # Unit tests for false-positive filter & Rai math
├── outputs/                            # Generated GeoTIFFs, CSVs, PNGs & JSONs
├── requirements.txt
└── README.md
```

---

## 🚀 Quick Start (WSL2 / Conda)

### 1. Install Dependencies
```bash
conda activate forestry_env
pip install -r requirements.txt
```

### 2. Run Offline Demo Mode (Instant Verification)
```bash
python -m src.main --mode demo
```

### 3. Run Live Sentinel-2 STAC + ETH CHM 10m Mode
Download an ETH Global Canopy Height 10m tile (or any local CHM GeoTIFF) for your AOI, then run:
```bash
python -m src.main \
  --mode stac \
  --aoi config/aoi_chiangmai_sample.geojson \
  --chm-tif data/eth_chm_chiangmai_10m.tif \
  --start 2025-11-01 \
  --end 2026-02-28 \
  --min-height 5.0
```

---

## 🧪 Unit Tests

```bash
python -m unittest discover -s tests -v
```

**Verified Test Output (4/4 Passed):**
```text
test_fcd_value_range_and_nodata (test_fcd.TestFCD) ... ok
test_area_summary_rai_conversion (test_fusion.TestFusion) ... ok
test_false_positive_crop_filtering (test_fusion.TestFusion) ... ok
test_shape_mismatch_raises (test_fusion.TestFusion) ... ok
----------------------------------------------------------------------
Ran 4 tests in 0.011s — OK
```

---

## 📄 License
MIT License — free to use, modify, and extend.
