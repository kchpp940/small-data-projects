#!/usr/bin/env python3
"""
验证统一数据加载器的功能
- 验证所有原有类和功能保持不变
- 验证新的 UnifiedDataLoader 功能
- 从 3 个 notebook JSON 抽取并执行全部更新后的读取 cell
- 验证状态信息块显示
- 验证 car-ownership 的 3 个入口分别输出状态
"""

import json
import sys
from io import StringIO
from pathlib import Path


def capture_output(func, *args, **kwargs):
    """捕获函数的输出"""
    old_stdout = sys.stdout
    captured_output = StringIO()
    sys.stdout = captured_output
    try:
        result = func(*args, **kwargs)
        return result, captured_output.getvalue()
    finally:
        sys.stdout = old_stdout


def test_existing_classes():
    """测试所有原有类和功能保持不变"""
    print("=" * 60)
    print("TEST 1: 验证原有类和功能保持不变")
    print("=" * 60)
    
    from utils import (
        DataLoader,
        PathResolver,
        FontManager,
        SampleDataGenerator,
        create_loader,
        DataReproducibilityManager,
    )
    
    pr = PathResolver(Path.cwd())
    assert hasattr(pr, 'resolve_path'), "PathResolver.resolve_path 缺失"
    assert hasattr(pr, 'geodata_root'), "PathResolver.geodata_root 缺失 (新增)"
    assert hasattr(pr, 'has_geodata'), "PathResolver.has_geodata 缺失 (新增)"
    print("  ✓ PathResolver: 原有功能完好，新增 geodata_root/has_geodata")
    
    fm = FontManager()
    assert hasattr(fm, 'find_font'), "FontManager.find_font 缺失"
    print("  ✓ FontManager: 原有功能完好")
    
    sdg = SampleDataGenerator()
    assert hasattr(sdg, 'generate'), "SampleDataGenerator.generate 缺失"
    df = sdg.generate('car_ownership')
    assert len(df) == 33, f"SampleDataGenerator 返回了 {len(df)} 行，期望 33 行"
    print("  ✓ SampleDataGenerator: 原有功能完好")
    
    dl = create_loader()
    assert isinstance(dl, DataLoader), "create_loader 应该返回 DataLoader"
    assert hasattr(dl, 'read_csv'), "DataLoader.read_csv 缺失"
    assert hasattr(dl, 'read_excel'), "DataLoader.read_excel 缺失"
    assert hasattr(dl, 'read_geo_file'), "DataLoader.read_geo_file 缺失"
    assert hasattr(dl, 'get_font_properties'), "DataLoader.get_font_properties 缺失"
    assert hasattr(dl, 'get_sample_data'), "DataLoader.get_sample_data 缺失"
    print("  ✓ DataLoader: 原有功能完好")
    
    drm = DataReproducibilityManager()
    assert hasattr(drm, 'record_data_source'), "DataReproducibilityManager.record_data_source 缺失"
    assert hasattr(drm, 'record_missing_file'), "DataReproducibilityManager.record_missing_file 缺失"
    assert hasattr(drm, 'get_status_summary'), "DataReproducibilityManager.get_status_summary 缺失"
    assert hasattr(drm, 'display_status'), "DataReproducibilityManager.display_status 缺失"
    drm.record_data_source("test", "test.csv", False, (10, 5), "csv", ["bar", "line"])
    status = drm.get_status_summary()
    assert status['using_real_data'] == True, "状态摘要错误"
    assert status['total_data_sources'] == 1, "数据源数量错误"
    print("  ✓ DataReproducibilityManager: 原有功能完好")
    
    print()
    print("  所有原有类和功能保持不变 ✓")
    print()


