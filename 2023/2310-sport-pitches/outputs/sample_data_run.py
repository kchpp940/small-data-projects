#!/usr/bin/env python
"""
示例数据模式 (Fallback - 真实数据不可用时使用)

使用最小模拟数据验证分析流程。
只有在真实数据不可用时才会使用此模式。
"""

import os
import sys

print("=" * 60)
print("  FALLBACK MODE: 示例数据模式")
print("=" * 60)
print()
print("注意：真实数据不可用，使用示例数据。")
print("要使用真实数据，请提供 geodata 文件。")
print()

import pandas as pd
import numpy as np
import geopandas as gpd
from shapely.geometry import Point, Polygon

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from palettable.cartocolors.sequential import Sunset_7

print("=== 使用示例数据模式 ===")
print()

_crs = "EPSG:32630"

boroughs_data = [
    {"GSS_CODE": "E09000001", "NAME": "Westminster", "geometry": Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])},
    {"GSS_CODE": "E09000002", "NAME": "Camden", "geometry": Polygon([(10, 0), (20, 0), (20, 10), (10, 10)])},
    {"GSS_CODE": "E09000003", "NAME": "Islington", "geometry": Polygon([(0, 10), (10, 10), (10, 20), (0, 20)])},
]
london_all = gpd.GeoDataFrame(boroughs_data, crs=_crs)

london = gpd.GeoDataFrame({"geometry": [london_all.union_all()], "index": [0]}, crs=_crs)

print(f"Created {len(london_all)} sample boroughs")
print(london_all[["GSS_CODE", "NAME"]].to_string(index=False))

pop = pd.DataFrame({
    "Code": ["E09000001", "E09000002", "E09000003"],
    "Name": ["Westminster", "Camden", "Islington"],
    "All ages": [260000, 220000, 240000]
})

london_all = pd.merge(london_all, pop, left_on="GSS_CODE", right_on="Code", how="left")
print(f"Population data: {len(pop)} boroughs")

grid_cells = []
for i in range(4):
    for j in range(4):
        x0, y0 = i * 5, j * 5
        grid_cells.append({
            "geometry": Polygon([(x0, y0), (x0+5, y0), (x0+5, y0+5), (x0, y0+5)])
        })
grid2km = gpd.GeoDataFrame(grid_cells, crs=_crs)
grid1km = grid2km.copy()
print(f"Created fishnet: {len(grid2km)} cells")

sample_sports = [
    (1, "tennis", "pitch", 2, 2),
    (2, "soccer", "pitch", 5, 2),
    (3, "basketball", "pitch", 8, 2),
    (4, "fitness", "fitness_centre", 2, 5),
    (5, "tennis", "pitch", 12, 5),
    (6, "soccer", "pitch", 15, 5),
    (7, "fitness", "sports_centre", 2, 12),
    (8, "tennis", "pitch", 5, 15),
    (9, "soccer", "pitch", 8, 18),
    (10, "fitness", "fitness_centre", 12, 12),
]

df_dict = {"id": [], "type": [], "lat": [], "lon": [], "name": [], "leisure": [], "sport": [], "surface": []}
for sid, sport, leisure, x, y in sample_sports:
    df_dict["id"].append(sid)
    df_dict["type"].append("node")
    df_dict["lat"].append(float(y))
    df_dict["lon"].append(float(x))
    df_dict["name"].append(f"Venue_{sid}")
    df_dict["leisure"].append(leisure)
    df_dict["sport"].append(sport)
    df_dict["surface"].append("")

df = pd.DataFrame.from_dict(df_dict)
geometry = [Point(xy) for xy in zip(df["lon"], df["lat"])]
gdf = gpd.GeoDataFrame(df, crs=_crs, geometry=geometry)

gdf.loc[gdf["leisure"]=="golf_course", "sport"] = "golf"
gdf.loc[(gdf["leisure"]=="fitness_centre"), "sport"] = "fitness"

print(f"Sample OSM data: {len(gdf)} venues")
print(gdf[["id", "sport", "leisure"]].to_string(index=False))

gdf = gdf.to_crs(london_all.crs)
_filter = (gdf["leisure"].isin(["pitch", "fitness_centre"]))
borough_merged = gpd.sjoin(gdf[_filter], london_all, how="left")

if "GSS_CODE_right" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["GSS_CODE_right"]
elif "Code_right" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["Code_right"]
elif "GSS_CODE" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["GSS_CODE"]
elif "Code" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["Code"]
else:
    raise ValueError("Cannot find GSS_CODE or Code column after sjoin")

print(f"Spatial join: {len(borough_merged)} venues matched")

dissolve = borough_merged.groupby(["borough_gss_code", "sport"])["id"].count().to_frame().unstack()
dissolve.columns = dissolve.columns.droplevel(level=0)
dissolve["total"] = dissolve.sum(axis=1)

print("Venue counts by borough:")
print(dissolve.to_string())

