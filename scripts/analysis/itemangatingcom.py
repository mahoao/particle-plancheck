# -*- coding: utf-8 -*-
"""
Python 3.8

按“Gating”进行分组，但分组结果只有两类：NONE vs ANZAI（从表格区 Item 行里读 Value）。

对每个分组统计：
- 各 Item 的 TOTAL
- 各 Result 状态计数（PASS/WARN/FAIL/...）
- WARN+FAIL

并对同时出现在 NONE 与 ANZAI 两组中的相同 Item 做差异比较：
- (WARN+FAIL)/TOTAL 的 rate
- Δrate = ANZAI - NONE
- Fisher exact test（双侧）
- BH-FDR q 值（纯 python 实现，无需 statsmodels）

输出两张 CSV：
1) gating_none_anzai_group_item_status_summary.csv
2) anzai_vs_none_item_diff_with_stats.csv

依赖：
- scipy（用于 fisher_exact）
  pip install scipy
"""

import os
import io
import csv
import math
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple

from scipy.stats import fisher_exact

from plancheck_item_filters import (
    is_primary_valid_result,
    normalize_result_status,
    should_exclude_record_from_paad,
)


# =========================
# CONFIG (edit these)
# =========================
LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")

OUT_SUMMARY_CSV = "gating_none_anzai_group_item_status_summary.csv"
OUT_DIFF_CSV = "anzai_vs_none_item_diff_with_stats.csv"

# 表格区里表示“Gating”的 Item 名称（大小写无所谓）
GATING_ITEM_CANDIDATES = [
    "Gating:"
]


# =========================
# Helpers
# =========================
def _norm(s: str) -> str:
    if s is None:
        return ""
    s = s.strip().lower()
    s = " ".join(s.split())
    if s.endswith(":"):
        s = s[:-1].strip()
    return s


def normalize_item_display(s: str) -> str:
    """用于输出时的 Item 名称归一：去末尾冒号、压缩空格。"""
    if not s:
        return ""
    t = s.strip()
    if t.endswith(":"):
        t = t[:-1].strip()
    return " ".join(t.split())


def normalize_gating_value_to_group(v: str) -> str:
    """
    将 Gating 的 Value 映射到：ANZAI / NONE / OTHER / UNKNOWN

    你说结果只有 None 和 ANZAI，因此核心判定：
    - 含 'anzai' -> ANZAI
    - 其余若明显表示“无/空/关” -> NONE
    - 其他 -> OTHER（保留，避免误分）
    """
    if v is None:
        return "UNKNOWN"
    t = v.strip()
    if t == "":
        return "NONE"

    tl = " ".join(t.lower().split())

    # ANZAI 只要出现关键字就归类
    if "anzai" in tl:
        return "ANZAI"

    # NONE 的常见写法兜底（你也可按你日志真实写法增补）
    none_tokens = {
        "none", "no", "off", "false", "0",
        "n/a", "na", "not applicable",
        "disabled", "disable",
        "ungated", "non-gated", "nongated", "non gated",
    }
    if tl in none_tokens:
        return "NONE"

    # 某些系统会写成 “None (… )”
    if tl.startswith("none"):
        return "NONE"

    return "OTHER"


