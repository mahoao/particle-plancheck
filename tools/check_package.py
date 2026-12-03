#!/usr/bin/env python3
"""Inspect repository contents and report publication-metadata readiness separately."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import re
import sys

if __package__:
    from .package_files import ROOT, ALLOWED_ROOTS, ALLOWED_ROOT_FILES, package_files
else:
    from package_files import ROOT, ALLOWED_ROOTS, ALLOWED_ROOT_FILES, package_files


def content_problems(root=ROOT):
    root = Path(root)
    problems = []
    try:
        files = package_files(root)
    except ValueError as exc:
        return [str(exc)]
    forbidden_suffixes = {'.xlsx', '.xls', '.docx', '.pdf', '.dcm', '.dicom', '.pkl', '.pem', '.key'}
    for path in files:
        relative = path.relative_to(root)
        name = relative.as_posix()
        if (len(relative.parts) == 1 and name not in ALLOWED_ROOT_FILES) or (
                len(relative.parts) > 1 and relative.parts[0] not in ALLOWED_ROOTS):
            problems.append('Unexpected packaged location: ' + name)
        if path.suffix.lower() in forbidden_suffixes:
            problems.append('Unexpected data/binary type: ' + name)
            continue
        try:
            text = path.read_text(encoding='utf-8-sig')
        except UnicodeError:
            problems.append('Non-text file requires explicit review: ' + name)
            continue
        if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', text):
            problems.append('Private-key pattern: ' + name)
        if re.search(r'gh[pousr]_[A-Za-z0-9]{30,}', text):
            problems.append('Credential pattern: ' + name)
        # The source may discuss generic paths, but shipped copies must not name a local home.
        if re.search(r'/(?:Users|home)/[A-Za-z0-9_.-]+/', text):
            problems.append('Local home-path literal: ' + name)
        if path.suffix.lower() == '.csv':
            if name == 'docs/rule_inventory.csv':
                continue
            if name == 'examples/synthetic_checker_reviews.csv':
                rows = list(csv.DictReader(text.splitlines()))
                if not rows or any(row.get('site') != 'SYNTHETIC_SITE' for row in rows):
                    problems.append('Unexpected checker example records: ' + name)
            elif name in {'examples/tps_exports/automatic_example.csv', 'examples/tps_exports/confirmed_example.csv'}:
                rows = list(csv.reader(io.StringIO(text)))
                ids = [row[1] for row in rows if len(row) > 1 and row[0].rstrip(':') == 'Patient ID']
                names = [row[1] for row in rows if len(row) > 1 and row[0].rstrip(':') == 'Patient Name']
                if not ids or not names or any(not x.startswith('SYNTHETIC_') for x in ids) or any(
                        not x.startswith('SYNTHETIC ') for x in names):
                    problems.append('Unexpected TPS export example identity: ' + name)
            elif name == 'examples/synthetic_raw_data.csv':
                rows = list(csv.DictReader(text.splitlines()))
                logs = {}
                for row in rows:
                    identity = row.get('log_id', '')
                    if not identity.startswith('SYNTHETIC_LOG_'):
                        problems.append('Unexpected raw-data example identifier: ' + name)
                        break
                    logs.setdefault(identity, []).append(row)
                if not logs:
                    problems.append('Empty raw-data example: ' + name)
                for values in logs.values():
                    ids = [row.get('value', '') for row in values if row.get('item', '').rstrip(':') == 'Patient ID']
                    names = [row.get('value', '') for row in values if row.get('item', '').rstrip(':') == 'Patient Name']
                    if not ids or not names or any(not x.startswith('SYNTHETIC_') for x in ids) or any(
                            not x.startswith('SYNTHETIC ') for x in names):
                        problems.append('Unexpected raw-data example identity: ' + name)
                        break
            else:
                problems.append('CSV is outside the declared synthetic/inventory set: ' + name)
    if __package__:
        from .check_documentation import inspect_documentation
    else:
        from check_documentation import inspect_documentation
    problems.extend(inspect_documentation(root)['problems'])
    return problems


def metadata_pending(root=ROOT):
    root = Path(root)
    metadata = json.loads((root / 'config/release_metadata.json').read_text(encoding='utf-8'))
    pending = []
    holder = metadata.get('copyright_holder', '')
    if not holder or 'CONFIRMED' in holder or 'PLACEHOLDER' in holder:
        pending.append('Institutional copyright holder')
    if not metadata.get('software_authors'):
        pending.append('Software contributor list')
    license_file = root / 'LICENSE'
    if (not metadata.get('license_confirmed') or not metadata.get('license') or
            not license_file.is_file() or not license_file.read_text(encoding='utf-8').strip()):
        pending.append('Final license decision and root LICENSE')
    if (not metadata.get('third_party_provenance_reviewed') or
            not (root / 'docs/provenance_review.json').is_file()):
        pending.append('Third-party source provenance review')
    repository_url = metadata.get('repository_url', '')
    if repository_url and not re.fullmatch(r'https://github\.com/[^/\s]+/[^/\s]+/?', repository_url):
        pending.append('Valid GitHub repository URL')
    cff = root / 'CITATION.cff'
    if not cff.is_file() or re.search('PLACEHOLDER|TO BE CONFIRMED', cff.read_text(encoding='utf-8')):
        pending.append('Completed CITATION.cff')
    return pending


def post_creation_tasks(root=ROOT):
    metadata = json.loads((Path(root) / 'config/release_metadata.json').read_text(encoding='utf-8'))
    tasks = []
    if not metadata.get('repository_url'):
        tasks.append('After repository creation, record its URL in release metadata and CITATION.cff.')
    if not metadata.get('version_doi'):
        tasks.append('Optional: add a version DOI if a software archive is created.')
    return tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--for-publication', action='store_true')
    args = parser.parse_args()
    problems = content_problems()
    pending = metadata_pending()
    print(json.dumps({'content_check_passed': not problems, 'content_problems': problems,
                      'publication_metadata_pending': pending,
                      'post_creation_tasks': post_creation_tasks()}, indent=2))
    if problems:
        return 1
    return 2 if args.for_publication and pending else 0


if __name__ == '__main__':
    sys.exit(main())
