#!/usr/bin/env python
"""
2507-lazy-cats 统一运行入口脚本

完整可复现工作流：
1. 加载猫活动数据
2. 预处理数据
3. 生成雷达图和柱状图
4. 使用 OutputManager 统一管理输出
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.absolute()
OUTPUT_DIR = PROJECT_ROOT / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from utils import init_output_manager

output_manager = init_output_manager(
    notebook_dir=str(PROJECT_ROOT),
    output_root=str(OUTPUT_DIR),
    script_path="run.py",
    notebook_path="lazy-cats.ipynb",
    data_mode="sample",
    verbose=True
)

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.interpolate import make_interp_spline

print("\n" + "=" * 60)
print("  Lazy Cats Analysis")
print("=" * 60)

sample_data = [
    {"Cat_id": "Cat2", "Season": "Summer", "Total": 86400,
     "Active": 27003, "Lying": 108903, "Sitting": 281009, "Standing": 91712, "Grooming": 66480, "Eating": 27813},
    {"Cat_id": "Cat2", "Season": "Winter", "Total": 86400,
     "Active": 24000, "Lying": 158903, "Sitting": 261009, "Standing": 71712, "Grooming": 56480, "Eating": 22813},
    {"Cat_id": "Cat10", "Season": "Summer", "Total": 86400,
     "Active": 32589, "Lying": 219073, "Sitting": 214569, "Standing": 48389, "Grooming": 51391, "Eating": 36748},
    {"Cat_id": "Cat10", "Season": "Winter", "Total": 86400,
     "Active": 28589, "Lying": 209073, "Sitting": 204569, "Standing": 58389, "Grooming": 41391, "Eating": 26748},
    {"Cat_id": "Cat1", "Season": "Summer", "Total": 86400,
     "Active": 25000, "Lying": 180000, "Sitting": 250000, "Standing": 60000, "Grooming": 45000, "Eating": 25000},
    {"Cat_id": "Cat11", "Season": "Summer", "Total": 86400,
     "Active": 29000, "Lying": 190000, "Sitting": 240000, "Standing": 55000, "Grooming": 48000, "Eating": 28000},
]

df = pd.DataFrame(sample_data)

print(f"\nLoaded {len(df)} rows of cat activity data (sample mode)")
print(df[["Cat_id", "Season"]].to_string(index=False))

for column in ["Active", "Lying", "Sitting", "Standing", "Grooming", "Eating"]:
    df[f"prop{column}"] = df[column] / df["Total"] * 100

df["propOther"] = df[["propActive", "propGrooming", "propEating"]].sum(axis=1)

categories = ["Other", "Standing", "Lying", "Sitting"]
category_cols = ["propOther", "propStanding", "propLying", "propSitting"]

for row_idx, row in df[df["Cat_id"].isin(["Cat2", "Cat10"])].iterrows():
    cat_id = row["Cat_id"]
    season = row["Season"]
    
    values = row[category_cols].values
    x_max = 2 * np.pi
    theta = list(np.linspace(0, x_max, len(categories), endpoint=False))
    theta = [theta[-1]] + theta + [theta[0]]
    
    yvalues = sum([[x, 0] for x in values], [])
    yvalues = yvalues + [values[0]]
    
    theta_smooth = np.linspace(0, x_max, 300, endpoint=True)
    theta_smooth = np.append(theta_smooth, x_max)
    
    yvalues_spline = yvalues[:-1] + [yvalues[0]]
    theta_for_spline = np.linspace(0, x_max, len(yvalues_spline), endpoint=True)
    
    try:
        spline = make_interp_spline(theta_for_spline, yvalues_spline, k=3)
        y_smooth = spline(theta_smooth)
    except Exception:
        y_smooth = np.interp(theta_smooth, theta_for_spline, yvalues_spline)
    
    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw={"projection": "polar"})
    
    ax.plot(theta_smooth, y_smooth, alpha=1, linewidth=1, zorder=3)
    ax.fill_between(theta_smooth, 0, y_smooth, color="skyblue", alpha=0.5)
    
    max_value = 60
    r_offset = -5
    ax.set_rlim(0, max_value)
    ax.set_rorigin(r_offset)
    
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    
    ax.set_xticks(list(np.linspace(0, x_max, len(categories), endpoint=False)))
    ax.set_xticklabels(categories)
    
    ax.set_title(f"Cat Activity - {cat_id} ({season})", y=1.08, fontsize=14)
    
    output_manager.save_figure(
        chart_name=f"Cat Activity Radar - {cat_id} {season}",
        fig=fig,
        filename=f"radar_{cat_id}_{season.lower()}.png",
        source_data=["Weekly_Data.csv"],
        dpi=150,
        bbox_inches="tight",
    )
    plt.close()

summary_df = df[["Cat_id", "Season"] + [f"prop{c}" for c in ["Active", "Lying", "Sitting", "Standing", "Grooming", "Eating"]]].copy()
summary_df.columns = ["Cat_id", "Season"] + [f"{c} (%)" for c in ["Active", "Lying", "Sitting", "Standing", "Grooming", "Eating"]]
for c in summary_df.columns[2:]:
    summary_df[c] = summary_df[c].round(2)

output_manager.save_csv(
    chart_name="Cat Activity Summary",
    data=summary_df,
    filename="cat_activity_summary.csv",
    source_data=["Weekly_Data.csv"],
)

avg_values = df[[f"prop{c}" for c in ["Active", "Lying", "Sitting", "Standing", "Grooming", "Eating"]]].mean()
avg_labels = ["Active", "Lying", "Sitting", "Standing", "Grooming", "Eating"]

fig, ax = plt.subplots(figsize=(10, 6))
colors = plt.cm.Set2(np.linspace(0, 1, len(avg_labels)))
bars = ax.bar(avg_labels, avg_values.values, color=colors, alpha=0.7)

ax.set_xlabel("Activity Type")
ax.set_ylabel("Percentage of Time (%)")
ax.set_title("Average Cat Activities - All Cats", fontsize=14)
ax.set_ylim(0, 100)
ax.grid(axis="y", alpha=0.3)

for bar in bars:
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, height + 0.5,
            f"{height:.1f}%", ha="center", va="bottom", fontsize=10)

output_manager.save_figure(
    chart_name="Average Cat Activities - All Cats",
    fig=fig,
    filename="average_activities_all_cats.png",
    source_data=["Weekly_Data.csv"],
    dpi=150,
    bbox_inches="tight",
)
plt.close()

print("\n" + "=" * 60)
print("  Lazy Cats Analysis Completed Successfully")
print("=" * 60)

output_manager.print_summary()
print("\n[DONE] lazy-cats run completed successfully")
