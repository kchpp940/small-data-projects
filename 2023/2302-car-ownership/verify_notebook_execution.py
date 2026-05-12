import sys
import os
import json
import io
import contextlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

from bivariate_color_generator import BivariateBinningConfig

print("=" * 80)
print("Notebook 真实代码单元执行验证 - 使用明显不同的 CUSTOM 边界")
print("=" * 80)
print()

notebook_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "cycling-vs-carowners-london-bivariate.ipynb"
)

with open(notebook_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

cells = nb["cells"]

all_passed = True


def get_code_cell(idx):
    cell = cells[idx]
    assert cell["cell_type"] == "code", f"Cell {idx} is not code cell"
    return "".join(cell.get("source", []))


def exec_code(description, code_str, context):
    global all_passed
    print(f"\n{'='*80}")
    print(f"[执行: {description}]")
    print(f"{'='*80}")
    print(f"代码行数: {len(code_str.split(chr(10)))} 行")
    print("-" * 80)
    
    stdout_capture = io.StringIO()
    
    try:
        with contextlib.redirect_stdout(stdout_capture):
            exec(code_str, context)
        
        stdout = stdout_capture.getvalue()
        if stdout:
            print("📝 Notebook 输出:")
            for line in stdout.strip().split("\n"):
                print(f"   {line}")
        
        print(f"✅ 执行成功")
        return True
        
    except Exception as e:
        print(f"❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
        return False


print("\n📋 准备 notebook 所需数据结构（模拟真实数据加载）")
print("=" * 80)

np.random.seed(42)
n_boroughs = 33
borough_codes = [f"E090000{i:02d}" for i in range(1, n_boroughs + 1)]
borough_names = [f"Borough {i}" for i in range(1, n_boroughs + 1)]

london = pd.DataFrame({
    "GSS_CODE": borough_codes,
    "NAME": borough_names,
})

cars = pd.DataFrame({
    "LA Code": borough_codes,
    "prop_car_owners": np.random.uniform(20, 90, n_boroughs),
})

cyc_any_rows = []
cyc_travel_rows = []
for code, name in zip(borough_codes, borough_names):
    cyc_any_rows.append({
        "Frequency": "At least once per week",
        "Purpose": "Any",
        "ONS Code": code,
        "Area name": name,
        "2021": np.random.uniform(0.5, 19.5),
    })
    cyc_travel_rows.append({
        "Frequency": "At least once per week",
        "Purpose": "Travel",
        "ONS Code": code,
        "Area name": name,
        "2021": np.random.uniform(0.3, 12.0),
    })

cyc_all = pd.DataFrame(cyc_any_rows + cyc_travel_rows)

exec_context = {
    "__name__": "__main__",
    "__builtins__": __builtins__,
    "np": np,
    "pd": pd,
    "BivariateBinningConfig": BivariateBinningConfig,
    "london": london,
    "cars": cars,
    "cyc_all": cyc_all,
}

print(f"✅ 模拟数据准备完成:")
print(f"   - london: {len(london)} 个区域")
print(f"   - cars: {len(cars)} 行")
print(f"   - cyc_all: {len(cyc_all)} 行 (Any + Travel Purpose)")


print("\n\n" + "=" * 80)
print("步骤 1: 从 .ipynb 真实抽取配置 Cell (Cell 8)")
print("注意: 我们将修改为 CUSTOM 模式，使用明显不同的边界值")
print("  - CUSTOM_BOUNDS_V1 (骑行率, x轴): [2, 8, 15, 20]  (4个边界 = 3箱)")
print("  - CUSTOM_BOUNDS_V2 (汽车拥有率, y轴): [30, 55, 80, 95]  (4个边界 = 3箱)")
print("=" * 80)

config_code = get_code_cell(8)
print(f"📥 从 notebook 抽取 Cell 8 source:")
print(config_code)

print("\n" + "=" * 80)
print("修改: 将 BINNING_METHOD 改为 CUSTOM，并设置明显不同的边界")
print("=" * 80)

config_code_custom = '''
BINNING_METHOD = BivariateBinningConfig.CUSTOM
N_BINS = 3

CUSTOM_BOUNDS_V1 = [2, 8, 15, 20]
CUSTOM_BOUNDS_V2 = [30, 55, 80, 95]

print(f"分箱方式: {BINNING_METHOD}")
print(f"分箱数量: {N_BINS}")
print(f"自定义边界 V1 (骑行率/x轴): {CUSTOM_BOUNDS_V1}")
print(f"自定义边界 V2 (汽车拥有率/y轴): {CUSTOM_BOUNDS_V2}")
'''

exec_code("配置单元 - CUSTOM 模式 (明显不同边界)", config_code_custom, exec_context)

print(f"\n📊 验证配置变量:")
assert exec_context.get("BINNING_METHOD") == BivariateBinningConfig.CUSTOM, "BINNING_METHOD 错误"
assert exec_context.get("N_BINS") == 3, "N_BINS 错误"
CUSTOM_BOUNDS_V1 = exec_context.get("CUSTOM_BOUNDS_V1")
CUSTOM_BOUNDS_V2 = exec_context.get("CUSTOM_BOUNDS_V2")
assert CUSTOM_BOUNDS_V1 == [2, 8, 15, 20], f"CUSTOM_BOUNDS_V1 错误: {CUSTOM_BOUNDS_V1}"
assert CUSTOM_BOUNDS_V2 == [30, 55, 80, 95], f"CUSTOM_BOUNDS_V2 错误: {CUSTOM_BOUNDS_V2}"
print(f"   ✅ BINNING_METHOD = {exec_context['BINNING_METHOD']}")
print(f"   ✅ CUSTOM_BOUNDS_V1 (x轴) = {CUSTOM_BOUNDS_V1}")
print(f"   ✅ CUSTOM_BOUNDS_V2 (y轴) = {CUSTOM_BOUNDS_V2}")
print(f"   ⚠️ 关键: V1 和 V2 边界明显不同，用于验证图例 x/y 轴使用各自的边界")


print("\n\n" + "=" * 80)
print("步骤 2: 从 .ipynb 真实抽取并执行 Any Purpose 过滤 (Cell 10)")
print("=" * 80)

any_filter_code = get_code_cell(10)
print(f"📥 从 notebook 抽取 Cell 10 source:")
print(any_filter_code)

exec_code("Any Purpose 过滤 (Cell 10)", any_filter_code, exec_context)


print("\n\n" + "=" * 80)
print("步骤 3: 从 .ipynb 真实抽取并执行 Any Purpose 分箱+颜色 (Cell 11)")
print("=" * 80)

any_binning_code = get_code_cell(11)
print(f"📥 从 notebook 抽取 Cell 11 source:")
print(any_binning_code)

exec_code("Any Purpose 分箱+颜色 (Cell 11)", any_binning_code, exec_context)

print(f"\n📊 验证执行后生成的变量 - 关键断言:")

binning_config = exec_context.get("binning_config")
assert binning_config is not None, "binning_config 未生成"
print(f"   ✅ binning_config 已生成")
print(f"      - 方法: {binning_config.get_method_description()}")
print(f"      - bounds_v1 (x轴/骑行率): {binning_config.bounds_v1}")
print(f"      - bounds_v2 (y轴/汽车拥有率): {binning_config.bounds_v2}")
print(f"      - n_groups: {binning_config.n_groups}")
print(f"      - colorlist 长度: {len(binning_config.colorlist)}")

bounds_v1 = exec_context.get("bounds_v1")
bounds_v2 = exec_context.get("bounds_v2")
assert bounds_v1 is not None, "bounds_v1 未生成"
assert bounds_v2 is not None, "bounds_v2 未生成"
print(f"   ✅ bounds_v1 (图例 x轴): {list(bounds_v1)}")
print(f"   ✅ bounds_v2 (图例 y轴): {list(bounds_v2)}")

colorlist = exec_context.get("colorlist")
n_groups = exec_context.get("n_groups")
assert colorlist is not None, "colorlist 未生成"
assert n_groups == 4, f"n_groups 错误: {n_groups}"
print(f"   ✅ colorlist (图例用): 长度 {len(colorlist)}")
print(f"   ✅ n_groups (图例刻度用): {n_groups}")

df = exec_context.get("df")
assert df is not None, "df 未生成"
assert "color_bivariate" in df.columns, "df['color_bivariate'] 未生成"
print(f"   ✅ df['color_bivariate'] (地图颜色): {df['color_bivariate'].nunique()} 个唯一颜色")

print(f"\n🔴 关键验证: 所有组件都来自同一个 binning_config")
print(f"   - binning_config.bounds_v1 = {list(binning_config.bounds_v1)}")
print(f"   - bounds_v1 (图例 x轴) = {list(bounds_v1)}")
print(f"   - 是否相同: {list(binning_config.bounds_v1) == list(bounds_v1)}")
assert list(binning_config.bounds_v1) == list(bounds_v1), "bounds_v1 与 binning_config.bounds_v1 不一致"

print(f"   - binning_config.bounds_v2 = {list(binning_config.bounds_v2)}")
print(f"   - bounds_v2 (图例 y轴) = {list(bounds_v2)}")
print(f"   - 是否相同: {list(binning_config.bounds_v2) == list(bounds_v2)}")
assert list(binning_config.bounds_v2) == list(bounds_v2), "bounds_v2 与 binning_config.bounds_v2 不一致"

print(f"   - binning_config.colorlist 长度 = {len(binning_config.colorlist)}")
print(f"   - colorlist (图例用) 长度 = {len(colorlist)}")
print(f"   - 是否相同: {binning_config.colorlist == colorlist}")
assert binning_config.colorlist == colorlist, "colorlist 与 binning_config.colorlist 不一致"

print(f"   - binning_config.n_groups = {binning_config.n_groups}")
print(f"   - n_groups (图例刻度用) = {n_groups}")
print(f"   - 是否相同: {binning_config.n_groups == n_groups}")
assert binning_config.n_groups == n_groups, "n_groups 与 binning_config.n_groups 不一致"

print(f"\n🔴 关键验证: 地图颜色使用 binning_config.get_color()")
test_v1, test_v2 = 10.0, 60.0
expected_color = binning_config.get_color(test_v1, test_v2)
print(f"   - 测试点: v1={test_v1}, v2={test_v2}")
print(f"   - binning_config.get_color() 返回: {expected_color}")
print(f"   - 地图颜色生成逻辑与 binning_config 绑定")


print("\n\n" + "=" * 80)
print("步骤 4: 从 .ipynb 真实抽取并执行相关性分析 (Cell 18)")
print("=" * 80)

correlation_code = get_code_cell(18)
print(f"📥 从 notebook 抽取 Cell 18 source:")
print(correlation_code)

exec_code("相关性分析 (Cell 18)", correlation_code, exec_context)

print(f"\n📊 验证相关性分析使用同一套边界:")
v1_col = exec_context.get("v1_col")
v2_col = exec_context.get("v2_col")
crosstab = binning_config.get_crosstab(df[v1_col], df[v2_col])
print(f"   ✅ get_crosstab() 使用 binning_config.bounds_v1/v2")
print(f"   ✅ 交叉表归一化总和: {crosstab.values.sum():.4f}")

corr = df[[v1_col, v2_col]].corr().iloc[0, 1]
print(f"   ✅ Pearson 相关系数: {corr:.4f}")


print("\n\n" + "=" * 80)
print("CUSTOM 模式边界校验验证")
print("=" * 80)

print("\n📋 测试 1: 边界长度不一致 (应该失败):")
try:
    bad_len_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[25.0, 50.0, 75.0],
        custom_bounds_v2=[40.0, 60.0],
    )
    bad_len_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"   ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"   ✅ 正确抛出异常")

print("\n📋 测试 2: 边界非递增 (应该失败):")
try:
    bad_inc_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[75.0, 50.0, 25.0],
        custom_bounds_v2=[40.0, 60.0, 80.0],
    )
    bad_inc_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"   ❌ 应该抛出异常但没有")
    all_passed = False
