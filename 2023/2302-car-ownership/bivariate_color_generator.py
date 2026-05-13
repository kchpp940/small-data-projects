from enum import Enum
from dataclasses import dataclass
from typing import Optional, List, Tuple, Dict, Any, Union

import numpy as np
import pandas as pd
from generativepy.color import Color
from PIL import ImageColor
from matplotlib.colors import rgb2hex


class BinningMethod(Enum):
    QUANTILE = "quantile"
    EQUAL_WIDTH = "equal_width"
    CUSTOM = "custom"


class BivariateBinningConfig:
    QUANTILE = BinningMethod.QUANTILE
    EQUAL_WIDTH = BinningMethod.EQUAL_WIDTH
    CUSTOM = BinningMethod.CUSTOM

    def __init__(
        self,
        method: BinningMethod,
        n_bins: int = 3,
        custom_bounds_v1: Optional[List[float]] = None,
        custom_bounds_v2: Optional[List[float]] = None,
        colormap: Optional["ColormapConfig"] = None,
    ):
        self.method = method
        self.n_bins = n_bins
        self._custom_bounds_v1 = custom_bounds_v1
        self._custom_bounds_v2 = custom_bounds_v2
        self.colormap = colormap or ColormapConfig()
        
        self._bounds_v1: Optional[List[float]] = None
        self._bounds_v2: Optional[List[float]] = None
        self._colorlist: Optional[List[str]] = None
        self._data_v1: Optional[np.ndarray] = None
        self._data_v2: Optional[np.ndarray] = None
        self._n_groups: Optional[int] = None

    @property
    def bounds_v1(self) -> List[float]:
        if self._bounds_v1 is None:
            raise RuntimeError("Binning config not fitted. Call fit() first.")
        return self._bounds_v1

    @property
    def bounds_v2(self) -> List[float]:
        if self._bounds_v2 is None:
            raise RuntimeError("Binning config not fitted. Call fit() first.")
        return self._bounds_v2

    @property
    def colorlist(self) -> List[str]:
        if self._colorlist is None:
            raise RuntimeError("Binning config not fitted. Call fit() first.")
        return self._colorlist

    @property
    def n_groups(self) -> int:
        if self._n_groups is None:
            raise RuntimeError("Binning config not fitted. Call fit() first.")
        return self._n_groups

    def fit(self, data_v1: Union[pd.Series, np.ndarray, List[float]],
            data_v2: Union[pd.Series, np.ndarray, List[float]]):
        data_v1 = np.asarray(data_v1)
        data_v2 = np.asarray(data_v2)
        self._data_v1 = data_v1
        self._data_v2 = data_v2

        if self.method == BinningMethod.CUSTOM:
            if self._custom_bounds_v1 is None or self._custom_bounds_v2 is None:
                raise ValueError("Custom bounds must be provided for CUSTOM method.")
            self._bounds_v1 = list(self._custom_bounds_v1)
            self._bounds_v2 = list(self._custom_bounds_v2)
        elif self.method == BinningMethod.QUANTILE:
            self._bounds_v1 = BinningStrategy.calculate_quantile_bounds(data_v1, self.n_bins)
            self._bounds_v2 = BinningStrategy.calculate_quantile_bounds(data_v2, self.n_bins)
        elif self.method == BinningMethod.EQUAL_WIDTH:
            self._bounds_v1 = BinningStrategy.calculate_equal_width_bounds(data_v1, self.n_bins)
            self._bounds_v2 = BinningStrategy.calculate_equal_width_bounds(data_v2, self.n_bins)
        else:
            raise ValueError(f"Unknown binning method: {self.method}")

        self._n_groups = len(self._bounds_v1)
        self._colorlist = self.colormap.generate_colorlist(self._bounds_v1)
        return self

    def get_method_description(self) -> str:
        method_names = {
            BinningMethod.QUANTILE: f"分位数分箱 (n={self.n_bins})",
            BinningMethod.EQUAL_WIDTH: f"等距分箱 (n={self.n_bins})",
            BinningMethod.CUSTOM: f"自定义边界",
        }
        return method_names.get(self.method, str(self.method))

    def get_color(self, v1: float, v2: float) -> Union[str, List[float]]:
        return BinningStrategy.get_bivariate_color(v1, v2, self.bounds_v1, self.bounds_v2, self.colorlist)

    def bin_data_v1(self, data: Union[pd.Series, np.ndarray, List[float]]) -> np.ndarray:
        return BinningStrategy.bin_data(np.asarray(data), self.bounds_v1)

    def bin_data_v2(self, data: Union[pd.Series, np.ndarray, List[float]]) -> np.ndarray:
        return BinningStrategy.bin_data(np.asarray(data), self.bounds_v2)

    def get_bin_labels_v1(self) -> List[str]:
        return BinningStrategy.format_bin_labels(self.bounds_v1)

    def get_bin_labels_v2(self) -> List[str]:
        return BinningStrategy.format_bin_labels(self.bounds_v2)

    def get_crosstab(
        self, 
        data_v1: Union[pd.Series, np.ndarray, List[float]],
        data_v2: Union[pd.Series, np.ndarray, List[float]],
        normalize: bool = True
    ) -> pd.DataFrame:
        return CorrelationAnalyzer.get_crosstab(
            data_v1, data_v2, self.bounds_v1, self.bounds_v2, normalize
        )

    def get_correlation(
        self, 
        data_v1: Union[pd.Series, np.ndarray, List[float]],
        data_v2: Union[pd.Series, np.ndarray, List[float]]
    ) -> float:
        return CorrelationAnalyzer.get_pearson_correlation(data_v1, data_v2)

    def get_legend_ticks(self, include_origin: bool = True) -> Dict[str, List[float]]:
        return LegendGenerator.get_ticks(self.bounds_v1, self.bounds_v2, include_origin)

    def get_legend_config(self) -> "LegendConfig":
        return LegendConfig(
            bounds_v1=self.bounds_v1,
            bounds_v2=self.bounds_v2,
            colorlist=self.colorlist,
            n_groups=self.n_groups,
        )


