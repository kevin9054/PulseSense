"""Causal polling, two offline comparisons and an independent display scorer."""
from bisect import bisect_left
from dataclasses import dataclass, field
from math import ceil, sqrt

from pulsesense.core import EVENTS, POLICIES, Scheduler

METHODS = (*POLICIES, 'matched', 'delta')


def schedule(xs, name):
    clock = Scheduler(name)
    ticks = []
    t = 0
    while t < len(xs):
        ticks.append(t)
        t += clock.observe(t, xs[t])
    return ticks


def budget_grid(n, budget):
    """Offline control: uniformly spread exactly as many reads as adaptive."""
    if not 1 <= budget <= n:
        raise ValueError('Invalid budget')
    return [i * n // budget for i in range(budget)]


def delta_send(xs):
    """Dense reads, but transmit only on a change or a 3 s keepalive (offline)."""
    thresholds = (2, 12, 20, 2, 12, 20, 5, 5)
    ticks = [0]
    for t in range(1, len(xs)):
        previous = xs[ticks[-1]]
        changed = any(abs(a-b) >= limit for a, b, limit in zip(xs[t], previous, thresholds))
        if t - ticks[-1] >= 3 or changed:
            ticks.append(t)
    return ticks


def hold(values, ticks):
    j = 0
    for t in range(len(values)):
        if j + 1 < len(ticks) and t == ticks[j + 1]:
            j += 1
        yield values[ticks[j]]


def events(values, limit):
    """Maximal runs above or equal to the threshold, half-open intervals."""
    start = None
    for i, value in enumerate(values):
        if start is None and value >= limit:
            start = i
        elif start is not None and value < limit:
            yield start, i
            start = None
    if start is not None:
        yield start, len(values)


def p95(values):
    return sorted(values)[ceil(len(values) * .95) - 1] if values else None


@dataclass
class Errors:
    n: int = 0
    absolute: int = 0
    squared: int = 0
    missed: int = 0
    short: int = 0
    delays: list = field(default_factory=list)
    peak_loss: int = 0

    def add(self, values, ticks, limit):
        if any(v < 0 for v in values):
            raise ValueError('Missing value in reference')
        self.n += len(values)
        for actual, displayed in zip(values, hold(values, ticks)):
            diff = actual - displayed
            self.absolute += abs(diff)
            self.squared += diff * diff
        for a, b in events(values, limit):
            self.short += int(b - a < 3)
            j = bisect_left(ticks, a)
            if j == len(ticks) or ticks[j] >= b:
                self.missed += 1
            else:
                self.delays.append(ticks[j] - a)
        self.peak_loss += max(values) - max(values[t] for t in ticks)

    def summary(self, runs):
        n_events = self.missed + len(self.delays)
        return dict(mae=self.absolute/self.n, rmse=sqrt(self.squared/self.n),
                    peak_loss=self.peak_loss/runs, events=n_events, short_events=self.short,
                    missed=self.missed, miss_pct=100*self.missed/n_events if n_events else None,
                    detected_p95_s=p95(self.delays))


class Score:
    def __init__(self, signals):
        self.signals = {key: Errors() for key in signals}
        self.runs = self.n = self.reads = self.frames = self.total = self.payload = 0

    def add(self, xs, name, ticks, sizes):
        self.runs += 1
        self.n += len(xs)
        self.reads += len(xs) if name == 'delta' else len(ticks)
        self.frames += len(ticks)
        self.total += sum(sizes)
        self.payload += sum(sizes[t] for t in ticks)
        for key, error in self.signals.items():
            error.add([getattr(x, key) for x in xs], ticks, EVENTS[key])

    def rows(self, group, name):
        for key, error in self.signals.items():
            yield dict(group=group, policy=name, signal=key, runs=self.runs, ticks=self.n,
                       reads=self.reads, frames=self.frames, payload_bytes=self.payload,
                       saved_pct=100*(1-self.payload/self.total), **error.summary(self.runs))


def schedules(xs):
    plans = {name: schedule(xs, name) for name in POLICIES}
    plans['matched'] = budget_grid(len(xs), len(plans['adaptive']))
    plans['delta'] = delta_send(xs)
    return plans
