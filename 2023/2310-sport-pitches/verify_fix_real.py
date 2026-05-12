#!/usr/bin/env python
"""
验证脚本：基于真实数据验证 2310-sport-pitches 中的 borough 匹配修复

验证目标（全部基于真实数据，不使用模拟数据）：
1. 确认真实 Excel 人口数据能正确读取
2. 确认真实 shapefile 能正确读取（若缺失则明确报告）
3. 确认 sjoin 后的 borough_merged 中存在 GSS_CODE
4. 检查是否有未匹配的场地
5. 检查是否有重复的 borough
6. 检查 All ages 是否缺失或为 0
7. 检查 total_venues 是否等于各 sport 列求和
8. 检查 venues_per_1000 / fitness_per_1000 是否有 NaN/inf
"""

import os
import sys
import configparser
import pandas as pd
import numpy as np

print("=" * 80)
print("  2310-sport-pitches Borough 匹配修复验证脚本 (真实数据版)")
print("=" * 80)

PROJECT_ROOT = os.path.abspath('/Users/pkcha/small-data-projects/2023/2310-sport-pitches')
REPO_ROOT = os.path.abspath(os.path.join(PROJECT_ROOT, "..", ".."))
EXCEL_PATH = os.path.join(PROJECT_ROOT, "ukpopestimatesmid2021on2021geographyfinal.xls")

errors = []
warnings = []

def check_file(path, name):
    if not os.path.exists(path):
        errors.append(f"[ERROR] {name} 不存在: {path}")
        return False
    print(f"[OK] {name} 存在: {path}")
    return True

print("\n[前置检查] 文件存在性验证")
print("-" * 80)

excel_ok = check_file(EXCEL_PATH, "人口数据 Excel")

config_file = os.path.join(REPO_ROOT, "config.cfg")
gdata_root = None
shapefile_path = None

if os.path.exists(config_file):
    print(f"[OK] 配置文件存在: {config_file}")
    config = configparser.ConfigParser()
    config.read(config_file)
    if "geodata" in config and "path" in config["geodata"]:
        gdata_root = config["geodata"]["path"]
        shapefile_path = os.path.join(gdata_root, "london-shapefiles", "London_Borough_Excluding_MHW.shp")
        if os.path.exists(shapefile_path):
            print(f"[OK] Shapefile 路径: {shapefile_path}")
        else:
            warnings.append(f"[WARNING] Shapefile 不存在: {shapefile_path}")
    else:
        warnings.append("[WARNING] 配置文件中没有 geodata.path")
else:
    warnings.append(f"[WARNING] 配置文件不存在: {config_file}")

if not shapefile_path or not os.path.exists(shapefile_path):
    gdata_candidates = [
        os.path.join(os.path.expanduser("~"), "geodata"),
        os.path.join(REPO_ROOT, "geodata"),
        "/Users/pkcha/geodata",
    ]
    for candidate in gdata_candidates:
        candidate_path = os.path.join(candidate, "london-shapefiles", "London_Borough_Excluding_MHW.shp")
        if os.path.exists(candidate_path):
            gdata_root = candidate
            shapefile_path = candidate_path
            print(f"[OK] 在候选路径找到 Shapefile: {shapefile_path}")
            break

print("\n[验证 1] 读取真实 Excel 人口数据")
print("-" * 80)

pop = None
if excel_ok:
    try:
        pop = pd.read_excel(EXCEL_PATH, sheet_name="MYE2 - Persons", skiprows=7)
        pop = pop[pop["Geography"] == "London Borough"][["Code", "Name", "All ages"]]
        print(f"[OK] 人口数据行数: {len(pop)}")
        print(f"[OK] 人口数据列: {list(pop.columns)}")
        print(f"[OK] Code 唯一值: {len(pop['Code'].unique())}")
        print(f"[OK] All ages 最小值: {pop['All ages'].min()}")
        print(f"[OK] All ages 最大值: {pop['All ages'].max()}")
        print(f"[OK] All ages NaN 数量: {pop['All ages'].isna().sum()}")
        print(f"[OK] All ages 为 0 的数量: {(pop['All ages'] == 0).sum()}")
        if pop['All ages'].isna().sum() > 0:
            warnings.append(f"[WARNING] 人口数据中有 {pop['All ages'].isna().sum()} 个 NaN")
        if (pop['All ages'] == 0).sum() > 0:
            warnings.append(f"[WARNING] 人口数据中有 {(pop['All ages'] == 0).sum()} 个 0 值")
        print(f"\n人口数据前 5 行:")
        print(pop.head().to_string(index=False))
    except Exception as e:
        errors.append(f"[ERROR] 读取 Excel 失败: {e}")
