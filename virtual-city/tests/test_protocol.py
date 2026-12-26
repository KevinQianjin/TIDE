"""Exercise the actual HTTP boundaries on a temporary loopback port."""
from __future__ import annotations
import concurrent.futures
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import socket
import threading
import time

import pytest
import uvicorn

from harbour.server import create_app
from harbour.session import select_case


@contextmanager
def running(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        host,port=sock.getsockname()
        cfg=uvicorn.Config(app,host=host,port=port,log_level='error',
                           proxy_headers=False,ws='websockets-sansio')
        server=uvicorn.Server(cfg)
        runner=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        runner.start()
        try:
            for _ in range(400):
                if server.started:break
                if not runner.is_alive():raise RuntimeError('Server exited')
                time.sleep(.01)
            assert server.started

            def request(path,data=None,key=None,origin=None,raw=False):
                conn=HTTPConnection(host,port,timeout=30)
                try:
                    headers={}
                    if key is not None:headers['X-Field-Key']=key
                    if origin is not None:headers['Origin']=origin
                    if data is not None:headers['Content-Type']='application/json'
                    conn.request('POST' if data is not None else 'GET',path,
                                 json.dumps(data) if data is not None else None,headers)
                    response=conn.getresponse()
                    body=response.read()
                    if path.startswith('/api/') and response.status==200:
                        assert response.getheader('Cache-Control')=='no-store'
                    return response.status,body if raw else json.loads(body)
                finally:
                    conn.close()
            yield request
        finally:
            server.should_exit=True
            runner.join(5)
            assert not runner.is_alive()


@pytest.fixture(scope="module")
def server():
    with running(create_app()) as request:
        yield request


def start(r,**opts):
    revision=r('/api/state')[1]["revision"]
    code,s=r('/api/op',dict(expected=revision,op='new',settings=opts))
    assert code==200
    return s["revision"]


def test_only_local_files_and_explicit_routes(server):
    for route in ('/', '/field','/icon.svg','/board','/phone','/projector','/assets/locale.js'):
        code,body=server(route,raw=True)
        assert code==200 and len(body)>32
    assert server('/api/health')[1]['ready']
    assert server('/api/report')[1]['worlds']==141
    assert server('/api/network')[1]['classes']==132
    for route in ('/app/harbour/session.py','/reports/district.csv','/.work/',
                  '/assets/secrets.txt','/docs','/openapi.json','/runtime/python/python.exe'):
        assert server(route,raw=True)[0]==404
    assert server('/api/state',origin='https://example.invalid')[0]==403


def test_zero_external_mode_and_authentication(server):
    pair=server('/api/pair')[1]
    assert not pair['lan'] and pair['urls']==[]
    assert server('/api/field')[0]==403
    assert server('/api/field',key='incorrect')[0]==403
    assert server('/api/op',dict(expected=1,op='fieldNew'),key='incorrect')[0]==403
    assert server('/api/op',dict(expected=1,op='unknown',unknown=True))[0]==422
    v=start(server)
    assert server('/api/op',dict(expected=v,op='new',settings=dict(mode='phone')))[0]==422
    assert server('/api/op',dict(expected=v,op='commit',probe=-1))[0]==422
    assert server('/api/op',dict(expected=v,op='commit',probe=14))[0]==422
    assert server('/api/op',dict(expected=v,op='run'))[0]==422
    assert server('/api/state')[1]['revision']==v


def test_remote_control_and_original_board_privileges():
    local_app=create_app()
    async def remote(scope,receive,send):
        if scope['type']=='http':scope=dict(scope,client=('192.168.1.50',3401))
        await local_app(scope,receive,send)
    with running(remote) as r:
        assert r('/api/health')[0]==200
        for route in ('/api/state','/api/field','/api/pair'):
            assert r(route)[0]==403
        assert r('/api/op',dict(op='new',expected=1,settings={}))[0]==403
        assert r('/api/op',dict(op='commit',probe=0,expected=1))[0]==403
        assert r('/board',raw=True)[0]==404
        assert r('/reveal',raw=True)[0]==404


def test_two_clients_only_one_can_spend_a_visit(server):
    v=start(server)
    action=dict(expected=v,op='commit',probe=5)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:server('/api/op',action),[0,1]))
    assert sorted(r[0] for r in results)==[200,409]
    assert server('/api/op',dict(expected=v+1,op='reveal'))[0]==422
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:server('/api/op',dict(expected=v+1,op='run')),[0,1]))
    assert sorted(r[0] for r in results)==[200,409]
    state=server('/api/state')[1]
    assert state['revision']==v+2 and state['used']==1 and len(state['records'])==1
    code,s=server('/api/op',dict(expected=v+2,op='reveal'))
    assert code==200 and s['result']['replay'] and not s['allowed']
    assert server('/api/op',dict(expected=v+3,op='commit',probe=0))[0]==422


