"""PC Monitor 1.2. Read local LHM logs only; never change them."""
import csv, math, os, subprocess, sys, time
from pathlib import Path
import psutil

def number(x):
    try:
        v = float(x.strip().replace(',', '.'))
        return round(v) if math.isfinite(v) and 0 <= v <= 999 else -1
    except (ValueError, TypeError):
        return -1

def parse_log(path):
    with path.open('rb') as f:
        head = [f.readline().decode('utf-8-sig',errors='replace') for _ in range(2)]
        offset = f.tell()
        f.seek(max(offset, f.seek(0,2)-262144))
        tail=f.read().splitlines(keepends=True)
    delim=';' if head[0].count(';')>head[0].count(',') else ','
    def row(s):
        return [x.strip().lower() for x in next(csv.reader([s],delimiter=delim))]
    ids,names=map(row,head)
    if sum('/' in x for x in names)>sum('/' in x for x in ids): ids,names=names,ids
    if len(ids)!=len(names): raise ValueError('CSV 標題尚未完整')
    for line in reversed(tail):
        if not line.strip() or not line.endswith((b'\r',b'\n')): continue
        values=row(line.decode('utf-8',errors='replace'))
        if len(values)>=len(ids): break
    else: raise ValueError('等候第一筆完整資料')
    def pick(hw,kind,*labels):
        for label in labels:
            for ident,name,v in zip(ids,names,values):
                if hw in ident and '/'+kind+'/' in ident and name==label and number(v)>=0:
                    return number(v)
        return -1
    return [pick('cpu','temperature','core (tctl/tdie)','cpu (tctl/tdie)','tctl/tdie','cpu package'),
            pick('cpu','load','cpu total'),pick('cpu','power','package','cpu package'),
            pick('nvidia','temperature','gpu core'),pick('nvidia','load','gpu core'),
            pick('nvidia','power','gpu package','gpu power'),-1,pick('nvidia','load','gpu memory')]

def folders():
    paths=[Path(__file__).resolve().parent,Path(r'C:\PCMonitor\LibreHardwareMonitor')]
    if len(sys.argv)>1 and sys.argv[1] and sys.argv[1]!='--check':
        p=Path(sys.argv[1])
        paths.insert(0,p if p.is_dir() else p.parent)
    for p in psutil.process_iter(['name','exe']):
        if (p.info['name'] or '').lower()=='librehardwaremonitor.exe' and p.info['exe']:
            paths.append(Path(p.info['exe']).parent)
    return set(paths)

def latest(paths):
    best=0
    chosen=None
    for folder in paths:
        try:
            for p in folder.glob('LibreHardwareMonitor*.csv'):
                stamp=p.stat().st_mtime
                if stamp>best: best,chosen=stamp,p
        except OSError: continue
    if chosen is None: raise ValueError('找不到 CSV。請開啟 Log Sensors，或把最新 CSV 拖到 Start.cmd 上。')
    if time.time()-best>6: raise ValueError('CSV 已超過 6 秒未更新。請確認 Log Sensors 和 1s 間隔。')
    return chosen,parse_log(chosen)

def nvidia():
    exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'nvidia-smi.exe'
    if not exe.is_file(): return [-1]*4
    try:
        out=subprocess.check_output([str(exe),'--query-gpu=name,temperature.gpu,utilization.gpu,power.draw,memory.used,memory.total',
              '--format=csv,noheader,nounits'],stderr=subprocess.DEVNULL,timeout=1.6)
        for fields in csv.reader(out.decode(errors='replace').splitlines()):
            if len(fields)==6 and '4070' in fields[0]:
                try: mem=number(str(100*float(fields[4])/float(fields[5])))
                except (ZeroDivisionError,ValueError): mem=-1
                return [number(x) for x in fields[1:4]]+[mem]
    except (OSError,subprocess.SubprocessError): pass
    return [-1]*4

def sample(paths):
    cpu=round(psutil.cpu_percent())
    try:
        path,a=latest(paths)
        status='CSV OK  '+path.name
        if a[0]<0 or a[2]<0: status+='  CPU 溫度或功耗缺值，請檢查 LHM'
    except (OSError,ValueError,csv.Error,StopIteration) as e:
        status='備援模式  '+str(e)
        a=[-1]*8
    if a[1]<0: a[1]=cpu
    a[6]=round(psutil.virtual_memory().percent)
    if any(a[i]<0 for i in (3,4,5,7)):
        for i,v in zip((3,4,5,7),nvidia()):
            if a[i]<0:a[i]=v
    return status,a

def packet(a):
    return ('M,'+','.join(map(str,a))+'\n').encode('ascii')

def run(usb):
    psutil.cpu_percent()
    paths=folders()
    previous=None
    count=0
    while True:
        start=time.monotonic()
        if count and count%15==0: paths=folders()
        status,a=sample(paths)
        if status!=previous: print(status,flush=True)
        previous=status
        if usb:
            if usb.in_waiting: usb.read(usb.in_waiting)
            usb.write(packet(a))
        print(time.strftime('%H:%M:%S'),'CPU',a[:3],'GPU',a[3:6],'RAM/VRAM %',a[6:],flush=True)
        count+=1
        time.sleep(max(0,1-time.monotonic()+start))

def main():
    print('PC Monitor 1.2 | CSV + psutil + NVIDIA | -1 表示無資料 | Ctrl+C 停止')
    if '--check' in sys.argv:
        print('只檢查感測器，不連接 USB')
        run(None)
        return
    import serial
    from serial.tools.list_ports import comports
    ports={p.device.upper():p.description for p in comports()}
    print(ports)
    port='COM6'
    if '343' not in ports.get(port,''):
        port=input('輸入 ESP32 的 COM 埠，例如 COM6 > ').strip().upper()
        if port.isdigit():port='COM'+port
    if port not in ports: raise SystemExit('找不到該埠，請檢查 USB。')
    try:
        with serial.Serial(port,115200,timeout=0.5,write_timeout=2) as usb:
            print('等待',port,'回應…')
            for _ in range(20):
                if usb.readline().strip()==b'PCMON1': break
            else: raise SystemExit('未收到 PCMON1，請確認 COM 埠及 ESP32 韌體。')
            print('已連線。CPU/GPU 依序為溫度、使用率、功耗。')
            run(usb)
    except serial.SerialException as e: print('請先關閉其他占用 COM 埠的程式。',e)

if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: pass
