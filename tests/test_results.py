"""Independently check the committed results and the paced fixture schedule."""
import csv
from itertools import groupby
import unittest

from research.metrics import schedule
from research.traces import ROOT, synthetic


class Results(unittest.TestCase):
    def test_cost_trace(self):
        with (ROOT/'results/cost.csv').open() as f:
            rows = list(csv.DictReader(f))
        fixture = sum((synthetic(k, 900+i, 60) for i, k in
                       enumerate(('idle', 'interactive', 'gaming'))), [])
        self.assertEqual(len(rows), 558)
        for policy, g in groupby(rows, key=lambda r: r['policy']):
            data = list(g)
            self.assertEqual([int(r['tick']) for r in data], schedule(fixture, policy))
            self.assertTrue(all(r['source_tick'] == r['tick'] for r in data))

    def test_scenario_totals(self):
        with (ROOT/'results/scenarios.csv').open() as f:
            rows = list(csv.DictReader(f))
        with (ROOT/'results/summary.csv').open() as f:
            aggregate = [r for r in csv.DictReader(f) if r['group'] == 'synthetic']
        for r in aggregate:
            parts = [p for p in rows if p['policy'] == r['policy'] and p['signal'] == r['signal']]
            self.assertEqual(len(parts), 5)
            for key in ('ticks', 'reads', 'payload_bytes', 'events', 'missed'):
                self.assertEqual(sum(int(p[key]) for p in parts), int(r[key]))
            self.assertLessEqual(int(r['missed']), int(r['short_events']))