def test_paired_protocol_readings_and_reveal(server):
    key=server('/api/pair')[1]['local'].split('#')[-1]
    g=server('/api/field',key=key)[1]
    v=start(server)
    code,s=server('/api/op',dict(op='fieldNew',expected=v),key=key)
    assert code==200 and s['config']['mode']=='phone'
    history=[select_case('QB'),select_case('J03')]
    for i,k in zip(history,[13,2]):
        code,s=server('/api/op',dict(op='commit',expected=s['revision'],probe=k))
        assert code==200
        code,s=server('/api/op',dict(op='run',expected=s['revision']))
        assert code==200 and s['waiting']
        request=dict(op='reading',reading=g['grid'][i][k],expected=s['revision'])
        assert server('/api/op',request)[0]==403
        code,s=server('/api/op',request,key=key)
        assert code==200 and not s['waiting'] and s['result'] is None
        assert 'index' not in s['config'] and 'history' not in s and 'changes' not in s
    payload=dict(op='fieldReveal',expected=s['revision'],index=history[-1],history=history)
    assert server('/api/op',dict(payload,history=history[::-1]),key=key)[0]==422
    assert server('/api/op',dict(op='reveal',expected=s['revision']))[0]==422
    code,s=server('/api/op',payload,key=key)
    assert code==200 and s['result']['truth']['key']=='J03'
    assert s['result']['changes'][0]['after']==1


def test_board_extra_menu_and_lock(server):
    code,r=server('/world',dict(peg=1,wall=0,friction=2))
    assert code==200
    q='?expected='+str(r['revision'])
    meta=server('/trace')[1]['meta']
    assert meta['ambiguity']['size']==6
    assert server('/run-extra'+q,{})[0]==409
    assert server('/predict-extra'+q+'&choice=-1',{})[0]==409
    code,commit=server('/predict-extra'+q,{})
    assert code==200 and 'actual' not in commit and 'after' not in commit
    assert commit['probe']['angle']==-45 and commit['cost']>0
    assert server('/reveal'+q)[0]==409
    assert server('/predict'+q,meta['available_probes'][0])[0]==409
    assert server('/change'+q,{})[0]==409
    code,outcome=server('/run-extra'+q,{})
    assert code==200 and outcome['mean']==commit['mean'] and outcome['interval']==commit['interval']
    assert outcome['before_entropy']>outcome['after_entropy']==pytest.approx(2.)
    assert outcome['after_peak']==pytest.approx(.25)
    assert server('/run-extra'+q,{})[0]==409
    assert server('/predict-extra'+q,{})[0]==409
    assert server('/reveal'+q)[1]['meta']['extension']==outcome
    assert server('/change'+q,{})[0]==409
    assert server('/trace')[1]['meta']['posteriors']==meta['posteriors']


def test_board_reveal_is_terminal_but_idempotent(server):
    layout=dict(peg=1,wall=4,friction=9)
    code,r=server('/world',layout)
    q='?expected='+str(r['revision'])
    choice=server('/trace')[1]['meta']['available_probes'][0]
    assert server('/predict'+q,choice)[0]==200
    assert server('/reveal'+q)[0]==409
    assert server('/run'+q,{})[0]==200
    result=server('/reveal'+q)
    assert result[0]==200 and result==server('/reveal'+q)
    assert server('/change'+q,{})[0]==409
    assert server('/predict'+q,choice)[0]==409
    assert server('/run'+q,{})[0]==409
    assert server('/predict-extra'+q,{})[0]==409
    assert server('/world?mode=beat_ai',dict(peg=1,wall=0,friction=2))[0]==200
    assert server('/predict-extra?expected='+str(r['revision']+1),{})[0]==409


