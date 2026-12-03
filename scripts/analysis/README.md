# Data Analysis

Data Analysis and [TPS Auto Check](../raystation/README.md) are the two primary PlanCheck modules. This module performs offline runtime/status/PAAD analyses and includes the [controlled checker-study analysis](../checker_study/README.md). It takes the analysis-ready raw data supplied by the caller.

## Environment

Use CPython 3.12 with the repository's requirements.txt in a virtual environment. It does not require RayStation, connect, IronPython or Windows Forms. requirements-lock.txt records exact versions used for local verification.

From the repository root:

```bash
python -m venv .venv
```

Activate with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\Activate.ps1` in Windows PowerShell, then:

```bash
python -m pip install -r requirements.txt
```

## Direct log-data analysis

```bash
python run.py analyze-logs --input raw_data.csv --output output/log_analysis
```

An individual TPS CSV file or a directory of TPS CSV files can also be supplied with --input. Use a new/empty output directory. The source data is read-only; the flat-file adapter preserves supplied log IDs, item rows, values and statuses in its temporary compatible representation. raw_input_mapping.json maps generated analysis filenames to original log_id values.

The flat CSV's exact header is:

    log_id,export_time,execution_time_seconds,operator_id,item,value,auto_result,result,prompt

Each row is an item evaluation. The metadata columns must agree within a log_id. Numeric runtime values use seconds; a missing duration may be blank. [Data formats](../../docs/data_formats.md) details fields and accepted TPS/Excel formats. [synthetic_raw_data.csv](../../examples/synthetic_raw_data.csv) is an entirely invented working example.

TPS automatic and confirmed exports use different Result semantics. Read [the TPS export specification](../../docs/tps/export_format.md) when interpreting these fields. The offline routines do not launch the GUI or perform TPS parameter correction.

## Analyses and outputs

The runner executes 16 programs for item statuses; log/entity counts; runtime statistics; modality, gating and range-shifter comparisons; item inventory; pooled PAAD; monthly/weekly trends and sensitivity summaries; and runtime/item/hierarchy figures. [Script inventory](../../docs/script_inventory.md) identifies each program.

Typical outputs include overall_pass_warn_fail_summary.csv, overall_item_specific_paad.csv, execution_time_group_stats.csv, weekly_paad_trend.csv, weekly_paad_trend_statistics.csv, monthly_paad_trend.csv, figures and per-log audit tables. downstream_analysis_run_summary.csv reports each program's actual success or failure. Check that report after a run; sufficient observations and applicable groups are needed for meaningful inference.

[Analysis definitions](../../docs/analysis.md) specifies PAAD, applicability and time models. PAAD measures recorded prompt frequency and is not an independently adjudicated clinical error rate. Some source rows are reference/manual values and do not enter this automatic-status metric. Review item names/classification when applying the code to another dataset.

## Controlled checker study

```bash
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

This produces review-time and detection summaries, fixed-effects/HC3 regression results, text and a two-panel figure. [The checker-study README](../checker_study/README.md) explains CSV/XLSX inputs, explicit time units, design constraints, optional Word output and baseline comparison.

## Demonstration and verification

```bash
python run.py demo --output output/demo
python -m unittest discover -s tests -v
python run.py check-package
```

The demonstration uses 12 invented raw log records and 32 invented checker reviews. It also exercises direct-file input independently of a TPS installation. [Validation](../../docs/validation.md) records local results; target-TPS GUI verification is a separate activity described in [the TPS protocol](../../docs/tps/local_validation.md).

## Troubleshooting

- Missing numpy/pandas/scipy/statsmodels/matplotlib: activate the offline environment and install requirements.txt.
- Incorrect CSV header: compare with the exact schema above, including order, spelling and units.
- Conflicting metadata: rows with the same log_id must have the same recorded time, runtime and operator metadata.
- Existing output files: choose a new or empty output directory; the wrapper does not erase existing results.
- A failed analysis: read downstream_analysis_run_summary.csv and the program's error message. Inspect data availability and applicable group counts before interpreting estimates.
- Missing or unexpected automatic alert counts: establish the input field semantics and implemented item classifications; confirmed Result is not identical to AutoResult in every row.

Generated audit tables and per-review outputs can contain identifiers when real data is supplied. Store them in output/ or the authorized data environment; the public package supplies only synthetic data. [Chinese guide](README.zh-CN.md).

## Copyright and authors

Copyright holder: Research and Development Center, Shanghai Proton and Heavy Ion Center. Software authors, in the supplied order: Ying Xing, Shuran Yang, Yinxiangzi Sheng. See [full attribution](../../AUTHORS.md) and [BSD 3-Clause licensing](../../LICENSING.md).
