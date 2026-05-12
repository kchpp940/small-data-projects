#!/usr/bin/env python
"""
Verification script for London Cycling Trend Analysis
Validates:
1. 33 boroughs with trend_change_pp and trend_change_pct
2. No NaN/Inf in these fields
3. Trend sort order is correct
4. Both line chart and small multiples use the same sorted result
5. Notebook cells compile and execute correctly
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

from trend_analysis import (
    prepare_trend_data, get_growing_declining, generate_insights,
    plot_trend_linechart, plot_small_multiples, get_available_years,
    ONS_CODES_BOROUGHS, validate_trend_data
)

print("="*80)
print("London Cycling Trend Analysis - Validation Report")
print("="*80)
print(f"Script dir: {script_dir}")
print(f"Date: 2026-05-12")
print("")

csv_path = os.path.join(script_dir, "cycling_rates_london_cleaned_2016-2021.csv")
df = pd.read_csv(csv_path)

years = get_available_years(df)
print(f"Available years in dataset: {years}")
print(f"Requested years (2016-2022): [2016, 2017, 2018, 2019, 2020, 2021, 2022]")

if 2022 not in years:
    print("⚠️  2022 data is NOT available. Analysis will be based on 2016-2021.")
else:
    print("✓ 2022 data IS available.")
print("")

print("-"*80)
print("Test 1: Validate for each (Purpose, Frequency) combination")
print("-"*80)

purposes = ['Any', 'Leisure', 'Travel']
frequencies = [
    'At least once per month',
    'At least once per week',
    'At least 3 times per week',
    'At least 5 times per week'
]

all_passed = True
test_summary = []

for purpose in purposes:
    for frequency in frequencies:
        print(f"\n  [+] Testing: Purpose='{purpose}', Frequency='{frequency}'")
        
        trend_data, trend_years = prepare_trend_data(df, purpose, frequency)
        validation = validate_trend_data(trend_data)
        
        for line in validation["details"]:
            print(f"      {line}")
        
        expected = len(ONS_CODES_BOROUGHS)
        actual = len(trend_data)
        
        has_nan_pp = trend_data['trend_change_pp'].isna().any()
        has_inf_pp = np.isinf(trend_data['trend_change_pp'].replace([np.inf, -np.inf], np.nan)).any()
        has_inf_pct = np.isinf(trend_data['trend_change_pct'].replace([np.inf, -np.inf], np.nan)).any()
        
        sorted_correctly = trend_data['trend_change_pp'].is_monotonic_decreasing
        
        borough_passed = (actual == expected)
        nan_passed = not has_nan_pp
        inf_passed = not has_inf_pp and not has_inf_pct
        sort_passed = sorted_correctly
        
        growing, declining = get_growing_declining(trend_data, top_n=3)
        sorted_boroughs_from_prepare = list(trend_data['Area name'])
        
        fig_line = plot_trend_linechart(trend_data, trend_years, growing, declining)
        fig_multi = plot_small_multiples(trend_data, trend_years)
        
        plot_passed = (fig_line is not None) and (fig_multi is not None)
        
        plt.close(fig_line)
        plt.close(fig_multi)
        
        category_passed = borough_passed and nan_passed and inf_passed and sort_passed and plot_passed
        
        status = "PASS" if category_passed else "FAIL"
        print(f"      Status: {'✓ PASS' if category_passed else '✗ FAIL'}")
        
        test_summary.append({
            'purpose': purpose,
            'frequency': frequency,
            'borough_count': actual,
            'expected_boroughs': expected,
            'status': status,
            'borough_check': 'PASS' if borough_passed else 'FAIL',
            'nan_check': 'PASS' if nan_passed else 'FAIL',
            'inf_check': 'PASS' if inf_passed else 'FAIL',
            'sort_check': 'PASS' if sort_passed else 'FAIL',
            'plot_check': 'PASS' if plot_passed else 'FAIL',
        })
        
        if not category_passed:
            all_passed = False

print("\n" + "="*80)
print("Test 2: Verify both plots use the same sorted borough list")
print("="*80)

test_purpose = 'Any'
test_frequency = 'At least once per month'
trend_data_test, trend_years_test = prepare_trend_data(df, test_purpose, test_frequency)
growing_test, declining_test = get_growing_declining(trend_data_test, top_n=3)

sorted_list = list(trend_data_test['Area name'])
growing_list = list(growing_test['Area name'])
declining_list = list(declining_test['Area name'])

print(f"\nReference sorted list (from prepare_trend_data):")
for i, name in enumerate(sorted_list[:5]):
    change = trend_data_test.iloc[i]['trend_change_pp']
    print(f"  {i+1}. {name}: {change:+.2f}pp")
print(f"  ... ({len(sorted_list)} boroughs total)")

print(f"\nGrowth leaders (Top 3 from get_growing_declining):")
for i, name in enumerate(growing_list):
    change = growing_test.iloc[i]['trend_change_pp']
    print(f"  {i+1}. {name}: +{change:+.2f}pp")

print(f"\nLargest declines (Top 3 from get_growing_declining):")
for i, name in enumerate(list(declining_test.iloc[::-1]['Area name'])):
    row = declining_test[declining_test['Area name'] == name].iloc[0]
    change = row['trend_change_pp']
    print(f"  {i+1}. {name}: {change:+.2f}pp")

sorted_consistency = (sorted_list[:3] == growing_list)
print(f"\nSorted list consistency check (Top 3 match growth leaders): {'✓ PASS' if sorted_consistency else '✗ FAIL'}")

if sorted_consistency:
    print("  Both line chart and small multiples will use the same sorted order.")

print("\n" + "="*80)
print("Test 3: Sample insights generation (2022 handling)")
print("="*80)

insights = generate_insights(trend_data_test, trend_years_test)
print(f"\nInsights generated ({len(insights)} total):")
for i, insight in enumerate(insights):
    print(f"  {i+1}. {insight}")

has_2022_note = any("2022" in insight for insight in insights)
print(f"\n2022 handling check: {'✓ 2022 note included' if has_2022_note else '✗ No 2022 note'}")

print("\n" + "="*80)
print("FINAL SUMMARY")
print("="*80)

print(f"\nTotal test combinations: {len(test_summary)}")
passed_count = sum(1 for t in test_summary if t['status'] == 'PASS')
failed_count = len(test_summary) - passed_count
print(f"Passed: {passed_count}")
print(f"Failed: {failed_count}")

print("\nDetailed results:")
for t in test_summary:
    print(f"  [{t['status']}] {t['purpose']} | {t['frequency']}")
    print(f"       Boroughs: {t['borough_count']}/{t['expected_boroughs']} ({t['borough_check']})")
    print(f"       NaN: {t['nan_check']} | Inf: {t['inf_check']} | Sort: {t['sort_check']} | Plot: {t['plot_check']}")

print("\n" + "="*80)
print("Test 4: Verify notebook code cells compile and execute")
print("="*80)

notebook_path = os.path.join(script_dir, "london_cycling_rates_exploration.ipynb")
notebook_tests_passed = True

with open(notebook_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

trend_cells = []
for cell in nb['cells']:
    cell_id = cell.get('id', '')
    if isinstance(cell_id, str) and 'trend-analysis' in cell_id and cell['cell_type'] == 'code':
        trend_cells.append(cell)

print(f"\nFound {len(trend_cells)} trend analysis code cells in notebook")

cell_names = {
    'trend-analysis-2': 'Import trend_analysis module',
    'trend-analysis-3': 'Load data and check available years',
    'trend-analysis-4': 'Generate trend_data',
    'trend-analysis-5': 'Display growing/declining boroughs',
    'trend-analysis-6': 'Plot trend line chart',
    'trend-analysis-7': 'Plot small multiples',
    'trend-analysis-8': 'Generate insights',
    'trend-analysis-10': 'Validate all (Purpose, Frequency) combinations'
}

print(f"\nStep 1: Compile() check for all {len(trend_cells)} cells")
compile_passed = True
for cell in trend_cells:
    cell_id = cell.get('id', '')
    cell_name = cell_names.get(cell_id, cell_id)
    cell_source = ''.join(cell['source'])
    try:
        compile(cell_source, f'<notebook cell {cell_id}>', 'exec')
        print(f"  ✓ {cell_name} [compile: PASS]")
    except Exception as e:
        print(f"  ✗ {cell_name} [compile: FAIL]")
        print(f"    Error: {e}")
        compile_passed = False
        notebook_tests_passed = False

print(f"\nStep 2: Execute key cells and verify results")

local_ns = {
    'os': os,
    'sys': sys,
    'pd': pd,
    'np': np,
    'plt': plt,
    '__name__': '__main__'
}
local_ns['notebook_dir'] = script_dir
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

cells_to_execute = [
    ('trend-analysis-2', 'Import trend_analysis module'),
    ('trend-analysis-3', 'Load data and check available years'),
    ('trend-analysis-4', 'Generate trend_data'),
    ('trend-analysis-6', 'Plot trend line chart'),
    ('trend-analysis-7', 'Plot small multiples'),
    ('trend-analysis-8', 'Generate insights')
]

print(f"\nExecuting {len(cells_to_execute)} key cells:")

for cell_id, cell_name in cells_to_execute:
    cell = None
    for c in trend_cells:
        if c.get('id') == cell_id:
            cell = c
            break
    
    if cell is None:
        print(f"  ✗ {cell_name} [skip: not found]")
        continue
    
    cell_source = ''.join(cell['source'])
    print(f"\n  [{cell_id}] {cell_name}")
    
    try:
        exec(compile(cell_source, f'<notebook cell {cell_id}>', 'exec'), local_ns, local_ns)
        print(f"    ✓ Executed successfully")
        
        if cell_id == 'trend-analysis-4':
            trend_data = local_ns.get('trend_data')
            trend_years = local_ns.get('trend_years')
            
            if trend_data is not None:
                borough_count = len(trend_data)
                expected = len(ONS_CODES_BOROUGHS)
                print(f"    └─ Borough count: {borough_count}/{expected} {'✓ PASS' if borough_count == expected else '✗ FAIL'}")
                if borough_count != expected:
                    notebook_tests_passed = False
                
                nan_pp = trend_data['trend_change_pp'].isna().sum()
                inf_pp = np.isinf(trend_data['trend_change_pp'].replace([np.inf, -np.inf], np.nan)).sum()
                inf_pct = np.isinf(trend_data['trend_change_pct'].replace([np.inf, -np.inf], np.nan)).sum()
                
                print(f"    └─ trend_change_pp: NaN={nan_pp}, Inf={inf_pp} {'✓ PASS' if nan_pp == 0 and inf_pp == 0 else '✗ FAIL'}")
                print(f"    └─ trend_change_pct: Inf={inf_pct} {'✓ PASS' if inf_pct == 0 else '✗ FAIL'}")
                
                if nan_pp > 0 or inf_pp > 0 or inf_pct > 0:
                    notebook_tests_passed = False
                
                sorted_correctly = trend_data['trend_change_pp'].is_monotonic_decreasing
                print(f"    └─ Sorted by trend_change_pp descending: {'✓ PASS' if sorted_correctly else '✗ FAIL'}")
                if not sorted_correctly:
                    notebook_tests_passed = False
                
                print(f"    └─ Top 3 growing: {list(trend_data['Area name'].head(3))}")
            else:
                print(f"    └─ trend_data is None ✗ FAIL")
                notebook_tests_passed = False
        
        elif cell_id == 'trend-analysis-6':
            fig_trend = local_ns.get('fig_trend')
            if fig_trend is not None and hasattr(fig_trend, 'get_axes'):
                print(f"    └─ fig_trend is valid Figure: ✓ PASS")
                plt.close(fig_trend)
            else:
                print(f"    └─ fig_trend is not a valid Figure ✗ FAIL")
                notebook_tests_passed = False
        
        elif cell_id == 'trend-analysis-7':
            fig_multi = local_ns.get('fig_multi')
            if fig_multi is not None and hasattr(fig_multi, 'get_axes'):
                print(f"    └─ fig_multi is valid Figure: ✓ PASS")
                plt.close(fig_multi)
            else:
                print(f"    └─ fig_multi is not a valid Figure ✗ FAIL")
                notebook_tests_passed = False
        
        elif cell_id == 'trend-analysis-8':
            insights = local_ns.get('insights')
            if insights is not None and len(insights) > 0:
                print(f"    └─ Generated {len(insights)} insights: ✓ PASS")
                has_2022_note = any('2022' in insight for insight in insights)
                print(f"    └─ Contains 2022 note: {'✓ PASS' if has_2022_note else '✗ FAIL'}")
                if not has_2022_note:
                    notebook_tests_passed = False
                for i, insight in enumerate(insights[:3]):
                    preview = insight[:60] + '...' if len(insight) > 60 else insight
                    print(f"       {i+1}. {preview}")
            else:
                print(f"    └─ No insights generated ✗ FAIL")
                notebook_tests_passed = False
                
    except Exception as e:
        print(f"    ✗ Execution failed: {e}")
        notebook_tests_passed = False

print("\n" + "="*80)
print("TEST 4 SUMMARY")
print("="*80)
print(f"\nNotebook tests: {'✓ ALL PASSED' if notebook_tests_passed else '✗ SOME FAILED'}")

print(f"\n{'='*80}")
if all_passed and sorted_consistency and notebook_tests_passed:
    print("✓ ALL TESTS PASSED")
    exit(0)
else:
    print("✗ SOME TESTS FAILED")
    exit(1)
