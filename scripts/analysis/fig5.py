# -*- coding: utf-8 -*-

import os
import pandas as pd
import matplotlib.pyplot as plt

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

OUTPUT_PNG = "Figure5_hierarchical_distribution.png"
OUTPUT_SVG = "Figure5_hierarchical_distribution.svg"
OUTPUT_SUMMARY_CSV = "Figure5_hierarchical_summary.csv"

# Figure 5A 中“high-frequency items”的定义
# 推荐用 Figure 4 PAAD 排名前 10 项
TOP_N = 10


# =========================
# Item 层级映射
# 必须与你论文 Table 1 的 hierarchy level 保持一致
# =========================

HIERARCHY_MAP = {
    # Plan-level / plan-related checks
    "ROI over Max Points": "Plan-level",
    "CT-Stopping Power Ratio": "Plan-level",
    "PV Points": "Plan-level",
    "Plan Name": "Plan-level",
    "Laser Points": "Plan-level",
    "RO Density Uncertainty (%)": "Plan-level",
    "Patient position": "Plan-level",

    # Beam-set-level checks
    "Setup Beams": "Beam-set-level",
    "BeamSet Name": "Beam-set-level",

    # Beam-level checks
    "Target margins Lateral": "Beam-level",
    "Spot Spacing": "Beam-level",
    "Snout Position (cm)": "Beam-level",
    "Energy Layer Spacing": "Beam-level",
    "Range Shifter (by gantry match)": "Beam-level",
    "Min spot (10^6 NP/fx)": "Beam-level",
    "Spot Tune ID": "Beam-level",
    "Couch Rotation Angle (deg)": "Beam-level",
    "Gantry angle(deg)": "Beam-level",
    "Spot Pattern": "Beam-level",
}


# =========================
# 层级显示顺序和颜色
# =========================

LEVEL_ORDER = [
    "Plan-level",
    "Beam-set-level",
    "Beam-level",
]

LEVEL_COLORS = {
    "Plan-level": "#4C72B0",
    "Beam-set-level": "#55A868",
    "Beam-level": "#DD8452",
    "Unknown": "#999999",
}


# =========================
# 读取数据
# =========================

df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")

required_cols = ["Item", "TOTAL", "WARN_plus_FAIL"]
for col in required_cols:
    if col not in df.columns:
        raise ValueError("Required column not found: %s" % col)

df["TOTAL"] = pd.to_numeric(df["TOTAL"], errors="coerce").fillna(0)
df["WARN_plus_FAIL"] = pd.to_numeric(df["WARN_plus_FAIL"], errors="coerce").fillna(0)

# 如果 CSV 里没有 paad 列，则自动计算
if "paad" not in df.columns:
    df["paad"] = df["WARN_plus_FAIL"] / df["TOTAL"].replace(0, pd.NA)
else:
    df["paad"] = pd.to_numeric(df["paad"], errors="coerce")

df = df[df["TOTAL"] > 0].copy()
df = df[~df["Item"].apply(should_exclude_from_paad)].copy()

# 添加 hierarchy level
df["Hierarchy"] = df["Item"].map(HIERARCHY_MAP).fillna("Unknown")

unknown_items = df.loc[df["Hierarchy"] == "Unknown", "Item"].tolist()
if unknown_items:
    print("WARNING: These items have no hierarchy mapping:")
    for item in unknown_items:
        print("  -", item)

# 按 PAAD 从高到低排序
df_ranked = df.sort_values("paad", ascending=False).copy()


# =========================
# Figure 5A：Top N 高频项的层级数量
# =========================

top_df = df_ranked.head(TOP_N).copy()

count_by_level = (
    top_df.groupby("Hierarchy")
    .size()
    .reindex(LEVEL_ORDER, fill_value=0)
)

# 如果有 Unknown，也加入
if "Unknown" in top_df["Hierarchy"].values:
    count_by_level.loc["Unknown"] = (top_df["Hierarchy"] == "Unknown").sum()


# =========================
# Figure 5B：全部 alert events 的层级贡献
# =========================