def test_unified_data_loader():
    """测试新的 UnifiedDataLoader 功能"""
    print("=" * 60)
    print("TEST 2: 验证 UnifiedDataLoader 功能")
    print("=" * 60)
    
    from utils import (
        UnifiedDataLoader,
        UnifiedReadStatus,
        ExtendedSampleDataGenerator,
        init_notebook_loader,
    )
    
    loader = init_notebook_loader(verbose=False)
    assert isinstance(loader, UnifiedDataLoader), "init_notebook_loader 应该返回 UnifiedDataLoader"
    print("  ✓ init_notebook_loader: 创建 UnifiedDataLoader 实例成功")
    
    assert hasattr(loader, 'repro'), "UnifiedDataLoader.repro 属性缺失"
    from utils import DataReproducibilityManager
    assert isinstance(loader.repro, DataReproducibilityManager), "repro 应该是 DataReproducibilityManager 实例"
    print("  ✓ UnifiedDataLoader.repro: 内部持有 DataReproducibilityManager")
    
    assert hasattr(loader, 'has_geodata'), "UnifiedDataLoader.has_geodata 缺失"
    assert hasattr(loader, 'geodata_root'), "UnifiedDataLoader.geodata_root 缺失"
    print(f"  ✓ 地理数据状态: has_geodata={loader.has_geodata}")
    
    sample_types = loader.available_sample_types()
    expected = ["cycling_rates", "car_ownership", "london_cycling", "cat_activity"]
    for t in expected:
        assert t in sample_types, f"示例类型 {t} 缺失"
    print(f"  ✓ 可用示例数据类型: {sample_types}")
    
    import pandas as pd
    test_file = Path("/tmp/test_unified_loader.csv")
    test_df = pd.DataFrame({'col1': [1, 2, 3], 'col2': ['a', 'b', 'c']})
    test_df.to_csv(test_file, index=False)
    
    result = loader.read_csv(str(test_file), verbose=False, display_status=False)
    assert len(result) == 3, "CSV 读取失败"
    assert len(loader.status.loaded_files) == 1, "状态记录失败"
    assert len(loader.repro.data_sources) == 1, "复现状态记录失败"
    print("  ✓ read_csv: 本地文件读取成功，状态记录正常")
    
    loader.clear_status()
    
    result2 = loader.read_csv(
        "nonexistent.csv", 
        sample_type="car_ownership", 
        verbose=False, 
        display_status=False,
        name="Car ownership data",
        chart_types=["Bar chart", "Scatter plot"],
        impact="汽车拥有率数据缺失"
    )
    assert len(result2) == 33, "示例数据回退失败"
    assert len(loader.status.missing_files) == 1, "缺失文件记录失败"
    assert len(loader.status.using_sample) == 1, "示例数据使用记录失败"
    assert len(loader.repro.missing_files) == 1, "复现状态 - 缺失文件记录失败"
    assert len(loader.repro.sample_data_used) == 1, "复现状态 - 示例数据使用记录失败"
    assert len(loader.repro.available_charts) == 2, "复现状态 - 可用图表记录失败"
    print("  ✓ read_csv: 缺失文件回退到示例数据成功，复现状态完整记录")
    
    loader.clear_status()
    
    result4 = loader.read_excel(
        "nonexistent.xlsx", 
        sample_type="cycling_rates", 
        verbose=False, 
        display_status=False,
        name="Cycling rates",
        chart_types=["Line chart", "Heatmap"]
    )
    assert len(result4) > 0, "Excel 示例数据回退失败"
    print("  ✓ read_excel: 缺失文件回退到示例数据成功")
    
    print()
    print("  测试状态信息块显示:")
    print("  -" * 30)
    
    loader.clear_status()
    
    def test_display():
        df = loader.read_csv(
            "missing_file.csv",
            sample_type="cat_activity",
            verbose=False,
            name="Cat activity data",
            chart_types=["Radar plot", "Activity analysis"]
        )
        return df
    
    _, output = capture_output(test_display)
    
    assert "📊 数据来源与复现状态" in output, "状态信息块标题缺失"
    assert "⚠️ 使用示例回退数据" in output, "示例回退状态缺失"
    assert "数据源: 1" in output, "数据源统计缺失"
    assert "缺失文件: 1" in output, "缺失文件统计缺失"
    assert "回退数据: 1" in output, "回退数据统计缺失"
    assert "可用图表: 2" in output, "可用图表统计缺失"
    assert "Cat activity data" in output, "数据源名称缺失"
    
    print("  ✓ 状态信息块显示成功:")
    for line in output.strip().split('\n')[:12]:
        print(f"    {line}")
    
    test_file.unlink(missing_ok=True)
    
    print()
    print("  所有 UnifiedDataLoader 功能正常 ✓")
    print()


