# TPS Auto Check

TPS Auto Check is one of the two primary PlanCheck modules. It runs inside RayStation, presents patient/plan/beam-set/beam parameters, applies rule-based checks and records manual decisions. The other primary module is [Data Analysis](../analysis/README.md).

## Files and environment

| File | Role |
| --- | --- |
| [self check test11.7.py](self%20check%20test11.7.py) | Main candidate for target-TPS setup and verification |
| [self check test11.6.py](self%20check%20test11.6.py) | Alternate source revision for comparison |
| [README.zh-CN.md](README.zh-CN.md) | Chinese operator and setup guide |

The declared implementation environment is RayStation 10B with IronPython and Windows .NET. The script imports clr, System.Windows.Forms, System.Drawing and RayStation's connect module. It uses IronPython 2-style constructs and .NET enum syntax. It is not a drop-in CPython 3 application. The repository's pip requirements belong to offline Data Analysis, not to this TPS module. No vendor SDK or TPS binaries are bundled.

## Before the first run

1. Make a local working copy of the 11.7 file in a script location allowed by your TPS installation.
2. Review the institution-specific rule assumptions using [Configuration](../../docs/tps/configuration.md). The supplied JSON review worksheets are documentation; the GUI does not load them as configuration files.
3. Set an appropriate local report destination by reviewing _default_base_dir. The default is the current Windows user's Documents/PlanCheckReports directory.
4. Use a test patient/case with a plan and beam set, appropriate ion-planning objects, and the required permissions in the target installation.
5. Confirm that the RayStation scripting environment provides the required runtime and API objects. Use your installed version's scripting interface/manual; vendor menu names and script-administration procedures vary by installation.

The vendor describes its scripting interface, database publication and State Viewer in [Scripting in RayStation](https://www.raysearchlabs.com/media/publications/white-papers/scripting-in-raystation/). Local testing should use the actual target version and institution-specific data model.

## Run and operate

1. Open the test patient and case in RayStation. Open the intended plan and beam set when available.
2. In the TPS scripting interface, load/run self check test11.7.py in the compatible IronPython environment. Its main function opens the Initial Physics Plan Review Support window.
3. Verify Select Plan and Select BeamSet. The GUI prefers currently open matching objects, but falls back to the first listed object when no match is available; verify the displayed selections before every check.
4. Optionally enable Enable ROI Simplification Check. It is off by default. This counts contour points and prompts for review; the checked source does not call a contour-simplification operation. It can add processing time.
5. Click Check and wait for Processing to finish. Results are organized into Basic Information, Plan Information and BeamSet Information, including beam-specific rows.
6. Inspect Item, Content, Status and Prompt. Complete the relevant Pass/Fail decisions. The Basic Information section has a Pass all in this section control, which is a user action rather than an independent check of those values.
7. Once every displayed checkbox pair has a decision, Print becomes available. It can be available when a Fail remains. Print opens Export Settings and saves a CSV; it is not a PDF or printer-output command.
8. In Export Settings, enter an optional Operator ID and choose a Save path, or leave the default. Confirm saves the manually confirmed CSV. Re-run Check after a relevant TPS plan change to refresh the displayed values and automatic record.

See [the detailed user guide](../../docs/tps/user_guide.md) for status and confirmation behavior.

## Status and decision modes

| Mode | Status behavior | User decision |
| --- | --- | --- |
| Manual item | WARN/review icon; it is not automatically established as a plan defect | Pass or Fail must be recorded |
| Fully automated item | PASS or FAIL from the rule; decision boxes are locked | Correct/resolve the underlying issue through the local workflow, then check again |
| Semi-automated item | PASS if its criterion is met; otherwise WARN | A WARN requires contextual Pass/Fail confirmation |

Some reference rows are auto-passed for display. A PASS concerns the implemented criterion for accessible data; the software does not provide a complete clinical plan approval. The rule inventory and actual GUI implementation have different purposes: review the code when changing a clinical condition.

## Two CSV outputs

After Check produces its rows, an automatic record is written under Documents/PlanCheckReports/auto. Its AutoResult and Result fields contain the same automatic status. Manual review and export occur later.

Print saves a separate confirmed CSV. AutoResult preserves the displayed automatic status, while Result reflects the final checkbox decision as PASS or FAIL. The recorded ExecutionTimeSeconds represents Check processing, not the user's entire review time. In the summary rows Failed counts every non-PASS row, including WARN in an automatic record.

Read [Export format and data handling](../../docs/tps/export_format.md) before using a file in the analysis module. Both outputs may contain patient and operator information. No anonymous-export mode is implemented. The two [synthetic export examples](../../examples/tps_exports/README.md) illustrate the schema and these different Result meanings.

## Institution-specific adaptation

The source contains clinical/machine-specific assumptions, including naming prefixes, setup-beam names, imaging-system conventions, range-shifter identifiers, robustness criteria and particle-specific thresholds. [Configuration](../../docs/tps/configuration.md) gives source search anchors and confirmed example values. Record changes in a working copy and run the [local validation protocol](../../docs/tps/local_validation.md). This package does not automatically substitute values for another institution.

## Troubleshooting, validation and attribution

- [Troubleshooting](../../docs/tps/troubleshooting.md) covers runtime/import failures, missing objects, blocked export, missing output and unexpected warnings.
- [Local validation](../../docs/tps/local_validation.md) supplies a hands-on test sequence and a record template.
- [TPS source audit](../../docs/tps_source_audit.md) documents attribution and source/data handling.
- [Software validation](../../docs/validation.md) distinguishes offline helper checks from actual TPS execution.

The public headers identify Research and Development Center, Shanghai Proton and Heavy Ion Center as the copyright holder and Ying Xing, Shuran Yang, Yinxiangzi Sheng as software authors in the supplied order. These credits cover both primary modules; see [AUTHORS.md](../../AUTHORS.md). The project uses the [BSD 3-Clause License](../../LICENSE); see [LICENSING.md](../../LICENSING.md).
