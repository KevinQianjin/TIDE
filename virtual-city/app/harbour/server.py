"""Single-room, local-first 3D presentation server. No runtime network dependencies."""
from __future__ import annotations
import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket
import threading
import time
import webbrowser
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from .session import Session, Settings, phone_catalog
from .supply import SupplyJob
from . import operations
from .hydraulics import topology
from .flood.routes import install as install_flood

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT/"frontend"/"dist"

class Operation(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False,strict=True)
    expected:int=Field(ge=0)
    op:str
    probe:int|None=Field(None,ge=0,le=13)
    settings:Settings|None=None
    reading:list[float]|None=Field(None,max_length=3)
    index:int|None=None
    history:list[int]|None=Field(None,max_length=25)

def local(r):
    return r.client and r.client.host in {"127.0.0.1","::1","localhost","testclient"}

def same_origin(r):
    origin=r.headers.get("origin")
    return not origin or urlsplit(origin).netloc==r.headers.get("host")

def lan_addresses():
    try:
        addresses=socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        addresses=[]
    return sorted({ip for ip in addresses
                   if ip.startswith(("10.","192.168.")) or (ip.startswith("172.") and 16<=int(ip.split(".")[1])<=31)})

class BoardFallback:
    """Load the preserved board only when a user opens its live routes."""
    def __init__(self):
        self.board=None
        self.lock=asyncio.Lock()
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope.get("client",("?",))[0] not in ("127.0.0.1","::1","testclient"):
            if scope["type"]=='websocket':
                return await send({"type":"websocket.close","code":1008})
            return await JSONResponse({},status_code=404)(scope,receive,send)
        if not scope["path"].startswith(("/board","/assets/", "/phone", "/projector","/world","/trace","/predict","/reveal","/run","/change")):
            return await JSONResponse({},status_code=404)(scope,receive,send)
        async with self.lock:
            if not self.board:
                from bbx.ui import create_app
                self.board=await asyncio.to_thread(create_app,seed=0,budget=4)
        if scope["path"] in ("/board","/board/"):
            scope=dict(scope,path="/",raw_path=b"/")
        await self.board(scope,receive,send)

