"""In-memory UI fixture. No serial, file, service, or network operations."""
from copy import deepcopy
from .binding import check_changes
from .renumber import plan
from .runtime import validate

class Demo:
    def __init__(self):
        self.ports=[
            dict(device='COM11',label='FT232R USB UART',uid='0403:6001:DEMO01',kind='serial',location='1-2',instance='USB / FT232R / 01'),
            dict(device='COM5',label='USB-SERIAL CH340',uid='1A86:7523:@port3',kind='location',location='USBROOT(0) → USB(3)',instance='USB / CH340 / 03'),
            dict(device='COM8',label='USB-SERIAL CH340',uid='1A86:7523:@port4',kind='location',location='USBROOT(0) → USB(4)',instance='USB / CH340 / 04')]
        self.rows=[dict(alias=name,uid=d['uid'],serial=f'SL000000000{i}',enabled=i!=1,
                        target=('COM21','COM22','')[i],baud=(115200,921600,115200)[i],
                        bits=8,parity='N',stop=1,flow='None',mode=('read','shared','lease')[i])
                   for i,(name,d) in enumerate(zip(('Camera UART','Sensor A','Sensor B'),self.ports))]
        self.revision=0

    def __call__(self,command,**kw):
        physical={d['uid']:d['device'] for d in self.ports}
        used=set(physical.values())|{'COM1','COM2'}
        targets={c.get('target') for c in self.rows}
        live={}
        for row in self.rows:
            if row['enabled']:
                name=row.get('target') or next('COM'+str(i) for i in range(3,257) if 'COM'+str(i) not in used|targets)
                live[row['serial']]=name
                used.add(name)
        if command=='devices':return deepcopy(dict(devices=self.ports,used=sorted(used)))
        if command=='renumber':
            old,new=plan(kw,self.rows,self.ports,used)
            for d in self.ports:
                if d['device']==old:d['device']=new
            return dict(device=new,warning=False)
        if command=='save':
            validate(kw['rows'])
            check_changes(kw['rows'],self.rows,live,used)
            self.rows=deepcopy(kw['rows'])
            self.revision+=1
            return self('status')
        states=[]
        for i,c in enumerate(self.rows):
            on=c['enabled']
            states.append(dict(**c,connected=on,virtual=live.get(c['serial']),generation=int(on),
                error=None,actual=dict(device=physical[c['uid']]),rx=(i+1)*8276 if on else 0,
                tx=192 if on else 0,blocked=0,dropped=0,leased=False))
        return deepcopy(dict(config=dict(rows=self.rows,port=8765,revision=self.revision),status=states))
