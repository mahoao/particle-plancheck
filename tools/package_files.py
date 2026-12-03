"""Archive content rules shared by package checking and ZIP creation."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORED_PARTS = {'.git', '.venv', 'venv', '__pycache__', 'output', '.pytest_cache', 'data', 'input_logs', 'private_data', 'restricted_data'}
IGNORED_NAMES = {'.DS_Store', 'PACKAGE_MANIFEST.sha256', 'raw_data.csv'}
ALLOWED_ROOTS = {'scripts', 'tools', 'tests', 'docs', 'config', 'examples',
                 '.github'}
ALLOWED_ROOT_FILES = {'README.md', 'README.zh-CN.md', 'AUTHORS.md', 'AUTHORS.zh-CN.md', 'LICENSING.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md',
    'CITATION.cff', 'CHANGELOG.md', 'CONTRIBUTING.md',
    'VERSION', 'run.py', '.gitignore', 'requirements.txt', 'requirements-lock.txt'}


def package_files(root=ROOT):
    root = Path(root)
    files = []
    for path in root.rglob('*'):
        relative = path.relative_to(root)
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        if path.name in IGNORED_NAMES or path.suffix in {'.pyc', '.zip'}:
            continue
        if path.is_symlink():
            raise ValueError('Symlinks are not included: ' + relative.as_posix())
        if path.is_file():
            files.append(path)
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())
