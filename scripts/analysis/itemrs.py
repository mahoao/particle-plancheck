# -*- coding: utf-8 -*-
"""
Python 3.8

Beam-level statistics across many plan-check log CSV files.

Each log has a TABLE section with header:
Item,Value,AutoResult,Result,Prompt

Within the TABLE, each BEAM block satisfies:
- First item of a beam block is exactly: "Beam Name:"
- Last item of a beam block is exactly:  "Min spot (10^6 NP/fx):"

Goal:
- For ALL beams across ALL logs, do per-item statistics (TOTAL + each Result count + WARN+FAIL),
  but grouped by whether the beam has Range Shifter:
    Range Shifter (by gantry match):  -> Value is "None"/empty => RS_NONE, otherwise RS_PRESENT

Outputs:
1) range_shifter_group_beam_item_status_summary.csv
   (each row = group + item)
2) rs_present_vs_none_beam_item_diff_with_stats.csv
   (for items common to both groups: rates, delta, Fisher exact p, BH-FDR q)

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

OUT_SUMMARY_CSV = "range_shifter_group_beam_item_status_summary.csv"
OUT_DIFF_CSV = "rs_present_vs_none_beam_item_diff_with_stats.csv"

# Beam block markers (Item column)
BEAM_START_ITEM = "Beam Name:"
BEAM_END_ITEM = "Min spot (10^6 NP/fx):"

# Range shifter item name inside beam
RANGE_SHIFTER_ITEM = "Range Shifter (by gantry match):"

# Groups
GROUP_NONE = "RS_NONE"
GROUP_PRESENT = "RS_PRESENT"


# =========================
# Helpers
# =========================
def _norm(s: str) -> str:
    """Lowercase, strip, collapse whitespace, drop trailing colon."""
    if s is None:
        return ""
    t = " ".join(s.strip().lower().split())
    if t.endswith(":"):
        t = t[:-1].strip()
    return t


def normalize_item_display(s: str) -> str:
    """Stable display key: trim, collapse whitespace, drop trailing colon."""
    if not s:
        return ""
    t = " ".join(s.strip().split())
    if t.endswith(":"):
        t = t[:-1].strip()
    return t


def normalize_result(s: str) -> str:
    t = (s or "").strip().upper()
    return t if t else "EMPTY"


def is_rs_none(value: str) -> bool:
    """Decide if Range Shifter Value counts as NONE."""
    if value is None:
        return True
    t = " ".join(value.strip().lower().split())
    if t == "":
        return True
    none_tokens = {"none", "no", "off", "false", "n/a", "na", "null", "0"}
    if t in none_tokens:
        return True
    if t.startswith("none"):
        return True
    return False


def find_table_header_line(lines: List[str]) -> Optional[int]:
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows_from_log(csv_path: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    Read TABLE part as list of dict rows.
    Supports quoted multi-line fields.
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
            # keep only non-None keys
            rows.append({k: (v if v is not None else "") for k, v in r.items() if k is not None})
        return rows, None

    except Exception as e:
        return [], f"EXCEPTION: {type(e).__name__}: {e}"


def bh_fdr(pvals: List[float]) -> List[float]:
    """
    Benjamini–Hochberg FDR (q-values), pure python.
    Returns q-values in original order.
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
# Beam segmentation
# =========================
def split_into_beam_blocks(rows: List[Dict[str, str]]) -> List[List[Dict[str, str]]]:
    """
    Split table rows into beam blocks by BEAM_START_ITEM and BEAM_END_ITEM.
    Assumption:
      - Beam block starts with Item == "Beam Name:"
      - Beam block ends with Item == "Min spot (10^6 NP/fx):"
    """
    start_norm = _norm(BEAM_START_ITEM)
    end_norm = _norm(BEAM_END_ITEM)

    blocks: List[List[Dict[str, str]]] = []
    cur: List[Dict[str, str]] = []
    in_beam = False

    for r in rows:
        item_raw = r.get("Item", "")
        item_norm = _norm(item_raw)

        if item_norm == start_norm:
            # if there is an unfinished beam, close it
            if cur:
                blocks.append(cur)
                cur = []
            in_beam = True
            cur.append(r)
            continue

        if in_beam:
            cur.append(r)
            if item_norm == end_norm:
                blocks.append(cur)
                cur = []
                in_beam = False

    # If ended without end marker, still keep last partial block (optional but usually helpful)
    if cur:
        blocks.append(cur)

    return blocks


