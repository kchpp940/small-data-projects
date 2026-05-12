import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from bivariate_color_generator import BivariateBinningConfig, get_colorlist, get_bivariate_choropleth_color

print("=" * 70)
print("BivariateBinningConfig 最小验证脚本")
print("=" * 70)
print()

np.random.seed(42)
n_samples = 100
data_v1 = pd.Series(np.random.uniform(0, 100, n_samples))
data_v2 = pd.Series(np.random.uniform(20, 90, n_samples))

data_with_nan = pd.Series([10, np.nan, 30, 40, 50, np.nan, 70, 80, 90, 100])
data_with_neg = pd.Series([-5, 10, -20, 30, 40, -10, 60, 70, 80, 90])
data_with_outliers = pd.Series([5, 10, 15, 20, 25, 150, 180, 200])

all_passed = True


def test_mode(name, config, expected_bounds_count=None):
    global all_passed
    print(f"[{name}] 测试开始...")
    
    try:
        config.fit(data_v1, data_v2)
        print(f"  ✅ fit() 成功")
        
        bounds_v1 = config.bounds_v1
        bounds_v2 = config.bounds_v2
        print(f"  ✅ 边界 v1: {bounds_v1}")
        print(f"  ✅ 边界 v2: {bounds_v2}")
        
        if expected_bounds_count and len(bounds_v1) != expected_bounds_count:
            print(f"  ❌ 期望 {expected_bounds_count} 个边界，实际 {len(bounds_v1)}")
            all_passed = False
        
        n_groups = config.n_groups
        print(f"  ✅ 分箱数量: {n_groups}")
        
        colorlist = config.colorlist
        expected_colors = n_groups * n_groups
        if len(colorlist) == expected_colors:
            print(f"  ✅ 颜色列表长度: {len(colorlist)} (期望 {expected_colors})")
        else:
            print(f"  ❌ 颜色列表长度错误: {len(colorlist)} (期望 {expected_colors})")
            all_passed = False
        
        test_values = [
            (10, 30),
            (50, 50),
            (90, 80),
            (0, 20),
            (100, 90),
        ]
        
        print(f"  ✅ get_color() 测试:")
        for v1, v2 in test_values:
            color = config.get_color(v1, v2)
            if color.startswith("#") and len(color) == 7:
                print(f"     ({v1:3d}, {v2:2d}) -> {color}")
            else:
                print(f"     ({v1:3d}, {v2:2d}) -> ❌ 颜色格式错误: {color}")
                all_passed = False
        
        binned_v1 = config.bin_data_v1(data_v1)
        binned_v2 = config.bin_data_v2(data_v2)
        print(f"  ✅ bin_data_v1() 唯一值: {list(binned_v1.unique())}")
        print(f"  ✅ bin_data_v2() 唯一值: {list(binned_v2.unique())}")
        
        labels_v1 = config.get_bin_labels_v1()
        labels_v2 = config.get_bin_labels_v2()
        print(f"  ✅ get_bin_labels_v1(): {labels_v1}")
        print(f"  ✅ get_bin_labels_v2(): {labels_v2}")
        
        crosstab = config.get_crosstab(data_v1, data_v2)
        total = crosstab.values.sum()
        if abs(total - 1.0) < 0.01:
            print(f"  ✅ get_crosstab() 归一化总和: {total:.4f}")
        else:
            print(f"  ❌ get_crosstab() 归一化总和错误: {total:.4f}")
            all_passed = False
        
        desc = config.get_method_description()
        print(f"  ✅ get_method_description(): {desc}")
        
        d = config.to_dict()
        print(f"  ✅ to_dict(): {d}")
        
        print(f"  ✅ repr: {repr(config)}")
        print()
        return True
        
    except Exception as e:
        print(f"  ❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
        print()
        return False


print("模式 1: QUANTILE (分位数分箱)")
print("-" * 70)
test_mode("QUANTILE", BivariateBinningConfig(method=BivariateBinningConfig.QUANTILE, n_bins=3), expected_bounds_count=3)

print("模式 2: EQUAL_WIDTH (等距分箱)")
print("-" * 70)
test_mode("EQUAL_WIDTH", BivariateBinningConfig(method=BivariateBinningConfig.EQUAL_WIDTH, n_bins=4), expected_bounds_count=4)

print("模式 3: CUSTOM (自定义边界)")
print("-" * 70)
custom_config = BivariateBinningConfig(
    method=BivariateBinningConfig.CUSTOM,
    custom_bounds_v1=[25.0, 50.0, 75.0],
    custom_bounds_v2=[40.0, 60.0, 80.0],
)
test_mode("CUSTOM", custom_config, expected_bounds_count=3)

print("边界情况测试")
print("-" * 70)

print("\nNaN 处理测试:")
config = BivariateBinningConfig(method=BivariateBinningConfig.QUANTILE, n_bins=3)
try:
    config.fit(data_with_nan, data_with_nan)
    print(f"  ✅ NaN 数据 fit() 成功")
    print(f"     边界: {config.bounds_v1}")
except Exception as e:
    print(f"  ❌ NaN 数据 fit() 失败: {e}")
    all_passed = False

print("\n负值处理测试:")
config2 = BivariateBinningConfig(method=BivariateBinningConfig.QUANTILE, n_bins=3)
try:
    config2.fit(data_with_neg, data_with_neg)
    print(f"  ✅ 负值数据 fit() 成功")
    print(f"     边界: {config2.bounds_v1}")
except Exception as e:
    print(f"  ❌ 负值数据 fit() 失败: {e}")
    all_passed = False

print("\n超上界处理测试:")
config3 = BivariateBinningConfig(method=BivariateBinningConfig.QUANTILE, n_bins=3)
try:
    config3.fit(data_with_outliers, data_with_outliers)
    print(f"  ✅ 带离群值数据 fit() 成功")
    print(f"     边界: {config3.bounds_v1}")
except Exception as e:
    print(f"  ❌ 带离群值数据 fit() 失败: {e}")
    all_passed = False

print("\nCUSTOM 模式边界校验测试:")

print("\n  测试 1: 边界长度不一致 (应该失败):")
try:
    bad_len_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[25.0, 50.0, 75.0],
        custom_bounds_v2=[40.0, 60.0],
    )
    bad_len_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"     ✅ 正确抛出异常: {str(e)[:80]}")