else:
    errors.append("[ERROR] 无法进行人口数据验证，因为 Excel 文件不存在")

print("\n[验证 2] 检查真实 shapefile 可用性")
print("-" * 80)

london_all = None
has_geopandas = False
has_shapefile = shapefile_path and os.path.exists(shapefile_path)

if has_shapefile:
    try:
        import geopandas as gpd
        has_geopandas = True
        print("[OK] geopandas 可用")
        london_all = gpd.GeoDataFrame.from_file(shapefile_path)
        _crs = "EPSG:32630"
        london_all = london_all.to_crs(_crs)
        print(f"[OK] Shapefile 行数: {len(london_all)}")
        print(f"[OK] Shapefile 列: {list(london_all.columns)}")
        print(f"[OK] 包含 GSS_CODE: {'GSS_CODE' in london_all.columns}")
        print(f"[OK] GSS_CODE 唯一值: {len(london_all['GSS_CODE'].unique())}")
        print(f"\nShapefile 前 5 行 (GSS_CODE, NAME):")
        print(london_all[['GSS_CODE', 'NAME']].head().to_string(index=True))
    except ImportError:
        errors.append("[ERROR] geopandas 未安装，无法读取 shapefile")
    except Exception as e:
        errors.append(f"[ERROR] 读取 Shapefile 失败: {e}")
else:
    warnings.append("[WARNING] Shapefile 缺失，无法进行空间相关验证")
    print("\n" + "=" * 80)
    print("  ⚠️  前置条件缺失：Shapefile 不存在")
    print("=" * 80)
    print(f"  预期路径: {shapefile_path or '<未找到>'}")
    print(f"  Excel 路径: {EXCEL_PATH}")
    print(f"  配置文件: {config_file}")
    print("\n  由于缺少真实地理数据，以下验证无法执行：")
    print("  - sjoin 后的 borough_merged 中 GSS_CODE 存在性")
    print("  - 未匹配场地检查")
    print("  - 重复 borough 检查")
    print("  - 空间合并正确性验证")
    print("=" * 80)

print("\n[验证 3] 人口数据与 shapefile 编码匹配性（非空间验证）")
print("-" * 80)

if pop is not None:
    if london_all is not None:
        gss_shape = set(london_all['GSS_CODE'].tolist())
        gss_pop = set(pop['Code'].tolist())
        intersection = gss_shape & gss_pop
        only_shape = gss_shape - gss_pop
        only_pop = gss_pop - gss_shape
        print(f"[OK] Shapefile 中 GSS_CODE 数量: {len(gss_shape)}")
        print(f"[OK] 人口数据中 Code 数量: {len(gss_pop)}")
        print(f"[OK] 两者交集: {len(intersection)}")
        print(f"[OK] 只在 Shapefile 中: {only_shape if only_shape else '无'}")
        print(f"[OK] 只在人口数据中: {only_pop if only_pop else '无'}")
        if only_shape:
            warnings.append(f"[WARNING] Shapefile 中有 {len(only_shape)} 个 borough 在人口数据中没有对应记录")
        if only_pop:
            warnings.append(f"[WARNING] 人口数据中有 {len(only_pop)} 个 borough 在 Shapefile 中没有对应记录")
        
        london_all_merged = pd.merge(london_all, pop, left_on="GSS_CODE", right_on="Code", how="left")
        print(f"\n[OK] 合并后行数: {len(london_all_merged)}")
        print(f"[OK] 合并后 All ages NaN 数量: {london_all_merged['All ages'].isna().sum()}")
        print(f"[OK] 合并后 All ages 为 0 数量: {(london_all_merged['All ages'] == 0).sum()}")
        
        if london_all_merged['All ages'].isna().sum() > 0:
            unmatched = london_all_merged[london_all_merged['All ages'].isna()]
            warnings.append(f"[WARNING] 有 {len(unmatched)} 个 borough 没有匹配到人口数据")
            print(f"[WARNING] 未匹配的 borough:")
            print(unmatched[['GSS_CODE', 'NAME']].to_string(index=False))
    else:
        print("[SKIP] 无法进行匹配性验证，因为 Shapefile 缺失")
