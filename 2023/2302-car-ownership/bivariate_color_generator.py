from generativepy.color import Color
from PIL import ImageColor
from matplotlib.colors import rgb2hex
import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict, Any


def hex_to_Color(hexcode):
    rgb = ImageColor.getcolor(hexcode, 'RGB')
    rgb = [v/256 for v in rgb]
    rgb = Color(*rgb)
    return rgb


def get_colorlist(bounds, lb_color, tl_color, lr_color, tr_color):
    c00 = hex_to_Color(lb_color)
    c10 = hex_to_Color(tl_color)
    c01 = hex_to_Color(lr_color)
    c11 = hex_to_Color(tr_color)
    c00_to_c10 = []
    c01_to_c11 = []
    colorlist = []

    num_grps = len(bounds)
    for i in range(num_grps):
        c00_to_c10.append(c00.lerp(c10, 1/(num_grps-1) * i))
        c01_to_c11.append(c01.lerp(c11, 1/(num_grps-1) * i))
    for i in range(num_grps):
        for j in range(num_grps):
            colorlist.append(c00_to_c10[i].lerp(c01_to_c11[i], 1/(num_grps-1) * j))

    colorlist = [rgb2hex([c.r, c.g, c.b]) for c in colorlist]
    return colorlist


def get_bivariate_choropleth_color(v1, v2, bounds, colorlist):
    color = '#999999'
    if pd.isna(v1) or pd.isna(v2) or v1 < 0 or v2 < 0:
        return color
    
    n = len(bounds)
    for i in range(n):
        if v1 <= bounds[i]:
            for j in range(n):
                if v2 <= bounds[j]:
                    idx = i * n + j
                    if idx < len(colorlist):
                        color = colorlist[idx]
                    return color
            if v2 > bounds[-1]:
                idx = i * n + (n - 1)
                if idx < len(colorlist):
                    color = colorlist[idx]
                return color
    
    if v1 > bounds[-1]:
        for j in range(n):
            if v2 <= bounds[j]:
                idx = (n - 1) * n + j
                if idx < len(colorlist):
                    color = colorlist[idx]
                return color
        idx = (n - 1) * n + (n - 1)
        if idx < len(colorlist):
            color = colorlist[idx]
    
    return color


