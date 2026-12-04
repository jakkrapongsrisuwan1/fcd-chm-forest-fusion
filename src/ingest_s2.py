"""
Sentinel-2 L2A Ingestion Module:
- Demo Mode: Generates realistic multi-band (B02, B03, B04, B08, B11) reflectance arrays
  simulating Chiang Mai mountain forest, tall grass/crops (false positives), and bare soil.
- STAC Mode: Fetches free Sentinel-2 L2A imagery from Microsoft Planetary Computer,
  applies SCL cloud masking, removes BOA_ADD_OFFSET (-1000), and computes a median composite.
"""
import json
from pathlib import Path
from typing import Dict, Tuple, Any
import numpy as np


def generate_demo_s2_and_chm(size: int = 300) -> Tuple[Dict[str, np.ndarray], np.ndarray, Dict[str, Any], str]:
    """
    Generate realistic synthetic 10m Sentinel-2 bands (B02, B03, B04, B08, B11)
    and a corresponding Canopy Height Model (CHM in meters) with intentional
    high-NDVI/high-FCD tall grass & agricultural patches (height < 5m) to demonstrate fusion filtering.
    """
    rng = np.random.default_rng(42)
    y, x = np.mgrid[0:size, 0:size]

    # Base mountain terrain vegetation gradient (forest canopy)
    forest_signal = (
        0.55
        + 0.30 * np.sin(x / 35.0) * np.cos(y / 35.0)
        + 0.18 * np.cos((x - y) / 28.0)
        + rng.normal(0, 0.04, (size, size))
    )
    forest_signal = np.clip(forest_signal, 0.05, 0.98)

    # Create agricultural/tall-grass valley patches (high greenness, LOW canopy height 1.5 - 3.5m)
    crop_patch_1 = ((x - 85) ** 2 / 45**2 + (y - 210) ** 2 / 35**2) < 1.0
    crop_patch_2 = ((x - 225) ** 2 / 40**2 + (y - 95) ** 2 / 30**2) < 1.0
    crop_mask = crop_patch_1 | crop_patch_2

    # Bare soil / urban / road corridor (low greenness, 0m height)
    bare_mask = ((x - 150) ** 2 / 25**2 + (y - 150) ** 2 / 55**2) < 1.0

    veg = forest_signal.copy()
    veg[crop_mask] = np.clip(0.75 + rng.normal(0, 0.05, crop_mask.sum()), 0.55, 0.92)
    veg[bare_mask] = np.clip(0.12 + rng.normal(0, 0.03, bare_mask.sum()), 0.04, 0.22)

    # Simulate Sentinel-2 surface reflectance (0.0 - 1.0)
    b02 = np.clip(0.14 - 0.10 * veg + rng.normal(0, 0.008, (size, size)), 0.015, 0.30).astype(np.float32)
    b03 = np.clip(0.16 - 0.09 * veg + rng.normal(0, 0.008, (size, size)), 0.025, 0.32).astype(np.float32)
    b04 = np.clip(0.20 - 0.16 * veg + rng.normal(0, 0.008, (size, size)), 0.015, 0.35).astype(np.float32)
    b08 = np.clip(0.14 + 0.42 * veg + rng.normal(0, 0.012, (size, size)), 0.08, 0.65).astype(np.float32)
    b11 = np.clip(0.32 - 0.20 * veg + rng.normal(0, 0.010, (size, size)), 0.05, 0.45).astype(np.float32)

    # Simulate ETH Canopy Height Model (meters)
    chm = np.clip(28.0 * (forest_signal - 0.20) + rng.normal(0, 1.8, (size, size)), 0.0, 35.0)
    # Key realism: Crops/tall grass have HIGH greenness/FCD but LOW height (1.0 - 3.8m)
    chm[crop_mask] = np.clip(rng.normal(2.2, 0.6, crop_mask.sum()), 0.5, 3.8)
    chm[bare_mask] = np.clip(rng.normal(0.3, 0.2, bare_mask.sum()), 0.0, 1.0)
    chm = chm.astype(np.float32)

    try:
        from rasterio.transform import from_bounds
        transform = from_bounds(485000, 2075000, 485000 + size * 10, 2075000 + size * 10, size, size)
    except ImportError:
        transform = (10.0, 0.0, 485000.0, 0.0, -10.0, 2075000.0 + size * 10)

    profile = {
        "driver": "GTiff",
        "height": size,
        "width": size,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:32647",
        "transform": transform,
        "nodata": -9999.0,
    }

    bands = {"B02": b02, "B03": b03, "B04": b04, "B08": b08, "B11": b11}
    print(f"[INFO] Generated synthetic Chiang Mai S2 + CHM demo dataset ({size}x{size} px, 10m, 900 ha).")
    return bands, chm, profile, "DEMO_CHIANGMAI_S2_CHM"


