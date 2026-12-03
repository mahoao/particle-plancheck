# -*- coding: utf-8 -*-
"""
Python 3.8

Read many plan-check log CSV files from a folder.
1) In EACH log, Modality is determined from the TABLE section by finding an Item row like "Modality"
   and reading its Value (e.g., proton / carbon / carbon-ion / c-ion).
2) Group logs into PROTON vs CARBON (others go to OTHER / UNKNOWN).
3) For each group, count per-Item:
   - TOTAL occurrences
   - counts of each Result status (PASS/WARN/FAIL/...)
   - WARN+FAIL
4) Additionally, for Items that appear in BOTH PROTON and CARBON:
   - compute rates (WARN+FAIL)/TOTAL for each modality
   - delta rate (CARBON - PROTON)
   - Fisher's exact test (two-sided) on 2x2 table
   - BH-FDR q-values (implemented in pure python; no statsmodels needed)
5) Output:
   - modality_group_item_status_summary.csv
   - proton_vs_carbon_item_diff_with_stats.csv

Dependency:
- scipy (for fisher_exact)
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

OUT_SUMMARY_CSV = "modality_group_item_status_summary.csv"
OUT_DIFF_CSV = "proton_vs_carbon_item_diff_with_stats.csv"

# In table section, Modality is stored as an Item row with one of these names.
MODALITY_ITEM_CANDIDATES = [
    "Modality:"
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
    """Keep display stable but remove trailing colon and normalize whitespace."""
    if not s:
        return ""
    t = s.strip()
    if t.endswith(":"):
        t = t[:-1].strip()
    return " ".join(t.split())


def normalize_modality_value(v: str) -> str:
    """
    Map raw modality text to: PROTON / CARBON / OTHER / UNKNOWN
    """
    if not v:
        return "UNKNOWN"
    t = v.strip().lower()
    t = " ".join(t.split())

    # proton
    if "proton" in t or t in {"p", "pt"}:
        return "PROTON"

    # carbon-ion patterns
    if "carbon" in t or "carbon-ion" in t or "carbon ion" in t or "c-ion" in t or "cion" in t or "12c" in t:
        return "CARBON"

    return "OTHER"


def find_table_header_line(lines: List[str]) -> Optional[int]:
    """
    Find the exact header line:
    Item,Value,AutoResult,Result,Prompt
    """
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows_from_log(csv_path: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Read the TABLE part of a log file as list of dict rows.
    Handles quoted multi-line fields (e.g., Prompt contains newlines).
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


def extract_modality_group_from_rows(rows: List[Dict[str, str]]) -> str:
    """
    Find modality from table rows:
    - first try exact match with MODALITY_ITEM_CANDIDATES (normalized)
    - then fallback to contains "modality"
    modality value is taken from the Value column.
    """
    cand = {_norm(x) for x in MODALITY_ITEM_CANDIDATES}

    for r in rows:
        item = _norm(r.get("Item", ""))
        if item in cand:
            val = (r.get("Value", "") or "").strip()
            return normalize_modality_value(val)

    for r in rows:
        item = _norm(r.get("Item", ""))
        if "modality" in item:
            val = (r.get("Value", "") or "").strip()
            return normalize_modality_value(val)

    return "UNKNOWN"


def bh_fdr(pvals: List[float]) -> List[float]:
    """
    Benjamini–Hochberg FDR adjustment (q-values), pure python.
    Returns q-values in the original order.
    """
    m = len(pvals)
    if m == 0:
        return []

    # pair p with original index
    pairs = sorted([(p, i) for i, p in enumerate(pvals)], key=lambda x: x[0])
    q = [0.0] * m

    # compute raw q
    prev = 1.0
    for rank in range(m, 0, -1):
        p, idx = pairs[rank - 1]
        val = (p * m) / rank
        if val > prev:
            val = prev
        prev = val
        q[idx] = min(1.0, max(0.0, val))
    return q


def safe_float(x: float, ndigits: int = 6) -> float:
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return float("nan")
    return round(float(x), ndigits)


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

        group = extract_modality_group_from_rows(rows)

        for r in rows:
            item_raw = r.get("Item", "")
            item = normalize_item_display(item_raw)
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

    # -------- output 2: proton vs carbon diff + Fisher + BH-FDR --------
    diff_rows: List[Dict[str, object]] = []
    pvals: List[float] = []

    proton_items = set(stats.get("PROTON", {}).keys())
    carbon_items = set(stats.get("CARBON", {}).keys())
    common_items = sorted(proton_items & carbon_items)

    for item in common_items:
        p = stats["PROTON"][item]
        c = stats["CARBON"][item]

        p_total = int(p.get("TOTAL", 0))
        c_total = int(c.get("TOTAL", 0))
        if p_total <= 0 or c_total <= 0:
            continue

        p_bad = int(p.get("WARN", 0) + p.get("FAIL", 0))
        c_bad = int(c.get("WARN", 0) + c.get("FAIL", 0))

        p_good = p_total - p_bad
        c_good = c_total - c_bad

        # Fisher exact test (two-sided)
        # Table:
        #           bad   good
        # PROTON     a     b
        # CARBON     c     d
        table = [[p_bad, p_good], [c_bad, c_good]]
        try:
            _, p_value = fisher_exact(table, alternative="two-sided")
        except Exception:
            p_value = float("nan")

        p_rate = p_bad / p_total if p_total else float("nan")
        c_rate = c_bad / c_total if c_total else float("nan")
        delta = c_rate - p_rate if (p_total and c_total) else float("nan")

        diff_rows.append({
            "Item": item,
            "Proton_TOTAL": p_total,
            "Proton_WARN_FAIL": p_bad,
            "Proton_rate": safe_float(p_rate, 6),
            "Carbon_TOTAL": c_total,
            "Carbon_WARN_FAIL": c_bad,
            "Carbon_rate": safe_float(c_rate, 6),
            "Delta_rate(Carbon-Proton)": safe_float(delta, 6),
            "p_value": p_value,
        })
        pvals.append(p_value)

    # BH-FDR (ignore nan in adjustment by treating them as 1.0, then restore nan q)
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
        qv = float("nan") if nan_mask[i] else qvals[i]
        r["q_value(FDR_BH)"] = qv

    out_diff_path = os.path.join(OUTPUT_FOLDER, OUT_DIFF_CSV)
    diff_fieldnames = [
        "Item",
        "Proton_TOTAL", "Proton_WARN_FAIL", "Proton_rate",
        "Carbon_TOTAL", "Carbon_WARN_FAIL", "Carbon_rate",
        "Delta_rate(Carbon-Proton)",
        "p_value", "q_value(FDR_BH)",
    ]
    with open(out_diff_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=diff_fieldnames)
        w.writeheader()
        for r in diff_rows:
            # round p/q for readability if they are numbers
            pv = r["p_value"]
            qv = r["q_value(FDR_BH)"]
            if isinstance(pv, float) and not (math.isnan(pv) or math.isinf(pv)):
                r["p_value"] = safe_float(pv, 10)
            if isinstance(qv, float) and not (math.isnan(qv) or math.isinf(qv)):
                r["q_value(FDR_BH)"] = safe_float(qv, 10)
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
