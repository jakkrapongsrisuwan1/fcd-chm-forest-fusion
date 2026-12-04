"""
Canopy Height Model (CHM) Alignment Module.
Reprojects and snaps any external CHM GeoTIFF (e.g., ETH Global Canopy Height 10m or Meta 1m)
to match the exact CRS, resolution, extent, and pixel grid of the reference FCD raster.
"""
from pathlib import Path
import numpy as np


def align_chm_to_reference(chm_tif: Path, ref_fcd_tif: Path, out_aligned_chm: Path) -> Path:
    """Warp and align an external CHM GeoTIFF to the exact pixel grid of ref_fcd_tif."""
    import rasterio
    from rasterio.warp import reproject, Resampling

    with rasterio.open(ref_fcd_tif) as ref:
        dst_profile = ref.profile.copy()
        dst_profile.update(
            count=1,
            dtype="float32",
            nodata=-9999.0,
            tiled=True,
            blockxsize=512,
            blockysize=512,
            compress="DEFLATE",
        )
        dst_arr = np.full((ref.height, ref.width), -9999.0, dtype=np.float32)

        with rasterio.open(chm_tif) as src:
            reproject(
                source=rasterio.band(src, 1),
                destination=dst_arr,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=ref.transform,
                dst_crs=ref.crs,
                dst_nodata=-9999.0,
                resampling=Resampling.bilinear,
            )

        with rasterio.open(out_aligned_chm, "w", **dst_profile) as dst:
            dst.write(dst_arr, 1)

    print(f"[INFO] Aligned CHM to exact FCD pixel grid: {out_aligned_chm}")
    return out_aligned_chm