def test_board_phone_early_reveal_closes_inbox(server):
    code,r=server('/phone/seal',{})
    assert code==200
    q='?expected='+str(r['revision'])
    assert server('/phone/reveal'+q,dict(world_index=5))[0]==200
    after=server('/phone/state')[1]
    assert after['truth'] and not after['sealed'] and after.get('probe') is None
    assert server('/phone/reading'+q,dict(exit_x=1.,exit_speed=1.,flight_time=1.))[0]==409
    assert server('/phone/reveal'+q,dict(world_index=6))[0]==409


def test_instant_visit_same_forecast_noise_and_decision_as_two_steps(server):
    def exercise(one_gesture):
        v=start(server,seed=0,mode="demo",budget=8)
        for j in range(4):
            s=server('/api/state')[1]
            k=s['recommended']['probe']
            if one_gesture:
                rc,s=server('/api/op',dict(op='inspect',expected=v,probe=k))
                assert s['revision']==v+1
            else:
                rc,locked=server('/api/op',dict(op='commit',expected=v,probe=k))
                assert rc==200
                rc,s=server('/api/op',dict(op='run',expected=v+1))
                assert all(s['records'][-1][n]==x for n,x in locked['pending'].items())
            assert rc==200 and s['pending'] is None and s['result'] is None
            assert len(s['records'])==j+1
            v=s['revision']
        assert s['used']==3 and s['extra'] and s['summary']['stop']
        return s['records'],s['summary'],s['cost']
    assert exercise(True)==exercise(False)


def test_instant_visit_respects_revision_lock_preview_and_budget(server):
    v=start(server,budget=1)
    def inspect(version):
        return server('/api/op',dict(op='inspect',probe=5,expected=version))[0]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(inspect,[v,v]))==[200,409]
    assert inspect(v+1)==422
    rc,s=server('/api/op',dict(op='commit',probe=12,expected=v+1))
    assert rc==200 and len(s['records'])==1
    assert server('/api/op',dict(op='inspect',probe=13,expected=v+2))[0]==422
    assert server('/api/state')[1]==s


def test_paired_instant_visit_does_not_forge_or_repeat_readings(server):
    pin=server('/api/pair')[1]['local'].split('#')[1]
    v=server('/api/state')[1]['revision']
    rc,s=server('/api/op',dict(op='fieldNew',expected=v),key=pin)
    assert rc==200
    rc,s=server('/api/op',dict(op='inspect',expected=v+1,probe=7))
    assert rc==200 and s['waiting'] and s['pending']['probe']==7
    assert s['used']==0 and not s['records'] and not s['result']
    assert server('/api/op',dict(op='inspect',expected=v+2,probe=5))[0]==422
    assert server('/api/state')[1]==s
    raw=server('/api/field',key=pin)[1]['grid'][0][7]
    rc,s=server('/api/op',dict(op='reading',reading=raw,expected=v+2),key=pin)
    assert rc==200 and not s['waiting'] and s['records'][0]['reading']
    assert len(s['records'])==1 and s['used']==1


