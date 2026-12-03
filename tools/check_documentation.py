#!/usr/bin/env python3
"""Check both module documentation sets and all local Markdown link targets."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_DOCUMENTS = [
    'README.md', 'README.zh-CN.md', 'AUTHORS.md', 'AUTHORS.zh-CN.md',
    'LICENSE', 'CITATION.cff', 'THIRD_PARTY_NOTICES.md',
    'scripts/raystation/README.md', 'scripts/raystation/README.zh-CN.md',
    'scripts/analysis/README.md', 'scripts/analysis/README.zh-CN.md',
    'scripts/checker_study/README.md', 'scripts/checker_study/README.zh-CN.md',
    'docs/tps/user_guide.md', 'docs/tps/configuration.md',
    'docs/tps/export_format.md', 'docs/tps/local_validation.md',
    'docs/tps/troubleshooting.md', 'examples/tps_exports/README.md',
    'config/tps_local_validation.example.json',
]


def inspect_documentation(root=ROOT):
    root = Path(root).resolve()
    problems = ['Missing module documentation: ' + name for name in REQUIRED_DOCUMENTS
                if not (root / name).is_file()]
    documents = 0
    links = 0
    for path in sorted(root.rglob('*.md')):
        if any(part in {'.git', '.venv', 'venv', 'output', '__pycache__'}
               for part in path.relative_to(root).parts):
            continue
        documents += 1
        for match in re.finditer(r'!?\[[^\]]*\]\(([^)]+)\)', path.read_text(encoding='utf-8-sig')):
            href = match.group(1).strip().strip('<>')
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            links += 1
            destination = (path.parent / unquote(parsed.path)).resolve()
            label = path.relative_to(root).as_posix() + ': ' + href
            if destination != root and root not in destination.parents:
                problems.append('Local link leaves the package: ' + label)
            elif not destination.exists():
                problems.append('Broken local link: ' + label)
    return {'markdown_documents': documents, 'local_links_checked': links, 'problems': problems}


if __name__ == '__main__':
    result = inspect_documentation()
    print('Markdown documents:', result['markdown_documents'])
    print('Local links checked:', result['local_links_checked'])
    for problem in result['problems']:
        print(problem)
    print('Documentation check:', 'FAILED' if result['problems'] else 'PASSED')
    sys.exit(bool(result['problems']))