def get_rs_group_from_beam_block(block: List[Dict[str, str]]) -> str:
    rs_item_norm = _norm(RANGE_SHIFTER_ITEM)

    for r in block:
        if _norm(r.get("Item", "")) == rs_item_norm:
            val = r.get("Value", "")
            return GROUP_NONE if is_rs_none(val) else GROUP_PRESENT

    # If RS item missing, treat as NONE (conservative for your definition: None/has value)
    return GROUP_NONE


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
    beams_counted = Counter()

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

        beam_blocks = split_into_beam_blocks(rows)
        for block in beam_blocks:
            group = get_rs_group_from_beam_block(block)
            beams_counted[group] += 1

            for r in block:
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

    # -------- output 1: group × item status summary --------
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

    # -------- output 2: RS_PRESENT vs RS_NONE diff + Fisher + BH-FDR --------
    diff_rows: List[Dict[str, object]] = []
    pvals: List[float] = []

    present_items = set(stats.get(GROUP_PRESENT, {}).keys())
    none_items = set(stats.get(GROUP_NONE, {}).keys())
    common_items = sorted(present_items & none_items)

    for item in common_items:
        p = stats[GROUP_PRESENT][item]
        n = stats[GROUP_NONE][item]

        p_total = int(p.get("TOTAL", 0))
        n_total = int(n.get("TOTAL", 0))
        if p_total <= 0 or n_total <= 0:
            continue

        p_bad = int(p.get("WARN", 0) + p.get("FAIL", 0))
        n_bad = int(n.get("WARN", 0) + n.get("FAIL", 0))

        p_good = p_total - p_bad
        n_good = n_total - n_bad

        # Fisher exact test (two-sided)
        table = [[p_bad, p_good], [n_bad, n_good]]
        try:
            _, p_value = fisher_exact(table, alternative="two-sided")
        except Exception:
            p_value = float("nan")

        p_rate = p_bad / p_total if p_total else float("nan")
        n_rate = n_bad / n_total if n_total else float("nan")
        delta = p_rate - n_rate  # PRESENT - NONE

        diff_rows.append({
            "Item": item,
            "RS_PRESENT_TOTAL": p_total,
            "RS_PRESENT_WARN_FAIL": p_bad,
            "RS_PRESENT_rate": p_rate,
            "RS_NONE_TOTAL": n_total,
            "RS_NONE_WARN_FAIL": n_bad,
            "RS_NONE_rate": n_rate,
            "Delta_rate(PRESENT-NONE)": delta,
            "p_value": p_value,
        })
        pvals.append(p_value)

    # BH-FDR (treat nan p as 1.0 for adjustment)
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
        "RS_PRESENT_TOTAL", "RS_PRESENT_WARN_FAIL", "RS_PRESENT_rate",
        "RS_NONE_TOTAL", "RS_NONE_WARN_FAIL", "RS_NONE_rate",
        "Delta_rate(PRESENT-NONE)",
        "p_value", "q_value(FDR_BH)",
    ]

    with open(out_diff_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=diff_fieldnames)
        w.writeheader()
        for r in diff_rows:
            r["RS_PRESENT_rate"] = safe_round(r["RS_PRESENT_rate"], 6)
            r["RS_NONE_rate"] = safe_round(r["RS_NONE_rate"], 6)
            r["Delta_rate(PRESENT-NONE)"] = safe_round(r["Delta_rate(PRESENT-NONE)"], 6)
            r["p_value"] = safe_round(r["p_value"], 10)
            r["q_value(FDR_BH)"] = safe_round(r["q_value(FDR_BH)"], 10)
            w.writerow(r)

    # -------- console summary --------
    print("Done.")
    print(f"Files scanned: {files_scanned}")
    print(f"Beams counted: {dict(beams_counted)}")
    print(f"Summary CSV: {out_summary_path}")
    print(f"Diff+Stats CSV: {out_diff_path}")
    if file_issues:
        print("File issues:", dict(file_issues))


if __name__ == "__main__":
    main()
