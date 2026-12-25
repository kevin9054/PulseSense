"""Aggregate the recorded process and PTY measurements on any platform."""
import argparse
import csv
from pathlib import Path
from .metrics import p95
from pulsesense.core import POLICIES


def describe(path):
    with path.open(encoding='utf-8') as f:
        data = list(csv.DictReader(f))
    for name in POLICIES:
        rows = [r for r in data if r['policy'] == name]
        print(f"{name:10} {len(rows):6d} {sum(int(r['bytes']) for r in rows):8d} "
              f"{sum(float(r['cpu_us']) for r in rows)/1000:8.2f} "
              f"{p95([float(r['work_us']) for r in rows])/1000:8.3f} "
              f"{max(int(r['rss_kib']) for r in rows)/1024:9.2f} "
              f"{sum(r['tick'] != r['source_tick'] for r in rows):7d}")


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('path', nargs='?', type=Path, default=Path('results/cost.csv'))
    print('policy     frames    bytes   CPU_ms   p95_ms   RSS_MiB    skew')
    describe(p.parse_args().path)
