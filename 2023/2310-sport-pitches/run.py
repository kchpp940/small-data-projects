#!/usr/bin/env python
"""
2310-sport-pitches 统一运行入口脚本

完整可复现工作流：
1. 数据文件检查（check）：记录真实数据缺失原因
2. 清理生成文件（reset）：清理 outputs/ 等生成文件
3. 代码验证（verify）：代码质量、编译、逻辑验证
4. 执行 Notebook（主流程）：
   - 真实数据可用 → 提取并 patch 原始 notebook，转换为脚本执行
   - 真实数据缺失或执行失败 → 切换到示例数据模式（fallback）
5. 图表产物输出：统一管理到 outputs/ 目录
6. 运行报告：记录执行状态和数据获取方式
"""

import os
import sys
import argparse
import subprocess
import json
import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.absolute()
NOTEBOOK_PATH = PROJECT_ROOT / "sport-pitches-london.ipynb"
POPULATION_DATA = PROJECT_ROOT / "ukpopestimatesmid2021on2021geographyfinal.xls"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
RUN_REPORT = OUTPUT_DIR / "RUN_REPORT.md"


class RunContext:
    def __init__(self):
        self.mode = "unknown"
        self.dependencies_ok = False
        self.real_shapefile_available = False
        self.real_fishnet_available = False
        self.notebook_executed = False
        self.generated_files = []
        self.warnings = []
        self.errors = []
        self.real_data_missing_reasons = []
        self.used_fallback = False
    
    def can_use_real_data(self):
        return (
            self.dependencies_ok and 
            self.real_shapefile_available
        )


def print_header(title):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def print_step(step, total, title):
    print(f"\n[{step}/{total}] {title}")
    print("-" * 80)


def ensure_output_dir():
    OUTPUT_DIR.mkdir(exist_ok=True)


