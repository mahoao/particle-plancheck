# Data formats

## Analysis-ready raw data CSV

The exact UTF-8 header is:

    log_id,export_time,execution_time_seconds,operator_id,item,value,auto_result,result,prompt

Each row is one supplied item-level evaluation. A log_id identifies its log record, and multiple beam-level evaluations can use the same item name. All rows and supplied log IDs are retained. Metadata fields export_time, execution_time_seconds and operator_id must agree within a log_id.

- log_id: a nonempty record identifier.
- export_time: the recorded date/time, for example 2026-01-05 10:00:00.
- execution_time_seconds: finite nonnegative runtime in seconds; blank when unavailable.
- operator_id: the supplied operator identifier, which may be blank.
- item and value: the recorded item name and parameter value.
- auto_result and result: recorded statuses; the analysis reads the supplied Result semantics.
- prompt: recorded explanation, which may be blank or contain quoted newlines/commas.

The read-only adapter reshapes these records into temporary files for the analysis readers. It preserves parameter values, statuses and row order within each log. raw_input_mapping.json in the analysis output relates the generated filenames to log_id. See examples/synthetic_raw_data.csv.

## TPS CSV log files

The full [TPS export specification](tps/export_format.md) explains automatic versus confirmed records, file destinations, durations and summary arithmetic.

An individual file or a directory of CSV logs is also accepted. Each log contains summary key/value rows, a blank separator and the detail header:

    Item,Value,AutoResult,Result,Prompt

Summary keys include OperatorID, ExportTime and optionally ExecutionTimeSeconds. Patient, plan, beam-set and beam context are represented by detail items. UTF-8 with BOM is the canonical log encoding.

## Checker-study CSV

The exact header is:

    case,site,checker,method,seconds,seeded,detected,missed,missed_item

Use C01-style case IDs, Checker01-style checker IDs and Manual or Tool-assisted methods. seconds is a finite positive number in seconds. Counts are nonnegative integers; detected + missed equals seeded. missed_item is None when missed is zero. The reader validates these conditions before model fitting.

XLSX inputs are also supported. The configured sheet must contain a detail header whose first three cells are 病例, checker, 审核方式. Plain numeric Excel times require --numeric-time-unit seconds or --numeric-time-unit excel-days. Duration/time cells and mm:ss/hh:mm:ss text are supported by the existing reader.

The supplied configuration describes 32 reviews, 8 cases, 5 checkers, 23 distinct seeded errors and two reviews per case/method. Adjust and review the configuration and model for a different design.

## Outputs

Log analyses write aggregate tables, per-log summaries and figures. Checker analysis writes per-review records, descriptive summaries, model coefficients, text and figures. An optional inherited Word report is available. Real-data outputs can contain identifiers; use output/ or an authorized external location.
