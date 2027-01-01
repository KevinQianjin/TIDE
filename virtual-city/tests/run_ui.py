"""Use a disposable local socket and an isolated browser profile for verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uvicorn

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from harbour.server import create_app
import harbour.server as application

def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--drain-policy',choices=('pulsed','original','limited'),default='pulsed')
    parser.add_argument('script')
    parser.add_argument('script_args',nargs=argparse.REMAINDER)
    return parser.parse_args(argv)


def main():
    args=arguments(sys.argv[1:])
    target=(ROOT/"tests"/args.script).resolve()
    if target.parent!=ROOT/"tests" or target.suffix!=".mjs": raise ValueError
    script=target.name
    if os.getenv('BBX_TEST_WEB'):
        preview=(ROOT/os.environ['BBX_TEST_WEB']).resolve()
        if not preview.is_relative_to(ROOT/'.work') or not (preview/'index.html').is_file():
            raise ValueError('BBX_TEST_WEB must name a built preview under .work')
        application.WEB=preview
    # This is a private TEST server, bound to a disposable random port. Only
    # the simulator sees this fixture. Production has no fixture selection API.
    if script in ("network-map.mjs","city-recovery.mjs","scene-flow.mjs","parity.mjs","operations.mjs","operations-en.mjs","layout.mjs","flood.mjs",
                  "flood-perf.mjs","record.mjs","weather-reel.mjs","interrupted.mjs","density.mjs","scan.mjs"):
        import types
        import harbour.flood.routes as routes
        import harbour.supply as supply
        # Reproducible sensor noise only. All faults and rainfall are set on
        # the map by the browser. No fixture enters either inference module.
        seed=26
        routes.secrets=types.SimpleNamespace(randbits=lambda bits:seed)
        supply.secrets=types.SimpleNamespace(randbits=lambda bits:seed,token_urlsafe=secrets.token_urlsafe)
    else:
        seed=None
    # Identify the served build and rig without logging arguments, private
    # paths, access tokens or the operator's scenario.
    info=dict(frontend='preview' if os.getenv('BBX_TEST_WEB') else 'packaged',
              indexSha256=hashlib.sha256((application.WEB/'index.html').read_bytes()).hexdigest(),
              drainPolicy=args.drain_policy,sensorSeed=seed)
    return run_check(target,args,info)


def reserve_run(target):
    runs=ROOT/'.work'/'test-runs'
    for directory in (runs.parent,runs):
        if directory.resolve()!=directory:
            raise ValueError(f'Refusing redirected test directory: {directory}')
        directory.mkdir(exist_ok=True)
    stem=re.sub('[^a-zA-Z0-9-]','-',target.stem)
    while True:
        folder=runs/f'{stem}-{secrets.token_hex(3)}'
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            continue


def run_check(target,args,info):
    # The child can write a report before an assertion fails. Only commit a
    # passing outcome once both the child and the private server have exited.
    folder=reserve_run(target)
    outcome={'status':'runner-error'}
    try:
        code=run_session(target,args,info,folder)
        outcome={'status':'passed' if code==0 else 'failed','exitCode':code}
        return code
    except subprocess.TimeoutExpired:
        outcome={'status':'timeout'}
        raise
    except KeyboardInterrupt:
        outcome={'status':'interrupted'}
        raise
    finally:
        if folder.resolve()!=folder:
            raise ValueError('Refusing redirected test directory')
        if outcome['status']=='passed' and not any(folder.iterdir()):
            folder.rmdir()  # No artifacts, e.g. the separately labelled startup profiler.
        else:
            with (folder/'outcome.json').open('x',encoding='utf-8') as stream:
                print(json.dumps(outcome),file=stream)
            if not (folder/'run.json').exists():
                print('Test output:',folder,flush=True)


def run_session(target,args,info,folder):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        url=f'http://127.0.0.1:{port}'
        app=create_app(port=port,drain_policy=args.drain_policy)
        # A browser reset can interrupt Windows Proactor socket shutdown
        # before the transport detaches. Use a selector in this private HTTP
        # server thread only. The main thread launches Node synchronously.
        loop='asyncio:SelectorEventLoop' if sys.platform=='win32' else 'auto'
        server=uvicorn.Server(uvicorn.Config(app,port=port,host='127.0.0.1',loop=loop,
                                             log_level='warning',proxy_headers=False,ws='websockets-sansio'))
        worker=threading.Thread(target=server.run,kwargs=dict(sockets=[sock]),daemon=True)
        worker.start()
        try:
            for _ in range(300):
                if server.started: break
                if not worker.is_alive(): raise RuntimeError("Server stopped")
                time.sleep(.02)
            env=dict(os.environ,BBX_TEST_URL=url,BBX_TEST_INFO=json.dumps(info),BBX_TEST_RUN=folder.name)
            print(urllib.request.urlopen(url+'/api/health',timeout=4).read(),flush=True)
            result=subprocess.run(['node.exe',str(target),*args.script_args],cwd=ROOT,env=env,timeout=900)
            return result.returncode
        finally:
            server.should_exit=True
            worker.join(4)
            if worker.is_alive():
                server.force_exit=True
                worker.join(2)
                raise RuntimeError('Browser test server did not shut down cleanly')
if __name__=='__main__':sys.exit(main())