def write_run_report(context):
    ensure_output_dir()
    
    report_lines = [
        "# 运行报告",
        "",
        f"生成时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## 运行模式",
        "",
    ]
    
    if context.mode == "real":
        report_lines.append("- 模式: 真实数据模式")
    elif context.mode == "sample":
        if context.used_fallback:
            report_lines.append("- 模式: 示例数据模式（fallback - 真实数据不可用）")
        else:
            report_lines.append("- 模式: 示例数据模式")
    else:
        report_lines.append("- 模式: 未知")
    
    report_lines.extend([
        "",
        "## 依赖状态",
        "",
        f"- Python 依赖: {'✅ 满足' if context.dependencies_ok else '❌ 缺失'}",
        f"- 真实 Shapefile: {'✅ 可用' if context.real_shapefile_available else '❌ 缺失'}",
        f"- 真实 Fishnet: {'✅ 可用' if context.real_fishnet_available else '❌ 缺失'}",
        "",
    ])
    
    if context.real_data_missing_reasons:
        report_lines.extend([
            "## 真实数据缺失原因",
            "",
        ])
        for i, reason in enumerate(context.real_data_missing_reasons, 1):
            report_lines.append(f"{i}. {reason}")
        report_lines.append("")
    
    report_lines.extend([
        "## 执行结果",
        "",
        f"- Notebook 执行: {'✅ 成功' if context.notebook_executed else '❌ 未执行/失败'}",
        f"- 生成文件数: {len(context.generated_files)}",
        "",
    ])
    
    if context.generated_files:
        report_lines.extend(["### 生成的文件:", ""])
        for f in context.generated_files:
            report_lines.append(f"- {f}")
        report_lines.append("")
    
    if context.used_fallback:
        report_lines.extend([
            "## Fallback 说明",
            "",
            "由于真实数据不可用，本次运行使用了示例数据模式。",
            "示例数据模式使用模拟的最小 GeoDataFrame 和 OSM 样例数据，",
            "用于验证分析流程和图表生成逻辑。",
            "",
        ])
    
    if context.warnings:
        report_lines.extend(["## 警告", ""])
        for w in context.warnings:
            report_lines.append(f"- {w}")
        report_lines.append("")
    
    if context.errors:
        report_lines.extend(["## 错误", ""])
        for e in context.errors:
            report_lines.append(f"- {e}")
        report_lines.append("")
    
    report_lines.extend([
        "## 必需真实数据说明",
        "",
        "### 1. 人口数据 Excel",
        f"- 路径: {POPULATION_DATA}",
        "- 状态: 已包含在项目中",
        "",
        "### 2. London Borough Shapefile",
        "- 预期路径:",
        "  - config.cfg 中 geodata.path 指定的路径",
        "  - ~/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp",
        "  - <repo_root>/geodata/london-shapefiles/London_Borough_Excluding_MHW.shp",
        "- 来源: https://data.london.gov.uk/dataset/statistical-gis-boundary-files-london",
        "",
        "### 3. Fishnet 网格数据",
        "- 预期文件:",
        "  - london-2000-2000.geojson",
        "  - london-1000-1000.geojson",
        "- 预期目录: <geodata_root>/fishnets/",
        "",
        "### 4. OSM Overpass API",
        "- 用途: 实时获取运动场地数据",
        "- 端点: http://overpass-api.de/api/interpreter",
        "- 注意: 可能受网络或 API 限流影响",
        "",
    ])
    
    with open(RUN_REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    
    print(f"\n  [REPORT] 已保存运行报告: outputs/{RUN_REPORT.name}")


def check_python_dependencies(context):
    print_header("检查 Python 依赖")
    required = [
        ("pandas", "数据处理"),
        ("numpy", "数值计算"),
        ("geopandas", "空间数据"),
        ("matplotlib", "绘图"),
        ("shapely", "几何操作"),
        ("requests", "HTTP 请求"),
        ("palettable", "颜色方案"),
        ("nbformat", "Notebook 格式"),
    ]
    missing = []
    for pkg, desc in required:
        try:
            __import__(pkg)
            print(f"  [OK] {pkg:12s} - {desc}")
        except ImportError:
            missing.append(pkg)
            print(f"  [MISSING] {pkg:12s} - {desc}")
    
    if missing:
        context.errors.append(f"缺少 Python 依赖: {', '.join(missing)}")
        context.real_data_missing_reasons.append(
            f"Python 依赖缺失: {', '.join(missing)}。请运行: pip install " + " ".join(missing)
        )
        print(f"\n[ERROR] 缺少以下依赖: {', '.join(missing)}")
        return False
    
    context.dependencies_ok = True
    return True


def find_geodata_root():
    config_file = PROJECT_ROOT.parent.parent / "config.cfg"
    candidates = []
    
    if config_file.exists():
        try:
            import configparser
            config = configparser.ConfigParser()
            config.read(config_file)
            if "geodata" in config and "path" in config["geodata"]:
                candidates.append(Path(config["geodata"]["path"]))
        except Exception:
            pass
    
    candidates.extend([
        Path.home() / "geodata",
        PROJECT_ROOT.parent.parent / "geodata",
    ])
    
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def check_real_data_files(context):
    print_header("检查真实数据文件")
    
    ensure_output_dir()
    
    if POPULATION_DATA.exists():
        print(f"  [OK] 人口数据: {POPULATION_DATA.name}")
    else:
        context.errors.append(f"人口数据文件不存在: {POPULATION_DATA}")
        context.real_data_missing_reasons.append(
            f"人口数据文件缺失: {POPULATION_DATA.name}（应该包含在项目中）"
        )
        return False
    
    gdata_root = find_geodata_root()
    
    if gdata_root:
        print(f"  [INFO] Geodata 根目录: {gdata_root}")
        
        shapefile_path = gdata_root / "london-shapefiles" / "London_Borough_Excluding_MHW.shp"
        if shapefile_path.exists():
            print(f"  [OK] Shapefile: {shapefile_path.relative_to(gdata_root)}")
            context.real_shapefile_available = True
        else:
            context.real_data_missing_reasons.append(
                "Shapefile 缺失。需要下载 London Borough 边界数据放到 geodata/london-shapefiles/"
            )
            print(f"  [MISSING] Shapefile: {shapefile_path.relative_to(gdata_root)}")
        
        fishnet_paths = [
            gdata_root / "fishnets" / "london-2000-2000.geojson",
            gdata_root / "fishnets" / "london-1000-1000.geojson",
        ]
        fishnet_exists = [p.exists() for p in fishnet_paths]
        if all(fishnet_exists):
            print(f"  [OK] Fishnet 网格数据: 2 个文件")
            context.real_fishnet_available = True
        else:
            missing = [p.name for p, e in zip(fishnet_paths, fishnet_exists) if not e]
            context.real_data_missing_reasons.append(
                f"Fishnet 网格数据缺失: {', '.join(missing)}。需要预先生成或获取"
            )
            print(f"  [MISSING] Fishnet: {', '.join(missing)}")
    else:
        context.real_data_missing_reasons.append(
            "未找到 geodata 根目录。请创建 config.cfg 配置 geodata.path，或在 ~/geodata/ 放置数据"
        )
        print(f"  [MISSING] 未找到 geodata 根目录")
    
    if not NOTEBOOK_PATH.exists():
        context.errors.append(f"Notebook 文件不存在: {NOTEBOOK_PATH}")
        return False
    else:
        print(f"  [OK] Notebook: {NOTEBOOK_PATH.name}")
    
    if context.real_data_missing_reasons:
        print(f"\n[INFO] 发现 {len(context.real_data_missing_reasons)} 个真实数据缺失问题")
        print("       将尝试使用真实数据模式执行，失败时自动切换到示例数据模式")
    
    return True


def reset_generated_files():
    print_header("清理生成的文件")
    
    ensure_output_dir()
    
    cleaned = []
    
    for f in OUTPUT_DIR.glob("*"):
        if f.is_file():
            try:
                f.unlink()
                cleaned.append(f"outputs/{f.name}")
            except Exception:
                pass
    
    for f in PROJECT_ROOT.glob("*_patched.ipynb"):
        try:
            f.unlink()
            cleaned.append(f.name)
        except Exception:
            pass
    
    for f in PROJECT_ROOT.glob("*_executed.ipynb"):
        try:
            f.unlink()
            cleaned.append(f.name)
        except Exception:
            pass
    
    for f in PROJECT_ROOT.glob("*.png"):
        try:
            f.unlink()
            cleaned.append(f.name)
        except Exception:
            pass
    
    if cleaned:
        print(f"  [OK] 已清理: {', '.join(cleaned)}")
    else:
        print(f"  [OK] 工作区已是干净状态")
    
    return True


def verify_notebook_code(context):
    print_header("Notebook 代码质量验证")
    
    verify_script = PROJECT_ROOT / "verify_notebook_code.py"
    if verify_script.exists():
        result = subprocess.run(
            [sys.executable, str(verify_script)], 
            cwd=str(PROJECT_ROOT),
            capture_output=False
        )
        if result.returncode != 0:
            context.warnings.append("代码质量验证发现问题")
            return False
        return True
    else:
        print("[WARNING] verify_notebook_code.py 不存在，跳过")
        return True


def verify_notebook_compile(context):
    print_header("Notebook 代码编译验证")
    
    verify_script = PROJECT_ROOT / "verify_compile.py"
    if verify_script.exists():
        result = subprocess.run(
            [sys.executable, str(verify_script)], 
            cwd=str(PROJECT_ROOT),
            capture_output=False
        )
        if result.returncode != 0:
            context.errors.append("代码编译验证失败")
            return False
        return True
    else:
        print("[WARNING] verify_compile.py 不存在，跳过")
        return True


def verify_logic(context):
    print_header("逻辑验证")
    
    verify_script = PROJECT_ROOT / "verify_fix.py"
    if verify_script.exists():
        result = subprocess.run(
            [sys.executable, str(verify_script)], 
            cwd=str(PROJECT_ROOT),
            capture_output=False
        )
        if result.returncode != 0:
            context.warnings.append("逻辑验证发现问题")
            return False
        return True
    else:
        print("[WARNING] verify_fix.py 不存在，跳过")
        return True


def extract_and_patch_notebook():
    """
    从原始 notebook 提取代码并 patch，转换为 Python 脚本
    
    Patch 内容：
    1. 添加非交互后端设置
    2. 替换 Windows 字体路径
    3. 重定向 savefig 到 outputs/
    4. 为 geodata 路径添加容错
    """
    print_header("提取并 Patch 原始 Notebook")
    
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = json.load(f)
    
    code_cells = []
    for i, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") == "code":
            source = "".join(cell.get("source", []))
            code_cells.append((i, source))
    
    script_lines = [
        "#!/usr/bin/env python",
        "#",
        "# 自动从 sport-pitches-london.ipynb 提取并 patch",
        f"# 生成时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "#",
        "# Patch 内容：",
        "# 1. 设置非交互后端 Agg",
        "# 2. 替换 Windows 字体路径为跨平台可用字体",
        "# 3. 重定向 savefig 到 outputs/ 目录",
        "# 4. 添加容错处理",
        "#",
        "",
        "import matplotlib",
        "matplotlib.use('Agg')",
        "print('[PATCH] 设置非交互后端: Agg')",
        "",
    ]
    
    patches_applied = []
    
    for cell_idx, source in code_cells:
        patched = source
        
        if "C:\\\\WINDOWS\\\\Fonts" in patched:
            patched = patched.replace(
                "C:\\\\WINDOWS\\\\Fonts\\\\Inter-Bold.ttf",
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
            ).replace(
                "C:\\\\WINDOWS\\\\Fonts\\\\Inter-SemiBold.otf",
                "/System/Library/Fonts/Supplemental/Arial.ttf"
            ).replace(
                "C:\\\\WINDOWS\\\\Fonts\\\\Inter-Regular.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf"
            )
            if "字体" not in patches_applied:
                patches_applied.append("字体")
        
        if 'plt.savefig("' in patched or "plt.savefig('" in patched:
            patched = patched.replace(
                'plt.savefig("gyms_in_london.png"',
                'plt.savefig("outputs/gyms_in_london.png"'
            ).replace(
                "plt.savefig('gyms_in_london.png'",
                "plt.savefig('outputs/gyms_in_london.png'"
            )
            if "savefig" not in patches_applied:
                patches_applied.append("savefig 重定向")
        
        script_lines.append(f"# === Cell {cell_idx} ===")
        script_lines.append(patched)
        if not patched.endswith("\n"):
            script_lines.append("")
    
    if patches_applied:
        for patch in patches_applied:
            print(f"  [PATCH] {patch}")
    
    ensure_output_dir()
    script_path = OUTPUT_DIR / "real_data_run.py"
    
    with open(script_path, "w", encoding="utf-8") as f:
        f.write("\n".join(script_lines))
    
    print(f"  [OK] 已生成 patched 脚本: outputs/{script_path.name}")
    print(f"  [INFO] 共提取 {len(code_cells)} 个 code cell")
    
    return script_path


def create_sample_data_script():
    """
    示例数据模式（fallback）：只有在真实数据不可用时才使用
    
    示例数据包含：
    1. 3 个模拟 borough（正方形多边形）
    2. 模拟人口数据
    3. 模拟 OSM 运动场地数据
    4. 模拟 fishnet 网格
    5. 完整的分析流程和图表输出（通过 OutputManager 统一管理）
    """
    print_header("创建示例数据脚本（Fallback）")
    
    script_content = '''#!/usr/bin/env python
"""
示例数据模式 (Fallback - 真实数据不可用时使用)

使用最小模拟数据验证分析流程。
通过 OutputManager 统一管理输出产物。
"""

import os
import sys
from pathlib import Path

print("=" * 60)
print("  FALLBACK MODE: 示例数据模式")
print("=" * 60)
print()
print("注意：真实数据不可用，使用示例数据。")
print("要使用真实数据，请提供 geodata 文件。")
print()

script_file = Path(__file__).resolve()
current_dir = script_file.parent

project_root = current_dir
for _ in range(5):
    if (project_root / "utils").exists() or (project_root / ".git").exists():
        break
    if project_root.parent == project_root:
        break
    project_root = project_root.parent

notebook_dir = current_dir
if current_dir.name == "outputs":
    notebook_dir = current_dir.parent

if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from utils import init_output_manager

output_manager = init_output_manager(
    notebook_dir=str(notebook_dir),
    output_root=str(notebook_dir / "outputs"),
    script_path="run.py",
    notebook_path="sport-pitches-london.ipynb",
    data_mode="sample",
    verbose=True
)

import pandas as pd
import numpy as np
import geopandas as gpd
from shapely.geometry import Point, Polygon

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from palettable.cartocolors.sequential import Sunset_7

print()
print("=== 使用示例数据模式 ===")
print()

_crs = "EPSG:32630"

boroughs_data = [
    {"GSS_CODE": "E09000001", "NAME": "Westminster", "geometry": Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])},
    {"GSS_CODE": "E09000002", "NAME": "Camden", "geometry": Polygon([(10, 0), (20, 0), (20, 10), (10, 10)])},
    {"GSS_CODE": "E09000003", "NAME": "Islington", "geometry": Polygon([(0, 10), (10, 10), (10, 20), (0, 20)])},
]
london_all = gpd.GeoDataFrame(boroughs_data, crs=_crs)

london = gpd.GeoDataFrame({"geometry": [london_all.union_all()], "index": [0]}, crs=_crs)

print(f"Created {len(london_all)} sample boroughs")
print(london_all[["GSS_CODE", "NAME"]].to_string(index=False))

pop = pd.DataFrame({
    "Code": ["E09000001", "E09000002", "E09000003"],
    "Name": ["Westminster", "Camden", "Islington"],
    "All ages": [260000, 220000, 240000]
})

london_all = pd.merge(london_all, pop, left_on="GSS_CODE", right_on="Code", how="left")
print(f"Population data: {len(pop)} boroughs")

grid_cells = []
for i in range(4):
    for j in range(4):
        x0, y0 = i * 5, j * 5
        grid_cells.append({
            "geometry": Polygon([(x0, y0), (x0+5, y0), (x0+5, y0+5), (x0, y0+5)])
        })
grid2km = gpd.GeoDataFrame(grid_cells, crs=_crs)
grid1km = grid2km.copy()
print(f"Created fishnet: {len(grid2km)} cells")

sample_sports = [
    (1, "tennis", "pitch", 2, 2),
    (2, "soccer", "pitch", 5, 2),
    (3, "basketball", "pitch", 8, 2),
    (4, "fitness", "fitness_centre", 2, 5),
    (5, "tennis", "pitch", 12, 5),
    (6, "soccer", "pitch", 15, 5),
    (7, "fitness", "sports_centre", 2, 12),
    (8, "tennis", "pitch", 5, 15),
    (9, "soccer", "pitch", 8, 18),
    (10, "fitness", "fitness_centre", 12, 12),
]

df_dict = {"id": [], "type": [], "lat": [], "lon": [], "name": [], "leisure": [], "sport": [], "surface": []}
for sid, sport, leisure, x, y in sample_sports:
    df_dict["id"].append(sid)
    df_dict["type"].append("node")
    df_dict["lat"].append(float(y))
    df_dict["lon"].append(float(x))
    df_dict["name"].append(f"Venue_{sid}")
    df_dict["leisure"].append(leisure)
    df_dict["sport"].append(sport)
    df_dict["surface"].append("")

df = pd.DataFrame.from_dict(df_dict)
geometry = [Point(xy) for xy in zip(df["lon"], df["lat"])]
gdf = gpd.GeoDataFrame(df, crs=_crs, geometry=geometry)

gdf.loc[gdf["leisure"]=="golf_course", "sport"] = "golf"
gdf.loc[(gdf["leisure"]=="fitness_centre"), "sport"] = "fitness"

print(f"Sample OSM data: {len(gdf)} venues")
print(gdf[["id", "sport", "leisure"]].to_string(index=False))

gdf = gdf.to_crs(london_all.crs)
_filter = (gdf["leisure"].isin(["pitch", "fitness_centre"]))
borough_merged = gpd.sjoin(gdf[_filter], london_all, how="left")

if "GSS_CODE_right" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["GSS_CODE_right"]
elif "Code_right" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["Code_right"]
elif "GSS_CODE" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["GSS_CODE"]
elif "Code" in borough_merged.columns:
    borough_merged["borough_gss_code"] = borough_merged["Code"]
else:
    raise ValueError("Cannot find GSS_CODE or Code column after sjoin")

print(f"Spatial join: {len(borough_merged)} venues matched")

dissolve = borough_merged.groupby(["borough_gss_code", "sport"])["id"].count().to_frame().unstack()
dissolve.columns = dissolve.columns.droplevel(level=0)
dissolve["total"] = dissolve.sum(axis=1)

print("Venue counts by borough:")
print(dissolve.to_string())

venue_counts_csv = dissolve.copy()
venue_counts_csv.reset_index(inplace=True)

data_to_plot = london_all.copy()

if "borough_gss_code" not in data_to_plot.columns:
    if "GSS_CODE" in data_to_plot.columns:
        data_to_plot["borough_gss_code"] = data_to_plot["GSS_CODE"]
    elif "Code" in data_to_plot.columns:
        data_to_plot["borough_gss_code"] = data_to_plot["Code"]
    else:
        raise ValueError("Cannot find GSS_CODE or Code column in london_all")

dissolve_with_gss = dissolve.reset_index()
data_to_plot = pd.merge(data_to_plot, dissolve_with_gss, on="borough_gss_code", how="left")

for col in ["tennis", "soccer", "basketball", "fitness", "total"]:
    if col in data_to_plot.columns:
        data_to_plot[col] = data_to_plot[col].fillna(0)
    else:
        data_to_plot[col] = 0

data_to_plot = data_to_plot.rename(columns={"total": "total_venues"})
data_to_plot["venues_per_1000"] = np.where(
    data_to_plot["All ages"] > 0,
    data_to_plot["total_venues"] / data_to_plot["All ages"] * 1000,
    np.nan
)
for _type in ["tennis", "soccer", "basketball", "fitness"]:
    data_to_plot[_type + "_per_1000"] = np.where(
        data_to_plot["All ages"] > 0,
        data_to_plot[_type] / data_to_plot["All ages"] * 1000,
        np.nan
    )

print("Data ready for plotting")
print(data_to_plot[["NAME", "total_venues", "venues_per_1000"]].to_string(index=False))

fig, ax = plt.subplots(figsize=(10, 6))

cmap = Sunset_7.mpl_colormap
data_to_plot.plot(ax=ax, column=data_to_plot["venues_per_1000"], cmap=cmap, vmin=0, vmax=0.5)
ax.axis("off")

lgd = fig.add_axes([0.5, 0.9, 0.3, 0.02])
cmappable = ScalarMappable(norm=Normalize(0, 0.5), cmap=cmap)
cb = plt.colorbar(cmappable, cax=lgd, orientation="horizontal")
cb.set_label("venues per 1,000 people")

plt.figtext(0.5, 0.96, "Sports Venues in London (Sample Data)", fontsize=20, ha="center")

output_manager.save_figure(
    chart_name="Sports Venues in London",
    fig=fig,
    filename="gyms_in_london.png",
    source_data=["2023/2310-sport-pitches/ukpopestimatesmid2021on2021geographyfinal.xls"],
    dpi=150,
    bbox_inches="tight",
)
plt.close()

cmap = Sunset_7.mpl_colormap
fig, axs = plt.subplot_mosaic([["tennis", "soccer"], ["basketball", "fitness"]], figsize=(10, 8))
plt.subplots_adjust(left=0.01, bottom=0.03, right=0.99, top=0.95, wspace=0.1, hspace=0.1)

for sport in ["tennis", "soccer", "basketball", "fitness"]:
    col = f"{sport}_per_1000"
    data_to_plot.plot(ax=axs[sport], column=data_to_plot[col], cmap=cmap, vmin=0, vmax=0.3)
    axs[sport].set_title(sport.capitalize())
    axs[sport].axis("off")

output_manager.save_figure(
    chart_name="Sports by Borough - Multi-panel",
    fig=fig,
    filename="sports_by_borough.png",
    source_data=["2023/2310-sport-pitches/ukpopestimatesmid2021on2021geographyfinal.xls"],
    dpi=150,
    bbox_inches="tight",
)
plt.close()

_filter = (gdf["leisure"]=="pitch") & (gdf["sport"]=="soccer")
grid = grid2km.copy()
gdf = gdf.to_crs(grid.crs)
merged = gpd.sjoin(gdf[_filter], grid, how="left")

dissolve = merged.groupby(["index_right"])["id"].count().to_frame()
grid.loc[dissolve.index, "total_fitness"] = dissolve["id"]
grid["total_fitness"] = grid["total_fitness"].fillna(0)

fig, ax = plt.subplots(figsize=(10, 8))
grid.plot(ax=ax, column="total_fitness", alpha=1, zorder=3, cmap="Reds")
london_all.boundary.plot(ax=ax, color="black", linewidth=1, zorder=4)
gdf[_filter].plot(ax=ax, color="blue", markersize=50, zorder=5)
ax.axis("off")
ax.set_title("Soccer Pitches by Grid Cell (Sample Data)")

output_manager.save_figure(
    chart_name="Soccer Pitches by Grid Cell",
    fig=fig,
    filename="fishnet_analysis.png",
    source_data=["2023/2310-sport-pitches/ukpopestimatesmid2021on2021geographyfinal.xls"],
    dpi=150,
    bbox_inches="tight",
)
plt.close()

output_manager.save_csv(
    chart_name="Venue Counts by Borough",
    data=venue_counts_csv,
    filename="venue_counts_by_borough.csv",
    source_data=["2023/2310-sport-pitches/ukpopestimatesmid2021on2021geographyfinal.xls"],
)

print()
print("=" * 60)
print("  SAMPLE DATA RUN COMPLETED SUCCESSFULLY (FALLBACK MODE)")
print("=" * 60)
print()
output_manager.print_summary()
print("Note: This is a fallback run with sample data.")
print("      For real London data, provide geodata files.")
'''
    
    ensure_output_dir()
    
    sample_script_path = OUTPUT_DIR / "sample_data_run.py"
    with open(sample_script_path, "w", encoding="utf-8") as f:
        f.write(script_content)
    
    print(f"  [OK] 已创建示例数据脚本: outputs/{sample_script_path.name}")
    print(f"  [INFO] 脚本使用 OutputManager 统一管理输出")
    return sample_script_path


def execute_script(script_path, context, timeout=600):
    """执行 Python 脚本（更可靠，不依赖 Jupyter kernel）"""
    print_header(f"执行脚本: {script_path.name}")
    
    ensure_output_dir()
    
    print(f"  [INFO] 开始执行 (timeout={timeout}s)...")
    
    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(PROJECT_ROOT),
        capture_output=False,
        text=True
    )
    
    if result.returncode != 0:
        context.errors.append(f"脚本执行失败，返回码: {result.returncode}")
        return False
    
    context.notebook_executed = True
    context.generated_files.append(script_path.name)
    
    print(f"  [OK] 脚本执行完成")
    
    return True


