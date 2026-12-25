import csv
from pathlib import Path
import tempfile
from unittest import TestCase

from pulsesense.core import Sample, Scheduler
from research.metrics import Errors, budget_grid, delta_send, events, hold, schedule, schedules
from research.traces import read_trace, synthetic


class Policies(TestCase):
    def test_idle_ceiling_below_timeout(self):
        xs = [Sample(cpu_temp=42)]*12
        self.assertEqual(schedule(xs, 'adaptive'), [0, 1, 3, 6, 9])
        self.assertEqual(schedule(xs, 'fixed2'), [0, 2, 4, 6, 8, 10])
        self.assertEqual(delta_send(xs), [0, 3, 6, 9])

    def test_no_lookahead_even_when_spike_is_missed(self):
        xs = [Sample(cpu_temp=41)]*10
        ys = xs.copy()
        ys[4] = Sample(cpu_temp=99)
        self.assertEqual(schedule(xs, 'adaptive'), schedule(ys, 'adaptive'))
        self.assertIn(4, delta_send(ys))

    def test_guard_projection_and_missing_recovery(self):
        plan = Scheduler('adaptive')
        gaps = [plan.observe(i, Sample(cpu_temp=x)) for i, x in
                [(0, 70), (1, 70), (3, 72), (4, -1), (5, 43), (6, 43)]]
        self.assertEqual(gaps, [1, 2, 1, 1, 1, 2])
        with self.assertRaises(ValueError):
            plan.observe(6, Sample())

    def test_threshold_and_load_change(self):
        x = Sample(cpu_load=70)
        self.assertEqual(Scheduler('threshold').observe(0, x), 1)
        ad = Scheduler('adaptive')
        ad.observe(0, Sample(cpu_load=1))
        self.assertEqual(ad.observe(1, x), 1)
        self.assertEqual(ad.observe(2, x), 2)

    def test_matching_count_and_watchdog(self):
        xs = synthetic('mixed', 42)
        plans = schedules(xs)
        self.assertEqual(len(plans['adaptive']), len(plans['matched']))
        for ticks in plans.values():
            self.assertEqual(ticks[0], 0)
            self.assertTrue(all(1 <= b-a <= 3 for a, b in zip(ticks, ticks[1:]+[len(xs)])))
        self.assertEqual(budget_grid(10, 4), [0, 2, 5, 7])


class Scoring(TestCase):
    def test_event_boundaries(self):
        self.assertEqual(list(events([80, 79, 80, 90], 80)), [(0, 1), (2, 4)])

    def test_delay_misses_and_hold(self):
        values = [40, 90, 40, 81, 83, 40]
        ticks = [0, 2, 4]
        self.assertEqual(list(hold(values, ticks)), [40, 40, 40, 40, 83, 83])
        e = Errors()
        e.add(values, ticks, 80)
        r = e.summary(1)
        self.assertEqual((r['events'], r['missed'], r['detected_p95_s']), (2, 1, 1))
        self.assertEqual(r['peak_loss'], 7)
        self.assertAlmostEqual(r['mae'], 134/6)

    def test_none_is_not_zero(self):
        e = Errors()
        e.add([20, 21], [0], 80)
        r = e.summary(1)
        self.assertIsNone(r['detected_p95_s'])
        self.assertIsNone(r['miss_pct'])
        with self.assertRaises(ValueError):
            e.add([20, -1], [0], 80)

    def test_local_trace_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'x.csv'
            x = Sample(42, 2, 30, 48, 3, 12, 41, 22)
            with p.open('w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['tick', 'seconds', *Sample._fields, 'source', 'gap'])
                for i in range(3):
                    w.writerow([i, i, *x, 'csv', 1])
            self.assertEqual(read_trace(p)[0], [x]*3)
            with p.open('a') as f:
                csv.writer(f).writerow([3, 4.8, *x, 'csv', 1])
            with self.assertRaises(ValueError):
                read_trace(p)
