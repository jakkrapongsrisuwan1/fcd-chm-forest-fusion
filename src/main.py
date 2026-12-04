"""
Main CLI Entry Point for FCD x CHM Forest Fusion Pipeline.

Usage:
    # 1. Instant offline Demo Mode (generates maps, CSV, benchmark)
    python -m src.main --mode demo

    # 2. Live STAC Mode (fetches free Sentinel-2 L2A & aligns with your ETH CHM GeoTIFF)
    python -m src.main --mode stac --aoi config/aoi_chiangmai_sample.geojson --chm-tif data/eth_chm_10m.tif
"""
import argparse
import json
from pathlib import Path
import numpy as np

from src.benchmark import track_performance
from src.ingest_s2 import generate_demo_s2_and_chm, fetch_sentinel2_stac_composite
from src.compute_fcd import compute_fcd_arrays, compute_fcd_from_geotiff
from src.align_chm import align_chm_to_reference
from src.fuse_fcd_chm import fuse_fcd_and_chm, summarize_fusion_areas
from src.visualize import plot_fusion_map, plot_area_breakdown


def parse_args():
    parser = argparse.ArgumentParser(description="FCD x ETH CHM Forest Canopy Fusion Pipeline")
    parser.add_argument("--mode", choices=["demo", "stac"], default="demo", help="Execution mode")
    parser.add_argument("--aoi", default="config/aoi_chiangmai_sample.geojson", help="AOI GeoJSON path")
    parser.add_argument("--chm-tif", default=None, help="Path to ETH Global CHM 10m GeoTIFF (for stac mode)")
    parser.add_argument("--start", default="2025-11-01", help="Sentinel-2 start date")
    parser.add_argument("--end", default="2026-02-28", help="Sentinel-2 end date")
    parser.add_argument("--max-cloud", type=int, default=15, help="Max cloud cover (%)")
    parser.add_argument("--min-height", type=float, default=5.0, help="Min tree height threshold in meters")
    parser.add_argument("--out", default="outputs", help="Output directory")
    return parser.parse_args()


def main():
    args = parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bench = {}

    print("=== FCD x CHM Forest Fusion Pipeline ===")

    if args.mode == "demo":
        with track_performance("1_data_ingestion", bench):
            bands, chm, profile, scene_id = generate_demo_s2_and_chm(size=300)

        with track_performance("2_fcd_computation", bench):
            fcd, pcts = compute_fcd_arrays(
                bands["B02"], bands["B03"], bands["B04"], bands["B08"], bands["B11"]
            )

        with track_performance("3_fcd_chm_fusion", bench):
            fused_class, filtered_fcd = fuse_fcd_and_chm(fcd, chm, min_height_m=args.min_height)
            summary_df = summarize_fusion_areas(
                fused_class, pixel_size_m=10.0, output_csv=out_dir / "fusion_area_summary.csv"
            )

        with track_performance("4_visualization", bench):
            map_png = plot_fusion_map(fcd, chm, fused_class, summary_df, out_dir / "fcd_chm_fusion_map.png")
            bar_png = plot_area_breakdown(summary_df, out_dir / "area_breakdown_chart.png")

    else:
        import rasterio

        s2_tif = out_dir / "s2_composite_10m.tif"
        fcd_tif = out_dir / "fcd_10m.tif"
        chm_aligned_tif = out_dir / "chm_aligned_10m.tif"

        with track_performance("1_stac_ingestion", bench):
            fetch_sentinel2_stac_composite(
                args.aoi, s2_tif, start_date=args.start, end_date=args.end, max_cloud=args.max_cloud
            )

        with track_performance("2_fcd_computation", bench):
            compute_fcd_from_geotiff(s2_tif, fcd_tif)

        if not args.chm_tif:
            raise ValueError("Please provide --chm-tif pointing to your ETH Global CHM 10m GeoTIFF in stac mode.")

        with track_performance("3_chm_alignment_and_fusion", bench):
            align_chm_to_reference(Path(args.chm_tif), fcd_tif, chm_aligned_tif)
            with rasterio.open(fcd_tif) as f_src, rasterio.open(chm_aligned_tif) as c_src:
                fcd = f_src.read(1)
                chm = c_src.read(1)
                profile = f_src.profile.copy()

            fused_class, filtered_fcd = fuse_fcd_and_chm(fcd, chm, min_height_m=args.min_height)
            summary_df = summarize_fusion_areas(
                fused_class, pixel_size_m=10.0, output_csv=out_dir / "fusion_area_summary.csv"
            )

            for name, arr in [("fused_forest_classes_10m.tif", fused_class), ("fcd_filtered_10m.tif", filtered_fcd)]:
                with rasterio.open(out_dir / name, "w", **profile) as dst:
                    dst.write(arr, 1)

        with track_performance("4_visualization", bench):
            map_png = plot_fusion_map(fcd, chm, fused_class, summary_df, out_dir / "fcd_chm_fusion_map.png")
            bar_png = plot_area_breakdown(summary_df, out_dir / "area_breakdown_chart.png")

    total_runtime = round(sum(v["runtime_sec"] for v in bench.values()), 4)
    peak_ram = max(v["peak_ram_mb"] for v in bench.values())
    bench_report = {
        "mode": args.mode,
        "total_runtime_sec": total_runtime,
        "max_peak_ram_mb": peak_ram,
        "stages": bench,
    }
    (out_dir / "benchmark_report.json").write_text(json.dumps(bench_report, indent=2), encoding="utf-8")

    print("\n--- FCD x CHM Area Summary ---")
    print(summary_df[["class_id", "class_name", "area_ha", "area_rai", "percentage"]].to_string(index=False))
    print(f"\n[BENCHMARK] Total Runtime: {total_runtime}s | Max Peak RAM: {peak_ram} MB")
    print(f"[DONE] Outputs saved to: {out_dir.resolve()}")


if __name__ == "__main__":
    main()
