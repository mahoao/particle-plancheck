#!/usr/bin/env python3
"""Build a reviewed text/source/synthetic-data ZIP without local outputs or Git history."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __package__:
    from .check_package import content_problems
    from .package_files import ROOT, package_files
else:
    from check_package import content_problems
    from package_files import ROOT, package_files


def build(destination):
    destination = Path(destination).expanduser().resolve()
    if destination.suffix.lower() != '.zip':
        raise ValueError('The archive destination must have a .zip extension.')
    problems = content_problems(ROOT)
    if problems:
        raise ValueError('\n'.join(problems))
    files = package_files(ROOT)
    manifest = ''.join(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' +
                       path.relative_to(ROOT).as_posix() + '\n' for path in files)
    (ROOT / 'PACKAGE_MANIFEST.sha256').write_text(manifest, encoding='utf-8')
    files.append(ROOT / 'PACKAGE_MANIFEST.sha256')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, 'w', compression=ZIP_DEFLATED) as archive:
        for path in files:
            name = 'plancheck_github/' + path.relative_to(ROOT).as_posix()
            info = ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    return len(files), hashlib.sha256(destination.read_bytes()).hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    count, checksum = build(args.output)
    print('Archived files:', count)
    print('SHA256:', checksum)
