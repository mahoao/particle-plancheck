#!/usr/bin/env python3
"""Create deterministic, entirely synthetic inputs; no source clinical files are read."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
from itertools import combinations
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CSV_FIELDS = ['case', 'site', 'checker', 'method', 'seconds', 'seeded', 'detected', 'missed', 'missed_item']


def write_log(path, identity, stamp, carbon=False, index=0, lateral=None,
              runtime=20.0):
    """The identity and every displayed value below are invented for testing."""
    spot = 'C_SYNTHETIC' if carbon else 'P_SYNTHETIC'
    lateral = lateral or ('Auto 1.0' if carbon else 'Constant 0.4')
    rows = [
        ('Patient Name:', 'SYNTHETIC ' + identity, 'PASS'),
        ('Patient ID:', 'SYNTHETIC_' + identity, 'PASS'),
        ('Patient Gender:', 'SYNTHETIC', 'PASS'),
        ('Date of Birth:', '1900-01-01', 'PASS'),
        ('Plan Name:', 'Ray_SYNTHETIC_' + identity, 'PASS'),
        ('CT Name:', 'SYNTHETIC_CT', 'PASS'),
        ('CT Date:', '2026-01-01', 'PASS'),
        ('Laser Points', 'SYNTHETIC_POINTS', 'PASS'),
        ('PV Points', 'SYNTHETIC_PV', 'WARN' if index % 4 == 0 else 'PASS'),
        ('PV Points Name', 'SYNTHETIC_NAME', 'WARN'),
        ('CT-Stopping Power Ratio', 'SYNTHETIC_IMAGING_SYSTEM', 'WARN' if index % 5 == 0 else 'PASS'),
        ('Patient Position', 'HFS', 'PASS'),
        ('BeamSet Name:', 'SYNTHETIC_BEAMSET_' + identity, 'PASS'),
        ('Modality:', 'Carbon' if carbon else 'Protons', 'PASS'),
        ('Dose Grid(mm)', '2.0', 'PASS'),
        ('Gating', 'ANZAI' if index % 3 == 0 else 'None', 'PASS'),
        ('Target ROI', 'SYNTHETIC_TARGET', 'PASS'),
        ('Prescribed Dose(Gy(RBE))', '60', 'PASS'),
        ('Number of Fractions', '20', 'PASS'),
        ('Dose per Fraction(Gy(RBE))', '3', 'PASS'),
        ('Setup Beams', 'SYNTHETIC_SETUP', 'FAIL' if index % 7 == 0 else 'PASS'),
        ('RO Density Uncertainty (%)', '3', 'PASS'),
        ('RO Position Uncertainty (cm)', '0.3', 'WARN'),
        ('Robust Optimization ROI Check', 'SYNTHETIC_TARGET', 'WARN'),
        ('Gantry angle(deg)', '0', 'PASS'),
        ('Beam Name:', 'SYNTHETIC_BEAM_01', 'PASS'),
        ('Beamtime', '1.5', 'PASS'),
        ('Range Shifter (by gantry match)', 'SYNTHETIC_RS' if index % 2 else 'None', 'PASS'),
        ('Air Gap Min (cm)', '5', 'PASS'),
        ('Snout Position (cm)', '40', 'PASS'),
        ('Couch Rotation Angle (deg)', '0', 'PASS'),
        ('Spot Tune ID:', spot, 'PASS'),
        ('Spot Pattern', 'SYNTHETIC_PATTERN', 'PASS'),
        ('Energy Layer Spacing', 'SYNTHETIC_SPACING', 'PASS'),
        ('Spot Spacing', 'SYNTHETIC_SPACING', 'WARN' if index % 6 == 0 else 'PASS'),
        ('Target margins Lateral', lateral, 'PASS'),
        ('Min spot (10^6 NP/fx)', '1.0', 'PASS'),
    ]
    passed = sum(status == 'PASS' for _, _, status in rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerows([
            ('OperatorID', 'SYNTHETIC_OPERATOR'), ('ExportTime', stamp),
            ('ExecutionTimeSeconds', '' if runtime is None else str(runtime)),
            ('TotalItems', len(rows)), ('Passed', passed), ('Failed', len(rows) - passed),
            ('PassRate', '{:.2f}%'.format(100 * passed / len(rows))),
            ('FailRate', '{:.2f}%'.format(100 * (len(rows) - passed) / len(rows))),
            (), ('Item', 'Value', 'AutoResult', 'Result', 'Prompt'),
        ])
        writer.writerows((item, value, status, status, 'SYNTHETIC EXAMPLE ONLY')
                         for item, value, status in rows)


def generate_raw_data(path):
    if __package__:
        from .raw_input import RAW_COLUMNS, DETAIL_HEADER
    else:
        from raw_input import RAW_COLUMNS, DETAIL_HEADER
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=RAW_COLUMNS)
        writer.writeheader()
        with tempfile.TemporaryDirectory(prefix='plancheck_example_') as temporary:
            sample = Path(temporary) / 'example.csv'
            for i in range(12):
                stamp = (datetime(2026, 1, 5, 10) + timedelta(days=7 * i)).strftime('%Y-%m-%d %H:%M:%S')
                write_log(sample, 'CASE_%02d' % i, stamp, carbon=bool(i % 2), index=i, runtime=20 + i)
                with sample.open(encoding='utf-8-sig', newline='') as source:
                    rows = list(csv.reader(source))
                start = rows.index(DETAIL_HEADER) + 1
                for row in rows[start:]:
                    writer.writerow(dict(zip(RAW_COLUMNS, ['SYNTHETIC_LOG_%02d' % i,
                        stamp, str(20 + i), 'SYNTHETIC_OPERATOR', *row])))


def balanced_schedule():
    missing = [0, 1, 2, 3, 0, 1, 2, 3]
    target = [3, 3, 3, 3, 4]

    def search(i, counts, chosen):
        if i == len(missing):
            return chosen if counts == target else None
        available = [j for j in range(5) if j != missing[i]]
        for pair in combinations(available, 2):
            next_counts = [counts[j] + (j in pair) for j in range(5)]
            if any(next_counts[j] > target[j] for j in range(5)):
                continue
            result = search(i + 1, next_counts, chosen + [(available, pair)])
            if result is not None:
                return result
        return None

    result = search(0, [0] * 5, [])
    if result is None:
        raise RuntimeError('Synthetic schedule construction failed')
    return result


def generate_checker(path):
    seeded = [3, 2, 4, 3, 2, 3, 4, 2]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for i, (available, manual) in enumerate(balanced_schedule()):
            for j in available:
                tool = j not in manual
                seconds = (145 if tool else 330) + 17 * i + 9 * j + ((i + j * 3) % 7) * 4
                missed = int((i + j) % (11 if tool else 4) == 0)
                writer.writerow(dict(case='C%02d' % (i + 1), site='SYNTHETIC_SITE',
                    checker='Checker%02d' % (j + 1), method='Tool-assisted' if tool else 'Manual',
                    seconds=seconds, seeded=seeded[i], detected=seeded[i] - missed,
                    missed=missed, missed_item='Synthetic rule example' if missed else 'None'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT / 'examples')
    args = p.parse_args()
    out = args.output.expanduser().resolve()
    generate_raw_data(out / 'synthetic_raw_data.csv')
    generate_checker(out / 'synthetic_checker_reviews.csv')
    print('Synthetic inputs written; none are clinical observations.')


if __name__ == '__main__':
    main()
