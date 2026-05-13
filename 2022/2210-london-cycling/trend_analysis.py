import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import matplotlib as mpl

ONS_CODES_BOROUGHS = {
    'E09000001', 'E09000002', 'E09000003', 'E09000004', 'E09000005', 'E09000006',
    'E09000007', 'E09000008', 'E09000009', 'E09000010', 'E09000011', 'E09000012',
    'E09000013', 'E09000014', 'E09000015', 'E09000016', 'E09000017', 'E09000018',
    'E09000019', 'E09000020', 'E09000021', 'E09000022', 'E09000023', 'E09000024',
    'E09000025', 'E09000026', 'E09000027', 'E09000028', 'E09000029', 'E09000030',
    'E09000031', 'E09000032', 'E09000033'
}

DISPLAY_DICT = {
    'E09000007': 'CMD', 'E09000001': 'CTY', 'E09000012': 'HCK',
    'E09000013': 'HMS', 'E09000014': 'HGY', 'E09000019': 'ISL',
    'E09000020': 'KNS', 'E09000022': 'LAM', 'E09000023': 'LSH',
    'E09000025': 'NWM', 'E09000028': 'SWR', 'E09000030': 'TOW',
    'E09000032': 'WNS', 'E09000033': 'WST', 'E09000002': 'BAR',
    'E09000003': 'BRN', 'E09000004': 'BXL', 'E09000005': 'BRT',
    'E09000006': 'BRM', 'E09000008': 'CRD', 'E09000009': 'ELG',
    'E09000010': 'ENF', 'E09000011': 'GRN', 'E09000015': 'HRW',
    'E09000016': 'HVG', 'E09000017': 'HDN', 'E09000018': 'HNS',
    'E09000021': 'KNG', 'E09000024': 'MRT', 'E09000026': 'RDB',
    'E09000027': 'RCH', 'E09000029': 'STN', 'E09000031': 'WTH'
}


def get_available_years(df):
    all_cols = list(df.columns)
    years = []
    for col in all_cols:
        if col.isdigit() and len(col) == 4:
            years.append(int(col))
    return sorted(years)


def filter_boroughs(df, purpose=None, frequency=None, ons_codes=None):
    if ons_codes is None:
        ons_codes = ONS_CODES_BOROUGHS
    
    mask = df["ONS Code"].isin(ons_codes)
    
    if purpose is not None:
        mask = mask & (df["Purpose"] == purpose)
    
    if frequency is not None:
        mask = mask & (df["Frequency"] == frequency)
    
    data = df[mask].copy()
    return data


def calculate_trend_changes(data, years):
    data = data.copy()
    year_cols = [str(y) for y in years]
    
    for col in year_cols:
        if col in data.columns:
            data[col] = pd.to_numeric(data[col], errors='coerce')
    
    data["Display name"] = data["ONS Code"].map(DISPLAY_DICT)
    
    if len(years) >= 2:
        first_year = year_cols[0]
        last_year = year_cols[-1]
        
        data["trend_change_pp"] = data[last_year] - data[first_year]
        
        base_values = data[first_year].replace(0, np.nan)
        data["trend_change_pct"] = (data["trend_change_pp"] / base_values) * 100
    else:
        data["trend_change_pp"] = np.nan
        data["trend_change_pct"] = np.nan
    
    return data


def sort_by_change(data, ascending=False):
    if "trend_change_pp" not in data.columns:
        return data.copy()
    
    sorted_data = data.sort_values("trend_change_pp", ascending=ascending)
    sorted_data = sorted_data.reset_index(drop=True)
    
    return sorted_data


def prepare_trend_data(df, purpose, frequency):
    data = filter_boroughs(df, purpose=purpose, frequency=frequency)
    
    years = get_available_years(df)
    
    data = calculate_trend_changes(data, years)
    
    data = sort_by_change(data, ascending=False)
    
    return data, years


def get_growing_declining(trend_data, top_n=3):
    growing = trend_data[trend_data["trend_change_pp"] > 0].head(top_n).copy()
    declining = trend_data[trend_data["trend_change_pp"] < 0].tail(top_n).copy()
    return growing, declining


