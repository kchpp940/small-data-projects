"""
Borough 级别运动场地公平性分析模块
可复用函数，便于维护和测试
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import Patch

# ==================== 数据准备函数 ====================

def prepare_fairness_data(gdf, london_all, sport_types=None):
    """
    准备公平性分析数据
    
    参数:
        gdf: GeoDataFrame，运动场地数据（包含 'sport', 'id' 列）
        london_all: GeoDataFrame，London borough 边界 + 人口数据
        sport_types: list，要分析的运动类型，默认 ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    返回:
        fairness_data: GeoDataFrame，包含所有分析指标
        fairness_df: DataFrame，非地理版本用于快速分析
    """
    if sport_types is None:
        sport_types = ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    # 复制并转换坐标系统
    gdf_analysis = gdf.copy()
    gdf_analysis = gdf_analysis.to_crs(london_all.crs)
    
    # 空间连接
    borough_analysis = gpd_sjoin_safe(gdf_analysis, london_all, how='left')
    
    # 按 borough 和 sport 统计
    dissolve_analysis = borough_analysis.groupby(
        ['borough_gss_code', 'sport']
    )['id'].count().to_frame().unstack()
    dissolve_analysis.columns = dissolve_analysis.columns.droplevel(level=0)
    dissolve_analysis['total_venues'] = dissolve_analysis.sum(axis=1)
    
    # 合并到 london_all
    fairness_data = london_all.copy()
    
    # 确保有稳定的 GSS 代码列
    if 'borough_gss_code' not in fairness_data.columns:
        if 'GSS_CODE' in fairness_data.columns:
            fairness_data['borough_gss_code'] = fairness_data['GSS_CODE']
        elif 'Code' in fairness_data.columns:
            fairness_data['borough_gss_code'] = fairness_data['Code']
        else:
            raise ValueError("Cannot find GSS_CODE or Code column in london_all")
    
    # 合并统计数据
    dissolve_with_gss = dissolve_analysis.reset_index()
    fairness_data = pd.merge(
        fairness_data, dissolve_with_gss, 
        on='borough_gss_code', how='left'
    )
    
    # 填充缺失值
    fairness_data['total_venues'] = fairness_data['total_venues'].fillna(0)
    
    # 计算每千人场地数量
    fairness_data['venues_per_1000'] = np.where(
        fairness_data['All ages'] > 0,
        fairness_data['total_venues'] / fairness_data['All ages'] * 1000,
        np.nan
    )
    
    # 按运动类型计算每千人场地数量
    for sport in sport_types:
        if sport in fairness_data.columns:
            fairness_data[sport] = fairness_data[sport].fillna(0)
        else:
            fairness_data[sport] = 0
        
        fairness_data[f'{sport}_per_1000'] = np.where(
            fairness_data['All ages'] > 0,
            fairness_data[sport] / fairness_data['All ages'] * 1000,
            np.nan
        )
    
    # 创建非地理数据框
    cols_to_keep = [
        'NAME', 'borough_gss_code', 'All ages', 'total_venues', 'venues_per_1000'
    ]
    for sport in sport_types:
        cols_to_keep.extend([sport, f'{sport}_per_1000'])
    
    fairness_df = fairness_data[[c for c in cols_to_keep if c in fairness_data.columns]].copy()
    
    return fairness_data, fairness_df


def gpd_sjoin_safe(gdf_left, gdf_right, how='left'):
    """
    安全的空间连接，处理列名冲突
    
    返回的 GeoDataFrame 包含 'borough_gss_code' 列
    """
    import geopandas as gpd
    
    result = gpd.sjoin(gdf_left, gdf_right, how=how)
    
    # 确定 GSS 代码列
    if 'GSS_CODE_right' in result.columns:
        result['borough_gss_code'] = result['GSS_CODE_right']
    elif 'Code_right' in result.columns:
        result['borough_gss_code'] = result['Code_right']
    elif 'GSS_CODE' in result.columns:
        result['borough_gss_code'] = result['GSS_CODE']
    elif 'Code' in result.columns:
        result['borough_gss_code'] = result['Code']
    else:
        raise ValueError("Cannot find GSS_CODE or Code column after sjoin")
    
    return result

# ==================== 分析函数 ====================

def compute_ranking(fairness_df):
    """
    计算每千人场地数量排名
    
    返回:
        ranking_df: DataFrame，包含 'rank' 列
    """
    ranking_df = fairness_df.sort_values(
        by='venues_per_1000', ascending=False
    ).reset_index(drop=True)
    ranking_df['rank'] = ranking_df.index + 1
    return ranking_df


def compute_low_coverage_threshold(fairness_df, std_factor=0.5, median_factor=0.8):
    """
    计算低覆盖阈值
    
    参数:
        fairness_df: DataFrame
        std_factor: float，标准差因子，默认 0.5
        median_factor: float，中位数因子，默认 0.8
    
    返回:
        dict: 包含 mean, median, std, threshold_1, threshold_2, final_threshold
    """
    mean_val = fairness_df['venues_per_1000'].mean()
    median_val = fairness_df['venues_per_1000'].median()
    std_val = fairness_df['venues_per_1000'].std()
    
    threshold_1 = mean_val - std_factor * std_val
    threshold_2 = median_val * median_factor
    final_threshold = min(threshold_1, threshold_2)
    
    return {
        'mean': mean_val,
        'median': median_val,
        'std': std_val,
        'threshold_1': threshold_1,
        'threshold_2': threshold_2,
        'final_threshold': final_threshold
    }


def find_low_coverage_boroughs(fairness_df, threshold=None, **kwargs):
    """
    找出低覆盖的 boroughs
    
    参数:
        fairness_df: DataFrame
        threshold: float，可选，指定阈值；不指定则自动计算
        **kwargs: 传递给 compute_low_coverage_threshold 的参数
    
    返回:
        low_coverage_df: DataFrame，低覆盖 boroughs
        threshold_info: dict，阈值信息
    """
    if threshold is None:
        threshold_info = compute_low_coverage_threshold(fairness_df, **kwargs)
        threshold = threshold_info['final_threshold']
    else:
        threshold_info = {'final_threshold': threshold}
    
    low_coverage_df = fairness_df[
        fairness_df['venues_per_1000'] < threshold
    ].sort_values(by='venues_per_1000', ascending=True).reset_index(drop=True)
    
    return low_coverage_df, threshold_info


def analyze_sport_disparities(fairness_df, sport_types=None):
    """
    分析各运动类型的覆盖差异
    
    参数:
        fairness_df: DataFrame
        sport_types: list，可选，默认 ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    返回:
        sport_stats_df: DataFrame，按 CV 降序排列
        best_worst: dict，各运动类型最好和最差的 borough
    """
    if sport_types is None:
        sport_types = ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    sport_analysis = []
    best_worst = {}
    
    for sport in sport_types:
        col = f'{sport}_per_1000'
        if col in fairness_df.columns:
            stats = {
                'sport': sport,
                'mean': fairness_df[col].mean(),
                'median': fairness_df[col].median(),
                'std': fairness_df[col].std(),
                'min': fairness_df[col].min(),
                'max': fairness_df[col].max(),
                'range': fairness_df[col].max() - fairness_df[col].min(),
                'cv': fairness_df[col].std() / fairness_df[col].mean() if fairness_df[col].mean() > 0 else np.nan
            }
            sport_analysis.append(stats)
            
            # 找出最好和最差
            best_idx = fairness_df[col].idxmax()
            worst_idx = fairness_df[col].idxmin()
            best_worst[sport] = {
                'best': {
                    'name': fairness_df.loc[best_idx, 'NAME'],
                    'value': fairness_df.loc[best_idx, col]
                },
                'worst': {
                    'name': fairness_df.loc[worst_idx, 'NAME'],
                    'value': fairness_df.loc[worst_idx, col]
                },
                'gap': fairness_df.loc[best_idx, col] - fairness_df.loc[worst_idx, col]
            }
    
    sport_stats_df = pd.DataFrame(sport_analysis)
    sport_stats_df = sport_stats_df.sort_values(by='cv', ascending=False).reset_index(drop=True)
    
    return sport_stats_df, best_worst

# ==================== 绘图函数 ====================

def generate_summary_plot(ranking_df, fairness_df, low_coverage_df, sport_stats_df, 
                          mean_venues, low_coverage_threshold,
                          sport_types=None,
                          output_path='borough_fairness_analysis_summary.png',
                          dpi=300):
    """
    生成综合报告汇总图
    
    参数:
        ranking_df: DataFrame，排名数据
        fairness_df: DataFrame，完整数据
        low_coverage_df: DataFrame，低覆盖数据
        sport_stats_df: DataFrame，sport 差异统计
        mean_venues: float，平均值
        low_coverage_threshold: float，低覆盖阈值
        sport_types: list，可选
        output_path: str，输出路径
        dpi: int，分辨率
    
    返回:
        output_path: str，生成的图片路径
    """
    if sport_types is None:
        sport_types = ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    fig = plt.figure(figsize=(20, 16))
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.35, wspace=0.15)
    
    bg_color = '#f8f9fa'
    fig.patch.set_facecolor(bg_color)
    
    main_color = '#2c3e50'
    accent_color = '#e74c3c'
    positive_color = '#27ae60'
    sport_colors = {
        'tennis': '#3498db',
        'soccer': '#2ecc71', 
        'basketball': '#e67e22',
        'fitness': '#9b59b6',
        'golf': '#34495e'
    }
    
    # 子图 1: 排名前 15
    ax1 = fig.add_subplot(gs[0, 0])
    n_top = min(15, len(ranking_df))
    top_15 = ranking_df.head(n_top).sort_values(by='venues_per_1000', ascending=True)
    bars1 = ax1.barh(top_15['NAME'], top_15['venues_per_1000'], color=positive_color, alpha=0.85, height=0.7)
    ax1.set_title(f'每千人场地数量排名 (前 {n_top} 名)', fontsize=14, fontweight='bold', color=main_color, pad=15)
    ax1.set_xlabel('每千人场地数量', fontsize=11, color=main_color)
    ax1.axvline(x=mean_venues, color=accent_color, linestyle='--', linewidth=2, alpha=0.7, label=f'平均值: {mean_venues:.2f}')
    ax1.legend(loc='lower right', fontsize=10)
    ax1.grid(axis='x', alpha=0.3)
    for bar, val in zip(bars1, top_15['venues_per_1000']):
        ax1.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height()/2, f'{val:.2f}', va='center', fontsize=9, color=main_color)
    
    # 子图 2: 低覆盖
    ax2 = fig.add_subplot(gs[0, 1])
    n_bottom = min(15, len(ranking_df))
    bottom_15 = ranking_df.tail(n_bottom).sort_values(by='venues_per_1000', ascending=True)
    bars2 = ax2.barh(bottom_15['NAME'], bottom_15['venues_per_1000'], color=accent_color, alpha=0.85, height=0.7)
    ax2.set_title(f'低覆盖 Boroughs (后 {n_bottom} 名)', fontsize=14, fontweight='bold', color=main_color, pad=15)
    ax2.set_xlabel('每千人场地数量', fontsize=11, color=main_color)
    ax2.axvline(x=low_coverage_threshold, color=main_color, linestyle=':', linewidth=2, alpha=0.7, label=f'阈值: {low_coverage_threshold:.2f}')
    ax2.legend(loc='lower right', fontsize=10)
    ax2.grid(axis='x', alpha=0.3)
    for bar, val in zip(bars2, bottom_15['venues_per_1000']):
        ax2.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height()/2, f'{val:.2f}', va='center', fontsize=9, color=main_color)
    
    # 子图 3: 各运动类型分布
    ax3 = fig.add_subplot(gs[1, :])
    sport_data = []
    for sport in sport_types:
        col = f'{sport}_per_1000'
        if col in fairness_df.columns:
            for _, row in fairness_df.iterrows():
                sport_data.append({'sport': sport, 'value': row[col]})
    sport_box_df = pd.DataFrame(sport_data)
    
    boxplot_data = []
    labels = []
    for sport in sport_types:
        values = sport_box_df[sport_box_df['sport'] == sport]['value'].values
        boxplot_data.append(values)
        labels.append(sport.upper())
    
    bp = ax3.boxplot(boxplot_data, labels=labels, patch_artist=True, medianprops={'color': main_color, 'linewidth': 2})
    for patch, sport in zip(bp['boxes'], sport_types):
        patch.set_facecolor(sport_colors.get(sport, '#888888'))
        patch.set_alpha(0.7)
    
    ax3.set_title('各运动类型每千人场地数量分布 (箱线图)', fontsize=14, fontweight='bold', color=main_color, pad=15)
    ax3.set_ylabel('每千人场地数量', fontsize=11, color=main_color)
    ax3.grid(axis='y', alpha=0.3)
    
    # 子图 4: 变异系数
    ax4 = fig.add_subplot(gs[2, 0])
    cv_values = [row['cv'] for _, row in sport_stats_df.iterrows()]
    sport_names = [row['sport'].upper() for _, row in sport_stats_df.iterrows()]
    colors_for_cv = [sport_colors.get(row['sport'], '#888888') for _, row in sport_stats_df.iterrows()]
    
    bars4 = ax4.bar(sport_names, cv_values, color=colors_for_cv, alpha=0.85, width=0.6)
    ax4.set_title('各运动类型变异系数 (CV) - 衡量地理分布不均', fontsize=12, fontweight='bold', color=main_color, pad=15)
    ax4.set_ylabel('变异系数 (CV)', fontsize=10, color=main_color)
    ax4.axhline(y=0.5, color=accent_color, linestyle='--', linewidth=1.5, alpha=0.6, label='高不均阈值 (0.5)')
    ax4.legend(loc='upper right', fontsize=9)
    ax4.grid(axis='y', alpha=0.3)
    for bar, val in zip(bars4, cv_values):
        ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02, f'{val:.2f}', ha='center', fontsize=10, color=main_color, fontweight='bold')
    
    # 子图 5: 摘要
    ax5 = fig.add_subplot(gs[2, 1])
    ax5.axis('off')
    
    best_borough = ranking_df.iloc[0]['NAME'] if len(ranking_df) > 0 else 'N/A'
    best_value = ranking_df.iloc[0]['venues_per_1000'] if len(ranking_df) > 0 else 0
    worst_borough = ranking_df.iloc[-1]['NAME'] if len(ranking_df) > 0 else 'N/A'
    worst_value = ranking_df.iloc[-1]['venues_per_1000'] if len(ranking_df) > 0 else 0
    
    most_unequal_sport = sport_stats_df.iloc[0]['sport'].upper() if len(sport_stats_df) > 0 else 'N/A'
    most_unequal_cv = sport_stats_df.iloc[0]['cv'] if len(sport_stats_df) > 0 else 0
    
    summary_text = f"""
