"""Preview-path boundaries and ordinary server-option forwarding."""
import importlib.util
from pathlib import Path
import sys

import pytest
from harbour import server

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('tide_preview',ROOT/'scripts/preview.py')
preview=importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


@pytest.fixture
def edition(tmp_path):
    root=tmp_path/'edition with spaces'
    web=root/preview.DEFAULT_WEB
    web.mkdir(parents=True)
    (web/'index.html').write_text('<html></html>')
    return root,web


def test_default_preview_resolves_from_edition_not_current_directory(edition,monkeypatch,tmp_path):
    root,web=edition
    monkeypatch.chdir(tmp_path)
    assert preview.select_preview(root,preview.DEFAULT_WEB)==web.resolve()


def test_absolute_preview_under_work_is_allowed(edition):
    root,web=edition
    assert preview.select_preview(root,web)==web.resolve()


@pytest.mark.parametrize('requested',['.work','frontend/dist','.work/../frontend/dist','../outside'])
def test_work_root_and_outside_paths_are_rejected(edition,requested):
    root,_=edition
    with pytest.raises(ValueError,match='inside virtual-city/.work'):
        preview.select_preview(root,requested)


def test_missing_preview_is_rejected_before_server_start(edition,monkeypatch):
    root,_=edition
    monkeypatch.setattr(preview,'ROOT',root)
    monkeypatch.setattr(server,'main',lambda:pytest.fail('Missing preview must not start the server'))
    with pytest.raises(SystemExit) as error:preview.main(['--web','.work/missing','--port','0'])
    assert error.value.code==2


def test_options_forward_and_module_state_is_restored(edition,monkeypatch):
    root,web=edition
    monkeypatch.setattr(preview,'ROOT',root)
    saved_web,saved_argv=server.WEB,sys.argv
    calls=[]
    monkeypatch.setattr(server,'main',lambda:calls.append((server.WEB,sys.argv[1:])))
    preview.main(['--web',str(web),'--port','0','--no-open','--lang','en','--check'])
    assert calls==[(web.resolve(),['--port','0','--no-open','--lang','en','--check'])]
    assert server.WEB==saved_web and sys.argv is saved_argv


def test_server_error_still_restores_module_state(edition,monkeypatch):
    root,_=edition
    monkeypatch.setattr(preview,'ROOT',root)
    saved_web,saved_argv=server.WEB,sys.argv
    def fail():raise RuntimeError('Server startup failed')
    monkeypatch.setattr(server,'main',fail)
    with pytest.raises(RuntimeError,match='Server startup failed'):preview.main(['--port','0'])
    assert server.WEB==saved_web and sys.argv is saved_argv


def test_help_is_available_before_a_preview_is_built(monkeypatch,tmp_path,capsys):
    monkeypatch.setattr(preview,'ROOT',tmp_path)
    def show_help():
        assert '--help' in sys.argv
    monkeypatch.setattr(server,'main',show_help)
    preview.main(['--help'])
    assert '--web' in capsys.readouterr().out