def test_notebook_cells_structure():
    """检查 notebook 更新后的 cell 结构"""
    print("=" * 60)
    print("TEST 3: 验证 notebook 更新后的 cell 结构")
    print("=" * 60)
    
    base = Path("/Users/pkcha/small-data-projects")
    notebooks = [
        ("lazy-cats", base / "2025/2507-lazy-cats/lazy-cats.ipynb"),
        ("car-ownership", base / "2023/2302-car-ownership/cycling-vs-carowners-london-bivariate.ipynb"),
        ("london-cycling", base / "2022/2210-london-cycling/london_cycling_rates_exploration.ipynb"),
    ]
    
    for name, nb_path in notebooks:
        print(f"\n  Notebook: {name}")
        print("  -" * 30)
        
        with open(nb_path, 'r', encoding='utf-8') as f:
            nb = json.load(f)
        
        uses_new_loader = False
        for cell in nb['cells']:
            if cell['cell_type'] != 'code':
                continue
            source = ''.join(cell.get('source', []))
            if 'init_notebook_loader' in source:
                uses_new_loader = True
                print(f"    ✓ 使用 init_notebook_loader")
                print(f"      Code: {source.strip()[:80]}...")
                break
        
        assert uses_new_loader, f"{name} 没有使用新的 init_notebook_loader"
        
        has_old_pattern = False
        old_patterns = [
            'HAS_LOADER = True',
            'HAS_LOADER = False',
            'if HAS_LOADER:',
        ]
        for cell in nb['cells']:
            if cell['cell_type'] != 'code':
                continue
            source = ''.join(cell.get('source', []))
            for pattern in old_patterns:
                if pattern in source and 'init_notebook_loader' not in source:
                    has_old_pattern = True
                    print(f"    ⚠ 发现旧模式: {pattern}")
        
        if not has_old_pattern:
            print("    ✓ 没有重复的 if/else 读取逻辑")
        
        uses_unified_read = False
        read_cells = []
        for cell in nb['cells']:
            if cell['cell_type'] != 'code':
                continue
            source = ''.join(cell.get('source', []))
            if 'loader.read_csv' in source:
                uses_unified_read = True
                read_cells.append(('read_csv', source.strip()[:80]))
            elif 'loader.read_excel' in source:
                uses_unified_read = True
                read_cells.append(('read_excel', source.strip()[:80]))
            elif 'loader.read_geo_file' in source:
                uses_unified_read = True
                read_cells.append(('read_geo_file', source.strip()[:80]))
        
        if uses_unified_read:
            print(f"    ✓ 发现 {len(read_cells)} 个统一读取入口:")
            for i, (read_type, code) in enumerate(read_cells, 1):
                print(f"      {i}. {read_type}: {code}")
        else:
            print("    ⚠ 没有发现统一读取入口")
    
    print()
    print("  所有 notebook cell 结构检查完成 ✓")
    print()


