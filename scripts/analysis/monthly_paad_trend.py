#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Monthly PAAD trend analysis for supplied plan-check logs.

PAAD definition used here:
    PAAD = (WARN count + FAIL count) / (PASS + WARN + FAIL)

The script groups supplied logs by ExportTime month, writes monthly
tables, and generates trend figures to show whether alert/error frequency
changes after plan-check use.

Python:
    3.8+
"""

import csv
import io
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime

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

OUTPUT_MONTHLY_CSV = "monthly_paad_trend.csv"
OUTPUT_PER_LOG_CSV = "monthly_paad_per_log.csv"
OUTPUT_SUMMARY_TXT = "monthly_paad_trend_summary.txt"
OUTPUT_PNG = "monthly_paad_trend.png"
OUTPUT_SVG = "monthly_paad_trend.svg"

VALID_EXTENSIONS = {".csv"}


# =========================
# Helpers
# =========================

def normalize_text(value):
    if value is None:
        return ""
    value = str(value).strip()
    return re.sub(r"\s+", " ", value)


def parse_export_time(value):
    value = normalize_text(value)
    if not value:
        return None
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

    header = [normalize_text(x) for x in rows[header_idx]]
    detail_records = []
    for row in rows[header_idx + 1:]:
        if not row or not any(normalize_text(x) for x in row):
            continue
        padded = list(row) + [""] * max(0, len(header) - len(row))
        detail_records.append(dict(zip(header, padded[:len(header)])))

    export_time_text = normalize_text(summary.get("ExportTime", ""))
    export_dt = parse_export_time(export_time_text)
    if export_dt is None:
        raise ValueError("Invalid or missing ExportTime")

    result_counter = Counter()
    for rec in detail_records:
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
    pass_count = result_counter.get("PASS", 0)

    return {
        "file_name": os.path.basename(file_path),
        "file_path": os.path.abspath(file_path),
        "export_time": export_time_text,
        "month": export_dt.strftime("%Y-%m"),
        "month_start": export_dt.strftime("%Y-%m-01"),
        "valid_denominator": total,
        "total_items": total,
        "pass_count": pass_count,
        "warn_count": warn,
        "fail_count": fail,
        "alert_numerator": alert,
        "warn_plus_fail": alert,
        "paad": (float(alert) / float(total)) if total else None,
    }


def iter_log_files(folder):
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        if os.path.splitext(name)[1].lower() in VALID_EXTENSIONS:
            yield path


def safe_percent(value):
    if value is None or pd.isna(value):
        return ""
    return round(float(value) * 100.0, 4)


def compute_monthly_rows(per_log_rows):
    grouped = defaultdict(list)
    for row in per_log_rows:
        grouped[row["month"]].append(row)

    monthly_rows = []
    previous_paad = None
    for month in sorted(grouped.keys()):
        rows = grouped[month]
        total_items = sum(r["valid_denominator"] for r in rows)
        warn_count = sum(r["warn_count"] for r in rows)
        fail_count = sum(r["fail_count"] for r in rows)
        pass_count = sum(r["pass_count"] for r in rows)
        alert_count = warn_count + fail_count
        paad = float(alert_count) / float(total_items) if total_items else None
        mean_log_paad = sum(r["paad"] for r in rows if r["paad"] is not None) / len(rows) if rows else None
        delta = paad - previous_paad if paad is not None and previous_paad is not None else None
        previous_paad = paad

        monthly_rows.append({
            "month": month,
            "month_start": "{}-01".format(month),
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
            "delta_paad_from_previous_month": delta,
            "delta_paad_percent_points": safe_percent(delta),
        })
    return monthly_rows


def compute_trend(monthly_rows):
    trend_test = binomial_trend_test(monthly_rows)
    if len(monthly_rows) < 2:
        return {
            "slope_percent_points_per_month": "",
            "p_value": "",
            "binomial_trend_z": trend_test["z"],
            "binomial_trend_p_value": trend_test["p_value"],
            "first_month": monthly_rows[0]["month"] if monthly_rows else "",
            "last_month": monthly_rows[-1]["month"] if monthly_rows else "",
            "first_paad_percent": safe_percent(monthly_rows[0]["paad"]) if monthly_rows else "",
            "last_paad_percent": safe_percent(monthly_rows[-1]["paad"]) if monthly_rows else "",
            "absolute_change_percent_points": "",
            "relative_change_percent": "",
            "interpretation": "Not enough months for trend analysis",
        }

    y = [float(r["paad"]) * 100.0 for r in monthly_rows]
    x = list(range(len(y)))

    p_value = ""
    try:
        from scipy.stats import linregress
        res = linregress(x, y)
        slope = float(res.slope)
        p_value = float(res.pvalue)
    except Exception:
        # Fallback when scipy is unavailable.
        x_mean = sum(x) / float(len(x))
        y_mean = sum(y) / float(len(y))
        denom = sum((xi - x_mean) ** 2 for xi in x)
        slope = sum((xi - x_mean) * (yi - y_mean) for xi, yi in zip(x, y)) / denom if denom else 0.0

    first = y[0]
    last = y[-1]
    absolute_change = last - first
    relative_change = (absolute_change / first * 100.0) if first else ""

    if absolute_change < 0:
        interpretation = "PAAD decreased from first to last month"
    elif absolute_change > 0:
        interpretation = "PAAD increased from first to last month"
    else:
        interpretation = "PAAD was unchanged from first to last month"

    return {
        "slope_percent_points_per_month": round(slope, 6),
        "p_value": round(p_value, 10) if isinstance(p_value, float) else p_value,
        "binomial_trend_z": trend_test["z"],
        "binomial_trend_p_value": trend_test["p_value"],
        "first_month": monthly_rows[0]["month"],
        "last_month": monthly_rows[-1]["month"],
        "first_paad_percent": round(first, 4),
        "last_paad_percent": round(last, 4),
        "absolute_change_percent_points": round(absolute_change, 4),
        "relative_change_percent": round(relative_change, 4) if isinstance(relative_change, float) else relative_change,
        "interpretation": interpretation,
    }


def binomial_trend_test(rows):
    """Cochran-Armitage-style score test over ordered months."""
    if len(rows) < 2:
        return {"z": "", "p_value": ""}

    scores = list(range(len(rows)))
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


def make_plot(monthly_rows, trend, output_png, output_svg):
    if not monthly_rows:
        return

    months = [r["month"] for r in monthly_rows]
    paad_percent = [float(r["paad"]) * 100.0 for r in monthly_rows]
    log_counts = [int(r["log_count"]) for r in monthly_rows]

    fig, ax1 = plt.subplots(figsize=(10, 5.5))

    ax1.plot(
        months,
        paad_percent,
        marker="o",
        linewidth=2.0,
        color="#4C72B0",
        label="Monthly PAAD",
    )
    ax1.set_ylabel("Monthly aggregate PAAD (%)")
    ax1.set_xlabel("Month")
    ax1.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.tick_params(axis="x", rotation=35)

    for x, y in zip(months, paad_percent):
        ax1.text(x, y, "{:.1f}%".format(y), ha="center", va="bottom", fontsize=8)

    if len(months) >= 2 and isinstance(trend.get("slope_percent_points_per_month"), (int, float)):
        slope = float(trend["slope_percent_points_per_month"])
        intercept = paad_percent[0]
        trend_line = [intercept + slope * i for i in range(len(months))]
        ax1.plot(
            months,
            trend_line,
            linestyle="--",
            linewidth=1.5,
            color="#D55E00",
            label="Linear trend",
        )

    ax2 = ax1.twinx()
    ax2.bar(
        months,
        log_counts,
        alpha=0.18,
        color="#009E73",
        label="Log count",
    )
    ax2.set_ylabel("Selected log count")
    ax2.spines["top"].set_visible(False)

    title = "Monthly PAAD Trend After Plan Check"
    change = trend.get("absolute_change_percent_points", "")
    if isinstance(change, (int, float)):
        title += " ({:+.1f} percentage points)".format(float(change))
    ax1.set_title(title)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="best", frameon=False)

    plt.tight_layout()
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

    monthly_rows = compute_monthly_rows(per_log_rows)
    trend = compute_trend(monthly_rows)

    per_log_fields = [
        "file_name", "file_path", "export_time", "month", "month_start",
        "valid_denominator", "total_items", "pass_count", "warn_count", "fail_count",
        "alert_numerator", "warn_plus_fail", "paad",
    ]
    monthly_fields = [
        "month", "month_start", "log_count", "valid_denominator", "total_items", "pass_count",
        "warn_count", "fail_count", "alert_numerator", "warn_plus_fail",
        "paad", "paad_percent", "mean_log_paad", "mean_log_paad_percent",
        "delta_paad_from_previous_month", "delta_paad_percent_points",
    ]

    per_log_path = os.path.join(OUTPUT_FOLDER, OUTPUT_PER_LOG_CSV)
    monthly_path = os.path.join(OUTPUT_FOLDER, OUTPUT_MONTHLY_CSV)
    write_csv(per_log_path, per_log_rows, per_log_fields)
    write_csv(monthly_path, monthly_rows, monthly_fields)

    if skipped:
        write_csv(
            os.path.join(OUTPUT_FOLDER, "monthly_paad_skipped_logs.csv"),
            skipped,
            ["file_name", "file_path", "error"],
        )

    summary_path = os.path.join(OUTPUT_FOLDER, OUTPUT_SUMMARY_TXT)
    summary_lines = [
        "Monthly PAAD trend analysis",
        "=" * 36,
        "Input folder: {}".format(os.path.abspath(LOG_FOLDER)),
        "Output folder: {}".format(os.path.abspath(OUTPUT_FOLDER)),
        "",
        "Parsed logs: {}".format(len(per_log_rows)),
        "Skipped logs: {}".format(len(skipped)),
        "Months: {}".format(len(monthly_rows)),
        "",
        "First month: {}".format(trend.get("first_month", "")),
        "Last month: {}".format(trend.get("last_month", "")),
        "First PAAD (%): {}".format(trend.get("first_paad_percent", "")),
        "Last PAAD (%): {}".format(trend.get("last_paad_percent", "")),
        "Absolute change (percentage points): {}".format(trend.get("absolute_change_percent_points", "")),
        "Relative change (%): {}".format(trend.get("relative_change_percent", "")),
        "Slope (percentage points/month): {}".format(trend.get("slope_percent_points_per_month", "")),
        "Trend p-value: {}".format(trend.get("p_value", "")),
        "Binomial trend z: {}".format(trend.get("binomial_trend_z", "")),
        "Binomial trend p-value: {}".format(trend.get("binomial_trend_p_value", "")),
        "Interpretation: {}".format(trend.get("interpretation", "")),
    ]
    with open(summary_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(summary_lines))

    make_plot(
        monthly_rows,
        trend,
        os.path.join(OUTPUT_FOLDER, OUTPUT_PNG),
        os.path.join(OUTPUT_FOLDER, OUTPUT_SVG),
    )

    print("Done.")
    print("Parsed logs:", len(per_log_rows))
    print("Months:", len(monthly_rows))
    print("Monthly CSV:", monthly_path)
    print("Per-log CSV:", per_log_path)
    print("Summary:", summary_path)
    print("Figure PNG:", os.path.join(OUTPUT_FOLDER, OUTPUT_PNG))
    print("Figure SVG:", os.path.join(OUTPUT_FOLDER, OUTPUT_SVG))


if __name__ == "__main__":
    main()
