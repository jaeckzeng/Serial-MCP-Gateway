import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from .binding import inventory, windows_instances, normalize
from .core import Link, Fault, require

HOME = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path.cwd()


def devices():
    from serial.tools.list_ports import comports
    ports=list(comports())
    nodes=windows_instances()
    return inventory(ports,nodes)


def resolve(uid):
    matches = [d['device'] for d in devices() if d['uid']==uid]
    require(len(matches)==1, 'AMBIGUOUS' if matches else 'NOT_FOUND')
    return matches[0]


def worker(link, stop):
    import serial
    c = link.cfg
    while not stop.is_set():
        try:
            name = resolve(c['uid'])
            with serial.Serial(name, c['baud'], bytesize=c.get('bits',8), parity=c.get('parity','N'),
                               stopbits=c.get('stop',1), rtscts=c.get('flow')=='RTS/CTS',
                               xonxoff=c.get('flow')=='XON/XOFF', timeout=.02, write_timeout=.5) as physical:
                require(resolve(c['uid'])==name, 'DEVICE_CHANGED')
                with subprocess.Popen([str(HOME/'gateway_bridge.exe'), c['serial'],normalize(c.get('target'))],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      creationflags=subprocess.CREATE_NO_WINDOW,bufsize=0) as child:
                    pump(link,physical,child,stop)
        except Fault as e:
            link.error = str(e)
        except Exception as e:
            link.error = type(e).__name__
        stop.wait(2)


def pump(link, physical, child, stop):
    failed = threading.Event()
    txq = queue.Queue(64)
    threads = []

    def human():
        try:
            while not failed.is_set():
                packet = child.stdout.read(4096)
                if not packet:
                    break
                try:
                    if not link.send(packet,'human')['complete']:
                        link.error = 'PARTIAL_TX'
                        break
                except Fault as e:
                    if str(e) not in ('BUSY','TX_DENIED'):
                        break
        finally:
            failed.set()

    def deliver():
        try:
            while not failed.is_set():
                try:
                    chunk = txq.get(timeout=.1)
                except queue.Empty:
                    continue
                if child.stdin.write(chunk) != len(chunk):
                    link.dropped += len(chunk)
                    break
        except OSError:
            link.dropped += len(chunk)
        finally:
            failed.set()

    try:
        name = child.stdout.readline(32).strip().decode('ascii')
        require(name!='BUSY', 'COM_BUSY')
        require(name!='RENAME_FAILED','COM_RENAME_FAILED')
        require(not link.cfg.get('target') or name==link.cfg['target'],'COM_MISMATCH')
        require(name.startswith('COM') and name[3:].isdigit(), 'VIRTUAL_DRIVER')
        link.virtual = name
        link.attach(physical,dict(device=physical.port,**physical.get_settings()))
        for fn in (human,deliver):
            t = threading.Thread(target=fn, daemon=True)
            t.start()
            threads.append(t)
        while not stop.is_set() and not failed.is_set():
            data = physical.read(min(4096,physical.in_waiting or 1))
            if data:
                link.rx.append(data)
                try:
                    txq.put_nowait(data)
                except queue.Full:
                    link.dropped += len(data)
                    raise Fault('VIRTUAL_OVERFLOW')
        if failed.is_set():
            raise Fault('BRIDGE_LOST')
    finally:
        failed.set()
        link.detach()
        link.virtual = None
        child.stdin.close()
        try:
            child.wait(4)
        except subprocess.TimeoutExpired:
            child.kill()
        for t in threads:
            t.join(1)


def validate(rows):
    require(len(rows)<=16, 'MEMORY_BUDGET')
    names=[normalize(row['target']) for row in rows if row.get('target')]
    require(len(names)==len(set(names)), 'COM_DUPLICATE')
    for row in rows:
        require(not row.get('target') or row['target']==normalize(row['target']),'COM_RANGE')
    for field in ('alias','serial','uid'):
        require(len({c[field].casefold() for c in rows})==len(rows), 'DUPLICATE')
    for c in rows:
        require(0<len(c['alias'])<=64 and 0<c['baud']<=4000000, 'CONFIG')
        require(c['mode'] in ('read','human','shared','lease'), 'MODE')
        require(c.get('bits',8) in (5,6,7,8) and c.get('parity','N') in ('N','E','O')
                and c.get('stop',1) in (1,2), 'FORMAT')


class Manager:
    def __init__(self):
        self.links = {}
        self.tasks = {}

    def apply(self,rows):
        validate(rows)
        current = {c['alias']:c for c in rows}
        for name,link in list(self.links.items()):
            if current.get(name)==link.cfg:
                continue
            if name in self.tasks:
                stop,t = self.tasks[name]
                stop.set()
                t.join(42)
                require(not t.is_alive(),'STOP_TIMEOUT')
                del self.tasks[name]
            del self.links[name]
        for name,c in current.items():
            if name not in self.links:
                self.links[name] = link = Link(c)
                if c.get('enabled',True):
                    done = threading.Event()
                    t = threading.Thread(target=worker,args=(link,done),daemon=True)
                    self.tasks[name] = done,t
                    t.start()
