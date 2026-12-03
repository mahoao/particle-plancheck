# Third-party requirements and notices

This source bundle distributes the project's own scripts, integration utilities, documentation, tests and synthetic examples under [BSD-3-Clause](LICENSE). External Python libraries and vendor runtime components are not vendored or redistributed in the ZIP. Their licenses remain independent of the project license.

## Offline Data Analysis

The direct dependency metadata was reviewed in the local verification environment. Versions below identify that review; requirements.txt gives supported ranges and requirements-lock.txt records the tested environment. Packages can include their own additional third-party notices.

| Package | Verified version | Project license | Distribution |
| --- | --- | --- | --- |
| numpy | 2.5.5 | BSD-3-Clause | Installed separately |
| pandas | 2.3.3 | BSD-3-Clause | Installed separately |
| scipy | 1.18.1 | BSD-3-Clause | Installed separately |
| statsmodels | 0.15.0 | BSD-3-Clause | Installed separately |
| matplotlib | 3.11.2 | Matplotlib license (based on the PSF license) | Installed separately |
| openpyxl | 3.1.5 | MIT | Installed separately |
| python-docx | 1.2.0 | MIT | Installed separately |

Install these packages through the offline setup instructions. Their installed distributions contain the applicable notices and terms; this table does not replace those terms or relicense those packages.

## TPS Auto Check

RayStation, its SDK/connect module, IronPython and Windows/.NET dependencies must be obtained through the applicable providers and installation. None of these runtime components is included in this source bundle or licensed by the project's LICENSE.

## Included source review

All 23 inherited source components were checked against the source fingerprints supplied with this workspace. No pre-existing third-party copyright or license notices were found in those supplied originals. Project integration utilities, tests and documentation were prepared in this workspace. The [source manifest](docs/source_manifest.json) and [local review record](docs/provenance_review.json) record the scope and evidence.
