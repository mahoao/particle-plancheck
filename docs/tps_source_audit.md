# TPS source audit

The package contains self check test11.6.py and self check test11.7.py in scripts/raystation/, with independent English/Chinese READMEs and detailed TPS guides.

## Attribution

Both headers identify copyright-holder, contributor, license-status and TPS-revision fields. Both headers record Research and Development Center, Shanghai Proton and Heavy Ion Center as the copyright holder and Ying Xing, Shuran Yang, Yinxiangzi Sheng as software authors in the supplied order; see [AUTHORS.md](../AUTHORS.md). Both revisions are covered by the active [BSD 3-Clause License](../LICENSE). Source fingerprints identify the input copies and documented changes.

## Source adjustments

The header records the English copyright-holder wording and author names, BSD-3-Clause licensing and the public package version. The only runtime-body adjustment relative to the source copies is the _csv_escape condition: a field containing a double quote is now enclosed in quotes as well as escaping the embedded quotes. This fixes a quote-only field that previously did not survive CSV round-trip correctly. All other runtime-body bytes, including the clinical checking rules, are unchanged. Tests exercise the escaping with punctuation and newlines.

## Static source inspection

On 2026-12-03, 845 string literals in the 11.6 source and 864 in the 11.7 source were inspected with no unevaluated string tokens. No matches were found for literal user-home paths, Windows absolute paths, network-share paths, email addresses, URLs, IPv4 addresses, 11-to-18-digit numeric identifiers or private-key headers. The package examples are invented records.

These are bounded static checks. Institutional rule constants, room names and machine identifier mappings remain available for functional review and require local adaptation. The checks do not certify that every institutional detail is approved for disclosure.

## Runtime outputs

The GUI reads patient name, ID, gender and birth date from the active TPS object. Exported rows retain these fields and plan/beam-set context. Automatic filenames include patient ID; confirmed filenames can include operator and patient IDs. Filename character sanitization does not anonymize identifiers. No anonymous-export mode is implemented.

[The full export guide](tps/export_format.md) describes fields, paths, status meanings and summary arithmetic. [The local verification protocol](tps/local_validation.md) is separate from these static checks and from the offline source-helper tests.
