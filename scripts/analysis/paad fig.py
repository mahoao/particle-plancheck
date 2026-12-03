# -*- coding: utf-8 -*-

import os
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from plancheck_item_filters import should_exclude_from_paad


# =========================
# 配置区
# =========================

OUTPUT_DIR = os.environ.get(
    "PLANCHECK_OUTPUT_FOLDER", "output"
)
INPUT_CSV = os.environ.get(
    "PLANCHECK_ITEM_SUMMARY_CSV",
    os.path.join(OUTPUT_DIR, "item_status_summary.csv"),
)

OUTPUT_PNG = "Figure4_item_level_alert_frequency.png"
OUTPUT_SVG = "Figure4_item_level_alert_frequency.svg"
OUTPUT_SORTED_CSV = "Figure4_item_level_alert_frequency_sorted.csv"


# =========================
# Severity 映射
# 注意：这里的 item 名称必须与你 CSV 里的 Item 完全一致
# =========================

SEVERITY_MAP = {
    # Administrative
    "ROI over Max Points": "Administrative",
    "Setup Beams": "Administrative",
    "BeamSet Name": "Administrative",
    "Plan Name": "Administrative",

    # Plan-Affecting
    "Target margins Lateral": "Plan-Affecting",
    "CT-Stopping Power Ratio": "Plan-Affecting",
    "Spot Spacing": "Plan-Affecting",
    "PV Points": "Plan-Affecting",
    "Snout Position (cm)": "Plan-Affecting",
    "Energy Layer Spacing": "Plan-Affecting",
    "RO Density Uncertainty (%)": "Plan-Affecting",

    # Clinical-Critical
    "Laser Points": "Clinical-Critical",
    "Range Shifter (by gantry match)": "Clinical-Critical",
    "Min spot (10^6 NP/fx)": "Clinical-Critical",
    "Spot Tune ID": "Clinical-Critical",
    "Couch Rotation Angle (deg)": "Clinical-Critical",
    "Gantry angle(deg)": "Clinical-Critical",
    "Patient position": "Clinical-Critical",
    "Spot Pattern": "Clinical-Critical",
}


# =========================
# 颜色设置
# =========================
# 可按需要微调，但不建议太鲜艳

SEVERITY_COLORS = {
    "Clinical-Critical": "#D55E00",  # muted red/orange-red
    "Plan-Affecting": "#E69F00",     # amber/yellow-orange
    "Administrative": "#009E73",     # green
    "Unknown": "#999999",            # gray
}


# =========================
# 读取数据
# =========================

df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")

required_cols = ["Item", "TOTAL", "WARN_plus_FAIL"]
for col in required_cols:
    if col not in df.columns:
        raise ValueError("Required column not found: %s" % col)

# 数值列转换
df["TOTAL"] = pd.to_numeric(df["TOTAL"], errors="coerce").fillna(0)
df["WARN_plus_FAIL"] = pd.to_numeric(df["WARN_plus_FAIL"], errors="coerce").fillna(0)

# 如果没有 paad 列，自动计算
if "paad" not in df.columns:
    df["paad"] = df["WARN_plus_FAIL"] / df["TOTAL"].replace(0, pd.NA)
else:
    df["paad"] = pd.to_numeric(df["paad"], errors="coerce")

# 去掉 TOTAL 为 0 的项
df = df[df["TOTAL"] > 0].copy()
df = df[~df["Item"].apply(should_exclude_from_paad)].copy()

# 添加 severity
df["Severity"] = df["Item"].map(SEVERITY_MAP).fillna("Unknown")

# 检查是否有未映射 severity 的 item
unknown_items = df.loc[df["Severity"] == "Unknown", "Item"].tolist()
if unknown_items:
    print("WARNING: These items have no severity mapping:")
    for item in unknown_items:
        print("  -", item)

# 按 PAAD 从低到高排序，这样 barh 最上方显示最高 PAAD
df_plot = df.sort_values("paad", ascending=True).copy()

# 生成百分比
df_plot["PAAD_percent"] = df_plot["paad"] * 100.0

# 保存排序结果：从高到低保存，便于论文填数
df_sorted_out = df.sort_values("paad", ascending=False).copy()
out_csv = os.path.join(OUTPUT_DIR, OUTPUT_SORTED_CSV)
os.makedirs(OUTPUT_DIR, exist_ok=True)
df_sorted_out.to_csv(out_csv, index=False, encoding="utf-8-sig")


# =========================
# 作图
# =========================

fig_height = max(6, 0.35 * len(df_plot) + 1.5)
fig, ax = plt.subplots(figsize=(8, fig_height))

bar_colors = [SEVERITY_COLORS.get(s, "#999999") for s in df_plot["Severity"]]

bars = ax.barh(
    df_plot["Item"],
    df_plot["PAAD_percent"],
    color=bar_colors,
    alpha=0.85
)

# 条形末端标注：PAAD百分比 + alert/total
max_x = df_plot["PAAD_percent"].max()
label_offset = max_x * 0.015 if max_x > 0 else 0.5

for bar, (_, row) in zip(bars, df_plot.iterrows()):
    x = bar.get_width()
    y = bar.get_y() + bar.get_height() / 2

    label = "%.1f (%d/%d)" % (
        row["PAAD_percent"],
        int(row["WARN_plus_FAIL"]),
        int(row["TOTAL"])
    )

    ax.text(
        x + label_offset,
        y,
        label,
        va="center",
        ha="left",
        fontsize=8
    )

# 坐标轴和标题
ax.set_xlabel("Item-specific PAAD (%)")
ax.set_ylabel("")
ax.set_title("Item-level Alert-triggering Frequency")

# x 轴范围留出文字标注空间
ax.set_xlim(0, max_x * 1.25 if max_x > 0 else 1)

# 网格和边框
ax.grid(axis="x", linestyle="--", linewidth=0.5, alpha=0.6)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

# 图例
legend_handles = [
    Patch(facecolor=SEVERITY_COLORS["Clinical-Critical"], label="Clinical-Critical"),
    Patch(facecolor=SEVERITY_COLORS["Plan-Affecting"], label="Plan-Affecting"),
    Patch(facecolor=SEVERITY_COLORS["Administrative"], label="Administrative"),
]

if "Unknown" in set(df_plot["Severity"]):
    legend_handles.append(Patch(facecolor=SEVERITY_COLORS["Unknown"], label="Unknown"))

ax.legend(
    handles=legend_handles,
    title="Severity",
    loc="lower right",
    frameon=False
)

plt.tight_layout()

# =========================
# 保存
# =========================

out_png = os.path.join(OUTPUT_DIR, OUTPUT_PNG)
out_svg = os.path.join(OUTPUT_DIR, OUTPUT_SVG)

plt.savefig(out_png, dpi=300, bbox_inches="tight")
plt.savefig(out_svg, bbox_inches="tight")
plt.show()

print("Saved figure:")
print("  PNG:", out_png)
print("  SVG:", out_svg)
print("Saved sorted table:")
print("  CSV:", out_csv)

print("\nSummary:")
print("Items plotted:", len(df_plot))
print("Median PAAD:", df["paad"].median())
print("PAAD range:", df["paad"].min(), "-", df["paad"].max())
