# Script inventory

The package includes 23 source components. Hashes and documented code adjustments are in source_manifest.json.

| Component | Purpose | Adjustments |
| --- | --- | --- |
| [scripts/analysis/log_entity_summary.py](../scripts/analysis/log_entity_summary.py) | Descriptive log, entity and beam-set counts. | Renamed component and clarified the descriptive-summary header. |
| [scripts/analysis/exeTime box.py](../scripts/analysis/exeTime%20box.py) | Runtime figure and descriptive statistics. | Used tick_labels for current Matplotlib compatibility. |
| [scripts/analysis/exetime.py](../scripts/analysis/exetime.py) | Runtime statistics. | Byte-identical to the source copy. |
| [scripts/analysis/fig5.py](../scripts/analysis/fig5.py) | Hierarchical item-group figure. | Byte-identical to the source copy. |
| [scripts/analysis/iteman.py](../scripts/analysis/iteman.py) | Item-level status summaries. | Byte-identical to the source copy. |
| [scripts/analysis/itemangatingcom.py](../scripts/analysis/itemangatingcom.py) | Gating-group item comparisons. | Byte-identical to the source copy. |
| [scripts/analysis/itemanpc.py](../scripts/analysis/itemanpc.py) | Item-level results by modality. | Byte-identical to the source copy. |
| [scripts/analysis/itemanpccom.py](../scripts/analysis/itemanpccom.py) | Modality item comparisons. | Byte-identical to the source copy. |
| [scripts/analysis/itemrs.py](../scripts/analysis/itemrs.py) | Range-shifter group statistics. | Byte-identical to the source copy. |
| [scripts/analysis/modgateasso.py](../scripts/analysis/modgateasso.py) | Gating/modality association statistics. | Byte-identical to the source copy. |
| [scripts/analysis/monthly_paad_trend.py](../scripts/analysis/monthly_paad_trend.py) | Monthly summaries and figures. | Updated the input description. |
| [scripts/analysis/overall_pass_warn_fail_summary.py](../scripts/analysis/overall_pass_warn_fail_summary.py) | Pooled status and PAAD summaries. | Byte-identical to the source copy. |
| [scripts/analysis/paad fig.py](../scripts/analysis/paad%20fig.py) | Item-level alert-frequency figure. | Byte-identical to the source copy. |
| [scripts/analysis/plancheck_item_filters.py](../scripts/analysis/plancheck_item_filters.py) | Item aliases, classification and metric applicability. | Clarified an item-metric comment; executable definitions unchanged. |
| [scripts/analysis/plancheck_master_inventory.py](../scripts/analysis/plancheck_master_inventory.py) | Recorded item inventory and classification templates. | Byte-identical to the source copy. |
| [scripts/analysis/radiotherapy_plan_workflow.py](../scripts/analysis/radiotherapy_plan_workflow.py) | Workflow diagram helper. | Byte-identical to the source copy. |
| [scripts/analysis/run_other_plancheck_analyses.py](../scripts/analysis/run_other_plancheck_analyses.py) | Runner for 16 raw-data analyses. | Direct raw-data entry description; updated entity-summary component name. |
| [scripts/analysis/weekly_paad_sensitivity.py](../scripts/analysis/weekly_paad_sensitivity.py) | Exploratory trend sensitivity analysis. | Byte-identical to the source copy. |
| [scripts/analysis/weekly_paad_trend.py](../scripts/analysis/weekly_paad_trend.py) | Weekly summaries, regression and figures. | Updated the input description. |
| [scripts/raystation/self check test11.6.py](../scripts/raystation/self%20check%20test11.6.py) | RayStation GUI source. | Recorded copyright/authors, BSD-3-Clause header and CSV quote escaping fix; clinical rules unchanged. |
| [scripts/raystation/self check test11.7.py](../scripts/raystation/self%20check%20test11.7.py) | RayStation GUI candidate for local testing. | Recorded copyright/authors, BSD-3-Clause header and CSV quote escaping fix; clinical rules unchanged. |
| [scripts/checker_study/analyze_checker.py](../scripts/checker_study/analyze_checker.py) | Checker-study input validation and numerical analyses. | Added canonical checker CSV input and explicit input/baseline arguments; statistical calculations retained. |
| [scripts/checker_study/output_tools.py](../scripts/checker_study/output_tools.py) | Checker figures, result text and optional Word report. | Byte-identical to the source copy. |

## Shared utilities

run.py provides direct file/directory analysis commands. tools/raw_input.py reads a flat raw-data CSV and preserves supplied evaluations in the compatible input representation. tools/generate_examples.py creates invented raw data and checker reviews. tests/ covers input and numerical behavior. tools/check_package.py and tools/build_archive.py inspect and package declared repository content. The GitHub Actions workflow runs offline checks on three operating systems when enabled on GitHub.

## Primary module documentation

TPS Auto Check: [English](../scripts/raystation/README.md) and [中文](../scripts/raystation/README.zh-CN.md), with [operator](tps/user_guide.md), [configuration](tps/configuration.md), [export](tps/export_format.md), [validation](tps/local_validation.md) and [troubleshooting](tps/troubleshooting.md) guides.

Data Analysis: [English](../scripts/analysis/README.md) and [中文](../scripts/analysis/README.zh-CN.md), with the [checker-study subcomponent](../scripts/checker_study/README.md).
