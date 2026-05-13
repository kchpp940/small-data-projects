import os
import sys
import warnings
from pathlib import Path
from typing import Optional, Union, Dict, Any, List
from datetime import datetime

import numpy as np
import pandas as pd

try:
    import geopandas as gpd
    HAS_GEOPANDAS = True
except ImportError:
    HAS_GEOPANDAS = False


class PathResolver:
    def __init__(self, notebook_dir: Optional[Union[str, Path]] = None):
        if notebook_dir is None:
            notebook_dir = Path.cwd()
        self.notebook_dir = Path(notebook_dir)
        self.project_root = self._find_project_root()
        self._config = self._load_config()

    def _find_project_root(self) -> Path:
        current = self.notebook_dir
        for _ in range(10):
            if (current / "README.md").exists() or (current / ".git").exists():
                return current
            if current.parent == current:
                break
            current = current.parent
        return self.notebook_dir

    def _load_config(self) -> Dict[str, Any]:
        config = {"geodata": {"path": None}}
        config_paths = [
            self.project_root / "config.cfg",
            self.project_root / "config.ini",
            self.notebook_dir / "config.cfg",
        ]
        for cfg_path in config_paths:
            if cfg_path.exists():
                try:
                    import configparser
                    parser = configparser.ConfigParser()
                    parser.read(cfg_path)
                    if "geodata" in parser:
                        config["geodata"] = dict(parser["geodata"])
                    break
                except Exception:
                    pass
        return config

    def resolve_path(self, *path_parts: str) -> Path:
        normalized_parts = [self._normalize_separators(p) for p in path_parts]
        path = Path(*normalized_parts)
        if path.is_absolute():
            return path
        if path.exists():
            return path
        nb_path = self.notebook_dir / path
        if nb_path.exists():
            return nb_path
        project_path = self.project_root / path
        if project_path.exists():
            return project_path
        data_dir = self.notebook_dir / "data"
        if data_dir.exists():
            data_path = data_dir / path
            if data_path.exists():
                return data_path
        raw_data_dir = self.notebook_dir / "raw_data"
        if raw_data_dir.exists():
            raw_data_path = raw_data_dir / path
            if raw_data_path.exists():
                return raw_data_path
        if self._config["geodata"].get("path"):
            geo_path = Path(self._config["geodata"]["path"]) / path
            if geo_path.exists():
                return geo_path
        return nb_path

    def _normalize_separators(self, path_str: str) -> str:
        if "\\" in path_str and "/" not in path_str:
            path_str = path_str.replace("\\", "/")
        return path_str


class FontManager:
    FONT_ALIASES = {
        "inter": ["Inter", "inter"],
        "ubuntu": ["Ubuntu", "ubuntu"],
        "raleway": ["Raleway", "raleway"],
        "mandalore": ["Mandalore", "mandalore"],
    }

    def __init__(self, assets_dir: Optional[Union[str, Path]] = None):
        self.assets_dir = Path(assets_dir) if assets_dir else None
        self._font_cache: Dict[str, Optional[str]] = {}

    def find_font(self, font_name: str, weight: str = "Regular") -> Optional[str]:
        cache_key = f"{font_name}_{weight}"
        if cache_key in self._font_cache:
            return self._font_cache[cache_key]
        font_path = self._find_in_assets(font_name, weight)
        if font_path:
            self._font_cache[cache_key] = font_path
            return font_path
        font_path = self._find_in_system(font_name, weight)
        self._font_cache[cache_key] = font_path
        return font_path

    def _find_in_assets(self, font_name: str, weight: str) -> Optional[str]:
        if not self.assets_dir:
            return None
        assets_fonts = self.assets_dir / "fonts"
        if not assets_fonts.exists():
            return None
        aliases = self.FONT_ALIASES.get(font_name.lower(), [font_name])
        for alias in aliases:
            patterns = [
                f"{alias}-{weight}.otf",
                f"{alias}-{weight}.ttf",
                f"{alias}{weight}.otf",
                f"{alias}{weight}.ttf",
                f"{alias}.otf",
                f"{alias}.ttf",
            ]
            for pattern in patterns:
                font_file = assets_fonts / pattern
                if font_file.exists():
                    return str(font_file)
        return None

    def _find_in_system(self, font_name: str, weight: str) -> Optional[str]:
        try:
            from matplotlib import font_manager
            aliases = self.FONT_ALIASES.get(font_name.lower(), [font_name])
            for alias in aliases:
                font_files = font_manager.findSystemFonts(fontpaths=None, fontext="ttf")
                font_files += font_manager.findSystemFonts(fontpaths=None, fontext="otf")
                for font_file in font_files:
                    font_file_lower = font_file.lower()
                    if alias.lower() in font_file_lower and weight.lower() in font_file_lower:
                        return font_file
                for font_file in font_files:
                    if alias.lower() in font_file.lower():
                        return font_file
        except Exception:
            pass
        return None


