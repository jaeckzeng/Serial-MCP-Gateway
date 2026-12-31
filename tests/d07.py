"""D07 loopback-only acceptance fixture. Never opens a physical device."""
import json
import asyncio
import secrets
import socket
from contextlib import asynccontextmanager
import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.fastmcp import FastMCP
from starlette.responses import Response

token = secrets.token_hex(32)
auth = {"Authorization": f"Bearer {token}"}
api = FastMCP("D07", stateless_http=True, json_response=True)
history = bytearray()
seq = 0
lock = asyncio.Lock()
lease = None
writes = []

def receive(chunk):
    global seq
    seq += len(chunk)
    history.extend(chunk)
    del history[:-16]

@api.tool()
async def serial_read(cursor: int, limit: int = 16) -> dict:
    if cursor < 0 or cursor > seq or not 0 < limit <= 16:
        return {"error_code": "RANGE"}
    oldest = seq - len(history)
    start = max(oldest, cursor)
    data = history[start-oldest:start-oldest+limit]
    return dict(data=data.hex(), next_seq=start+len(data), oldest_seq=oldest, lost_bytes=start-cursor)

async def transmit(chunk, source, owner):
    async with lock:
        if lease is not None and (source != "ai" or owner != lease):
            return {"error_code": "BUSY"}
        for b in chunk:
            writes.append(b)
            await asyncio.sleep(0)
        receive(chunk)
        return {"written": len(chunk)}

@api.tool()
async def serial_write(data: str, lease_id: str = "") -> dict:
    return await transmit(bytes.fromhex(data), "ai", lease_id)

@asynccontextmanager
async def connect(url):
    async with httpx.AsyncClient(headers=auth, trust_env=False) as http:
        async with streamable_http_client(url, http_client=http) as (r,w,_):
            async with ClientSession(r,w) as client:
                await client.initialize()
                assert {t.name for t in (await client.list_tools()).tools} == {"serial_read","serial_write"}
                yield client

async def call(client, name, **args):
    result = await client.call_tool("serial_"+name, args)
    assert not result.isError, result
    return result.structuredContent or json.loads(result.content[0].text)

async def main():
    global lease
    app = api.streamable_http_app()
    async def guarded(scope, recv, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            if b"origin" in headers or not secrets.compare_digest(headers.get(b"authorization", b""),auth["Authorization"].encode()):
                return await Response(status_code=403)(scope,recv,send)
        await app(scope,recv,send)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
        server = uvicorn.Server(uvicorn.Config(guarded, log_level="error", lifespan="on"))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done(): raise RuntimeError("server stopped")
                await asyncio.sleep(.01)
            async with httpx.AsyncClient(trust_env=False) as http:
                assert (await http.post(url)).status_code == 403
                assert (await http.post(url, headers={**auth,"Origin":"https://invalid.example"})).status_code == 403
            async with connect(url) as a, connect(url) as b:
                receive(b"\x00\xff")
                receive(b"OK")
                x,y = await asyncio.gather(call(a,"read",cursor=0,limit=2),call(b,"read",cursor=0))
                assert x["data"]=="00ff" and y["data"]=="00ff4f4b"
                assert (await call(a,"read",cursor=x["next_seq"]))["data"]=="4f4b"
                await asyncio.gather(call(a,"write",data="aa"*8),call(b,"write",data="bb"*8))
                assert bytes(writes) in (b"\xaa"*8+b"\xbb"*8,b"\xbb"*8+b"\xaa"*8)
                assert (await call(b,"read",cursor=0))["lost_bytes"]==4
                lease = secrets.token_hex(16)
                assert (await transmit(b"X","human",""))["error_code"]=="BUSY"
                assert (await call(b,"write",data="00"))["error_code"]=="BUSY"
                assert (await call(a,"write",data="ff",lease_id=lease))["written"]==1
                lease = None
                assert len(writes)==17
                print("D07 PASS: SDK negotiation, two readers, binary wrap, TX serialization, rejection, no replay")
        finally:
            server.should_exit=True
            await task

asyncio.run(asyncio.wait_for(main(),timeout=30))
