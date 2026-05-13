#!/usr/bin/env python
"""
独立验证脚本：验证四个模块独立工作
不依赖外部 shapefile，不依赖 OSM 数据，只用最小模拟数据
"""

import os
import sys
import json
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon

PROJECT_ROOT = os.path.abspath('/Users/pkcha/small-data-projects/2023/2310-sport-pitches')
sys.path.insert(0, PROJECT_ROOT)

print("=" * 80)
print("  独立验证脚本：模块化功能验证")
print("=" * 80)

errors = []
warnings = []

def make_mock_boroughs():
    boroughs = gpd.GeoDataFrame({
        'GSS_CODE': ['E09000001', 'E09000002', 'E09000003', 'E09000004', 'E09000005'],
        'NAME': ['Westminster', 'Camden', 'Islington', 'Hackney', 'Tower Hamlets'],
        'All ages': [260000, 220000, 240000, 280000, 320000],
        'geometry': [
            Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
            Polygon([(1, 0), (2, 0), (2, 1), (1, 1)]),
            Polygon([(2, 0), (3, 0), (3, 1), (2, 1)]),
            Polygon([(0, 1), (1, 1), (1, 2), (0, 2)]),
            Polygon([(1, 1), (2, 1), (2, 2), (1, 2)]),
        ]
    }, crs='EPSG:4326')
    return boroughs

def make_mock_sport_gdf():
    gdf = gpd.GeoDataFrame({
        'id': [1, 2, 3, 4, 5, 6, 7, 8],
        'leisure': ['pitch', 'pitch', 'pitch', 'pitch', 'fitness_centre', 'fitness_centre', 'pitch', 'pitch'],
        'sport': ['tennis', 'soccer', 'tennis', 'soccer', 'fitness', 'fitness', 'basketball', 'tennis'],
        'surface': ['grass'] * 8,
        'geometry': [
            Point(0.5, 0.5),
            Point(0.5, 0.5),
            Point(1.5, 0.5),
            Point(1.5, 0.5),
            Point(2.5, 0.5),
            Point(0.5, 1.5),
            Point(1.5, 1.5),
            Point(1.5, 1.5),
        ]
    }, crs='EPSG:4326')
    return gdf

def make_mock_grid():
    grid = gpd.GeoDataFrame({
        'grid_id': [0, 1, 2, 3, 4, 5],
        'geometry': [
            Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]),
            Polygon([(1, 0), (2, 0), (2, 1), (1, 1)]),
            Polygon([(2, 0), (3, 0), (3, 1), (2, 1)]),
            Polygon([(0, 1), (1, 1), (1, 2), (0, 2)]),
            Polygon([(1, 1), (2, 1), (2, 2), (1, 2)]),
            Polygon([(2, 1), (3, 1), (3, 2), (2, 2)]),
        ]
    }, crs='EPSG:4326')
    return grid

print("\n[步骤 1] 验证 aggregation.py - 场地聚合 & 人口 merge")
print("-" * 80)

try:
    from aggregation import create_stable_borough_key, aggregate_by_borough_and_sport, merge_aggregated_with_boroughs
    
    boroughs = make_mock_boroughs()
    gdf = make_mock_sport_gdf()
    
    filter_expr = gdf["leisure"].isin(["pitch", "fitness_centre"])
    merged = create_stable_borough_key(gdf, boroughs, filter_expr=filter_expr)
    
    print("[OK] create_stable_borough_key() 执行成功")
    print(f"     列包含 borough_gss_code: {'borough_gss_code' in merged.columns}")
    if 'borough_gss_code' not in merged.columns:
        errors.append("[ERROR] merged 缺少 borough_gss_code 列")
    
    dissolve = aggregate_by_borough_and_sport(merged)
    print("[OK] aggregate_by_borough_and_sport() 执行成功")
    print(f"     索引名: {dissolve.index.name}")
    print(f"     包含 total 列: {'total' in dissolve.columns}")
    print(f"     包含 sport 列: {set(dissolve.columns)}")
    
    result = merge_aggregated_with_boroughs(boroughs, dissolve)
    print("[OK] merge_aggregated_with_boroughs() 执行成功")
    print(f"     合并后行数: {len(result)}")
    print(f"     填充 NaN 后 total 列 NaN 数: {result['total'].isna().sum()}")
    
    print("\n聚合结果:")
    print(dissolve.to_string())
    