alerts_by_level = (
    df.groupby("Hierarchy")["WARN_plus_FAIL"]
    .sum()
    .reindex(LEVEL_ORDER, fill_value=0)
)

if "Unknown" in df["Hierarchy"].values:
    alerts_by_level.loc["Unknown"] = df.loc[df["Hierarchy"] == "Unknown", "WARN_plus_FAIL"].sum()

total_alerts = alerts_by_level.sum()

if total_alerts > 0:
    alert_percent_by_level = alerts_by_level / total_alerts * 100.0
else:
    alert_percent_by_level = alerts_by_level * 0


# =========================
# 输出核对表
# =========================

summary_rows = []

for level in alerts_by_level.index:
    summary_rows.append({
        "Hierarchy": level,
        "TopN_high_frequency_item_count": int(count_by_level.get(level, 0)),
        "Alert_events_WARN_plus_FAIL": int(alerts_by_level.get(level, 0)),
        "Alert_event_contribution_percent": float(alert_percent_by_level.get(level, 0)),
    })

summary_df = pd.DataFrame(summary_rows)

os.makedirs(OUTPUT_DIR, exist_ok=True)
summary_path = os.path.join(OUTPUT_DIR, OUTPUT_SUMMARY_CSV)
summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")


# =========================
# 作图
# =========================

fig, axes = plt.subplots(1, 2, figsize=(10, 4.8))

levels = list(alerts_by_level.index)
colors = [LEVEL_COLORS.get(level, "#999999") for level in levels]


# ---------- Figure 5A ----------
ax = axes[0]

values_a = [count_by_level.get(level, 0) for level in levels]

bars_a = ax.bar(
    levels,
    values_a,
    color=colors,
    alpha=0.85
)

ax.set_ylabel("Number of high-frequency items")
ax.set_title("(A) High-frequency items by hierarchy")
ax.set_ylim(0, max(values_a) + 1 if max(values_a) > 0 else 1)

# 柱顶标数字
for bar in bars_a:
    height = bar.get_height()
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        height + 0.05,
        "%d" % int(height),
        ha="center",
        va="bottom",
        fontsize=9
    )

ax.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.tick_params(axis="x", rotation=25)


# ---------- Figure 5B ----------
ax = axes[1]

values_b = [alert_percent_by_level.get(level, 0) for level in levels]
alerts_raw = [alerts_by_level.get(level, 0) for level in levels]

bars_b = ax.bar(
    levels,
    values_b,
    color=colors,
    alpha=0.85
)

ax.set_ylabel("Alert-event contribution (%)")
ax.set_title("(B) Alert contribution by hierarchy")
ax.set_ylim(0, max(values_b) * 1.20 if max(values_b) > 0 else 1)

# 柱顶标：百分比 + 原始 alert count
for bar, percent, raw_count in zip(bars_b, values_b, alerts_raw):
    height = bar.get_height()
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        height + max(values_b) * 0.02 if max(values_b) > 0 else height + 0.05,
        "%.1f\n(%d)" % (percent, int(raw_count)),
        ha="center",
        va="bottom",
        fontsize=9
    )

ax.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.tick_params(axis="x", rotation=25)


plt.tight_layout()

out_png = os.path.join(OUTPUT_DIR, OUTPUT_PNG)
out_svg = os.path.join(OUTPUT_DIR, OUTPUT_SVG)

plt.savefig(out_png, dpi=300, bbox_inches="tight")
plt.savefig(out_svg, bbox_inches="tight")
plt.show()


# =========================
# 控制台输出
# =========================

print("Saved figure:")
print("  PNG:", out_png)
print("  SVG:", out_svg)
print("Saved summary CSV:")
print("  CSV:", summary_path)

print("\nTop %d items used for Figure 5A:" % TOP_N)
print(top_df[["Item", "paad", "WARN_plus_FAIL", "TOTAL", "Hierarchy"]].to_string(index=False))

print("\nFigure 5 summary:")
print(summary_df.to_string(index=False))
