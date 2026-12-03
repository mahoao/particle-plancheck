# TPS local validation

This protocol is a target-environment validation aid. The provided record is blank: it does not certify that this package has been run in your RayStation installation. Offline helper tests cover only code that can be exercised with synthetic values and UI stand-ins.

## Record the environment

Complete [config/tps_local_validation.example.json](../../config/tps_local_validation.example.json): target RayStation build, IronPython/runtime, Windows environment, source hash, local rule changes, operator/reviewer roles and the intended use. Use non-identifying test-case labels in any shared record.

## Suggested execution sequence

| Scenario | Check and evidence |
| --- | --- |
| Startup/context | Open a test patient/case; verify the window, plan list and beam-set list |
| Object choices | Exercise multiple plans/beam sets and the current-object/default behavior; check displayed values against TPS |
| Proton and carbon | Exercise both modality branches and relevant segment/settings availability |
| Manual decision | Confirm an identity/context row; verify Pass/Fail exclusivity |
| Fully automated pass/fail | Use controlled test configurations on either side of an applicable rule; verify locked boxes and prompts |
| Semi-automated review | Exercise automatic pass and contextual WARN; compare AutoResult with confirmed Result |
| Threshold edges | Test applicable boundary values and tolerances using the configured rule |
| Missing/unavailable property | Verify error/N/A/prompt handling for applicable data paths |
| Optional contour check | Run disabled and enabled; verify point-count output and observe processing time |
| Export completeness | Leave a decision blank, then record a Fail; verify Print's decision-completeness behavior |
| Automatic export | Confirm destination, filename, metadata, detail statuses and summary arithmetic |
| Confirmed export | Try blank/nonblank operator and chosen/default path; verify the final status semantics |
| Data escaping | Verify names/prompts with punctuation and multi-line content using permitted test values |
| Export failure | Use a controlled unwritable destination; verify error reporting and whether interface results remain available |
| Refresh | Re-run after a controlled plan change; verify fresh values and record contents |

For each case record the intended condition, expected outcome, observed outcome, evidence location, assessor and disposition. Resolve unexpected behavior through the local software/clinical review process and repeat the affected checks. Document what was actually verified rather than extrapolating offline results to the GUI.

## Scope of packaged checks

The offline suite can test status-icon mapping, checkbox-completeness logic, CSV escaping, automatic versus confirmed collectors, and summary arithmetic by extracting small source helpers and supplying synthetic objects. It does not load connect, access TPS patient data, instantiate Windows Forms or validate clinical thresholds. The recorded local outcomes remain the responsibility of the target-environment validation team.