def test_storm_visibility_revision_and_commit_order(monkeypatch):
    from harbour.flood import routes
    from harbour.flood.hydro import Case

    def sealed(payload):
        assert payload["validation"] is None
        for name in ('"seed"', '"truth"', '"answer"', '"loss"', '"private"', '"actual"', '"case"'):
            assert name not in json.dumps(payload)
        assert payload["synthetic"] is True

    monkeypatch.setattr(routes,"trial",lambda first=False:(0,Case(9,71.4),26))
    with running(create_app()) as request:
        before=request("/api/state")[1]
        code,initial=request("/api/flood")
        assert code==200 and initial["phase"]=="diagnose"
        sealed(initial)
        def op(s,k,**options):
            return dict(op=k,episode=s["episode"],expected=s["revision"],**options)
        assert request("/api/flood",op(initial,"forecast"))[0]==422
        assert request("/api/flood",op(initial,"new",seed=0))[0]==422
        assert request("/api/flood",op(initial,"inspect",site=9))[0]==422
        assert request("/api/flood",op(initial,"inspect"),origin="https://example.org")[0]==403
        assert request("/api/flood",dict(op(initial,"inspect"),episode="another"))[0]==409
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:request("/api/flood",op(initial,"inspect")),[1,2]))
        assert sorted(r[0] for r in results)==[200,409]
        current=request("/api/flood")[1]
        assert current["agent"]["count"]==1
        assert current["pending"] is not None
        assert all(current["agent"]["history"][0][k]==v for k,v in initial["pending"].items())
        sealed(current)
        code,done=request("/api/flood",op(current,"inspect"))
        assert code==200 and done["phase"]=="diagnosed"
        assert done["agent"]["status"]=="located" and done["pending"] is None
        sealed(done)
        assert request("/api/flood",op(done,"inspect"))[0]==422
        code,forecast=request("/api/flood",op(done,"forecast"))
        assert code==200 and len(forecast["scene"]["frames"])==61
        sealed(forecast)
        assert request("/api/flood",op(forecast,"execute",option="wait"))[0]==422
        assert request("/api/flood",op(forecast,"preview",option="clear-14"))[0]==422
        choice=forecast["forecast"]["recommended"]
        code,preview=request("/api/flood",op(forecast,"preview",option=choice))
        assert code==200
        sealed(preview)
        assert request("/api/flood",op(preview,"execute",option="wait"))[0]==422
        code,verified=request("/api/flood",op(preview,"execute",option=choice))
        assert code==200 and verified["phase"]=="verified"
        assert verified["validation"]["site"]==9 and verified["validation"]["loss"]==71.4
        assert verified["forecast"]==forecast["forecast"]
        assert request("/api/flood",op(verified,"execute",option=choice))[0]==422
        code,next_case=request("/api/flood",op(verified,"new",quality="weak"))
        assert code==200 and next_case["episode"]!=verified["episode"]
        sealed(next_case)
        for key in [-1, 49, True, "45"]:
            assert request("/api/flood",op(next_case,"inspect",instrument=key))[0]==422
        assert request("/api/flood",op(next_case,"new",instrument=1))[0]==422
        code,manual=request("/api/flood",op(next_case,"inspect",instrument=45))
        assert code==200 and manual["agent"]["history"][0]["manual"]
        assert manual["agent"]["history"][0]["site"]==9
        assert request("/api/flood",op(next_case,"inspect",instrument=45))[0]==409
        assert request("/api/flood",op(manual,"inspect",instrument=45))[0]==422
        assert request("/api/flood")[1]==manual
        sealed(manual)
        assert request("/api/state")[1]==before


def test_flood_remote_access_excluded():
    app=create_app(lan=True)
    async def network(scope,receive,send):
        if scope["type"]=="http":
            scope=dict(scope,client=("192.168.1.20",9012))
        await app(scope,receive,send)
    with running(network) as r:
        assert r("/api/flood")[0]==403
        assert r("/api/flood",dict(expected=1,episode="none",op="inspect"))[0]==403


def test_edit_rain_then_restore_blind_room(monkeypatch):
    from harbour.flood import routes
    from harbour.flood.hydro import Case
    monkeypatch.setattr(routes,"trial",lambda first=False:(0,Case(9,71.4),26))
    with running(create_app()) as request:
        def post(snapshot, op, **extra):
            return request("/api/flood",dict(op=op,expected=snapshot["revision"],
                                            episode=snapshot["episode"],**extra))
        _,first=request("/api/flood")
        _,blind=post(first,"inspect")
        assert blind["agent"]["count"]==1 and blind["pending"] and not blind["exercise"]
        assert post(blind,"restore")[0]==422
        event=dict(site=10,rain=70,clog=75)
        for edit in (dict(site=-1),dict(site=12),dict(clog=101),dict(rain=181),
                     dict(seed=5),dict(rain=10.5),dict(clog=True)):
            assert post(blind,"exercise",exercise={**event,**edit})[0]==422
        assert post(blind,"exercise")[0]==422
        assert post(blind,"inspect",exercise=event)[0]==422
        code,a=post(blind,"exercise",exercise=event)
        assert code==200 and a["exercise"] and a["episode"]!=blind["episode"]
        check_estimated_rain(a)
        assert a["agent"]["count"]==0 and a["validation"] is None and '"clog"' not in json.dumps(a)
        assert post(blind,"inspect")[0]==409
        assert post(a,"new")[0]==422
        _,b=post(a,"exercise",exercise=dict(site=4,rain=95,clog=0))
        assert b["exercise"] and b["episode"]!=a["episode"]
        check_estimated_rain(b)
        _,restored=post(b,"restore")
        assert restored["revision"]==blind["revision"]+3
        assert {**restored,"revision":blind["revision"]}==blind
        assert post(blind,"inspect")[0]==409
        _,done=post(restored,"inspect")
        assert done["agent"]["count"]==2 and done["agent"]["best"]==9