except Exception as e:
    errors.append(f"[ERROR] aggregation.py 验证失败: {e}")
    import traceback
    traceback.print_exc()

print("\n[步骤 2] 验证 metrics.py - per-capita 计算 & 除零防护")
print("-" * 80)

try:
    from metrics import prepare_borough_metrics, calculate_per_capita, mask_specific_borough
    
    boroughs = make_mock_boroughs()
    gdf = make_mock_sport_gdf()
    
    filter_expr = gdf["leisure"].isin(["pitch", "fitness_centre"])
    merged = create_stable_borough_key(gdf, boroughs, filter_expr=filter_expr)
    dissolve = aggregate_by_borough_and_sport(merged)
    result = merge_aggregated_with_boroughs(boroughs, dissolve)
    
    metrics = prepare_borough_metrics(result, sport_types=["tennis", "soccer", "basketball", "fitness"])
    
    print("[OK] prepare_borough_metrics() 执行成功")
    print(f"     新增列: {[c for c in metrics.columns if 'per_1000' in c]}")
    
    test_df = pd.DataFrame({
        'GSS_CODE': ['A', 'B', 'C'],
        'NAME': ['Test1', 'Test2', 'Test3'],
        'All ages': [100000, 0, 50000],
        'total': [10.0, 5.0, 2.0]
    })
    
    result_with_protection = prepare_borough_metrics(test_df, sport_types=[])
    print("[OK] 除零防护验证:")
    print(f"     人口为 0 的 borough 计算结果: {result_with_protection['total_venues_per_1000'].iloc[1]}")
    print(f"     结果是否为 NaN: {pd.isna(result_with_protection['total_venues_per_1000'].iloc[1])}")
    
    if not pd.isna(result_with_protection['total_venues_per_1000'].iloc[1]):
        errors.append("[ERROR] 除零防护未生效")
    
    masked = mask_specific_borough(metrics, "total_venues_per_1000", "E09000001")
    print(f"[OK] mask_specific_borough() 执行成功")
    print(f"     Westminster (E09000001) 被遮蔽后的值: {masked.loc[masked['NAME']=='Westminster', 'total_venues_per_1000'].values[0]}")
    
    print("\nper-capita 结果:")
    cols = ['NAME', 'total_venues', 'All ages', 'total_venues_per_1000']
    for sport in ["tennis", "soccer", "basketball", "fitness"]:
        if f"{sport}_per_1000" in metrics.columns:
            cols.append(f"{sport}_per_1000")
    print(metrics[cols].to_string())
    
except Exception as e:
    errors.append(f"[ERROR] metrics.py 验证失败: {e}")
    import traceback
    traceback.print_exc()

print("\n[步骤 3] 验证 analysis.py - 低覆盖识别 & sport 差异统计")
print("-" * 80)

