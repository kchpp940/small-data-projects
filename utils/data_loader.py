import os
import sys
import warnings
from pathlib import Path
from typing import Optional, Union, Dict, Any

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
        
        geodata_path = self.path_resolver._config.get("geodata", {}).get("path")
        if geodata_path:
            self.geodata_root = Path(geodata_path)
            self.has_geodata = self.geodata_root.exists()
        else:
            self.geodata_root = None
            self.has_geodata = False

    def read_csv(
        self,
        filepath: str,
        sample_data: Optional[pd.DataFrame] = None,
        sample_type: Optional[str] = None,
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
        
        if sample_type is not None:
            try:
                sample_data = self.get_sample_data(sample_type)
                if warning:
                    warnings.warn(
                        f"File not found: {filepath}. Using generated sample data for '{sample_type}'.",
                        UserWarning,
                    )
                return sample_data
            except ValueError:
                pass
        
        raise FileNotFoundError(
            f"File not found: {filepath}. "
            f"Please ensure the data file exists or provide sample_data/sample_type parameter."
        )

    def read_excel(
        self,
        filepath: str,
        sample_data: Optional[pd.DataFrame] = None,
        sample_type: Optional[str] = None,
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
        
        if sample_type is not None:
            try:
                sample_data = self.get_sample_data(sample_type)
                if warning:
                    warnings.warn(
                        f"File not found: {filepath}. Using generated sample data for '{sample_type}'.",
                        UserWarning,
                    )
                return sample_data
            except ValueError:
                pass
        
        raise FileNotFoundError(
            f"File not found: {filepath}. "
            f"Please ensure the data file exists or provide sample_data/sample_type parameter."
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


def init_notebook_loader(
    notebook_dir: Optional[Union[str, Path]] = None,
    assets_dir: Optional[Union[str, Path]] = None,
    verbose: bool = False,
) -> DataLoader:
    import sys
    
    if notebook_dir is None:
        notebook_dir = Path.cwd()
    
    project_root = Path(notebook_dir)
    for _ in range(10):
        if (project_root / "utils").exists() or (project_root / "README.md").exists():
            break
        if project_root.parent == project_root:
            break
        project_root = project_root.parent
    
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    if assets_dir is None:
        assets_dir = project_root / "assets" if (project_root / "assets").exists() else None
    
    loader = create_loader(notebook_dir=notebook_dir, assets_dir=assets_dir)
    
    if verbose:
        print(f"✅ DataLoader 初始化成功")
        print(f"   Notebook 目录: {notebook_dir}")
        print(f"   项目根目录: {project_root}")
        if assets_dir:
            print(f"   Assets 目录: {assets_dir}")
    
    return loader


__all__ = ["DataLoader", "PathResolver", "FontManager", "SampleDataGenerator", "create_loader", "init_notebook_loader"]
