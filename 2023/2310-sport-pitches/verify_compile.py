#!/usr/bin/env python
"""
验证脚本：逐个编译 notebook 的所有 code cell
- 检查每个 code cell 的语法
- 检查缩进问题
- 检查 borough_gss_code 生成逻辑是否优先取右表字段
"""

import os
import sys
import json

print("=" * 80)
print("  Notebook Code Cell 编译验证脚本")
print("=" * 80)

PROJECT_ROOT = os.path.abspath('/Users/pkcha/small-data-projects/2023/2310-sport-pitches')
NOTEBOOK_PATH = os.path.join(PROJECT_ROOT, 'sport-pitches-london.ipynb')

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
            # 显示有问题的行及其上下文
            if j == getattr(e, 'lineno', -1) or j == getattr(e, 'lineno', -1) + 1:
                print(f"  >>> {j:3d}: {line}")
            elif abs(j - getattr(e, 'lineno', -1)) <= 2:
                print(f"      {j:3d}: {line}")

print(f"\n[验证 3] 检查 borough_gss_code 生成逻辑")
print("-" * 80)

# 查找包含 borough_gss_code 的 cell
borough_gss_cells = []
for i, cell in enumerate(notebook.get('cells', [])):
    if cell.get('cell_type') == 'code':
        source = ''.join(cell.get('source', []))
        if 'borough_gss_code' in source:
            borough_gss_cells.append((i + 1, source))

print(f"[INFO] 发现 {len(borough_gss_cells)} 个包含 borough_gss_code 的 cell")

# 检查是否优先取右表字段（_right 后缀）
for cell_idx, source in borough_gss_cells:
    lines = source.split('\n')
    has_right_first = False
    has_left_first = False
    
    for j, line in enumerate(lines):
        if 'GSS_CODE_right' in line or 'Code_right' in line:
            # 检查是否在 GSS_CODE/Code 之前检查
            for k in range(j):
                if 'elif' in lines[k] or 'if' in lines[k]:
                    if 'GSS_CODE' in lines[k] and 'GSS_CODE_right' not in lines[k]:
                        has_left_first = True
                    if 'GSS_CODE_right' in lines[k]:
                        has_right_first = True
    
    print(f"\n  --- Cell {cell_idx} ---")
    for j, line in enumerate(lines, 1):
        if 'GSS_CODE' in line or 'Code' in line or 'borough_gss_code' in line:
            print(f"    Line {j:2d}: {line}")
    
    # 检查优先级：应该优先检查 _right 版本
    if 'GSS_CODE_right' in source or 'Code_right' in source:
        # 检查是否先检查 _right，再检查不带后缀的
        # 这是为了确保取右表（borough）的字段，而不是左表（场地）的字段
        lines_lower = [l.lower() for l in lines]
        right_positions = []
        plain_positions = []
        for j, line in enumerate(lines):
            if 'gss_code_right' in line.lower() or 'code_right' in line.lower():
                right_positions.append(j)
            if ('gss_code' in line.lower() and 'right' not in line.lower()) or \
               ('code' in line.lower() and 'right' not in line.lower() and 'code_' not in line.lower()):
                plain_positions.append(j)
        
        if right_positions and plain_positions:
            if min(right_positions) < min(plain_positions):
                print(f"  [OK] 优先检查右表字段 (_right)")
            else:
                warnings.append(f"[WARNING] Cell {cell_idx}: 应该优先检查右表字段 (_right)，再检查不带后缀的字段")
                print(f"  [WARNING] 应该优先检查 GSS_CODE_right/Code_right，再检查 GSS_CODE/Code")
                print(f"  [WARNING] 这样可以确保取的是右表 borough 的字段，而不是左表场地的字段")
        else:
            print(f"  [INFO] 只有一种字段类型")
    else:
        print(f"  [INFO] 没有 _right 字段检查")

print(f"\n[验证 4] 检查没有使用脆弱的 groupby key")
print("-" * 80)

for cell_idx, source in code_cells:
    lines = source.split('\n')
    for j, line in enumerate(lines):
        if 'groupby' in line and 'index_right' in line:
            # 检查是否在 Fishnet/grid 上下文
            context = ''.join(lines[max(0, j-10):j+10]).lower()
            if 'grid' in context or 'fishnet' in context or 'grid2km' in context:
                print(f"  [OK] Cell {cell_idx}, Line {j+1}: grid 操作使用 index_right (可接受)")
            else:
                errors.append(f"[ERROR] Cell {cell_idx}, Line {j+1}: 在非 grid 上下文中使用 index_right")
                print(f"  [ERROR]   {line.strip()}")
        
        if 'groupby' in line and 'GSS_CODE' in line and 'borough_gss_code' not in line:
            errors.append(f"[ERROR] Cell {cell_idx}, Line {j+1}: 使用裸 GSS_CODE 作为 groupby key")
            print(f"  [ERROR]   {line.strip()}")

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
