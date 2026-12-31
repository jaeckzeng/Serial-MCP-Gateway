import asyncio
import contextvars
import functools
import secrets
import time
from mcp.server.fastmcp import FastMCP
from starlette.responses import Response
from .core import Fault, require, decode

writer = contextvars.ContextVar('writer', default=False)


def create_app(manager, keys, port=8765):
    api = FastMCP('Serial MCP Gateway', host='127.0.0.1', port=port, stateless_http=True,
                  json_response=True, max_request_body_size=65536)
    slots = asyncio.Semaphore(16)

    def link(alias):
        row = manager.links.get(alias)
        require(row is not None,'UNKNOWN_MAPPING')
        return row

    def tool(fn):
        @functools.wraps(fn)
        async def wrapped(*args,**kw):
            try:
                require(not slots.locked(),'BUSY')
                async with slots:
                    return await fn(*args,**kw)
            except Fault as e:
                return dict(error_code=str(e),message=str(e),retryable=str(e) in ('BUSY','DISCONNECTED'))
        return api.tool()(wrapped)

    @tool
    async def serial_list() -> dict:
        """List mappings and their current connection state."""
        return dict(mappings=[v.status() for v in list(manager.links.values())])

    @tool
    async def serial_status(alias:str) -> dict:
        """Inspect live settings and losses. Does not open hardware."""
        return link(alias).status()

    @tool
    async def serial_bridge_status(alias:str) -> dict:
        """Inspect the virtual COM and blocked or dropped byte counters."""
        return link(alias).status()

    @tool
    async def serial_read(alias:str,cursor:int|None=None,epoch:str|None=None,
                          max_bytes:int=16384,encoding:str='base64',timeout_ms:int=0) -> dict:
        """Read RX without consuming it. Retain epoch and next_seq. Encodings: hex, base64, utf-8, gbk."""
        row=link(alias)
        require(0<=timeout_ms<=30000,'TIMEOUT_RANGE')
        deadline=time.monotonic()+timeout_ms/1000
        while True:
            r=row.rx.read(cursor,epoch,max_bytes,encoding)
            if r['data'] or time.monotonic()>=deadline:
                return r
            await asyncio.sleep(.025)
            require(link(alias) is row,'STALE_EPOCH')

    @tool
    async def serial_tail(alias:str,max_bytes:int=4096,encoding:str='utf-8',lines:int=0) -> dict:
        """Return a bounded tail, optionally the final lines within that window."""
        require(0<=lines<=1000 and (not lines or encoding in ('gbk','utf-8')),'LINES')
        r=link(alias).rx.read(limit=max_bytes,encoding=encoding,tail=True)
        if lines:
            r['data']=''.join(r['data'].splitlines(True)[-lines:])
        return r

    async def find(row,pattern,cursor,epoch,encoding,timeout_ms):
        needle=decode(pattern,encoding)
        require(len(needle)<=4096 and 0<=timeout_ms<=30000,'RANGE')
        deadline=time.monotonic()+timeout_ms/1000
        for _ in range(2048):
            require(link(row.cfg['alias']) is row,'STALE_EPOCH')
            page=row.rx.read(cursor,epoch,16384,'hex')
            start=page['next_seq']-len(page['data'])//2
            if page['lost_bytes']:
                return dict(error_code='OVERFLOW',lost_bytes=page['lost_bytes'],next_seq=start,epoch=row.rx.epoch)
            pos=bytes.fromhex(page['data']).find(needle)
            if pos>=0:
                return dict(match=start+pos,next_seq=start+pos+len(needle),epoch=row.rx.epoch)
            cursor=max(start,page['next_seq']-len(needle)+1)
            if not page['truncated'] and time.monotonic()>=deadline:
                return dict(match=None,next_seq=cursor,epoch=row.rx.epoch)
            await asyncio.sleep(0 if page['truncated'] else .025)
        raise Fault('SEARCH_LIMIT')

    @tool
    async def serial_search(alias:str,pattern:str,cursor:int|None=None,epoch:str|None=None,encoding:str='utf-8') -> dict:
        """Search buffered RX for a literal sequence, including across blocks."""
        return await find(link(alias),pattern,cursor,epoch,encoding,0)

    @tool
    async def serial_wait_for(alias:str,pattern:str,cursor:int|None=None,epoch:str|None=None,
                              timeout_ms:int=5000,encoding:str='utf-8') -> dict:
        """Wait for a literal byte sequence, starting at cursor or oldest available byte."""
        return await find(link(alias),pattern,cursor,epoch,encoding,timeout_ms)

    @tool
    async def serial_acquire(alias:str,seconds:int=30,lease_id:str|None=None) -> dict:
        """Reserve TX, or renew with an existing lease_id. Max 120 seconds per grant."""
        require(writer.get(),'READ_ONLY')
        return await asyncio.to_thread(link(alias).reserve,seconds,lease_id)

    @tool
    async def serial_release(alias:str,lease_id:str) -> dict:
        """Release a TX lease."""
        require(writer.get(),'READ_ONLY')
        await asyncio.to_thread(link(alias).release,lease_id)
        return dict(released=True)

    @tool
    async def serial_write(alias:str,data:str,encoding:str='utf-8',lease_id:str|None=None) -> dict:
        """Send once. Never retry a partial or uncertain result automatically."""
        require(writer.get(),'READ_ONLY')
        return await asyncio.to_thread(link(alias).send,decode(data,encoding),'ai',lease_id)

    @tool
    async def serial_execute(alias:str,command:str,pattern:str,lease_id:str,terminator:str='\r\n',timeout_ms:int=5000) -> dict:
        """Send under an existing lease then wait. Unrelated logs may match."""
        require(writer.get(),'READ_ONLY')
        row=link(alias)
        require(lease_id and row.active()==lease_id,'LEASE_CONFLICT')
        require(0<=timeout_ms<=30000 and len(decode(pattern,'utf-8'))<=4096,'RANGE')
        require(time.monotonic()+timeout_ms/1000<row.until,'LEASE_TOO_SHORT')
        result=await asyncio.to_thread(row.send,decode(command+terminator,'utf-8'),'ai',lease_id)
        if result['complete']:
            result['response']=await find(row,pattern,result['cursor'],result['epoch'],'utf-8',timeout_ms)
        return result

    app=api.streamable_http_app()
    async def guarded(scope,receive,send):
        if scope['type']!='http':
            return await app(scope,receive,send)
        headers=dict(scope['headers'])
        token=headers.get(b'authorization',b'')
        write=secrets.compare_digest(token,('Bearer '+keys['write']).encode())
        if b'origin' in headers or headers.get(b'host')!=f'127.0.0.1:{port}'.encode() or not (
           write or secrets.compare_digest(token,('Bearer '+keys['read']).encode())):
            return await Response(status_code=403)(scope,receive,send)
        marker=writer.set(write)
        try:
            await app(scope,receive,send)
        finally:
            writer.reset(marker)
    return guarded
