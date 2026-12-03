#!/usr/bin/env python3
"""Analyze explicitly supplied XLSX or canonical CSV checker-study records.

Time model: seconds ~ tool + C(case) + C(checker), OLS with HC3 and use_t=True.
Sensitivity model: log(seconds) with the same terms and inference.
Seeded-error detection and checker/case summaries are descriptive.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, time, timedelta
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import tempfile

os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'checker_analysis_mpl'))

try:
    import numpy as np
    import pandas as pd
    from openpyxl import load_workbook
    import statsmodels.formula.api as smf
except ImportError as exc:
    raise SystemExit(f'Missing dependency: {exc}. Run: python -m pip install -r requirements.txt') from exc

HERE = Path(__file__).resolve().parent
METHODS = {0: 'Manual', 1: 'Tool-assisted'}
METHOD_MAP = {'手动': 0, '人工': 0, '人工审核': 0, 'manual': 0,
              '自动辅助': 1, '工具辅助': 1, 'tool-assisted': 1, 'tool assisted': 1}
NONE_LABELS = {'', '—', '–', '-', 'none', '无'}


def write_json(path, value):
    def convert(x):
        if isinstance(x, np.generic):
            return x.item()
        raise TypeError(type(x).__name__)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               default=convert, allow_nan=False) + '\n', encoding='utf-8')


def integer(value, label):
    if isinstance(value, bool):
        raise ValueError(f'{label}: boolean is not an integer count')
    try:
        x = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'{label}: missing or invalid count {value!r}') from exc
    if not math.isfinite(x) or x < 0 or not x.is_integer():
        raise ValueError(f'{label}: expected a non-negative integer, got {value!r}')
    return int(x)


def duration_seconds(value, numeric_unit=None):
    """Excel timedelta/time or an explicit mm:ss/hh:mm:ss string; no guessed units."""
    if isinstance(value, timedelta):
        seconds = value.total_seconds()
    elif isinstance(value, time):
        seconds = value.hour*3600 + value.minute*60 + value.second + value.microsecond/1e6
    elif isinstance(value, str):
        parts = value.strip().split(':')
        if len(parts) not in [2, 3]:
            raise ValueError('text duration must use mm:ss or hh:mm:ss')
        try:
            numbers = [float(x) for x in parts]
        except ValueError as exc:
            raise ValueError('invalid time string') from exc
        if any(x < 0 or not math.isfinite(x) for x in numbers) or numbers[-1] >= 60:
            raise ValueError('invalid time component')
        if len(numbers) == 3 and numbers[-2] >= 60:
            raise ValueError('minutes in hh:mm:ss must be below 60')
        seconds = sum(x * 60**i for i, x in enumerate(reversed(numbers)))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if numeric_unit not in ['seconds', 'excel-days']:
            raise ValueError('numeric duration needs --numeric-time-unit seconds or excel-days')
        seconds = float(value) * (86400 if numeric_unit == 'excel-days' else 1)
    else:
        raise ValueError('missing/unsupported duration; recalculate and save Excel formulas first')
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError('review time must be finite and positive')
    return float(seconds)


def read_reviews_csv(source, config):
    """Canonical public interchange format; the seconds column has an explicit unit."""
    columns = ['case', 'site', 'checker', 'method', 'seconds', 'seeded',
               'detected', 'missed', 'missed_item']
    records = []
    with source.open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError('CSV header must be: ' + ','.join(columns))
        for row_number, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f'Row {row_number}: incorrect CSV field count')
            case = row['case'].strip()
            checker = row['checker'].strip()
            site = row['site'].strip()
            method = row['method'].strip().lower()
            if not re.fullmatch(r'C\d+', case) or not re.fullmatch(r'Checker\d+', checker):
                raise ValueError(f'Row {row_number}: invalid case/checker identifier')
            if not site or method not in METHOD_MAP:
                raise ValueError(f'Row {row_number}: missing site or unknown review method')
            seconds = duration_seconds(float(row['seconds']), 'seconds')
            seeded = integer(row['seeded'], 'seeded errors')
            detected = integer(row['detected'], 'detected errors')
            missed = integer(row['missed'], 'missed errors')
            if seeded < 1 or detected > seeded or missed != seeded - detected:
                raise ValueError(f'Row {row_number}: seeded/detected/missed counts do not reconcile')
            missing_item = row['missed_item'].strip().lower() in NONE_LABELS
            if (missed == 0) != missing_item:
                raise ValueError(f'Row {row_number}: missed count and missed-item label disagree')
            tool = METHOD_MAP[method]
            records.append(dict(source_row=row_number, case=case, case_label=case + ' ' + site,
                site=config.get('site_translations', {}).get(site, site), checker=checker,
                method=METHODS[tool], tool=tool, seconds=seconds, minutes=seconds / 60,
                seeded=seeded, detected=detected, missed=missed,
                missed_item='None' if missing_item else row['missed_item'].strip()))
    if not records:
        raise ValueError('No review records were found')
    frame = pd.DataFrame(records)
    provenance = {'file_name': source.name, 'format': 'canonical CSV; seconds',
        'header_row': 1, 'first_record_row': int(frame.source_row.min()),
        'last_record_row': int(frame.source_row.max()),
        'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
    return frame, provenance


def read_reviews(source, config, numeric_unit=None):
    if source.suffix.lower() == '.csv':
        return read_reviews_csv(source, config)
    wb = load_workbook(source, read_only=True, data_only=True)
    sheet = config['sheet_name']
    if sheet not in wb.sheetnames:
        raise ValueError(f'Sheet {sheet!r} not found')
    ws = wb[sheet]
    header_row = None
    records = []
    for row_number, row in enumerate(ws.iter_rows(values_only=True), 1):
        cells = list(row[:8]) + [None] * max(0, 8-len(row))
        if header_row is None:
            first = [str(x or '').strip().lower() for x in cells[:3]]
            if first == ['病例', 'checker', '审核方式']:
                header_row = row_number
            continue
        if not any(x is not None and str(x).strip() for x in cells):
            continue
        label, checker, method, duration, seeded, detected, missed, item = cells
        match = re.fullmatch(r'(C\d+)\s+(.+)', str(label or '').strip())
        if not match:
            raise ValueError(f'Row {row_number}: invalid case label {label!r}; expected C01 + site')
        case, site_cn = match.groups()
        checker = str(checker or '').strip()
        if not re.fullmatch(r'Checker\d+', checker):
            raise ValueError(f'Row {row_number}: invalid checker ID {checker!r}')
        method_key = str(method or '').strip().lower()
        if method_key not in METHOD_MAP:
            raise ValueError(f'Row {row_number}: unknown review method {method!r}')
        tool = METHOD_MAP[method_key]
        try:
            seconds = duration_seconds(duration, numeric_unit)
            seeded = integer(seeded, 'seeded errors')
            detected = integer(detected, 'detected errors')
            missed = integer(missed, 'missed errors')
        except ValueError as exc:
            raise ValueError(f'Row {row_number}: {exc}') from exc
        if seeded < 1 or detected > seeded or missed != seeded-detected:
            raise ValueError(f'Row {row_number}: seeded/detected/missed counts do not reconcile')
        missing_item = str(item or '').strip().lower() in NONE_LABELS
        if (missed == 0) != missing_item:
            raise ValueError(f'Row {row_number}: missed count and missed-item label disagree')
        records.append(dict(source_row=row_number, case=case, case_label=str(label).strip(),
                            site=config['site_translations'].get(site_cn, site_cn), checker=checker,
                            method=METHODS[tool], tool=tool, seconds=seconds,
                            minutes=seconds/60, seeded=seeded, detected=detected, missed=missed,
                            missed_item='None' if missing_item else str(item).strip()))
    wb.close()
    if header_row is None or not records:
        raise ValueError('Review detail header/records not found')
    frame = pd.DataFrame(records)
    provenance = {'file_name': source.name, 'sheet': sheet, 'header_row': header_row,
                  'first_record_row': int(frame.source_row.min()),
                  'last_record_row': int(frame.source_row.max()),
                  'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
    return frame, provenance


def validate_design(d, config):
    observed = {'reviews': len(d), 'cases': d.case.nunique(), 'checkers': d.checker.nunique()}
    for field in ['reviews', 'cases', 'checkers']:
        expected = config['expected_'+field]
        if observed[field] != expected:
            raise ValueError(f'Study design: {field}={observed[field]}, expected {expected}')
    if d.duplicated(['case', 'checker']).any():
        raise ValueError('A checker reviewed the same case more than once; the model/design must be reconsidered')
    if d.groupby('case').seeded.nunique().ne(1).any() or d.groupby('case').site.nunique().ne(1).any():
        raise ValueError('Seeded error count/site must be identical within each case')
    reps = int(config['reviews_per_case_per_method'])
    cells = pd.crosstab(d.case, d.tool).reindex(columns=[0,1], fill_value=0)
    if not cells.eq(reps).all().all():
        raise ValueError(f'Each case must have {reps} reviews under each method')
    balance = pd.crosstab(d.checker, d.tool).reindex(columns=[0,1], fill_value=0)
    if not balance[0].eq(balance[1]).all():
        raise ValueError('Review-method assignments are not balanced within checker')
    seeded = int(d.groupby('case').seeded.first().sum())
    if seeded != config['expected_distinct_seeded_errors']:
        raise ValueError(f'Distinct seeded error count is {seeded}, expected {config["expected_distinct_seeded_errors"]}')
    return {**observed, 'distinct_seeded_errors': seeded, 'reviews_per_case_per_method': reps,
            'balanced_within_checker': True, 'no_checker_case_repetition': True,
            'checker_assignments': [{'checker': k, 'manual_reviews': int(v[0]),
                                     'tool_reviews': int(v[1])} for k,v in balance.iterrows()]}


def summarize(g):
    x = g.seconds.to_numpy(dtype=float)
    detected = int(g.detected.sum()); opp = int(g.seeded.sum())
    complete = int(g.missed.eq(0).sum())
    q1, median, q3 = np.quantile(x, [.25,.5,.75], method='linear')
    return {'reviews': len(g), 'mean_seconds': float(x.mean()),
            'sd_seconds': float(x.std(ddof=1)), 'median_seconds': float(median),
            'q25_seconds': float(q1), 'q75_seconds': float(q3),
            'min_seconds': float(x.min()), 'max_seconds': float(x.max()),
            'geometric_mean_seconds': float(np.exp(np.log(x).mean())),
            'detected': detected, 'opportunities': opp, 'detection_percent': 100*detected/opp,
            'missed': int(g.missed.sum()), 'complete_reviews': complete,
            'complete_review_percent': 100*complete/len(g)}


def analyze(d, design):
    overall = {METHODS[t]: summarize(g) for t,g in d.groupby('tool', sort=True)}
    checker = []
    for (name,t),g in d.groupby(['checker','tool'], sort=True):
        checker.append({'checker':name, 'method':METHODS[t], **summarize(g)})
    case = []
    for (name,t),g in d.groupby(['case','tool'], sort=True):
        case.append({'case':name, 'site':g.site.iloc[0], 'seeded_per_case':int(g.seeded.iloc[0]),
                     'method':METHODS[t], **summarize(g)})
    modeled = d.assign(log_seconds=np.log(d.seconds))
    models = {}; coefficients = []
    for response in ['seconds','log_seconds']:
        formula = f'{response} ~ tool + C(case) + C(checker)'
        fit = smf.ols(formula, data=modeled).fit()
        robust = fit.get_robustcov_results(cov_type='HC3', use_t=True)
        if fit.model.rank != len(fit.params) or robust.df_resid <= 0:
            raise ValueError('The study design does not support a full-rank model with residual degrees of freedom')
        if not np.isfinite(robust.bse).all():
            raise ValueError('HC3 standard errors are not finite for this design')
        index = list(fit.params.index).index('tool')
        ci = robust.conf_int(alpha=.05)[index]
        m = {'formula':formula, 'covariance':'HC3', 'use_t':True,
             'n':int(fit.nobs), 'parameters':int(fit.model.rank), 'df_residual':float(robust.df_resid),
             'estimate':float(robust.params[index]), 'standard_error':float(robust.bse[index]),
             'ci95_low':float(ci[0]), 'ci95_high':float(ci[1]), 'p_two_sided':float(robust.pvalues[index])}
        if response == 'seconds':
            m.update(difference_minutes=m['estimate']/60,
                     ci95_low_minutes=m['ci95_low']/60, ci95_high_minutes=m['ci95_high']/60)
        else:
            m.update(time_ratio=math.exp(m['estimate']),
                     ratio_ci95_low=math.exp(m['ci95_low']), ratio_ci95_high=math.exp(m['ci95_high']))
        models[response] = m
        for j,term in enumerate(fit.params.index):
            c = robust.conf_int(alpha=.05)[j]
            coefficients.append({'model':response, 'term':term, 'estimate':float(robust.params[j]),
                                 'hc3_standard_error':float(robust.bse[j]), 'ci95_low':float(c[0]),
                                 'ci95_high':float(c[1]), 'p_two_sided':float(robust.pvalues[j]),
                                 'df_residual':float(robust.df_resid)})
    a,b = overall['Manual'], overall['Tool-assisted']
    differences = {'unadjusted_mean_difference_minutes':(b['mean_seconds']-a['mean_seconds'])/60,
                   'unadjusted_mean_time_reduction_percent':100*(1-b['mean_seconds']/a['mean_seconds']),
                   'detection_difference_percentage_points':b['detection_percent']-a['detection_percent'],
                   'complete_review_difference_percentage_points':b['complete_review_percent']-a['complete_review_percent']}
    return {'design':design, 'overall':overall, 'checker_summary':checker, 'case_summary':case,
            'models':models, 'descriptive_differences':differences}, coefficients


def reference_check(result, reference):
    comparisons = []
    for path, expected in reference['numeric_results'].items():
        actual = result
        for key in path.split('/'):
            actual = actual[key]
        passed = math.isclose(float(actual),float(expected),rel_tol=1e-9,abs_tol=1e-8)
        comparisons.append({'field':path,'expected':expected,'actual':actual,'passed':passed})
    return {'passed':all(x['passed'] for x in comparisons),
            'input_sha256_matches':result['source']['sha256'] == reference['input_sha256'],
            'absolute_tolerance':1e-8,'relative_tolerance':1e-9,'comparisons':comparisons}


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--input',type=Path,required=True,help='Explicit input XLSX or canonical CSV (never modified)')
    p.add_argument('--output',type=Path,default=HERE.parents[1]/'output/checker_study',help='Output folder; known result files are replaced on rerun')
    p.add_argument('--config',type=Path,default=HERE/'study_config.json')
    p.add_argument('--numeric-time-unit',choices=['seconds','excel-days'],default=None,
                   help='Required only if review times are plain numeric cells')
    p.add_argument('--analysis-date',default=date.today().isoformat(),help='ISO date used in the report')
    p.add_argument('--verify-reference',type=Path,
                   help='Compare with an explicitly supplied baseline JSON for the same dataset')
    p.add_argument('--skip-report',action='store_true',help='Only export numeric results, manuscript text and figure')
    return p


def run(args):
    source=args.input.expanduser().resolve(); output=args.output.expanduser().resolve()
    config=json.loads(args.config.read_text(encoding='utf-8'))
    analysis_date=date.fromisoformat(args.analysis_date).isoformat()
    d,provenance=read_reviews(source,config,args.numeric_time_unit)
    design=validate_design(d,config)
    result,coefficients=analyze(d,design)
    result.update(schema_version=1,source=provenance,analysis_date=analysis_date,
                  study_config=config,quantiles='NumPy linear method',sd_ddof=1,
                  detection_inference='Descriptive only; repeated opportunities are not independent errors')
    output.mkdir(parents=True,exist_ok=True)
    environment={'python':platform.python_version(),'platform':platform.platform(),
                 'packages':{name:importlib.metadata.version(name) for name in
                             ['numpy','pandas','scipy','statsmodels','matplotlib','openpyxl','python-docx']}}
    result['environment']=environment
    if not args.verify_reference and (output/'reference_check.json').exists():
        (output/'reference_check.json').unlink()
    d.to_csv(output/'reviews.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([{'method':k,**v} for k,v in result['overall'].items()]).to_csv(output/'overall_summary.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(result['checker_summary']).to_csv(output/'checker_summary.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(result['case_summary']).to_csv(output/'case_summary.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(coefficients).to_csv(output/'model_coefficients.csv',index=False,encoding='utf-8-sig')
    d.loc[d.missed.gt(0)].to_csv(output/'missed_reviews.csv',index=False,encoding='utf-8-sig')
    write_json(output/'analysis_results.json',result)
    write_json(output/'environment.json',environment)
    write_json(output/'validation.json',{'passed':True,'design':design,'source':provenance})
    (output/'requirements_observed.txt').write_text('\n'.join(f'{k}=={v}' for k,v in environment['packages'].items())+'\n',encoding='utf-8')
    # Importing authoring/plotting here leaves data parsing and model functions independently testable.
    from output_tools import make_figure, manuscript_text, make_report
    make_figure(d,output,config['random_seed'])
    paragraphs=manuscript_text(result,d)
    (output/'manuscript_results.txt').write_text('\n\n'.join(paragraphs)+'\n',encoding='utf-8')
    if not args.skip_report:
        make_report(d,result,output/'Checker_review_results.docx',output/'Figure3_review_performance.png',paragraphs)
    if args.verify_reference:
        check=reference_check(result,json.loads(args.verify_reference.read_text(encoding='utf-8')))
        write_json(output/'reference_check.json',check)
        if not check['passed']:
            raise ValueError('Numerical results differ from the original baseline; inspect reference_check.json')
        print(f'Reference check passed ({len(check["comparisons"])} numerical results); identical input file: {check["input_sha256_matches"]}')
    a,b=result['overall']['Manual'],result['overall']['Tool-assisted']
    print(f'Reviews: {len(d)}; detection: manual {a["detected"]}/{a["opportunities"]}, tool {b["detected"]}/{b["opportunities"]}')
    print(f'Adjusted time difference: {result["models"]["seconds"]["difference_minutes"]:.6f} min')
    print(f'Outputs: {output}')


if __name__ == '__main__':
    try:
        run(parser().parse_args())
    except (ValueError,FileNotFoundError,KeyError) as exc:
        print(f'Analysis failed: {exc}',file=sys.stderr)
        sys.exit(1)
