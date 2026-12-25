import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pulsesense.core import Sample
from research.demo import build, dataset
from research.figure import figure
from research.traces import ROOT, synthetic


class Demo(TestCase):
    def test_figure_is_current(self):
        self.assertEqual(figure(), (ROOT/'docs/overview.svg').read_text(encoding='utf-8'))

    def test_counterexample(self):
        d = dataset(synthetic('bursts', 10300), 'cpu_temp', 'demo')
        a = d['policies']['adaptive']
        self.assertEqual(a['missed'][0], 41)
        self.assertEqual([t for t in a['ticks'] if 39 <= t <= 42], [39, 42])
        self.assertEqual([d['values'][i] for i in [39, 41, 42]], [46, 91, 49])

    def test_custom_viewer(self):
        with TemporaryDirectory() as tmp:
            capture = Path(tmp)/'trace.csv'
            out = Path(tmp)/'replay.html'
            with capture.open('w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['tick', 'seconds', *Sample._fields, 'source', 'gap'])
                for i in range(15):
                    w.writerow([i, i, 42, 20, 38, 46, 0, 11, 55, 33, 'csv', 1])
            build(out, capture)
            html = out.read_text(encoding='utf-8')
            self.assertIn('"cpu_temp":{"values":[42,42', html)
            self.assertNotIn('/*DATA*/null', html)
