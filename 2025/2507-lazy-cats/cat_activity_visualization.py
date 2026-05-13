from typing import List, Optional, Dict, Any, Tuple
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.path import Path
import matplotlib.patches as patches
from scipy.interpolate import make_interp_spline, interp1d, PchipInterpolator

try:
    from .cat_activity_analysis import ActivityNormalizer
except ImportError:
    from cat_activity_analysis import ActivityNormalizer


class RadarChartBuilder:
    def __init__(
        self,
        max_value: float = 60.0,
        r_offset: float = -5.0,
        theta_zero_location: str = "N",
        theta_direction: int = -1,
    ):
        self.max_value = max_value
        self.r_offset = r_offset
        self.theta_zero_location = theta_zero_location
        self.theta_direction = theta_direction

    def setup_polar_axes(self, figsize: Tuple[int, int] = (6, 6)) -> Tuple[plt.Figure, plt.Axes]:
        fig, ax = plt.subplots(subplot_kw={"projection": "polar"}, figsize=figsize)
        ax.set_rlim(0, self.max_value)
        ax.set_rorigin(self.r_offset)
        ax.set_theta_zero_location(self.theta_zero_location)
        ax.set_theta_direction(self.theta_direction)
        return fig, ax

    def _create_zigzag_values(self, values: List[float]) -> List[float]:
        zigzag = []
        for v in values:
            zigzag.append(v)
            zigzag.append(0)
        zigzag.append(values[0])
        return zigzag

    def _create_zigzag_theta(self, n_points: int) -> np.ndarray:
        x_max = 2 * np.pi
        theta_values = np.linspace(0, x_max, n_points, endpoint=False)

        zigzag_theta = []
        for theta in theta_values:
            zigzag_theta.append(theta)
            zigzag_theta.append(theta)
        zigzag_theta.append(theta_values[0])

        return np.array(zigzag_theta)

    def plot_smooth_radar(
        self,
        values: List[float],
        ax: plt.Axes,
        labels: Optional[List[str]] = None,
        color: str = "skyblue",
        alpha: float = 0.5,
        linewidth: float = 1.0,
        n_smooth: int = 300,
        interpolation: str = "bspline",
        k: int = 3,
    ) -> None:
        zigzag_r = self._create_zigzag_values(values)
        zigzag_theta = self._create_zigzag_theta(len(values))
        n_zigzag = len(zigzag_r)

        t_values = np.linspace(0, 1, n_zigzag)
        t_smooth = np.linspace(0, 1, n_smooth)

        if interpolation == "bspline":
            spline_r = make_interp_spline(t_values, zigzag_r, k=k)
            spline_theta = make_interp_spline(t_values, zigzag_theta, k=k)
            r_smooth = spline_r(t_smooth)
            theta_smooth = spline_theta(t_smooth)
        elif interpolation == "cubic":
            f_r = interp1d(t_values, zigzag_r, kind="cubic", fill_value="extrapolate")
            f_theta = interp1d(t_values, zigzag_theta, kind="cubic", fill_value="extrapolate")
            r_smooth = f_r(t_smooth)
            theta_smooth = f_theta(t_smooth)
        elif interpolation == "pchip":
            pchip_r = PchipInterpolator(t_values, zigzag_r)
            pchip_theta = PchipInterpolator(t_values, zigzag_theta)
            r_smooth = pchip_r(t_smooth)
            theta_smooth = pchip_theta(t_smooth)
        else:
            raise ValueError(
                f"Unknown interpolation: {interpolation}. "
                f"Valid options: bspline, cubic, pchip"
            )

        ax.plot(theta_smooth, r_smooth, alpha=1, linewidth=linewidth, zorder=3)
        ax.fill_between(theta_smooth, 0, r_smooth, color=color, alpha=alpha, zorder=2)

        if labels:
            x_max = 2 * np.pi
            theta_labels = np.linspace(0, x_max, len(values), endpoint=False)
            ax.set_xticks(theta_labels)
            ax.set_xticklabels(labels)