def create_app(*,lan=False,port=8740,drain_policy='pulsed'):
    app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None)
    session=Session(Settings())
    suspended=None
    version=1
    pin=secrets.token_urlsafe(15)
    lock=asyncio.Lock()
    changed=asyncio.Event()

    def state():
        public=dict(**session.snapshot(),revision=version)
        if isinstance(session,SupplyJob):
            public["phase"]=operations.phase(session)
        return public
    def paired(request):
        return secrets.compare_digest(request.headers.get("X-Field-Key",""),pin)
    def control(request):
        if not local(request):
            raise HTTPException(403,"Operate from the local screen")
    install_flood(app, control, drain_policy=drain_policy)
    @app.middleware("http")
    async def safe(request,call_next):
        if not same_origin(request):
            return JSONResponse({"detail":"Use this server's own address"},status_code=403)
        response=await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="no-referrer"
        return response
    @app.get("/api/health")
    def health():
        return {"name":"BLACK-BOX-3D","version":"1.0.0","ready":(WEB/"index.html").is_file()}
    @app.get("/api/network")
    def network():
        return topology()
    @app.get("/api/state")
    async def status(request:Request):
        if not local(request) and not paired(request): raise HTTPException(403,"Pair first")
        async with lock:
            return state()
    @app.get("/api/pair")
    def pair(request:Request):
        control(request)
        urls=[f"http://{ip}:{port}/field#{pin}" for ip in lan_addresses()] if lan else []
        return dict(lan=lan,urls=urls,local=f"http://127.0.0.1:{port}/field#{pin}")
    @app.get("/api/field")
    def field(request:Request):
        if not paired(request): raise HTTPException(403,"Invalid pairing code")
        return phone_catalog()
    @app.get("/api/report")
    def report():
        path=ROOT/"reports"/"district.json"
        return json.loads(path.read_text("utf8")) if path.exists() else None
    @app.get("/api/flood/report")
    def flood_report(request:Request):
        control(request)
        path=ROOT/"reports"/"flood.json"
        if not path.is_file():
            raise HTTPException(404,"No drainage evaluation installed")
        r=json.loads(path.read_text("utf8"))
        # Offline aggregate evidence only. No trial records or live scenario IDs.
        return {k:r[k] for k in ("profiles","paired","candidates","groups","mass","validation")}
    @app.post("/api/op")
    async def op(payload:Operation,request:Request):
        nonlocal session,version,changed,suspended
        remote=payload.op in ("fieldNew","reading","fieldReveal")
        if remote:
            if not paired(request): raise HTTPException(403,"Pair this device first")
        else:
            control(request)
        async with lock:
            if payload.expected!=version:
                raise HTTPException(409,"The session has moved on")
            try:
                if payload.settings and "levels" in payload.settings.model_fields_set and payload.op!="supply":
                    raise ValueError("Per-site levels are only accepted at supply setup")
                if payload.op=="supply":
                    if payload.model_fields_set!={"op","expected","settings"} or payload.settings is None:
                        raise ValueError("Supply setup required")
                    if payload.settings.model_fields_set-{"mode","site","severity","levels","load"}:
                        raise ValueError("Only physical settings can be selected")
                if isinstance(session,SupplyJob) and payload.op in ("inspect","repair"):
                    if payload.model_fields_set!={"op","expected"}:
                        raise ValueError("No additional instructions accepted during a sealed job")
                if payload.op=="new":
                    if payload.settings is None or payload.settings.mode in ("phone","map"):
                        raise ValueError("Choose a local case")
                    session=Session(payload.settings)
                    suspended=None
                elif payload.op=="supply":
                    if session.phone or session.pending or payload.settings is None:
                        raise ValueError("Finish the active measurement first")
                    session=await asyncio.to_thread(SupplyJob,payload.settings)
                    suspended=None
                elif isinstance(session,SupplyJob) and payload.op in ("inspect","repair"):
                    transition=operations.inspect if payload.op=="inspect" else operations.repair
                    await asyncio.to_thread(transition,session)
                elif payload.op=="map":
                    if (session.phone or session.pending or payload.settings is None
                            or payload.settings.mode!="map"):
                        raise ValueError("Finish the active measurement before mapping")
                    exercise=await asyncio.to_thread(Session,payload.settings)
                    if suspended is None:
                        suspended=session
                    session=exercise
                elif payload.op=="restore":
                    if suspended is None or session.pending:
                        raise ValueError("No suspended supply case")
                    session,suspended=suspended,None
                elif payload.op=="fieldNew":
                    session=Session(Settings(mode="phone"))
                    suspended=None
                elif payload.op=="commit" and payload.probe is not None and not isinstance(session,SupplyJob):
                    session.commit(payload.probe)
                elif payload.op=="inspect" and payload.probe is not None:
                    # One user gesture, one revision. Both paths still lock the
                    # forecast before any synthetic or paired reading is requested.
                    session.commit(payload.probe)
                    session.run()
                elif payload.op=="run":
                    session.run()
                elif payload.op=="reading":
                    session.respond(payload.reading)
                elif payload.op=="change":
                    s=payload.settings or Settings()
                    session.change(s.site,s.severity,s.load)
                elif payload.op=="reveal" and not session.phone:
                    session.reveal()
                elif payload.op=="fieldReveal" and session.phone:
                    session.reveal(payload.index,payload.history)
                else:
                    raise ValueError("Unsupported action in this mode")
            except (ValueError,IndexError) as exc:
                raise HTTPException(422,str(exc)) from None
            version+=1
            old=changed
            changed=asyncio.Event()
            old.set()
            return state()

    @app.websocket("/events")
    async def events(ws: WebSocket):
        if not same_origin(ws):
            await ws.close(code=1008)
            return
        await ws.accept()
        disconnected=None
        try:
            if not local(ws):
                if not secrets.compare_digest(await asyncio.wait_for(ws.receive_text(),timeout=5),pin):
                    await ws.close(code=1008)
                    return
            async def wait_disconnect():
                # This feed accepts no operations. Consume frames only to observe closure.
                while True:
                    if (await ws.receive())['type']=='websocket.disconnect':
                        return
            disconnected=asyncio.create_task(wait_disconnect())
            while True:
                event=changed
                await ws.send_json({"revision":version})
                notification=asyncio.create_task(event.wait())
                try:
                    done,_=await asyncio.wait((notification,disconnected),timeout=12,
                        return_when=asyncio.FIRST_COMPLETED)
                    if disconnected in done:
                        disconnected.result()
                        return
                finally:
                    notification.cancel()
                    await asyncio.gather(notification,return_exceptions=True)
        except (WebSocketDisconnect,asyncio.TimeoutError,RuntimeError,OSError):
            pass
        finally:
            if disconnected is not None:
                disconnected.cancel()
                await asyncio.gather(disconnected,return_exceptions=True)

    @app.get("/")
    @app.get("/field")
    async def index():
        if not (WEB/"index.html").is_file(): raise HTTPException(503,"Build the frontend first.")
        return FileResponse(WEB/"index.html",headers={"Cache-Control":"no-cache"})
    @app.get("/icon.svg")
    def icon():
        return FileResponse(WEB/"icon.svg")
    surfaces=ROOT/"frontend"/"public"/"static"/"surface"
    if surfaces.is_dir() and not (WEB/"static"/"surface").is_dir():
        app.mount("/static/surface",StaticFiles(directory=surfaces))
    if (WEB/"static").is_dir():
        app.mount("/static",StaticFiles(directory=WEB/"static"))
    app.mount("/",BoardFallback())
    return app

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int)
    parser.add_argument("--drain-policy", choices=("original","pulsed","limited"), default="pulsed",
                        help="Shared meter rig. Limited can stop with unconfirmed sites to save visits.")
    parser.add_argument("--lang",choices=["zh-Hant","en"],default="zh-Hant")
    parser.add_argument("--check",action="store_true",help="Start a loopback server, verify the built application and exit")
    parser.add_argument("--lan",action="store_true",help="Opt in for the paired judge device on a trusted LAN")
    parser.add_argument("--open",action=argparse.BooleanOptionalAction,default=False)
    args=parser.parse_args()
    if args.port is not None and not 0<=args.port<=65535:
        parser.error("Port must be in the range 0..65535")
    if args.check:
        args.open=False
        args.lan=False
    host="0.0.0.0" if args.lan else "127.0.0.1"
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    try:
        sock.bind((host,args.port if args.port is not None else 8740))
    except OSError as exc:
        if args.port is not None:
            sock.close()
            raise SystemExit("Port unavailable. Try --port 0. 連接埠無法使用，請嘗試 --port 0。") from exc
        sock.bind((host,0))
    port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}/?lang={args.lang}"
    print(f"\nBLACK BOX 3D   {url}\n",flush=True)
    if not args.check: print("關閉這個視窗或按 Ctrl+C 停止。  Keep this window open. Ctrl+C to stop.",flush=True)
    if args.lan: print("僅限信任的區域網路，請保密配對碼。  Trusted LAN mode. Keep the pairing link private.")
    app=create_app(lan=args.lan,port=port,drain_policy=args.drain_policy)
    server=uvicorn.Server(uvicorn.Config(app,host=host,port=port,access_log=False,proxy_headers=False,ws="websockets-sansio"))
    if args.check:
        import http.client
        import re

        def fetch(path):
            connection=http.client.HTTPConnection("127.0.0.1",port,timeout=8)
            try:
                connection.request("GET",path)
                response=connection.getresponse()
                if response.status!=200: raise RuntimeError(f"{path} returned {response.status}")
                return response.read()
            finally:
                connection.close()
        worker=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(250):
                if server.started: break
                if not worker.is_alive(): raise RuntimeError("Server stopped during startup")
                time.sleep(.04)
            else: raise TimeoutError("Server took over ten seconds to start")
            html=fetch("/").decode("utf-8")
            assets=re.findall(r'["\'](/static/[\w.-]+)["\']',html)
            if not assets or not all(fetch(path) for path in assets):
                raise RuntimeError("Missing bundled assets")
            net=json.loads(fetch("/api/network"))
            state=json.loads(fetch("/api/state"))
            report=json.loads(fetch("/api/report"))
            if state["result"] is not None or not state["recommended"] or net["worlds"]!=141 or not report:
                raise RuntimeError("Incomplete initial public state or evidence")
            print(f"PASS   {len(assets)} assets, {net['worlds']} states, {len(net['edges'])} pipes. 本機啟動與數據檢查通過。")
        finally:
            server.should_exit=True
            worker.join(6)
            sock.close()
        return
    if args.open:
        def open_page():
            for _ in range(150):
                if server.started:
                    webbrowser.open(url)
                    return
                time.sleep(.1)
        threading.Thread(target=open_page,daemon=True).start()
    try:
        server.run(sockets=[sock])
    finally:
        sock.close()
if __name__=="__main__":
    main()
