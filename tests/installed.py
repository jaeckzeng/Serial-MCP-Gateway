"""Hosted acceptance. Synthetic USB adapters use a distinct, test-only PID."""
import asyncio
import json
import os
import secrets
import subprocess
import sys
from contextlib import AsyncExitStack
import httpx
import serial
from serial.tools.list_ports import comports
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from gateway.control import request,read,KEYS

def serial_id():
    return 'SL'+secrets.token_hex(5).upper()


async def test():
    assert os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
    adapters=[]
    rows=[]
    initial=request('status')
    assert not initial['config']['rows']
    baseline={p.device for p in comports()}
    try:
        for i in range(2):
            seed=serial_id()
            p=subprocess.Popen([sys.argv[1],seed],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
            adapters.append(p)
            name=p.stdout.readline(32).strip().decode('ascii')
            assert name.startswith('COM') and name not in baseline
            found=[d for d in request('devices')['devices'] if d['device']==name and d['uid'].upper()=='1209:0002:'+seed]
            if len(found)!=1:
                print('synthetic match count',len(found),[(x.vid,x.pid,bool(x.serial_number),x.serial_number==seed) for x in comports() if x.device==name])
                raise RuntimeError('synthetic identity not unique')
            from gateway.binding import inventory, windows_instances
            physical=next(q for q in comports() if q.device==name)
            physical.serial_number=None
            path_uid=inventory([physical],windows_instances())[0]['uid']
            assert ':@' in path_uid
            if i==0:
                assert found[0]['instance']
                msg=dict(uid=found[0]['uid'],instance=found[0]['instance'])
                assert request('renumber',old=name,target='COM85',**msg)['device']=='COM85'
                physical.device='COM85'
                assert inventory([physical],windows_instances())[0]['uid']==path_uid
                print('PASS no-serial path remains stable after port change',flush=True)
                assert request('renumber',old='COM85',target=name,**msg)['device']==name
                print('PASS synthetic physical renumber',name,'COM85',name,flush=True)
            rows.append(dict(target='COM81' if i==0 else '',alias='board'+str(i),serial=serial_id(),uid=found[0]['uid'],
                             mode='shared',enabled=True,baud=115200,bits=8,parity='N',stop=1,flow='None'))
        reserved={p.device for p in comports()}
        request('save',revision=initial['config'].get('revision',0),rows=rows)
        for _ in range(90):
            status=request('status')['status']
            if len(status)==2 and all(r['connected'] for r in status):break
            await asyncio.sleep(.5)
        else:
            raise RuntimeError([(r['connected'],r['error']) for r in status])
        assert len(set(r['virtual'] for r in status))==2
        async with AsyncExitStack() as stack:
            clients=[]
            for scope in ('read','write'):
                http=await stack.enter_async_context(httpx.AsyncClient(trust_env=False,headers={'Authorization':'Bearer '+read(KEYS)[scope]}))
                r,w,_=await stack.enter_async_context(streamable_http_client('http://127.0.0.1:8765/mcp',http_client=http))
                client=await stack.enter_async_context(ClientSession(r,w))
                await client.initialize()
                clients.append(client)
            async def call(idx,tool,**params):
                result=await clients[idx].call_tool('serial_'+tool,params)
                assert not result.isError
                return result.structuredContent or json.loads(result.content[0].text)
            for row,adapter in zip(rows,adapters):
                alias=row['alias']
                mapping=next(r for r in status if r['alias']==alias)
                name=mapping['virtual']
                if alias=="board0": assert name=="COM81"
                assert name not in reserved and any(p.device==name and p.vid==0x1209 and p.pid==1 for p in comports())
                port=stack.enter_context(serial.Serial(name,115200,timeout=4,write_timeout=3))
                await asyncio.sleep(.25)
                raw=os.urandom(64)+b'\x00\xff'
                adapter.stdin.write(raw)
                assert port.read(len(raw))==raw
                for i in range(2):
                    response=await call(i,'read',alias=alias,cursor=0,encoding='hex')
                    assert bytes.fromhex(response['data'])==raw
                assert (await call(0,'write',alias=alias,data='DENY'))['error_code']=='READ_ONLY'
                port.write(b'USER')
                assert await asyncio.to_thread(adapter.stdout.read,4)==b'USER'
                sent=await call(1,'write',alias=alias,data='00ff',encoding='hex')
                assert sent['written']==2
                assert await asyncio.to_thread(adapter.stdout.read,2)==b'\x00\xff'
                print('PASS installed',alias,name,'CDC + MCP + SCM',flush=True)
    finally:
        try:
            state=request('status')['config']
            request('save',revision=state.get('revision',0),rows=[])
        finally:
            for p in adapters:
                p.stdin.close()
                try:p.wait(6)
                except subprocess.TimeoutExpired:p.kill()

if __name__=='__main__':
    asyncio.run(test())
