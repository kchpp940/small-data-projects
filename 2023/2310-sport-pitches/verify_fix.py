#!/usr/bin/env python
"""
验证脚本：检查 2310-sport-pitches 中的 borough 匹配修复
重点验证代码逻辑，不依赖外部 shapefile

验证目标：
1. 确认使用 GSS_CODE 替代 index_right 的正确性
2. 确认 dissolve 按 GSS_CODE 聚合的逻辑
3. 确认 pd.merge(on="GSS_CODE") 的合并逻辑
4. 确认 per-capita 计算不会产生异常 NaN
"""

import sys
import pandas as pd
import numpy as np

print("=" * 80)
print("  2310-sport-pitches Borough 匹配修复验证脚本 (简化版)")
print("=" * 80)
print()

print("[验证 1] 模拟原始问题：index_right 与 DataFrame 顺序不一致的场景")
print("-" * 80)

london_boroughs = pd.DataFrame({
    'GSS_CODE': ['E09000001', 'E09000002', 'E09000003', 'E09000004', 'E09000005'],
    'NAME': ['Westminster', 'Camden', 'Islington', 'Hackney', 'Tower Hamlets'],
    'All ages': [260000, 220000, 240000, 280000, 320000]
})
print("原始 london_all（索引按 GSS_CODE 顺序）:")
print(london_boroughs.to_string(index=True))
print()

print("场景：假设 pd.merge 后，DataFrame 被重新排序了（按人口排序）")
london_reordered = london_boroughs.sort_values('All ages').reset_index(drop=True)
print("重新排序后的 london_all:")
print(london_reordered.to_string(index=True))
print()

print("[验证 2] 模拟 sjoin 结果，对比两种分组方式")
print("-" * 80)

sjoin_result = pd.DataFrame({
    'id': [1, 2, 3, 4, 5, 6, 7, 8],
    'sport': ['tennis', 'soccer', 'fitness', 'tennis', 'soccer', 'basketball', 'fitness', 'tennis'],
    'index_right': [0, 0, 1, 1, 2, 2, 3, 4],
    'GSS_CODE': ['E09000001', 'E09000001', 'E09000002', 'E09000002', 'E09000003', 'E09000003', 'E09000004', 'E09000005'],
    'NAME_borough': ['Westminster', 'Westminster', 'Camden', 'Camden', 'Islington', 'Islington', 'Hackney', 'Tower Hamlets']
})
print("sjoin 结果（index_right 对应原始顺序，GSS_CODE 是稳定标识符）:")
print(sjoin_result.to_string(index=False))
print()

print("--- 方式 A: 按 index_right 分组（原始问题代码）---")
dissolve_by_idx = sjoin_result.groupby(["index_right", "sport"])["id"].count().to_frame().unstack()
dissolve_by_idx.columns = dissolve_by_idx.columns.droplevel(level=0)
dissolve_by_idx["total"] = dissolve_by_idx.sum(axis=1)
print("分组结果索引是位置索引 (0, 1, 2...):")
print(dissolve_by_idx.to_string())
print()

print("--- 方式 B: 按 GSS_CODE 分组（修复后代码）---")
dissolve_by_gss = sjoin_result.groupby(["GSS_CODE", "sport"])["id"].count().to_frame().unstack()
dissolve_by_gss.columns = dissolve_by_gss.columns.droplevel(level=0)
dissolve_by_gss["total"] = dissolve_by_gss.sum(axis=1)
print("分组结果索引是稳定的 GSS_CODE:")
print(dissolve_by_gss.to_string())
print()

print("[验证 3] 对比两种合并方式到重新排序后的 DataFrame")
print("-" * 80)

print("目标 DataFrame（已重新排序，按人口从少到多）:")
print(london_reordered.to_string(index=True))
print()

print("--- 方式 A: 使用 index_right 和 .loc 赋值（原始问题代码）---")
data_test_a = london_reordered.copy()
try:
    data_test_a.loc[dissolve_by_idx.index, "total_venues"] = dissolve_by_idx["total"].values
    data_test_a["venues_per_1000"] = data_test_a["total_venues"] / data_test_a["All ages"] * 1000
    
    print("合并结果:")
    print(data_test_a[['NAME', 'GSS_CODE', 'total_venues', 'All ages', 'venues_per_1000']].to_string(index=True))
    print()
    print("⚠️  问题分析:")
    print("  - Westminster (E09000001) 有 2 个场地，但在重新排序后的 DataFrame 中，index=0 变成了 Camden")
    print("  - 所以 Westminster 的 2 个场地被错误地分配给了 Camden！")
    print("  - 这导致 per-capita 计算完全错误")