print("\n  测试 2: 边界非递增 (应该失败):")
try:
    bad_inc_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[75.0, 50.0, 25.0],
        custom_bounds_v2=[40.0, 60.0, 80.0],
    )
    bad_inc_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"     ✅ 正确抛出异常: {str(e)[:80]}")

print("\n  测试 3: 边界只有1个值 (应该失败):")
try:
    too_short_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[50.0],
        custom_bounds_v2=[60.0],
    )
    too_short_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"     ✅ 正确抛出异常: {str(e)[:80]}")

print("\n  测试 4: 边界包含相等值 (应该失败):")
try:
    equal_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[25.0, 50.0, 50.0, 75.0],
        custom_bounds_v2=[40.0, 60.0, 70.0, 80.0],
    )
    equal_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"     ✅ 正确抛出异常: {str(e)[:80]}")

print("\n  测试 5: 边界包含非数值 (应该失败):")
try:
    non_numeric_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[25.0, "50", 75.0],
        custom_bounds_v2=[40.0, 60.0, 80.0],
    )
    non_numeric_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"     ✅ 正确抛出异常: {str(e)[:80]}")

print("\n  测试 6: 合法边界 (应该成功):")
try:
    valid_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[25.0, 50.0, 75.0],
        custom_bounds_v2=[40.0, 60.0, 80.0],
    )
    valid_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"     ✅ 合法边界 fit() 成功")
    print(f"        边界 v1: {valid_config.bounds_v1}")
    print(f"        边界 v2: {valid_config.bounds_v2}")
except Exception as e:
    print(f"     ❌ 失败: {e}")
    all_passed = False

print("\nget_color() 边界值测试:")
bounds = [25.0, 50.0, 75.0]
test_colors = get_colorlist(bounds, '#d8d8d8', '#5ac8c8', '#be64ac', '#3b4994')

test_cases = [
    (0, 0),
    (24.9, 24.9),
    (25.0, 25.0),
    (50.0, 50.0),
    (75.0, 75.0),
    (100.0, 100.0),
    (-1, 50),
    (50, -1),
]

print(f"  边界: {bounds}")
for v1, v2 in test_cases:
    color = get_bivariate_choropleth_color(v1, v2, bounds, test_colors)
    status = "✅" if (isinstance(color, str) and color.startswith("#")) or (isinstance(color, list)) else "❌"
    print(f"  {status} ({v1:5.1f}, {v2:5.1f}) -> {color}")

print()
print("=" * 70)
if all_passed:
    print("✅ 所有测试通过!")
else:
    print("❌ 部分测试失败!")
print("=" * 70)

sys.exit(0 if all_passed else 1)
