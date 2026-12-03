#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Sensitivity analysis for weekly aggregate PAAD definitions.

Scenarios:
    1) primary
       Current prespecified exclusions in plancheck_item_filters.py.
    2) include_target_margins_lateral
       Same as primary, but Target margins Lateral is retained.
    3) exclude_manual_display_only
       Excludes only Manual and Display Only items from the classification
       table, retaining project-specific excluded rows.

Outputs:
    weekly_paad_sensitivity.csv
    weekly_paad_sensitivity_summary.csv

Python:
    3.8+
"""

import csv
import io
import math
import os
from collections import Counter, defaultdict
from datetime import datetime

from plancheck_item_filters import (
    EXCLUDED_PAAD_CHECK_MODES,
    get_item_metadata,
    is_primary_valid_result,
    normalize_item_key,
    normalize_result_status,
    RANGE_SHIFTER_KEYS,
    is_range_shifter_absent,
    should_exclude_record_from_paad,
    should_exclude_from_paad,
)


LOG_FOLDER = os.environ.get(
    "PLANCHECK_LOG_FOLDER", "input_logs"
)
OUTPUT_FOLDER = os.environ.get(
    "PLANCHECK_OUTPUT_FOLDER", "output"
)

TARGET_MARGIN_KEYS = {
    normalize_item_key("Target margins Lateral"),
    normalize_item_key("Target Margins (Lateral)"),
}


def normalize_text(value):
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def normalize_item(value):
    value = normalize_text(value)
    if value.endswith(":"):
        value = value[:-1].strip()
    return value


def parse_export_time(value):
    value = normalize_text(value)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except Exception:
            pass
    return None


def week_id(dt):
    iso = dt.isocalendar()
    year, week = int(iso[0]), int(iso[1])
    start = datetime.strptime("{}-{}-1".format(year, week), "%G-%V-%u")
    return "{}-W{:02d}".format(year, week), start.strftime("%Y-%m-%d"), start.strftime("%Y-%m")


def read_text(file_path):
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with open(file_path, "r", encoding=encoding, newline="") as f:
                return f.read()
        except UnicodeDecodeError as e:
            last_error = e
    raise last_error


def read_csv_rows(file_path):
    return list(csv.reader(io.StringIO(read_text(file_path))))


def find_detail_header(rows):
    for i, row in enumerate(rows):
        if len(row) >= 5:
            actual = [normalize_text(x).lower() for x in row[:5]]
            if actual == ["item", "value", "autoresult", "result", "prompt"]:
                return i
    return None


def iter_log_files(folder):
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and name.lower().endswith(".csv"):
            yield path


def include_item(item, value, scenario):
    key = normalize_item_key(item)
    if key in RANGE_SHIFTER_KEYS and is_range_shifter_absent(value):
        return False
    if key == normalize_item_key("ROI over Max Points"):
        return False
    if scenario == "primary":
        return not should_exclude_record_from_paad(item, value)

    if scenario == "include_target_margins_lateral":
        if key in TARGET_MARGIN_KEYS:
            return True
        return not should_exclude_record_from_paad(item, value)

    if scenario == "exclude_manual_display_only":
        meta = get_item_metadata(item)
        if meta is None:
            return True
        mode = meta.get("Check Mode", "").strip().lower()
        return mode not in EXCLUDED_PAAD_CHECK_MODES

    raise ValueError("Unknown scenario: {}".format(scenario))


def binomial_trend_test(rows):
    if len(rows) < 2:
        return "", ""
    scores = list(range(len(rows)))
    totals = [int(r.get("valid_denominator") or 0) for r in rows]
    alerts = [int(r.get("alert_numerator") or 0) for r in rows]
    grand_total = sum(totals)
    grand_alerts = sum(alerts)
    if grand_total <= 0:
        return "", ""
    p = float(grand_alerts) / float(grand_total)
    if p <= 0.0 or p >= 1.0:
        return "", ""
    score_mean = sum(n * s for n, s in zip(totals, scores)) / float(grand_total)
    numerator = sum(s * (x - n * p) for s, x, n in zip(scores, alerts, totals))
    variance_part = sum(n * ((s - score_mean) ** 2) for s, n in zip(scores, totals))
    denominator = math.sqrt(p * (1.0 - p) * variance_part)
    if denominator <= 0:
        return "", ""
    z = numerator / denominator
    return round(z, 6), round(math.erfc(abs(z) / math.sqrt(2.0)), 10)


def main():
    if not os.path.isdir(LOG_FOLDER):
        raise FileNotFoundError("LOG_FOLDER does not exist: {}".format(LOG_FOLDER))
    if not os.path.isdir(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)

    scenarios = ["primary", "include_target_margins_lateral", "exclude_manual_display_only"]
    grouped = {scenario: defaultdict(Counter) for scenario in scenarios}
    log_counts = defaultdict(set)

    for file_path in iter_log_files(LOG_FOLDER):
        rows = read_csv_rows(file_path)
        header_idx = find_detail_header(rows)
        if header_idx is None:
            continue

        summary = {}
        for row in rows[:header_idx]:
            if len(row) >= 2:
                key = normalize_text(row[0])
                if key:
                    summary[key] = row[1]
        export_dt = parse_export_time(summary.get("ExportTime", ""))
        if export_dt is None:
            continue
        week, week_start, month = week_id(export_dt)

        header = [normalize_text(x) for x in rows[header_idx]]
        for row in rows[header_idx + 1:]:
            if not row or not any(normalize_text(x) for x in row):
                continue
            padded = list(row) + [""] * max(0, len(header) - len(row))
            rec = dict(zip(header, padded[:len(header)]))
            item = normalize_item(rec.get("Item", ""))
            result = normalize_result_status(rec.get("Result", ""))
            if not is_primary_valid_result(result):
                continue

            for scenario in scenarios:
                if not include_item(item, rec.get("Value", ""), scenario):
                    continue
                key = (week_start, week, month)
                grouped[scenario][key]["valid_denominator"] += 1
                if result in {"WARN", "FAIL"}:
                    grouped[scenario][key]["alert_numerator"] += 1
                log_counts[(scenario, key)].add(file_path)

    rows_out = []
    summary_rows = []
    for scenario in scenarios:
        scenario_rows = []
        for key in sorted(grouped[scenario].keys()):
            week_start, week, month = key
            valid = grouped[scenario][key]["valid_denominator"]
            alert = grouped[scenario][key]["alert_numerator"]
            paad = float(alert) / float(valid) if valid else None
            row = {
                "scenario": scenario,
                "week": week,
                "week_start": week_start,
                "month": month,
                "log_count": len(log_counts[(scenario, key)]),
                "valid_denominator": valid,
                "alert_numerator": alert,
                "paad": paad if paad is not None else "",
                "paad_percent": round(paad * 100.0, 4) if paad is not None else "",
            }
            rows_out.append(row)
            scenario_rows.append(row)

        z, p_value = binomial_trend_test(scenario_rows)
        first = scenario_rows[0]["paad_percent"] if scenario_rows else ""
        last = scenario_rows[-1]["paad_percent"] if scenario_rows else ""
        summary_rows.append({
            "scenario": scenario,
            "weeks": len(scenario_rows),
            "first_week": scenario_rows[0]["week"] if scenario_rows else "",
            "last_week": scenario_rows[-1]["week"] if scenario_rows else "",
            "first_paad_percent": first,
            "last_paad_percent": last,
            "absolute_change_percent_points": round(float(last) - float(first), 4) if first != "" and last != "" else "",
            "binomial_trend_z": z,
            "binomial_trend_p_value": p_value,
        })

    with open(os.path.join(OUTPUT_FOLDER, "weekly_paad_sensitivity.csv"), "w", encoding="utf-8-sig", newline="") as f:
        fieldnames = ["scenario", "week", "week_start", "month", "log_count", "valid_denominator", "alert_numerator", "paad", "paad_percent"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows_out:
            writer.writerow(row)

    with open(os.path.join(OUTPUT_FOLDER, "weekly_paad_sensitivity_summary.csv"), "w", encoding="utf-8-sig", newline="") as f:
        fieldnames = [
            "scenario", "weeks", "first_week", "last_week", "first_paad_percent",
            "last_paad_percent", "absolute_change_percent_points",
            "binomial_trend_z", "binomial_trend_p_value",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in summary_rows:
            writer.writerow(row)

    print("Done.")
    print("Scenarios:", ", ".join(scenarios))
    print("Outputs written to:", OUTPUT_FOLDER)


if __name__ == "__main__":
    main()
