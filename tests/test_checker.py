"""Numerical/design checks on fabricated review records, not on the clinical workbook."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/checker_study'))
from tools.generate_examples import generate_checker
import analyze_checker as analysis


class CheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / 'scripts/checker_study/study_config.json').read_text(encoding='utf-8'))
        cls.data, cls.provenance = analysis.read_reviews(ROOT / 'examples/synthetic_checker_reviews.csv', cls.config)

    def test_synthetic_design(self):
        design = analysis.validate_design(self.data, self.config)
        self.assertEqual((design['reviews'], design['cases'], design['checkers'], design['distinct_seeded_errors']),
                         (32, 8, 5, 23))
        self.assertEqual(self.data.groupby('tool').seeded.sum().tolist(), [46, 46])

    def test_balanced_fixed_effect_contrast_matches_raw_means(self):
        result, _ = analysis.analyze(self.data, analysis.validate_design(self.data, self.config))
        means = self.data.groupby('tool').seconds.mean()
        self.assertAlmostEqual(result['models']['seconds']['estimate'], means[1] - means[0], places=8)
        self.assertEqual(result['models']['seconds']['covariance'], 'HC3')
        self.assertTrue(result['models']['seconds']['use_t'])

    def test_changed_observation_changes_time_estimate(self):
        changed = self.data.copy(deep=True)
        original, _ = analysis.analyze(changed, analysis.validate_design(changed, self.config))
        i = changed.index[changed.tool.eq(1)][0]
        changed.loc[i, 'seconds'] += 60
        changed.loc[i, 'minutes'] = changed.loc[i, 'seconds'] / 60
        result, _ = analysis.analyze(changed, analysis.validate_design(changed, self.config))
        self.assertAlmostEqual(result['models']['seconds']['estimate'] - original['models']['seconds']['estimate'],
                               60 / 16, places=8)

    def test_repeated_checker_case_is_rejected(self):
        changed = self.data.copy(deep=True)
        group = changed.index[changed.case.eq('C01')]
        changed.loc[group[1], 'checker'] = changed.loc[group[0], 'checker']
        with self.assertRaisesRegex(ValueError, 'same case'):
            analysis.validate_design(changed, self.config)

    def test_inconsistent_detection_and_zero_duration_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'reviews.csv'; generate_checker(p)
            with p.open(encoding='utf-8-sig', newline='') as handle:
                reader = csv.DictReader(handle); fields = reader.fieldnames; records = list(reader)
            for field, value in [('detected', '99'), ('seconds', '0')]:
                bad = [dict(r) for r in records]; bad[0][field] = value
                with p.open('w', encoding='utf-8', newline='') as handle:
                    writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(bad)
                with self.assertRaises(ValueError):
                    analysis.read_reviews(p, self.config)

    def test_input_file_is_not_changed(self):
        p = ROOT / 'examples/synthetic_checker_reviews.csv'
        original = p.read_bytes()
        analysis.read_reviews(p, self.config)
        self.assertEqual(p.read_bytes(), original)

    def test_csv_and_inherited_xlsx_inputs_produce_same_model(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic_reviews.xlsx'
            workbook = Workbook(); sheet = workbook.active
            sheet.title = self.config['sheet_name']
            sheet.append(['病例', 'checker', '审核方式', 'time', 'seeded', 'detected', 'missed', 'item'])
            for row in self.data.itertuples():
                sheet.append([row.case + ' ' + row.site, row.checker, row.method,
                              row.seconds, row.seeded, row.detected, row.missed, row.missed_item])
            workbook.save(path); workbook.close()
            frame, _ = analysis.read_reviews(path, self.config, 'seconds')
            a, _ = analysis.analyze(self.data, analysis.validate_design(self.data, self.config))
            b, _ = analysis.analyze(frame, analysis.validate_design(frame, self.config))
            self.assertAlmostEqual(a['models']['seconds']['estimate'], b['models']['seconds']['estimate'], places=10)
            self.assertEqual(a['overall']['Manual']['detected'], b['overall']['Manual']['detected'])


if __name__ == '__main__':
    unittest.main()
