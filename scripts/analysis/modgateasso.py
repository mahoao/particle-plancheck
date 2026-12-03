# -*- coding: utf-8 -*-
"""
Check association between GATING (NONE / ANZAI)
and MODALITY (PROTON / CARBON) at the LOG (file) level.

- Reads many plan-check log CSV files from a folder
- Extracts Modality and Gating from TABLE-section Item rows
- Builds a 2x2 contingency table
- Performs Fisher's exact test (two-sided)
- Computes Odds Ratio and Cramér's V
- Outputs results to console and a CSV file

Dependency:
- scipy
    pip install scipy
"""

import os
import io
import csv
import math
from collections import Counter
from typing import List, Dict, Optional, Tuple

from scipy.stats import fisher_exact


# =========================
# CONFIG (edit these)
# =========================
LOG_FOLDER = os.environ.get("PLANCHECK_LOG_FOLDER", "input_logs")
OUTPUT_FOLDER = os.environ.get("PLANCHECK_OUTPUT_FOLDER", "output")
OUTPUT_CSV = "gating_vs_modality_association.csv"

# Item names used in TABLE section
MODALITY_ITEM_CANDIDATES = [
    "Modality:"
]

GATING_ITEM_CANDIDATES = [
    "Gating:"
]


# =========================
# Normalization helpers
# =========================
def _norm(s: str) -> str:
    if s is None:
        return ""
    s = s.strip().lower()
    s = " ".join(s.split())
    if s.endswith(":"):
        s = s[:-1]
    return s


def normalize_modality_value(v: str) -> str:
    if not v:
        return "UNKNOWN"
    t = v.lower()
    if "proton" in t:
        return "PROTON"
    if "carbon" in t or "c-ion" in t or "cion" in t or "12c" in t:
        return "CARBON"
    return "OTHER"


def normalize_gating_value(v: str) -> str:
    if not v:
        return "NONE"
    t = v.lower()

    if "anzai" in t:
        return "ANZAI"

    none_tokens = {
        "none", "no", "off", "false", "disabled",
        "non-gated", "nongated", "ungated",
        "n/a", "na"
    }
    if t.strip() in none_tokens or t.startswith("none"):
        return "NONE"

    return "OTHER"


# =========================
# CSV parsing helpers
# =========================
def find_table_header_line(lines: List[str]) -> Optional[int]:
    target = "item,value,autoresult,result,prompt"
    for i, line in enumerate(lines):
        if line.strip().lower() == target:
            return i
    return None


def read_table_rows(csv_path: str) -> Tuple[List[Dict[str, str]], Optional[str]]:
    try:
        with open(csv_path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            text = f.read()

        lines = text.splitlines(True)
        header_idx = find_table_header_line([l.rstrip("\r\n") for l in lines])
        if header_idx is None:
            return [], "TABLE_HEADER_NOT_FOUND"

        table_text = "".join(lines[header_idx:])
        reader = csv.DictReader(io.StringIO(table_text))

        rows = []
        for r in reader:
            if r and "Item" in r and "Value" in r:
                rows.append(r)
        return rows, None

    except Exception as e:
        return [], f"EXCEPTION_{type(e).__name__}"


def extract_value_from_rows(
    rows: List[Dict[str, str]],
    item_candidates: List[str],
    value_mapper
) -> str:
    cand = {_norm(x) for x in item_candidates}

    for r in rows:
        item = _norm(r.get("Item", ""))
        if item in cand:
            return value_mapper(r.get("Value", ""))

    for r in rows:
        item = _norm(r.get("Item", ""))
        for c in cand:
            if c in item:
                return value_mapper(r.get("Value", ""))

    return "UNKNOWN"


# =========================
# Statistics helpers
# =========================
def cramers_v(a: int, b: int, c: int, d: int) -> float:
    """
    Cramér's V for 2x2 table
    """
    n = a + b + c + d
    if n == 0:
        return float("nan")

    chi2 = (
        (a * d - b * c) ** 2 * n
        / ((a + b) * (c + d) * (a + c) * (b + d))
        if (a + b) * (c + d) * (a + c) * (b + d) > 0
        else 0
    )
    return math.sqrt(chi2 / n)


# =========================
# Main
# =========================
def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    pairs = []  # (modality, gating)
    file_issues = Counter()

    for fname in os.listdir(LOG_FOLDER):
        if not fname.lower().endswith(".csv"):
            continue

        path = os.path.join(LOG_FOLDER, fname)
        rows, err = read_table_rows(path)
        if err:
            file_issues[err] += 1
            continue

        modality = extract_value_from_rows(
            rows, MODALITY_ITEM_CANDIDATES, normalize_modality_value
        )
        gating = extract_value_from_rows(
            rows, GATING_ITEM_CANDIDATES, normalize_gating_value
        )

        if modality in {"PROTON", "CARBON"} and gating in {"ANZAI", "NONE"}:
            pairs.append((modality, gating))

    # Build contingency table
    #            ANZAI   NONE
    # PROTON       a      b
    # CARBON       c      d
    a = sum(1 for m, g in pairs if m == "PROTON" and g == "ANZAI")
    b = sum(1 for m, g in pairs if m == "PROTON" and g == "NONE")
    c = sum(1 for m, g in pairs if m == "CARBON" and g == "ANZAI")
    d = sum(1 for m, g in pairs if m == "CARBON" and g == "NONE")

    table = [[a, b], [c, d]]

    # Fisher exact test
    odds_ratio, p_value = fisher_exact(table, alternative="two-sided")

    # Effect size
    v = cramers_v(a, b, c, d)

    # Output CSV
    out_path = os.path.join(OUTPUT_FOLDER, OUTPUT_CSV)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["", "ANZAI", "NONE"])
        w.writerow(["PROTON", a, b])
        w.writerow(["CARBON", c, d])
        w.writerow([])
        w.writerow(["Odds_Ratio", odds_ratio])
        w.writerow(["Fisher_p_value", p_value])
        w.writerow(["Cramers_V", v])

    # Console output
    print("Gating × Modality association analysis")
    print("-------------------------------------")
    print("Contingency table:")
    print(f"            ANZAI   NONE")
    print(f"PROTON       {a:<6} {b}")
    print(f"CARBON       {c:<6} {d}")
    print()
    print(f"Fisher exact test p-value : {p_value:.4g}")
    print(f"Odds ratio               : {odds_ratio:.4g}")
    print(f"Cramér's V               : {v:.4g}")
    print()
    print(f"Results saved to: {out_path}")
    if file_issues:
        print("File issues:", dict(file_issues))


if __name__ == "__main__":
    main()