def fetch_sentinel2_stac_composite(
    aoi_geojson: str,
    out_tif: Path,
    start_date: str = "2025-11-01",
    end_date: str = "2026-02-28",
    max_cloud: int = 15,
    crs: str = "EPSG:32647",
    resolution: int = 10,
) -> Path:
    """
    Fetch free Sentinel-2 L2A imagery from Microsoft Planetary Computer via STAC,
    mask clouds using SCL, remove BOA_ADD_OFFSET (-1000), and save a tiled GeoTIFF.
    """
    import geopandas as gpd
    import pystac_client
    import planetary_computer
    from odc.stac import load
    import rioxarray  # noqa: F401

    out_tif.parent.mkdir(parents=True, exist_ok=True)
    aoi_4326 = gpd.read_file(aoi_geojson).to_crs("EPSG:4326")
    aoi_utm = aoi_4326.to_crs(crs)
    bbox = aoi_4326.total_bounds.tolist()

    print(f"[INFO] Querying Planetary Computer Sentinel-2 L2A ({start_date} to {end_date})...")
    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox,
        datetime=f"{start_date}/{end_date}",
        query={"eo:cloud_cover": {"lt": max_cloud}},
    )
    items = list(search.items())
    if not items:
        raise RuntimeError("No cloud-free Sentinel-2 scenes found. Try increasing --max-cloud or date range.")
    print(f"[INFO] Found {len(items)} scenes. Building cloud-masked median composite...")

    bands_req = ["B02", "B03", "B04", "B08", "B11"]
    ds = load(
        items,
        bands=bands_req + ["SCL"],
        crs=crs,
        resolution=resolution,
        geopolygon=aoi_utm.geometry.iloc[0],
        chunks={"x": 1024, "y": 1024, "time": 1},
        groupby="solar_day",
    )

    # Mask NoData(0), Saturated(1), Cloud Shadow(3), Clouds(8,9), Cirrus(10), Snow(11)
    valid_mask = ~ds["SCL"].isin([0, 1, 3, 8, 9, 10, 11])
    s2 = ds[bands_req].where(valid_mask)

    # Remove Sentinel-2 L2A Processing Baseline >= 04.00 BOA_ADD_OFFSET (1000)
    s2_corr = (s2.astype("float32") - 1000.0).clip(min=0.0)
    median_ds = s2_corr.median(dim="time", skipna=True)

    da = median_ds.to_array(dim="band").fillna(0).clip(0, 10000).astype("uint16")
    da.rio.write_crs(crs, inplace=True)
    da = da.rio.clip(aoi_utm.geometry, aoi_utm.crs, drop=True)

    da.rio.to_raster(
        out_tif,
        driver="GTiff",
        tiled=True,
        blockxsize=512,
        blockysize=512,
        compress="DEFLATE",
        BIGTIFF="YES",
        nodata=0,
    )
    print(f"[INFO] Exported Sentinel-2 composite to {out_tif}")
    return out_tif