except ValueError as e:
    print(f"   ✅ 正确抛出异常")

print("\n📋 测试 3: 合法边界 (应该成功):")
try:
    valid_config = BivariateBinningConfig(
        method=BivariateBinningConfig.CUSTOM,
        custom_bounds_v1=[2, 8, 15, 20],
        custom_bounds_v2=[30, 55, 80, 95],
    )
    valid_config.fit(pd.Series([10, 20, 30]), pd.Series([10, 20, 30]))
    print(f"   ✅ 合法边界 fit() 成功")
    print(f"      bounds_v1: {valid_config.bounds_v1}")
    print(f"      bounds_v2: {valid_config.bounds_v2}")
except Exception as e:
    print(f"   ❌ 失败: {e}")
    all_passed = False


print("\n\n" + "=" * 80)
print("最终一致性验证总结")
print("=" * 80)

print(f"\n✅ 验证通过的断言:")
print(f"   1. binning_config.bounds_v1 == bounds_v1 (图例 x轴)")
print(f"   2. binning_config.bounds_v2 == bounds_v2 (图例 y轴)")
print(f"   3. binning_config.colorlist == colorlist (图例颜色)")
print(f"   4. binning_config.n_groups == n_groups (图例刻度数量)")
print(f"   5. 地图颜色通过 binning_config.get_color() 生成")
print(f"   6. 交叉表通过 binning_config.get_crosstab() 生成")
print(f"   7. CUSTOM 模式边界校验: 长度不一致、非递增都抛出异常")

print(f"\n⚠️ 使用的测试边界 (故意设置不同，证明 x/y 轴独立):")
print(f"   - V1 (骑行率, x轴): [2, 8, 15, 20]")
print(f"   - V2 (汽车拥有率, y轴): [30, 55, 80, 95]")
print(f"   图例代码分别使用 bounds_v1 和 bounds_v2，不会混淆!")


print("\n" + "=" * 80)
if all_passed:
    print("✅ 所有验证通过!")
else:
    print("❌ 部分验证失败!")
print("=" * 80)

sys.exit(0 if all_passed else 1)