class BivariateBinningConfig:
    QUANTILE = "quantile"
    EQUAL_WIDTH = "equal_width"
    CUSTOM = "custom"

    def __init__(
        self,
        method: str = "quantile",
        n_bins: int = 3,
        custom_bounds_v1: Optional[List[float]] = None,
        custom_bounds_v2: Optional[List[float]] = None,
        lb_color: str = '#d8d8d8',
        tl_color: str = '#5ac8c8',
        lr_color: str = '#be64ac',
        tr_color: str = '#3b4994',
    ):
        if method not in [self.QUANTILE, self.EQUAL_WIDTH, self.CUSTOM]:
            raise ValueError(
                f"Method must be one of: {self.QUANTILE}, {self.EQUAL_WIDTH}, {self.CUSTOM}"
            )

        self.method = method
        self.n_bins = n_bins
        self.custom_bounds_v1 = custom_bounds_v1
        self.custom_bounds_v2 = custom_bounds_v2
        self.lb_color = lb_color
        self.tl_color = tl_color
        self.lr_color = lr_color
        self.tr_color = tr_color

        self._bounds_v1: Optional[List[float]] = None
        self._bounds_v2: Optional[List[float]] = None
        self._colorlist: Optional[List[str]] = None
        self._fitted: bool = False

    def fit(self, data_v1: pd.Series, data_v2: pd.Series) -> "BivariateBinningConfig":
        data_v1 = pd.to_numeric(data_v1, errors='coerce').dropna()
        data_v2 = pd.to_numeric(data_v2, errors='coerce').dropna()

        if self.method == self.QUANTILE:
            self._bounds_v1 = self._quantile_bounds(data_v1, self.n_bins)
            self._bounds_v2 = self._quantile_bounds(data_v2, self.n_bins)

        elif self.method == self.EQUAL_WIDTH:
            self._bounds_v1 = self._equal_width_bounds(data_v1, self.n_bins)
            self._bounds_v2 = self._equal_width_bounds(data_v2, self.n_bins)

        elif self.method == self.CUSTOM:
            if self.custom_bounds_v1 is None or self.custom_bounds_v2 is None:
                raise ValueError(
                    "For custom binning, custom_bounds_v1 and custom_bounds_v2 must be provided"
                )
            
            self._validate_custom_bounds(self.custom_bounds_v1, "v1")
            self._validate_custom_bounds(self.custom_bounds_v2, "v2")
            
            if len(self.custom_bounds_v1) != len(self.custom_bounds_v2):
                raise ValueError(
                    f"Custom bounds must have same length: "
                    f"v1 has {len(self.custom_bounds_v1)}, v2 has {len(self.custom_bounds_v2)}"
                )
            
            self._bounds_v1 = list(self.custom_bounds_v1)
            self._bounds_v2 = list(self.custom_bounds_v2)

        if len(self._bounds_v1) != len(self._bounds_v2):
            raise ValueError("Both variables must have the same number of bounds")

        self._colorlist = get_colorlist(
            self._bounds_v1,
            self.lb_color,
            self.tl_color,
            self.lr_color,
            self.tr_color,
        )

        self._fitted = True
        return self

    def _quantile_bounds(self, data: pd.Series, n_bins: int) -> List[float]:
        percentiles = np.linspace(100 / n_bins, 100, n_bins)
        bounds = list(data.quantile(percentiles / 100).values)
        bounds[-1] = max(bounds[-1], data.max())
        return [round(b, 2) for b in bounds]

    def _equal_width_bounds(self, data: pd.Series, n_bins: int) -> List[float]:
        min_val = data.min()
        max_val = data.max()
        bin_width = (max_val - min_val) / n_bins
        bounds = [min_val + bin_width * (i + 1) for i in range(n_bins)]
        bounds[-1] = max_val
        return [round(b, 2) for b in bounds]

    def _check_fitted(self):
        if not self._fitted:
            raise ValueError("Config must be fitted first. Call fit() with data.")

    def _validate_custom_bounds(self, bounds: List[float], var_name: str):
        if not isinstance(bounds, (list, tuple)):
            raise ValueError(
                f"Custom bounds for {var_name} must be a list or tuple, got {type(bounds)}"
            )
        
        if len(bounds) < 2:
            raise ValueError(
                f"Custom bounds for {var_name} must have at least 2 values, got {len(bounds)}"
            )
        
        bounds_list = list(bounds)
        for i, val in enumerate(bounds_list):
            if not isinstance(val, (int, float, np.integer, np.floating)):
                raise ValueError(
                    f"Custom bounds for {var_name} must contain numeric values, "
                    f"got {type(val)} at index {i}"
                )
        
        for i in range(1, len(bounds_list)):
            prev = float(bounds_list[i-1])
            curr = float(bounds_list[i])
            if curr <= prev:
                raise ValueError(
                    f"Custom bounds for {var_name} must be strictly increasing. "
                    f"Found bounds[{i-1}]={prev} >= bounds[{i}]={curr}"
                )

    @property
    def bounds_v1(self) -> List[float]:
        self._check_fitted()
        return self._bounds_v1

    @property
    def bounds_v2(self) -> List[float]:
        self._check_fitted()
        return self._bounds_v2

    @property
    def colorlist(self) -> List[str]:
        self._check_fitted()
        return self._colorlist

    @property
    def n_groups(self) -> int:
        self._check_fitted()
        return len(self._bounds_v1)

    def get_color(self, v1: float, v2: float) -> str:
        self._check_fitted()
        return get_bivariate_choropleth_color(v1, v2, self._bounds_v1, self._colorlist)

    def bin_data_v1(self, data_v1: pd.Series) -> pd.Series:
        self._check_fitted()
        return self._bin_series(data_v1, self._bounds_v1)

    def bin_data_v2(self, data_v2: pd.Series) -> pd.Series:
        self._check_fitted()
        return self._bin_series(data_v2, self._bounds_v2)

    def _bin_series(self, data: pd.Series, bounds: List[float]) -> pd.Series:
        data = pd.to_numeric(data, errors='coerce')
        labels = [f"Group {i+1}" for i in range(len(bounds))]
        edges = [-np.inf] + bounds
        return pd.cut(data, bins=edges, labels=labels, right=True)

    def get_bin_labels_v1(self) -> List[str]:
        self._check_fitted()
        return self._get_bin_labels(self._bounds_v1)

    def get_bin_labels_v2(self) -> List[str]:
        self._check_fitted()
        return self._get_bin_labels(self._bounds_v2)

    def _get_bin_labels(self, bounds: List[float]) -> List[str]:
        labels = []
        prev = -np.inf
        for i, bound in enumerate(bounds):
            if prev == -np.inf:
                labels.append(f"≤ {bound}")
            else:
                labels.append(f"{prev} - {bound}")
            prev = bound
        return labels

    def get_crosstab(self, data_v1: pd.Series, data_v2: pd.Series) -> pd.DataFrame:
        self._check_fitted()
        binned_v1 = self.bin_data_v1(data_v1)
        binned_v2 = self.bin_data_v2(data_v2)
        return pd.crosstab(binned_v1, binned_v2, normalize='all')

    def get_method_description(self) -> str:
        if self.method == self.QUANTILE:
            return f"分位数分箱 ({self.n_bins} 箱)"
        elif self.method == self.EQUAL_WIDTH:
            return f"等距分箱 ({self.n_bins} 箱)"
        elif self.method == self.CUSTOM:
            return "自定义边界"
        return "未知方法"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method": self.method,
            "n_bins": self.n_bins,
            "bounds_v1": self._bounds_v1 if self._fitted else None,
            "bounds_v2": self._bounds_v2 if self._fitted else None,
            "n_groups": self.n_groups if self._fitted else None,
            "method_description": self.get_method_description(),
        }

    def __repr__(self) -> str:
        status = "已拟合" if self._fitted else "未拟合"
        return (
            f"BivariateBinningConfig(method={self.method}, "
            f"n_bins={self.n_bins}, status={status})"
        )
