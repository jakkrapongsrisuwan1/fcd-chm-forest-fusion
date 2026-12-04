"""
FCD x CHM Fusion Module.
Filters out tall grasses and agricultural crops (High FCD, Low Canopy Height < 5m)
and classifies true forest canopy density into standardized classes with area summaries
in Hectares (ha), Thai Rai (ไร่), and Square Kilometers (sq.km).
"""
from pathlib import Path
from typing import Dict, Tuple, Any
import numpy as np
import pandas as pd

# Class definitions
CLASS_LABELS = {
    0: "Non-Forest / Bare / Water",
    1: "False-Positive Filtered (Tall Grass / Crops: FCD>=20%, CHM<5m)",
    2: "Open Forest (FCD 20-50%, CHM>=5m)",
    3: "Moderately Dense Forest (FCD 50-75%, CHM>=5m)",
    4: "Dense Forest (FCD >75%, CHM>=5m)",
}

HA_TO_RAI = 6.25  # 1 hectare = 10,000 m2 = 6.25 Thai Rai (1 Rai = 1,600 m2)


def fuse_fcd_and_chm(
    fcd: np.ndarray,
    chm: np.ndarray,
    min_height_m: float = 5.0,
    min_fcd_pct: float = 20.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Fuse FCD (0-100%, nodata=255) and CHM (meters, nodata<0 or NaN).
    Returns:
        fused_class (uint8): 0..4 (255=nodata)
        filtered_fcd (uint8): FCD values where CHM >= min_height_m else 0 (255=nodata)
    """
    if fcd.shape != chm.shape:
        raise ValueError(f"Grid mismatch: FCD {fcd.shape} vs CHM {chm.shape}")

    valid = (fcd != 255) & (~np.isnan(chm)) & (chm >= 0.0)
    fused = np.full(fcd.shape, 255, dtype=np.uint8)
    filtered_fcd = np.full(fcd.shape, 255, dtype=np.uint8)

    # Default valid pixels to Class 0 (Non-Forest)
    fused[valid] = 0
    filtered_fcd[valid] = 0

    # Class 1: False Positive (High FCD >= 20% but Canopy Height < 5m -> Tall Grass / Crops)
    fp_mask = valid & (fcd >= min_fcd_pct) & (chm < min_height_m)
    fused[fp_mask] = 1

    # True Forest classes (CHM >= 5m and FCD >= 20%)
    true_forest = valid & (fcd >= min_fcd_pct) & (chm >= min_height_m)
    filtered_fcd[true_forest] = fcd[true_forest]

    fused[true_forest & (fcd < 50)] = 2
    fused[true_forest & (fcd >= 50) & (fcd <= 75)] = 3
    fused[true_forest & (fcd > 75)] = 4

    return fused, filtered_fcd


def summarize_fusion_areas(
    fused_class: np.ndarray,
    pixel_size_m: float = 10.0,
    output_csv: Path = None,
) -> pd.DataFrame:
    """Compute area statistics in Hectares, Thai Rai, and sq.km for each fusion class."""
    pixel_area_ha = (pixel_size_m * pixel_size_m) / 10000.0
    valid_pixels = int(np.sum(fused_class != 255))
    total_ha = valid_pixels * pixel_area_ha

    rows = []
    for cls_id, label in CLASS_LABELS.items():
        px_count = int(np.sum(fused_class == cls_id))
        area_ha = px_count * pixel_area_ha
        area_rai = area_ha * HA_TO_RAI
        area_km2 = area_ha / 100.0
        pct = (area_ha / total_ha * 100.0) if total_ha > 0 else 0.0
        rows.append({
            "class_id": cls_id,
            "class_name": label,
            "pixel_count": px_count,
            "area_ha": round(area_ha, 2),
            "area_rai": round(area_rai, 2),
            "area_sqkm": round(area_km2, 4),
            "percentage": round(pct, 2),
        })

    df = pd.DataFrame(rows)
    if output_csv is not None:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    return df
