"""Runner flags stay separate from the browser script's own arguments."""
import importlib.util
from pathlib import Path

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