data_to_plot = london_all.copy()

if "borough_gss_code" not in data_to_plot.columns:
    if "GSS_CODE" in data_to_plot.columns:
        data_to_plot["borough_gss_code"] = data_to_plot["GSS_CODE"]
    elif "Code" in data_to_plot.columns:
        data_to_plot["borough_gss_code"] = data_to_plot["Code"]
    else:
        raise ValueError("Cannot find GSS_CODE or Code column in london_all")

dissolve_with_gss = dissolve.reset_index()
data_to_plot = pd.merge(data_to_plot, dissolve_with_gss, on="borough_gss_code", how="left")

for col in ["tennis", "soccer", "basketball", "fitness", "total"]:
    if col in data_to_plot.columns:
        data_to_plot[col] = data_to_plot[col].fillna(0)
    else:
        data_to_plot[col] = 0

data_to_plot = data_to_plot.rename(columns={"total": "total_venues"})
data_to_plot["venues_per_1000"] = np.where(
    data_to_plot["All ages"] > 0,
    data_to_plot["total_venues"] / data_to_plot["All ages"] * 1000,
    np.nan
)
for _type in ["tennis", "soccer", "basketball", "fitness"]:
    data_to_plot[_type + "_per_1000"] = np.where(
        data_to_plot["All ages"] > 0,
        data_to_plot[_type] / data_to_plot["All ages"] * 1000,
        np.nan
    )

print("Data ready for plotting")
print(data_to_plot[["NAME", "total_venues", "venues_per_1000"]].to_string(index=False))

fig, ax = plt.subplots(figsize=(10, 6))

cmap = Sunset_7.mpl_colormap
data_to_plot.plot(ax=ax, column=data_to_plot["venues_per_1000"], cmap=cmap, vmin=0, vmax=0.5)
ax.axis("off")

lgd = fig.add_axes([0.5, 0.9, 0.3, 0.02])
cmappable = ScalarMappable(norm=Normalize(0, 0.5), cmap=cmap)
cb = plt.colorbar(cmappable, cax=lgd, orientation="horizontal")
cb.set_label("venues per 1,000 people")

plt.figtext(0.5, 0.96, "Sports Venues in London (Sample Data)", fontsize=20, ha="center")

output_path = "outputs/gyms_in_london.png"
plt.savefig(output_path, bbox_inches="tight", dpi=150)
print(f"Saved: {output_path}")
plt.close()

cmap = Sunset_7.mpl_colormap
fig, axs = plt.subplot_mosaic([["tennis", "soccer"], ["basketball", "fitness"]], figsize=(10, 8))
plt.subplots_adjust(left=0.01, bottom=0.03, right=0.99, top=0.95, wspace=0.1, hspace=0.1)

for sport in ["tennis", "soccer", "basketball", "fitness"]:
    col = f"{sport}_per_1000"
    data_to_plot.plot(ax=axs[sport], column=data_to_plot[col], cmap=cmap, vmin=0, vmax=0.3)
    axs[sport].set_title(sport.capitalize())
    axs[sport].axis("off")

output_path2 = "outputs/sports_by_borough.png"
plt.savefig(output_path2, bbox_inches="tight", dpi=150)
print(f"Saved: {output_path2}")
plt.close()

_filter = (gdf["leisure"]=="pitch") & (gdf["sport"]=="soccer")
grid = grid2km.copy()
gdf = gdf.to_crs(grid.crs)
merged = gpd.sjoin(gdf[_filter], grid, how="left")

dissolve = merged.groupby(["index_right"])["id"].count().to_frame()
grid.loc[dissolve.index, "total_fitness"] = dissolve["id"]
grid["total_fitness"] = grid["total_fitness"].fillna(0)

fig, ax = plt.subplots(figsize=(10, 8))
grid.plot(ax=ax, column="total_fitness", alpha=1, zorder=3, cmap="Reds")
london_all.boundary.plot(ax=ax, color="black", linewidth=1, zorder=4)
gdf[_filter].plot(ax=ax, color="blue", markersize=50, zorder=5)
ax.axis("off")
ax.set_title("Soccer Pitches by Grid Cell (Sample Data)")

output_path3 = "outputs/fishnet_analysis.png"
plt.savefig(output_path3, bbox_inches="tight", dpi=150)
print(f"Saved: {output_path3}")
plt.close()

print()
print("=" * 60)
print("  SAMPLE DATA RUN COMPLETED SUCCESSFULLY (FALLBACK MODE)")
print("=" * 60)
print()
print("Generated outputs:")
for f in ["outputs/gyms_in_london.png", "outputs/sports_by_borough.png", "outputs/fishnet_analysis.png"]:
    if os.path.exists(f):
        size = os.path.getsize(f) / 1024
        print(f"  - {f} ({size:.1f} KB)")
print()
print("Note: This is a fallback run with sample data.")
print("      For real London data, provide geodata files.")
