#!/usr/bin/env python
"""
验证脚本：逐个编译 notebook 的所有 code cell
- 检查每个 code cell 的语法
- 检查缩进问题
- 检查 borough_gss_code 生成逻辑是否优先取右表字段
- 检查模块化架构（aggregation.py, metrics.py, analysis.py, visualization.py）
"""

import os
import sys
import json

print("=" * 80)
print("  Notebook Code Cell 编译验证脚本 (模块化架构版)")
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

print("\n[前置检查] 文件存在性")
print("-" * 80)

if not check_file(NOTEBOOK_PATH, "Notebook"):
    print("\n" + "=" * 80)
    print("  验证失败：Notebook 不存在")
    print("=" * 80)
    sys.exit(1)

print("\n[前置检查 2] 检查模块化文件")
print("-" * 80)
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

print(f"\n[验证 2] 逐个编译所有 Code Cell")
print("-" * 80)

code_cells = []
for i, cell in enumerate(notebook.get('cells', [])):
    if cell.get('cell_type') == 'code':
        source = ''.join(cell.get('source', []))
        code_cells.append((i + 1, source))

print(f"[INFO] 共发现 {len(code_cells)} 个 code cell")

failed_cells = []
passed_cells = []

for cell_idx, source in code_cells:
    try:
        compile(source, f'<cell_{cell_idx}>', 'exec')
        passed_cells.append(cell_idx)
    except SyntaxError as e:
        failed_cells.append((cell_idx, e, source))
        errors.append(f"[ERROR] Cell {cell_idx} 语法错误: {e}")
    except IndentationError as e:
        failed_cells.append((cell_idx, e, source))
        errors.append(f"[ERROR] Cell {cell_idx} 缩进错误: {e}")

if passed_cells:
    print(f"[OK] {len(passed_cells)} 个 cell 编译通过")
    checks_passed += 1

if failed_cells:
    print(f"\n[ERROR] {len(failed_cells)} 个 cell 编译失败:")
    for cell_idx, e, source in failed_cells:
        print(f"\n  === Cell {cell_idx} 错误: {e} ===")
        lines = source.split('\n')
        for j, line in enumerate(lines, 1):
            if j == getattr(e, 'lineno', -1) or j == getattr(e, 'lineno', -1) + 1:
                print(f"  >>> {j:3d}: {line}")
            elif abs(j - getattr(e, 'lineno', -1)) <= 2:
                print(f"      {j:3d}: {line}")

print(f"\n[验证 2b] 编译所有模块文件")
print("-" * 80)

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        with open(mod_path, 'r', encoding='utf-8') as f:
            module_source = f.read()
        compile(module_source, mod_name, 'exec')
        print(f"[OK] {mod_name} 编译通过")
    except SyntaxError as e:
        errors.append(f"[ERROR] {mod_name} 语法错误: {e}")
        print(f"[ERROR] {mod_name}: {e}")
    except IndentationError as e:
        errors.append(f"[ERROR] {mod_name} 缩进错误: {e}")
        print(f"[ERROR] {mod_name}: {e}")

checks_passed += 1

print(f"\n[验证 3] 检查 borough_gss_code 生成逻辑")
print("-" * 80)

aggregation_path = os.path.join(PROJECT_ROOT, 'aggregation.py')
try:
    with open(aggregation_path, 'r', encoding='utf-8') as f:
        agg_source = f.read()
    
    if 'GSS_CODE_right' in agg_source and 'borough_gss_code' in agg_source:
        print("[OK] aggregation.py 中包含 borough_gss_code 生成逻辑")
        lines = agg_source.split('\n')
        for j, line in enumerate(lines, 1):
            if 'GSS_CODE' in line or 'Code_right' in line or 'borough_gss_code' in line:
                print(f"  Line {j:3d}: {line.strip()[:70]}")
        checks_passed += 1
    else:
        errors.append("[ERROR] aggregation.py 中没有找到 borough_gss_code 生成逻辑")
except Exception as e:
    errors.append(f"[ERROR] 无法读取 aggregation.py: {e}")

print(f"\n[验证 4] 检查没有使用脆弱的 groupby key")
print("-" * 80)

for mod_name in MODULES:
    mod_path = os.path.join(PROJECT_ROOT, mod_name)
    try:
        with open(mod_path, 'r', encoding='utf-8') as f:
            mod_source = f.read()
        
        lines = mod_source.split('\n')
        for j, line in enumerate(lines):
            if 'groupby' in line and 'index_right' in line:
                if 'grid' in mod_source.lower() or 'fishnet' in mod_source.lower():
                    print(f"  [OK] {mod_name}, Line {j+1}: grid 操作使用 index_right (可接受)")
                else:
                    errors.append(f"[ERROR] {mod_name}, Line {j+1}: 在非 grid 上下文中使用 index_right")
                    print(f"  [ERROR]   {line.strip()}")
            
            if 'groupby' in line and 'GSS_CODE' in line and 'borough_gss_code' not in line:
                errors.append(f"[ERROR] {mod_name}, Line {j+1}: 使用裸 GSS_CODE 作为 groupby key")
                print(f"  [ERROR]   {line.strip()}")
        
        if 'borough_gss_code' in mod_source:
            print(f"  [OK] {mod_name} 使用 borough_gss_code")
    except Exception as e:
        warnings.append(f"[WARNING] 无法读取 {mod_name}: {e}")

print("\n" + "=" * 80)
print("  验证结果汇总")
print("=" * 80)

print(f"\nCode Cell 编译:")
print(f"  总数: {len(code_cells)}")
print(f"  通过: {len(passed_cells)}")
print(f"  失败: {len(failed_cells)}")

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
if errors or failed_cells:
    print("  ❌ 验证失败")
    sys.exit(1)
else:
    print("  ✅ 验证通过")
    sys.exit(0)
print("=" * 80)