def generate_insights(trend_data, years):
    insights = []
    first_year = years[0]
    last_year = years[-1]
    
    if len(trend_data) == 0:
        return insights
    
    growing = trend_data[trend_data["trend_change_pp"] > 0]
    declining = trend_data[trend_data["trend_change_pp"] < 0]
    
    if len(growing) > 0:
        top_grow = growing.iloc[0]
        insights.append(
            f"🏆 **Growth Champion**: {top_grow['Area name']} leads with "
            f"+{top_grow['trend_change_pp']:.2f} percentage points growth "
            f"({top_grow['trend_change_pct']:.1f}% increase) from {first_year} to {last_year}."
        )
    
    if len(growing) >= 2:
        second_grow = growing.iloc[1]
        insights.append(
            f"📈 **Runner-up**: {second_grow['Area name']} achieved "
            f"+{second_grow['trend_change_pp']:.2f}pp growth."
        )
    
    if len(declining) > 0:
        top_decline = declining.iloc[-1]
        insights.append(
            f"📉 **Largest Decline**: {top_decline['Area name']} saw the sharpest drop of "
            f"{top_decline['trend_change_pp']:.2f}pp "
            f"({top_decline['trend_change_pct']:.1f}% decrease)."
        )
    
    avg_change = trend_data['trend_change_pp'].mean()
    insights.append(
        f"📊 **Overall Pattern**: Across all boroughs, the average change was "
        f"{avg_change:+.2f}pp. This suggests a "
        f"{'general upward' if avg_change > 0 else 'general downward'} trend in cycling rates "
        f"from {first_year} to {last_year}."
    )
    
    total_pos = (trend_data['trend_change_pp'] > 0).sum()
    total_neg = (trend_data['trend_change_pp'] < 0).sum()
    total_zero = (trend_data['trend_change_pp'] == 0).sum()
    
    if total_zero > 0:
        insights.append(
            f"🔄 **Direction Split**: {total_pos} boroughs showed growth, "
            f"{total_neg} boroughs experienced decline, and "
            f"{total_zero} remained flat."
        )
    else:
        insights.append(
            f"🔄 **Direction Split**: {total_pos} boroughs showed growth, "
            f"while {total_neg} boroughs experienced decline."
        )
    
    if 2022 not in years:
        insights.append(
            f"ℹ️ **Note on Data**: Current analysis is based on data from "
            f"{first_year} to {last_year}. 2022 data is not available in the current dataset."
        )
    
    return insights


def plot_trend_linechart(trend_data, years, growing, declining, figsize=(12, 6), 
                          facecolor="#f9f9f9", colors=None):
    if colors is None:
        colors = {"growing": "#52b69a", "declining": "#e76f51"}
    
    year_cols = [str(y) for y in years]
    
    if len(growing) == 0 or len(declining) == 0:
        return None
    
    fig, ax = plt.subplots(figsize=figsize)
    fig.set_facecolor(facecolor)
    
    top_growing_name = growing.iloc[0]['Area name']
    top_declining_name = declining.iloc[-1]['Area name']
    
    all_compare = list(growing['Area name']) + list(declining['Area name'])
    
    for area_name in all_compare:
        row = trend_data[trend_data['Area name'] == area_name]
        if len(row) == 0:
            continue
        values = row[year_cols].iloc[0].values
        is_growing = area_name in list(growing['Area name'])
        color = colors["growing"] if is_growing else colors["declining"]
        is_top = (area_name == top_growing_name) or (area_name == top_declining_name)
        linewidth = 3.5 if is_top else 2
        ax.plot(year_cols, values, label=area_name, color=color, linewidth=linewidth, marker='o', markersize=6)
        if is_top:
            ax.scatter([year_cols[-1]], [values[-1]], s=150, color=color, zorder=5)
    
    ax.set_facecolor(facecolor)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, pos: f'{x:.0f}%'))
    ax.grid(axis='y', alpha=0.3, zorder=0)
    ax.set_title("Growth Leaders vs Declining Boroughs", fontsize=14, fontweight='bold', pad=20)
    ax.set_ylabel("Cycling Rate (%)")
    ax.set_xlabel("Year")
    
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles, labels, bbox_to_anchor=(1.02, 1), loc='upper left', borderaxespad=0)
    
    plt.tight_layout()
    return fig


