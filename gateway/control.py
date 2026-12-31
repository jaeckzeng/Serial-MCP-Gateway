import json
import os
import secrets
import threading
from pathlib import Path
from multiprocessing.connection import Client, Listener
from .core import Fault, require
from .binding import occupied, check_changes
from .runtime import devices, validate

ROOT=Path(os.environ.get('PROGRAMDATA','.'))/'SerialMCPGateway'
PIPE=r'\\.\pipe\SerialMCPGateway-v1'
CONFIG=ROOT/'config.json'
KEYS=ROOT/'access.json'


def save(file,obj):
    temp=file.with_suffix('.new')
    temp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8')
    os.replace(temp,file)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def init():
    if not KEYS.exists():
        save(KEYS,{k:secrets.token_urlsafe(32) for k in ('read','write','ipc')})
    if not CONFIG.exists():
        save(CONFIG,dict(rows=[],port=8765))


def request(command,**kw):
    with Client(PIPE,family='AF_PIPE',authkey=read(KEYS)['ipc'].encode()) as conn:
        conn.send_bytes(json.dumps(dict(command=command,**kw)).encode())
        if not conn.poll(48):
            raise TimeoutError()
        reply=json.loads(conn.recv_bytes(262144))
        if 'fault' in reply:
            raise Fault(reply['fault'])
        return reply


def execute(manager,msg):
    cmd=msg['command']
    config=read(CONFIG)
    if cmd=='save':
        rows=msg['rows']
        validate(rows)
        require(msg['revision']==config.get('revision',0),'STALE_CONFIG')
        check_changes(rows,config['rows'],{x.cfg['serial']:x.virtual for x in manager.links.values()},occupied())
        new=dict(config,rows=rows,revision=config.get('revision',0)+1)
        try:
            manager.apply(rows)
            save(CONFIG,new)
        except Exception:
            manager.apply(config['rows'])
            raise
        config=new
    elif cmd=='revoke':
        link=manager.links[msg['alias']]
        with link.tx:
            link.lease=None
    elif cmd=='renumber':
        from .renumber import move
        return move(msg,config['rows'])
    elif cmd=='devices':
        return dict(devices=devices(),used=sorted(occupied()))
    elif cmd!='status':
        raise Fault('COMMAND')
    return dict(config=config,status=[v.status() for v in manager.links.values()])


def control(manager,done):
    # AF_PIPE uses the service process default DACL. Authenticate both peers
    # before accepting any JSON. No unpickling of client-supplied messages.
    from multiprocessing.connection import deliver_challenge, answer_challenge
    import win32pipe,win32file,win32security,pywintypes
    from multiprocessing.connection import PipeConnection
    key=read(KEYS)['ipc'].encode()
    sec=pywintypes.SECURITY_ATTRIBUTES()
    sid=(ROOT/'owner.sid').read_text(encoding='ascii').strip()
    win32security.ConvertStringSidToSid(sid)
    sec.SECURITY_DESCRIPTOR=win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
        f'D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGW;;;{sid})',1)
    while not done.is_set():
        pipe=win32pipe.CreateNamedPipe(PIPE,win32pipe.PIPE_ACCESS_DUPLEX|win32file.FILE_FLAG_OVERLAPPED|0x80000,
            win32pipe.PIPE_TYPE_MESSAGE|win32pipe.PIPE_READMODE_MESSAGE|0x8,1,65536,65536,2000,sec)
        try:
            import _winapi
            try:
                ov=_winapi.ConnectNamedPipe(int(pipe),overlapped=True)
                while _winapi.WaitForSingleObject(ov.event,300)==258:
                    if done.is_set():
                        ov.cancel()
                        return
                ov.GetOverlappedResult(True)
            except OSError as e:
                if e.winerror!=535: raise
            handle=pipe.Detach()
            pipe=None
            with PipeConnection(handle) as conn:
                deliver_challenge(conn,key)
                answer_challenge(conn,key)
                if not conn.poll(3):
                    continue
                try:
                    response=execute(manager,json.loads(conn.recv_bytes(65536)))
                except Exception as exc:
                    response=dict(fault=str(exc) if isinstance(exc,Fault) else type(exc).__name__)
                conn.send_bytes(json.dumps(response).encode())
        except Exception:
            done.wait(.1)
        finally:
            if pipe is not None: pipe.Close()
