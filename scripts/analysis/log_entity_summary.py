#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Batch statistics for plan-check CSV logs.

Definition of the same beamset:
    same Patient Name + same Patient ID + same Plan Name + same BeamSet Name

Python version:
    3.8+

Outputs:
    1) log_records.csv
       One row per log file.
    2) beamset_summary.csv
       One descriptive row per distinct beamset; log_records.csv retains every input log.
    3) repeated_beamsets.csv
       Only beamsets that were run more than once.
    4) run_count_distribution.csv
       Distribution of how many times each unique beamset was run.
    5) summary.txt
       Human-readable overall summary.
"""

import csv
import os
import re
from collections import Counter, defaultdict
from datetime import datetime

# =========================
# Fixed paths (edit here)
# =========================
INPUT_DIR = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_DIR = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")

# If True, scan subfolders recursively.
RECURSIVE = False

# File filter. Keep this broad enough unless you are certain all logs share one suffix.
VALID_EXTENSIONS = {".csv"}


# =========================
# Utilities
# =========================
def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def normalize_text(value):
    """Normalize text for grouping without being overly aggressive."""
    if value is None:
        return ""
    value = str(value).strip()
    value = re.sub(r"\s+", " ", value)
    return value


def safe_float(value):
    try:
        return float(str(value).strip())
    except Exception:
        return None


def parse_export_time(value):
    value = normalize_text(value)
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except Exception:
            pass
    return None


# =========================
# CSV log parsing
# =========================
def read_csv_rows(file_path):
    """Read CSV robustly, preserving multiline fields."""
    with open(file_path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def split_log_sections(rows):
    """
    Split into:
      1) summary key-value rows before the detail header
      2) detail rows from header onward
    """
    header_idx = None
    for i, row in enumerate(rows):
        if len(row) >= 5 and row[:5] == ["Item", "Value", "AutoResult", "Result", "Prompt"]:
            header_idx = i
            break

    if header_idx is None:
        raise ValueError("Detail header row not found: Item,Value,AutoResult,Result,Prompt")

    summary_rows = rows[:header_idx]
    detail_rows = rows[header_idx:]
    return summary_rows, detail_rows


def parse_summary_rows(summary_rows):
    summary = {}
    for row in summary_rows:
        if not row:
            continue
        if len(row) >= 2:
            key = normalize_text(row[0])
            val = row[1]
            if key:
                summary[key] = val
    return summary


def parse_detail_rows(detail_rows):
    records = []
    if not detail_rows:
        return records

    header = detail_rows[0]
    data_rows = detail_rows[1:]

    for row in data_rows:
        if not row:
            continue
        padded = list(row) + [""] * max(0, len(header) - len(row))
        rec = dict(zip(header, padded[:len(header)]))
        records.append(rec)
    return records


def extract_first_value(detail_records, item_name):
    for rec in detail_records:
        if normalize_text(rec.get("Item", "")) == item_name:
            return normalize_text(rec.get("Value", ""))
    return ""


def count_results(detail_records):
    counter = Counter()
    for rec in detail_records:
        result = normalize_text(rec.get("Result", ""))
        if result:
            counter[result] += 1
    return counter


def parse_one_log(file_path):
    rows = read_csv_rows(file_path)
    summary_rows, detail_rows = split_log_sections(rows)
    summary = parse_summary_rows(summary_rows)
    detail_records = parse_detail_rows(detail_rows)

    result_counter = count_results(detail_records)

    patient_name = extract_first_value(detail_records, "Patient Name:")
    patient_id = extract_first_value(detail_records, "Patient ID:")
    plan_name = extract_first_value(detail_records, "Plan Name:")
    beamset_name = extract_first_value(detail_records, "BeamSet Name:")

    export_time_text = normalize_text(summary.get("ExportTime", ""))
    export_time_dt = parse_export_time(export_time_text)
    execution_time = safe_float(summary.get("ExecutionTimeSeconds", ""))

    total_items_from_summary = None
    try:
        total_items_from_summary = int(str(summary.get("TotalItems", "")).strip())
    except Exception:
        total_items_from_summary = None

    total_items_from_detail = len(detail_records)

    record = {
        "file_path": os.path.abspath(file_path),
        "file_name": os.path.basename(file_path),
        "export_time": export_time_text,
        "export_time_sort": export_time_dt.isoformat(sep=" ") if export_time_dt else "",
        "execution_time_seconds": execution_time,
        "patient_name": patient_name,
        "patient_id": patient_id,
        "plan_name": plan_name,
        "beamset_name": beamset_name,
        "beamset_key": " | ".join([
            normalize_text(patient_name),
            normalize_text(patient_id),
            normalize_text(plan_name),
            normalize_text(beamset_name),
        ]),
        "total_items_summary": total_items_from_summary,
        "total_items_detail": total_items_from_detail,
        "pass_count": result_counter.get("PASS", 0),
        "fail_count": result_counter.get("FAIL", 0),
        "warn_count": result_counter.get("WARN", 0),
        "other_result_count": sum(v for k, v in result_counter.items() if k not in {"PASS", "FAIL", "WARN"}),
        "parse_status": "OK",
        "parse_error": "",
    }

    if not patient_name or not patient_id or not plan_name or not beamset_name:
        missing = []
        if not patient_name:
            missing.append("Patient Name")
        if not patient_id:
            missing.append("Patient ID")
        if not plan_name:
            missing.append("Plan Name")
        if not beamset_name:
            missing.append("BeamSet Name")
        record["parse_status"] = "MISSING_KEY_FIELDS"
        record["parse_error"] = ", ".join(missing)

    return record


# =========================
# File discovery
# =========================
def iter_log_files(input_dir, recursive=False):
    if recursive:
        for root, _, files in os.walk(input_dir):
            for name in files:
                ext = os.path.splitext(name)[1].lower()
                if ext in VALID_EXTENSIONS:
                    yield os.path.join(root, name)
    else:
        for name in os.listdir(input_dir):
            path = os.path.join(input_dir, name)
            if not os.path.isfile(path):
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext in VALID_EXTENSIONS:
                yield path


# =========================
# CSV writers
# =========================
def write_csv(file_path, rows, fieldnames):
    with open(file_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


# =========================
# Main statistics
# =========================
def main():
    ensure_dir(OUTPUT_DIR)

    if not os.path.isdir(INPUT_DIR):
        raise FileNotFoundError("INPUT_DIR does not exist: {}".format(INPUT_DIR))

    log_files = sorted(iter_log_files(INPUT_DIR, recursive=RECURSIVE))
    if not log_files:
        raise RuntimeError("No CSV files found in INPUT_DIR: {}".format(INPUT_DIR))

    log_records = []
    for file_path in log_files:
        try:
            rec = parse_one_log(file_path)
        except Exception as e:
            rec = {
                "file_path": os.path.abspath(file_path),
                "file_name": os.path.basename(file_path),
                "export_time": "",
                "export_time_sort": "",
                "execution_time_seconds": None,
                "patient_name": "",
                "patient_id": "",
                "plan_name": "",
                "beamset_name": "",
                "beamset_key": "",
                "total_items_summary": None,
                "total_items_detail": None,
                "pass_count": None,
                "fail_count": None,
                "warn_count": None,
                "other_result_count": None,
                "parse_status": "ERROR",
                "parse_error": str(e),
            }
        log_records.append(rec)

    # Sort logs for stable outputs
    log_records.sort(key=lambda x: (
        x.get("patient_id", ""),
        x.get("patient_name", ""),
        x.get("plan_name", ""),
        x.get("beamset_name", ""),
        x.get("export_time_sort", ""),
        x.get("file_name", ""),
    ))

    # Group by unique beamset definition
    grouped = defaultdict(list)
    for rec in log_records:
        if rec.get("beamset_key"):
            grouped[rec["beamset_key"]].append(rec)

    beamset_rows = []
    repeated_rows = []
    run_count_counter = Counter()

    for beamset_key, records in grouped.items():
        records_sorted = sorted(records, key=lambda x: (x.get("export_time_sort", ""), x.get("file_name", "")))
        run_count = len(records_sorted)
        run_count_counter[run_count] += 1

        valid_exec_times = [r["execution_time_seconds"] for r in records_sorted if isinstance(r.get("execution_time_seconds"), (int, float))]
        first_log = records_sorted[0]
        last_log = records_sorted[-1]

        beamset_row = {
            "patient_id": first_log.get("patient_id", ""),
            "patient_name": first_log.get("patient_name", ""),
            "plan_name": first_log.get("plan_name", ""),
            "beamset_name": first_log.get("beamset_name", ""),
            "beamset_key": beamset_key,
            "run_count": run_count,
            "first_export_time": first_log.get("export_time", ""),
            "last_export_time": last_log.get("export_time", ""),
            "first_file_name": first_log.get("file_name", ""),
            "last_file_name": last_log.get("file_name", ""),
            "min_execution_time_seconds": min(valid_exec_times) if valid_exec_times else None,
            "max_execution_time_seconds": max(valid_exec_times) if valid_exec_times else None,
            "mean_execution_time_seconds": round(sum(valid_exec_times) / len(valid_exec_times), 4) if valid_exec_times else None,
            "total_pass_count_across_runs": sum((r.get("pass_count") or 0) for r in records_sorted),
            "total_fail_count_across_runs": sum((r.get("fail_count") or 0) for r in records_sorted),
            "total_warn_count_across_runs": sum((r.get("warn_count") or 0) for r in records_sorted),
            "run_files": " || ".join(r.get("file_name", "") for r in records_sorted),
        }
        beamset_rows.append(beamset_row)

        if run_count > 1:
            repeated_rows.append(beamset_row)

    beamset_rows.sort(key=lambda x: (-x["run_count"], x["patient_name"], x["patient_id"], x["plan_name"], x["beamset_name"]))
    repeated_rows.sort(key=lambda x: (-x["run_count"], x["patient_name"], x["patient_id"], x["plan_name"], x["beamset_name"]))

    distribution_rows = [
        {"run_count": run_count, "unique_beamset_count": count}
        for run_count, count in sorted(run_count_counter.items())
    ]

    # Overall summary numbers
    total_log_count = len(log_records)
    ok_log_count = sum(1 for r in log_records if r.get("parse_status") == "OK")
    error_log_count = sum(1 for r in log_records if r.get("parse_status") == "ERROR")
    missing_key_log_count = sum(1 for r in log_records if r.get("parse_status") == "MISSING_KEY_FIELDS")

    unique_beamset_count = len(beamset_rows)
    repeated_beamset_count = sum(1 for r in beamset_rows if r["run_count"] > 1)
    single_run_beamset_count = sum(1 for r in beamset_rows if r["run_count"] == 1)
    duplicate_log_count = total_log_count - unique_beamset_count

    # Write outputs
    log_fieldnames = [
        "file_path", "file_name", "export_time", "export_time_sort", "execution_time_seconds",
        "patient_name",
        "patient_id", "plan_name", "beamset_name", "beamset_key",
        "total_items_summary", "total_items_detail",
        "pass_count", "fail_count", "warn_count", "other_result_count",
        "parse_status", "parse_error",
    ]
    write_csv(os.path.join(OUTPUT_DIR, "log_records.csv"), log_records, log_fieldnames)

    beamset_fieldnames = [
        "patient_name", "patient_id", "plan_name", "beamset_name", "beamset_key", "run_count",
        "first_export_time", "last_export_time", "first_file_name", "last_file_name",
        "min_execution_time_seconds", "max_execution_time_seconds", "mean_execution_time_seconds",
        "total_pass_count_across_runs", "total_fail_count_across_runs", "total_warn_count_across_runs",
        "run_files",
    ]
    write_csv(os.path.join(OUTPUT_DIR, "beamset_summary.csv"), beamset_rows, beamset_fieldnames)
    write_csv(os.path.join(OUTPUT_DIR, "repeated_beamsets.csv"), repeated_rows, beamset_fieldnames)
    write_csv(os.path.join(OUTPUT_DIR, "run_count_distribution.csv"), distribution_rows, ["run_count", "unique_beamset_count"])

    summary_lines = []
    summary_lines.append("Plan-check log batch statistics")
    summary_lines.append("=" * 40)
    summary_lines.append("Input folder: {}".format(os.path.abspath(INPUT_DIR)))
    summary_lines.append("Output folder: {}".format(os.path.abspath(OUTPUT_DIR)))
    summary_lines.append("")
    summary_lines.append("Total log files found: {}".format(total_log_count))
    summary_lines.append("Successfully parsed logs: {}".format(ok_log_count))
    summary_lines.append("Logs with missing key fields: {}".format(missing_key_log_count))
    summary_lines.append("Logs with parse errors: {}".format(error_log_count))
    summary_lines.append("")
    summary_lines.append("Unique beamsets (Patient Name + Patient ID + Plan Name + BeamSet Name): {}".format(unique_beamset_count))
    summary_lines.append("Beamsets run exactly once: {}".format(single_run_beamset_count))
    summary_lines.append("Beamsets run more than once: {}".format(repeated_beamset_count))
    summary_lines.append("Duplicate log count beyond unique beamsets: {}".format(duplicate_log_count))
    summary_lines.append("")
    summary_lines.append("Run-count distribution:")
    if distribution_rows:
        for row in distribution_rows:
            summary_lines.append("  {} run(s): {} unique beamset(s)".format(row["run_count"], row["unique_beamset_count"]))
    else:
        summary_lines.append("  (no valid beamset groups)")

    with open(os.path.join(OUTPUT_DIR, "summary.txt"), "w", encoding="utf-8-sig") as f:
        f.write("\n".join(summary_lines))

    print("Done.")
    print("Total log files:", total_log_count)
    print("Unique beamsets:", unique_beamset_count)
    print("Repeated beamsets:", repeated_beamset_count)
    print("Outputs written to:", os.path.abspath(OUTPUT_DIR))


if __name__ == "__main__":
    main()
