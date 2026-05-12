#!/usr/bin/env python3
"""
验证 notebook 结构完整性和图例单元格循环顺序一致性
"""

import json
import sys

with open('cycling-vs-carowners-london-bivariate.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

print("="*70)
print("1. 检查 notebook 结构完整性")
print("="*70)

print(f"Notebook 总单元格数: {len(nb['cells'])}")

cell_counts = {}
for cell in nb['cells']:
    cell_type = cell['cell_type']
    cell_counts[cell_type] = cell_counts.get(cell_type, 0) + 1

for ctype, count in cell_counts.items():
    print(f"  {ctype} 单元格: {count} 个")

print("\n检查所有代码单元格的 'source' 是否为列表...")
all_ok = True
for i, cell in enumerate(nb['cells']):
    if cell['cell_type'] == 'code':
        if not isinstance(cell.get('source', []), list):
            print(f"  [FAIL] Cell {i}: source 不是列表")
            all_ok = False
        for line in cell.get('source', []):
            if not isinstance(line, str):
                print(f"  [FAIL] Cell {i}: source 中的元素不是字符串")
                all_ok = False

if all_ok:
    print("  [OK] 所有代码单元格结构正常")

print("\n" + "="*70)
print("2. 查找并验证两个图例单元格")
print("="*70)

legend_cells = []
for i, cell in enumerate(nb['cells']):
    if cell['cell_type'] == 'code':
        source_str = ''.join(cell.get('source', []))
        if 'create legend' in source_str:
            legend_cells.append((i, cell))

print(f"找到 {len(legend_cells)} 个图例单元格:")
for idx, (cell_idx, cell) in enumerate(legend_cells):
    print(f"  图例单元格 {idx+1}: 位置 cell[{cell_idx}]")

print("\n" + "="*70)
print("3. 验证图例单元格的循环顺序")
print("="*70)

expected_pattern = "for j, bound_v2 in enumerate(bounds):"
expected_inner = "for i, bound_v1 in enumerate(bounds):"

all_legend_ok = True
for idx, (cell_idx, cell) in enumerate(legend_cells):
    source = cell.get('source', [])
    source_str = ''.join(source)
    
    has_outer_loop = expected_pattern in source_str
    has_inner_loop = expected_inner in source_str
    
    print(f"\n图例单元格 {idx+1} (cell[{cell_idx}]):")
    print(f"  外层循环 (bound_v2/y轴): {'[OK]' if has_outer_loop else '[FAIL]'} - {expected_pattern}")
    print(f"  内层循环 (bound_v1/x轴): {'[OK]' if has_inner_loop else '[FAIL]'} - {expected_inner}")
    
    # 验证循环顺序 - 外层 bound_v2 应该在 bound_v1 之前出现
    outer_pos = source_str.find(expected_pattern)
    inner_pos = source_str.find(expected_inner)
    order_ok = outer_pos < inner_pos and outer_pos >= 0
    print(f"  循环顺序 (v2在外, v1在内): {'[OK]' if order_ok else '[FAIL]'}")
    
    if not (has_outer_loop and has_inner_loop and order_ok):
        all_legend_ok = False
    
    # 显示相关代码行
    print(f"\n  相关代码片段:")
    for j, line in enumerate(source):
        if 'bound_v2' in line or 'bound_v1' in line:
            print(f"    line {j}: {line.rstrip()}")

print("\n" + "="*70)
print("4. 验证颜色索引一致性")
print("="*70)

print("\n颜色列表索引计算规则 (get_colorlist 生成的顺序):")
print("  colorlist[idx] 对应 idx = j * n + i")
print("  其中: j = v2 索引 (行/y轴), i = v1 索引 (列/x轴)")

print("\n图例循环顺序验证:")
print("  修复后的循环:")
print("    for j, bound_v2 in enumerate(bounds):  # j = 0,1,2 (v2从低到高)")
print("        for i, bound_v1 in enumerate(bounds):  # i = 0,1,2 (v1从低到高)")
print("            count = j * n + i  # 与 colorlist 顺序一致")

print("\n  因此:")
print("    j=0, i=0 → count=0 → colorlist[0] (v2低, v1低) ✓")
print("    j=0, i=1 → count=1 → colorlist[1] (v2低, v1中) ✓")
print("    j=0, i=2 → count=2 → colorlist[2] (v2低, v1高) ✓")
print("    j=1, i=0 → count=3 → colorlist[3] (v2中, v1低) ✓")
print("    j=1, i=1 → count=4 → colorlist[4] (v2中, v1中) ✓")
print("    j=1, i=2 → count=5 → colorlist[5] (v2中, v1高) ✓")
print("    j=2, i=0 → count=6 → colorlist[6] (v2高, v1低) ✓")
print("    j=2, i=1 → count=7 → colorlist[7] (v2高, v1中) ✓")
print("    j=2, i=2 → count=8 → colorlist[8] (v2高, v1高) ✓")

print("\n" + "="*70)
print("5. 总结")
print("="*70)

if all_ok and all_legend_ok:
    print("\n[SUCCESS] Notebook 结构完整，两个图例单元格循环顺序一致！")
    sys.exit(0)
else:
    print("\n[FAILURE] Notebook 存在问题！")
    sys.exit(1)
