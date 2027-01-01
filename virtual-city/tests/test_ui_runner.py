"""Private browser runner options and saved outcomes."""
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

spec=importlib.util.spec_from_file_location('tide_ui_runner',Path(__file__).with_name('run_ui.py'))
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_existing_recording_arguments_pass_through():
    args=runner.arguments(['record.mjs','service-en','--free'])
    assert args.drain_policy=='pulsed'
    assert args.script=='record.mjs'
    assert args.script_args==['service-en','--free']


@pytest.mark.parametrize('policy',['original','limited','pulsed'])
def test_policy_is_a_runner_option(policy):
    args=runner.arguments(['--drain-policy',policy,'flood-perf.mjs','--stress'])
    assert args.drain_policy==policy
    assert args.script=='flood-perf.mjs'
    assert args.script_args==['--stress']


def test_unknown_policy_fails_before_server_startup():
    with pytest.raises(SystemExit) as exc:
        runner.arguments(['--drain-policy','typo','parity.mjs'])
    assert exc.value.code==2


@pytest.fixture
def edition(tmp_path,monkeypatch):
    root=tmp_path.resolve()
    monkeypatch.setattr(runner,'ROOT',root)
    return root/'.work'/'test-runs'


@pytest.mark.parametrize('result,expected',[
    (0,{'status':'passed','exitCode':0}),
    (1,{'status':'failed','exitCode':1}),
    (KeyboardInterrupt(),{'status':'interrupted'}),
    (subprocess.TimeoutExpired('node',10),{'status':'timeout'}),
    (RuntimeError('Server shutdown failed'),{'status':'runner-error'}),
])
def test_outcome_waits_for_session_end(edition,monkeypatch,result,expected):
    def session(target,args,info,folder):
        assert folder.parent==edition and folder.name.startswith('parity-')
        (folder/'run.json').write_text('{}')
        (folder/'parity.json').write_text('{}')
        assert not (folder/'outcome.json').exists()
        if isinstance(result,BaseException):
            raise result
        return result

    monkeypatch.setattr(runner,'run_session',session)
    if isinstance(result,BaseException):
        with pytest.raises(type(result)):
            runner.run_check(Path('parity.mjs'),None,{})
    else:
        assert runner.run_check(Path('parity.mjs'),None,{})==result
    folder,=edition.iterdir()
    assert json.loads((folder/'outcome.json').read_text())==expected


def test_early_failure_is_visible_but_success_without_artifacts_leaves_no_folder(edition,monkeypatch):
    monkeypatch.setattr(runner,'run_session',lambda *args:0)
    assert runner.run_check(Path('startup-profile.mjs'),None,{})==0
    assert not list(edition.iterdir())
    monkeypatch.setattr(runner,'run_session',lambda *args:1)
    assert runner.run_check(Path('parity.mjs'),None,{})==1
    folder,=edition.iterdir()
    assert json.loads((folder/'outcome.json').read_text())=={'status':'failed','exitCode':1}


def test_reserved_run_cannot_reuse_existing_evidence(edition,monkeypatch):
    tokens=iter(['aaaaaa','aaaaaa','bbbbbb'])
    monkeypatch.setattr(runner.secrets,'token_hex',lambda length:next(tokens))
    first=runner.reserve_run(Path('parity.mjs'))
    second=runner.reserve_run(Path('parity.mjs'))
    assert first!=second and first.parent==second.parent==edition
