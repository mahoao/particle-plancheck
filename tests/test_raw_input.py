"""Check direct raw-data input, record preservation and format validation."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.generate_examples import write_log
from tools.raw_input import RAW_COLUMNS, DETAIL_HEADER, read_raw_data, write_compatible_logs, log_input_folder


def save(path, rows):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle); writer.writerow(RAW_COLUMNS); writer.writerows(rows)


def record(identity, item, value, result='PASS', prompt=''):
    return [identity, '2026-01-01 10:00:00', '25', 'SYNTHETIC_OPERATOR',
            item, value, result, result, prompt]


class RawInputTests(unittest.TestCase):
    def test_values_statuses_and_duplicate_item_rows_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'raw.csv'
            rows = [record('A', 'Plan Name', 'SYNTHETIC', 'WARN', 'quoted, value\nand newline'),
                    record('A', 'Spot Spacing', '1.2', 'FAIL'),
                    record('A', 'Spot Spacing', '1.3', 'PASS')]
            save(source, rows)
            self.assertEqual(write_compatible_logs(source, root / 'logs'), 1)
            with (root / 'logs/raw_log_000001.csv').open(encoding='utf-8-sig', newline='') as handle:
                materialized = list(csv.reader(handle))
            start = materialized.index(DETAIL_HEADER) + 1
            self.assertEqual(materialized[start:], [row[4:] for row in rows])

    def test_every_supplied_log_id_is_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'raw.csv'
            rows = [record(identity, 'Patient ID:', 'SYNTHETIC_SAME') for identity in ['A', 'B']]
            save(source, rows)
            self.assertEqual(write_compatible_logs(source, root / 'logs'), 2)
            self.assertEqual(len(list((root / 'logs').glob('*.csv'))), 2)
            mapping = json.loads((root / 'logs/raw_input_mapping.json').read_text(encoding='utf-8'))
            self.assertEqual(list(mapping.values()), ['A', 'B'])

    def test_raw_file_is_unchanged_and_temporary_files_are_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'raw.csv'; save(source, [record('A', 'Plan Name', 'SYNTHETIC')])
            original = source.read_bytes()
            with log_input_folder(source) as folder:
                self.assertEqual(len(list(folder.glob('*.csv'))), 1)
                materialized = folder
            self.assertEqual(source.read_bytes(), original)
            self.assertFalse(materialized.exists())

    def test_single_tps_file_and_directory_inputs_are_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'synthetic.csv'
            write_log(source, 'INPUT', '2026-01-01 10:00:00')
            original = source.read_bytes()
            with log_input_folder(source) as folder:
                self.assertEqual(next(folder.glob('*.csv')).read_bytes(), original)
            with log_input_folder(root) as folder:
                self.assertEqual(folder, root.resolve())
            self.assertEqual(source.read_bytes(), original)

    def test_invalid_header_or_conflicting_metadata_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'raw.csv'
            source.write_text('unrecognized,columns\na,b\n', encoding='utf-8')
            with self.assertRaises(ValueError): read_raw_data(source)
            a = record('A', 'Plan Name', 'SYNTHETIC')
            b = record('A', 'Setup Beams', 'SYNTHETIC'); b[2] = '30'
            save(source, [a, b])
            with self.assertRaisesRegex(ValueError, 'Inconsistent metadata'): read_raw_data(source)

    def test_log_id_is_not_used_as_a_filesystem_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'raw.csv'
            save(source, [record('../nested/example', 'Plan Name', 'SYNTHETIC')])
            write_compatible_logs(source, root / 'logs')
            self.assertTrue((root / 'logs/raw_log_000001.csv').is_file())
            self.assertFalse((root / 'nested').exists())


if __name__ == '__main__':
    unittest.main()
