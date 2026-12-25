"""Integer 1 Hz inputs. Each scenario/seed is shared across every policy."""
import csv
from pathlib import Path
from random import Random

from pulsesense.core import Sample

SCENARIOS = ('idle', 'interactive', 'gaming', 'bursts', 'mixed')
ROOT = Path(__file__).resolve().parent.parent


def clamp(v):
    return round(max(0, min(100, v)))


def synthetic(kind, seed, seconds=600, *, inject=True):
    """Stress cases for scheduling. Parameters are deliberately NOT calibrated to a PC."""
    if kind not in SCENARIOS:
        raise ValueError(kind)
    rng = Random(seed)
    c, g = 44., 40.
    until = -1
    jobs = []
    for t in range(seconds):
        phase = t % 120
        mode = kind
        if kind == 'mixed':
            mode = ('idle', 'interactive', 'gaming', 'bursts', 'interactive')[(t // 120) % 5]
        if t >= until or (kind == 'mixed' and not phase):
            if mode == 'idle':
                base_c, base_g, duration = 5, 3, 20
            elif mode == 'gaming':
                base_c, base_g = rng.randint(35, 82), rng.randint(84, 100)
                duration = rng.randint(10, 40)
            elif mode == 'interactive' and rng.random() < 0.48:
                base_c, base_g = rng.randint(40, 100), rng.randint(5, 55)
                duration = rng.randint(3, 15)
            elif mode == 'bursts' and rng.random() < 0.5:
                base_c, base_g = 98, 85
                duration = rng.randint(1, 3)
            else:
                base_c, base_g, duration = 9, 5, rng.randint(4, 15)
            until = t + duration
        cpu = clamp(base_c + rng.gauss(0, 3))
        gpu = clamp(base_g + rng.gauss(0, 2))
        c += (42 + 0.49 * cpu + 0.03 * gpu - c) * 0.34 + rng.gauss(0, 0.7)
        g += (38 + 0.43 * gpu - g) * 0.14 + rng.gauss(0, 0.55)
        # Inject a failure mode: an isolated one-tick hot reading with little warning.
        spike = 43 if mode == 'bursts' and rng.random() < 0.045 else 0
        if not inject:  # consume the same random variates for paired sensitivity tests
            spike = 0
        jobs.append(Sample(round(c + spike), cpu, 26 + cpu, round(g), gpu, 10 + 2 * gpu,
                           clamp(32 + 0.18 * cpu + rng.gauss(0, 1)), clamp(20 + 0.5 * gpu)))
    return jobs


def read_trace(path, worker=False):
    """Reject gaps/partial data rather than treating missing temperatures as cold."""
    values, dt, repeated = [], [], 0
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            if int(row['tick']) != i:
                raise ValueError(f'Noncontiguous tick at row {i + 2}')
            if worker:
                x = Sample(cpu_load=round(float(row['cpu_load'])))
                dt.append(float(row['wall_ms']) / 1000)
            else:
                if row['source'] not in ('csv', 'repeat') or int(row['gap']) != 1:
                    raise ValueError(f'Need 1 Hz LHM reference at tick {i}, check Log Sensors')
                repeated += row['source'] == 'repeat'
                t = float(row['seconds'])
                if i:
                    dt.append(t - prev)
                prev = t
                x = Sample(*(int(row[k]) for k in Sample._fields))
                if x.cpu_temp < 0 or x.gpu_temp < 0 or x.cpu_load < 0:
                    raise ValueError(f'Incomplete reference at tick {i}')
            x.packet()
            values.append(x)
    if len(values) < 2 or not all(0.5 <= s <= 1.5 for s in dt):
        raise ValueError('Need a contiguous nominal 1 Hz recording (0.5–1.5 s between ticks)')
    if repeated * 10 > len(values):
        raise ValueError('Over 10% repeated source timestamps. Check Logging Interval.')
    return values, repeated, min(dt), max(dt)
