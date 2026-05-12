#!/usr/bin/env python3
"""
完整验证脚本：直接调用 bivariate_color_generator 中的真实函数
验证：低/中/高分箱、边界值、NaN/负值处理
"""

import sys
import numpy as np

try:
    from bivariate_color_generator import get_colorlist, get_bivariate_choropleth_color
    print("[OK] 成功导入 bivariate_color_generator")
except ImportError as e:
    print(f"[FAIL] 导入失败: {e}")
    sys.exit(1)

def main():
    print("\n" + "="*70)
    print("1. 生成颜色列表 (真实 get_colorlist)")
    print("="*70)
    
    lb_color = '#d8d8d8'
    tl_color = '#5ac8c8'
    lr_color = '#be64ac'
    tr_color = '#3b4994'
    bounds = [25, 75, 100]
    
    colorlist = get_colorlist(bounds, lb_color, tl_color, lr_color, tr_color)
    
    print(f"bounds = {bounds}")
    print(f"colorlist 长度: {len(colorlist)} (应为 9)")
    print("\n颜色列表 (按 colorlist 索引顺序):")
    for idx, color in enumerate(colorlist):
        print(f"  colorlist[{idx}] = {color}")
    
    n = len(bounds)
    print("\n颜色矩阵 (row = v2/汽车拥有率/y轴, col = v1/骑行率/x轴):")
    print("-"*50)
    print(f"{'v2/v1':<8}", end="")
    for i in range(n):
        print(f"{f'v1={bounds[i]}':<10}", end="")
    print()
    print("-"*50)
    for j in range(n):
        print(f"v2={bounds[j]:<4}|", end="")
        for i in range(n):
            idx = j * n + i
            print(f"{colorlist[idx]:<10}", end="")
        print()
    print("-"*50)
    
    print("\n" + "="*70)
    print("2. 验证 get_bivariate_choropleth_color")
    print("="*70)
    
    all_passed = True
    
    test_cases = [
        (10, 10, "低-低: v1=10<=25, v2=10<=25", 0, 0),
        (25, 10, "边界-低: v1=25<=25, v2=10<=25", 0, 0),
        (25, 25, "边界-边界: v1=25<=25, v2=25<=25", 0, 0),
        
        (50, 10, "中-低: v1=50<=75, v2=10<=25", 1, 0),
        (75, 10, "边界中-低: v1=75<=75, v2=10<=25", 1, 0),
        (26, 26, "中-中: v1=26<=75, v2=26<=75", 1, 1),
        (50, 50, "中-中: v1=50<=75, v2=50<=75", 1, 1),
        (75, 75, "边界-边界: v1=75<=75, v2=75<=75", 1, 1),
        
        (100, 10, "高-低: v1=100<=100, v2=10<=25", 2, 0),
        (10, 100, "低-高: v1=10<=25, v2=100<=100", 0, 2),
        (100, 100, "高-高: v1=100<=100, v2=100<=100", 2, 2),
        (76, 76, "高-高: v1=76<=100, v2=76<=100", 2, 2),
        (101, 10, "超上界-低: v1=101>100, v2=10<=25", 2, 0),
        (10, 101, "低-超上界: v1=10<=25, v2=101>100", 0, 2),
        (101, 101, "超上界-超上界: v1=101>100, v2=101>100", 2, 2),
        (150, 50, "超上界-中: v1=150>100, v2=50<=75", 2, 1),
        (50, 150, "中-超上界: v1=50<=75, v2=150>100", 1, 2),
        (150, 150, "超上界-超上界: v1=150>100, v2=150>100", 2, 2),
    ]
    
    print(f"\n{'测试项':<30} {'v1,v2':<12} {'期望idx':<12} {'实际idx':<12} {'颜色':<12} {'结果':<6}")
    print("-"*85)
    
    for v1, v2, desc, expected_i, expected_j in test_cases:
        result = get_bivariate_choropleth_color(v1, v2, bounds, colorlist)
        expected_idx = expected_j * n + expected_i
        expected_color = colorlist[expected_idx]
        
        # 反向计算实际索引
        actual_idx = colorlist.index(result) if result in colorlist else -1
        
        passed = result == expected_color
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False
        
        print(f"{desc:<30} ({v1:>3},{v2:>3})  idx={expected_idx:<5}({expected_i},{expected_j})  idx={actual_idx:<5}  {result:<10}  {status:<6}")
    
    print("\n" + "="*70)
    print("3. 验证 NaN 和负值处理 (应返回 #999999)")
    print("="*70)
    
    edge_cases = [
        (np.nan, 50, "v1=NaN"),
        (50, np.nan, "v2=NaN"),
        (np.nan, np.nan, "v1=NaN, v2=NaN"),
        (-1, 50, "v1=-1 (负值)"),
        (50, -1, "v2=-1 (负值)"),
        (-1, -1, "v1=-1, v2=-1"),
    ]
    
    print(f"\n{'测试项':<20} {'v1,v2':<15} {'结果':<12} {'期望':<12} {'状态':<6}")
    print("-"*70)
    
    expected_nan_color = '#999999'
    for v1, v2, desc in edge_cases:
        result = get_bivariate_choropleth_color(v1, v2, bounds, colorlist)
        passed = result == expected_nan_color
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False
        print(f"{desc:<20} ({str(v1)[:6]:<6},{str(v2)[:6]:>6})  {result:<12} {expected_nan_color:<12} {status:<6}")
    
    print("\n" + "="*70)
    print("4. 总结")
    print("="*70)
    
    if all_passed:
        print("\n[SUCCESS] 所有测试通过！bivariate_color_generator.py 修复有效。")
        return 0
    else:
        print("\n[FAILURE] 部分测试失败！")
        return 1

if __name__ == "__main__":
    sys.exit(main())
