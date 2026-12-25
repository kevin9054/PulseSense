"""Read only complete local LHM rows. Only import psutil in live mode."""
import csv
import math
import os
from pathlib import Path
import subprocess
import time

from .core import Sample


def number(text, cap=999):
    try:
        value = float(text.strip().replace(',', '.'))
        if math.isfinite(value) and 0 <= value <= cap:
            return round(value)
    except (ValueError, TypeError, AttributeError):
        pass
    return -1


def read_log(path):
    """Return (sample, row id). Do not read an entire day of data each second."""
    with path.open('rb') as f:
        head = [f.readline().decode('utf-8-sig', errors='replace') for _ in range(2)]
        if not all(s.endswith('\n') for s in head):
            raise ValueError('CSV 標題尚未完整')
        offset = f.tell()
        f.seek(max(offset, f.seek(0, 2) - 262144))
        tail = f.read().splitlines(keepends=True)
    delimiter = ';' if head[0].count(';') > head[0].count(',') else ','

    def row(line):
        return [x.strip().lower() for x in next(csv.reader([line], delimiter=delimiter))]

    ids, names = map(row, head)
    if sum('/' in x for x in names) > sum('/' in x for x in ids):
        ids, names = names, ids
    if len(ids) != len(names) or not any('/' in k for k in ids):
        raise ValueError('CSV 標題格式不符')
    for line in reversed(tail):
        if line.strip() and line.endswith(b'\n'):
            values = row(line.decode('utf-8', errors='replace'))
            if len(values) == len(ids):
                break
    else:
        raise ValueError('等候完整 CSV 資料列')

    def pick(hw, kind, *labels):
        for label in labels:
            for ident, name, value in zip(ids, names, values):
                if hw in ident and '/' + kind + '/' in ident and name == label:
                    v = number(value, 100 if kind == 'load' else 999)
                    if v >= 0:
                        return v
        return -1

    return Sample(
        pick('cpu', 'temperature', 'core (tctl/tdie)', 'cpu (tctl/tdie)', 'tctl/tdie', 'cpu package'),
        pick('cpu', 'load', 'cpu total'),
        pick('cpu', 'power', 'package', 'cpu package'),
        pick('nvidia', 'temperature', 'gpu core'),
        pick('nvidia', 'load', 'gpu core'),
        pick('nvidia', 'power', 'gpu package', 'gpu power'),
        -1, pick('nvidia', 'load', 'gpu memory')
    ), (path, values[0])


def latest(paths, now):
    candidates = []
    for folder in paths:
        try:
            for path in folder.glob('LibreHardwareMonitor*.csv'):
                candidates.append((path.stat().st_mtime, path))
        except OSError:
            continue
    if not candidates:
        raise ValueError('找不到 CSV。請開啟 Log Sensors 或指定 --log-dir')
    stamp, path = max(candidates)
    if now - stamp > 6:
        raise ValueError('CSV 超過 6 秒未更新')
    return read_log(path)


def parse_gpu(output):
    for fields in csv.reader(output.splitlines()):
        if len(fields) == 6 and '4070' in fields[0]:
            try:
                mem = number(str(100 * float(fields[4]) / float(fields[5])), 100)
            except (ValueError, ZeroDivisionError):
                mem = -1
            return number(fields[1]), number(fields[2], 100), number(fields[3]), mem
    return (-1,) * 4


def nvidia():
    exe = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'nvidia-smi.exe'
    if exe.is_file():
        try:
            query = '--query-gpu=name,temperature.gpu,utilization.gpu,power.draw,memory.used,memory.total'
            out = subprocess.check_output([str(exe), query, '--format=csv,noheader,nounits'],
                                          stderr=subprocess.DEVNULL, timeout=1.3)
            return parse_gpu(out.decode(errors='replace'))
        except (OSError, subprocess.SubprocessError):
            pass
    return (-1,) * 4


class Sensors:
    def __init__(self, folder=None):
        import psutil
        self.ps = psutil
        self.folder = folder
        self.refresh = 0
        self.last_id = None
        self.last_change = None
        self.ps.cpu_percent()

    def _paths(self):
        if self.folder is not None:
            return {self.folder}
        paths = {Path.cwd(), Path(r'C:\PCMonitor\LibreHardwareMonitor')}
        for p in self.ps.process_iter(['name', 'exe']):
            if (p.info['name'] or '').lower() == 'librehardwaremonitor.exe' and p.info['exe']:
                paths.add(Path(p.info['exe']).parent)
        return paths

    def sample(self):
        cpu = round(self.ps.cpu_percent())
        now = time.monotonic()
        if now >= self.refresh:
            self.paths = self._paths()
            self.refresh = now + 15
        try:
            x, row_id = latest(self.paths, time.time())
            duplicate = row_id == self.last_id
            if not duplicate:
                self.last_id, self.last_change = row_id, now
            elif now - self.last_change > 6:
                raise ValueError('CSV 資料列停止更新')
            status = 'repeat' if duplicate else 'csv'
        except (OSError, ValueError, csv.Error, StopIteration) as error:
            status = 'fallback: ' + str(error)
            x = Sample()
        a = list(x)
        if a[1] < 0:
            a[1] = cpu
        a[6] = round(self.ps.virtual_memory().percent)
        if any(a[i] < 0 for i in (3, 4, 5, 7)):
            for i, v in zip((3, 4, 5, 7), nvidia()):
                if a[i] < 0:
                    a[i] = v
        return Sample(*a), status
