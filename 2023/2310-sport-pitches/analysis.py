import pandas as pd
import numpy as np


def identify_low_coverage(
    gdf,
    metric_col="venues_per_1000",
    threshold=None,
    percentile=25
):
    result = gdf.copy()
    
    if threshold is None:
        threshold = np.nanpercentile(result[metric_col].dropna(), percentile)
    
    result["is_low_coverage"] = result[metric_col] <= threshold
    
    low_coverage = result[result["is_low_coverage"]].copy()
    return low_coverage.sort_values(metric_col)


def compare_sport_types(
    gdf,
    sport_types=None,
    pop_col="All ages",
    per_scale=1000
):
    if sport_types is None:
        sport_types = ["tennis", "soccer", "basketball", "fitness"]
    
    result = gdf.copy()
    per_capita_cols = []
    
    for sport in sport_types:
        if sport in result.columns:
            per_capita_col = f"{sport}_per_{per_scale}"
            per_capita_cols.append(per_capita_col)
    
    if not per_capita_cols:
        return pd.DataFrame()
    
    summary = pd.DataFrame({
        "sport": sport_types,
        "per_capita_col": per_capita_cols,
        "mean": [result[col].mean() for col in per_capita_cols],
        "median": [result[col].median() for col in per_capita_cols],
        "std": [result[col].std() for col in per_capita_cols],
        "max": [result[col].max() for col in per_capita_cols],
        "min": [result[col].min() for col in per_capita_cols],
    })
    
    return summary


def get_top_and_bottom_boroughs(
    gdf,
    metric_col="venues_per_1000",
    n=5,
    name_col="NAME"
):
    result = gdf.copy()
    valid_data = result.dropna(subset=[metric_col])
    
    top = valid_data.nlargest(n, metric_col)[[name_col, metric_col]].copy()
    bottom = valid_data.nsmallest(n, metric_col)[[name_col, metric_col]].copy()
    
    return {
        "top": top,
        "bottom": bottom
    }


def aggregate_grid_counts(grid_gdf, merged_gdf, count_col="id", grid_key="index_right"):
    dissolve = merged_gdf.groupby([grid_key])[count_col].count().to_frame()
    result = grid_gdf.copy()
    result.loc[dissolve.index, "total_fitness"] = dissolve[count_col]
    return result
