# TPS export format and data handling

The CSV writer is _write_csv_with_header. It writes UTF-8 with BOM, comma-separated fields and quoted values when commas, quotes or newlines require escaping. Print invokes this writer; it does not produce a PDF or submit a printer job.

## Files

| Output | Trigger | Default location | Filename convention |
| --- | --- | --- | --- |
| Automatic record | Check completes row generation | Documents/PlanCheckReports/auto | PatientID_timestamp_auto.csv |
| Confirmed record | Print, then Confirm | Chosen Save path or Documents/PlanCheckReports | OperatorID_PatientID_timestamp.csv, or PatientID_timestamp.csv when operator is blank |

Paths refer to the current Windows user's Documents folder, not the offline analysis repository. _freeze_export_context captures patient/plan context for the displayed check. Treat filenames and file contents as clinical records: they can contain identity information. _sanitize_filename only replaces filesystem-invalid characters and is not anonymization.

## Summary rows

| Key | Meaning |
| --- | --- |
| OperatorID | Blank in automatic records; supplied operator text in confirmed records |
| ExportTime | Time the file is written |
| ExecutionTimeSeconds | Most recently recorded Check processing duration, or N/A when unavailable |
| TotalItems | Number of exported detail rows |
| Passed | Count of detail Result fields equal to PASS |
| Failed | TotalItems minus Passed; includes WARN or other non-PASS values |
| PassRate / FailRate | Percentages derived from those summary counts |

The duration is measured around the Check processing/row-generation stage before the automatic file write. It is not the elapsed manual review, export-dialog time, machine beam delivery time or the derived Beam Time reference shown in the interface.

## Detail rows

    Item,Value,AutoResult,Result,Prompt

Automatic records copy the icon-derived status into both AutoResult and Result. In confirmed records, AutoResult retains the icon-derived value, while Result is PASS or FAIL from the row's final checkbox decision. A contextual manual Pass can therefore coexist with AutoResult WARN. Pure manual rows also display a WARN/review icon and should not be mistaken for independently confirmed configuration errors.

The displayed rows and applicability are determined by the active TPS objects and implemented conditions. These include patient identifiers, plans, beam sets, beams and clinical parameters. The confirmed file can record Fail; Print requires completed decisions, not universal Pass.

## Examples and analysis interface

[Automatic example](../../examples/tps_exports/automatic_example.csv) and [confirmed example](../../examples/tps_exports/confirmed_example.csv) contain a shortened six-row invented case. Their example filenames are documentation labels; live filenames follow the conventions above. The examples demonstrate distinct Result meanings, a retained automatic Fail and the non-PASS summary arithmetic. They are not actual TPS exports and are not a complete dataset for temporal inference.

The offline [Data Analysis module](../../scripts/analysis/README.md) accepts an individual TPS CSV or a folder of TPS CSV files directly. Supply data whose status semantics match the intended metric. For automatic alert patterns, the automatic Result field already equals AutoResult; do not interpret confirmed Result as an unchanged automatic status. The shared input schemas are documented in [Data formats](../data_formats.md).
