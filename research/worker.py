"""Measure a controlled Python worker's CPU usage, in percent of ONE logical CPU."""
import argparse
import csv
from pathlib import Path
import time


def target(t):
    """One 60 second cycle: idle, ramp, plateau, cooldown and two short bursts."""
    s = t % 60
    if 10 <= s < 20:
        return 10 + 7 * (s - 10)
    if 20 <= s < 30:
        return 82
    if 30 <= s < 40:
        return 75 - 7 * (s - 30)
    if s in (45, 52, 53):
        return 85
    return 3


def measure(path, seconds):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='') as out:
        log = csv.writer(out, lineterminator='\n')
        log.writerow(['tick', 'wall_ms', 'target_pct', 'cpu_load'])
        for t in range(seconds):
            duty = target(t) / 100
            start = time.perf_counter()
            cpu = time.process_time()
            for k in range(20):  # 50 ms slots
                end = start + (k + duty) / 20
                while time.perf_counter() < end:
                    pass
                time.sleep(max(0, start + (k + 1) / 20 - time.perf_counter()))
            used = time.process_time() - cpu
            elapsed = time.perf_counter() - start
            log.writerow([t, round(1000 * elapsed, 3), target(t),
                          round(100 * used / elapsed, 3)])
            out.flush()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=Path('local/worker.csv'))
    p.add_argument('--seconds', default=300, type=int)
    args = p.parse_args()
    measure(args.out, args.seconds)
