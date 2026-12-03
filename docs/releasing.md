# Publishing the source repository

## License and attribution

Version 0.1.0 uses the root [BSD 3-Clause LICENSE](../LICENSE). The institutional copyright holder and ordered software authors are recorded in [AUTHORS.md](../AUTHORS.md), its [Chinese companion](../AUTHORS.zh-CN.md), [CITATION.cff](../CITATION.cff) and config/release_metadata.json. External dependencies are documented in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Verify and build

```bash
python tools/check_package.py --for-publication
python tools/check_documentation.py
python -m unittest discover -s tests -v
python run.py demo --output output/release_demo
python tools/build_archive.py --output ../plancheck_complete_package.zip
```

Use a new or empty demonstration output directory. The archive includes a file-hash manifest; verify it after extraction. See the [publication check report](release_readiness.md) for the actual checks and their limits.

## Create the GitHub repository

1. Create an empty repository under the maintaining account or organization. This package already supplies README and LICENSE; keep these versions when creating the repository.
2. Extract the ZIP. Publish the contents inside plancheck_github/ at the repository root, including the hidden .github/ directory and .gitignore file. README.md, LICENSE, CITATION.cff and .github/ must sit directly at the repository root.
3. Use GitHub Desktop or Git to commit and push the complete extracted contents. A ZIP uploaded as a single repository file does not expose its source tree, README or workflow; the ZIP can additionally be attached to a GitHub Release.
4. Review the first GitHub Actions run. The supplied workflow runs the package, documentation and offline tests plus the synthetic demonstration on Linux, Windows and macOS. Local verification does not establish a cloud-run result.
5. The maintaining repository is [mahoao/particle-plancheck](https://github.com/mahoao/particle-plancheck). Its URL is already recorded in config/release_metadata.json and as repository-code in CITATION.cff. Keep those fields synchronized with any future repository rename.

## Release and citation

After reviewing the first workflow run, create tag v0.1.0 and a GitHub Release. Add the public release date to CITATION.cff. If a DOI is wanted, connect the repository to Zenodo and record the resulting version DOI after archiving; a DOI is optional for a GitHub source repository. Add ORCIDs only when supplied by the authors.

The institution/TPS configuration worksheets are intentionally blank for a receiving center. Publication readiness does not establish target-RayStation GUI execution or clinical validation; use the separate [local validation protocol](tps/local_validation.md).

Official guidance: [adding repository files](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository), [creating GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository), [Zenodo integration](https://help.zenodo.org/docs/github/).