def collect_outputs(context):
    print_header("收集输出产物")
    
    expected = [
        OUTPUT_DIR / "gyms_in_london.png",
        OUTPUT_DIR / "sports_by_borough.png",
        OUTPUT_DIR / "fishnet_analysis.png",
    ]
    
    found = []
    missing = []
    
    for f in expected:
        if f.exists():
            found.append(f)
            size_kb = f.stat().st_size / 1024
            print(f"  [OK] {f.name} ({size_kb:.1f} KB)")
            context.generated_files.append(f.name)
        else:
            missing.append(f.name)
    
    if missing:
        context.warnings.append(f"未生成预期文件: {', '.join(missing)}")
        print(f"  [MISSING] {', '.join(missing)}")
    
    all_outputs = list(OUTPUT_DIR.glob("*"))
    print(f"\n  [SUMMARY] outputs/ 目录共 {len(all_outputs)} 个文件:")
    for f in sorted(all_outputs):
        if f.is_file():
            size_kb = f.stat().st_size / 1024
            print(f"    - {f.name} ({size_kb:.1f} KB)")
    
    return len(missing) == 0


def cmd_check(args):
    context = RunContext()
    print_header("项目完整性检查")
    
    steps = 2
    print_step(1, steps, "检查 Python 依赖")
    check_python_dependencies(context)
    
    print_step(2, steps, "检查真实数据文件")
    check_real_data_files(context)
    
    write_run_report(context)
    
    if context.real_data_missing_reasons:
        print(f"\n[INFO] 真实数据缺失，但示例数据模式可用作 fallback")
        print(f"       运行 'python run.py run' 将：")
        print(f"         1. 尝试使用真实数据执行")
        print(f"         2. 失败时自动切换到示例数据模式（fallback）")
    
    return True


