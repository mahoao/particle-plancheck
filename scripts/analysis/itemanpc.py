# -*- coding: utf-8 -*-
"""
Read Modality from the TABLE section (where Modality is an Item row),
then group logs into PROTON vs CARBON and count per-Item Result stats.

Python 3.8 compatible.
"""

import os
import io
import csv
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple

from plancheck_item_filters import (
    is_primary_valid_result,
    normalize_result_status,
    should_exclude_record_from_paad,
)


# =========================
# 配置区：按需修改这里
# =========================
LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")
OUTPUT_FILENAME = "modality_item_group_status_summary.csv"

# 表格中表示“Modality”的 Item 名称可能不止一种写法
MODALITY_ITEM_CANDIDATES = [
    "Modality:"
]


# =========================
# 工具函数
# =========================
def norm(s: str) -> str:
    if s is None:
        return ""
    s = s.strip().lower()
    s = " ".join(s.split())
    if s.endswith(":"):
        s = s[:-1].strip()
    return s


def normalize_item_name(item: str) -> str:
    return norm(item)


def normalize_modality_value(v: str) -> str:
    """
    Map raw modality value to group: PROTON / CARBON / OTHER / UNKNOWN
    """
    if not v:
        return "UNKNOWN"
    t = v.strip().lower()

    # proton
    if "proton" in t or t in {"p", "pt"}:
        return "PROTON"

    # carbon (carbon-ion / c-ion / 12c etc.)
    if "carbon" in t or "c-ion" in t or "cion" in t or "12c" in t:
        return "CARBON"

    return "OTHER"


def find_table_header_line(lines: List[str]) -> Optional[int]:
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows_from_log(csv_path: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Read the table part of the log file and return list of row dicts.
    """
    try:
        with open(csv_path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            text = f.read()

        lines = text.splitlines(True)
        header_idx = find_table_header_line([ln.rstrip("\r\n") for ln in lines])
        if header_idx is None:
            return [], "TABLE_HEADER_NOT_FOUND"

        table_text = "".join(lines[header_idx:])
        reader = csv.DictReader(io.StringIO(table_text))

        rows = []
        for row in reader:
            if not row or "Item" not in row or "Result" not in row:
                continue
            rows.append({k: (v if v is not None else "") for k, v in row.items() if k is not None})
        return rows, None

    except Exception as e:
        return [], f"EXCEPTION: {type(e).__name__}: {e}"


def extract_modality_group_from_rows(rows: List[Dict[str, str]]) -> str:
    """
    Find the row whose Item indicates modality and read its Value as modality.
    If not found, return UNKNOWN.
    """
    candidate_set = {norm(x) for x in MODALITY_ITEM_CANDIDATES}

    for r in rows:
        item = normalize_item_name(r.get("Item", ""))
        if item in candidate_set:
            val = (r.get("Value", "") or "").strip()
            return normalize_modality_value(val)

    # 兼容：有些日志可能写成 "Modality:" 之类，这里做一次 contains 兜底
    for r in rows:
        item = normalize_item_name(r.get("Item", ""))
        if "modality" in item:
            val = (r.get("Value", "") or "").strip()
            return normalize_modality_value(val)

    return "UNKNOWN"


# =========================
# 主逻辑
# =========================
def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    # stats[group][item] -> Counter
    stats = defaultdict(lambda: defaultdict(Counter))
    all_results_seen = set()

    files_scanned = 0
    file_issues = Counter()
    unknown_modality_files = []

    for fname in os.listdir(LOG_FOLDER):
        if not fname.lower().endswith(".csv"):
            continue

        path = os.path.join(LOG_FOLDER, fname)
        if not os.path.isfile(path):
            continue

        files_scanned += 1

        rows, err = read_table_rows_from_log(path)
        if err is not None:
            file_issues[err] += 1
            continue

        group = extract_modality_group_from_rows(rows)
        if group == "UNKNOWN":
            unknown_modality_files.append({
                "file": fname,
                "path": path,
                "n_rows": len(rows),
            })

        # 对该文件内所有 Item 做统计
        for r in rows:
            item_raw = r.get("Item", "")
            item = item_raw.strip()
            if not item:
                continue
            if should_exclude_record_from_paad(item, r.get("Value", "")):
                continue

            result = normalize_result_status(r.get("Result", ""))
            if not is_primary_valid_result(result):
                continue

            stats[group][item]["TOTAL"] += 1
            stats[group][item][result] += 1
            all_results_seen.add(result)

    # 列顺序
    common = ["PASS", "WARN", "FAIL", "INFO", "NA", "N/A", "SKIP", "EMPTY"]
    ordered_results = common + sorted(all_results_seen - set(common))

    out_path = os.path.join(OUTPUT_FOLDER, OUTPUT_FILENAME)
    fieldnames = ["Group", "Item", "TOTAL", "WARN_plus_FAIL", "paad", "paad_percent"] + [f"Count_{r}" for r in ordered_results]

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()

        for group in sorted(stats.keys()):
            for item in sorted(stats[group].keys()):
                c = stats[group][item]
                row = {
                    "Group": group,
                    "Item": item,
                    "TOTAL": c.get("TOTAL", 0),
                    "WARN_plus_FAIL": c.get("WARN", 0) + c.get("FAIL", 0),
                }
                row["paad"] = (
                    float(row["WARN_plus_FAIL"]) / float(row["TOTAL"])
                    if row["TOTAL"] else ""
                )
                row["paad_percent"] = (
                    round(row["paad"] * 100.0, 4)
                    if row["paad"] != "" else ""
                )
                for rname in ordered_results:
                    row[f"Count_{rname}"] = c.get(rname, 0)
                w.writerow(row)

    unknown_path = os.path.join(OUTPUT_FOLDER, "unknown_modality_files.csv")
    with open(unknown_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "path", "n_rows"])
        w.writeheader()
        for row in unknown_modality_files:
            w.writerow(row)

    print("Done.")
    print(f"Files scanned: {files_scanned}")
    print(f"Groups found: {sorted(stats.keys())}")
    print(f"Saved to: {out_path}")
    if file_issues:
        print("File issues:", dict(file_issues))

    print(f"Unknown modality files: {len(unknown_modality_files)}")
    print(f"Unknown modality file list saved to: {unknown_path}")


if __name__ == "__main__":
    main()