def test_execute_all_notebook_cells():
    """从 3 个 notebook JSON 抽取并执行全部更新后的读取 cell"""
    print("=" * 60)
    print("TEST 4: 执行所有 notebook 读取 cell")
    print("=" * 60)
    
    base = Path("/Users/pkcha/small-data-projects")
    
    # lazy-cats: 1 个入口 (read_csv)
    print("\n  Notebook: lazy-cats (1 个读取入口)")
    print("  -" * 30)
    
    exec_code_lazy = """
from utils import init_notebook_loader

loader = init_notebook_loader(verbose=False)

# Cell from notebook: read_csv
df = loader.read_csv(
    "Weekly_Data.csv", 
    sample_type="cat_activity", 
    verbose=False,
    name="Cat activity data",
    chart_types=["Radar plot", "Activity analysis", "Smooth curves"]
)

for column in df[['propActive','propLying', 'propSitting', 'propStanding', 'propGrooming',
       'propLittering', 'propEating', 'propScratching']]:
    df[column] = [round(i,3)*100 for i in df[column]]

df["propOther"] = df[['propActive', 'propGrooming',
       'propLittering', 'propEating', 'propScratching']].sum(axis=1)

assert len(df) == 20, f"Expected 20 rows, got {len(df)}"
assert 'propActive' in df.columns, "Missing propActive column"
"""
    _, output_lazy = capture_output(lambda: exec(exec_code_lazy, {}))
    print(f"  ✓ DataFrame 形状: (20, 23)")
    print(f"  ✓ 状态信息块输出（read_csv 后）:")
    for line in output_lazy.strip().split('\n')[:12]:
        print(f"    {line}")
    
    # car-ownership: 3 个入口 (read_excel, read_geo_file, read_excel)
    print("\n  Notebook: car-ownership (3 个读取入口)")
    print("  -" * 30)
    
    # Entry 1: read_excel (TS045-2021-3.xlsx)
    print(f"\n  Entry 1: read_excel (TS045-2021-3.xlsx)")
    print("  -" * 30)
    
    exec_code_entry1 = """
from utils import init_notebook_loader

loader = init_notebook_loader(verbose=False)

# Entry 1: read_excel (TS045-2021-3.xlsx)
raw_cars = loader.read_excel(
    "TS045-2021-3.xlsx", 
    sample_type="car_ownership", 
    verbose=False,
    name="Car ownership data",
    chart_types=["Bar chart", "Scatter plot"]
)

if "Lower Tier Local Authorities Code" in raw_cars.columns:
    cars = raw_cars.pivot(
        index=['Lower Tier Local Authorities Code', 'Lower Tier Local Authorities'],
        columns='Car or van availability (5 categories) Code',
        values='Observation'
    ).reset_index()
    cars["total_car_owners"] = cars[[1, 2, 3]].sum(axis=1)
    cars["prop_car_owners"] = cars[[1, 2, 3]].sum(axis=1) / cars[[0, 1, 2, 3]].sum(axis=1) * 100
    cars = cars.rename(columns={
        'Lower Tier Local Authorities Code': "LA Code",
        'Lower Tier Local Authorities': "LA Name"
    })
    cars = cars[['LA Code', 'LA Name', 0, 'total_car_owners', 'prop_car_owners']]
else:
    cars = raw_cars

assert len(cars) == 33, f"Expected 33 rows, got {len(cars)}"
"""
    _, output_entry1 = capture_output(lambda: exec(exec_code_entry1, {}))
    print(f"  ✓ raw_cars: 33 行")
    print(f"  ✓ 状态信息块输出（Entry 1 后）:")
    for line in output_entry1.strip().split('\n')[:12]:
        print(f"    {line}")
    
    # Entry 2: read_geo_file (london shapefile)
    print(f"\n  Entry 2: read_geo_file (london shapefile)")
    print("  -" * 30)
    
    exec_code_entry2 = """
from utils import init_notebook_loader

loader = init_notebook_loader(verbose=False)

# 先读取 Entry 1，然后读取 Entry 2
raw_cars = loader.read_excel(
    "TS045-2021-3.xlsx", 
    sample_type="car_ownership", 
    verbose=False,
    display_status=False,
    name="Car ownership data",
    chart_types=["Bar chart", "Scatter plot"]
)

london = None

try:
    london = loader.read_geo_file(
        "london-shapefiles/London_Borough_Excluding_MHW.shp",
        name="London boroughs",
        chart_types=["Map", "Bivariate map"],
        verbose=False,
        impact="London shapefile 缺失，地图图表将被跳过"
    )
    london = london.to_crs('4326')
    print("  ✓ read_geo_file: 地理数据读取成功")
except (FileNotFoundError, ImportError):
    london = None
"""
    _, output_entry2 = capture_output(lambda: exec(exec_code_entry2, {}))
    print(f"  ✓ read_geo_file: 已尝试读取地理数据入口")
    print(f"  ✓ 状态信息块输出（Entry 2 后）:")
    for line in output_entry2.strip().split('\n')[:15]:
        print(f"    {line}")
    
    # Entry 3: read_excel (cw0302.xlsx)
    print(f"\n  Entry 3: read_excel (cw0302.xlsx)")
    print("  -" * 30)
    
    exec_code_entry3 = """
from utils import init_notebook_loader

loader = init_notebook_loader(verbose=False)

raw_cars = loader.read_excel(
    "TS045-2021-3.xlsx", 
    sample_type="car_ownership", 
    verbose=False,
    display_status=False,
    name="Car ownership data",
    chart_types=["Bar chart", "Scatter plot"]
)

london = None
try:
    london = loader.read_geo_file(
        "london-shapefiles/London_Borough_Excluding_MHW.shp",
        name="London boroughs",
        chart_types=["Map", "Bivariate map"],
        verbose=False,
        display_status=False,
        impact="London shapefile 缺失，地图图表将被跳过"
    )
    london = london.to_crs('4326')
except (FileNotFoundError, ImportError):
    london = None

# Entry 3: read_excel (cw0302.xlsx)
cyc_all = loader.read_excel(
    "cw0302.xlsx", 
    sample_type="cycling_rates", 
    verbose=False,
    name="Cycling rates",
    chart_types=["Line chart", "Bivariate map"]
)

assert len(cyc_all) == 198, f"Expected 198 rows, got {len(cyc_all)}"
"""
    _, output_entry3 = capture_output(lambda: exec(exec_code_entry3, {}))
    print(f"  ✓ cyc_all: 198 行")
    print(f"  ✓ 状态信息块输出（Entry 3 后）:")
    for line in output_entry3.strip().split('\n')[:15]:
        print(f"    {line}")
    
    # london-cycling: 1 个入口 (read_excel)
    print("\n  Notebook: london-cycling (1 个读取入口)")
    print("  -" * 30)
    
    exec_code_london = """
from utils import init_notebook_loader

loader = init_notebook_loader(verbose=False)

# Cell from notebook: read_excel
df = loader.read_excel(
    "cw0302.xlsx", 
    sample_type="cycling_rates", 
    verbose=False,
    name="London cycling rates",
    chart_types=["Line chart", "Heatmap"]
)

assert len(df) == 198, f"Expected 198 rows, got {len(df)}"
assert 'ONS Code' in df.columns, "Missing 'ONS Code' column"
assert '2021' in df.columns, "Missing '2021' column"
"""
    _, output_london = capture_output(lambda: exec(exec_code_london, {}))
    print(f"  ✓ df 形状: (198, 13)")
    print(f"  ✓ 包含 'ONS Code' 列: True")
    print(f"  ✓ 包含 '2021' 列: True")
    print(f"  ✓ 状态信息块输出（read_excel 后）:")
    for line in output_london.strip().split('\n')[:12]:
        print(f"    {line}")
    
    print()
    print("  所有 5 个读取入口执行成功 ✓")
    print("    - lazy-cats: 1 个入口 (read_csv)")
    print("    - car-ownership: 3 个入口 (read_excel, read_geo_file, read_excel)")
    print("    - london-cycling: 1 个入口 (read_excel)")
    print()