def plot_small_multiples(trend_data, years, figsize=(16, 10), facecolor="#f9f9f9",
                         colors=None, n_cols=7):
    if colors is None:
        colors = {"growing": "#52b69a", "declining": "#e76f51"}
    
    year_cols = [str(y) for y in years]
    year_nums = [int(y) for y in year_cols]
    
    all_boroughs = list(trend_data['Area name'])
    n_rows = (len(all_boroughs) + n_cols - 1) // n_cols
    
    fig, axes = plt.subplots(n_rows, n_cols, figsize=figsize)
    fig.set_facecolor(facecolor)
    fig.suptitle("London Boroughs Cycling Rate Trends - Sorted by Total Change",
                 fontsize=16, fontweight='bold', y=1.02)
    
    axes = axes.flatten()
    
    for idx, area_name in enumerate(all_boroughs):
        ax = axes[idx]
        row = trend_data[trend_data['Area name'] == area_name]
        if len(row) == 0:
            ax.axis('off')
            continue
        
        values = row[year_cols].iloc[0].values
        change = row['trend_change_pp'].iloc[0]
        color = colors["growing"] if change >= 0 else colors["declining"]
        
        ax.plot(year_nums, values, color=color, linewidth=2.5)
        ax.fill_between(year_nums, values, alpha=0.2, color=color)
        ax.scatter([year_nums[-1]], [values[-1]], color=color, s=40, zorder=5)
        
        ax.set_title(area_name, fontsize=9, pad=5)
        ax.set_facecolor(facecolor)
        
        for pos in ["top", "right", "left"]:
            ax.spines[pos].set_visible(False)
        
        ax.tick_params(axis='both', which='both', length=0)
        ax.set_xticks(year_nums)
        ax.set_xticklabels([str(y) for y in year_nums], fontsize=6, rotation=0)
        ax.set_yticks([])
        
        ax.text(0.97, 0.95, f"{change:+.1f}pp", transform=ax.transAxes,
                ha='right', va='top', fontsize=10, fontweight='bold', color=color)
    
    for idx in range(len(all_boroughs), len(axes)):
        axes[idx].axis('off')
    
    plt.subplots_adjust(wspace=0.15, hspace=0.5)
    plt.tight_layout()
    return fig


def validate_trend_data(trend_data):
    validation = {
        "total_boroughs": len(trend_data),
        "expected_boroughs": len(ONS_CODES_BOROUGHS),
        "pass_count": 0,
        "fail_count": 0,
        "details": []
    }
    
    validation["details"].append(f"Total boroughs: {validation['total_boroughs']}")
    validation["details"].append(f"Expected boroughs: {validation['expected_boroughs']}")
    
    if validation["total_boroughs"] != validation["expected_boroughs"]:
        validation["details"].append(f"WARNING: Borough count mismatch!")
    
    change_pp_values = trend_data["trend_change_pp"].values
    change_pct_values = trend_data["trend_change_pct"].values
    
    nan_count_pp = np.isnan(change_pp_values).sum()
    inf_count_pp = np.isinf(change_pp_values).sum()
    nan_count_pct = np.isnan(change_pct_values).sum()
    inf_count_pct = np.isinf(change_pct_values).sum()
    
    validation["details"].append(f"trend_change_pp NaN: {nan_count_pp}, Inf: {inf_count_pp}")
    validation["details"].append(f"trend_change_pct NaN: {nan_count_pct}, Inf: {inf_count_pct}")
    
    growing_count = (trend_data["trend_change_pp"] > 0).sum()
    declining_count = (trend_data["trend_change_pp"] < 0).sum()
    flat_count = (trend_data["trend_change_pp"] == 0).sum()
    
    validation["details"].append(f"Growing boroughs: {growing_count}")
    validation["details"].append(f"Declining boroughs: {declining_count}")
    validation["details"].append(f"Flat boroughs: {flat_count}")
    
    validation["details"].append(f"Trend sort descending check:")
    sorted_check = trend_data["trend_change_pp"].is_monotonic_decreasing
    if sorted_check:
        validation["details"].append(f"  ✓ Data properly sorted by change_pp descending")
        validation["pass_count"] += 1
    else:
        validation["details"].append(f"  ✗ Sort order check FAILED")
        validation["fail_count"] += 1
    
    if nan_count_pp == 0 and inf_count_pp == 0:
        validation["details"].append(f"  ✓ trend_change_pp has no NaN/Inf")
        validation["pass_count"] += 1
    else:
        validation["details"].append(f"  ✗ trend_change_pp has NaN/Inf values")
        validation["fail_count"] += 1
    
    if inf_count_pct == 0:
        validation["details"].append(f"  ✓ trend_change_pct has no Inf values")
        validation["pass_count"] += 1
    else:
        validation["details"].append(f"  ✗ trend_change_pct has Inf values")
        validation["fail_count"] += 1
    
    validation["details"].append(f"Top 5 growing:")
    growing = trend_data[trend_data["trend_change_pp"] > 0].head(5)
    for _, row in growing.iterrows():
        validation["details"].append(
            f"  - {row['Area name']}: +{row['trend_change_pp']:.2f}pp "
            f"({row['trend_change_pct']:.1f}%)"
        )
    
    validation["details"].append(f"Top 5 declining:")
    declining = trend_data[trend_data["trend_change_pp"] < 0].tail(5)
    for _, row in declining.iloc[::-1].iterrows():
        validation["details"].append(
            f"  - {row['Area name']}: {row['trend_change_pp']:.2f}pp "
            f"({row['trend_change_pct']:.1f}%)"
        )
    
    return validation
