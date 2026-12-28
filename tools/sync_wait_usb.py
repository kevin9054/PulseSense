"""Keep the three firmware sources in the standalone offline exporter in sync."""
import argparse
import json
from pathlib import Path

HTML = Path(__file__).with_name('PulseSense_WAIT_USB.html')
FIRMWARE = HTML.parent.parent / 'firmware'
FILES = {
    'fixed': 'PCMonitor/PCMonitor.ino',
    'touch': 'PulseSenseTouch/PulseSenseTouch.ino',
    'player': 'WaitPlayer.h',
}
BEGIN = '// BEGIN bundled firmware (python tools/sync_wait_usb.py)'
END = '// END bundled firmware'


def synced(html):
    if html.count(BEGIN) != 1 or html.count(END) != 1:
        raise ValueError('Expected one firmware block')
    start = html.index(BEGIN) + len(BEGIN)
    end = html.index(END, start)
    lines = ['let sources = {']
    for key, path in FILES.items():
        source = (FIRMWARE / path).read_text(encoding='utf-8')
        lines.append(f'  {key}: [')
        for line in source.splitlines(keepends=True):
            # Quoting each line separately keeps diffs readable. Escape HTML end tags.
            literal = json.dumps(line, ensure_ascii=False).replace('</', r'<\/')
            lines.append(f'    {literal},')
        lines.append("  ].join(''),")
    lines.append('};')
    return html[:start] + '\n' + '\n'.join(lines) + '\n' + html[end:]


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='Fail if embedded sources are stale')
    args = cli.parse_args()
    before = HTML.read_text(encoding='utf-8')
    after = synced(before)
    if before != after:
        if args.check:
            raise SystemExit('Run python tools/sync_wait_usb.py to refresh the offline exporter.')
        HTML.write_text(after, encoding='utf-8', newline='\n')