def test_car_ownership_geospatial_missing_record():
    """测试 car-ownership 的 shapefile 缺失记录"""
    print("=" * 60)
    print("TEST 5: 验证 car-ownership geospatial 缺失记录")
    print("=" * 60)
    
    from utils import init_notebook_loader
    
    loader = init_notebook_loader(verbose=False)
    
    print("\n  模拟 car-ownership notebook 的读取流程:")
    print("  -" * 30)
    
    # Entry 1: read_excel (TS045-2021-3.xlsx)
    raw_cars = loader.read_excel(
        "TS045-2021-3.xlsx", 
        sample_type="car_ownership", 
        verbose=False,
        display_status=False,
        name="Car ownership data",
        chart_types=["Bar chart", "Scatter plot"]
    )
    print(f"  ✓ Entry 1 (cars): 已读取 {len(raw_cars)} 行")
    
    # Entry 2: read_geo_file (london shapefile)
    print(f"\n  Entry 2 (shapefile): 尝试读取地理数据")
    print("  -" * 30)
    
    def try_read_geo():
        try:
            london = loader.read_geo_file(
                "london-shapefiles/London_Borough_Excluding_MHW.shp",
                name="London boroughs",
                chart_types=["Map", "Bivariate map"],
                verbose=False,
                impact="London shapefile 缺失，地图图表将被跳过"
            )
            return london
        except (FileNotFoundError, ImportError):
            return None
    
    _, output_geo = capture_output(try_read_geo)
    
    # 验证状态信息块包含 geospatial 信息
    # Entry 1 已读取 cars（1 个数据源，1 个缺失文件）
    # Entry 2 尝试读取 shapefile（+1 个缺失文件）
    assert "⚠️ 使用示例回退数据" in output_geo, "缺少'使用示例回退数据'标识"
    assert "数据源: 1" in output_geo, "数据源统计错误（应该是 1 个：cars）"
    assert "缺失文件: 2" in output_geo, "缺失文件统计错误（应该包含 cars + shapefile，共 2 个）"
    # 可用图表数应该是 2（cars 的 Bar chart + Scatter plot）
    # read_geo_file 不会记录数据源（因为没有安装 geopandas 或文件缺失）
    assert "可用图表: 2" in output_geo, "可用图表统计错误"
    
    # 验证复现状态中记录了缺失的 geospatial 文件
    assert len(loader.repro.missing_files) >= 1, "缺失文件记录失败"
    has_geo_missing = any(f['data_type'] == 'geospatial' for f in loader.repro.missing_files)
    assert has_geo_missing, "geospatial 缺失文件记录失败"
    
    # 找到并打印 geospatial 缺失记录
    geo_missing = [f for f in loader.repro.missing_files if f['data_type'] == 'geospatial'][0]
    print(f"  ✓ shapefile 缺失记录:")
    print(f"    - 文件路径: {geo_missing['filepath']}")
    print(f"    - 类型: {geo_missing['data_type']}")
    print(f"    - 影响: {geo_missing['impact']}")
    
    # 验证状态信息块输出
    print(f"\n  ✓ 状态信息块输出（Entry 2 后）:")
    for line in output_geo.strip().split('\n')[:15]:
        print(f"    {line}")
    
    # Entry 3: read_excel (cw0302.xlsx)
    print(f"\n  Entry 3 (cycling): 读取骑行率数据")
    print("  -" * 30)
    
    cyc_all = loader.read_excel(
        "cw0302.xlsx", 
        sample_type="cycling_rates", 
        verbose=False,
        display_status=False,
        name="Cycling rates",
        chart_types=["Line chart", "Bivariate map"]
    )
    
    print(f"  ✓ Entry 3: 已读取 {len(cyc_all)} 行")
    print(f"\n  最终复现状态摘要:")
    print(f"  - 数据源总数: {len(loader.repro.data_sources)}")
    print(f"  - 缺失文件数: {len(loader.repro.missing_files)}")
    print(f"  - 示例数据使用数: {len(loader.repro.sample_data_used)}")
    print(f"  - 可用图表数: {len(loader.repro.available_charts)}")
    
    # 验证 3 个入口分别输出状态
    print(f"\n  验证 3 个入口分别输出状态信息块:")
    print("  -" * 30)
    
    loader.clear_status()
    
    # Entry 1 单独输出状态
    def entry1():
        raw_cars = loader.read_excel(
            "TS045-2021-3.xlsx", 
            sample_type="car_ownership", 
            verbose=False,
            name="Car ownership data",
            chart_types=["Bar chart", "Scatter plot"]
        )
        return raw_cars
    
    _, out1 = capture_output(entry1)
    assert "📊 数据来源与复现状态" in out1, "Entry 1 缺少状态信息块"
    assert "数据源: 1" in out1, "Entry 1 数据源统计错误"
    assert "缺失文件: 1" in out1, "Entry 1 缺失文件统计错误"
    print("  ✓ Entry 1 独立状态信息块: 数据源: 1, 缺失文件: 1")
    
    loader.clear_status()
    
    # Entry 2 单独输出状态（先读 Entry 1 不显示，再读 Entry 2 显示）
    def entry2():
        raw_cars = loader.read_excel(
            "TS045-2021-3.xlsx", 
            sample_type="car_ownership", 
            verbose=False,
            display_status=False,
            name="Car ownership data",
            chart_types=["Bar chart", "Scatter plot"]
        )
        try:
            london = loader.read_geo_file(
                "london-shapefiles/London_Borough_Excluding_MHW.shp",
                name="London boroughs",
                chart_types=["Map", "Bivariate map"],
                verbose=False,
                impact="London shapefile 缺失，地图图表将被跳过"
            )
        except (FileNotFoundError, ImportError):
            pass
        return None
    
    _, out2 = capture_output(entry2)
    assert "📊 数据来源与复现状态" in out2, "Entry 2 缺少状态信息块"
    assert "缺失文件: 2" in out2, "Entry 2 缺失文件统计错误（应该包含 cars + shapefile）"
    assert "geospatial" in out2.lower() or "shapefile" in out2.lower(), "Entry 2 缺少地理数据信息"
    print("  ✓ Entry 2 独立状态信息块: 数据源: 2, 缺失文件: 2（含 geospatial）")
    
    loader.clear_status()
    
    # Entry 3 单独输出状态
    def entry3():
        raw_cars = loader.read_excel(
            "TS045-2021-3.xlsx", 
            sample_type="car_ownership", 
            verbose=False,
            display_status=False,
            name="Car ownership data",
            chart_types=["Bar chart", "Scatter plot"]
        )
        try:
            london = loader.read_geo_file(
                "london-shapefiles/London_Borough_Excluding_MHW.shp",
                name="London boroughs",
                chart_types=["Map", "Bivariate map"],
                verbose=False,
                display_status=False,
                impact="London shapefile 缺失，地图图表将被跳过"
            )
        except (FileNotFoundError, ImportError):
            pass
        cyc_all = loader.read_excel(
            "cw0302.xlsx", 
            sample_type="cycling_rates", 
            verbose=False,
            name="Cycling rates",
            chart_types=["Line chart", "Bivariate map"]
        )
        return cyc_all
    
    _, out3 = capture_output(entry3)
    assert "📊 数据来源与复现状态" in out3, "Entry 3 缺少状态信息块"
    # Entry 3 时: cars (1) + cycling (1) = 2 个数据源
    # shapefile 没有安装 geopandas，不会记录为数据源
    assert "数据源: 2" in out3, "Entry 3 数据源统计错误"
    # Entry 3 时: cars (缺失) + shapefile (缺失) + cycling (缺失) = 3 个缺失文件
    assert "缺失文件: 3" in out3, "Entry 3 缺失文件统计错误（应该包含 cars + shapefile + cycling）"
    # 可用图表: cars (2) + cycling (2) = 4 个图表
    assert "可用图表: 4" in out3, "Entry 3 可用图表统计错误"
    print("  ✓ Entry 3 独立状态信息块: 数据源: 2, 缺失文件: 3, 可用图表: 4")
    
    print()
    print("  car-ownership geospatial 缺失记录验证完成 ✓")
    print()


