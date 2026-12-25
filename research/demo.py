"""Build an offline, self-contained replay of one seed per scenario or a local trace."""
import argparse
import json
from pathlib import Path
import webbrowser

from pulsesense.core import EVENTS
from .metrics import events, hold, schedules
from .traces import read_trace, ROOT, SCENARIOS, synthetic


def dataset(xs, signal, source):
    values = [getattr(x, signal) for x in xs]
    limit = EVENTS[signal]
    policies = {}
    for name, ticks in schedules(xs).items():
        sent = set(ticks)
        missed = [a for a, b in events(values, limit) if sent.isdisjoint(range(a, b))]
        displayed = list(hold(values, ticks))
        mae = sum(abs(x-y) for x, y in zip(values, displayed))/len(values)
        policies[name] = dict(ticks=ticks, missed=missed, mae=round(mae, 3),
                              reads=len(xs) if name == 'delta' else len(ticks))
    return dict(values=values, limit=limit, source=source, signal=signal, policies=policies)


def build(path, trace=None):
    data = {}
    if trace:
        xs, _, _, _ = read_trace(trace)
        for key in EVENTS:
            data[key] = dataset(xs, key, '本機擷取')
    else:
        for i, name in enumerate(SCENARIOS):
            seed = 10000 + i * 100
            data[name] = dataset(synthetic(name, seed), 'cpu_temp', f'模擬資料 · seed {seed}')
        worker = read_trace(ROOT/'data/worker.csv', worker=True)[0]
        data['worker'] = dataset(worker, 'cpu_load', '受控程序實測 · 單一邏輯核心')
    template = Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(template.replace('/*DATA*/null', json.dumps(data, separators=(',', ':'))),
                    encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace', type=Path)
    p.add_argument('--open', action='store_true')
    args = p.parse_args()
    dest = ROOT/'local'/('my-trace.html' if args.trace else 'demo.html')
    build(dest, args.trace)
    print(dest)
    if args.open:
        webbrowser.open(dest.as_uri())
