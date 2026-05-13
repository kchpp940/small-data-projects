import geopandas as gpd
import pandas as pd


def create_stable_borough_key(gdf, borough_gdf, filter_expr=None):
    if filter_expr is not None:
        gdf_filtered = gdf[filter_expr].copy()
    else:
        gdf_filtered = gdf.copy()
    
    gdf_filtered = gdf_filtered.to_crs(borough_gdf.crs)
    merged = gpd.sjoin(gdf_filtered, borough_gdf, how='left')
    
    if "GSS_CODE_right" in merged.columns:
        merged["borough_gss_code"] = merged["GSS_CODE_right"]
    elif "Code_right" in merged.columns:
        merged["borough_gss_code"] = merged["Code_right"]
    elif "GSS_CODE" in merged.columns:
        merged["borough_gss_code"] = merged["GSS_CODE"]
    elif "Code" in merged.columns:
        merged["borough_gss_code"] = merged["Code"]
    else:
        raise ValueError("Cannot find GSS_CODE or Code column after sjoin")
    
    return merged


def aggregate_by_borough_and_sport(merged_gdf, id_col="id"):
    dissolve = merged_gdf.groupby(["borough_gss_code", "sport"])[id_col].count().to_frame().unstack()
    dissolve.columns = dissolve.columns.droplevel(level=0)
    dissolve["total"] = dissolve.sum(axis=1)
    return dissolve


def add_stable_borough_key_to_geo(geo_df):
    result = geo_df.copy()
    if "borough_gss_code" not in result.columns:
        if "GSS_CODE" in result.columns:
            result["borough_gss_code"] = result["GSS_CODE"]
        elif "Code" in result.columns:
            result["borough_gss_code"] = result["Code"]
        else:
            raise ValueError("Cannot find GSS_CODE or Code column in geo_df")
    return result


def merge_aggregated_with_boroughs(borough_gdf, aggregated_df, default_sports=None):
    if default_sports is None:
        default_sports = ["tennis", "soccer", "basketball", "fitness", "total"]
    
    result = add_stable_borough_key_to_geo(borough_gdf)
    
    aggregated_with_gss = aggregated_df.reset_index()
    result = pd.merge(result, aggregated_with_gss, on="borough_gss_code", how="left")
    
    for col in default_sports:
        if col in result.columns:
            result[col] = result[col].fillna(0)
        else:
            result[col] = 0
    
    return result
