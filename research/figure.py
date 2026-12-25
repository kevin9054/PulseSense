"""Generate the repository overview from the published table and a counterexample."""
import csv
from .traces import ROOT, synthetic
from .metrics import schedule, hold


def figure():
    with (ROOT/'results/summary.csv').open() as stream:
        stats = {r['policy']: r for r in csv.DictReader(stream) if r['signal'] == 'cpu_temp'}
    pieces = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 504" width="1040" height="504" role="img">',
              '<title>Simulated CPU temperatures. Sampling less often can miss a one-second peak.</title>',
              '<rect width="1040" height="504" fill="#101e30" rx="18"/>',
              '<g font-family="DejaVu Sans,Arial,sans-serif" fill="#edf5fa">']
    add = pieces.append
    aqua, light, gold = '#54e1ca', '#a8bfd2', '#ffbb71'

    def label(x, y, text, size=16, color=light, weight=400, align='start'):
        add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{align}">{text}</text>')

    def line(x1, y1, x2, y2, color='#304258', width=1, dashed='none'):
        add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" stroke-dasharray="{dashed}"/>')

    label(40, 37, 'PULSESENSE    /    1 Hz SYNTHETIC REPLAY', 14, aqua, 700)
    label(40, 80, 'A 1-second spike between two reads', 30, '#ffffff', 700)
    label(1000, 78, 'Burst trace  ·  seed 10300', 16, light, 400, 'end')
    xs = synthetic('bursts', 10300)
    raw = [x.cpu_temp for x in xs]
    ticks = schedule(xs, 'adaptive')
    shown = list(hold(raw, ticks))

    def x(t):
        return 90 + (t - 33) * 60

    def y(v):
        return round(300 - (v - 40)*3.2, 2)

    for v in (40, 60, 80):
        line(90, y(v), 990, y(v), '#94644c' if v == 80 else '#304258', 1, '6 5' if v == 80 else 'none')
        label(76, y(v)+5, f'{v}°C', 14, light, 400, 'end')
    label(980, y(80)-9, 'Event threshold', 14, gold, 400, 'end')
    for s in range(33, 49, 3):
        line(x(s), 119, x(s), 308)
        label(x(s), 332, f'{s}s', 15, light, 400, 'middle')
    for series, color, weight in [(raw, gold, 2.5), (shown, aqua, 4)]:
        p = f'M90 {y(series[33])}'
        for s in range(34, 49):
            p += f' H{x(s)} V{y(series[s])}'
        add(f'<path d="{p}" fill="none" stroke="{color}" stroke-width="{weight}"/>')
    for t in ticks:
        if 33 <= t <= 48:
            add(f'<circle cx="{x(t)}" cy="{y(raw[t])}" r="5.5" stroke="#101e30" stroke-width="2" fill="{aqua}"/>')
    label(x(41)+30, y(raw[41])-11, f'{raw[41]}°C', 17, gold, 700, 'middle')
    label(x(39)-8, y(46)-16, '46°', 14, aqua, 700, 'end')
    label(x(42)+10, y(49)-16, '49°', 14, aqua, 700)
    for xx, color, text in [(90, gold, '1 Hz reference'), (315, aqua, 'Adaptive display  ·  dots mark reads')]:
        line(xx, 363, xx+32, 363, color, 4)
        label(xx+44, 369, text, 16, '#e5eff7')
    line(40, 391, 1000, 391)
    a = stats['adaptive']
    label(40, 430, 'ALL 150 TRACES', 15, light, 700)
    label(40, 459, 'Compared with 1 Hz', 15)
    for xx, text, sub in [(315, f"{float(a['saved_pct']):.2f}%", 'less serial payload'),
                          (560, f"{float(a['mae']):.3f}°C", 'CPU temperature MAE'),
                          (806, f"{a['missed']} / {int(a['events']):,}", 'events missed')]:
        label(xx, 437, text, 27, '#ffffff' if xx != 806 else gold, 700)
        label(xx, 466, sub, 15)
    return '\n'.join(pieces + ['</g></svg>', ''])


if __name__ == '__main__':
    (ROOT/'docs/overview.svg').write_text(figure(), encoding='utf-8')
