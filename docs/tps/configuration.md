# TPS configuration and adaptation

Configuration is currently implemented in the source. The JSON files under config/ are review/validation worksheets and are not parsed by the GUI. Work on a controlled copy of the candidate file and document actual changes and verification.

## Source navigation

| Topic | Source search anchor | What to review |
| --- | --- | --- |
| Identity values | get_basic_info | Patient fields, manual verification and display |
| Plan metadata | get_plan_info | Plan naming, CT, imaging-system and patient-position logic |
| Beam-set and beam data | get_beam_set_info | Modality, prescription, robustness, delivery parameters and derived estimates |
| Row decisions | addRow | Automatic/manual mode and checkbox behavior |
| Automatic record | _collect_auto_records, _auto_export_after_check | Automatic status semantics and file destination |
| Confirmed export | _collect_final_records, onPrintClicked | Final checkbox status and export dialog |
| CSV storage | _default_base_dir, _write_csv_with_header | Directory policy, encoding, metadata and sensitive fields |

## Confirmed examples from the 11.7 implementation

These values describe the supplied implementation, not universal clinical thresholds. Review their clinical and machine applicability locally.

| Topic | Source value/condition to inspect |
| --- | --- |
| Plan/beam-set names | The naming predicates use the Ray prefix |
| Setup beams | Exactly PV0_01 and PV0_02 |
| CT reconstruction metadata | Protocol-dependent kernel conventions and imaging-system StationName/protocol-name matching |
| Optional contour-point alert | MAX_POINTS = 1000 |
| Robust density uncertainty | expected_density = 3.5 percent |
| Range shifters | RS_ID_TO_NAME and gantry-dependent room-name prefixes; the supplied IDs and room names are installation-specific |
| Snout position | Numeric value <= 84.0 cm |
| Couch rotation | Numeric value <= 7 degrees, or >= 173 and < 360 degrees |
| Spot Tune ID | Modality prefix and source availability; 11.7 can fall back to FixedSpotTuneId |
| Energy/spot spacing | Particle, gating and named-target/material branches; review the complete relevant branch |
| Lateral target margin | Proton Constant <= 0.5; carbon Auto 1.0 or Constant 0.0 in the supplied rule |
| Beam-time reference | Machine-specific particle/pulse/spot constants; this is a derived reference, not a measured script runtime |
| Report destination | Current user's Documents/PlanCheckReports by default |

Named ROI and material conditions such as CTVbreast, CTVchest, Bolus_Head and PMMA can alter rule branches. Review their local equivalents. Inspect missing-data branches rather than assuming every N/A behaves identically: several rules fail or prompt when a parameter cannot be read, while reference-only rows can remain auto-passed.

## Working-copy procedure

1. Record the target RayStation build, IronPython version, Windows environment, source-file hash and intended local use.
2. Review each applicable naming/machine/threshold assumption and the data properties used to obtain it. Use State Viewer in the target installation when an API property differs.
3. Apply deliberate source edits in the working copy. The package does not provide an automatic machine-configuration importer.
4. Exercise expected pass, fail, contextual/manual and missing-data cases, including every relevant proton/carbon branch.
5. Record expected/observed outcomes and exact source version in [the local validation record](../../config/tps_local_validation.example.json).
6. Follow the local script-management procedure when distributing the verified working copy.

The distinct 11.6 and 11.7 source files are retained intentionally. 11.7 changes include Spot Tune ID fallback handling, applicable spacing/margin comparisons and handling of unavailable beam-time inputs. Do not treat the files as interchangeable merely because the GUI layout is similar.
