import numpy as np


def calculate_per_capita(gdf, count_col, pop_col="All ages", per_scale=1000):
    result = gdf.copy()
    result[f"{count_col}_per_{per_scale}"] = np.where(
        result[pop_col] > 0,
        result[count_col] / result[pop_col] * per_scale,
        np.nan
    )
    return result


def calculate_per_capita_for_multiple(gdf, count_cols, pop_col="All ages", per_scale=1000):
    result = gdf.copy()
    for col in count_cols:
        result[f"{col}_per_{per_scale}"] = np.where(
            result[pop_col] > 0,
            result[col] / result[pop_col] * per_scale,
            np.nan
        )
    return result


def prepare_borough_metrics(
    gdf,
    pop_col="All ages",
    total_col="total",
    sport_types=None,
    per_scale=1000
):
    if sport_types is None:
        sport_types = ["tennis", "soccer", "basketball", "fitness"]
    
    result = gdf.copy()
    result = result.rename(columns={total_col: f"{total_col}_venues"})
    
    result[f"{total_col}_venues_per_{per_scale}"] = np.where(
        result[pop_col] > 0,
        result[f"{total_col}_venues"] / result[pop_col] * per_scale,
        np.nan
    )
    
    for sport in sport_types:
        if sport in result.columns:
            result[f"{sport}_per_{per_scale}"] = np.where(
                result[pop_col] > 0,
                result[sport] / result[pop_col] * per_scale,
                np.nan
            )
    
    return result


def mask_specific_borough(gdf, mask_col, gss_code):
    result = gdf.copy()
    if "Code" in result.columns:
        result.loc[result["Code"] == gss_code, mask_col] = None
    elif "GSS_CODE" in result.columns:
        result.loc[result["GSS_CODE"] == gss_code, mask_col] = None
    return result
