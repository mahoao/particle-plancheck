# TPS user guide

## Window and context

The 11.7 main function opens Initial Physics Plan Review Support using Application.Run. FillPlans reads the active Case and lists its treatment plans. FillBeamSets lists the selected plan's beam sets, displaying DicomPlanLabel when available and otherwise Name. Both lists prefer a matching current object, then fall back to the first available item. Verify the selection rather than relying on the default.

Changing Select Plan refreshes the BeamSet list. Check reads the current patient/case and the displayed plan/beam-set choices. It expands the result area and shows a processing overlay while DisplayAllModules retrieves parameters and builds the rows. A fixed processing duration is not guaranteed.

## Result columns

| Column | Meaning |
| --- | --- |
| Item | Parameter/check label |
| Content | Retrieved or derived value |
| Status | Automatic icon from the row's implemented evaluation mode |
| Pass | Confirmed pass decision; may be locked by an automatic rule |
| Fail | Confirmed fail decision; may be locked by an automatic rule |
| Prompt | Rule explanation or contextual review information |

Rows are grouped into Basic Information, Plan Information and BeamSet Information, with beam-specific rows in the last group. Background shading and emphasized labels aid reading; they are not separate clinical severity adjudications.

## Decision behavior

In addRow, a pure manual item starts with a WARN icon and no checkbox decision. A fully automated item starts with PASS/FAIL and locked decision boxes. A semi-automated item passes automatically when its predicate succeeds, otherwise shows WARN and awaits a decision. A manual Pass does not turn the automatic WARN icon into an independently verified automatic PASS.

Pass and Fail are mutually exclusive for a row. Print is enabled when every pair in _manualCheckPairs has one checked box. It does not require all rows to be Pass. An automatically failed locked row already has its Fail box checked and can therefore satisfy the decision-completeness condition.

The Basic Information master checkbox applies Pass across that section. The operator remains responsible for checking the underlying identity fields. New Check results rebuild the rows and automatic record; do not assume prior manual choices are retained after refresh.

## Optional contour-point check

Enable ROI Simplification Check is initially unchecked. When enabled, the code reads existing ROI contours and flags contours exceeding MAX_POINTS, currently 1000. It reports ROI names and asks for contextual review. It does not call a contour simplification/update routine in this implementation. The same plan may take longer to inspect when this traversal is enabled.

## Completion and export

An automatic record is written after Check generates rows. Print opens Export Settings for a separate confirmed CSV. Operator ID and Save path may be blank: a blank path uses the default base directory, and a blank operator omits that prefix from the filename. Confirm writes the record; Cancel returns without that manual export.

If Auto export failed is shown, the interface may still contain check results, but the automatic file was not successfully written. Inspect permissions, destination and the error text. Confirm the relevant output file actually exists. Source behavior, paths and field meanings are specified in [Export format](export_format.md).

## Refresh and closing

After relevant plan edits, re-run Check and review the fresh results. Closing the GUI is separate from patient approval or plan correction. The source inspected here reads planning objects, displays results and writes local CSV records; no TPS plan-edit/save or contour-simplification API call was found in the source review. This source observation is not a substitute for local validation of the target environment.