def cmd_reset(args):
    reset_generated_files()
    return True


def cmd_verify(args):
    context = RunContext()
    steps = 3
    
    print_step(1, steps, "Notebook 代码质量验证")
    verify_notebook_code(context)
    
    print_step(2, steps, "Notebook 代码编译验证")
    verify_notebook_compile(context)
    
    print_step(3, steps, "逻辑验证")
    verify_logic(context)
    
    return not context.errors


def cmd_run(args):
    context = RunContext()
    print_header("完整可复现运行")
    
    steps = 7
    
    print_step(1, steps, "检查依赖")
    if not check_python_dependencies(context):
        write_run_report(context)
        return False
    
    print_step(2, steps, "检查真实数据文件")
    check_real_data_files(context)
    
    print_step(3, steps, "清理生成文件")
    reset_generated_files()
    
    print_step(4, steps, "验证代码")
    verify_notebook_code(context)
    verify_notebook_compile(context)
    verify_logic(context)
    
    print_step(5, steps, "准备执行")
    
    script_to_run = None
    
    if context.can_use_real_data():
        print("\n[INFO] 真实数据可用，使用真实数据模式")
        context.mode = "real"
        script_to_run = extract_and_patch_notebook()
    else:
        print("\n[INFO] 真实数据不可用，切换到示例数据模式（fallback）")
        context.mode = "sample"
        context.used_fallback = True
        script_to_run = create_sample_data_script()
    
    if not script_to_run:
        write_run_report(context)
        return False
    
    print_step(6, steps, "执行脚本")
    success = execute_script(script_to_run, context)
    
    if not success and context.mode == "real":
        print("\n[INFO] 真实数据模式执行失败，切换到示例数据模式（fallback）")
        context.mode = "sample"
        context.used_fallback = True
        script_to_run = create_sample_data_script()
        success = execute_script(script_to_run, context)
    
    print_step(7, steps, "收集产物")
    if success:
        collect_outputs(context)
    
    write_run_report(context)
    
    print_header("运行总结")
    print(f"\n  运行模式: ", end="")
    if context.mode == "real":
        print("真实数据模式")
    elif context.mode == "sample":
        if context.used_fallback:
            print("示例数据模式（fallback - 真实数据不可用）")
        else:
            print("示例数据模式")
    else:
        print("未知")
    
    print(f"  依赖检查: {'✅ 通过' if context.dependencies_ok else '❌ 失败'}")
    print(f"  真实 Shapefile: {'✅ 可用' if context.real_shapefile_available else '❌ 缺失'}")
    print(f"  真实 Fishnet:   {'✅ 可用' if context.real_fishnet_available else '❌ 缺失'}")
    print(f"  代码验证: {'✅ 通过' if not context.errors else '⚠️  有问题'}")
    print(f"  脚本执行:      {'✅ 成功' if context.notebook_executed else '❌ 未执行'}")
    print(f"  产物文件:      {len(context.generated_files)} 个")
    
    if context.generated_files:
        print(f"    - {', '.join(context.generated_files)}")
    
    if context.used_fallback:
        print(f"\n  ℹ️  本次使用示例数据模式（fallback）")
        print(f"     真实数据不可用，详情见: outputs/{RUN_REPORT.name}")
    elif context.mode == "real":
        print(f"\n  ✅ 使用真实数据运行完成")
    else:
        print(f"\n  ℹ️  使用示例数据运行完成")
    
    return success