def check_estimated_rain(state):
    from harbour.flood.rainfall import RainEstimate
    agent=state["agent"]
    assert state["service"]
    assert not {"cells","centre","origins","intensity","levels","flows","seed"}.intersection(agent)
    if not agent["count"]:
        assert state["pending"]["kind"]=="district" and state["pending"]["site"]==-1
        assert not any(agent[k] for k in ("gauges","rainRates","passive","paired","points","losses","spent"))
        assert state["scene"]["frames"][0]["rain"]==0
        return
    estimated=RainEstimate.estimate(agent["gauges"])
    assert agent["rainRates"]==list(estimated.rates)
    assert state["scene"]["frames"][0]["rain"]==estimated.peak
    assert len(agent["paired"])==6 and all(len(row)==3 for row in agent["paired"])
    assert agent["history"][0]["kind"]=="district"
    assert agent["spent"]==pytest.approx(3.6+3.4*(agent["count"]-1))


def test_hidden_rainfall_multicentre_validation():
    with running(create_app()) as r:
        _,saved=r("/api/flood")
        def edit(**data):
            return r("/api/flood",dict(op="exercise",episode=saved["episode"],expected=saved["revision"],
                                   exercise=dict(site=1,clog=80,rain=90,centre=2,**data)))
        centre=dict(site=2,rain=90)
        for other in (centre,dict(site=True,rain=14),dict(site=-1,rain=14),
                      dict(site=3,rain=181),dict(site=1,rain=6,clog=10)):
            assert edit(cells=[centre,other])[0]==422
        assert edit(cells=[dict(site=2,rain=89)])[0]==422
        assert r("/api/flood")[1]==saved
        cells=[centre,dict(site=6,rain=131)]
        status,new=edit(cells=cells,points=[dict(site=1,clog=80),dict(site=6,clog=52)])
        assert status==200
        check_estimated_rain(new)
        assert new["agent"]["count"]==0 and new["validation"] is None
        assert new["agent"]["status"]=="ready" and new["pending"]
        assert all(k not in new for k in ("cells","settings","case","points","rain"))
        assert '"clog"' not in json.dumps(new)


def test_service_supply_http_contract(monkeypatch):
    import secrets
    from types import SimpleNamespace
    import harbour.supply as supply
    monkeypatch.setattr(supply,"secrets",SimpleNamespace(randbits=lambda n:26,token_urlsafe=secrets.token_urlsafe))
    with running(create_app()) as r:
        def call(src,op,**other):
            return r("/api/op",dict(expected=src["revision"],op=op,**other))
        init=r("/api/state")[1]
        edit=dict(mode="map",site="J03+J07+J11",severity=1,load=1.12)
        for bad in (dict(site="OK"),dict(site="IN"),dict(site="J03+J03"),
                    dict(severity=True),dict(load=.91),dict(seed=42),dict(strategy="random"),
                    dict(budget=1),dict(monitor=False),dict(noise=.75)):
            assert call(init,"supply",settings=edit|bad)[0]==422
        assert r("/api/state")[1]==init
        status,s=call(init,"supply",settings=edit)
        assert status==200 and s["service"] and not s["result"]
        assert not {"seed","site","load","severity"}.intersection(s["config"])
        assert s["recommended"]["probe"]==5 and s["phase"]=="checking"
        initial=s
        for op,payload in (("inspect",dict(probe=2)),("inspect",dict(probe=5)),("inspect",dict(probe=5,settings=edit)),
                           ("commit",dict(probe=5)),("change",dict(settings=edit)),("reveal",{}),
                           ("repair",{}),("repair",dict(index=3)),("inspect",dict(probe=5,reading=[15,31,6]))):
            assert call(s,op,**payload)[0]==422
            assert r("/api/state")[1]==s
        while s["recommended"]:
            assert s["phase"]=="checking"
            previous=len(s["records"])
            status,s=call(s,"inspect")
            assert len(s["records"])==previous+1
            assert status==200 and s["result"] is None
            assert len(s["records"])<=15
        assert call(initial,"inspect",probe=5)[0]==409
        assert s["summary"]["choice"]==edit["site"] and s["phase"]=="located"
        assert call(s,"inspect")[0]==422
        assert call(s,"reveal")[0]==422
        status,done=call(s,"repair")
        assert status==200
        assert done["phase"]=="verified"
        assert done["result"]["truth"]["key"]==edit["site"]
        assert done["result"]["verification"]["remaining"]==[]
        assert done["result"]["replay"] and call(done,"repair")[0]==422