class DataLoader:
    def __init__(
        self,
        notebook_dir: Optional[Union[str, Path]] = None,
        assets_dir: Optional[Union[str, Path]] = None,
    ):
        self.path_resolver = PathResolver(notebook_dir)
        self.font_manager = FontManager(assets_dir)
        self._sample_data = SampleDataGenerator()

    def read_csv(
        self,
        filepath: str,
        sample_data: Optional[pd.DataFrame] = None,
        warning: bool = True,
        **kwargs,
    ) -> pd.DataFrame:
        resolved_path = self.path_resolver.resolve_path(filepath)
        if resolved_path.exists():
            return pd.read_csv(resolved_path, **kwargs)
        if sample_data is not None:
            if warning:
                warnings.warn(
                    f"File not found: {filepath}. Using sample data instead.",
                    UserWarning,
                )
            return sample_data.copy()
        raise FileNotFoundError(
            f"File not found: {filepath}. "
            f"Please ensure the data file exists or provide sample_data parameter."
        )

    def read_excel(
        self,
        filepath: str,
        sample_data: Optional[pd.DataFrame] = None,
        warning: bool = True,
        **kwargs,
    ) -> pd.DataFrame:
        resolved_path = self.path_resolver.resolve_path(filepath)
        if resolved_path.exists():
            return pd.read_excel(resolved_path, **kwargs)
        if sample_data is not None:
            if warning:
                warnings.warn(
                    f"File not found: {filepath}. Using sample data instead.",
                    UserWarning,
                )
            return sample_data.copy()
        raise FileNotFoundError(
            f"File not found: {filepath}. "
            f"Please ensure the data file exists or provide sample_data parameter."
        )

    def read_geo_file(
        self,
        filepath: str,
        warning: bool = True,
        **kwargs,
    ):
        if not HAS_GEOPANDAS:
            raise ImportError("geopandas is required for reading geospatial files.")
        resolved_path = self.path_resolver.resolve_path(filepath)
        if resolved_path.exists():
            return gpd.read_file(resolved_path, **kwargs)
        raise FileNotFoundError(
            f"Geospatial file not found: {filepath}. "
            f"Geospatial data cannot be substituted with sample data."
        )

    def get_font_properties(self, font_name: str, weight: str = "Regular"):
        try:
            from matplotlib import font_manager
        except ImportError:
            warnings.warn("matplotlib not available, returning None")
            return None
        font_path = self.font_manager.find_font(font_name, weight)
        if font_path:
            return font_manager.FontProperties(fname=font_path)
        return font_manager.FontProperties()

    def get_sample_data(self, data_type: str, **kwargs):
        return self._sample_data.generate(data_type, **kwargs)


