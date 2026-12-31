import asyncio, io, json, socket, unittest
from contextlib import asynccontextmanager
import httpx, uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from gateway.api import create_app
from gateway.runtime import Manager, Link

@asynccontextmanager
async def connect(url,key):
    async with httpx.AsyncClient(headers={'Authorization':'Bearer '+key},trust_env=False) as http:
        async with streamable_http_client(url,http_client=http) as (r,w,_):
            async with ClientSession(r,w) as client:
                await client.initialize()
                yield client

async def call(client,tool,**kw):
    r=await client.call_tool('serial_'+tool,dict(alias='board',**kw))
    assert not r.isError,r
    return r.structuredContent or json.loads(r.content[0].text)

class Echo(io.BytesIO):
    def write(self,packet):
        self.row.rx.append(packet+b'OK')
        return super().write(packet)

class HTTP(unittest.IsolatedAsyncioTestCase):
    async def test_clients(self):
        m=Manager()
        row=m.links['board']=Link(dict(alias='board',mode='shared'),32768)
        p=Echo()
        p.row=row
        row.attach(p,{})
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
            url=f'http://127.0.0.1:{port}/mcp'
            app=create_app(m,dict(read='test-r',write='test-w'),port)
            server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='on'))
            task=asyncio.create_task(server.serve(sockets=[sock]))
            try:
                async with asyncio.timeout(30):
                    while not server.started: await asyncio.sleep(.01)
                    async with httpx.AsyncClient(trust_env=False) as http:
                        assert (await http.post(url)).status_code==403
                        for header in ({'Origin':'https://example.org'},{'Host':'wrong.test'}):
                            assert (await http.post(url,headers={'Authorization':'Bearer test-w',**header})).status_code==403
                    async with connect(url,'test-r') as r,connect(url,'test-w') as w:
                        self.assertEqual(len((await r.list_tools()).tools),11)
                        self.assertEqual((await call(r,'write',data='no'))['error_code'],'READ_ONLY')
                        row.rx.append(b'x'*16383+b'abc')
                        self.assertEqual((await call(r,'search',pattern='abc'))['match'],16383)
                        key=(await call(w,'acquire'))['lease_id']
                        tx=await call(w,'execute',command='ping',pattern='OK',lease_id=key)
                        self.assertEqual(tx['response']['match'],16392)
                        self.assertEqual(p.getvalue(),b'ping\r\n')
                        a,b=await asyncio.gather(*(call(client,'read',cursor=16383,encoding='hex') for client in (r,w)))
                        self.assertEqual(a,b)
                        self.assertTrue((await call(w,'release',lease_id=key))['released'])
                        self.assertEqual((await call(w,'write',data='00ff',encoding='hex'))['written'],2)
            finally:
                server.should_exit=True
                await task
