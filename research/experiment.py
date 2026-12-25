"""Run the suite with python -m research.experiment, or use --trace for local data."""
import argparse
import csv
from pathlib import Path
import random
from statistics import mean

from pulsesense.core import EVENTS
from .metrics import METHODS, Score, schedules
from .traces import ROOT, SCENARIOS, read_trace, synthetic


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


def run_one(xs, signals, buckets):
    plan = schedules(xs)
    sizes = [len(x.packet()) for x in xs]
    individual = {}
    for method, ticks in plan.items():
        score = Score(signals)
        score.add(xs, method, ticks, sizes)
        individual[method] = score
        for bucket in buckets:
            bucket[method].add(xs, method, ticks, sizes)
    return individual


def blank(signals):
    return {p: Score(signals) for p in METHODS}


def collect(group, scores):
    return [row for policy, score in scores.items() for row in score.rows(group, policy)]


def paired_ci(rows):
    """Paired traces, bootstrap inside each scenario. Unit: one 600-tick trace."""
    rng = random.Random(221)
    for metric in ('cpu_mae', 'cpu_missed', 'gpu_mae', 'load_mae'):
        by_group = [[r[metric] for r in rows if r['scenario'] == group] for group in SCENARIOS]
        means = []
        for _ in range(2000):
            replicate = [v for block in by_group for v in rng.choices(block, k=len(block))]
            means.append(sum(replicate)/len(replicate))
        means.sort()
        yield dict(delta='adaptive-minus-matched', metric=metric, average=mean(r[metric] for r in rows),
                   low=means[49], high=means[1949])


def suite(out):
    full = blank(EVENTS)
    rows, pairs = [], []
    without_spikes = blank(EVENTS)
    for j, name in enumerate(SCENARIOS):
        group = blank(EVENTS)
        for i in range(30):
            seed = 10000 + 100*j + i
            trace = synthetic(name, seed)
            scores = run_one(trace, EVENTS, [group, full])
            paired = synthetic(name, seed, inject=False) if name in ('bursts', 'mixed') else trace
            run_one(paired, EVENTS, [without_spikes])
            a = scores['adaptive'].signals
            b = scores['matched'].signals

            def diff(k):
                return (a[k].absolute - b[k].absolute) / len(trace)

            pairs.append(dict(scenario=name, seed=seed, budget=scores['adaptive'].reads,
                              cpu_mae=diff('cpu_temp'), cpu_missed=a['cpu_temp'].missed-b['cpu_temp'].missed,
                              gpu_mae=diff('gpu_temp'), load_mae=diff('cpu_load')))
        rows.extend(collect(name, group))
    summary = collect('synthetic', full)
    measured, _, lo, hi = read_trace(ROOT/'data/worker.csv', worker=True)
    worker = run_one(measured, ['cpu_load'], [])
    print(f'Worker intervals: {lo:.4f} .. {hi:.4f} s')
    save(out/'summary.csv', summary + collect('worker', worker))
    save(out/'scenarios.csv', rows)
    save(out/'sensitivity.csv', collect('without_spikes', without_spikes))
    save(out/'pairs.csv', pairs)
    save(out/'intervals.csv', list(paired_ci(pairs)))
    return summary


def local(path, out):
    xs, repeated, lo, hi = read_trace(path)
    print(f'{len(xs)} ticks, {repeated} repeated LHM timestamps, intervals {lo:.4f} .. {hi:.4f} s')
    rows = collect('local', run_one(xs, EVENTS, []))
    save(out/'summary.csv', rows)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace', type=Path, help='Local 1 Hz capture from pulsesense.live')
    p.add_argument('--out', type=Path, help='Output directory')
    args = p.parse_args()
    out = args.out or (ROOT/'local/replay' if args.trace else ROOT/'local/reproduction')
    rows = local(args.trace, out) if args.trace else suite(out)
    print('CPU temperature | reads | payload saved | MAE | missed events')
    for r in rows:
        if r['signal'] == 'cpu_temp':
            print(f"{r['policy']:10} {r['reads']:9} {r['saved_pct']:12.2f}% "
                  f"{r['mae']:9.3f}   {r['missed']}/{r['events']}")
    print(out)


if __name__ == '__main__':
    main()
