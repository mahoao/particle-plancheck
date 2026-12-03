from __future__ import annotations

import os
import glob
import csv
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd


# -----------------------------
# Parsing (your CSV structure)
# -----------------------------

def parse_plancheck_csv(filepath: str) -> Dict[str, Any]:
    """
    Parse a CSV of the form:
      Key,Value
      ...
      <blank line>
      Item,Value,AutoResult,Result,Prompt
      ...
    Returns:
      {
        "execution_time_seconds": float | None,
        "has_roi_over_max_points_item": bool,
        "read_ok": bool,
        "error": str | None,
      }
    """
    execution_time: Optional[float] = None
    has_roi_item = False

    try:
        with open(filepath, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            in_item_table = False

            for row in reader:
                # normalize
                row = [c.strip() for c in row] if row else []

                # detect blank line
                if len(row) == 0 or all(c == "" for c in row):
                    continue

                # detect transition to item table
                # typical header: Item,Value,AutoResult,Result,Prompt
                if len(row) >= 2 and row[0].lower() == "item":
                    in_item_table = True
                    continue

                if not in_item_table:
                    # key,value pairs
                    # Example: ExecutionTimeSeconds,32.26
                    key = row[0] if len(row) >= 1 else ""
                    val = row[1] if len(row) >= 2 else ""

                    if key == "ExecutionTimeSeconds":
                        try:
                            execution_time = float(val)
                        except Exception:
                            execution_time = None
                else:
                    # item table rows: Item,Value,AutoResult,Result,Prompt
                    item_name = row[0] if len(row) >= 1 else ""
                    # be tolerant about ":" etc.
                    item_norm = item_name.strip().rstrip(":").strip()
                    if item_norm == "ROI over Max Points":
                        has_roi_item = True

        return {
            "execution_time_seconds": execution_time,
            "has_roi_over_max_points_item": has_roi_item,
            "read_ok": True,
            "error": None,
        }

    except Exception as e:
        return {
            "execution_time_seconds": None,
            "has_roi_over_max_points_item": False,
            "read_ok": False,
            "error": str(e),
        }


# -----------------------------
# Stats helpers
# -----------------------------

@dataclass
class GroupStats:
    group: str
    n_files_total: int
    n_files_with_time: int
    n_values: int
    mean: Optional[float]
    std: Optional[float]
    median: Optional[float]
    min: Optional[float]
    p25: Optional[float]
    p75: Optional[float]
    p90: Optional[float]
    p95: Optional[float]
    max: Optional[float]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def describe_values(group_name: str, values: List[float], n_files_total: int, n_files_with_time: int) -> GroupStats:
    arr = np.array(values, dtype=float)
    if arr.size == 0:
        return GroupStats(
            group=group_name,
            n_files_total=n_files_total,
            n_files_with_time=n_files_with_time,
            n_values=0,
            mean=None, std=None, median=None, min=None,
            p25=None, p75=None, p90=None, p95=None, max=None,
        )

    return GroupStats(
        group=group_name,
        n_files_total=n_files_total,
        n_files_with_time=n_files_with_time,
        n_values=int(arr.size),
        mean=float(np.mean(arr)),
        std=float(np.std(arr, ddof=1)) if arr.size >= 2 else 0.0,
        median=float(np.median(arr)),
        min=float(np.min(arr)),
        p25=float(np.quantile(arr, 0.25)),
        p75=float(np.quantile(arr, 0.75)),
        p90=float(np.quantile(arr, 0.90)),
        p95=float(np.quantile(arr, 0.95)),
        max=float(np.max(arr)),
    )


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    """Cliff's delta: P(X>Y) - P(X<Y)."""
    if x.size == 0 or y.size == 0:
        return None
    gt = 0
    lt = 0
    for xi in x:
        gt += np.sum(xi > y)
        lt += np.sum(xi < y)
    return float((gt - lt) / (x.size * y.size))


def mann_whitney_u_pvalue(x: np.ndarray, y: np.ndarray) -> Optional[float]:
    """Two-sided Mann–Whitney U p-value (requires scipy)."""
    try:
        from scipy.stats import mannwhitneyu
    except Exception:
        return None
    if x.size == 0 or y.size == 0:
        return None
    res = mannwhitneyu(x, y, alternative="two-sided")
    return float(res.pvalue)


# -----------------------------
# Main analysis
# -----------------------------
def analyze_folder(
    folder_path: str,
    output_dir: str,
    recursive: bool = False,
    save_csv: bool = True
):
    output_dir = os.path.abspath(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    folder_path = os.path.abspath(folder_path)
    pattern = "**/*.csv" if recursive else "*.csv"
    files = sorted(glob.glob(os.path.join(folder_path, pattern), recursive=recursive))

    per_file: List[Dict[str, Any]] = []

    all_times: List[float] = []
    with_roi_times: List[float] = []
    without_roi_times: List[float] = []

    n_total = len(files)
    n_with_roi_total = 0
    n_without_roi_total = 0

    n_all_with_time = 0
    n_with_roi_with_time = 0
    n_without_roi_with_time = 0

    for fp in files:
        parsed = parse_plancheck_csv(fp)
        t = parsed["execution_time_seconds"]
        has_roi = parsed["has_roi_over_max_points_item"]

        if has_roi:
            n_with_roi_total += 1
        else:
            n_without_roi_total += 1

        if t is not None:
            n_all_with_time += 1
            all_times.append(float(t))
            if has_roi:
                n_with_roi_with_time += 1
                with_roi_times.append(float(t))
            else:
                n_without_roi_with_time += 1
                without_roi_times.append(float(t))

        per_file.append({
            "file": os.path.basename(fp),
            "path": fp,
            "read_ok": parsed["read_ok"],
            "error": parsed["error"],
            "execution_time_seconds": t,
            "has_roi_over_max_points_item": has_roi,
        })

    stats_all = describe_values("ALL", all_times, n_files_total=n_total, n_files_with_time=n_all_with_time)
    stats_with = describe_values("WITH_ROI_ITEM", with_roi_times, n_files_total=n_with_roi_total, n_files_with_time=n_with_roi_with_time)
    stats_without = describe_values("WITHOUT_ROI_ITEM", without_roi_times, n_files_total=n_without_roi_total, n_files_with_time=n_without_roi_with_time)

    x = np.array(with_roi_times, dtype=float)
    y = np.array(without_roi_times, dtype=float)
    comparison = {
        "mean_diff_with_minus_without": (float(np.mean(x) - np.mean(y)) if (x.size > 0 and y.size > 0) else None),
        "median_diff_with_minus_without": (float(np.median(x) - np.median(y)) if (x.size > 0 and y.size > 0) else None),
        "mann_whitney_u_pvalue_two_sided": mann_whitney_u_pvalue(x, y),
        "cliffs_delta": cliffs_delta(x, y),
    }

    result = {
        "folder": folder_path,
        "n_files_total": n_total,
        "n_files_with_roi_item_total": n_with_roi_total,
        "n_files_without_roi_item_total": n_without_roi_total,
        "group_stats": {
            "all": stats_all.to_dict(),
            "with_roi_item": stats_with.to_dict(),
            "without_roi_item": stats_without.to_dict(),
        },
        "group_comparison_with_vs_without": comparison,
        "per_file": per_file,
    }

    if save_csv:
        pd.DataFrame(per_file).to_csv(
            os.path.join(output_dir, "execution_time_per_file.csv"),
            index=False, encoding="utf-8-sig"
        )
        pd.DataFrame([stats_all.to_dict(), stats_with.to_dict(), stats_without.to_dict()]).to_csv(
            os.path.join(output_dir, "execution_time_group_stats.csv"),
            index=False, encoding="utf-8-sig"
        )
        pd.DataFrame([comparison]).to_csv(
            os.path.join(output_dir, "execution_time_group_comparison.csv"),
            index=False, encoding="utf-8-sig"
        )

    return result


if __name__ == "__main__":
    folder = os.environ.get(
        "PLANCHECK_LOG_FOLDER", "input_logs"
    )
    output_dir = os.environ.get(
        "PLANCHECK_OUTPUT_FOLDER", "output"
    )
    recursive = True

    res = analyze_folder(
        folder_path=folder,
        output_dir=output_dir,
        recursive=recursive,
        save_csv=True
    )

    # console summary
    print("Folder:", res["folder"])
    print("Total files:", res["n_files_total"])
    print("Files with ROI item:", res["n_files_with_roi_item_total"])
    print("Files without ROI item:", res["n_files_without_roi_item_total"])
    print("\nGroup stats (n_values / mean / median / p95 / max):")
    for k, v in res["group_stats"].items():
        print(f"  {k}: {v['n_values']} / {v['mean']} / {v['median']} / {v['p95']} / {v['max']}")
    print("\nComparison (with vs without):", res["group_comparison_with_vs_without"])
