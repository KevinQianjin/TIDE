"""Targeted regression cases for the local fork only. No writes to the source archive."""
import hashlib
from pathlib import Path
import json
import numpy as np
import pytest
from bbx.belief import ExactBelief
from bbx.contracts import ProbeSpace, EpisodeTrace
from bbx.evals import check_report, run_eval
from bbx.family import enumerate_family
from bbx.loop import _candidate_belief,run_episode
from bbx.metrics import probes_to_decision
from bbx.selectors import DecisionStopRule,RandomSelector
from bbx.sim import BoardSimulator

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/'app'/'docs'


def test_frozen_snapshot_results_unchanged():
    report=(DOCS/'RESULTS.md').read_bytes()
    assert hashlib.sha256(report).hexdigest()=='5c39d226a2a41ab82e35f1277a772c0f43bea94efdc077c77689b9cee95ef686'
    check_report(DOCS/'00-BRIEF.md',DOCS/'RESULTS.md')


@pytest.mark.parametrize("old,new",[
    ("| ExactBelief | 0.16000 |","| ExactBelief |  |"),
    ("| Amortised | 0.00000 |","| Amortised | NaN |"),
    ("| surrogate | 7.0970x |","| surrogate | unknown |"),
    ("495/1000 · change_latency","495/999 · change_latency"),
    ("change_latency over 495 detected","change_latency over 494 detected"),
    ("347 recovered (of 495 detected","496 recovered (of 495 detected"),
    ("false alarms 1/1000 control","false alarms 2/1000 control"),
])
def test_report_rejects_invalid_data_even_with_consistent_footer(tmp_path,old,new):
    body,marker,_=(DOCS/'RESULTS.md').read_text('utf-8').rpartition("\n<!-- sha256: ")
    assert old in body
    body=body.replace(old,new,1)
    path=tmp_path/'bad.md'
    path.write_text(body+marker+hashlib.sha256(body.encode()).hexdigest()+" -->\n",encoding="utf-8",newline="\n")
    with pytest.raises(ValueError) as err:check_report(DOCS/'00-BRIEF.md',path)
    assert 'unsigned' not in str(err.value)


def test_short_eval_cannot_replace_canonical_results(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    canonical=tmp_path/'docs'/'RESULTS.md'
    for options in [dict(),dict(domain="resistors"),dict(n_worlds=999,all_models=True),
                    dict(n_worlds=1000,all_models=True,seed=1)]:
        with pytest.raises(ValueError,match="scratch"):
            run_eval(out=canonical,**options)
        assert not canonical.exists()
    report=run_eval(n_worlds=1,budget=1,seed=0)
    assert (tmp_path/'scratch'/'quick.md').read_bytes()==report.encode()
    assert '\r' not in report and not canonical.exists()


@pytest.mark.parametrize('singleton',[True,False])
def test_zero_budget_uses_true_initial_support_and_replays_prior(singleton):
    family=enumerate_family()[:2]
    probes=ProbeSpace().probes()
    grid=np.zeros((2,len(probes),3))
    grid[0,0,1]=1.
    grid[1,1,1]=1.
    rule=DecisionStopRule(grid)
    prior=_candidate_belief(grid,probes)
    # The second prior is tiny but has positive mathematical support even after
    # exponentiation has underflowed to a displayed 0. It still blocks the stop.
    prior=ExactBelief(prior.worlds,prior.predictor,np.array([0.,-np.inf if singleton else -900.]))
    trace=run_episode(family[0],BoardSimulator(),RandomSelector(),family=family,
                      prior=prior,budget=0,decision_rule=rule,scenario='eval')
    loaded=EpisodeTrace.from_json(trace.to_json())
    assert not loaded.steps
    assert loaded.meta['stopped_for_decision']==singleton
    assert loaded.meta['initial_support']==([0] if singleton else [0,1])
    assert probes_to_decision(loaded,rule=rule)==(0 if singleton else 1)
    assert loaded.meta["replay_policy"]=={"monitor_invalid":False,"map_only":False}
    json.dumps(loaded.meta,allow_nan=False)
