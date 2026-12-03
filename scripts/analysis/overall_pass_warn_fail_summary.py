#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Overall PASS/WARN/FAIL summary and pooled PAAD.

Purpose:
    Report the true pooled system-level result distribution:

        Among N eligible automated rule evaluations,
        X were PASS (x%), Y were WARN (y%), and Z were FAIL (z%).

    Also report:
        pooled PAAD = (WARN + FAIL) / (PASS + WARN + FAIL)
        item-specific PAAD median and range

Eligibility:
    1) Items excluded by plancheck_item_filters.py are not counted.
       This removes manual, display-only, and project-specific excluded rows.
    2) The primary denominator includes only PASS/WARN/FAIL rows.
       Other statuses are counted separately for auditing.

Python:
    3.8+
"""

import csv
import io
import os
import statistics
from collections import Counter, defaultdict

from plancheck_item_filters import should_exclude_record_from_paad


# =========================
# Editable paths
# =========================

LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")

OUTPUT_SUMMARY_TXT = "overall_pass_warn_fail_summary.txt"
OUTPUT_SUMMARY_CSV = "overall_pass_warn_fail_summary.csv"
OUTPUT_ITEM_CSV = "overall_item_specific_paad.csv"
OUTPUT_OTHER_STATUS_CSV = "overall_other_status_counts.csv"
OUTPUT_SKIPPED_LOGS_CSV = "overall_pass_warn_fail_skipped_logs.csv"

VALID_EXTENSIONS = {".csv"}
PRIMARY_RESULTS = {"PASS", "WARN", "FAIL"}


def normalize_text(value):
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def normalize_item(value):
    value = normalize_text(value)
    if value.endswith(":"):
        value = value[:-1].strip()
    return value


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
        if os.path.isfile(path) and os.path.splitext(name)[1].lower() in VALID_EXTENSIONS:
            yield path


def parse_eligible_rows(file_path):
    rows = read_csv_rows(file_path)
    header_idx = find_detail_header(rows)
    if header_idx is None:
        raise ValueError("Detail header not found")

    header = [normalize_text(x) for x in rows[header_idx]]
    records = []
    for row in rows[header_idx + 1:]:
        if not row or not any(normalize_text(x) for x in row):
            continue
        padded = list(row) + [""] * max(0, len(header) - len(row))
        rec = dict(zip(header, padded[:len(header)]))

        item = normalize_item(rec.get("Item", ""))
        if not item:
            continue
        if should_exclude_record_from_paad(item, rec.get("Value", "")):
            continue

        result = normalize_text(rec.get("Result", "")).upper()
        if not result:
            result = "EMPTY"

        records.append({
            "item": item,
            "result": result,
        })
    return records


def pct(numerator, denominator):
    if not denominator:
        return ""
    return round(float(numerator) / float(denominator) * 100.0, 4)


def fmt_pct(value):
    if value == "":
        return "NA"
    return "{:.2f}%".format(float(value))


def write_csv(path, rows, fieldnames):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main():
    if not os.path.isdir(LOG_FOLDER):
        raise FileNotFoundError("LOG_FOLDER does not exist: {}".format(LOG_FOLDER))
    if not os.path.isdir(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)

    overall = Counter()
    item_counts = defaultdict(Counter)
    other_status_counts = Counter()
    skipped_logs = []
    files_scanned = 0

    for file_path in iter_log_files(LOG_FOLDER):
        files_scanned += 1
        try:
            rows = parse_eligible_rows(file_path)
        except Exception as e:
            skipped_logs.append({
                "file_name": os.path.basename(file_path),
                "file_path": os.path.abspath(file_path),
                "error": str(e),
            })
            continue

        for row in rows:
            item = row["item"]
            result = row["result"]
            if result in PRIMARY_RESULTS:
                overall[result] += 1
                item_counts[item][result] += 1
            else:
                other_status_counts[result] += 1
                item_counts[item]["OTHER"] += 1

    pass_count = overall.get("PASS", 0)
    warn_count = overall.get("WARN", 0)
    fail_count = overall.get("FAIL", 0)
    primary_total = pass_count + warn_count + fail_count
    alert_count = warn_count + fail_count

    pass_percent = pct(pass_count, primary_total)
    warn_percent = pct(warn_count, primary_total)
    fail_percent = pct(fail_count, primary_total)
    pooled_paad_percent = pct(alert_count, primary_total)

    item_rows = []
    item_paads = []
    for item in sorted(item_counts.keys()):
        counts = item_counts[item]
        item_pass = counts.get("PASS", 0)
        item_warn = counts.get("WARN", 0)
        item_fail = counts.get("FAIL", 0)
        item_total = item_pass + item_warn + item_fail
        item_alert = item_warn + item_fail
        item_paad = (float(item_alert) / float(item_total)) if item_total else None
        if item_paad is not None:
            item_paads.append(item_paad)

        item_rows.append({
            "Item": item,
            "PASS": item_pass,
            "WARN": item_warn,
            "FAIL": item_fail,
            "PASS_WARN_FAIL_TOTAL": item_total,
            "WARN_plus_FAIL": item_alert,
            "PAAD": item_paad if item_paad is not None else "",
            "PAAD_percent": pct(item_alert, item_total),
            "OTHER_status_count": counts.get("OTHER", 0),
        })

    median_item_paad_percent = pct(statistics.median(item_paads), 1.0) if item_paads else ""
    min_item_paad_percent = pct(min(item_paads), 1.0) if item_paads else ""
    max_item_paad_percent = pct(max(item_paads), 1.0) if item_paads else ""

    summary_rows = [
        {"metric": "files_scanned", "value": files_scanned},
        {"metric": "logs_skipped_due_to_parse_error", "value": len(skipped_logs)},
        {"metric": "eligible_automated_rule_evaluations_PASS_WARN_FAIL", "value": primary_total},
        {"metric": "PASS_count", "value": pass_count},
        {"metric": "PASS_percent", "value": pass_percent},
        {"metric": "WARN_count", "value": warn_count},
        {"metric": "WARN_percent", "value": warn_percent},
        {"metric": "FAIL_count", "value": fail_count},
        {"metric": "FAIL_percent", "value": fail_percent},
        {"metric": "WARN_plus_FAIL_count", "value": alert_count},
        {"metric": "pooled_PAAD_percent", "value": pooled_paad_percent},
        {"metric": "item_specific_PAAD_median_percent", "value": median_item_paad_percent},
        {"metric": "item_specific_PAAD_min_percent", "value": min_item_paad_percent},
        {"metric": "item_specific_PAAD_max_percent", "value": max_item_paad_percent},
        {"metric": "other_status_total_not_in_primary_denominator", "value": sum(other_status_counts.values())},
    ]

    summary_csv_path = os.path.join(OUTPUT_FOLDER, OUTPUT_SUMMARY_CSV)
    item_csv_path = os.path.join(OUTPUT_FOLDER, OUTPUT_ITEM_CSV)
    other_status_path = os.path.join(OUTPUT_FOLDER, OUTPUT_OTHER_STATUS_CSV)
    skipped_path = os.path.join(OUTPUT_FOLDER, OUTPUT_SKIPPED_LOGS_CSV)
    summary_txt_path = os.path.join(OUTPUT_FOLDER, OUTPUT_SUMMARY_TXT)

    write_csv(summary_csv_path, summary_rows, ["metric", "value"])
    write_csv(item_csv_path, item_rows, [
        "Item", "PASS", "WARN", "FAIL", "PASS_WARN_FAIL_TOTAL",
        "WARN_plus_FAIL", "PAAD", "PAAD_percent", "OTHER_status_count",
    ])
    write_csv(
        other_status_path,
        [{"Result": k, "Count": v} for k, v in sorted(other_status_counts.items())],
        ["Result", "Count"],
    )
    if skipped_logs:
        write_csv(skipped_path, skipped_logs, ["file_name", "file_path", "error"])

    sentence = (
        "Among {total:,} eligible automated rule evaluations, "
        "{p:,} were PASS ({pp}), {w:,} were WARN ({wp}), and {f:,} were FAIL ({fp})."
    ).format(
        total=primary_total,
        p=pass_count,
        pp=fmt_pct(pass_percent),
        w=warn_count,
        wp=fmt_pct(warn_percent),
        f=fail_count,
        fp=fmt_pct(fail_percent),
    )

    paad_sentence = (
        "The pooled PAAD was {pooled}, whereas item-specific PAAD values had "
        "a median of {median} and ranged from {minv} to {maxv}."
    ).format(
        pooled=fmt_pct(pooled_paad_percent),
        median=fmt_pct(median_item_paad_percent),
        minv=fmt_pct(min_item_paad_percent),
        maxv=fmt_pct(max_item_paad_percent),
    )

    text_lines = [
        "Overall PASS/WARN/FAIL summary",
        "=" * 36,
        "Input folder: {}".format(os.path.abspath(LOG_FOLDER)),
        "Output folder: {}".format(os.path.abspath(OUTPUT_FOLDER)),
        "",
        sentence,
        paad_sentence,
        "",
        "Primary denominator:",
        "  PASS + WARN + FAIL after item exclusions from plancheck_item_filters.py",
        "",
        "Other statuses not included in the primary denominator: {}".format(sum(other_status_counts.values())),
    ]
    if other_status_counts:
        for status, count in sorted(other_status_counts.items()):
            text_lines.append("  {}: {}".format(status, count))
    if skipped_logs:
        text_lines.extend([
            "",
            "Skipped logs due to parse errors: {}".format(len(skipped_logs)),
            "See: {}".format(skipped_path),
        ])

    with open(summary_txt_path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(text_lines))

    print("Done.")
    print(sentence)
    print(paad_sentence)
    print("Summary TXT:", summary_txt_path)
    print("Summary CSV:", summary_csv_path)
    print("Item PAAD CSV:", item_csv_path)


if __name__ == "__main__":
    main()
