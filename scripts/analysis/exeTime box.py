# -*- coding: utf-8 -*-

import os
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import mannwhitneyu

# =========================
# 配置区
# =========================

OUTPUT_DIR = os.environ.get(
    "PLANCHECK_OUTPUT_FOLDER", "output"
)
INPUT_CSV = os.environ.get(
    "PLANCHECK_EXECUTION_TIME_CSV",
    os.path.join(OUTPUT_DIR, "execution_time_per_file.csv"),
)
OUTPUT_FIG = "Figure3_execution_time_boxplot.png"
OUTPUT_STATS = "Figure3_execution_time_plot_stats.csv"

# whis 设置：
# 1.5 表示标准箱线图 whisker = 1.5 × IQR
# (0, 100) 表示 whisker 显示 min 到 max
WHIS = 1.5

SHOW_FLIERS = True


# =========================
# 读取数据
# =========================

df = pd.read_csv(INPUT_CSV)

required_cols = ["execution_time_seconds", "has_roi_over_max_points_item"]
for col in required_cols:
    if col not in df.columns:
        raise ValueError("Required column not found: %s" % col)

# 只保留有运行时间记录的日志
df_time = df.dropna(subset=["execution_time_seconds"]).copy()

if df_time.empty:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    stats_path = os.path.join(OUTPUT_DIR, OUTPUT_STATS)
    pd.DataFrame(columns=[
        "group", "n", "mean", "std", "median", "min", "p25", "p75", "max",
        "mann_whitney_p_value"
    ]).to_csv(stats_path, index=False, encoding="utf-8-sig")
    print("No logs with execution time were found; treated as early-version format difference.")
    print("Saved empty stats to:", stats_path)
    raise SystemExit(0)

# 分组标签
df_time["group_label"] = df_time["has_roi_over_max_points_item"].map({
    False: "ROI Check disabled",
    True: "ROI Check enabled"
})

# 固定顺序
group_order = ["ROI Check disabled", "ROI Check enabled"]

data = []
labels = []

for group in group_order:
    values = df_time.loc[df_time["group_label"] == group, "execution_time_seconds"].astype(float).values
    data.append(values)
    labels.append("%s\n(n=%d)" % (group, len(values)))

# =========================
# 统计量和检验
# =========================

summary_rows = []

for group, values in zip(group_order, data):
    s = pd.Series(values)
    summary_rows.append({
        "group": group,
        "n": int(s.count()),
        "mean": float(s.mean()),
        "std": float(s.std(ddof=1)),
        "median": float(s.median()),
        "min": float(s.min()),
        "p25": float(s.quantile(0.25)),
        "p75": float(s.quantile(0.75)),
        "max": float(s.max()),
    })

# Mann–Whitney U test
if len(data[0]) > 0 and len(data[1]) > 0:
    u_res = mannwhitneyu(data[0], data[1], alternative="two-sided")
    p_value = float(u_res.pvalue)
else:
    p_value = None

stats_df = pd.DataFrame(summary_rows)
stats_df["mann_whitney_p_value"] = p_value

os.makedirs(OUTPUT_DIR, exist_ok=True)
stats_path = os.path.join(OUTPUT_DIR, OUTPUT_STATS)
stats_df.to_csv(stats_path, index=False, encoding="utf-8-sig")


# =========================
# 作图
# =========================

fig, ax = plt.subplots(figsize=(6, 6))

box = ax.boxplot(
    data,
    tick_labels=labels,
    whis=WHIS,
    showfliers=SHOW_FLIERS,
    patch_artist=True
)

# 不强制指定颜色，保持期刊默认风格
colors = ["#4C72B0", "#DD8452"]  # blue, orange

for patch, color in zip(box["boxes"], colors):
    patch.set_facecolor(color)
    patch.set_alpha(0.6)

# 标注中位数
for i, values in enumerate(data, start=1):
    if len(values) == 0:
        continue
    median = pd.Series(values).median()
    ax.text(
        i + 0.10,
        median,
        "%.1f" % median,
        ha="left",
        va="center",
        fontsize=9
    )

ax.set_ylabel("Execution Time (s)")
ax.set_title("Distribution of Script Execution Time")
ax.set_yscale("linear")

ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.6)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

# 可选：在图上标注 p 值
if p_value is not None:
    ymax = max([max(v) for v in data if len(v) > 0])
    ax.text(
        1.5,
        ymax * 0.95,
        "Mann–Whitney U test: p = %.3g" % p_value,
        ha="center",
        va="top",
        fontsize=9
    )

plt.tight_layout()

fig_path = os.path.join(OUTPUT_DIR, OUTPUT_FIG)
plt.savefig(fig_path, dpi=300)
plt.show()

print("Total files in input:", len(df))
print("Files with execution time:", len(df_time))
print("ROI Check disabled n:", len(data[0]))
print("ROI Check enabled n:", len(data[1]))
print("Mann–Whitney U p value:", p_value)
print("Saved figure to:", fig_path)
print("Saved stats to:", stats_path)