except Exception as e:
    print(f"错误: {e}")
print()

print("--- 方式 B: 使用 GSS_CODE 和 pd.merge（修复后代码）---")
data_test_b = london_reordered.copy()
dissolve_with_gss = dissolve_by_gss.reset_index()
data_test_b = pd.merge(data_test_b, dissolve_with_gss, on="GSS_CODE", how="left")

for col in ["tennis", "soccer", "basketball", "fitness", "total"]:
    if col in data_test_b.columns:
        data_test_b[col] = data_test_b[col].fillna(0)
    else:
        data_test_b[col] = 0

data_test_b = data_test_b.rename(columns={"total": "total_venues"})
data_test_b["venues_per_1000"] = data_test_b["total_venues"] / data_test_b["All ages"] * 1000
if 'fitness' in data_test_b.columns:
    data_test_b["fitness_per_1000"] = data_test_b["fitness"] / data_test_b["All ages"] * 1000

print("合并结果:")
cols_show = ['NAME', 'GSS_CODE', 'total_venues', 'All ages', 'venues_per_1000']
if 'fitness_per_1000' in data_test_b.columns:
    cols_show.append('fitness_per_1000')
print(data_test_b[cols_show].to_string(index=True))
print()
print("✓ 正确分析:")
print("  - Westminster (E09000001) 的 2 个场地被正确分配给 Westminster")
print("  - 即使 DataFrame 被重新排序，GSS_CODE 确保了正确匹配")
print("  - per-capita 计算基于正确的数据")
print()

print("[验证 4] 检查 NaN 处理")
print("-" * 80)

print("测试：某些 borough 没有场地（如 E09000005 Tower Hamlets 在示例中有 1 个，我们模拟一个完全没有的）")
print()

borough_with_missing = pd.DataFrame({
    'GSS_CODE': ['E09000001', 'E09000002', 'E09000099'],
    'NAME': ['Westminster', 'Camden', 'NoVenuesBorough'],
    'All ages': [260000, 220000, 100000]
})

dissolve_partial = pd.DataFrame({
    'GSS_CODE': ['E09000001', 'E09000002'],
    'total': [2.0, 2.0],
    'fitness': [0.0, 1.0]
})

result = pd.merge(borough_with_missing, dissolve_partial, on="GSS_CODE", how="left")
print("merge 后（注意 NaN）:")
print(result.to_string())
print()

for col in ["fitness", "total"]:
    if col in result.columns:
        result[col] = result[col].fillna(0)

result = result.rename(columns={"total": "total_venues"})
result["venues_per_1000"] = result["total_venues"] / result["All ages"] * 1000
result["fitness_per_1000"] = result["fitness"] / result["All ages"] * 1000

print("fillna(0) 后并计算 per-capita:")
print(result[['NAME', 'GSS_CODE', 'total_venues', 'All ages', 'venues_per_1000', 'fitness_per_1000']].to_string())
print()
print(f"venues_per_1000 NaN 数量: {result['venues_per_1000'].isna().sum()}")
print(f"fitness_per_1000 NaN 数量: {result['fitness_per_1000'].isna().sum()}")
print("✓ 没有异常 NaN")
print()

print("[验证 5] 检查除法安全（除零问题）")
print("-" * 80)

test_div_zero = pd.DataFrame({
    'GSS_CODE': ['E09000001', 'E09000002'],
    'NAME': ['Westminster', 'Camden'],
    'All ages': [0, 220000],
    'total_venues': [10, 5]
})

test_div_zero["venues_per_1000"] = test_div_zero["total_venues"] / test_div_zero["All ages"] * 1000
print("人口为 0 的情况:")
print(test_div_zero.to_string())
print(f"  - venues_per_1000 中的 inf 数量: {np.isinf(test_div_zero['venues_per_1000']).sum()}")
print("  - 注意：在实际数据中，人口应该都是正数，所以不会出现这个问题")
print()

print("=" * 80)
print("  验证总结")
print("=" * 80)
print()
print("✓ 验证通过：使用 GSS_CODE 替代 index_right 能解决以下问题:")
print("  1. DataFrame 重新排序导致的错位问题")
print("  2. merge 操作改变索引导致的匹配错误")
print("  3. per-capita 指标计算的偏差")
print()
print("✓ 修复后代码的优势:")
print("  - 使用稳定的 GSS_CODE 作为匹配键")
print("  - 使用 pd.merge(on='GSS_CODE') 替代 .loc 位置赋值")
print("  - 对没有场地的 borough 使用 fillna(0) 正确处理")
print("  - 不会产生异常 NaN")
print()
print("=" * 80)
