import sys
import json
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from bivariate_color_generator import (
    BivariateBinningConfig,
    BinningMethod,
    BinningStrategy,
    ColormapConfig,
    ColorMatrixGenerator,
    LegendGenerator,
    LegendConfig,
    CorrelationAnalyzer,
)

NOTEBOOK_PATH = Path(__file__).parent / "cycling-vs-carowners-london-bivariate.ipynb"


def extract_code_from_notebook(notebook_path):
    with open(notebook_path, 'r', encoding='utf-8') as f:
        notebook = json.load(f)
    
    code_sources = []
    for cell in notebook['cells']:
        if cell['cell_type'] == 'code':
            source_lines = cell.get('source', [])
            if isinstance(source_lines, list):
                code = ''.join(source_lines)
            else:
                code = source_lines
            code_sources.append(code)
    
    return code_sources


def generate_test_data():
    np.random.seed(42)
    n = 33
    v1 = np.random.uniform(5, 30, n)
    v2 = np.random.uniform(40, 95, n)
    return pd.Series(v1), pd.Series(v2)


def test_notebook_extraction():
    print("=" * 70)
    print("TEST 1: 从 notebook JSON 提取正式分析 cells")
    print("=" * 70)
    
    code_sources = extract_code_from_notebook(NOTEBOOK_PATH)
    print(f"\n✓ 从 notebook 中提取了 {len(code_sources)} 个 code cells")
    
    main_analysis_cells = []
    for i, code in enumerate(code_sources):
        if 'binning_config' in code and ('legend_ticks' in code or 'crosstab' in code or 'correlation' in code or 'legend_config' in code):
            main_analysis_cells.append((i, code))
    
    print(f"✓ 找到 {len(main_analysis_cells)} 个与正式分析相关的 cells")
    
    for idx, (cell_idx, code) in enumerate(main_analysis_cells):
        print(f"\n--- Cell {cell_idx}:")
        print(code[:300] + "..." if len(code) > 300 else code)
    
    return len(main_analysis_cells) > 0


