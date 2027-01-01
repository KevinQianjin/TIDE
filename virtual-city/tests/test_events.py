"""Real WebSocket revision-feed lifecycle and access-boundary regressions."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import socket
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
import uvicorn
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from harbour.server import create_app


@contextmanager
def running(remote_ws=False):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        app=create_app(port=port)
        if remote_ws:
            original=app
            async def app(scope,receive,send):
                if scope['type']=='websocket':scope=dict(scope,client=('192.168.1.50',3401))
                await original(scope,receive,send)
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,
            log_level='error',proxy_headers=False,ws='websockets-sansio'))
        worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            deadline=time.monotonic()+5
            while not server.started and worker.is_alive() and time.monotonic()<deadline:
                time.sleep(.01)
            assert server.started

            def request(path,body=None):
                connection=HTTPConnection('127.0.0.1',port,timeout=5)
                try:
                    headers={'Content-Type':'application/json'} if body is not None else {}
                    connection.request('POST' if body is not None else 'GET',path,
                        json.dumps(body) if body is not None else None,headers)
                    response=connection.getresponse()
                    return response.status,json.loads(response.read())
                finally:connection.close()

            yield SimpleNamespace(url=f'ws://127.0.0.1:{port}/events',
                origin=f'http://127.0.0.1:{port}',server=server,worker=worker,request=request)
        finally:
            server.should_exit=True
            worker.join(3)
            if worker.is_alive():
                server.force_exit=True
                worker.join(3)
            assert not worker.is_alive()


def test_closed_client_does_not_hold_server_shutdown():
    with running() as service:
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
            assert json.loads(client.recv(timeout=2))=={'revision':1}
        service.server.should_exit=True
        service.worker.join(2)
        assert not service.worker.is_alive(), 'Closed event client still holds the server open'


def test_shutdown_closes_an_active_event_client_without_forced_cancellation():
    with running() as service:
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
            assert json.loads(client.recv(timeout=2))=={'revision':1}
            service.server.should_exit=True
            service.worker.join(2)
            assert not service.worker.is_alive()
            with pytest.raises(ConnectionClosed):client.recv(timeout=2)


def test_a_closed_observer_does_not_interrupt_other_clients_or_updates():
    with running() as service:
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as first:
            with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as second:
                assert json.loads(first.recv(timeout=2))=={'revision':1}
                assert json.loads(second.recv(timeout=2))=={'revision':1}
                first.close()
                status,state=service.request('/api/op',{'expected':1,'op':'new','settings':{}})
                assert status==200 and state['revision']==2
                assert json.loads(second.recv(timeout=2))=={'revision':2}
                # Client frames are not commands and never appear in the feed.
                second.send('unused client frame')
                status,state=service.request('/api/op',{'expected':2,'op':'new','settings':{}})
                assert status==200 and state['revision']==3
                assert json.loads(second.recv(timeout=2))=={'revision':3}


def test_reconnects_leave_no_idle_websocket_handlers():
    with running() as service:
        for _ in range(3):
            with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
                assert json.loads(client.recv(timeout=2))=={'revision':1}
            deadline=time.monotonic()+2
            while service.server.server_state.tasks and time.monotonic()<deadline:
                time.sleep(.01)
            assert not service.server.server_state.tasks
        assert service.request('/api/health')[0]==200


def test_idle_client_still_receives_the_revision_heartbeat():
    with running() as service:
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
            assert json.loads(client.recv(timeout=2))=={'revision':1}
            assert json.loads(client.recv(timeout=15))=={'revision':1}


def test_nonlocal_websockets_still_require_the_pairing_key():
    with running(remote_ws=True) as service:
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
            client.send('incorrect')
            with pytest.raises(ConnectionClosed) as closed:client.recv(timeout=2)
            assert closed.value.rcvd.code==1008
        status,pair=service.request('/api/pair')
        assert status==200
        with connect(service.url,origin=service.origin,open_timeout=5,close_timeout=3) as client:
            client.send(urlsplit(pair['local']).fragment)
            assert json.loads(client.recv(timeout=2))=={'revision':1}


def test_cross_origin_websocket_is_rejected_before_acceptance():
    with running() as service:
        with pytest.raises(InvalidStatus) as rejected:
            connect(service.url,origin='http://unrelated.invalid',open_timeout=5,close_timeout=3)
        assert rejected.value.response.status_code==403
