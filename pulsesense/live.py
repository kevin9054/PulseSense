"""Windows host loop. Research replays do not require USB or psutil."""
import argparse
from contextlib import ExitStack
import csv
from pathlib import Path
import time

from .core import POLICIES, Sample, Scheduler
from .sources import Sensors


def select_port(ports, requested):
    if requested:
        return requested if any(p.device == requested for p in ports) else None
    matches = [p.device for p in ports if '343' in (p.description or '')]
    if len(matches) > 1:
        raise SystemExit('有多個 CH343，請用 --port COM6 明確指定')
    return matches[0] if matches else None


def handshake(usb):
    for _ in range(16):
        if usb.readline().strip() == b'PCMON1':
            return True
    return False


def stream(args, usb, log):
    sensors = Sensors(args.log_dir)
    plan = Scheduler(args.policy)
    t0 = due = time.monotonic()
    cpu0 = time.process_time()
    count = sent = 0
    while args.seconds is None or due - t0 < args.seconds:
        time.sleep(max(0, due - time.monotonic()))
        start = time.monotonic()
        x, status = sensors.sample()
        gap = plan.observe(start - t0, x)
        frame = x.packet()
        if usb:
            if usb.in_waiting:
                usb.read(usb.in_waiting)
            if usb.write(frame) != len(frame):
                raise OSError('USB 傳送不完整')
            sent += len(frame)
        end = time.monotonic()
        if log:
            log.writerow([count, round(start - t0, 4), *x, status.split(':')[0],
                          gap, len(frame), round((end - start) * 1000, 2)])
        print(f'{start-t0:7.2f}s  CPU {x[:3]}  GPU {x[3:6]}  RAM/VRAM {x[6:]}'
              f'  {status}  next={gap}s', flush=True)
        count += 1
        # Preserve the nominal grid under small jitter. Never burst to catch up.
        due = due + gap if end < due + gap else end + 0.05
    print(f'共 {count} 筆，送出 {sent} bytes，Python 程序 CPU {time.process_time()-cpu0:.3f}s')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--policy', choices=POLICIES, default='adaptive')
    p.add_argument('--port', help='明確指定已確認的序列埠，如 COM6')
    p.add_argument('--log-dir', type=Path, help='LHM CSV 所在資料夾或其檔案')
    p.add_argument('--check', action='store_true', help='不開啟序列埠')
    p.add_argument('--seconds', type=int, help='取樣的時間範圍，單位為秒')
    p.add_argument('--record', type=Path, help='寫入新的本機紀錄，用於 1 Hz 重播')
    args = p.parse_args()
    if args.log_dir and args.log_dir.is_file():
        args.log_dir = args.log_dir.parent
    if args.seconds is not None and args.seconds <= 0:
        p.error('請指定正整數秒數')
    if args.record and not (args.check and args.policy == 'fixed1'):
        p.error('參考紀錄限定 --check --policy fixed1')
    print('PulseSense |', args.policy, '| -1 表示無資料 | Ctrl+C 停止')
    if args.check:
        with ExitStack() as stack:
            log = None
            if args.record:
                args.record.parent.mkdir(parents=True, exist_ok=True)
                f = stack.enter_context(args.record.open('x', newline='', encoding='utf-8', buffering=1))
                log = csv.writer(f, lineterminator='\n')
                log.writerow(['tick', 'seconds', *Sample._fields, 'source', 'gap', 'bytes', 'work_ms'])
            stream(args, None, log)
        return

    import serial
    from serial.tools.list_ports import comports
    while True:
        try:
            port = select_port(comports(), args.port)
            if not port:
                print('等待 CH343，若未辨識請用 --port 指定。', flush=True)
            else:
                with serial.Serial(port, 115200, timeout=0.5, write_timeout=1) as usb:
                    if not handshake(usb):
                        raise SystemExit(f'{port} 未收到 PCMON1。請確認韌體與埠號，未傳送資料。')
                    print(port, '已連線')
                    stream(args, usb, None)
                    return
        except (serial.SerialException, OSError) as error:
            print('USB 連線中斷或忙碌，稍後重試。', error)
        time.sleep(2)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('已停止')
