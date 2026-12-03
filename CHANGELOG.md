# Changelog

## 0.1.0 2026-12-03

- Completed explicit UTF-8 text I/O across offline utilities and tests, including checker configuration and captured child-process output; verified 31 tests and the full synthetic demo under simulated cp1252 defaults and a non-ASCII output path.
- Fixed Windows publication checks by explicitly decoding UTF-8 release metadata and citation text; added a regression test under a simulated cp1252 default.
- Adopted BSD-3-Clause in the root LICENSE, both TPS source headers, citation metadata and English/Chinese documentation.
- Kept the institutional copyright and ordered English/Chinese author names consistent across both primary modules.
- Documented local source provenance and separately installed third-party dependencies; no vendor runtime or dependency implementation is bundled.
- Distinguished first-source-upload requirements from repository URLs and release identifiers that are added after creation.
- Prepared the complete source package for initial GitHub publication; clinical checking rules and analysis algorithms are unchanged.

## 0.1.0-rc.6 2026-12-03

- Standardized English attribution as Research and Development Center, Shanghai Proton and Heavy Ion Center; Ying Xing, Shuran Yang and Yinxiangzi Sheng.
- Updated both TPS headers, all English documentation and release metadata. Chinese documentation retains the supplied Chinese names with a bilingual mapping.
- Replaced the citation template with CITATION.cff containing structured English given names and family names.
- Changed attribution and documentation only; TPS runtime bodies and analysis algorithms are unchanged from 0.1.0-rc.4. License selection remains pending.

## 0.1.0-rc.5 2026-12-03

- Recorded the supplied institutional copyright holder and software authors in the supplied order.
- Updated both TPS source headers, both primary modules' documentation, project attribution, citation template and release metadata.
- Retained the supplied Chinese names; the English attribution was added in 0.1.0-rc.6. The proposed BSD-3-Clause license remains a template pending a decision.
- Changed metadata only; TPS runtime bodies and analysis algorithms are unchanged from 0.1.0-rc.4.

## 0.1.0-rc.4 2026-12-03

- Presented TPS Auto Check and Data Analysis as two primary modules with independent bilingual READMEs.
- Added TPS operator, configuration, export, local-validation and troubleshooting guides, a blank validation worksheet and synthetic export examples.
- Added source-helper tests for the TPS export/decision behavior and a documentation-link checker.
- Fixed CSV round-trip handling of fields containing a double quote in both TPS source revisions; clinical checking rules and all other runtime-body bytes are unchanged.


## 0.1.0-rc.3 2026-12-01

- Added explicit draft institutional/contributor/license fields to both TPS source headers.
- Preserved the complete runtime body of each TPS script byte-for-byte.
- Added a static source audit and documented the actual clinical-export data fields.


## 0.1.0-rc.2 2026-12-01

- Supplied a direct raw-data analysis entry point supporting a flat CSV, an individual TPS CSV log or a folder of TPS CSV logs.
- Added a read-only adapter preserving every supplied log_id, detail row, parameter value and stored status.
- Added output mapping from temporary analysis filenames to original log_id values.
- Included 23 source components covering the TPS GUI, offline analyses and checker-study analysis.
- Added entirely synthetic raw-data and checker examples, behavioral tests, package checks and archive generation.
- Retained checker XLSX support and the OLS/HC3 and log-time calculations; canonical checker CSV input is also available.
- Used tick_labels for Matplotlib compatibility.
- Supplied documentation, dependency records and a three-OS GitHub Actions configuration.
- Left institutional, contributor, license and repository metadata pending discussion.
