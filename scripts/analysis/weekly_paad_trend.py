#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Weekly PAAD trend analysis for supplied plan-check logs.

PAAD definition:
    PAAD = (WARN count + FAIL count) / (PASS + WARN + FAIL)

Excluded items are controlled by plancheck_item_filters.py, so pure manual,
display-only, and project-specific excluded rows do not enter this analysis.

Python:
    3.8+
"""

import csv
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import matplotlib.pyplot as plt
import pandas as pd

from plancheck_item_filters import (
    is_primary_valid_result,
    normalize_result_status,
    should_exclude_record_from_paad,
)


# =========================
# Editable paths
# =========================

LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")

OUTPUT_WEEKLY_CSV = "weekly_paad_trend.csv"
OUTPUT_PER_LOG_CSV = "weekly_paad_per_log.csv"
OUTPUT_TREND_STATS_CSV = "weekly_paad_trend_statistics.csv"
OUTPUT_SUMMARY_TXT = "weekly_paad_trend_summary.txt"
OUTPUT_PNG = "weekly_paad_trend.png"
OUTPUT_SVG = "weekly_paad_trend.svg"

VALID_EXTENSIONS = {".csv"}


def normalize_text(value):
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def parse_export_time(value):
    value = normalize_text(value)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except Exception:
            pass
    return None


def read_csv_rows(file_path):
    with open(file_path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        return list(csv.reader(f))


def find_detail_header(rows):
    for i, row in enumerate(rows):
        if len(row) >= 5:
            actual = [normalize_text(x).lower() for x in row[:5]]
            if actual == ["item", "value", "autoresult", "result", "prompt"]:
                return i
    return None


def week_fields(export_dt):
    iso = export_dt.isocalendar()
    year, week = int(iso[0]), int(iso[1])
    week_start = datetime.strptime("{}-{}-1".format(year, week), "%G-%V-%u")
    return {
        "week": "{}-W{:02d}".format(year, week),
        "week_start": week_start.strftime("%Y-%m-%d"),
    }


def week_fields_from_start(week_start_dt):
    iso = week_start_dt.isocalendar()
    year, week = int(iso[0]), int(iso[1])
    return {
        "week": "{}-W{:02d}".format(year, week),
        "week_start": week_start_dt.strftime("%Y-%m-%d"),
        "month": week_start_dt.strftime("%Y-%m"),
    }


def parse_log(file_path):
    rows = read_csv_rows(file_path)
    header_idx = find_detail_header(rows)
    if header_idx is None:
        raise ValueError("Detail header not found")

    summary = {}
    for row in rows[:header_idx]:
        if len(row) >= 2:
            key = normalize_text(row[0])
            if key:
                summary[key] = row[1]

    export_dt = parse_export_time(summary.get("ExportTime", ""))
    if export_dt is None:
        raise ValueError("Invalid or missing ExportTime")

    header = [normalize_text(x) for x in rows[header_idx]]
    result_counter = Counter()

    for row in rows[header_idx + 1:]:
        if not row or not any(normalize_text(x) for x in row):
            continue
        padded = list(row) + [""] * max(0, len(header) - len(row))
        rec = dict(zip(header, padded[:len(header)]))
        if should_exclude_record_from_paad(
            rec.get("Item", ""), rec.get("Value", "")
        ):
            continue
        result = normalize_result_status(rec.get("Result", ""))
        if is_primary_valid_result(result):
            result_counter[result] += 1

    total = sum(result_counter.values())
    warn = result_counter.get("WARN", 0)
    fail = result_counter.get("FAIL", 0)
    alert = warn + fail
    wf = week_fields(export_dt)

    return {
        "file_name": os.path.basename(file_path),
        "file_path": os.path.abspath(file_path),
        "export_time": normalize_text(summary.get("ExportTime", "")),
        "week": wf["week"],
        "week_start": wf["week_start"],
        "valid_denominator": total,
        "total_items": total,
        "pass_count": result_counter.get("PASS", 0),
        "warn_count": warn,
        "fail_count": fail,
        "alert_numerator": alert,
        "warn_plus_fail": alert,
        "paad": (float(alert) / float(total)) if total else None,
    }


def iter_log_files(folder):
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and os.path.splitext(name)[1].lower() in VALID_EXTENSIONS:
            yield path


def safe_percent(value):
    if value is None or pd.isna(value):
        return ""
    return round(float(value) * 100.0, 4)


def compute_weekly_rows(per_log_rows):
    grouped = defaultdict(list)
    for row in per_log_rows:
        grouped[row["week_start"]].append(row)

    if not grouped:
        return []

    start_dt = datetime.strptime(min(grouped.keys()), "%Y-%m-%d")
    end_dt = datetime.strptime(max(grouped.keys()), "%Y-%m-%d")

    weekly_rows = []
    previous_paad = None
    current_dt = start_dt
    while current_dt <= end_dt:
        wf = week_fields_from_start(current_dt)
        week_start = wf["week_start"]
        rows = grouped.get(week_start, [])

        if not rows:
            weekly_rows.append({
                "week": wf["week"],
                "week_start": week_start,
                "month": wf["month"],
                "has_log": "NO",
                "included_in_trend": "NO",
                "log_count": 0,
                "valid_denominator": 0,
                "total_items": 0,
                "pass_count": 0,
                "warn_count": 0,
                "fail_count": 0,
                "alert_numerator": 0,
                "warn_plus_fail": 0,
                "paad": None,
                "paad_percent": "",
                "mean_log_paad": None,
                "mean_log_paad_percent": "",
                "delta_paad_from_previous_week": None,
                "delta_paad_percent_points": "",
            })
            current_dt += timedelta(days=7)
            continue

        total_items = sum(r["valid_denominator"] for r in rows)
        pass_count = sum(r["pass_count"] for r in rows)
        warn_count = sum(r["warn_count"] for r in rows)
        fail_count = sum(r["fail_count"] for r in rows)
        alert_count = warn_count + fail_count
        paad = float(alert_count) / float(total_items) if total_items else None
        valid_log_paads = [r["paad"] for r in rows if r["paad"] is not None]
        mean_log_paad = sum(valid_log_paads) / len(valid_log_paads) if valid_log_paads else None
        delta = paad - previous_paad if paad is not None and previous_paad is not None else None
        if paad is not None:
            previous_paad = paad

        weekly_rows.append({
            "week": wf["week"],
            "week_start": week_start,
            "month": wf["month"],
            "has_log": "YES",
            "included_in_trend": "YES" if paad is not None else "NO",
            "log_count": len(rows),
            "valid_denominator": total_items,
            "total_items": total_items,
            "pass_count": pass_count,
            "warn_count": warn_count,
            "fail_count": fail_count,
            "alert_numerator": alert_count,
            "warn_plus_fail": alert_count,
            "paad": paad,
            "paad_percent": safe_percent(paad),
            "mean_log_paad": mean_log_paad,
            "mean_log_paad_percent": safe_percent(mean_log_paad),
            "delta_paad_from_previous_week": delta,
            "delta_paad_percent_points": safe_percent(delta),
        })
        current_dt += timedelta(days=7)
    return weekly_rows


def compute_trend(weekly_rows):
    trend_rows = trend_included_rows(weekly_rows)
    trend_test = binomial_trend_test(trend_rows)
    if len(trend_rows) < 2:
        return {
            "regression_model": "Unweighted OLS of weekly pooled PAAD percentage on week index",
            "weeks_included": len(trend_rows),
            "slope_percent_points_per_week": "",
            "slope_standard_error": "",
            "slope_ci95_lower": "",
            "slope_ci95_upper": "",
            "degrees_of_freedom": "",
            "p_value": "",
            "r_squared": "",
            "binomial_trend_z": trend_test["z"],
            "binomial_trend_p_value": trend_test["p_value"],
            "first_week": trend_rows[0]["week"] if trend_rows else "",
            "last_week": trend_rows[-1]["week"] if trend_rows else "",
            "first_paad_percent": safe_percent(trend_rows[0]["paad"]) if trend_rows else "",
            "last_paad_percent": safe_percent(trend_rows[-1]["paad"]) if trend_rows else "",
            "absolute_change_percent_points": "",
            "relative_change_percent": "",
            "interpretation": "Not enough weeks for trend analysis",
        }

    y = [float(r["paad"]) * 100.0 for r in trend_rows]
    x = [int(r["_plot_index"]) for r in trend_rows]
    p_value = ""
    slope_standard_error = ""
    slope_ci95_lower = ""
    slope_ci95_upper = ""
    degrees_of_freedom = len(x) - 2
    r_squared = ""

    try:
        from scipy.stats import linregress, t
        res = linregress(x, y)
        slope = float(res.slope)
        p_value = float(res.pvalue)
        slope_standard_error = float(res.stderr)
        r_squared = float(res.rvalue) ** 2
        if degrees_of_freedom > 0:
            critical_t = float(t.ppf(0.975, degrees_of_freedom))
            slope_ci95_lower = slope - critical_t * slope_standard_error
            slope_ci95_upper = slope + critical_t * slope_standard_error
    except Exception:
        x_mean = sum(x) / float(len(x))
        y_mean = sum(y) / float(len(y))
        denom = sum((xi - x_mean) ** 2 for xi in x)
        slope = sum((xi - x_mean) * (yi - y_mean) for xi, yi in zip(x, y)) / denom if denom else 0.0

    first = y[0]
    last = y[-1]
    absolute_change = last - first
    relative_change = (absolute_change / first * 100.0) if first else ""

    if absolute_change < 0:
        interpretation = "PAAD decreased from first to last week"
    elif absolute_change > 0:
        interpretation = "PAAD increased from first to last week"
    else:
        interpretation = "PAAD was unchanged from first to last week"

    return {
        "regression_model": "Unweighted OLS of weekly pooled PAAD percentage on week index",
        "weeks_included": len(trend_rows),
        "slope_percent_points_per_week": round(slope, 6),
        "slope_standard_error": round(slope_standard_error, 10) if isinstance(slope_standard_error, float) else slope_standard_error,
        "slope_ci95_lower": round(slope_ci95_lower, 6) if isinstance(slope_ci95_lower, float) else slope_ci95_lower,
        "slope_ci95_upper": round(slope_ci95_upper, 6) if isinstance(slope_ci95_upper, float) else slope_ci95_upper,
        "degrees_of_freedom": degrees_of_freedom,
        "p_value": round(p_value, 10) if isinstance(p_value, float) else p_value,
        "r_squared": round(r_squared, 10) if isinstance(r_squared, float) else r_squared,
        "binomial_trend_z": trend_test["z"],
        "binomial_trend_p_value": trend_test["p_value"],
        "first_week": trend_rows[0]["week"],
        "last_week": trend_rows[-1]["week"],
        "first_paad_percent": round(first, 4),
        "last_paad_percent": round(last, 4),
        "absolute_change_percent_points": round(absolute_change, 4),
        "relative_change_percent": round(relative_change, 4) if isinstance(relative_change, float) else relative_change,
        "interpretation": interpretation,
    }


def trend_included_rows(weekly_rows):
    rows = []
    for idx, row in enumerate(weekly_rows):
        if row.get("included_in_trend") != "YES":
            continue
        if row.get("paad") is None or row.get("paad") == "":
            continue
        if int(row.get("valid_denominator") or 0) <= 0:
            continue
        copied = dict(row)
        copied["_plot_index"] = idx
        rows.append(copied)
    return rows

def binomial_trend_test(rows):
    """Cochran-Armitage-style score test over ordered weeks."""
    if len(rows) < 2:
        return {"z": "", "p_value": ""}

    scores = [int(r.get("_plot_index", idx)) for idx, r in enumerate(rows)]
    totals = [int(r.get("valid_denominator") or 0) for r in rows]
    alerts = [int(r.get("alert_numerator") or 0) for r in rows]
    grand_total = sum(totals)
    grand_alerts = sum(alerts)
    if grand_total <= 0:
        return {"z": "", "p_value": ""}

    p = float(grand_alerts) / float(grand_total)
    if p <= 0.0 or p >= 1.0:
        return {"z": "", "p_value": ""}

    score_mean = sum(n * s for n, s in zip(totals, scores)) / float(grand_total)
    numerator = sum(s * (x - n * p) for s, x, n in zip(scores, alerts, totals))
    variance_part = sum(n * ((s - score_mean) ** 2) for s, n in zip(scores, totals))
    denominator = math.sqrt(p * (1.0 - p) * variance_part)
    if denominator <= 0:
        return {"z": "", "p_value": ""}

    z = numerator / denominator
    p_value = math.erfc(abs(z) / math.sqrt(2.0))
    return {"z": round(z, 6), "p_value": round(p_value, 10)}


def write_csv(path, rows, fieldnames):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def make_plot(weekly_rows, trend, output_png, output_svg):
    if not weekly_rows:
        return

    weeks = [r["week"] for r in weekly_rows]
    months = [r["month"] for r in weekly_rows]
    x_pos = list(range(len(weeks)))
    paad_percent = [
        float(r["paad"]) * 100.0 if r.get("paad") is not None and r.get("paad") != "" else float("nan")
        for r in weekly_rows
    ]
    log_counts = [int(r["log_count"]) for r in weekly_rows]

    fig_width = max(10, 0.45 * len(weeks) + 4)
    fig, ax1 = plt.subplots(figsize=(fig_width, 5.5))

    ax1.plot(
        x_pos,
        paad_percent,
        marker="o",
        linewidth=2.0,
        color="#4C72B0",
        label="Weekly PAAD",
    )
    ax1.set_ylabel("Weekly aggregate PAAD (%)")
    ax1.set_xlabel("Week within month")
    ax1.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
    ax1.spines["top"].set_visible(False)

    tick_labels = []
    previous_month = None
    month_start_positions = []
    for i, (week, month) in enumerate(zip(weeks, months)):
        week_number = week.split("-W")[-1]
        if month != previous_month:
            tick_labels.append("{}\nW{}".format(month, week_number))
            month_start_positions.append(i)
            previous_month = month
        else:
            tick_labels.append("W{}".format(week_number))

    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(tick_labels, rotation=45, ha="right")
    ax1.set_xlim(-0.6, len(x_pos) - 0.4)

    month_ranges = []
    for idx, start in enumerate(month_start_positions):
        end = month_start_positions[idx + 1] - 1 if idx + 1 < len(month_start_positions) else len(x_pos) - 1
        month_ranges.append((months[start], start, end))
        if start > 0:
            ax1.axvline(start - 0.5, linestyle=":", linewidth=0.8, color="#888888", alpha=0.6)

    for month, start, end in month_ranges:
        center = (start + end) / 2.0
        ax1.text(
            center,
            1.02,
            month,
            transform=ax1.get_xaxis_transform(),
            ha="center",
            va="bottom",
            fontsize=9,
            color="#444444",
        )

    for x, y in zip(x_pos, paad_percent):
        if math.isnan(y):
            continue
        ax1.text(x, y, "{:.1f}%".format(y), ha="center", va="bottom", fontsize=8)

    trend_rows = trend_included_rows(weekly_rows)
    if len(trend_rows) >= 2 and isinstance(trend.get("slope_percent_points_per_week"), (int, float)):
        slope = float(trend["slope_percent_points_per_week"])
        first_x = int(trend_rows[0]["_plot_index"])
        first_y = float(trend_rows[0]["paad"]) * 100.0
        intercept = first_y - slope * first_x
        trend_line = [
            intercept + slope * i if weekly_rows[i].get("included_in_trend") == "YES" else float("nan")
            for i in x_pos
        ]
        ax1.plot(
            x_pos,
            trend_line,
            linestyle="--",
            linewidth=1.5,
            color="#D55E00",
            label="Linear trend",
        )

    ax2 = ax1.twinx()
    ax2.bar(x_pos, log_counts, alpha=0.18, color="#009E73", label="Log count")
    ax2.set_ylabel("Selected log count")
    ax2.spines["top"].set_visible(False)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="best", frameon=False)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(output_png, dpi=300, bbox_inches="tight")
    plt.savefig(output_svg, bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    if not os.path.isdir(LOG_FOLDER):
        raise FileNotFoundError("LOG_FOLDER does not exist: {}".format(LOG_FOLDER))

    per_log_rows = []
    skipped = []
    for file_path in iter_log_files(LOG_FOLDER):
        try:
            per_log_rows.append(parse_log(file_path))
        except Exception as e:
            skipped.append({
                "file_name": os.path.basename(file_path),
                "file_path": os.path.abspath(file_path),
                "error": str(e),
            })

    weekly_rows = compute_weekly_rows(per_log_rows)
    trend = compute_trend(weekly_rows)

    per_log_fields = [
        "file_name", "file_path", "export_time", "week", "week_start",
        "valid_denominator", "total_items", "pass_count", "warn_count", "fail_count",
        "alert_numerator", "warn_plus_fail", "paad",
    ]
    weekly_fields = [
        "week", "week_start", "month", "has_log", "included_in_trend", "log_count", "valid_denominator", "total_items", "pass_count",
        "warn_count", "fail_count", "alert_numerator", "warn_plus_fail",
        "paad", "paad_percent", "mean_log_paad", "mean_log_paad_percent",
        "delta_paad_from_previous_week", "delta_paad_percent_points",
    ]

    per_log_path = os.path.join(OUTPUT_FOLDER, OUTPUT_PER_LOG_CSV)
    weekly_path = os.path.join(OUTPUT_FOLDER, OUTPUT_WEEKLY_CSV)
    write_csv(per_log_path, per_log_rows, per_log_fields)
    write_csv(weekly_path, weekly_rows, weekly_fields)

    trend_stats_path = os.path.join(OUTPUT_FOLDER, OUTPUT_TREND_STATS_CSV)
    trend_stats_fields = [
        "regression_model", "weeks_included",
        "slope_percent_points_per_week", "slope_standard_error",
        "slope_ci95_lower", "slope_ci95_upper", "degrees_of_freedom",
        "p_value", "r_squared", "binomial_trend_z",
        "binomial_trend_p_value", "first_week", "last_week",
        "first_paad_percent", "last_paad_percent",
        "absolute_change_percent_points", "relative_change_percent",
        "interpretation",
    ]
    write_csv(trend_stats_path, [trend], trend_stats_fields)

    if skipped:
        write_csv(
            os.path.join(OUTPUT_FOLDER, "weekly_paad_skipped_logs.csv"),
            skipped,
            ["file_name", "file_path", "error"],
        )

    summary_path = os.path.join(OUTPUT_FOLDER, OUTPUT_SUMMARY_TXT)
    summary_lines = [
        "Weekly PAAD trend analysis",
        "=" * 35,
        "Input folder: {}".format(os.path.abspath(LOG_FOLDER)),
        "Output folder: {}".format(os.path.abspath(OUTPUT_FOLDER)),
        "",
        "Parsed logs: {}".format(len(per_log_rows)),
        "Skipped logs: {}".format(len(skipped)),
        "Weeks: {}".format(len(weekly_rows)),
        "Weeks with no retained logs: {}".format(sum(1 for r in weekly_rows if r.get("has_log") == "NO")),
        "Weeks included in trend analysis: {}".format(sum(1 for r in weekly_rows if r.get("included_in_trend") == "YES")),
        "",
        "First week: {}".format(trend.get("first_week", "")),
        "Last week: {}".format(trend.get("last_week", "")),
        "First PAAD (%): {}".format(trend.get("first_paad_percent", "")),
        "Last PAAD (%): {}".format(trend.get("last_paad_percent", "")),
        "Absolute change (percentage points): {}".format(trend.get("absolute_change_percent_points", "")),
        "Relative change (%): {}".format(trend.get("relative_change_percent", "")),
        "Slope (percentage points/week): {}".format(trend.get("slope_percent_points_per_week", "")),
        "Slope standard error: {}".format(trend.get("slope_standard_error", "")),
        "Slope 95% CI (percentage points/week): [{}, {}]".format(
            trend.get("slope_ci95_lower", ""), trend.get("slope_ci95_upper", "")
        ),
        "Slope degrees of freedom: {}".format(trend.get("degrees_of_freedom", "")),
        "Trend p-value: {}".format(trend.get("p_value", "")),
        "Trend R-squared: {}".format(trend.get("r_squared", "")),
        "Binomial trend z: {}".format(trend.get("binomial_trend_z", "")),
        "Binomial trend p-value: {}".format(trend.get("binomial_trend_p_value", "")),
        "Interpretation: {}".format(trend.get("interpretation", "")),
    ]
    with open(summary_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(summary_lines))

    make_plot(
        weekly_rows,
        trend,
        os.path.join(OUTPUT_FOLDER, OUTPUT_PNG),
        os.path.join(OUTPUT_FOLDER, OUTPUT_SVG),
    )

    print("Done.")
    print("Parsed logs:", len(per_log_rows))
    print("Weeks:", len(weekly_rows))
    print("Weekly CSV:", weekly_path)
    print("Trend statistics CSV:", trend_stats_path)
    print("Per-log CSV:", per_log_path)
    print("Summary:", summary_path)
    print("Figure PNG:", os.path.join(OUTPUT_FOLDER, OUTPUT_PNG))
    print("Figure SVG:", os.path.join(OUTPUT_FOLDER, OUTPUT_SVG))


if __name__ == "__main__":
    main()




