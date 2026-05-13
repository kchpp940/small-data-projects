#!/usr/bin/env python
"""
验证从 notebook JSON 抽取的趋势分析 cells 中，所有原子函数都能实际执行：
- filter_boroughs
- calculate_trend_changes
- sort_by_change
- generate_insights
- plot_trend_linechart
- plot_small_multiples
"""

import os
import sys
import json
import matplotlib.pyplot as plt

plt.rcParams['figure.max_open_warning'] = 50

script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)

import pandas as pd
import numpy as np

print("=" * 80)
print("验证：从 notebook JSON 抽取 cells，实际执行所有原子函数")
print("=" * 80)
print(f"脚本目录: {script_dir}")
print()

notebook_path = os.path.join(script_dir, "london_cycling_rates_exploration.ipynb")

with open(notebook_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

trend_cells = []
for cell in nb['cells']:
    cell_id = cell.get('id', '')
    if isinstance(cell_id, str) and 'trend-analysis' in cell_id and cell['cell_type'] == 'code':
        trend_cells.append(cell)

print(f"在 notebook 中找到 {len(trend_cells)} 个 trend analysis code cells")
print()

cell_names = {
    'trend-analysis-2': '导入 trend_analysis 模块',
    'trend-analysis-3': '加载数据并检查可用年份',
    'trend-analysis-4': '生成 trend_data',
    'trend-analysis-5': '显示增长/下降 boroughs',
    'trend-analysis-6': '绘制趋势折线图',
    'trend-analysis-7': '绘制小多重图',
    'trend-analysis-8': '生成洞察',
    'trend-analysis-10': '验证所有 (Purpose, Frequency) 组合'
}

local_ns = {
    'os': os,
    'sys': sys,
    'pd': pd,
    'np': np,
    'plt': plt,
    '__name__': '__main__'
}
local_ns['notebook_dir'] = script_dir

print("=" * 80)
print("步骤 1：执行所有 notebook cells（验证原有流程）")
print("=" * 80)
print()

all_passed = True

for cell in trend_cells:
    cell_id = cell.get('id', '')
    cell_name = cell_names.get(cell_id, cell_id)
    cell_source = ''.join(cell['source'])
    
    print(f"[执行] {cell_name} (cell_id: {cell_id})")
    
    try:
        exec(compile(cell_source, f'<notebook cell {cell_id}>', 'exec'), local_ns, local_ns)
        print(f"  ✓ PASS")
    except Exception as e:
        print(f"  ✗ FAIL: {e}")
        all_passed = False
    print()

print("=" * 80)
print("步骤 2：单独验证所有原子函数（直接调用）")
print("=" * 80)
print()

from trend_analysis import (
    get_available_years, filter_boroughs, calculate_trend_changes,
    sort_by_change, generate_insights, plot_trend_linechart, plot_small_multiples,
    get_growing_declining, ONS_CODES_BOROUGHS
)

csv_path = os.path.join(script_dir, 'cycling_rates_london_cleaned_2016-2021.csv')
df = pd.read_csv(csv_path)

purpose = 'Any'
frequency = 'At least once per month'

print(f"测试条件: Purpose='{purpose}', Frequency='{frequency}'")
print()

print("1. 测试 get_available_years() - 年份识别")
print("-" * 60)
years = get_available_years(df)
print(f"   返回: {years}")
print(f"   类型: {type(years)}")
assert isinstance(years, list), "应该返回 list"
assert all(isinstance(y, int) for y in years), "所有元素应该是 int"
assert 2016 in years and 2021 in years, "应该包含 2016-2021"
print("   ✓ PASS")
print()

print("2. 测试 filter_boroughs() - Borough 过滤")
print("-" * 60)
filtered = filter_boroughs(df, purpose=purpose, frequency=frequency)
print(f"   原始行数: {len(df)}")
print(f"   过滤后行数: {len(filtered)}")
print(f"   期望 borough 数: {len(ONS_CODES_BOROUGHS)}")
assert len(filtered) == len(ONS_CODES_BOROUGHS), f"应该返回 {len(ONS_CODES_BOROUGHS)} 个 borough"
assert purpose in filtered['Purpose'].unique(), "应该包含正确的 Purpose"
assert frequency in filtered['Frequency'].unique(), "应该包含正确的 Frequency"
print("   ✓ PASS")
print()

print("3. 测试 calculate_trend_changes() - 趋势计算")
print("-" * 60)
with_changes = calculate_trend_changes(filtered, years)
print(f"   新增列: trend_change_pp, trend_change_pct")
print(f"   trend_change_pp 列存在: {'trend_change_pp' in with_changes.columns}")
print(f"   trend_change_pct 列存在: {'trend_change_pct' in with_changes.columns}")
print(f"   trend_change_pp NaN 数量: {with_changes['trend_change_pp'].isna().sum()}")
print(f"   trend_change_pct NaN 数量: {with_changes['trend_change_pct'].isna().sum()}")
assert 'trend_change_pp' in with_changes.columns, "应该有 trend_change_pp 列"
assert 'trend_change_pct' in with_changes.columns, "应该有 trend_change_pct 列"
assert with_changes['trend_change_pp'].isna().sum() == 0, "trend_change_pp 不应该有 NaN"
print("   ✓ PASS")
print()

print("4. 测试 sort_by_change() - 增长/下降排序")
print("-" * 60)
sorted_desc = sort_by_change(with_changes, ascending=False)
sorted_asc = sort_by_change(with_changes, ascending=True)
print(f"   降序排列 - 前 3 名 (增长最多):")
for i in range(3):
    row = sorted_desc.iloc[i]
    print(f"     {i+1}. {row['Area name']}: {row['trend_change_pp']:+.2f}pp")
print(f"   升序排列 - 前 3 名 (下降最多):")
for i in range(3):
    row = sorted_asc.iloc[i]
    print(f"     {i+1}. {row['Area name']}: {row['trend_change_pp']:+.2f}pp")
assert sorted_desc['trend_change_pp'].is_monotonic_decreasing, "降序应该是单调递减"
assert sorted_asc['trend_change_pp'].is_monotonic_increasing, "升序应该是单调递增"
print("   ✓ PASS")
print()

print("5. 测试 generate_insights() - 洞察文本生成")
print("-" * 60)
insights = generate_insights(sorted_desc, years)
print(f"   生成洞察数量: {len(insights)}")
for i, insight in enumerate(insights, 1):
    preview = insight[:70] + '...' if len(insight) > 70 else insight
    print(f"   {i}. {preview}")
assert len(insights) >= 5, "应该至少生成 5 条洞察"
assert any('2022' in insight for insight in insights), "应该包含 2022 数据说明"
print("   ✓ PASS")
print()

print("6. 测试 plot_trend_linechart() - 图表绘制")
print("-" * 60)
growing, declining = get_growing_declining(sorted_desc, top_n=3)
fig_line = plot_trend_linechart(sorted_desc, years, growing, declining, figsize=(12, 6))
print(f"   返回对象类型: {type(fig_line)}")
print(f"   是否是 Figure: {hasattr(fig_line, 'get_axes')}")
print(f"   axes 数量: {len(fig_line.get_axes()) if fig_line else 'N/A'}")
assert fig_line is not None, "应该返回 Figure 对象"
assert hasattr(fig_line, 'get_axes'), "应该是 matplotlib Figure"
plt.close(fig_line)
print("   ✓ PASS")
print()

print("7. 测试 plot_small_multiples() - 图表绘制")
print("-" * 60)
fig_multi = plot_small_multiples(sorted_desc, years, figsize=(16, 10), n_cols=7)
print(f"   返回对象类型: {type(fig_multi)}")
print(f"   是否是 Figure: {hasattr(fig_multi, 'get_axes')}")
print(f"   axes 数量: {len(fig_multi.get_axes()) if fig_multi else 'N/A'}")
assert fig_multi is not None, "应该返回 Figure 对象"
assert hasattr(fig_multi, 'get_axes'), "应该是 matplotlib Figure"
plt.close(fig_multi)
print("   ✓ PASS")
print()

print("=" * 80)
print("步骤 3：验证原子函数可以组合使用（替代 prepare_trend_data）")
print("=" * 80)
print()

print("组合调用：filter_boroughs -> calculate_trend_changes -> sort_by_change")
print("-" * 60)
data1 = filter_boroughs(df, purpose='Travel', frequency='At least once per week')
data1 = calculate_trend_changes(data1, years)
data1 = sort_by_change(data1, ascending=False)

print(f"   使用原子函数组合 - Borough 数量: {len(data1)}")
print(f"   增长最多: {data1.iloc[0]['Area name']} ({data1.iloc[0]['trend_change_pp']:+.2f}pp)")
print(f"   下降最多: {data1.iloc[-1]['Area name']} ({data1.iloc[-1]['trend_change_pp']:+.2f}pp)")

from trend_analysis import prepare_trend_data
data2, _ = prepare_trend_data(df, purpose='Travel', frequency='At least once per week')

print(f"   使用高层接口 - Borough 数量: {len(data2)}")
print(f"   增长最多: {data2.iloc[0]['Area name']} ({data2.iloc[0]['trend_change_pp']:+.2f}pp)")
print(f"   下降最多: {data2.iloc[-1]['Area name']} ({data2.iloc[-1]['trend_change_pp']:+.2f}pp)")

assert list(data1['Area name']) == list(data2['Area name']), "排序顺序应该相同"
assert list(data1['trend_change_pp']) == list(data2['trend_change_pp']), "结果应该相同"
print()
print("   ✓ 原子函数组合结果与高层接口完全一致！")
print()

print("=" * 80)
print("总结")
print("=" * 80)
print()

if all_passed:
    print("✓ 所有 notebook cells 执行成功")
else:
    print("✗ 部分 notebook cells 执行失败")

print("✓ get_available_years() - 年份识别")
print("✓ filter_boroughs() - Borough 过滤")
print("✓ calculate_trend_changes() - 趋势计算")
print("✓ sort_by_change() - 增长/下降排序")
print("✓ generate_insights() - 洞察文本生成")
print("✓ plot_trend_linechart() - 图表绘制")
print("✓ plot_small_multiples() - 图表绘制")
print("✓ 原子函数组合结果 = 高层接口结果")
print()
print("=" * 80)
print("所有原子函数验证通过！")
print("=" * 80)