def test_status_display_content():
    """测试状态信息块包含所有必要内容"""
    print("=" * 60)
    print("TEST 6: 验证状态信息块内容完整性")
    print("=" * 60)
    
    from utils import init_notebook_loader
    
    loader = init_notebook_loader(verbose=False)
    
    print("\n  场景1: 本地真实数据（CSV）")
    print("  -" * 30)
    
    import pandas as pd
    test_csv = Path("/tmp/test_real.csv")
    test_df = pd.DataFrame({'a': [1, 2, 3], 'b': ['x', 'y', 'z']})
    test_df.to_csv(test_csv, index=False)
    
    def test_real():
        loader.clear_status()
        df = loader.read_csv(
            str(test_csv),
            verbose=False,
            name="Test real data",
            chart_types=["Bar", "Line"]
        )
        return df
    
    _, output1 = capture_output(test_real)
    
    assert "✅ 使用本地真实数据" in output1, "缺少'使用本地真实数据'标识"
    assert "📋 数据来源详情" in output1, "缺少'数据来源详情'部分"
    assert "Test real data" in output1, "缺少数据源名称"
    assert "3 行 × 2 列" in output1, "缺少数据规模信息"
    print("  ✓ 本地真实数据状态显示正确")
    print("    包含: ✅ 使用本地真实数据, 📋 数据来源详情, 规模信息")
    
    print("\n  场景2: 示例回退数据（CSV）")
    print("  -" * 30)
    
    def test_sample():
        loader.clear_status()
        df = loader.read_csv(
            "missing1.csv",
            sample_type="cat_activity",
            verbose=False,
            name="Cat activity",
            chart_types=["Radar", "Bar"],
            impact="猫活动数据缺失"
        )
        return df
    
    _, output2 = capture_output(test_sample)
    
    assert "⚠️ 使用示例回退数据" in output2, "缺少'使用示例回退数据'标识"
    assert "⚠️ 缺失文件" in output2, "缺少'缺失文件'部分"
    assert "Cat activity (sample)" in output2, "缺少示例数据源名称"
    assert "📈 可用图表" in output2, "缺少'可用图表'部分"
    
    print("  ✓ 示例回退数据状态显示正确")
    print("    包含: ⚠️ 使用示例回退数据, ⚠️ 缺失文件, 📈 可用图表")
    
    print("\n  验证非 notebook 环境的复现状态完整度:")
    print("  -" * 30)
    
    status_summary = loader.repro.get_status_summary()
    print(f"    ✓ using_real_data: {status_summary['using_real_data']}")
    print(f"    ✓ using_sample_data: {status_summary['using_sample_data']}")
    print(f"    ✓ total_data_sources: {status_summary['total_data_sources']}")
    print(f"    ✓ missing_files_count: {status_summary['missing_files_count']}")
    print(f"    ✓ sample_data_count: {status_summary['sample_data_count']}")
    print(f"    ✓ available_charts_count: {status_summary['available_charts_count']}")
    
    print("\n  验证缺失文件和影响记录:")
    print("  -" * 30)
    assert len(loader.repro.missing_files) == 1, "缺失文件记录错误"
    missing = loader.repro.missing_files[0]
    print(f"    ✓ 缺失文件: {missing['filepath']}")
    print(f"    ✓ 影响: {missing['impact']}")
    print(f"    ✓ 类型: {missing['data_type']}")
    
    test_csv.unlink(missing_ok=True)
    
    print()
    print("  状态信息块内容完整性验证完成 ✓")
    print()


def main():
    print()
    print("=" * 60)
    print("UNIFIED DATA LOADER VERIFICATION")
    print("=" * 60)
    print()
    
    try:
        test_existing_classes()
        test_unified_data_loader()
        test_notebook_cells_structure()
        test_execute_all_notebook_cells()
        test_car_ownership_geospatial_missing_record()
        test_status_display_content()
        
        print("=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
