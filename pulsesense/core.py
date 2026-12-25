"""One decision per acquired sample. Pure Python, shared by live mode and replay."""
from typing import NamedTuple


class Sample(NamedTuple):
    cpu_temp: int = -1
    cpu_load: int = -1
    cpu_w: int = -1
    gpu_temp: int = -1
    gpu_load: int = -1
    gpu_w: int = -1
    ram: int = -1
    vram: int = -1

    def packet(self):
        limits = (999, 100, 999, 999, 100, 999, 100, 100)
        if any(type(x) is not int or not -1 <= x <= cap for x, cap in zip(self, limits)):
            raise ValueError('Invalid PCMON1 value')
        return ('M,' + ','.join(map(str, self)) + '\n').encode('ascii')


POLICIES = ('fixed1', 'fixed2', 'fixed3', 'threshold', 'adaptive')
# Experimental event definitions, not manufacturer operating limits.
EVENTS = {'cpu_temp': 80, 'gpu_temp': 75, 'cpu_load': 70}
GUARDS = {'cpu_temp': 75, 'gpu_temp': 70}
LOADS = {'cpu_load': 70, 'gpu_load': 85}


class Scheduler:
    """Return the *next* gap in seconds, using only acquired samples."""

    def __init__(self, name):
        if name not in POLICIES:
            raise ValueError(name)
        self.name = name
        self.last = None
        self.gap = 1

    def observe(self, t, sample):
        if self.last is not None and t <= self.last[0]:
            raise ValueError('Sample times must increase')
        if self.name.startswith('fixed'):
            gap = int(self.name[-1])
        elif self.name == 'threshold':
            busy = any(getattr(sample, k) >= v for k, v in (GUARDS | LOADS).items())
            gap = 1 if busy else 3
        else:
            gap = self._adapt(t, sample)
        self.last, self.gap = (t, sample), gap
        return gap

    def _adapt(self, t, x):
        if self.last is None:
            return 1
        then, prev = self.last
        elapsed = t - then
        # Missing-to-valid or valid-to-missing transitions need a fresh baseline.
        if any((a < 0) != (b < 0) for a, b in zip(prev, x)):
            return 1
        for key, guard in GUARDS.items():
            value = getattr(x, key)
            slope = (value - getattr(prev, key)) / elapsed
            if value >= guard or value + 3 * max(slope, 0) >= guard or abs(slope) >= 2:
                return 1
        for key in LOADS:
            if abs(getattr(x, key) - getattr(prev, key)) / elapsed >= 12:
                return 1
        ceiling = 2 if any(getattr(x, k) >= v for k, v in LOADS.items()) else 3
        return min(ceiling, self.gap + 1)
