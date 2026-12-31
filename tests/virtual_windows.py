"""Exercise packaged adapter on an isolated runner with no real serial device."""
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
import serial
from serial.tools.list_ports import comports
from gateway.core import Link, Fault
from gateway.runtime import pump

if os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
    raise RuntimeError('hosted runner only')


class Backend:
    port='synthetic'
    def __init__(self):
        self.cv=threading.Condition()
        self.rx=bytearray()
        self.tx=bytearray()

    def get_settings(self):
        return dict(baudrate=115200)

    def write(self,data):
        with self.cv:
            self.tx.extend(data)
            self.cv.notify_all()
            return len(data)

    @property
    def in_waiting(self):
        return len(self.rx)

    def read(self,n):
        with self.cv:
            if not self.rx:self.cv.wait(.01)
            part=bytes(self.rx[:n])
            del self.rx[:n]
            return part


def check(path):
    seed='SL'+secrets.token_hex(5).upper()
    backend=Backend()
    link=Link(dict(alias='test',mode='shared'))
    stop=threading.Event()
    errors=[]
    before={p.device for p in comports()}
    with subprocess.Popen([path,seed],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0) as proc:
        def run():
            try:
                pump(link,backend,proc,stop)
            except Exception as exc:
                errors.append(exc)
        worker=threading.Thread(target=run)
        worker.start()
        try:
            for _ in range(400):
                if link.port or errors:break
                time.sleep(.1)
            assert not errors and link.port,errors
            matches=[p for p in comports() if p.device==link.virtual and p.device not in before and
                     p.vid==0x1209 and p.pid==1]
            assert len(matches)==1,'No unique new CDC COM'
            with serial.Serial(link.virtual,115200,timeout=4,write_timeout=3) as port:
                time.sleep(.25)
                for n in (1,2,63,64,65,512,4096):
                    data=os.urandom(n)+b'\x00\xff'
                    with backend.cv:
                        backend.rx.extend(data)
                        backend.cv.notify_all()
                    assert port.read(len(data))==data,('RX',n,link.status())
                    assert bytes.fromhex(link.rx.read(tail=True,limit=len(data),encoding='hex')['data'])==data
                    port.write(data)
                    with backend.cv:
                        assert backend.cv.wait_for(lambda:len(backend.tx)>=len(data),4)
                        assert backend.tx==data
                        backend.tx.clear()
                key=link.reserve(15)['lease_id']
                port.write(b'no')
                for _ in range(100):
                    if link.blocked:break
                    time.sleep(.02)
                assert link.blocked==2
                assert link.send(b'yes','ai',key)['written']==3
                link.release(key)
                time.sleep(.1)
                assert backend.tx==b'yes'
                print('PASS bridge',link.virtual,link.rx.end,link.sent,link.dropped,link.blocked)
        finally:
            stop.set()
            worker.join(8)
            if worker.is_alive():proc.kill()
            assert not errors,errors

for _ in range(2):
    check(str(Path(sys.argv[1]).resolve()))
