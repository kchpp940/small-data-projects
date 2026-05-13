import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize


def plot_sport_mosaic(
    gdf,
    sports=None,
    per_scale=1000,
    cmap=None,
    vmin=0,
    vmax=0.65,
    figsize=(10, 8)
):
    if sports is None:
        sports = ["tennis", "soccer", "basketball", "fitness"]
    
    if cmap is None:
        try:
            from palettable.cartocolors.sequential import Sunset_7
            cmap = Sunset_7.mpl_colormap
        except ImportError:
            cmap = plt.cm.YlOrRd
    
    mosaic_layout = [
        ['tennis', 'soccer'],
        ['basketball', 'fitness']
    ]
    
    fig, axs = plt.subplot_mosaic(mosaic_layout, figsize=figsize)
    plt.subplots_adjust(left=0.01, bottom=0.03, right=0.99, top=0.95, wspace=-0.1, hspace=0.)
    
    for sport in sports:
        col = f"{sport}_per_{per_scale}"
        if col in gdf.columns:
            gdf.plot(ax=axs[sport], column=gdf[col], cmap=cmap, vmin=vmin, vmax=vmax)
            axs[sport].axis("off")
    
    return fig, axs


def plot_single_metric_with_legend(
    gdf,
    metric_col="venues_per_1000",
    title="",
    subtitle="",
    cmap=None,
    vmin=0,
    vmax=0.3,
    figsize=(10, 6),
    label_font=None,
    title_font=None,
    save_path=None,
    dpi=300
):
    if cmap is None:
        try:
            from palettable.cartocolors.sequential import Sunset_7
            cmap = Sunset_7.mpl_colormap
        except ImportError:
            cmap = plt.cm.YlOrRd
    
    fig, ax = plt.subplots(figsize=figsize)
    
    gdf.plot(ax=ax, column=gdf[metric_col], cmap=cmap, vmin=vmin, vmax=vmax)
    ax.axis("off")
    
    lgd = fig.add_axes([0.5, 0.9, 0.13, 0.015])
    cmappable = ScalarMappable(norm=Normalize(vmin, vmax), cmap=cmap)
    cb = plt.colorbar(cmappable, cax=lgd, anchor=(1, 1.2), orientation='horizontal', drawedges=False, ticks=[vmin + 0.01, vmax])
    cb.set_ticklabels([f"{vmin + 0.01:.2f}", f"{vmax:.1f}"])
    cb.outline.set_visible(False)
    lgd.tick_params(size=5)
    
    if label_font:
        lgd.text(-0.05, 0, f"per 1,000 people", ha="right", size=10, linespacing=1.5, fontproperties=label_font)
    
    if title_font:
        plt.figtext(0.5, 0.96, title, fontproperties=title_font, fontsize=28, ha="center", color="black")
    
    if label_font and subtitle:
        plt.figtext(0.34, 0.13, subtitle, fontproperties=label_font, fontsize=6, ha="left", color="black")
    
    if save_path:
        plt.savefig(save_path, bbox_inches='tight', dpi=dpi, pad_inches=0.45)
    
    return fig, ax


def plot_grid_heatmap(
    grid_gdf,
    value_col="total_fitness",
    cmap="Reds",
    bg_color="#DADADA",
    figsize=(12, 10)
):
    fig, ax = plt.subplots(figsize=figsize)
    
    grid_gdf.plot(ax=ax, column=value_col, alpha=1, zorder=3, cmap=cmap)
    grid_gdf.plot(ax=ax, color=bg_color, zorder=2)
    ax.axis("off")
    
    return fig, ax


def setup_fonts(
    title_font_path='C:\\\\WINDOWS\\\\Fonts\\\\Inter-Bold.ttf',
    subtitle_font_path='C:\\\\WINDOWS\\\\Fonts\\\\Inter-SemiBold.otf',
    label_font_path='C:\\\\WINDOWS\\\\Fonts\\\\Inter-Regular.ttf'
):
    from matplotlib import font_manager
    
    title_font = font_manager.FontProperties(fname=title_font_path)
    subtitle_font = font_manager.FontProperties(fname=subtitle_font_path)
    label_font = font_manager.FontProperties(fname=label_font_path)
    
    return {
        "title": title_font,
        "subtitle": subtitle_font,
        "label": label_font
    }
