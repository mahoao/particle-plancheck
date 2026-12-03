# PlanCheck for Proton and Carbon-Ion Therapy

PlanCheck has two equally important primary modules: TPS Auto Check for interactive initial physics review in RayStation, and Data Analysis for offline statistics and figures. Each module has its own English and Chinese README, operating instructions and verification scope.

## Choose a module

| Primary module | Purpose | Start here |
| --- | --- | --- |
| TPS Auto Check | Retrieve TPS parameters, apply rules, record manual decisions and export review CSVs | [English](scripts/raystation/README.md) / [中文](scripts/raystation/README.zh-CN.md) |
| Data Analysis | Analyze supplied raw data, produce runtime/PAAD summaries and figures, and evaluate checker-study records | [English](scripts/analysis/README.md) / [中文](scripts/analysis/README.zh-CN.md) |

## TPS Auto Check quick start

1. Read the [TPS README](scripts/raystation/README.md), review [local configuration](docs/tps/configuration.md) and prepare a test patient/case in the target RayStation installation.
2. Use the compatible RayStation IronPython/Windows .NET scripting environment to load [self check test11.7.py](scripts/raystation/self%20check%20test11.7.py). The declared implementation baseline is RayStation 10B; verify the actual target runtime/API.
3. Confirm Select Plan and Select BeamSet, then click Check. Inspect Status/Prompt and complete the relevant Pass/Fail decisions.
4. Check writes an automatic CSV. Print opens the dialog for a separate confirmed CSV. Their Result meanings differ; see [Export format](docs/tps/export_format.md).
5. Follow the [local verification protocol](docs/tps/local_validation.md). The [user guide](docs/tps/user_guide.md) and [troubleshooting](docs/tps/troubleshooting.md) provide the full operating reference.

The TPS module uses dependencies supplied by the TPS, not the offline pip environment. Its shipped source is not a drop-in CPython 3 script. The GUI's local export files can contain patient and operator identifiers; no anonymous-export mode is implemented.

## Data Analysis quick start

Use CPython 3.12 in a virtual environment and install the offline dependencies:

```bash
python -m venv .venv
```

Activate with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\Activate.ps1` in Windows PowerShell, then:

```bash
python -m pip install -r requirements.txt
python run.py analyze-logs --input raw_data.csv --output output/log_analysis
python run.py checker --input examples/synthetic_checker_reviews.csv --output output/checker_analysis
```

A single TPS CSV or a folder of TPS CSV files is also accepted by analyze-logs. Input data is read-only and output directories must be new/empty. [The analysis README](scripts/analysis/README.md), [data formats](docs/data_formats.md), [metric definitions](docs/analysis.md) and [checker-study guide](scripts/checker_study/README.md) describe the full workflow. [requirements-lock.txt](requirements-lock.txt) records the local verification environment.

## Examples and verification

- [TPS CSV examples](examples/tps_exports/README.md) illustrate automatic versus confirmed outputs using abbreviated invented records.
- [Synthetic raw data](examples/synthetic_raw_data.csv) and [checker reviews](examples/synthetic_checker_reviews.csv) support the full offline demonstration.
- [Validation scope/results](docs/validation.md) distinguishes actual offline checks from target-TPS execution.

```bash
python run.py check-package
python tools/check_documentation.py
python -m unittest discover -s tests -v
python run.py demo --output output/demo
```

The TPS helper tests exercise source functions with synthetic objects without loading connect or Windows Forms. GUI behavior and clinical rule validity still require the target installation. The offline demo directly analyzes the supplied-format synthetic raw data.

## Package organization

```text
scripts/raystation/      TPS module, its two READMEs and source revisions
scripts/analysis/        Offline log analysis and its two READMEs
scripts/checker_study/   Checker-study subcomponent and its two READMEs
docs/tps/               TPS user, configuration, export, validation and troubleshooting guides
examples/tps_exports/   Abbreviated synthetic TPS export examples
config/                 Institution-review and target-TPS verification worksheets
tests/                  TPS-helper, data-input, statistical and package checks
tools/                  Shared input, documentation-check and archive utilities
```

Keep real data and generated outputs in authorized external locations or the ignored data/ and output/ directories. Vendor TPS/SDK binaries are not distributed. [Script inventory](docs/script_inventory.md) and [source fingerprints](docs/source_manifest.json) identify the included code.

## Attribution and release

Version 0.1.0 is prepared for source publication under the [BSD 3-Clause License](LICENSE). Copyright holder: Research and Development Center, Shanghai Proton and Heavy Ion Center. Software authors, in the supplied order: Ying Xing, Shuran Yang, Yinxiangzi Sheng. This attribution covers both primary modules; see [AUTHORS.md](AUTHORS.md). [Third-party requirements](THIRD_PARTY_NOTICES.md) and the local source review are documented. The maintaining repository is [mahoao/particle-plancheck](https://github.com/mahoao/particle-plancheck); its URL is recorded in the release metadata and citation file. An optional version DOI can be added after archiving. [LICENSING.md](LICENSING.md), [release metadata](config/release_metadata.json) and [TPS source audit](docs/tps_source_audit.md) document their status. The structured author names are recorded in [CITATION.cff](CITATION.cff); add public release identifiers when available. See the [publication check report](docs/release_readiness.md), [release instructions](docs/releasing.md) and [contributor guidance](CONTRIBUTING.md).
