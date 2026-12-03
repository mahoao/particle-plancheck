# -*- coding: utf-8 -*-

import os
import io
import csv
from collections import defaultdict, Counter

from plancheck_item_filters import (
    is_primary_valid_result,
    normalize_result_status,
    should_exclude_record_from_paad,
)


# =========================
# 配置区（只需要改这里）
# =========================

LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")
OUTPUT_FILENAME = "all_items_status_summary.csv"


# =========================
# 工具函数
# =========================

def normalize_item(s: str) -> str:
    if not s:
        return ""
    s = s.strip()
    if s.endswith(":"):
        s = s[:-1]
    return " ".join(s.split())


def find_table_header_line(lines):
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows(csv_path):
    try:
        with open(csv_path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            text = f.read()

        lines = text.splitlines(True)
        header_idx = find_table_header_line([l.rstrip("\r\n") for l in lines])
        if header_idx is None:
            return [], "NO_TABLE_HEADER"

        table_text = "".join(lines[header_idx:])
        reader = csv.DictReader(io.StringIO(table_text))

        rows = []
        for r in reader:
            if r and "Item" in r and "Result" in r:
                rows.append(r)
        return rows, None

    except Exception as e:
        return [], f"EXCEPTION_{type(e).__name__}"


# =========================
# 主逻辑
# =========================

def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    # stats[item] -> Counter
    stats = defaultdict(Counter)

    all_results_seen = set()
    file_issues = Counter()
    files_scanned = 0

    for fname in os.listdir(LOG_FOLDER):
        if not fname.lower().endswith(".csv"):
            continue

        files_scanned += 1
        path = os.path.join(LOG_FOLDER, fname)
        rows, err = read_table_rows(path)

        if err:
            file_issues[err] += 1
            continue

        for r in rows:
            item = normalize_item(r.get("Item", ""))
            if not item:
                continue
            if should_exclude_record_from_paad(item, r.get("Value", "")):
                continue

            result = normalize_result_status(r.get("Result", ""))
            if not is_primary_valid_result(result):
                continue

            stats[item]["TOTAL"] += 1
            stats[item][result] += 1
            all_results_seen.add(result)

    # 统一列顺序
    common_results = ["PASS", "WARN", "FAIL", "INFO", "NA", "N/A", "SKIP", "EMPTY"]
    ordered_results = common_results + sorted(all_results_seen - set(common_results))

    fieldnames = (
        ["Item", "TOTAL", "WARN_plus_FAIL", "paad", "paad_percent"]
        + [f"Count_{r}" for r in ordered_results]
    )

    out_path = os.path.join(OUTPUT_FOLDER, OUTPUT_FILENAME)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for item in sorted(stats.keys()):
            row = {
                "Item": item,
                "TOTAL": stats[item]["TOTAL"],
                "WARN_plus_FAIL": stats[item].get("WARN", 0) + stats[item].get("FAIL", 0),
            }
            row["paad"] = (
                float(row["WARN_plus_FAIL"]) / float(row["TOTAL"])
                if row["TOTAL"] else ""
            )
            row["paad_percent"] = (
                round(row["paad"] * 100.0, 4)
                if row["paad"] != "" else ""
            )
            for r in ordered_results:
                row[f"Count_{r}"] = stats[item].get(r, 0)
            writer.writerow(row)

    print("Done.")
    print(f"Files scanned: {files_scanned}")
    print(f"Unique items: {len(stats)}")
    print(f"Saved to: {out_path}")
    if file_issues:
        print("File issues:", dict(file_issues))


if __name__ == "__main__":
    main()