class StackedBarChartBuilder:
    def __init__(
        self,
        figsize: Tuple[int, int] = (12, 8),
        colors: Optional[List[str]] = None,
    ):
        self.figsize = figsize
        self.colors = colors or [
            "#e74c3c",
            "#3498db",
            "#2ecc71",
            "#f39c12",
            "#9b59b6",
            "#1abc9c",
            "#e67e22",
            "#34495e",
        ]

    def plot_stacked_bar(
        self,
        data: Dict[str, List[float]],
        group_labels: List[str],
        activity_labels: Optional[List[str]] = None,
        title: Optional[str] = None,
        ylabel: str = "Proportion (%)",
        legend_loc: str = "upper right",
    ) -> Tuple[plt.Figure, plt.Axes]:
        fig, ax = plt.subplots(figsize=self.figsize)

        activity_keys = list(data.keys())
        n_groups = len(group_labels)
        n_activities = len(activity_keys)

        bottom = np.zeros(n_groups)
        bar_width = 0.6

        for i, activity in enumerate(activity_keys):
            values = data[activity]
            ax.bar(
                range(n_groups),
                values,
                width=bar_width,
                bottom=bottom,
                color=self.colors[i % len(self.colors)],
                label=activity_labels[i] if activity_labels else activity,
            )
            bottom += np.array(values)

        ax.set_xticks(range(n_groups))
        ax.set_xticklabels(group_labels, rotation=45, ha="right")
        ax.set_ylabel(ylabel)
        ax.set_ylim(0, 100)

        if title:
            ax.set_title(title, fontsize=14, pad=20)

        if legend_loc:
            ax.legend(loc=legend_loc, bbox_to_anchor=(1.05, 1), borderaxespad=0)

        plt.tight_layout()
        return fig, ax

    def plot_from_grouped_df(
        self,
        grouped_df,
        activity_cols: List[str],
        activity_labels: Optional[List[str]] = None,
        title: Optional[str] = None,
        ylabel: str = "Proportion (%)",
    ) -> Tuple[plt.Figure, plt.Axes]:
        data = {}
        for col in activity_cols:
            if col in grouped_df.columns:
                data[col] = grouped_df[col].tolist()

        group_labels = list(grouped_df.index)
        return self.plot_stacked_bar(data, group_labels, activity_labels, title, ylabel)


class BezierCurveBuilder:
    def __init__(self, control_point_ratio: float = 1.0 / 3.0):
        self.control_point_ratio = control_point_ratio

    def create_bezier_path(
        self, x_values: List[float], y_values: List[float]
    ) -> Tuple[Path, List[Tuple[float, float]]]:
        points = list(zip(x_values, y_values))
        verts = []
        codes = []

        for i in range(len(points) - 1):
            p0 = points[i]
            p3 = points[i + 1]

            dx = (p3[0] - p0[0]) * self.control_point_ratio
            dy = (p3[1] - p0[1]) * self.control_point_ratio

            cp1 = (p0[0] + 2 * dx, p0[1])
            cp2 = (p0[0] + 1 * dx, p3[1])

            if i == 0:
                verts.append(p0)
                codes.append(Path.MOVETO)

            verts += [cp1, cp2, p3]
            codes += [Path.CURVE4, Path.CURVE4, Path.CURVE4]

        path = Path(verts, codes)
        return path, verts

    def plot_bezier_curve(
        self,
        x_values: List[float],
        y_values: List[float],
        figsize: Tuple[int, int] = (8, 6),
        show_original: bool = True,
        color: str = "none",
        linewidth: float = 2,
        original_alpha: float = 0.3,
    ) -> Tuple[plt.Figure, plt.Axes, Path, List[Tuple[float, float]]]:
        path, verts = self.create_bezier_path(x_values, y_values)
        patch = patches.PathPatch(path, facecolor=color, lw=linewidth)

        fig, ax = plt.subplots(figsize=figsize)
        ax.add_patch(patch)

        if show_original:
            ax.plot(x_values, y_values, "o--", alpha=original_alpha)

        ax.set_xlim(-1, max(x_values) + 1)
        ax.set_ylim(min(y_values) - 0.5, max(y_values) + 0.5)

        return fig, ax, path, verts


