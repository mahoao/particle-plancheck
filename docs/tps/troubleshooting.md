# TPS troubleshooting

| Symptom | What to inspect | Source anchor |
| --- | --- | --- |
| clr/connect/System import failure | Run in the compatible RayStation IronPython/.NET environment; ordinary CPython and the offline pip environment do not supply these modules | Imports at the top of the script |
| Syntax error involving .None or Python 2 constructs | Confirm the configured script engine; this source is not a drop-in CPython 3 implementation | addRow and IronPython initialization |
| No patient/case or an empty plan list | Open the intended test patient and Case in the TPS; inspect the actual context returned by connect | FillPlans, onCheckClicked |
| Unexpected plan or beam set | Verify both selections; current-object matching has a first-listed fallback | FillPlans, FillBeamSets |
| N/A, missing settings or unexpected rule failure | Check target API properties, dose/optimization data availability and local rule assumptions | get_plan_info, get_beam_set_info |
| Range-shifter mismatch | Review local IDs, room names and gantry conditions instead of using another institution's ID mapping unchanged | RS_ID_TO_NAME |
| Imaging-system warning despite appropriate assignment | Inspect displayed imaging-system, station and protocol metadata; the check is naming consistency, not CT-SPR curve validation | CT-Stopping Power Ratio checks |
| Check takes longer with the optional contour check | Allow traversal to finish; observe the target environment and contour volume | Optional point-count traversal |
| Print remains unavailable | Find a displayed row with neither Pass nor Fail checked; a Fail decision does not by itself block Print | updatePrintButtonState |
| Print creates no PDF | The current button exports CSV through Export Settings | onPrintClicked |
| Auto export failed message | Review destination permissions/path and actual exception text; displayed results may exist without a saved automatic file | _auto_export_after_check |
| No output at the repository path | The default is the current Windows user's Documents/PlanCheckReports, with automatic records in auto | _default_base_dir |
| An exported WARN differs from the final decision | Compare AutoResult and Result, and establish whether the file is automatic or confirmed | Both record collectors |

Record the source revision, target environment, synthetic reproduction and full error context for a software issue. Use invented data for public issue reports; keep actual clinical logs in their authorized environment. The [local validation protocol](local_validation.md) provides a structured way to record the reproduced behavior.
