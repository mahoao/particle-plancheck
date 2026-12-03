"""Read analysis-ready raw data while preserving supplied records, values and statuses."""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager
import csv
import math
import json
from pathlib import Path
import shutil
import tempfile

RAW_COLUMNS = ['log_id', 'export_time', 'execution_time_seconds', 'operator_id',
               'item', 'value', 'auto_result', 'result', 'prompt']
DETAIL_HEADER = ['Item', 'Value', 'AutoResult', 'Result', 'Prompt']


def read_raw_data(source):
    """Each log_id identifies one supplied log with one or more detail evaluations."""
    groups = OrderedDict()
    with Path(source).open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != RAW_COLUMNS:
            raise ValueError('Raw-data CSV header must be: ' + ','.join(RAW_COLUMNS))
        for line, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError('Raw-data row %s has an incorrect field count' % line)
            identity = row['log_id']
            if not identity.strip() or not row['item'].strip() or not row['export_time'].strip():
                raise ValueError('Raw-data row %s needs log_id, export_time and item' % line)
            runtime = row['execution_time_seconds']
            if runtime.strip():
                try:
                    numeric = float(runtime)
                except ValueError as exc:
                    raise ValueError('Raw-data row %s has invalid runtime seconds' % line) from exc
                if not math.isfinite(numeric) or numeric < 0:
                    raise ValueError('Raw-data row %s needs finite nonnegative runtime seconds' % line)
            metadata = tuple(row[k] for k in ['export_time', 'execution_time_seconds', 'operator_id'])
            if identity not in groups:
                groups[identity] = {'metadata': metadata, 'details': []}
            elif groups[identity]['metadata'] != metadata:
                raise ValueError('Inconsistent metadata for log_id on raw-data row %s' % line)
            groups[identity]['details'].append([row[k] for k in
                                               ['item', 'value', 'auto_result', 'result', 'prompt']])
    if not groups:
        raise ValueError('The raw-data CSV has no evaluations')
    return groups


def write_compatible_logs(source, destination):
    """Reshape a flat CSV for the existing readers, without altering detail records."""
    groups = read_raw_data(source)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    mapping = {}
    for number, (identity, log) in enumerate(groups.items(), 1):
        stamp, runtime, operator = log['metadata']
        details = log['details']
        passed = sum(row[3] == 'PASS' for row in details)
        count = len(details)
        # Sequential filenames are independent of untrusted log_id path characters.
        path = destination / ('raw_log_%06d.csv' % number)
        mapping[path.name] = identity
        with path.open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerows([
                ['OperatorID', operator], ['ExportTime', stamp],
                ['ExecutionTimeSeconds', runtime], ['TotalItems', count],
                ['Passed', passed], ['Failed', count - passed],
                ['PassRate', '%.2f%%' % (100 * passed / count)],
                ['FailRate', '%.2f%%' % (100 * (count - passed) / count)],
                [], DETAIL_HEADER,
            ])
            writer.writerows(details)
    (destination / 'raw_input_mapping.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
    return len(groups)


@contextmanager
def log_input_folder(source):
    source = Path(source).expanduser().resolve()
    if source.is_dir():
        if not any(source.glob('*.csv')):
            raise ValueError('The input directory has no CSV logs')
        yield source
        return
    if not source.is_file() or source.suffix.lower() != '.csv':
        raise ValueError('Supply a raw-data CSV file or a folder of TPS CSV logs')
    with tempfile.TemporaryDirectory(prefix='plancheck_raw_input_') as temporary:
        folder = Path(temporary)
        with source.open(encoding='utf-8-sig', newline='') as handle:
            rows = csv.reader(handle)
            first = next(rows, [])
            if first == RAW_COLUMNS:
                write_compatible_logs(source, folder)
            else:
                if not any(row == DETAIL_HEADER for row in rows):
                    raise ValueError('The CSV does not match the raw-data or TPS-log format')
                shutil.copyfile(source, folder / 'raw_log_000001.csv')
        yield folder
