"""Exercise pure helpers extracted from TPS source without importing connect or .NET."""
import csv
import io
from pathlib import Path
import re
import textwrap
from types import MethodType, SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/raystation/self check test11.7.py'


def helper(name, path=SOURCE):
    source = path.read_text(encoding='utf-8-sig')
    match = re.search(r'^    def ' + re.escape(name) + r'\(', source, re.M)
    if not match:
        raise AssertionError('TPS helper not found: ' + name)
    following = re.search(r'^    def |^def |^class ', source[match.end():], re.M)
    end = match.end() + following.start() if following else len(source)
    namespace = {'unicode': str, 'basestring': str}
    exec(compile(textwrap.dedent(source[match.start():end]), '<TPS helper ' + name + '>', 'exec'), namespace)
    return namespace[name]


class Control:
    def __init__(self, row, column, text='', checkbox=False, checked=False):
        self.row, self.column, self.Text = row, column, text
        self.Checked = checked
        self.checkbox = checkbox

    def GetType(self):
        return SimpleNamespace(Name='CheckBox' if self.checkbox else 'Label')


class Panel:
    def __init__(self, controls):
        self.Controls = controls

    def GetPositionFromControl(self, control):
        return SimpleNamespace(Row=control.row, Column=control.column)


def example_window():
    values = ['Plan Name', 'SYNTHETIC_PLAN', '⚠', '', '', 'Synthetic review prompt']
    controls = [Control(1, i, text=value, checkbox=i in [3, 4], checked=i == 3)
                for i, value in enumerate(values)]
    window = SimpleNamespace(patientInfoPanel=Panel(controls))
    window._status_from_icon_text = MethodType(helper('_status_from_icon_text'), window)
    window._auto_from_status_icon = MethodType(helper('_auto_from_status_icon'), window)
    return window


class TPSHelperTests(unittest.TestCase):
    def test_status_icon_mapping(self):
        function = helper('_status_from_icon_text')
        for icon, expected in [('✔', 'PASS'), ('✓', 'PASS'), ('✖', 'FAIL'), ('⚠', 'WARN'), ('', '')]:
            with self.subTest(icon=icon):
                self.assertEqual(function(None, icon), expected)

    def test_automatic_collector_preserves_warn_in_both_status_fields(self):
        records = helper('_collect_auto_records')(example_window())
        self.assertEqual(records, [('Plan Name', 'SYNTHETIC_PLAN', 'WARN', 'WARN', 'Synthetic review prompt')])

    def test_confirmed_collector_preserves_auto_status_and_manual_decision(self):
        records = helper('_collect_final_records')(example_window())
        self.assertEqual(records, [('Plan Name', 'SYNTHETIC_PLAN', 'WARN', 'PASS', 'Synthetic review prompt')])

    def test_print_requires_decisions_and_allows_a_fail(self):
        pending = (SimpleNamespace(Checked=False), SimpleNamespace(Checked=False))
        failed = (SimpleNamespace(Checked=False), SimpleNamespace(Checked=True))
        window = SimpleNamespace(_manualCheckPairs=[failed, pending], printButton=SimpleNamespace(Enabled=None))
        function = helper('updatePrintButtonState')
        function(window)
        self.assertFalse(window.printButton.Enabled)
        pending[0].Checked = True
        function(window)
        self.assertTrue(window.printButton.Enabled)

    def test_automatic_summary_counts_warn_as_nonpass(self):
        with (ROOT / 'examples/tps_exports/automatic_example.csv').open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.reader(handle))
        start = rows.index(['Item', 'Value', 'AutoResult', 'Result', 'Prompt']) + 1
        count, passed, nonpass, pass_rate, fail_rate = helper('_compute_summary')(None, rows[start:])
        self.assertEqual((count, passed, nonpass), (6, 2, 4))
        self.assertAlmostEqual(pass_rate, 2 / 6)
        self.assertAlmostEqual(fail_rate, 4 / 6)

    def test_tps_csv_escaping_round_trip(self):
        values = ['plain', 'comma,value', 'quote"value', 'line one\nline two']
        for path in sorted((ROOT / 'scripts/raystation').glob('*.py')):
            with self.subTest(source=path.name):
                escape = helper('_csv_escape', path)
                text = ','.join(escape(None, value) for value in values)
                self.assertEqual(next(csv.reader(io.StringIO(text))), values)


if __name__ == '__main__':
    unittest.main()