class SampleDataGenerator:
    LONDON_BOROUGHS = {
        "E09000001": "City of London",
        "E09000002": "Barking and Dagenham",
        "E09000003": "Barnet",
        "E09000004": "Bexley",
        "E09000005": "Brent",
        "E09000006": "Bromley",
        "E09000007": "Camden",
        "E09000008": "Croydon",
        "E09000009": "Ealing",
        "E09000010": "Enfield",
        "E09000011": "Greenwich",
        "E09000012": "Hackney",
        "E09000013": "Hammersmith and Fulham",
        "E09000014": "Haringey",
        "E09000015": "Harrow",
        "E09000016": "Havering",
        "E09000017": "Hillingdon",
        "E09000018": "Hounslow",
        "E09000019": "Islington",
        "E09000020": "Kensington and Chelsea",
        "E09000021": "Kingston upon Thames",
        "E09000022": "Lambeth",
        "E09000023": "Lewisham",
        "E09000024": "Merton",
        "E09000025": "Newham",
        "E09000026": "Redbridge",
        "E09000027": "Richmond upon Thames",
        "E09000028": "Southwark",
        "E09000029": "Sutton",
        "E09000030": "Tower Hamlets",
        "E09000031": "Waltham Forest",
        "E09000032": "Wandsworth",
        "E09000033": "Westminster",
    }

    def generate(self, data_type: str, **kwargs):
        generators = {
            "cycling_rates": self._cycling_rates,
            "car_ownership": self._car_ownership,
            "london_cycling": self._london_cycling_cleaned,
            "cat_activity": self._cat_activity,
        }
        if data_type not in generators:
            raise ValueError(f"Unknown sample data type: {data_type}")
        return generators[data_type](**kwargs)

    def _cycling_rates(self, **kwargs) -> pd.DataFrame:
        np.random.seed(42)
        ons_codes = list(self.LONDON_BOROUGHS.keys())
        purposes = ["Any", "Travel", "Leisure"]
        frequencies = ["At least once per month", "At least once per week"]
        years = ["2016", "2017", "2018", "2019", "2020", "2021", "2022"]
        rows = []
        for ons_code in ons_codes:
            for purpose in purposes:
                for frequency in frequencies:
                    base_rate = np.random.uniform(5, 25)
                    year_values = {}
                    for i, year in enumerate(years):
                        trend = i * 0.3
                        noise = np.random.uniform(-2, 2)
                        year_values[year] = round(base_rate + trend + noise, 1)
                    rows.append({
                        "ONS Code": ons_code,
                        "Area name": self.LONDON_BOROUGHS[ons_code],
                        "Class": "Local Authority",
                        "Mode": "Cycling",
                        "Purpose": purpose,
                        "Frequency": frequency,
                        **year_values,
                    })
        return pd.DataFrame(rows)

    def _car_ownership(self, **kwargs) -> pd.DataFrame:
        np.random.seed(42)
        ons_codes = list(self.LONDON_BOROUGHS.keys())
        rows = []
        for ons_code in ons_codes:
            total_households = np.random.randint(50000, 200000)
            no_car = int(total_households * np.random.uniform(0.1, 0.4))
            one_car = int(total_households * np.random.uniform(0.3, 0.5))
            two_cars = int(total_households * np.random.uniform(0.15, 0.3))
            three_plus = total_households - no_car - one_car - two_cars
            total_car_owners = one_car + two_cars + three_plus
            prop_car_owners = (total_car_owners / total_households) * 100
            rows.append({
                "LA Code": ons_code,
                "LA Name": self.LONDON_BOROUGHS[ons_code],
                0: no_car,
                1: one_car,
                2: two_cars,
                3: three_plus,
                "total_car_owners": total_car_owners,
                "prop_car_owners": round(prop_car_owners, 2),
            })
        return pd.DataFrame(rows)

    def _london_cycling_cleaned(self, **kwargs) -> pd.DataFrame:
        return self._cycling_rates(**kwargs)

    def _cat_activity(self, **kwargs) -> pd.DataFrame:
        np.random.seed(42)
        cat_ids = [f"Cat{i}" for i in range(1, 11)]
        seasons = ["Summer", "Winter"]
        activities = ["Active", "Lying", "Sitting", "Standing", "Grooming", 
                      "Littering", "Eating", "Scratching"]
        rows = []
        for cat_id in cat_ids:
            for season in seasons:
                total = np.random.randint(400000, 600000)
                row = {
                    "Cat_id": cat_id,
                    "Season": season,
                    "Total": total,
                    "Cat_Age": np.random.choice(["<1", "1-2", "3-5", "6-10", ">10"]),
                    "Cat_Sex": np.random.choice(["M", "F"]),
                    "Area": np.random.choice(["Rural", "Urban"]),
                    "Diet": np.random.choice(["Dry", "Wet", "Mix"]),
                }
                proportions = np.random.dirichlet(np.ones(len(activities)))
                for i, activity in enumerate(activities):
                    count = int(total * proportions[i])
                    row[activity] = count
                    row[f"prop{activity}"] = round(proportions[i] * 100, 1)
                rows.append(row)
        return pd.DataFrame(rows)


