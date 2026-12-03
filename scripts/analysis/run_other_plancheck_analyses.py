#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Run the offline analysis suite on the raw log data supplied by the caller.

Python: 3.8+
"""

import csv
import os
import shutil
import subprocess
import sys
from datetime import datetime


# =========================
# Editable paths
# =========================

LOG_DIR = os.environ.get(
    "PLANCHECK_LOG_FOLDER", "input_logs"
)
ANALYSIS_DIR = os.environ.get(
    "PLANCHECK_OUTPUT_FOLDER", "output"
)


# =========================
# Script order
# =========================

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

ANALYSIS_SCRIPTS = [
    # Log-level CSV summaries from selected logs
    "iteman.py",
    "log_entity_summary.py",
    "exetime.py",
    "itemanpc.py",
    "itemanpccom.py",
    "itemangatingcom.py",
    "itemrs.py",
    "modgateasso.py",
    "plancheck_master_inventory.py",
    "overall_pass_warn_fail_summary.py",
    "monthly_paad_trend.py",
    "weekly_paad_trend.py",
    "weekly_paad_sensitivity.py",

    # Figures / tables depend on the summaries generated above.
    "exeTime box.py",
    "paad fig.py",
    "fig5.py",
]


REQUIRED_BEFORE_RUN = [
    (LOG_DIR, "folder", "raw log folder"),
]


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def check_prerequisites():
    issues = []
    for path, kind, label in REQUIRED_BEFORE_RUN:
        if kind == "folder" and not os.path.isdir(path):
            issues.append("{} not found: {}".format(label, path))
        elif kind == "file" and not os.path.isfile(path):
            issues.append("{} not found: {}".format(label, path))
    return issues


def run_script(script_name):
    script_path = os.path.join(SCRIPT_DIR, script_name)
    if not os.path.isfile(script_path):
        return {
            "script": script_name,
            "status": "MISSING",
            "return_code": "",
            "seconds": 0.0,
            "message": "Script not found: {}".format(script_path),
        }

    env = os.environ.copy()
    env["MPLBACKEND"] = "Agg"
    env["PYTHONUTF8"] = "1"
    env["PLANCHECK_LOG_FOLDER"] = LOG_DIR
    env["PLANCHECK_OUTPUT_FOLDER"] = ANALYSIS_DIR

    started = datetime.now()
    proc = subprocess.run(
        [sys.executable, script_path],
        cwd=SCRIPT_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    elapsed = (datetime.now() - started).total_seconds()

    if proc.returncode == 0:
        status = "OK"
        message = (proc.stdout or "").strip()
    else:
        status = "FAILED"
        message = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()

    return {
        "script": script_name,
        "status": status,
        "return_code": proc.returncode,
        "seconds": round(elapsed, 3),
        "message": message[-4000:],
    }


def write_run_summary(rows):
    ensure_dir(ANALYSIS_DIR)
    out_path = os.path.join(ANALYSIS_DIR, "downstream_analysis_run_summary.csv")
    fieldnames = ["script", "status", "return_code", "seconds", "message"]
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return out_path


def prepare_figure_item_summary():
    source = os.path.join(ANALYSIS_DIR, "all_items_status_summary.csv")
    target = os.path.join(ANALYSIS_DIR, "item_status_summary.csv")
    if not os.path.isfile(source):
        raise FileNotFoundError("Item summary not found after iteman.py: {}".format(source))
    shutil.copy2(source, target)
    return target


def main():
    print("Downstream plan-check analysis runner")
    print("=" * 44)
    print("Raw log folder:", LOG_DIR)
    print("Analysis folder:", ANALYSIS_DIR)
    print("")

    issues = check_prerequisites()
    if issues:
        print("Prerequisite check failed.")
        for issue in issues:
            print(" -", issue)
        print("")
        print("Supply an existing selected-log folder through PLANCHECK_LOG_FOLDER.")
        raise SystemExit(1)

    rows = []
    for script_name in ANALYSIS_SCRIPTS:
        print("Running:", script_name)
        row = run_script(script_name)
        rows.append(row)
        print("  status:", row["status"], "seconds:", row["seconds"])
        if script_name == "iteman.py" and row["status"] == "OK":
            figure_input = prepare_figure_item_summary()
            print("  figure input:", figure_input)

    summary_path = write_run_summary(rows)

    failed = [r for r in rows if r["status"] != "OK"]
    print("")
    print("Done.")
    print("Scripts run:", len(rows))
    print("Succeeded:", len(rows) - len(failed))
    print("Failed or missing:", len(failed))
    print("Run summary:", summary_path)

    if failed:
        print("")
        print("Failed scripts:")
        for row in failed:
            print(" - {}: {}".format(row["script"], row["status"]))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
