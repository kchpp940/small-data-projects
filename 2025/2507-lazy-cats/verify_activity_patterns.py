#!/usr/bin/env python3
"""
Verification script for lazy-cats notebook activity pattern enhancements.
Verifies:
1. Original 13 cells preserved, 5 new cells appended at end
2. activity_cols and activity_share_cols defined
3. activity_share_cols row sums = 1.0 (normalized)
4. season_grouped/age_grouped/sex_grouped generated
5. season_diff/age_diff/sex_diff generated
6. season_means/age_means/sex_means row sums ≈ 1.0
7. stacked_fig and radar_fig created with correct dimensions
8. Cat_Age_Ordered is a proper Categorical
"""

import sys
import json
from pathlib import Path

import pandas as pd
from pandas.api.types import is_categorical_dtype

print("=" * 70)
print("Step 1: Verify notebook structure")
print("=" * 70)

nb_path = Path(__file__).parent / "lazy-cats.ipynb"
orig_path = Path("/tmp/original_lazy_cats.ipynb")

with open(nb_path, "r", encoding="utf-8") as f:
    curr = json.load(f)

with open(orig_path, "r", encoding="utf-8") as f:
    orig = json.load(f)

orig_cell_ids = [c.get("id", f"orig-{i}") for i, c in enumerate(orig["cells"])]
curr_cell_ids = [c.get("id", f"curr-{i}") for i, c in enumerate(curr["cells"])]

print(f"Original cells: {len(orig_cell_ids)}")
print(f"Current cells: {len(curr_cell_ids)}")
print(f"Original cell IDs (last 5): {orig_cell_ids[-5:]}")
print(f"Current cell IDs (last 8): {curr_cell_ids[-8:]}")

new_cell_ids = [cid for cid in curr_cell_ids if cid.startswith("new_cell_")]
expected_new = [
    "new_cell_01_activity_cols",
    "new_cell_02_group_stats",
    "new_cell_03_difference",
    "new_cell_04_stacked_bar",
    "new_cell_05_radar",
]

print(f"New cells found: {len(new_cell_ids)}")
print(f"New cell IDs: {new_cell_ids}")

orig_preserved = curr_cell_ids[:13] == orig_cell_ids
new_appended = curr_cell_ids[13:] == expected_new

print(f"Original 13 cells preserved: {orig_preserved}")
print(f"5 new cells appended at end: {new_appended}")
print()

if not (orig_preserved and new_appended):
    print("ERROR: Notebook structure mismatch!")
    sys.exit(1)

new_cells = curr["cells"][13:]
print("=" * 70)
print("Step 2: Running notebook setup (original cells 0 and 1)")
print("=" * 70)

exec(''.join(curr["cells"][0]["source"]))
exec(''.join(curr["cells"][1]["source"]))
print()

print("=" * 70)
print("Step 3: Running new cell 1 - Data field setup (share normalization)")
print("=" * 70)
exec(''.join(new_cells[0]["source"]))
print()

checks = []

print("VERIFICATION:")
print(f"  activity_cols defined: { 'activity_cols' in dir()}")
checks.append(('activity_cols defined', 'activity_cols' in dir()))
if 'activity_cols' in dir():
    print(f"  activity_cols length: {len(activity_cols)}")
    checks.append(('activity_cols length=8', len(activity_cols) == 8))

print(f"  activity_share_cols defined: { 'activity_share_cols' in dir()}")
checks.append(('activity_share_cols defined', 'activity_share_cols' in dir()))
if 'activity_share_cols' in dir():
    print(f"  activity_share_cols = {activity_share_cols}")
    print(f"  activity_share_cols length: {len(activity_share_cols)}")
    checks.append(('activity_share_cols length=8', len(activity_share_cols) == 8))
    for col in activity_share_cols:
        col_exists = col in df.columns
        print(f"    {col} exists in df: {col_exists}")
        checks.append((f'{col} in df', col_exists))

if 'activity_share_cols' in dir() and all(c in df.columns for c in activity_share_cols):
    share_sums = df[activity_share_cols].sum(axis=1)
    all_ones = (abs(share_sums - 1.0) < 1e-10).all()
    print(f"  Share row sums (first 5): {share_sums.head().round(6).tolist()}")
    print(f"  All share row sums = 1.0: {all_ones}")
    checks.append(('all share row sums = 1.0', all_ones))

cat_age_col = df.get('Cat_Age_Ordered', None)
is_cat = cat_age_col is not None and is_categorical_dtype(cat_age_col)
print(f"  Cat_Age_Ordered exists: {cat_age_col is not None}")
print(f"  Cat_Age_Ordered is Categorical dtype: {is_cat}")
checks.append(('Cat_Age_Ordered is Categorical', is_cat))
if cat_age_col is not None:
    print(f"  Cat_Age_Ordered categories: {list(cat_age_col.cat.categories)}")
    checks.append(('Cat_Age_Ordered has 5 categories', len(cat_age_col.cat.categories) == 5))

print(f"  Cat_Sex unique values: {df['Cat_Sex'].unique().tolist()}")
checks.append(('Cat_Sex has at least 2 values', len(df['Cat_Sex'].unique()) >= 2))
print()

print("=" * 70)
print("Step 4: Running new cell 2 - Group statistics (using share_cols)")
print("=" * 70)
exec(''.join(new_cells[1]["source"]))
print()