class CatActivityVisualizer:
    def __init__(
        self,
        normalizer: Optional[ActivityNormalizer] = None,
        radar_max_value: float = 60.0,
    ):
        self.normalizer = normalizer or ActivityNormalizer()
        self.radar_builder = RadarChartBuilder(max_value=radar_max_value)
        self.stacked_bar_builder = StackedBarChartBuilder()
        self.bezier_builder = BezierCurveBuilder()

    def plot_cat_radar(
        self,
        cat_data,
        use_other_group: bool = True,
        figsize: Tuple[int, int] = (6, 6),
        color: str = "skyblue",
        alpha: float = 0.5,
        interpolation: str = "bspline",
        show: bool = False,
    ) -> Tuple[plt.Figure, plt.Axes]:
        values = self.normalizer.get_activity_values(cat_data, use_other_group)
        labels = self.normalizer.get_activity_labels(use_other_group)

        fig, ax = self.radar_builder.setup_polar_axes(figsize=figsize)
        self.radar_builder.plot_smooth_radar(
            values=values,
            ax=ax,
            labels=labels,
            color=color,
            alpha=alpha,
            interpolation=interpolation,
        )

        if show:
            plt.show()

        return fig, ax

    def plot_multi_radar(
        self,
        cats_data: Dict[str, Any],
        use_other_group: bool = True,
        figsize: Tuple[int, int] = (8, 8),
        colors: Optional[List[str]] = None,
        alpha: float = 0.3,
        show_legend: bool = True,
        show: bool = False,
    ) -> Tuple[plt.Figure, plt.Axes]:
        colors = colors or ["skyblue", "salmon", "lightgreen", "gold", "plum"]

        fig, ax = self.radar_builder.setup_polar_axes(figsize=figsize)
        labels = self.normalizer.get_activity_labels(use_other_group)

        legend_handles = []
        for i, (cat_name, cat_data) in enumerate(cats_data.items()):
            values = self.normalizer.get_activity_values(cat_data, use_other_group)
            color = colors[i % len(colors)]

            self.radar_builder.plot_smooth_radar(
                values=values,
                ax=ax,
                labels=labels,
                color=color,
                alpha=alpha,
            )

            if show_legend:
                legend_handles.append(Patch(color=color, alpha=alpha, label=cat_name))

        if show_legend and legend_handles:
            ax.legend(handles=legend_handles, loc="upper right")

        if show:
            plt.show()

        return fig, ax

    def plot_group_stacked_bar(
        self,
        grouped_df,
        activity_cols: Optional[List[str]] = None,
        activity_labels: Optional[List[str]] = None,
        use_other_group: bool = True,
        title: Optional[str] = None,
        show: bool = False,
    ) -> Tuple[plt.Figure, plt.Axes]:
        if activity_cols is None:
            if use_other_group:
                activity_cols = ["propOther", "propStanding", "propLying", "propSitting"]
                activity_labels = activity_labels or ["Other", "Standing", "Lying", "Sitting"]
            else:
                activity_cols = [f"prop{act}" for act in ActivityNormalizer.BASE_ACTIVITIES]
                activity_labels = activity_labels or ActivityNormalizer.BASE_ACTIVITIES

        fig, ax = self.stacked_bar_builder.plot_from_grouped_df(
            grouped_df=grouped_df,
            activity_cols=activity_cols,
            activity_labels=activity_labels,
            title=title,
        )

        if show:
            plt.show()

        return fig, ax

    def plot_bezier_curve_from_activity(
        self,
        values: List[float],
        figsize: Tuple[int, int] = (8, 6),
        show: bool = False,
    ) -> Tuple[plt.Figure, plt.Axes, Path, List[Tuple[float, float]]]:
        x_values = list(range(len(values)))
        y_values = values

        fig, ax, path, verts = self.bezier_builder.plot_bezier_curve(
            x_values=x_values,
            y_values=y_values,
            figsize=figsize,
        )

        if show:
            plt.show()

        return fig, ax, path, verts
