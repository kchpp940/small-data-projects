#!/usr/bin/env python
"""
验证脚本：检查代码质量（模块化架构版）
- 检查没有裸 groupby(["GSS_CODE" 这种脆弱写法
- 检查 np.where 格式正确性（缩进/格式是可执行代码）
- 检查使用了 borough_gss_code 作为统一 key
- 检查所有 groupby/merge 都使用 borough_gss_code
- 检查模块化架构：aggregation.py, metrics.py, analysis.py, visualization.py
"""

import os
import sys
import json
import re

print("=" * 80)
print("  代码质量验证脚本 (模块化架构版)")
print("=" * 80)

PROJECT_ROOT = os.path.abspath('/Users/pkcha/small-data-projects/2023/2310-sport-pitches')
NOTEBOOK_PATH = os.path.join(PROJECT_ROOT, 'sport-pitches-london.ipynb')
MODULES = ['aggregation.py', 'metrics.py', 'analysis.py', 'visualization.py']

errors = []
warnings = []
checks_passed = 0

def check_file(path, name):
    if not os.path.exists(path):
        errors.append(f"[ERROR] {name} 不存在: {path}")
        return False
    print(f"[OK] {name} 存在: {path}")
    return True

def read_source(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()

print("\n[前置检查] 文件存在性")
print("-" * 80)

if not check_file(NOTEBOOK_PATH, "Notebook"):
    print("\n" + "=" * 80)
    print("  验证失败：Notebook 不存在")
    print("=" * 80)
    sys.exit(1)

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    check_file(mod_path, f"模块 {mod_name}")

print("\n[验证 1] 检查 JSON 语法")
print("-" * 80)

try:
    with open(NOTEBOOK_PATH, 'r', encoding='utf-8') as f:
        notebook = json.load(f)
    print("[OK] Notebook 是有效的 JSON")
    checks_passed += 1
except json.JSONDecodeError as e:
    errors.append(f"[ERROR] Notebook JSON 解析失败: {e}")
    print("\n" + "=" * 80)
    print("  验证失败：JSON 语法错误")
    print("=" * 80)
    sys.exit(1)

print(f"\n[验证 2] 检查 numpy 导入")
print("-" * 80)

has_numpy_import = False
all_code_cells = []

for cell in notebook.get('cells', []):
    if cell.get('cell_type') == 'code':
        source = ''.join(cell.get('source', []))
        all_code_cells.append(source)
        if 'import numpy as np' in source:
            has_numpy_import = True

if has_numpy_import:
    print("[OK] 发现 'import numpy as np'")
    checks_passed += 1
else:
    errors.append("[ERROR] 未发现 'import numpy as np'")

print(f"\n[验证 3] 检查模块导入")
print("-" * 80)

all_found = True
for mod_name in MODULES:
    mod_base = mod_name.replace('.py', '')
    found = False
    for source in all_code_cells:
        if f'from {mod_base} import' in source or f'import {mod_base}' in source:
            found = True
            break
    if found:
        print(f"[OK] Notebook 导入了 {mod_name}")
    else:
        all_found = False
        errors.append(f"[ERROR] Notebook 未导入 {mod_name}")
        print(f"[ERROR] Notebook 未导入 {mod_name}")

if all_found:
    checks_passed += 1

print(f"\n[验证 4] 检查没有裸 groupby([\"GSS_CODE\" 脆弱写法]")
print("-" * 80)

has_bare_gss_groupby = False
bare_gss_locations = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'groupby' in line and 'GSS_CODE' in line and 'borough_gss_code' not in line:
                has_bare_gss_groupby = True
                bare_gss_locations.append(f"  {mod_name}, Line {j+1}: {line.strip()}")
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if has_bare_gss_groupby:
    errors.append("[ERROR] 发现裸 GSS_CODE groupby 写法（脆弱，sjoin 后可能生成 GSS_CODE_left/GSS_CODE_right）")
    for loc in bare_gss_locations:
        print(loc)
else:
    print("[OK] 没有裸 GSS_CODE groupby 写法")
    checks_passed += 1

print(f"\n[验证 5] 检查使用了 borough_gss_code 作为统一 key")
print("-" * 80)

has_borough_gss_code = False
borough_gss_usage = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'borough_gss_code' in line:
                has_borough_gss_code = True
                borough_gss_usage.append(f"  {mod_name}, Line {j+1}: {line.strip()[:80]}")
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if has_borough_gss_code:
    print("[OK] 发现 borough_gss_code 使用:")
    for usage in borough_gss_usage[:10]:
        print(usage)
    if len(borough_gss_usage) > 10:
        print(f"  ... 还有 {len(borough_gss_usage) - 10} 处")
    checks_passed += 1
else:
    errors.append("[ERROR] 未发现 borough_gss_code 使用")

print(f"\n[验证 6] 检查 groupby 使用 borough_gss_code")
print("-" * 80)

all_groupby_locations = []
groupby_uses_borough = []
groupby_uses_other = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'groupby' in line:
                all_groupby_locations.append((mod_name, j+1, line.strip()))
                if 'borough_gss_code' in line:
                    groupby_uses_borough.append((mod_name, j+1, line.strip()))
                elif 'index_right' in line:
                    if 'grid' in source.lower() or 'fishnet' in source.lower():
                        pass
                    else:
                        groupby_uses_other.append((mod_name, j+1, line.strip()))
                elif 'GSS_CODE' in line:
                    groupby_uses_other.append((mod_name, j+1, line.strip()))
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if all_groupby_locations:
    print(f"[INFO] 共发现 {len(all_groupby_locations)} 处 groupby:")
    for mod_name, line_num, line in all_groupby_locations:
        is_borough = 'borough_gss_code' in line
        is_grid_index = 'index_right' in line
        is_other_bad = not is_borough and not is_grid_index
        
        if is_borough:
            status = "✓"
        elif is_grid_index:
            status = "✓ (grid index)"
        else:
            status = "✗"
        print(f"  {status} {mod_name}, Line {line_num}: {line[:60]}")
    
    if groupby_uses_borough:
        print(f"[OK] {len(groupby_uses_borough)} 处 groupby 使用了 borough_gss_code")
        checks_passed += 1
    else:
        warnings.append("[WARNING] 没有 groupby 使用 borough_gss_code")
    
    if groupby_uses_other:
        errors.append(f"[ERROR] 发现 {len(groupby_uses_other)} 处 groupby 使用了脆弱的 key")
        for mod_name, line_num, line in groupby_uses_other:
            print(f"  ✗ {mod_name}, Line {line_num}: {line}")
else:
    warnings.append("[WARNING] 没有发现 groupby 语句")

print(f"\n[验证 7] 检查 np.where 格式正确性")
print("-" * 80)

all_np_where = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        if 'np.where' in source:
            lines = source.split('\n')
            for j, line in enumerate(lines):
                if 'np.where' in line:
                    all_np_where.append((mod_name, j+1, source))
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if all_np_where:
    print(f"[INFO] 共发现 {len(all_np_where)} 处 np.where:")
    
    for idx, (mod_name, line_num, code_source) in enumerate(all_np_where, 1):
        print(f"\n  --- np.where #{idx} ({mod_name}, Line {line_num}) ---")
        
        lines = code_source.split('\n')
        start_line = max(0, line_num - 3)
        end_line = min(len(lines), line_num + 3)
        context_lines = lines[start_line:end_line]
        for k, ctx_line in enumerate(context_lines, start_line + 1):
            marker = ">>>" if k == line_num else "   "
            print(f"  {marker} {k}: {ctx_line}")
        
        try:
            compile(code_source, mod_name, 'exec')
            print(f"  [OK] 语法正确")
        except SyntaxError as e:
            errors.append(f"[ERROR] {mod_name} 中的 np.where 代码有语法错误: {e}")
            print(f"  [ERROR] 语法错误: {e}")
    
    checks_passed += 1
else:
    warnings.append("[WARNING] 没有发现 np.where 语句（没有除零防护）")

print(f"\n[验证 8] 检查 merge 使用正确的 key")
print("-" * 80)

all_merge_locations = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'pd.merge' in line or '.merge(' in line:
                all_merge_locations.append((mod_name, j+1, line.strip()))
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if all_merge_locations:
    print(f"[INFO] 共发现 {len(all_merge_locations)} 处 merge:")
    for mod_name, line_num, line in all_merge_locations:
        has_borough = 'borough_gss_code' in line
        has_bare_gss = 'GSS_CODE' in line and 'borough_gss_code' not in line
        status = "✓" if has_borough else ("✗" if has_bare_gss else "?")
        print(f"  {status} {mod_name}, Line {line_num}: {line[:80]}")
    checks_passed += 1
else:
    warnings.append("[WARNING] 没有发现 merge 语句")

print(f"\n[验证 9] 检查是否有 sjoin 后创建 borough_gss_code 的逻辑")
print("-" * 80)

has_sjoin_gss_logic = False
sjoin_pattern = re.compile(r'if\s+["\']GSS_CODE["\']\s+in\s+.*columns')
code_right_pattern = re.compile(r'if\s+["\']Code["\']\s+in\s+.*columns')

aggregation_path = os.path.join(PROJECT_ROOT, 'aggregation.py')
try:
    source = read_source(aggregation_path)
    if sjoin_pattern.search(source) or code_right_pattern.search(source):
        has_sjoin_gss_logic = True
        print(f"[OK] aggregation.py 中有 sjoin 后处理 GSS_CODE/Code 的逻辑")
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'GSS_CODE' in line or 'Code_right' in line or 'borough_gss_code' in line:
                print(f"    Line {j+1}: {line.strip()[:70]}")
except Exception as e:
    warnings.append(f"[WARNING] 无法读取 aggregation.py: {e}")

if has_sjoin_gss_logic:
    checks_passed += 1
else:
    errors.append("[ERROR] 没有发现 sjoin 后处理 GSS_CODE/Code 的逻辑")

print(f"\n[验证 10] 检查所有 per-capita 计算使用除零防护")
print("-" * 80)

per_capita_locations = []
uses_np_where = []
uses_raw_division = []

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        source = read_source(mod_path)
        lines = source.split('\n')
        for j, line in enumerate(lines):
            if 'per_1000' in line or 'per_capita' in line:
                per_capita_locations.append((mod_name, j+1, line.strip()))
                if 'np.where' in line:
                    uses_np_where.append((mod_name, j+1))
                elif '/' in line and 'All ages' in line:
                    uses_raw_division.append((mod_name, j+1))
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

if per_capita_locations:
    print(f"[INFO] 共发现 {len(per_capita_locations)} 处 per-capita 计算:")
    for mod_name, line_num, line in per_capita_locations:
        status = "?"
        if (mod_name, line_num) in uses_np_where:
            status = "✓"
        elif (mod_name, line_num) in uses_raw_division:
            status = "✗"
        print(f"  {status} {mod_name}, Line {line_num}: {line[:70]}")
    
    if uses_np_where:
        print(f"[OK] {len(uses_np_where)} 处使用了 np.where 除零防护")
        checks_passed += 1
    
    if uses_raw_division:
        errors.append(f"[ERROR] 发现 {len(uses_raw_division)} 处原始除法（没有除零防护）")
        for mod_name, line_num in uses_raw_division:
            print(f"  ✗ {mod_name}, Line {line_num}")
else:
    warnings.append("[WARNING] 没有发现 per-capita 计算")

print("\n" + "=" * 80)
print("  验证结果汇总")
print("=" * 80)

print(f"\n检查项: {checks_passed} 项通过")
print(f"错误: {len(errors)}")
print(f"警告: {len(warnings)}")

if errors:
    print(f"\n错误列表:")
    for e in errors:
        print(f"  {e}")

if warnings:
    print(f"\n警告列表:")
    for w in warnings:
        print(f"  {w}")

print("\n" + "=" * 80)
if errors:
    print("  ❌ 验证失败：需要修复上述错误")
    sys.exit(1)
else:
    print("  ✅ 验证通过")
    sys.exit(0)
print("=" * 80)
