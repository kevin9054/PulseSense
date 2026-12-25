"""Linux-only 1 Hz integration benchmark. No physical sensors or actual serial board."""
import argparse
import csv
import multiprocessing as mp
import os
from pathlib import Path
import pty
import resource
import select
import tempfile
import time
import tty

from pulsesense.core import Scheduler, POLICIES
from pulsesense.sources import Sensors
from .traces import synthetic

IDS = ['amdcpu/0/temperature/0', 'amdcpu/0/load/0', 'amdcpu/0/power/0',
       'gpu-nvidia/0/temperature/0', 'gpu-nvidia/0/load/0', 'gpu-nvidia/0/power/0',
       'gpu-nvidia/0/load/1']
LABELS = ['Core (Tctl/Tdie)', 'CPU Total', 'Package', 'GPU Core', 'GPU Core',
          'GPU Package', 'GPU Memory']
HEAD = ['policy', 'tick', 'source_tick', 'next_s', 'bytes', 'work_us', 'cpu_us', 'rss_kib']


def prelude(out):
    out.writerow([''] + ['/' + s for s in IDS])
    out.writerow(['Time'] + LABELS)


def append(out, t, x):
    out.writerow([t, *x[:6], x.vram])


def wait(deadline):
    time.sleep(max(0, deadline - time.monotonic()))


def consume(name, directory, start, n, queue):
    master, slave = pty.openpty()
    tty.setraw(slave)
    sensor = Sensors(directory)
    policy = Scheduler(name)
    results = []
    t = 0
    while t < n:
        wait(start + t + 0.40)
        before = time.perf_counter_ns()
        cpu = time.process_time_ns()
        x, status = sensor.sample()
        gap = policy.observe(t, x)
        frame = x.packet()
        os.write(slave, frame)
        cost = (time.process_time_ns() - cpu) / 1000
        elapsed = (time.perf_counter_ns() - before) / 1000
        received = b''
        while len(received) < len(frame) and select.select([master], [], [], 1)[0]:
            received += os.read(master, len(frame) - len(received))
        if received != frame or status != 'csv':
            raise RuntimeError(f'{name}@{t}: {status}, PTY {received!r}')
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        results.append((name, t, int(sensor.last_id[1]), gap, len(frame), elapsed, cost, rss))
        t += gap
    os.close(master)
    os.close(slave)
    queue.put(results)


def bench(n, path):
    # Three 60-second phases in the default 180 s run.
    samples = sum((synthetic(k, 900 + i, 60) for i, k in
                   enumerate(('idle', 'interactive', 'gaming', 'bursts'))), [])
    ctx = mp.get_context('spawn')
    queue = ctx.Queue()
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / 'LibreHardwareMonitorLog-fixture.csv'
        with log.open('w', encoding='utf-8', newline='', buffering=1) as stream:
            out = csv.writer(stream)
            prelude(out)
            start = time.monotonic() + 3
            readers = [ctx.Process(target=consume, args=(k, Path(tmp), start, n, queue))
                       for k in POLICIES]
            for reader in readers:
                reader.start()
            for t in range(n):
                wait(start + t)
                append(out, t, samples[t % len(samples)])
                stream.flush()
            rows = [r for _ in readers for r in queue.get(timeout=10)]
            for reader in readers:
                reader.join()
                if reader.exitcode:
                    raise RuntimeError('Child failed')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='') as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(HEAD)
        writer.writerows(sorted(rows))
    for name in POLICIES:
        series = [r for r in rows if r[0] == name]
        print(name, len(series), 'frames,', sum(r[1] != r[2] for r in series), 'skewed ticks')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds', type=int, default=180)
    p.add_argument('--out', type=Path, default=Path('local/cost.csv'))
    args = p.parse_args()
    bench(args.seconds, args.out)