print("VERIFICATION:")
for name in ['season_grouped', 'age_grouped', 'sex_grouped']:
    exists = name in dir()
    print(f"  {name} defined: {exists}")
    checks.append((f'{name} defined', exists))
    if exists:
        obj = eval(name)
        print(f"    shape: {obj.shape}")
        print(f"    index: {obj.index.tolist()}")
        checks.append((f'{name} has 16 columns (8*2)', obj.shape[1] == 16))
print()

print("=" * 70)
print("Step 5: Running new cell 3 - Share difference tables")
print("=" * 70)
exec(''.join(new_cells[2]["source"]))
print()

print("VERIFICATION:")
for name in ['season_means', 'season_diff', 'age_means', 'age_diff', 'sex_means', 'sex_diff']:
    exists = name in dir()
    print(f"  {name} defined: {exists}")
    checks.append((f'{name} defined', exists))
    if exists:
        obj = eval(name)
        print(f"    shape: {obj.shape}, columns: {obj.columns.tolist()}")
        checks.append((f'{name} has 8 columns', obj.shape[1] == 8))
        if name.endswith('_means'):
            cols_are_share = all(c.startswith('share_') for c in obj.columns)
            print(f"    {name} columns are share_*: {cols_are_share}")
            checks.append((f'{name} columns are share_*', cols_are_share))
            row_sums = obj.sum(axis=1)
            sums_ok = (abs(row_sums - 1.0) < 1e-10).all()
            print(f"    {name} row sums: {row_sums.round(6).tolist()}")
            print(f"    {name} all row sums ≈ 1.0: {sums_ok}")
            checks.append((f'{name} row sums ≈ 1.0', sums_ok))
print()

print("=" * 70)
print("Step 6: Running new cell 4 - Stacked bar chart (share-based)")
print("=" * 70)
exec(''.join(new_cells[3]["source"]))
print()

print("VERIFICATION:")
stacked_exists = 'stacked_fig' in dir()
print(f"  stacked_fig defined: {stacked_exists}")
checks.append(('stacked_fig defined', stacked_exists))
if stacked_exists:
    import matplotlib
    fig_type_ok = isinstance(stacked_fig, matplotlib.figure.Figure)
    print(f"  stacked_fig is matplotlib Figure: {fig_type_ok}")
    checks.append(('stacked_fig is Figure', fig_type_ok))
    n_axes = len(stacked_fig.axes)
    print(f"  stacked_fig has {n_axes} axes")
    checks.append(('stacked_fig has 3 axes', n_axes == 3))
    
    def get_stacked_total_height(ax):
        bars = ax.patches
        xs = [b.get_x() for b in bars]
        unique_xs = sorted(set(xs))
        totals = []
        for x in unique_xs:
            bars_at_x = [b for b in bars if b.get_x() == x]
            total = sum(b.get_height() for b in bars_at_x)
            totals.append(total)
        return totals
    
    ax_labels = ['Season', 'Age', 'Sex']
    for i, ax in enumerate(stacked_fig.axes):
        heights = get_stacked_total_height(ax)
        labels = [t.get_text() for t in ax.get_xticklabels()]
        heights_ok = all(abs(h - 1.0) < 0.05 for h in heights)
        print(f"  [{ax_labels[i]}] bars:")
        for j, (label, height) in enumerate(zip(labels, heights)):
            print(f"    {label}: total height = {height:.6f}")
        print(f"    All heights ≈ 1.0: {heights_ok}")
        checks.append((f'stacked_{ax_labels[i]}_heights_≈1', heights_ok))
print()

print("=" * 70)
print("Step 7: Running new cell 5 - Radar chart (share-based)")
print("=" * 70)
exec(''.join(new_cells[4]["source"]))
print()

print("VERIFICATION:")
radar_exists = 'radar_fig' in dir()
print(f"  radar_fig defined: {radar_exists}")
checks.append(('radar_fig defined', radar_exists))
if radar_exists:
    import matplotlib
    fig_type_ok = isinstance(radar_fig, matplotlib.figure.Figure)
    print(f"  radar_fig is matplotlib Figure: {fig_type_ok}")
    checks.append(('radar_fig is Figure', fig_type_ok))
    n_axes = len(radar_fig.axes)
    print(f"  radar_fig has {n_axes} axes")
    checks.append(('radar_fig has 3 axes', n_axes == 3))
    projections = [ax.name for ax in radar_fig.axes]
    print(f"  radar_fig axes projections: {projections}")
    checks.append(('all radar axes are polar', all(p == 'polar' for p in projections)))
    
    for name in ['season_data', 'age_data', 'sex_data']:
        if name in dir():
            data = eval(name)
            all_vals = []
            for k, v in data.items():
                all_vals.extend(v.tolist())
            in_share_range = all(0 <= v <= 1.0 for v in all_vals)
            print(f"  {name} all values in share range [0, 1]: {in_share_range}")
            checks.append((f'{name} in share range [0, 1]', in_share_range))
print()

print("=" * 70)
print("SUMMARY: All verification checks")
print("=" * 70)
print()

print("Check results:")
all_passed = True
for name, passed in checks:
    status = "PASS" if passed else "FAIL"
    if not passed:
        all_passed = False
    print(f"  [{status}] {name}")

print()
print(f"Total checks: {len(checks)}")
passed = sum(1 for _, p in checks if p)
failed = len(checks) - passed
print(f"Passed: {passed}, Failed: {failed}")
print()

if all_passed:
    print("=" * 70)
    print("ALL CHECKS PASSED (0 fail)")
    print("=" * 70)
    sys.exit(0)
else:
    print("=" * 70)
    print("SOME CHECKS FAILED")
    print("=" * 70)
    sys.exit(1)
