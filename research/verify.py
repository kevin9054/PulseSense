"""Recreate deterministic tables and compare them with the GitHub snapshot."""
from tempfile import TemporaryDirectory
from pathlib import Path
from .experiment import suite
from .traces import ROOT


def verify():
    with TemporaryDirectory() as tmp:
        suite(Path(tmp))
        for name in ('summary.csv', 'scenarios.csv', 'pairs.csv', 'intervals.csv', 'sensitivity.csv'):
            actual = (Path(tmp)/name).read_bytes()
            if actual != (ROOT/'results'/name).read_bytes():
                raise SystemExit(f'{name} differs, inspect python -m research.experiment')
            print('OK', name)


if __name__ == '__main__':
    verify()
