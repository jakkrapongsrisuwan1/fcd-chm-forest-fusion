"""Publication-grade visualization for FCD x CHM Fusion outputs."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm


def plot_fusion_map(
    fcd: np.ndarray,
    chm: np.ndarray,
    fused_class: np.ndarray,
    summary_df: pd.DataFrame,
    out_png: Path,
) -> Path:
    """Generate a 4-panel comparison map: Raw FCD, ETH CHM, False-Positive Mask, and Final Fused Forest."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 4, figsize=(20, 5.0))

    # Panel 1: Raw FCD
    fcd_plot = np.where(fcd == 255, np.nan, fcd)
    im0 = axes[0].imshow(fcd_plot, cmap="YlGn", vmin=0, vmax=100)
    axes[0].set_title("1. Raw Optical FCD (%)", fontsize=11, fontweight="bold")
    plt.colorbar(im0, ax=axes[0], fraction=0.046, pad=0.04)

    # Panel 2: Canopy Height Model (CHM)
    chm_plot = np.where(chm < 0, np.nan, chm)
    im1 = axes[1].imshow(chm_plot, cmap="viridis", vmin=0, vmax=30)
    axes[1].set_title("2. Canopy Height Model (m)", fontsize=11, fontweight="bold")
    plt.colorbar(im1, ax=axes[1], fraction=0.046, pad=0.04)

    # Panel 3: False Positives Filtered Out (Tall Grass / Crops)
    fp_only = np.where(fused_class == 1, 1.0, 0.0)
    im2 = axes[2].imshow(fp_only, cmap=ListedColormap(["#f0f0f0", "#e63946"]), vmin=0, vmax=1)
    axes[2].set_title("3. Filtered Crops/Grass\n(FCD>=20%, CHM<5m)", fontsize=11, fontweight="bold")
    cbar2 = plt.colorbar(im2, ax=axes[2], fraction=0.046, pad=0.04, ticks=[0.25, 0.75])
    cbar2.ax.set_yticklabels(["Other", "Filtered"])

    # Panel 4: Final FCD x CHM Forest Classes
    cmap_fused = ListedColormap(["#d9d9d9", "#e63946", "#a1d99b", "#41ab5d", "#005a32"])
    norm = BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5], cmap_fused.N)
    im3 = axes[3].imshow(np.where(fused_class == 255, np.nan, fused_class), cmap=cmap_fused, norm=norm)
    axes[3].set_title("4. Final FCD x CHM Classes", fontsize=11, fontweight="bold")
    cbar3 = plt.colorbar(im3, ax=axes[3], fraction=0.046, pad=0.04, ticks=[0, 1, 2, 3, 4])
    cbar3.ax.set_yticklabels(["Non-Forest", "Filtered Crop", "Open Forest", "Mod. Forest", "Dense Forest"], fontsize=8)

    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])

    fp_ha = float(summary_df.loc[summary_df["class_id"] == 1, "area_ha"].values[0])
    true_forest_ha = float(summary_df.loc[summary_df["class_id"].isin([2, 3, 4]), "area_ha"].sum())
    fig.suptitle(
        f"Chiang Mai FCD x CHM Fusion Pipeline | True Forest (>=5m): {true_forest_ha:,.1f} ha | "
        f"False-Positive Tall Grass/Crops Removed: {fp_ha:,.1f} ha",
        fontsize=13,
        fontweight="bold",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_png


def plot_area_breakdown(summary_df: pd.DataFrame, out_png: Path) -> Path:
    """Generate a horizontal bar chart showing area distribution in Hectares and Thai Rai."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    short_labels = [
        "Non-Forest / Bare",
        "Filtered Crops / Grass (<5m)",
        "Open Forest (20-50%)",
        "Moderately Dense (50-75%)",
        "Dense Forest (>75%)",
    ]
    colors = ["#bdbdbd", "#e63946", "#a1d99b", "#41ab5d", "#005a32"]

    fig, ax = plt.subplots(figsize=(10, 4.6))
    bars = ax.barh(short_labels, summary_df["area_ha"], color=colors, edgecolor="#333333", linewidth=0.6)
    ax.invert_yaxis()
    ax.set_xlabel("Area (Hectares)", fontsize=10, fontweight="bold")
    ax.set_title("FCD x CHM Classification Area Breakdown (Hectares & Thai Rai)", fontsize=12, fontweight="bold")
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    max_val = max(summary_df["area_ha"].max(), 1.0)
    ax.set_xlim(0, max_val * 1.32)

    for bar, (_, row) in zip(bars, summary_df.iterrows()):
        w = bar.get_width()
        ax.text(
            w + max_val * 0.015,
            bar.get_y() + bar.get_height() / 2,
            f"{row['area_ha']:,.1f} ha ({row['area_rai']:,.0f} rai | {row['percentage']:.1f}%)",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    plt.tight_layout()
    plt.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_png