┌─────────────────────────────────────────────────────┐
│              伦敦运动场地公平性分析摘要               │
├─────────────────────────────────────────────────────┤
│  总 Borough 数: {len(fairness_df):<32}│
│  低覆盖 Borough 数: {len(low_coverage_df):<26}│
│                                                     │
│  每千人场地数量统计:                                │
│    • 平均值: {mean_venues:.4f}                              │
│    • 中位数: {fairness_df['venues_per_1000'].median():.4f}                              │
│    • 标准差: {fairness_df['venues_per_1000'].std():.4f}                              │
│                                                     │
│  覆盖最好的 Borough:                                │
│    • {best_borough[:20]:<20}: {best_value:.4f} per 1k   │
│                                                     │
│  覆盖最差的 Borough:                                │
│    • {worst_borough[:20]:<20}: {worst_value:.4f} per 1k  │
│                                                     │
│  地理分布最不均的运动:                              │
│    • {most_unequal_sport:<20}: CV = {most_unequal_cv:.4f}       │
└─────────────────────────────────────────────────────┘
"""
    
    ax5.text(0.05, 0.5, summary_text, fontsize=11, fontfamily='monospace', verticalalignment='center', color=main_color)
    
    # 主标题
    fig.suptitle('伦敦 Borough 级别运动场地公平性分析报告', fontsize=20, fontweight='bold', color=main_color, y=0.98)
    plt.figtext(0.5, 0.02, '数据来源: OpenStreetMap | 人口数据: ONS 2021 年中估计', ha='center', fontsize=10, color='#7f8c8d')
    
    plt.savefig(output_path, dpi=dpi, bbox_inches='tight', facecolor=bg_color)
    plt.close()
    
    return output_path


def generate_coverage_map(fairness_data, mean_venues, low_coverage_threshold,
                          output_path='low_coverage_boroughs_map.png',
                          dpi=300):
    """
    生成低覆盖区域地图可视化
    
    参数:
        fairness_data: GeoDataFrame，包含 'coverage_category' 或将创建
        mean_venues: float，平均值
        low_coverage_threshold: float，低覆盖阈值
        output_path: str，输出路径
        dpi: int，分辨率
    
    返回:
        output_path: str，生成的图片路径
    """
    fig, ax = plt.subplots(figsize=(12, 10))
    
    # 定义覆盖等级
    def get_coverage_category(val, mean_val, low_threshold):
        if val < low_threshold:
            return '低覆盖'
        elif val < mean_val:
            return '中等覆盖'
        else:
            return '高覆盖'
    
    fairness_data['coverage_category'] = fairness_data['venues_per_1000'].apply(
        lambda x: get_coverage_category(x, mean_venues, low_coverage_threshold)
    )
    
    # 颜色映射
    color_map = {
        '高覆盖': '#27ae60',
        '中等覆盖': '#f39c12',
        '低覆盖': '#e74c3c'
    }
    
    main_color = '#2c3e50'
    
    # 绘制地图
    for category in ['高覆盖', '中等覆盖', '低覆盖']:
        subset = fairness_data[fairness_data['coverage_category'] == category]
        if len(subset) > 0:
            subset.plot(ax=ax, color=color_map[category], alpha=0.85, edgecolor='white', linewidth=0.5, label=category)
    
    ax.axis('off')
    ax.set_title('伦敦 Borough 运动场地覆盖等级分布', fontsize=16, fontweight='bold', color=main_color, pad=20)
    
    # 图例
    legend_elements = [
        Patch(facecolor=color_map['高覆盖'], alpha=0.85, label=f'高覆盖 (>{mean_venues:.2f})'),
        Patch(facecolor=color_map['中等覆盖'], alpha=0.85, label=f'中等覆盖 ({low_coverage_threshold:.2f}-{mean_venues:.2f})'),
        Patch(facecolor=color_map['低覆盖'], alpha=0.85, label=f'低覆盖 (<{low_coverage_threshold:.2f})')
    ]
    ax.legend(handles=legend_elements, loc='upper left', bbox_to_anchor=(0.02, 0.98), fontsize=11, title='每千人场地数量')
    
    # 标注低覆盖区域
    for idx, row in fairness_data[fairness_data['coverage_category'] == '低覆盖'].iterrows():
        centroid = row.geometry.centroid
        ax.text(centroid.x, centroid.y, row['NAME'], 
                fontsize=7, ha='center', va='center',
                fontweight='bold', color='white')
    
    plt.figtext(0.5, 0.03, '数据来源: OpenStreetMap | ONS 2021', ha='center', fontsize=10, color='#7f8c8d')
    plt.savefig(output_path, dpi=dpi, bbox_inches='tight')
    plt.close()
    
    return output_path

# ==================== 便捷函数：一键执行完整分析 ====================

def run_full_analysis(gdf, london_all, sport_types=None,
                      output_dir='.',
                      generate_plots=True):
    """
    一键执行完整的公平性分析
    
    参数:
        gdf: GeoDataFrame，运动场地数据
        london_all: GeoDataFrame，London borough 数据
        sport_types: list，可选
        output_dir: str，输出目录
        generate_plots: bool，是否生成图片
    
    返回:
        dict: 包含所有分析结果
    """
    import os
    
    if sport_types is None:
        sport_types = ['tennis', 'soccer', 'basketball', 'fitness', 'golf']
    
    results = {}
    
    # 1. 准备数据
    fairness_data, fairness_df = prepare_fairness_data(gdf, london_all, sport_types)
    results['fairness_data'] = fairness_data
    results['fairness_df'] = fairness_df
    
    # 2. 计算排名
    ranking_df = compute_ranking(fairness_df)
    results['ranking_df'] = ranking_df
    
    # 3. 计算低覆盖阈值和清单
    low_coverage_df, threshold_info = find_low_coverage_boroughs(fairness_df)
    results['low_coverage_df'] = low_coverage_df
    results['threshold_info'] = threshold_info
    results['mean_venues'] = threshold_info.get('mean', fairness_df['venues_per_1000'].mean())
    results['low_coverage_threshold'] = threshold_info['final_threshold']
    
    # 4. 分析 sport 差异
    sport_stats_df, best_worst = analyze_sport_disparities(fairness_df, sport_types)
    results['sport_stats_df'] = sport_stats_df
    results['sport_best_worst'] = best_worst
    
    # 5. 生成图片
    if generate_plots:
        summary_plot_path = os.path.join(output_dir, 'borough_fairness_analysis_summary.png')
        map_plot_path = os.path.join(output_dir, 'low_coverage_boroughs_map.png')
        
        try:
            generate_summary_plot(
                ranking_df, fairness_df, low_coverage_df, sport_stats_df,
                results['mean_venues'], results['low_coverage_threshold'],
                sport_types, summary_plot_path
            )
            results['summary_plot_path'] = summary_plot_path
        except Exception as e:
            results['summary_plot_error'] = str(e)
        
        try:
            generate_coverage_map(
                fairness_data, results['mean_venues'], results['low_coverage_threshold'],
                map_plot_path
            )
            results['map_plot_path'] = map_plot_path
        except Exception as e:
            results['map_plot_error'] = str(e)
    
    return results