def find_table_header_line(lines: List[str]) -> Optional[int]:
    """定位表格区表头：Item,Value,AutoResult,Result,Prompt"""
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows_from_log(csv_path: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    读取日志 CSV 的表格区为 dict rows。
    兼容 Prompt 等字段带引号多行。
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

        rows: List[Dict[str, str]] = []
        for r in reader:
            if not r or "Item" not in r or "Result" not in r:
                continue
            rows.append({k: (v if v is not None else "") for k, v in r.items() if k is not None})
        return rows, None

    except Exception as e:
        return [], f"EXCEPTION: {type(e).__name__}: {e}"


def extract_gating_group_from_rows(rows: List[Dict[str, str]]) -> str:
    """
    在表格区找到 gating 那一行，读取其 Value 并映射到 ANZAI / NONE。
    """
    cand = {_norm(x) for x in GATING_ITEM_CANDIDATES}

    for r in rows:
        item = _norm(r.get("Item", ""))
        if item in cand:
            val = r.get("Value", "")
            return normalize_gating_value_to_group(val)

    # fallback：Item 里只要包含 gating 也认为是 gating 行
    for r in rows:
        item = _norm(r.get("Item", ""))
        if "gating" in item:
            val = r.get("Value", "")
            return normalize_gating_value_to_group(val)

    return "UNKNOWN"


def bh_fdr(pvals: List[float]) -> List[float]:
    """
    Benjamini–Hochberg FDR（q 值），纯 python。
    返回与 pvals 同顺序的 q 值。
    """
    m = len(pvals)
    if m == 0:
        return []

    pairs = sorted([(p, i) for i, p in enumerate(pvals)], key=lambda x: x[0])
    q = [0.0] * m

    prev = 1.0
    for rank in range(m, 0, -1):
        p, idx = pairs[rank - 1]
        val = (p * m) / rank
        if val > prev:
            val = prev
        prev = val
        q[idx] = min(1.0, max(0.0, val))
    return q


def safe_round(x, ndigits: int):
    try:
        if x is None:
            return ""
        x = float(x)
        if math.isnan(x) or math.isinf(x):
            return ""
        return round(x, ndigits)
    except Exception:
        return ""


# =========================
# Main
# =========================
def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    # stats[group][item][status] -> Counter
    stats = defaultdict(lambda: defaultdict(Counter))
    all_results_seen = set()

    files_scanned = 0
    file_issues = Counter()

    # -------- read & aggregate --------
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

        group = extract_gating_group_from_rows(rows)  # ANZAI / NONE / OTHER / UNKNOWN

        for r in rows:
            item = normalize_item_display(r.get("Item", ""))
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

    # -------- output 1: per-group item status summary --------
    common = ["PASS", "WARN", "FAIL", "INFO", "NA", "N/A", "SKIP", "EMPTY"]
    ordered_results = common + sorted(all_results_seen - set(common))

    out_summary_path = os.path.join(OUTPUT_FOLDER, OUT_SUMMARY_CSV)
    summary_fieldnames = ["Group", "Item", "TOTAL", "WARN_plus_FAIL", "paad", "paad_percent"] + [f"Count_{r}" for r in ordered_results]

    with open(out_summary_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=summary_fieldnames)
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
                for rn in ordered_results:
                    row[f"Count_{rn}"] = c.get(rn, 0)
                w.writerow(row)

    # -------- output 2: ANZAI vs NONE diff + Fisher + BH-FDR --------
    diff_rows: List[Dict[str, object]] = []
    pvals: List[float] = []

    anzai_items = set(stats.get("ANZAI", {}).keys())
    none_items = set(stats.get("NONE", {}).keys())
    common_items = sorted(anzai_items & none_items)

    for item in common_items:
        a = stats["ANZAI"][item]
        n = stats["NONE"][item]

        a_total = int(a.get("TOTAL", 0))
        n_total = int(n.get("TOTAL", 0))
        if a_total <= 0 or n_total <= 0:
            continue

        a_bad = int(a.get("WARN", 0) + a.get("FAIL", 0))
        n_bad = int(n.get("WARN", 0) + n.get("FAIL", 0))

        a_good = a_total - a_bad
        n_good = n_total - n_bad

        table = [[a_bad, a_good], [n_bad, n_good]]
        try:
            _, p_value = fisher_exact(table, alternative="two-sided")
        except Exception:
            p_value = float("nan")

        a_rate = a_bad / a_total if a_total else float("nan")
        n_rate = n_bad / n_total if n_total else float("nan")
        delta = a_rate - n_rate  # ANZAI - NONE

        diff_rows.append({
            "Item": item,
            "ANZAI_TOTAL": a_total,
            "ANZAI_WARN_FAIL": a_bad,
            "ANZAI_rate": a_rate,
            "NONE_TOTAL": n_total,
            "NONE_WARN_FAIL": n_bad,
            "NONE_rate": n_rate,
            "Delta_rate(ANZAI-NONE)": delta,
            "p_value": p_value,
        })
        pvals.append(p_value)

    # BH-FDR（nan p 视为 1.0 做校正）
    p_for_adj = []
    nan_mask = []
    for pv in pvals:
        if pv is None or (isinstance(pv, float) and (math.isnan(pv) or math.isinf(pv))):
            p_for_adj.append(1.0)
            nan_mask.append(True)
        else:
            p_for_adj.append(float(pv))
            nan_mask.append(False)

    qvals = bh_fdr(p_for_adj)
    for i, r in enumerate(diff_rows):
        r["q_value(FDR_BH)"] = float("nan") if nan_mask[i] else qvals[i]

    out_diff_path = os.path.join(OUTPUT_FOLDER, OUT_DIFF_CSV)
    diff_fieldnames = [
        "Item",
        "ANZAI_TOTAL", "ANZAI_WARN_FAIL", "ANZAI_rate",
        "NONE_TOTAL", "NONE_WARN_FAIL", "NONE_rate",
        "Delta_rate(ANZAI-NONE)",
        "p_value", "q_value(FDR_BH)",
    ]

    with open(out_diff_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=diff_fieldnames)
        w.writeheader()
        for r in diff_rows:
            r["ANZAI_rate"] = safe_round(r["ANZAI_rate"], 6)
            r["NONE_rate"] = safe_round(r["NONE_rate"], 6)
            r["Delta_rate(ANZAI-NONE)"] = safe_round(r["Delta_rate(ANZAI-NONE)"], 6)
            r["p_value"] = safe_round(r["p_value"], 10)
            r["q_value(FDR_BH)"] = safe_round(r["q_value(FDR_BH)"], 10)
            w.writerow(r)

    # -------- console summary --------
    print("Done.")
    print(f"Files scanned: {files_scanned}")
    print(f"Groups found: {sorted(stats.keys())}")
    print(f"Summary CSV: {out_summary_path}")
    print(f"Diff+Stats CSV: {out_diff_path}")
    if file_issues:
        print("File issues:", dict(file_issues))


if __name__ == "__main__":
    main()
