"""Metric behavior checks for raw item-level evaluations."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/analysis'))
from plancheck_item_filters import should_exclude_record_from_paad
import overall_pass_warn_fail_summary as pooled
import run_other_plancheck_analyses as runner


class AnalysisTests(unittest.TestCase):
    def test_child_output_is_utf8_with_a_non_utf8_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'unicode_output.py').write_text("print('合成输出')\n", encoding='utf-8')
            with patch.object(runner, 'SCRIPT_DIR', str(folder)), \
                    patch('locale.getencoding', return_value='cp1252'):
                result = runner.run_script('unicode_output.py')
            self.assertEqual(result['status'], 'OK')
            self.assertEqual(result['message'], '合成输出')

    def test_paad_denominator_and_status_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.csv'
            rows = [[], ['Item', 'Value', 'AutoResult', 'Result', 'Prompt'],
                    ['Plan Name', 'SYNTHETIC', 'PASS', 'PASS', ''],
                    ['Setup Beams', 'SYNTHETIC', 'WARN', 'WARN', ''],
                    ['Spot Spacing', 'SYNTHETIC', 'FAIL', 'FAIL', ''],
                    ['Range Shifter (by gantry match)', 'None', 'WARN', 'WARN', ''],
                    ['Patient Name', 'SYNTHETIC', 'WARN', 'WARN', ''],
                    ['PV Points Name', 'SYNTHETIC', 'FAIL', 'FAIL', '']]
            with path.open('w', encoding='utf-8-sig', newline='') as handle:
                csv.writer(handle).writerows(rows)
            parsed = pooled.parse_eligible_rows(str(path))
            valid = [row for row in parsed if row['result'] in pooled.PRIMARY_RESULTS]
            self.assertEqual([row['result'] for row in valid], ['PASS', 'WARN', 'FAIL'])
            self.assertEqual(pooled.pct(2, len(valid)), 66.6667)

    def test_range_shifter_applicability_is_item_specific(self):
        self.assertTrue(should_exclude_record_from_paad('Range Shifter (by gantry match)', 'None'))
        self.assertFalse(should_exclude_record_from_paad('Spot Spacing', 'SYNTHETIC'))
        self.assertFalse(should_exclude_record_from_paad('Range Shifter (by gantry match)', 'SYNTHETIC_RS'))

    def test_unmapped_item_behavior(self):
        self.assertFalse(should_exclude_record_from_paad('Unmapped synthetic item', 'value'))


if __name__ == '__main__':
    unittest.main()