def test_service_drain_http_contract(monkeypatch):
    from types import SimpleNamespace
    from harbour.flood import routes
    monkeypatch.setattr(routes,"secrets",SimpleNamespace(randbits=lambda n:26))
    with running(create_app()) as r:
        def call(src,op,**other):
            return r("/api/flood",dict(expected=src["revision"],episode=src["episode"],op=op,**other))
        init=r("/api/flood/ready")[1]
        assert set(init)=={"revision","episode","service"} and not init["service"]
        points=[dict(site=1,clog=82),dict(site=6,clog=73)]
        cells=[dict(site=1,rain=124,at=[-23,-75]),dict(site=6,rain=95,at=[37,7]),
               dict(site=11,rain=147)]
        setup=dict(site=1,clog=82,points=points,centre=11,rain=147,cells=cells)
        for bad in (dict(points=points*2),dict(points=[]),dict(clog=72),
                    dict(cells=[dict(site=1,rain=124,at=[140,96])]+cells[1:]),
                    dict(cells=[dict(site=1,rain=124,at=[-35])]+cells[1:]),
                    dict(cells=[dict(site=1,rain=124,at=[True,0])]+cells[1:]),
                    dict(seed=11),dict(answers=points),dict(centre=6)):
            assert call(init,"drains",settings=setup|bad)[0]==422
        assert call(init,"drains",settings=setup,quality="weak")[0]==422
        assert r("/api/flood/ready")[1]==init
        status,s=call(init,"drains",settings=setup)
        assert status==200 and s["service"] and not s["validation"]
        check_estimated_rain(s)
        assert call(init,"inspect")[0]==409
        for op,params in (("plan",{}),("forecast",{}),("execute",dict(option="jet")),
                       ("inspect",dict(instrument=36)),("inspect",dict(settings=setup)),
                       ("inspect",dict(exercise=setup)),("inspect",dict(quality="normal"))):
            assert call(s,op,**params)[0]==422
        assert r("/api/flood")[1]==s
        assert call(s,"repair")[0]==422
        while s["pending"]:
            assert s["phase"]=="checking"
            previous=s["agent"]["count"]
            status,s=call(s,"inspect")
            assert s["agent"]["count"]==previous+1
            assert status==200 and s["validation"] is None and s["agent"]["count"]<=15
            check_estimated_rain(s)
        ready=s
        assert ready["phase"]=="located" and not ready["pending"]
        assert call(ready,"plan")[0]==422
        assert call(ready,"inspect")[0]==422
        assert call(ready,"repair",option="mechanical")[0]==422
        assert call(ready,"execute",option=ready["selected"])[0]==422
        assert ready["selected"]==ready["forecast"]["recommended"]
        assert ready["validation"] is None
        assert call(ready,"execute",option="other")[0]==422
        assert call(ready,"preview",option="unlisted")[0]==422
        assert call(ready,"execute",option=ready["selected"],settings=setup)[0]==422
        status,alternative=call(ready,"preview",option="mechanical")
        assert status==200 and alternative["validation"] is None
        assert alternative["agent"]==s["agent"]
        assert alternative["phase"]=="located"
        assert call(ready,"repair")[0]==409
        status,done=call(alternative,"repair")
        assert status==200 and done["phase"]=="verified"
        assert done["agent"]==s["agent"]
        v=done["validation"]
        assert v["points"]==[{"site":p["site"],"loss":p["clog"]} for p in points]
        assert v["cleared"] and v["clearedSites"]==[1,6]
        assert call(done,"repair")[0]==422
        assert call(done,"execute",option="mechanical")[0]==422
        assert call(done,"inspect")[0]==422