try:
    from analysis import identify_low_coverage, compare_sport_types, get_top_and_bottom_boroughs, aggregate_grid_counts
    
    boroughs = make_mock_boroughs()
    gdf = make_mock_sport_gdf()
    grid = make_mock_grid()
    
    filter_expr = gdf["leisure"].isin(["pitch", "fitness_centre"])
    merged = create_stable_borough_key(gdf, boroughs, filter_expr=filter_expr)
    dissolve = aggregate_by_borough_and_sport(merged)
    result = merge_aggregated_with_boroughs(boroughs, dissolve)
    metrics = prepare_borough_metrics(result, sport_types=["tennis", "soccer", "basketball", "fitness"])
    
    low_coverage = identify_low_coverage(
        metrics,
        metric_col="total_venues_per_1000",
        percentile=50
    )
    print("[OK] identify_low_coverage() 执行成功")
    print(f"     低覆盖 borough 数量: {len(low_coverage)}")
    print(f"     低覆盖 borough: {list(low_coverage['NAME'].values)}")
    
    sport_compare = compare_sport_types(
        metrics,
        sport_types=["tennis", "soccer", "basketball", "fitness"]
    )
    print("[OK] compare_sport_types() 执行成功")
    print(f"     统计了 {len(sport_compare)} 种 sport 类型")
    
    top_bottom = get_top_and_bottom_boroughs(
        metrics,
        metric_col="total_venues_per_1000",
        n=2
    )
    print("[OK] get_top_and_bottom_boroughs() 执行成功")
    print(f"     Top 2: {list(top_bottom['top']['NAME'].values)}")
    print(f"     Bottom 2: {list(top_bottom['bottom']['NAME'].values)}")
    
    grid_filter = (gdf["leisure"] == "pitch") & (gdf["sport"] == "tennis")
    gdf_grid = gdf.to_crs(grid.crs)
    merged_grid = gpd.sjoin(gdf_grid[grid_filter], grid, how='left')
    grid_with_counts = aggregate_grid_counts(grid, merged_grid, grid_key="index_right")
    print("[OK] aggregate_grid_counts() 执行成功")
    print(f"     grid 计数列包含: {'total_fitness' in grid_with_counts.columns}")
    
    print("\n低覆盖 borough:")
    print(low_coverage[['NAME', 'total_venues_per_1000']].to_string(index=False))
    
    print("\nSport 类型差异统计:")
    print(sport_compare.to_string(index=False))
    
except Exception as e:
    errors.append(f"[ERROR] analysis.py 验证失败: {e}")
    import traceback
    traceback.print_exc()

print("\n[步骤 4] 验证 visualization.py - 报告图生成")
print("-" * 80)

try:
    from visualization import plot_sport_mosaic, plot_single_metric_with_legend, plot_grid_heatmap
    
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    
    boroughs = make_mock_boroughs()
    gdf = make_mock_sport_gdf()
    grid = make_mock_grid()
    
    filter_expr = gdf["leisure"].isin(["pitch", "fitness_centre"])
    merged = create_stable_borough_key(gdf, boroughs, filter_expr=filter_expr)
    dissolve = aggregate_by_borough_and_sport(merged)
    result = merge_aggregated_with_boroughs(boroughs, dissolve)
    metrics = prepare_borough_metrics(result, sport_types=["tennis", "soccer", "basketball", "fitness"])
    
    fig1, axs1 = plot_sport_mosaic(
        metrics,
        sports=["tennis", "soccer", "basketball", "fitness"],
        per_scale=1000,
        vmax=10.0
    )
    print("[OK] plot_sport_mosaic() 执行成功")
    plt.close(fig1)
    
    fig2, ax2 = plot_single_metric_with_legend(
        metrics,
        metric_col="total_venues_per_1000",
        title="Test Title",
        subtitle="Test Subtitle",
        vmax=10.0
    )
    print("[OK] plot_single_metric_with_legend() 执行成功")
    plt.close(fig2)
    
    grid_filter = (gdf["leisure"] == "pitch") & (gdf["sport"] == "tennis")
    gdf_grid = gdf.to_crs(grid.crs)
    merged_grid = gpd.sjoin(gdf_grid[grid_filter], grid, how='left')
    grid_with_counts = aggregate_grid_counts(grid, merged_grid, grid_key="index_right")
    
    fig3, ax3 = plot_grid_heatmap(grid_with_counts, value_col="total_fitness")
    print("[OK] plot_grid_heatmap() 执行成功")
    plt.close(fig3)
    