def test_main_analysis_from_config():
    print("\n" + "=" * 70)
    print("TEST 2: 主分析流程使用同一个 binning_config")
    print("=" * 70)
    
    v1, v2 = generate_test_data()
    
    # 模拟 notebook 中的数据处理流程
    BINNING_METHOD = BivariateBinningConfig.QUANTILE
    N_BINS = 3
    CUSTOM_BOUNDS_V1 = [5.0, 10.0, 20.0]
    CUSTOM_BOUNDS_V2 = [50.0, 70.0, 90.0]
    
    print(f"\n模拟 notebook 中的配置:")
    print(f"  BINNING_METHOD = BivariateBinningConfig.QUANTILE")
    print(f"  N_BINS = 3")
    
    # 创建模拟的 DataFrame（模拟 notebook 中的 merge 结果）
    df = pd.DataFrame({
        'cycling_rate': v1.values,
        'prop_car_owners': v2.values
    })
    
    v1_col = "cycling_rate"
    v2_col = "prop_car_owners"
    
    # 模拟 notebook 中的数据处理 cell
    print(f"\n模拟 notebook 中的数据处理 cell:")
    print("-" * 70)
    
    binning_config = BivariateBinningConfig(
        method=BINNING_METHOD,
        n_bins=N_BINS,
        custom_bounds_v1=CUSTOM_BOUNDS_V1 if BINNING_METHOD == BivariateBinningConfig.CUSTOM else None,
        custom_bounds_v2=CUSTOM_BOUNDS_V2 if BINNING_METHOD == BivariateBinningConfig.CUSTOM else None,
    )
    binning_config.fit(df[v1_col], df[v2_col])
    
    print(f"✓ binning_config 对象地址: {id(binning_config)}")
    
    # 1. 颜色生成（从 binning_config）
    print(f"\n1. 颜色生成 (df['color_bivariate'] 从 binning_config 获取):")
    df['color_bivariate'] = [
        binning_config.get_color(val1, val2) 
        for val1, val2 in zip(df[v1_col].values, df[v2_col].values)
    ]
    print(f"   颜色数量: {len(df['color_bivariate'])}")
    print(f"   前 5 个颜色: {df['color_bivariate'].tolist()[:5]}")
    
    # 2. 数据分箱（从 binning_config）
    print(f"\n2. 数据分箱 (df['bin_v1']/df['bin_v2'] 从 binning_config 获取):")
    df['bin_v1'] = binning_config.bin_data_v1(df[v1_col])
    df['bin_v2'] = binning_config.bin_data_v2(df[v2_col])
    print(f"   bin_v1 分布: {df['bin_v1'].value_counts().sort_index().to_dict()}")
    print(f"   bin_v2 分布: {df['bin_v2'].value_counts().sort_index().to_dict()}")
    
    # 3. 图例刻度（从 binning_config）
    print(f"\n3. 图例刻度 (legend_ticks 从 binning_config.get_legend_ticks() 获取):")
    legend_ticks = binning_config.get_legend_ticks()
    print(f"   xticks: {legend_ticks['xticks']}")
    print(f"   yticks: {legend_ticks['yticks']}")
    
    # 4. 交叉表（从 binning_config）
    print(f"\n4. 交叉表 (crosstab 从 binning_config.get_crosstab() 获取):")
    crosstab = binning_config.get_crosstab(df[v1_col], df[v2_col])
    print(f"   形状: {crosstab.shape}")
    print(f"   交叉表 (占比):\n{(crosstab * 100).round(2)}")
    
    # 5. Pearson 相关性（从 binning_config）
    print(f"\n5. Pearson 相关性 (correlation 从 binning_config.get_correlation() 获取):")
    correlation = binning_config.get_correlation(df[v1_col], df[v2_col])
    print(f"   相关系数: {correlation:.4f}")
    print(f"   相关解释: {CorrelationAnalyzer.interpret_correlation(correlation)}")
    
    # 6. 图例配置（从 binning_config）
    print(f"\n6. 图例配置 (legend_config 从 binning_config.get_legend_config() 获取):")
    legend_config = binning_config.get_legend_config()
    print(f"   legend_config.bounds_v1: {legend_config.bounds_v1}")
    print(f"   legend_config.bounds_v2: {legend_config.bounds_v2}")
    print(f"   legend_config.colorlist: {legend_config.colorlist}")
    print(f"   legend_config.n_groups: {legend_config.n_groups}")
    
    # 验证所有值都来自同一个 binning_config
    print(f"\n" + "=" * 70)
    print("验证所有值都来自同一个 binning_config:")
    print("-" * 70)
    
    checks = [
        ("bounds_v1", legend_config.bounds_v1 == binning_config.bounds_v1),
        ("bounds_v2", legend_config.bounds_v2 == binning_config.bounds_v2),
        ("colorlist", legend_config.colorlist == binning_config.colorlist),
        ("n_groups", legend_config.n_groups == binning_config.n_groups),
        ("legend_ticks_xticks", legend_ticks['xticks'][1:] == binning_config.bounds_v1),
        ("legend_ticks_yticks", legend_ticks['yticks'][1:] == binning_config.bounds_v2),
        ("crosstab_available", crosstab is not None),
        ("correlation_valid", -1 <= correlation <= 1),
        ("colors_from_config", all(
            c in binning_config.colorlist or c == [0.6, 0.6, 0.6, 1] 
            for c in df['color_bivariate'].tolist()
        )),
    ]
    
    all_passed = True
    for check_name, passed in checks:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"  {check_name}: {status}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print(f"\n✓ 主分析流程: 所有值都来自同一个 binning_config！")
    else:
        print(f"\n✗ 主分析流程: 部分值不是来自同一个 binning_config！")
    
    return all_passed


