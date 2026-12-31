from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

"""Smoke the real two Windows launch paths on ephemeral loopback ports.

No browser, external data, challenge creation or configuration changes.
Gracefully stop both servers after the public static pages have loaded.
"""
from eight_boot import ROOT,OUT
from nine_default import OBSERVER as S
OUT=ROOT/"reports/v9"
OUT.mkdir(exist_ok=True,parents=True)
from nine_desktop import prepare,main as launch
from receipts import digest,require
import sys,http.client,threading,gzip,json,time

def get(port,path):
    http=http_client(port)
    try:
        http.request('GET',path,headers={'Accept-Encoding':'identity','Connection':'close'})
        reply=http.getresponse()
        raw=reply.read()
        require(reply.status==200,'Bad public page '+path+' '+str(reply.status))
        if reply.getheader('Content-Encoding')=='gzip':raw=gzip.decompress(raw)
        media=reply.getheader('Content-Type','').split(';')[0]
        require(len(raw)>100,'Missing public body')
        return dict(content=media,n=len(raw),sha256=digest(raw))
    finally:http.close()

def http_client(port):
    return http.client.HTTPConnection('127.0.0.1',port,timeout=30)

def smoke(judge,assets=False):
    import judge_bridge,metropolis,chamber
    cls=judge_bridge.JudgeServer if judge else metropolis.Local
    event=threading.Event()
    old=cls.serve_forever
    servers=[]
    failures=[]
    def bind(self,*args,**kwargs):
        servers.append(self)
        event.set()
        return old(self,*args,**kwargs)
    cls.serve_forever=bind
    def start():
        try:launch()
        except BaseException as e:
            failures.append(e)
            event.set()
    argv=sys.argv
    try:
        sys.argv=['TIDE-V9',*(['--judge'] if judge else ['--test-records']),'--no-browser','--port','0']
        thread=threading.Thread(target=start,daemon=True)
        thread.start()
        require(event.wait(90))
        if failures:raise failures[0]
        server=servers[0]
        try:
            require(server.server_address[0]=='127.0.0.1' and chamber.fingerprint(selection='seven')==S)
            paths=('/pair',) if judge else ('/','/index.html')
            data={k:get(server.server_port,k) for k in paths}
            require(all(e['content']=='text/html' for e in data.values()))
            if assets:
                require(all(e['sha256']==digest((ROOT/'web/tide.html').read_bytes()) for e in data.values()))
                for name in ('tide.js','adaptive.css','blind.css','vendor/maplibre-gl.css','mark.svg'):
                    reply=get(server.server_port,'/'+name)
                    require(reply['sha256']==digest((ROOT/'web'/name).read_bytes()),'Asset mismatch '+name)
                    data[name]=reply
        finally:server.shutdown()
        thread.join(30)
        if failures:raise failures[0]
        require(not thread.is_alive())
        return data
    finally:
        cls.serve_forever=old
        sys.argv=argv

if __name__=='__main__':
    save='--record' in sys.argv
    require(prepare()==S)
    assets='--assets' in sys.argv
    doc=dict(display=smoke(False,assets),judge=smoke(True,assets),observer=S,loopback=True,stopped=True)
    print('PASS',doc,flush=True)
    path=OUT/('asset-check.json' if assets else 'launch-check.json')
    if path.exists():require(json.loads(path.read_bytes())==doc)
    elif save:
        with path.open('x',encoding='ascii') as f:f.write(json.dumps(doc,indent=2)+'\n')
