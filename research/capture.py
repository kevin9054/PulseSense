"""One local 1 Hz reference, seven replay schedules and a private viewer."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import webbrowser

from pulsesense.sources import Sensors
from .demo import build
from .experiment import local
from .traces import ROOT


def capture(seconds, folder, dest):
    if folder and folder.is_file():
        folder = folder.parent
    x, status = Sensors(folder).sample()
    if status != 'csv' or min(x.cpu_temp, x.gpu_temp, x.cpu_load) < 0:
        raise ValueError('無法建立完整參考值，請先用 Check.cmd 確認 CSV 來源及 CPU、GPU 溫度。' + status)
    dest.mkdir(parents=True, exist_ok=False)
    trace = dest/'trace.csv'
    args = [sys.executable, '-m', 'pulsesense.live', '--policy', 'fixed1', '--check',
            '--seconds', str(seconds), '--record', str(trace)]
    if folder:
        args += ['--log-dir', str(folder)]
    subprocess.run(args, check=True)
    local(trace, dest)
    build(dest/'replay.html', trace)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds', type=int, default=300)
    p.add_argument('--log-dir', type=Path)
    p.add_argument('--open', action='store_true')
    args = p.parse_args()
    if args.seconds < 2:
        p.error('請設定至少 2 秒')
    dest = ROOT/'local'/datetime.now().strftime('%Y%m%d-%H%M%S')
    try:
        capture(args.seconds, args.log_dir, dest)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f'擷取或驗證失敗。{exc}')
    print(dest)
    if args.open:
        webbrowser.open((dest/'replay.html').as_uri())


if __name__ == '__main__':
    main()