class BinningStrategy:
    
    @staticmethod
    def calculate_quantile_bounds(data: np.ndarray, n_bins: int) -> List[float]:
        data = data[~np.isnan(data)]
        if len(data) == 0:
            return []
        quantiles = np.linspace(0, 1, n_bins + 1)[1:]
        bounds = np.quantile(data, quantiles)
        return [round(float(b), 2) for b in bounds]

    @staticmethod
    def calculate_equal_width_bounds(data: np.ndarray, n_bins: int) -> List[float]:
        data = data[~np.isnan(data)]
        if len(data) == 0:
            return []
        min_val, max_val = np.min(data), np.max(data)
        width = (max_val - min_val) / n_bins
        bounds = [min_val + width * (i + 1) for i in range(n_bins)]
        return [round(float(b), 2) for b in bounds]

    @staticmethod
    def bin_data(data: np.ndarray, bounds: List[float]) -> np.ndarray:
        if len(bounds) == 0:
            return np.zeros_like(data, dtype=int)
        
        bins = np.asarray(bounds)
        bin_indices = np.digitize(data, bins, right=True)
        
        return bin_indices

    @staticmethod
    def format_bin_labels(bounds: List[float]) -> List[str]:
        if len(bounds) == 0:
            return []
        
        labels = []
        prev = float("-inf")
        for i, bound in enumerate(bounds):
            if i == 0:
                labels.append(f"≤ {bound}")
            else:
                labels.append(f"({prev}, {bound}]")
            prev = bound
        labels.append(f"> {bounds[-1]}")
        return labels

    @staticmethod
    def get_bivariate_color(v1: float, v2: float, bounds_v1: List[float], 
                            bounds_v2: List[float], colorlist: List[str]) -> Union[str, List[float]]:
        if np.isnan(v1) or np.isnan(v2) or v1 < 0 or v2 < 0:
            return [0.6, 0.6, 0.6, 1]
        
        num_bounds = len(bounds_v1)
        count = 0
        stop = False
        color = colorlist[-1]
        
        for bound_v1 in bounds_v1:
            for bound_v2 in bounds_v2:
                if not stop and v1 <= bound_v1:
                    if not stop and v2 <= bound_v2:
                        color = colorlist[count]
                        stop = True
                count += 1
        
        return color


class ColormapConfig:
    DEFAULT_COLORS = {
        "lb_color": "#e8e8e8",
        "tl_color": "#73ae80",
        "lr_color": "#5a9178",
        "tr_color": "#2a5a5b",
    }

    def __init__(
        self,
        lb_color: str = None,
        tl_color: str = None,
        lr_color: str = None,
        tr_color: str = None,
    ):
        self.lb_color = lb_color or self.DEFAULT_COLORS["lb_color"]
        self.tl_color = tl_color or self.DEFAULT_COLORS["tl_color"]
        self.lr_color = lr_color or self.DEFAULT_COLORS["lr_color"]
        self.tr_color = tr_color or self.DEFAULT_COLORS["tr_color"]

    def generate_colorlist(self, bounds: List[float]) -> List[str]:
        return ColorMatrixGenerator.get_colorlist(
            bounds, self.lb_color, self.tl_color, self.lr_color, self.tr_color
        )