except Exception as e:
    errors.append(f"[ERROR] visualization.py 验证失败: {e}")
    import traceback
    traceback.print_exc()

print("\n[步骤 5] 从 notebook 抽取分析 cell 执行")
print("-" * 80)

try:
    NOTEBOOK_PATH = os.path.join(PROJECT_ROOT, 'sport-pitches-london.ipynb')
    with open(NOTEBOOK_PATH, 'r', encoding='utf-8') as f:
        notebook = json.load(f)
    
    config_cells = []
    import_cells = []
    analysis_cells = []
    visualization_cells = []
    
    for cell in notebook.get('cells', []):
        if cell.get('cell_type') != 'code':
            continue
        source = ''.join(cell.get('source', []))
        
        if 'import os' in source and 'configparser' in source:
            config_cells.append(('基础导入', source))
        elif 'from aggregation import' in source or 'from metrics import' in source:
            import_cells.append(('模块导入', source))
        elif 'SPORTS_TO_ANALYZE' in source or 'PER_SCALE' in source:
            config_cells.append(('参数配置', source))
        elif 'create_stable_borough_key' in source or 'aggregate_by_borough_and_sport' in source:
            analysis_cells.append(('Borough 聚合', source))
        elif 'identify_low_coverage' in source or 'compare_sport_types' in source:
            analysis_cells.append(('统计分析', source))
        elif 'plot_sport_mosaic' in source or 'plot_single_metric_with_legend' in source:
            visualization_cells.append(('可视化', source))
    
    print(f"[INFO] 识别到的 cell 类型:")
    print(f"       配置/基础导入: {len(config_cells)}")
    print(f"       模块导入: {len(import_cells)}")
    print(f"       分析逻辑调用: {len(analysis_cells)}")
    print(f"       可视化调用: {len(visualization_cells)}")
    
    print("\n[验证] 分析逻辑 cell 内容（仅调用模块函数）:")
    for name, source in analysis_cells:
        lines = [l.strip() for l in source.split('\n') if l.strip()]
        print(f"\n  --- {name} ---")
        for line in lines[:5]:
            print(f"    {line}")
        if len(lines) > 5:
            print(f"    ... (共 {len(lines)} 行)")
    
    print("\n[检查] 内联复杂逻辑是否已移除:")
    all_analysis_source = ''.join([s for _, s in analysis_cells])
    checks = {
        '内联 borough_gss_code 逻辑': ('GSS_CODE_right' in all_analysis_source or 'Code_right' in all_analysis_source),
        '内联 groupby unstack': ('groupby' in all_analysis_source and 'unstack' in all_analysis_source),
        '内联 np.where': ('np.where' in all_analysis_source),
        '内联 sjoin': ('gpd.sjoin' in all_analysis_source and 'GSS_CODE' in all_analysis_source),
    }
    
    all_ok = True
    for check_name, has_inline in checks.items():
        if has_inline:
            print(f"  [WARNING] 发现 {check_name}")
            warnings.append(f"[WARNING] 分析 cell 中仍有 {check_name}")
            all_ok = False
        else:
            print(f"  [OK] 未发现 {check_name}")
    
    if all_ok:
        print("\n  [OK] 分析 cell 仅调用模块函数，不包含复杂内联逻辑")
    
except Exception as e:
    errors.append(f"[ERROR] notebook cell 抽取验证失败: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 80)
print("  独立验证结果汇总")
print("=" * 80)

print(f"\n错误 ({len(errors)}):")
if errors:
    for e in errors:
        print(f"  {e}")
else:
    print("  无")

print(f"\n警告 ({len(warnings)}):")
if warnings:
    for w in warnings:
        print(f"  {w}")
else:
    print("  无")

print("\n" + "=" * 80)
if errors:
    print("  ❌ 独立验证失败")
    sys.exit(1)
else:
    print("  ✅ 独立验证通过")
    sys.exit(0)
print("=" * 80)
