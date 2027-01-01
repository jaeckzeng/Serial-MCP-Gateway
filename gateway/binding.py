"""Conservative Windows USB identity fallback and explicit COM reservations."""
import hashlib
import re
import sys

from .core import require


def normalize(value):
    if value in ('', None):
        return ''
    text = str(value).strip().upper()
    if text.startswith('COM'):
        text = text[3:]
    require(re.fullmatch('[1-9][0-9]{0,2}',text) and int(text)<=256,'COM_RANGE')
    return 'COM'+text


def windows_instances():
    """Only present USB nodes. Ignore detached registry remnants and ambiguous names."""
    import ctypes
    import winreg
    result = {}
    cm = ctypes.WinDLL('cfgmgr32')
    def children(key):
        for n in range(winreg.QueryInfoKey(key)[0]):
            yield winreg.EnumKey(key,n)
    for bus in ('USB','FTDIBUS'):
        try:
            base=winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Enum\\'+bus)
        except OSError:
            continue
        with base:
            for model in children(base):
                if 'VID_' not in model.upper(): continue
                try:
                    with winreg.OpenKey(base,model) as parent:
                        ids=list(children(parent))
                except OSError:
                    continue
                for ident in ids:
                    instance='\\'.join((bus,model,ident)).upper()
                    dev=ctypes.c_ulong()
                    if cm.CM_Locate_DevNodeW(ctypes.byref(dev),ctypes.c_wchar_p(instance),0):
                        continue
                    try:
                        with winreg.OpenKey(base,'\\'.join((model,ident,'Device Parameters'))) as key:
                            name=winreg.QueryValueEx(key,'PortName')[0].upper()
                    except OSError:
                        continue
                    buf=ctypes.create_unicode_buffer(4096)
                    size=ctypes.c_ulong(ctypes.sizeof(buf))
                    rc=cm.CM_Get_DevNode_Registry_PropertyW(dev,36,None,buf,ctypes.byref(size),0)
                    result.setdefault(name,[]).append((instance,buf.value if rc==0 else ''))
    return result


def inventory(ports, instances):
    result=[]
    for p in ports:
        if p.vid is None or p.pid is None or (p.vid,p.pid)==(0x1209,1):
            continue
        prefix=f'{p.vid:04X}:{p.pid:04X}'
        serial=p.serial_number
        location=p.location or ''
        instance=''
        matches=instances.get(p.device.upper(),[])
        if len(matches)==1: instance=matches[0][0]
        if serial and '&' not in serial:
            uid=prefix+':'+serial
            kind='serial'
        else:
            matches=instances.get(p.device.upper(),[])
            if len(matches)!=1: continue
            instance,path=matches[0]
            if f'VID_{p.vid:04X}' not in instance or f'PID_{p.pid:04X}' not in instance:
                continue
            location=path or location
            kind='location' if location else 'instance'
            fingerprint=(instance+'|'+location).upper().encode()
            uid=prefix+':@'+hashlib.sha256(fingerprint).hexdigest()
        result.append(dict(device=p.device,label=p.description,uid=uid,kind=kind,
                           location=location,instance=instance))
    return result


def occupied():
    if sys.platform!='win32': return set()
    import winreg
    from serial.tools.list_ports import comports
    used={p.device.upper() for p in comports()}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Control\COM Name Arbiter') as key:
            mask=winreg.QueryValueEx(key,'ComDB')[0]
        used.update('COM'+str(i+1) for i in range(min(256,len(mask)*8)) if mask[i//8] & (1<<(i%8)))
    except OSError:
        pass  # final, non-forced reservation happens in the Windows adapter
    return used


def check_changes(rows,previous,live,used):
    old={c['serial']:c for c in previous}
    for c in rows:
        name=normalize(c.get('target'))
        prior=old.get(c['serial'],{})
        if name and name!=prior.get('target') and name!=live.get(c['serial']):
            require(name not in used,'COM_BUSY')
