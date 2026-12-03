#!/usr/bin/env python3
"""Portable entry points for the inherited scripts and synthetic demonstrations."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def execute(script, *arguments, env=None):
    environment = os.environ.copy()
    environment.setdefault('MPLBACKEND', 'Agg')
    environment.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'plancheck_matplotlib'))
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    environment['PYTHONUTF8'] = '1'
    if env:
        environment.update(env)
    subprocess.run([sys.executable, str(ROOT / script), *map(str, arguments)],
                   cwd=ROOT, env=environment, check=True)


def fresh_output(path):
    path = path.expanduser().resolve()
    if path.exists() and any(path.iterdir()):
        raise ValueError('Choose an empty output directory; existing files are not removed.')
    path.mkdir(parents=True, exist_ok=True)
    return path


def analyze_logs(source, output):
    from tools.raw_input import log_input_folder
    with log_input_folder(source) as folder:
        execute('scripts/analysis/run_other_plancheck_analyses.py', env={
            'PLANCHECK_LOG_FOLDER': str(folder), 'PLANCHECK_OUTPUT_FOLDER': str(output),
        })
        mapping = folder / 'raw_input_mapping.json'
        if mapping.is_file():
            (output / mapping.name).write_bytes(mapping.read_bytes())


def checker(source, output, config, analysis_date, report=False, numeric_time_unit=None):
    arguments = ['--input', source.expanduser().resolve(), '--output', output,
                 '--config', config.expanduser().resolve(), '--analysis-date', analysis_date]
    if not report:
        arguments.append('--skip-report')
    if numeric_time_unit:
        arguments.extend(['--numeric-time-unit', numeric_time_unit])
    execute('scripts/checker_study/analyze_checker.py', *arguments)


def main():
    from datetime import date
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    demo = commands.add_parser('demo', help='Run both analyses using invented examples only')
    demo.add_argument('--output', type=Path, default=ROOT / 'output/demo')
    logs = commands.add_parser('analyze-logs', help='Analyze a supplied raw-data CSV or TPS log folder directly')
    logs.add_argument('--input', type=Path, required=True, help='Raw-data CSV, individual TPS CSV log, or folder of TPS CSV logs')
    logs.add_argument('--output', type=Path, required=True)
    check = commands.add_parser('checker', help='Analyze explicitly supplied review records')
    check.add_argument('--input', type=Path, required=True)
    check.add_argument('--output', type=Path, required=True)
    check.add_argument('--config', type=Path, default=ROOT / 'scripts/checker_study/study_config.json')
    check.add_argument('--analysis-date', default=date.today().isoformat())
    check.add_argument('--report', action='store_true', help='Also generate the inherited Word report')
    check.add_argument('--numeric-time-unit', choices=['seconds', 'excel-days'])
    commands.add_parser('check-package', help='Check packaged content using only the standard library')
    args = parser.parse_args()
    if args.command == 'check-package':
        execute('tools/check_package.py')
        return
    output = fresh_output(args.output)
    if args.command == 'analyze-logs':
        analyze_logs(args.input, output)
    elif args.command == 'checker':
        checker(args.input, output, args.config, args.analysis_date, args.report, args.numeric_time_unit)
    else:
        from tools.generate_examples import generate_raw_data, generate_checker
        inputs = output / 'inputs'
        generate_raw_data(inputs / 'raw_data.csv')
        generate_checker(inputs / 'reviews.csv')
        analyze_logs(inputs / 'raw_data.csv', output / 'log_analysis')
        checker(inputs / 'reviews.csv', output / 'checker_analysis',
                ROOT / 'scripts/checker_study/study_config.json', '2026-12-01')
        print('DEMONSTRATION ONLY: all inputs and results are synthetic.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc
