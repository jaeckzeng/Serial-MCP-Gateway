"""Local management IPC only. Never bind a registry key from client text."""
import ctypes
import re
import time
from .binding import normalize, occupied, windows_instances
from .core import Fault, require


def plan(msg, rows, online, used):
    uid, old, new=msg['uid'],normalize(msg['old']),normalize(msg['target'])
    require(old and new and old!=new,'COM_RANGE')
    selected=[d for d in online if d['uid']==uid]
    require(len(selected)==1 and selected[0]['device'].upper()==old,'DEVICE_CHANGED')
    require(not any(r['uid']==uid and r.get('enabled',True) for r in rows),'STOP_MAPPING')
    require(not any(r.get('target')==new for r in rows),'COM_DUPLICATE')
    require(new not in used,'COM_BUSY')
    return old,new


def move(msg,rows):
    from .runtime import devices
    import winreg, win32file
    old,new=plan(msg,rows,devices(),occupied())
    def node():
        matches=windows_instances().get(old,[])
        require(len(matches)==1,'NO_INSTANCE')
        instance=matches[0][0]
        require(instance.startswith(('USB\\','FTDIBUS\\')) and 'VID_1209&PID_0001' not in instance,'NO_INSTANCE')
        return instance
    instance=node()
    require(instance==msg.get('instance'),'DEVICE_CHANGED')
    cm=ctypes.WinDLL('cfgmgr32')
    db=ctypes.WinDLL('msports')
    dev=ctypes.c_ulong()
    handle=ctypes.c_void_p()
    require(cm.CM_Locate_DevNodeW(ctypes.byref(dev),ctypes.c_wchar_p(instance),0)==0,'DEVICE_CHANGED')
    path='SYSTEM\\CurrentControlSet\\Enum\\'+instance
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as key:
            require(winreg.QueryValueEx(key,'ClassGUID')[0].lower()=='{4d36e978-e325-11ce-bfc1-08002be10318}','NO_INSTANCE')
        params=winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path+'\\Device Parameters',0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE)
    except OSError:
        raise Fault('NO_INSTANCE')
    with params:
        require(winreg.QueryValueEx(params,'PortName')[0].upper()==old,'DEVICE_CHANGED')
        require(db.ComDBOpen(ctypes.byref(handle))==0,'COM_DATABASE')
        try:
            forced=ctypes.c_int()
            require(db.ComDBClaimPort(handle,int(new[3:]),0,ctypes.byref(forced))==0,'COM_BUSY')
            changed=disabled=False
            def wait_name(name):
                for _ in range(35):
                    if any(x['uid']==msg['uid'] and x['device'].upper()==name for x in devices()):
                        return True
                    time.sleep(.2)
                return False
            try:
                require(node()==instance,'DEVICE_CHANGED')
                try:
                    test=win32file.CreateFile('\\\\.\\'+old,0xC0000000,0,None,3,0,None)
                    test.Close()
                except Exception:
                    raise Fault('PORT_IN_USE')
                require(cm.CM_Disable_DevNode(dev,0)==0,'STOP_FAILED')
                disabled=True
                winreg.SetValueEx(params,'PortName',0,winreg.REG_SZ,new)
                changed=True
                require(cm.CM_Enable_DevNode(dev,0)==0,'START_FAILED')
                disabled=False
                require(wait_name(new),'VERIFY_FAILED')
            except Exception:
                try:
                    if changed:
                        if not disabled:
                            require(cm.CM_Disable_DevNode(dev,0)==0,'ROLLBACK')
                            disabled=True
                        winreg.SetValueEx(params,'PortName',0,winreg.REG_SZ,old)
                    if disabled:
                        require(cm.CM_Enable_DevNode(dev,0)==0,'ROLLBACK')
                        require(wait_name(old),'ROLLBACK')
                except Exception:
                    if disabled: cm.CM_Enable_DevNode(dev,0)
                    raise Fault('ROLLBACK')
                db.ComDBReleasePort(handle,int(new[3:]))
                raise
            warning=db.ComDBReleasePort(handle,int(old[3:]))!=0
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path,0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as key:
                    label=winreg.QueryValueEx(key,'FriendlyName')[0]
                    updated=re.sub(r'\('+old+r'\)$','('+new+')',label,flags=re.I)
                    if updated!=label: winreg.SetValueEx(key,'FriendlyName',0,winreg.REG_SZ,updated)
            except OSError:
                warning=True
            return dict(device=new,warning=warning)
        finally:
            db.ComDBClose(handle)