class DataReproducibilityManager:
    """
    数据来源与复现状态管理器
    
    用于追踪 notebook 中数据的加载状态，包括：
    - 使用的是本地真实数据还是示例回退数据
    - 缺失的文件列表
    - 回退数据的规模信息
    - 可用的图表范围
    """
    
    def __init__(self):
        self.data_sources: List[Dict[str, Any]] = []
        self.missing_files: List[Dict[str, Any]] = []
        self.sample_data_used: List[Dict[str, Any]] = []
        self.available_charts: List[str] = []
        self.creation_time = datetime.now()
    
    def record_data_source(
        self,
        name: str,
        filepath: Union[str, Path],
        is_sample: bool,
        data_shape: Optional[tuple] = None,
        data_type: Optional[str] = None,
        chart_types: Optional[List[str]] = None,
    ):
        """
        记录数据来源信息
        
        参数:
            name: 数据名称（如 "London cycling rates"）
            filepath: 尝试加载的文件路径
            is_sample: 是否使用了示例回退数据
            data_shape: 数据形状 (rows, columns)
            data_type: 数据类型（如 "csv", "excel", "geospatial"）
            chart_types: 可用图表类型列表
        """
        filepath = str(filepath)
        self.data_sources.append({
            "name": name,
            "filepath": filepath,
            "is_sample": is_sample,
            "data_shape": data_shape,
            "data_type": data_type,
            "recorded_at": datetime.now(),
        })
        
        if is_sample and data_shape:
            self.sample_data_used.append({
                "name": name,
                "filepath": filepath,
                "data_shape": data_shape,
                "data_type": data_type,
            })
        
        if chart_types:
            for chart in chart_types:
                if chart not in self.available_charts:
                    self.available_charts.append(chart)
    
    def record_missing_file(
        self,
        filepath: Union[str, Path],
        data_type: Optional[str] = None,
        impact: Optional[str] = None,
    ):
        """
        记录缺失的文件
        
        参数:
            filepath: 缺失的文件路径
            data_type: 数据类型（如 "csv", "excel", "geospatial"）
            impact: 影响描述（如 "地图图表将被跳过"）
        """
        filepath = str(filepath)
        existing = [f for f in self.missing_files if f["filepath"] == filepath]
        if not existing:
            self.missing_files.append({
                "filepath": filepath,
                "data_type": data_type,
                "impact": impact,
                "recorded_at": datetime.now(),
            })
    
    def add_available_chart(self, chart_type: str):
        """
        添加可用的图表类型
        
        参数:
            chart_type: 图表类型名称
        """
        if chart_type not in self.available_charts:
            self.available_charts.append(chart_type)
    
    def get_status_summary(self) -> Dict[str, Any]:
        """
        获取状态摘要
        """
        using_real_data = any(not d["is_sample"] for d in self.data_sources)
        using_sample_data = any(d["is_sample"] for d in self.data_sources)
        
        return {
            "timestamp": self.creation_time.isoformat(),
            "using_real_data": using_real_data,
            "using_sample_data": using_sample_data,
            "total_data_sources": len(self.data_sources),
            "missing_files_count": len(self.missing_files),
            "sample_data_count": len(self.sample_data_used),
            "available_charts_count": len(self.available_charts),
        }
    
    def display_status(self, include_details: bool = True):
        """
        在 notebook 中显示数据来源与复现状态信息块
        """
        try:
            from IPython.display import display, HTML
            status = self.get_status_summary()
            
            # 构建状态HTML
            html_parts = []
            html_parts.append('<div style="border: 2px solid #e0e0e0; border-radius: 8px; padding: 16px; margin: 16px 0; background-color: #fafafa;">')
            html_parts.append('<h3 style="margin-top: 0; color: #333;">📊 数据来源与复现状态</h3>')
            html_parts.append(f'<p style="color: #666; font-size: 12px; margin: 4px 0;">生成时间: {self.creation_time.strftime("%Y-%m-%d %H:%M:%S")}</p>')
            
            # 数据使用状态
            data_status = []
            if status["using_real_data"]:
                data_status.append('<span style="color: #2e7d32; font-weight: bold;">✅ 使用本地真实数据</span>')
            if status["using_sample_data"]:
                data_status.append('<span style="color: #f57c00; font-weight: bold;">⚠️ 使用示例回退数据</span>')
            if not data_status:
                data_status.append('<span style="color: #999;">暂无数据加载</span>')
            
            html_parts.append(f'<p style="margin: 12px 0; font-size: 14px;">{" &nbsp; | &nbsp; ".join(data_status)}</p>')
            
            # 统计信息
            html_parts.append('<div style="display: flex; gap: 24px; margin: 16px 0; flex-wrap: wrap;">')
            html_parts.append(f'<div style="text-align: center;"><div style="font-size: 24px; font-weight: bold; color: #1976d2;">{status["total_data_sources"]}</div><div style="font-size: 12px; color: #666;">数据源</div></div>')
            html_parts.append(f'<div style="text-align: center;"><div style="font-size: 24px; font-weight: bold; color: #d32f2f;">{status["missing_files_count"]}</div><div style="font-size: 12px; color: #666;">缺失文件</div></div>')
            html_parts.append(f'<div style="text-align: center;"><div style="font-size: 24px; font-weight: bold; color: #f57c00;">{status["sample_data_count"]}</div><div style="font-size: 12px; color: #666;">回退数据</div></div>')
            html_parts.append(f'<div style="text-align: center;"><div style="font-size: 24px; font-weight: bold; color: #388e3c;">{status["available_charts_count"]}</div><div style="font-size: 12px; color: #666;">可用图表</div></div>')
            html_parts.append('</div>')
            
            # 详细信息
            if include_details:
                # 数据来源详情
                if self.data_sources:
                    html_parts.append('<h4 style="margin: 20px 0 8px 0; color: #333; font-size: 14px;">📋 数据来源详情</h4>')
                    html_parts.append('<table style="width: 100%; border-collapse: collapse; font-size: 12px;">')
                    html_parts.append('<tr style="background-color: #f0f0f0;"><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">数据源</th><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">类型</th><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">状态</th><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">规模</th></tr>')
                    
                    for source in self.data_sources:
                        status_badge = '<span style="color: #2e7d32;">真实数据</span>' if not source["is_sample"] else '<span style="color: #f57c00;">示例数据</span>'
                        shape_text = f"{source['data_shape'][0]} 行 × {source['data_shape'][1]} 列" if source["data_shape"] else "-"
                        html_parts.append(f'<tr><td style="padding: 8px; border: 1px solid #ddd;"><strong>{source["name"]}</strong><br><span style="color: #666; font-size: 11px;">{source["filepath"]}</span></td><td style="padding: 8px; border: 1px solid #ddd;">{source.get("data_type", "-")}</td><td style="padding: 8px; border: 1px solid #ddd;">{status_badge}</td><td style="padding: 8px; border: 1px solid #ddd;">{shape_text}</td></tr>')
                    
                    html_parts.append('</table>')
                
                # 缺失文件
                if self.missing_files:
                    html_parts.append('<h4 style="margin: 20px 0 8px 0; color: #333; font-size: 14px;">⚠️ 缺失文件</h4>')
                    html_parts.append('<table style="width: 100%; border-collapse: collapse; font-size: 12px;">')
                    html_parts.append('<tr style="background-color: #fff3e0;"><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">文件路径</th><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">类型</th><th style="text-align: left; padding: 8px; border: 1px solid #ddd;">影响</th></tr>')
                    
                    for missing in self.missing_files:
                        html_parts.append(f'<tr><td style="padding: 8px; border: 1px solid #ddd; color: #d32f2f;">{missing["filepath"]}</td><td style="padding: 8px; border: 1px solid #ddd;">{missing.get("data_type", "-")}</td><td style="padding: 8px; border: 1px solid #ddd;">{missing.get("impact", "-")}</td></tr>')
                    
                    html_parts.append('</table>')
                
                # 可用图表
                if self.available_charts:
                    html_parts.append('<h4 style="margin: 20px 0 8px 0; color: #333; font-size: 14px;">📈 可用图表</h4>')
                    html_parts.append('<div style="display: flex; flex-wrap: wrap; gap: 8px;">')
                    for chart in self.available_charts:
                        html_parts.append(f'<span style="background-color: #e3f2fd; color: #1565c0; padding: 4px 12px; border-radius: 16px; font-size: 12px;">{chart}</span>')
                    html_parts.append('</div>')
                
                # 复现提示
                if status["using_sample_data"] or status["missing_files_count"] > 0:
                    html_parts.append('<h4 style="margin: 20px 0 8px 0; color: #333; font-size: 14px;">💡 复现提示</h4>')
                    html_parts.append('<div style="background-color: #fff8e1; padding: 12px; border-radius: 4px; font-size: 12px; line-height: 1.6;">')
                    
                    if status["using_sample_data"]:
                        html_parts.append('<strong>部分图表使用示例数据：</strong>示例数据规模有限，部分图表可能显示不完整或结果与原实验不同。<br>')
                    
                    if status["missing_files_count"] > 0:
                        html_parts.append(f'<strong>{status["missing_files_count"]} 个文件缺失：</strong>请参考 notebook 中的数据下载说明，获取原始数据后重新运行。<br>')
                    
                    html_parts.append('<strong>完整复现：</strong>确保所有数据文件存在并位于正确路径，可获得与原实验一致的结果。')
                    html_parts.append('</div>')
            
            html_parts.append('</div>')
            
            display(HTML(''.join(html_parts)))
            
        except ImportError:
            # 非 notebook 环境，使用普通打印
            status = self.get_status_summary()
            print("=" * 60)
            print("📊 数据来源与复现状态")
            print("=" * 60)
            print(f"生成时间: {self.creation_time.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if status["using_real_data"]:
                print("✅ 使用本地真实数据")
            if status["using_sample_data"]:
                print("⚠️ 使用示例回退数据")
            
            print(f"\n数据源: {status['total_data_sources']}")
            print(f"缺失文件: {status['missing_files_count']}")
            print(f"回退数据: {status['sample_data_count']}")
            print(f"可用图表: {status['available_charts_count']}")
            
            if include_details:
                if self.data_sources:
                    print("\n📋 数据来源详情:")
                    for source in self.data_sources:
                        status_text = "真实数据" if not source["is_sample"] else "示例数据"
                        shape_text = f"{source['data_shape'][0]} 行 × {source['data_shape'][1]} 列" if source["data_shape"] else "-"
                        print(f"  - {source['name']}: {status_text} ({shape_text})")
                
                if self.missing_files:
                    print("\n⚠️ 缺失文件:")
                    for missing in self.missing_files:
                        impact = f" - {missing['impact']}" if missing.get("impact") else ""
                        print(f"  - {missing['filepath']}{impact}")
                
                if self.available_charts:
                    print("\n📈 可用图表:")
                    for chart in self.available_charts:
                        print(f"  - {chart}")
            
            print("=" * 60)


def create_loader(
    notebook_dir: Optional[Union[str, Path]] = None,
    assets_dir: Optional[Union[str, Path]] = None,
) -> DataLoader:
    if notebook_dir is None:
        notebook_dir = Path.cwd()
    if assets_dir is None:
        notebook_path = Path(notebook_dir)
        for _ in range(5):
            assets_candidate = notebook_path / "assets"
            if assets_candidate.exists():
                assets_dir = assets_candidate
                break
            if notebook_path.parent == notebook_path:
                break
            notebook_path = notebook_path.parent
    return DataLoader(notebook_dir=notebook_dir, assets_dir=assets_dir)


__all__ = ["DataLoader", "PathResolver", "FontManager", "SampleDataGenerator", "create_loader", "DataReproducibilityManager"]