class ColorMatrixGenerator:
    
    @staticmethod
    def hex_to_Color(hexcode: str) -> Color:
        rgb = ImageColor.getcolor(hexcode, "RGB")
        rgb = [v / 256 for v in rgb]
        return Color(*rgb)

    @staticmethod
    def get_colorlist(
        bounds: List[float],
        lb_color: str,
        tl_color: str,
        lr_color: str,
        tr_color: str,
    ) -> List[str]:
        c00 = ColorMatrixGenerator.hex_to_Color(lb_color)
        c10 = ColorMatrixGenerator.hex_to_Color(tl_color)
        c01 = ColorMatrixGenerator.hex_to_Color(lr_color)
        c11 = ColorMatrixGenerator.hex_to_Color(tr_color)
        
        c00_to_c10 = []
        c01_to_c11 = []
        colorlist = []
        
        num_grps = len(bounds)
        for i in range(num_grps):
            c00_to_c10.append(c00.lerp(c10, 1 / (num_grps - 1) * i))
            c01_to_c11.append(c01.lerp(c11, 1 / (num_grps - 1) * i))
        
        for i in range(num_grps):
            for j in range(num_grps):
                colorlist.append(c00_to_c10[i].lerp(c01_to_c11[i], 1 / (num_grps - 1) * j))
        
        colorlist = [rgb2hex([c.r, c.g, c.b]) for c in colorlist]
        return colorlist


class LegendGenerator:
    
    @staticmethod
    def get_ticks(bounds_v1: List[float], bounds_v2: List[float], 
                  include_origin: bool = True) -> Dict[str, List[float]]:
        xticks = [0] if include_origin else []
        yticks = [0] if include_origin else []
        
        for bound_v2 in bounds_v2:
            for bound_v1 in bounds_v1:
                if include_origin:
                    pass
        
        xticks.extend(bounds_v1)
        yticks.extend(bounds_v2)
        
        return {"xticks": xticks, "yticks": yticks}

    @staticmethod
    def get_colormesh_config(bounds_v1: List[float], bounds_v2: List[float], 
                            colorlist: List[str]) -> Dict[str, Any]:
        return {
            "bounds_v1": bounds_v1,
            "bounds_v2": bounds_v2,
            "colorlist": colorlist,
            "n_groups": len(bounds_v1),
        }


@dataclass
class LegendConfig:
    bounds_v1: List[float]
    bounds_v2: List[float]
    colorlist: List[str]
    n_groups: int

    def get_rectangles(self) -> List[Tuple[int, int, str]]:
        rectangles = []
        count = 0
        for j, _ in enumerate(self.bounds_v2):
            for i, _ in enumerate(self.bounds_v1):
                rectangles.append((i, j, self.colorlist[count]))
                count += 1
        return rectangles


class CorrelationAnalyzer:
    
    @staticmethod
    def get_crosstab(
        data_v1: Union[pd.Series, np.ndarray, List[float]],
        data_v2: Union[pd.Series, np.ndarray, List[float]],
        bounds_v1: List[float],
        bounds_v2: List[float],
        normalize: bool = True
    ) -> pd.DataFrame:
        data_v1 = np.asarray(data_v1)
        data_v2 = np.asarray(data_v2)
        
        bins_v1 = BinningStrategy.bin_data(data_v1, bounds_v1)
        bins_v2 = BinningStrategy.bin_data(data_v2, bounds_v2)
        
        labels_v1 = BinningStrategy.format_bin_labels(bounds_v1)
        labels_v2 = BinningStrategy.format_bin_labels(bounds_v2)
        
        df = pd.DataFrame({
            "bin_v1": bins_v1,
            "bin_v2": bins_v2
        })
        
        crosstab = pd.crosstab(
            df["bin_v1"], 
            df["bin_v2"],
            normalize=normalize
        )
        
        actual_labels_v1 = [labels_v1[i] if i < len(labels_v1) else f"Bin {i}" 
                           for i in crosstab.index]
        actual_labels_v2 = [labels_v2[i] if i < len(labels_v2) else f"Bin {i}" 
                           for i in crosstab.columns]
        
        crosstab.index = actual_labels_v1
        crosstab.columns = actual_labels_v2
        
        return crosstab

    @staticmethod
    def get_pearson_correlation(
        data_v1: Union[pd.Series, np.ndarray, List[float]],
        data_v2: Union[pd.Series, np.ndarray, List[float]]
    ) -> float:
        data_v1 = np.asarray(data_v1)
        data_v2 = np.asarray(data_v2)
        
        df = pd.DataFrame({"v1": data_v1, "v2": data_v2})
        corr = df.corr().iloc[0, 1]
        return float(corr)

    @staticmethod
    def interpret_correlation(corr: float) -> str:
        if corr < -0.5:
            return "较强负相关"
        elif corr < -0.2:
            return "中等负相关"
        elif corr < 0:
            return "弱负相关"
        elif corr < 0.2:
            return "弱正相关"
        elif corr < 0.5:
            return "中等正相关"
        else:
            return "较强正相关"


__all__ = [
    "BinningMethod",
    "BivariateBinningConfig",
    "BinningStrategy",
    "ColormapConfig",
    "ColorMatrixGenerator",
    "LegendGenerator",
    "LegendConfig",
    "CorrelationAnalyzer",
]
