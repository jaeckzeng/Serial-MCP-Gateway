import sys
import os
import threading
import win32service, win32serviceutil, servicemanager
import uvicorn
from gateway.api import create_app
from gateway.runtime import Manager
from gateway.control import init, read, KEYS, CONFIG, control


class Service(win32serviceutil.ServiceFramework):
    _svc_name_='SerialMCPGateway'
    _svc_display_name_='Serial MCP Gateway'

    def __init__(self,args):
        super().__init__(args)
        self.done=threading.Event()
        self.server=None

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING,waitHint=60000)
        self.done.set()
        if self.server:
            self.server.should_exit=True

    def SvcDoRun(self):
        manager=Manager()
        try:
            init()
            config=read(CONFIG)
            manager.apply(config['rows'])
            app=create_app(manager,read(KEYS),config['port'])
            self.server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=config['port'],
                access_log=False,log_config=None,ws='none',lifespan='on',timeout_graceful_shutdown=3))
            thread=threading.Thread(target=control,args=(manager,self.done),daemon=True)
            thread.start()
            if not self.done.is_set():
                self.server.run()
        except BaseException as exc:
            servicemanager.LogErrorMsg('SerialMCPGateway: '+type(exc).__name__)
            raise
        finally:
            self.done.set()
            manager.apply([])


if __name__=='__main__':
    if sys.stderr is None:
        sys.stdout=sys.stderr=open(os.devnull,'w')
    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(Service)
    servicemanager.StartServiceCtrlDispatcher()