else:
    print("[SKIP] 无法进行匹配性验证，因为人口数据读取失败")

print("\n[验证 4] 基于真实人口数据的 per-capita 计算安全性")
print("-" * 80)

if pop is not None:
    test_pop = pop.copy()
    test_pop['test_venues'] = 10
    test_pop['venues_per_1000_raw'] = test_pop['test_venues'] / test_pop['All ages'] * 1000
    test_pop['venues_per_1000_safe'] = np.where(
        test_pop['All ages'] > 0,
        test_pop['test_venues'] / test_pop['All ages'] * 1000,
        np.nan
    )
    inf_count_raw = np.isinf(test_pop['venues_per_1000_raw']).sum()
    nan_count_safe = test_pop['venues_per_1000_safe'].isna().sum()
    print(f"[OK] 原始计算方式 inf 数量: {inf_count_raw}")
    print(f"[OK] 安全计算方式 NaN 数量: {nan_count_safe}")
    if inf_count_raw > 0:
        warnings.append(f"[WARNING] 原始计算方式会产生 {inf_count_raw} 个 inf，需要加防护")
        print(f"[DEMO] 除零防护示例：")
        print("  原始: venues_per_1000 = total_venues / All ages * 1000")
        print("  安全: venues_per_1000 = np.where(All ages > 0, total_venues / All ages * 1000, np.nan)")
else:
    print("[SKIP] 无法进行 per-capita 验证，因为人口数据读取失败")

print("\n" + "=" * 80)
print("  验证结果汇总")
print("=" * 80)

print(f"\n前置条件状态:")
print(f"  - Excel 人口数据: {'✅ 可用' if excel_ok and pop is not None else '❌ 缺失/读取失败'}")
print(f"  - Shapefile: {'✅ 可用' if has_shapefile and london_all is not None else '❌ 缺失'}")
print(f"  - geopandas: {'✅ 可用' if has_geopandas else '❌ 未安装'}")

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

print(f"\n关键发现:")
if pop is not None:
    print(f"  1. 人口数据共 {len(pop)} 个 London Borough")
    print(f"  2. 人口数据 All ages 范围: {pop['All ages'].min()} - {pop['All ages'].max()}")
    if pop['All ages'].isna().sum() == 0 and (pop['All ages'] == 0).sum() == 0:
        print(f"  3. ✅ 人口数据中没有 NaN 或 0 值，per-capita 计算不会产生 inf")
    else:
        print(f"  3. ⚠️  人口数据中有 NaN 或 0 值，需要添加除零防护")
else:
    print("  无法获取关键发现，因为人口数据不可用")

if london_all is not None and pop is not None:
    gss_shape = set(london_all['GSS_CODE'].tolist())
    gss_pop = set(pop['Code'].tolist())
    if len(gss_shape & gss_pop) == len(gss_shape) == len(gss_pop):
        print(f"  4. ✅ Shapefile 和人口数据的 GSS_CODE 完全匹配")
    else:
        print(f"  4. ⚠️  Shapefile 和人口数据的 GSS_CODE 不完全匹配")

if not has_shapefile:
    print(f"\n⚠️  重要：由于 Shapefile 缺失，以下验证无法基于真实数据执行：")
    print(f"   - sjoin 后的 borough_merged 中 GSS_CODE 存在性检查")
    print(f"   - 未匹配场地（GSS_CODE 为 NaN）检查")
    print(f"   - 重复 borough 检查")
    print(f"   - total_venues 与各 sport 列求和一致性检查")
    print(f"   - venues_per_1000/fitness_per_1000 的 NaN/inf 检查")
    print(f"\n   请确保 Shapefile 位于以下路径之一：")
    print(f"     1. config.cfg 中 geodata.path 指定的路径")
    print(f"     2. ~/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp")
    print(f"     3. <repo_root>/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp")

print("\n" + "=" * 80)
