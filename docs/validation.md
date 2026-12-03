# Validation

Verification covers two primary modules with distinct execution environments: TPS Auto Check and offline Data Analysis.

## TPS source-helper checks

The offline suite extracts small helpers directly from the 11.7 source and supplies synthetic objects. It checks status-icon mapping, automatic versus confirmed record collectors, Print decision completeness, non-PASS summary arithmetic and CSV escaping. It does not import connect, instantiate Windows Forms, access a patient or establish clinical rule validity in RayStation.

A quote-only CSV-field escaping defect found by this suite was fixed in both source revisions. The source audit verifies that every other runtime-body byte, including the checking rules, is unchanged. The [TPS README](../scripts/raystation/README.md), [source audit](tps_source_audit.md) and [local validation protocol](tps/local_validation.md) document actual scope and the target-environment checks to record.

## Offline Data Analysis checks

Tests verify direct raw-data parsing, row/value/status preservation, read-only inputs, temporary-file cleanup, data formats, metric arithmetic, checker design and regression behavior, and package content. The demonstration directly analyzes 12 synthetic log records (444 item evaluations) through the 16-script analysis suite and evaluates 32 synthetic checker reviews.

## Package and documentation checks

The package checker requires both module README sets, detailed TPS guides and synthetic export examples. check_documentation.py checks local Markdown links. The archive includes a file-hash manifest and is verified after extraction. Machine-readable local outcomes are recorded in validation_results.json.

Target-RayStation GUI execution and local clinical validation still require the relevant TPS environment. Optional Word-report layout and GitHub-hosted workflow execution have their own environment-specific verification requirements.

## Local verification outcome

Version 0.1.0 was verified on 2026-12-03 in an isolated CPython 3.12 environment on macOS ARM64, installed directly from requirements.txt without system/user site packages. Dependency consistency checks and all 31 offline tests passed, including six TPS source-helper tests. All 16 log-analysis programs completed on 12 synthetic logs containing 444 item evaluations, and the synthetic checker analysis completed on 32 reviews. requirements-lock.txt records that clean environment.

The active BSD-3-Clause terms match the standard license, CITATION.cff passed the official CFF 1.2.0 schema, and the workflow/issue YAML and local links passed inspection. The final ZIP was extracted, all manifest hashes and required hidden files were checked, and the final source passes the unit tests, and its current analysis/TPS code bytes match the source that passed the full demonstration under simulated cp1252 defaults and a non-ASCII output path. The [publication report](release_readiness.md) and [machine-readable results](validation_results.json) record the evidence.

The initial GitHub-hosted run passed on Linux and macOS and exposed a Windows default-encoding error. Explicit UTF-8 file reads/writes and child-process output handling now pass the entire 31-test suite and the complete synthetic demonstration under simulated cp1252 defaults; see the [latest Actions runs](https://github.com/mahoao/particle-plancheck/actions) for hosted verification of the published commit. Target-RayStation GUI execution, local clinical validation and optional Word-report rendering were not performed here. TPS clinical checking rules and analysis algorithms are unchanged from the previously documented source adjustments.