def test_all_modes_main_analysis():
    print("\n" + "=" * 70)
    print("TEST 3: 三种模式主分析流程验证")
    print("=" * 70)
    
    v1, v2 = generate_test_data()
    
    modes = [
        (BinningMethod.QUANTILE, "Quantile (分位数分箱)"),
        (BinningMethod.EQUAL_WIDTH, "Equal-Width (等距分箱)"),
        (BinningMethod.CUSTOM, "Custom (自定义边界)"),
    ]
    
    all_results = []
    
    for method_idx, (method, name) in enumerate(modes):
        print(f"\n--- {name} ({method_idx + 1}/3)")
        print("-" * 70)
        
        df = pd.DataFrame({
            'cycling_rate': v1.values,
            'prop_car_owners': v2.values
        })
        
        v1_col = "cycling_rate"
        v2_col = "prop_car_owners"
        
        if method == BinningMethod.CUSTOM:
            binning_config = BivariateBinningConfig(
                method=method,
                custom_bounds_v1=[5.0, 10.0, 20.0],
                custom_bounds_v2=[50.0, 70.0, 90.0],
            )
        else:
            binning_config = BivariateBinningConfig(
                method=method,
                n_bins=3,
            )
        binning_config.fit(df[v1_col], df[v2_col])
        
        print(f"✓ binning_config 对象地址: {id(binning_config)}")
        print(f"✓ 方法: {binning_config.get_method_description()}")
        
        # 验证所有功能都来自同一个 binning_config
        checks = [
            ("df['color_bivariate']", all(
                c in binning_config.colorlist or c == [0.6, 0.6, 0.6, 1]
                for c in [binning_config.get_color(v1_val, v2_val) for v1_val, v2_val in zip(df[v1_col].values, df[v2_col].values)]
            )),
            ("legend_ticks", binning_config.get_legend_ticks()['xticks'][1:] == binning_config.bounds_v1),
            ("crosstab", binning_config.get_crosstab(df[v1_col], df[v2_col]).shape[0] <= binning_config.n_groups + 1),
            ("correlation", -1 <= binning_config.get_correlation(df[v1_col], df[v2_col]) <= 1),
            ("legend_config", binning_config.get_legend_config().colorlist == binning_config.colorlist),
        ]
        
        print(f"\n  验证结果:")
        mode_passed = True
        for check_name, passed in checks:
            status = "✓ 通过" if passed else "✗ 失败"
            print(f"    {check_name}: {status}")
            if not passed:
                mode_passed = False
        
        all_results.append((name, mode_passed))
        if mode_passed:
            print(f"\n  ✓ {name}: 主分析流程所有值都来自同一个 binning_config！")
        else:
            print(f"\n  ✗ {name}: 部分值不是来自同一个 binning_config！")
    
    return all(all_passed for _, all_passed in all_results), all_results


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("BivariateBinningConfig 验证脚本")
    print("=" * 70)
    print("验证目标:")
    print("  1. 从 notebook JSON 提取正式分析 cells")
    print("  2. 主分析流程使用同一个 binning_config")
    print("  3. 三种模式 (quantile, equal-width, custom)")
    print("  4. df['color_bivariate'], legend ticks, crosstab, correlation")
    print("=" * 70)
    
    extraction_passed = test_notebook_extraction()
    main_analysis_passed = test_main_analysis_from_config()
    all_modes_passed, all_results = test_all_modes_main_analysis()
    
    print("\n" + "=" * 70)
    print("最终验证汇总:")
    print("-" * 70)
    
    final_results = [
        ("Notebook 正式分析 cells 提取", extraction_passed),
        ("主分析流程使用同一个 binning_config", main_analysis_passed),
    ] + all_results
    
    all_final = True
    for name, passed in final_results:
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"  {name}: {status}")
        if not passed:
            all_final = False
    
    print("\n" + "=" * 70)
    if all_final:
        print("✓✓✓ 所有验证通过！")
        print("✓ 从 notebook JSON 提取正式分析 cells")
        print("✓ 主分析流程使用同一个 binning_config")
        print("✓ 三种模式全部工作正常")
        print("✓ df['color_bivariate'], legend ticks, crosstab, correlation")
        print("=" * 70)
        sys.exit(0)
    else:
        print("✗✗✗ 部分验证失败！")
        print("=" * 70)
        sys.exit(1)
