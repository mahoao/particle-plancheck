# Publication readiness: version 0.1.0

## License update

BSD-3-Clause is active in the root [LICENSE](../LICENSE), both TPS headers, [CITATION.cff](../CITATION.cff), release metadata and English/Chinese documentation. The complete license terms match the [SPDX standard text](https://spdx.org/licenses/BSD-3-Clause.html) after whitespace normalization. The recorded institution and author order are consistent across both primary modules.

## GitHub publication check

The source bundle is ready for initial GitHub publication. Verification on 2026-12-03 covered:

| Check | Result |
| --- | --- |
| Isolated CPython 3.12 installation from requirements.txt, without system/user site packages | Passed |
| Installed dependency consistency (pip check) and exact-version record | Passed |
| Offline tests, including six TPS-source-helper tests | 31 passed |
| Full synthetic demonstration | All 16 log-analysis programs and 32 checker reviews completed |
| Direct dependency licenses and supplied-source fingerprints | Reviewed; 23 source components verified |
| Citation file against the official CFF 1.2.0 schema | Passed |
| Workflow and issue-template YAML | Passed; three-OS workflow matrix configured |
| Official actions/checkout and actions/setup-python v7 release availability | Verified |
| Local documentation links | Passed |
| Package file types and declared synthetic CSV records | Passed |
| Static inspected-source patterns for credentials, personal paths and identifiers | No matches found in the inspected TPS string literals |
| Extracted archive paths, per-file hashes, license, citation and required hidden files | Passed |
| Final extracted unit tests and source consistency | Passed; analysis and TPS code unchanged |
| Full unit suite, Unicode child output and complete synthetic demo under simulated cp1252 defaults | Passed |

No original clinical records, vendor runtime binaries, installed Python libraries, local environments or Git history are included. Static source checks have a bounded scope and do not establish an independent history of authorship. See the [source review record](provenance_review.json), [TPS source audit](tps_source_audit.md) and [machine-readable results](release_readiness.json).

## Upload and release steps

Publish the contents inside the extracted plancheck_github/ directory at the repository root, including .github/ and .gitignore. The public repository [mahoao/particle-plancheck](https://github.com/mahoao/particle-plancheck) has been created and its actual URL is recorded in release metadata and CITATION.cff. A DOI is optional and can be added after software archiving. Neither an uncreated repository URL nor an optional DOI blocks the initial source upload.

The [initial hosted run](https://github.com/mahoao/particle-plancheck/actions/runs/47112355682) passed on Linux and macOS and identified a Windows default-encoding error. The complete fix covers offline text I/O, test configuration and captured child-process output. All 31 tests and the full synthetic demonstration now pass locally under simulated cp1252 defaults, including a non-ASCII output path. Check the [latest hosted run](https://github.com/mahoao/particle-plancheck/actions) for verification of the published commit before tagging a download release. Target-RayStation GUI execution and local clinical validation also require their actual environments. The package is ready for source publication; those execution results remain separate from this local check.

Follow the [publishing instructions](releasing.md). Detailed local test outcomes are in [validation results](validation_results.json).
