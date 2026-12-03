"""Checks that the archive policy does not ship outputs or undeclared data files."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.check_package import content_problems, metadata_pending
from tools.package_files import package_files


class PackageTests(unittest.TestCase):
    def write_publication_metadata(self, root, repository_url=''):
        (root / 'config').mkdir()
        (root / 'docs').mkdir()
        (root / 'config/release_metadata.json').write_text(json.dumps({
            'copyright_holder': 'Synthetic Institution',
            'software_authors': ['Synthetic Author'],
            'license': 'BSD-3-Clause',
            'license_confirmed': True,
            'third_party_provenance_reviewed': True,
            'repository_url': repository_url,
        }), encoding='utf-8')
        (root / 'LICENSE').write_bytes((ROOT / 'LICENSE').read_bytes())
        (root / 'CITATION.cff').write_bytes((ROOT / 'CITATION.cff').read_bytes())
        (root / 'docs/provenance_review.json').write_text('{}', encoding='utf-8')

    def test_initial_upload_does_not_require_an_existing_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_publication_metadata(root)
            self.assertEqual(metadata_pending(root), [])

    def test_a_supplied_repository_url_must_have_the_correct_form(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_publication_metadata(root, 'https://example.org/source')
            self.assertIn('Valid GitHub repository URL', metadata_pending(root))

    def test_utf8_metadata_and_citation_with_a_non_utf8_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_publication_metadata(root)
            metadata_file = root / 'config/release_metadata.json'
            metadata = json.loads(metadata_file.read_text(encoding='utf-8'))
            metadata['copyright_holder_zh'] = '合成测试中心'
            metadata_file.write_text(json.dumps(metadata, ensure_ascii=False), encoding='utf-8')
            citation_file = root / 'CITATION.cff'
            citation_file.write_text(citation_file.read_text(encoding='utf-8') +
                                     '# 合成测试作者\n', encoding='utf-8')
            with patch('pathlib.io.text_encoding',
                       side_effect=lambda encoding, stacklevel=2: encoding or 'cp1252'):
                self.assertEqual(metadata_pending(root), [])

    def test_tps_scripts_have_explicit_attribution_and_license_fields(self):
        scripts = list((ROOT / 'scripts/raystation').glob('*.py'))
        self.assertEqual(len(scripts), 2)
        for path in scripts:
            header = path.read_text(encoding='utf-8-sig').split('"""')[1]
            for field in ['Copyright holder:', 'Software contributors:', 'License status:', 'TPS source revision:']:
                self.assertIn(field, header)

    def test_candidate_content(self):
        self.assertEqual(content_problems(ROOT), [])

    def test_generated_outputs_and_git_history_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'README.md').write_text('Synthetic test', encoding='utf-8')
            for folder in ['output', '.git', '.venv', '__pycache__', 'data', 'input_logs', 'private_data']:
                (root / folder).mkdir(); (root / folder / 'local.txt').write_text('local', encoding='utf-8')
            (root / 'raw_data.csv').write_text('local user input', encoding='utf-8')
            self.assertEqual([p.relative_to(root).as_posix() for p in package_files(root)], ['README.md'])

    def test_undeclared_log_csv_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / 'docs').mkdir()
            (root / 'docs/unreviewed.csv').write_text('Patient Name,Patient ID\nexample,example\n', encoding='utf-8')
            self.assertTrue(any('CSV is outside' in p for p in content_problems(root)))

    def test_metadata_is_explicitly_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / 'config').mkdir()
            (root / 'config/release_metadata.json').write_text(json.dumps({}), encoding='utf-8')
            pending = metadata_pending(root)
            self.assertIn('Final license decision and root LICENSE', pending)
            self.assertIn('Software contributor list', pending)


if __name__ == '__main__':
    unittest.main()