def cmd_all(args):
    return cmd_run(args)


def main():
    parser = argparse.ArgumentParser(
        description="2310-sport-pitches 统一运行入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python run.py check          # 检查依赖和数据文件
  python run.py reset          # 清理生成的文件
  python run.py verify         # 运行所有验证
  python run.py run            # 完整可复现运行（推荐新环境使用）

完整运行流程:
  1. 检查 Python 依赖
  2. 检查真实数据文件 (记录缺失原因)
  3. 清理生成文件
  4. 代码验证 (质量 + 编译 + 逻辑)
  5. 执行:
     - 真实数据可用 → 提取并 patch 原始 notebook 执行
     - 真实数据缺失 → 切换示例数据模式（fallback）
  6. 收集输出产物到 outputs/

示例数据模式 (Fallback):
  - 只有在真实数据不可用时才使用
  - 使用最小 GeoDataFrame + 模拟 OSM 数据
  - 生成完整图表产物验证流程
  - 生成 outputs/RUN_REPORT.md 运行报告
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    subparsers.add_parser("check", help="检查依赖和数据文件")
    subparsers.add_parser("reset", help="清理生成的文件")
    subparsers.add_parser("verify", help="运行所有验证")
    subparsers.add_parser("run", help="完整可复现运行（推荐）")
    subparsers.add_parser("all", help="完整可复现运行（run 的别名）")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    commands = {
        "check": cmd_check,
        "reset": cmd_reset,
        "verify": cmd_verify,
        "run": cmd_run,
        "all": cmd_all,
    }
    
    success = commands[args.command](args)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
