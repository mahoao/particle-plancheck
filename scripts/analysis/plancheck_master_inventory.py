#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Build a master item inventory for the plan-check log analysis.

Outputs:
    1) master_item_inventory.csv
       Observed item names, classification, result counts, and PAAD inclusion.
    2) master_inventory_summary.csv
       Counts by check mode and PAAD inclusion.
    3) supplementary_rule_table_template.csv
       Template for Supplementary Table S1.
    4) functional_verification_matrix_template.csv
       Template for Supplementary Table S2.

Python:
    3.8+
"""

import csv
import io
import os
from collections import Counter, defaultdict

from plancheck_item_filters import (
    CLASSIFICATION_ROWS,
    get_item_metadata,
    is_primary_valid_result,
    normalize_item_key,
    normalize_result_status,
    paad_exclusion_reason,
    RANGE_SHIFTER_KEYS,
    is_range_shifter_absent,
    should_exclude_from_paad,
)


LOG_FOLDER = os.environ.get(
    "PLANCHECK_LOG_FOLDER", "input_logs"
)
OUTPUT_FOLDER = os.environ.get(
    "PLANCHECK_OUTPUT_FOLDER", "output"
)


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
        if os.path.isfile(path) and name.lower().endswith(".csv"):
            yield path


def write_csv(path, rows, fieldnames):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def scan_observed_items():
    stats = defaultdict(Counter)
    display_names = {}

    if not os.path.isdir(LOG_FOLDER):
        raise FileNotFoundError("LOG_FOLDER does not exist: {}".format(LOG_FOLDER))

    for file_path in iter_log_files(LOG_FOLDER):
        rows = read_csv_rows(file_path)
        header_idx = find_detail_header(rows)
        if header_idx is None:
            continue
        header = [normalize_text(x) for x in rows[header_idx]]
        for row in rows[header_idx + 1:]:
            if not row or not any(normalize_text(x) for x in row):
                continue
            padded = list(row) + [""] * max(0, len(header) - len(row))
            rec = dict(zip(header, padded[:len(header)]))
            item = normalize_item(rec.get("Item", ""))
            if not item:
                continue
            key = normalize_item_key(item)
            if key in RANGE_SHIFTER_KEYS and is_range_shifter_absent(
                rec.get("Value", "")
            ):
                continue
            display_names.setdefault(key, item)
            result = normalize_result_status(rec.get("Result", ""))
            stats[key]["OBSERVED_ROWS"] += 1
            stats[key][result] += 1
            if is_primary_valid_result(result):
                stats[key]["VALID_DENOMINATOR"] += 1
                if result in {"WARN", "FAIL"}:
                    stats[key]["ALERT_NUMERATOR"] += 1
    return stats, display_names


def main():
    if not os.path.isdir(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)

    observed_stats, display_names = scan_observed_items()
    all_keys = set(observed_stats.keys())
    for row in CLASSIFICATION_ROWS:
        all_keys.add(normalize_item_key(row["Item"]))

    inventory_rows = []
    for key in sorted(all_keys, key=lambda k: display_names.get(k, k).lower()):
        item = display_names.get(key, "")
        meta = get_item_metadata(item) if item else None
        if meta is None:
            for row in CLASSIFICATION_ROWS:
                if normalize_item_key(row["Item"]) == key:
                    meta = row
                    item = row["Item"]
                    break
        if item == "":
            item = key

        counts = observed_stats.get(key, Counter())
        valid = counts.get("VALID_DENOMINATOR", 0)
        alert = counts.get("ALERT_NUMERATOR", 0)
        included = not should_exclude_from_paad(item)

        inventory_rows.append({
            "Item": item,
            "Level": meta.get("Level", "") if meta else "",
            "Severity": meta.get("Severity", "") if meta else "",
            "Check Mode": meta.get("Check Mode", "UNCLASSIFIED") if meta else "UNCLASSIFIED",
            "Observed_rows": counts.get("OBSERVED_ROWS", 0),
            "PASS": counts.get("PASS", 0),
            "WARN": counts.get("WARN", 0),
            "FAIL": counts.get("FAIL", 0),
            "Valid_denominator_PASS_WARN_FAIL": valid,
            "Alert_numerator_WARN_FAIL": alert,
            "Item_specific_PAAD_percent": round(alert / valid * 100.0, 4) if valid else "",
            "Included_in_item_level_PAAD": "YES" if included else "NO",
            "Included_in_weekly_aggregate_PAAD": "YES" if included else "NO",
            "Exclusion_reason": paad_exclusion_reason(item),
        })

    summary_counter = Counter()
    for row in inventory_rows:
        summary_counter["total_inventory_items"] += 1
        summary_counter["mode_" + row["Check Mode"]] += 1
        if row["Included_in_item_level_PAAD"] == "YES":
            summary_counter["included_in_paad"] += 1
        else:
            summary_counter["excluded_from_paad"] += 1
        if row["Observed_rows"]:
            summary_counter["observed_items"] += 1
    summary_rows = [{"metric": k, "value": v} for k, v in sorted(summary_counter.items())]

    inventory_fields = [
        "Item", "Level", "Severity", "Check Mode", "Observed_rows",
        "PASS", "WARN", "FAIL", "Valid_denominator_PASS_WARN_FAIL",
        "Alert_numerator_WARN_FAIL", "Item_specific_PAAD_percent",
        "Included_in_item_level_PAAD", "Included_in_weekly_aggregate_PAAD",
        "Exclusion_reason",
    ]
    write_csv(os.path.join(OUTPUT_FOLDER, "master_item_inventory.csv"), inventory_rows, inventory_fields)
    write_csv(os.path.join(OUTPUT_FOLDER, "master_inventory_summary.csv"), summary_rows, ["metric", "value"])

    rule_rows = []
    for row in inventory_rows:
        rule_rows.append({
            "Item name": row["Item"],
            "Level": row["Level"],
            "Severity": row["Severity"],
            "Check mode": row["Check Mode"],
            "Data source/object": "",
            "Applicable condition": "",
            "Decision rule": "",
            "Output status": "PASS/WARN/FAIL/Manual/Display",
            "Manual confirmation": "",
            "Exclusion from analysis": row["Exclusion_reason"],
        })
    write_csv(
        os.path.join(OUTPUT_FOLDER, "supplementary_rule_table_template.csv"),
        rule_rows,
        [
            "Item name", "Level", "Severity", "Check mode", "Data source/object",
            "Applicable condition", "Decision rule", "Output status",
            "Manual confirmation", "Exclusion from analysis",
        ],
    )

    verification_rows = []
    for row in inventory_rows:
        if row["Check Mode"] in {"Fully Automated", "Semi-Automated"}:
            verification_rows.append({
                "Rule": row["Item"],
                "Condition": "",
                "Test input": "",
                "Expected output": "",
                "Observed output": "",
                "Result": "",
            })
    write_csv(
        os.path.join(OUTPUT_FOLDER, "functional_verification_matrix_template.csv"),
        verification_rows,
        ["Rule", "Condition", "Test input", "Expected output", "Observed output", "Result"],
    )

    print("Done.")
    print("Inventory items:", len(inventory_rows))
    print("Outputs written to:", OUTPUT_FOLDER)


if __name__ == "__main__":
    main()
