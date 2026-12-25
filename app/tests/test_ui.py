import json
import math
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
import uvicorn
from fastapi import HTTPException

from bbx.cli import main
from bbx.contracts import EpisodeTrace, ProbeSpace
from bbx.ui import create_app

FIXTURE = Path(__file__).parent / "fixtures" / "trace_mini.json"


def test_beat_ai_trace_keeps_truth_secret_until_reveal(judge):
    import numpy as np
    from bbx.family import enumerate_family
    from bbx.sim import BoardSimulator

    layout = {"peg": 0, "wall": 1, "friction": 2}
    sealed = judge('/world?mode=beat_ai', layout)
    before = judge('/trace')
    challenge = before['meta']['challenge']
    assert challenge['mode'] == 'beat_ai'
    assert challenge['budget'] == len(before['steps'])
    assert 'result' not in challenge
    assert 'truth_index' not in json.dumps(before)
    family = enumerate_family()
    grid = BoardSimulator().simulate_grid(family, ProbeSpace().probes())
    row = before['meta']['posteriors'][-1]
    best = int(max(row, key=row.get))
    members = np.flatnonzero(np.all(abs(grid - grid[best]) <= 1e-6, axis=(1, 2)))
    prediction = challenge['prediction']
    assert prediction['candidate_index'] == best
    assert prediction['class_probability'] == pytest.approx(sum(row.get(str(i), 0.) for i in members))
    assert prediction['map_probability'] == row[str(best)]
    assert prediction['class_size'] == len(members)
    revision = sealed['revision']
    with pytest.raises(HTTPError) as exc:
        judge(f'/change?expected={revision}', {})
    assert exc.value.code == 409
    with pytest.raises(HTTPError) as exc:
        judge(f'/predict?expected={revision}', before['meta']['available_probes'][0])
    assert exc.value.code == 409
    with pytest.raises(HTTPError) as exc:
        judge(f'/reveal?expected={revision+1}')
    assert exc.value.code == 409
    assert 'result' not in judge('/trace')['meta']['challenge']
    revealed = judge(f'/reveal?expected={revision}')
    after = judge('/trace')
    result = after['meta']['challenge']['result']
    truth_index = next(i for i,w in enumerate(family) if {f.kind:f.slot for f in w.features} == layout)
    assert result['truth_index'] == truth_index
    assert result['class_correct'] == bool(truth_index in members)
    assert result['fooled'] == (truth_index not in members)
    assert after['meta']['challenge']['prediction'] == prediction
    assert revealed['meta']['challenge'] == after['meta']['challenge']
    trace = EpisodeTrace.from_json(json.dumps(after))
    assert EpisodeTrace.from_json(trace.to_json()) == trace
    assert judge(f'/reveal?expected={revision}') == revealed
    judge('/world', layout)
    assert 'challenge' not in judge('/trace')['meta']


def test_beat_ai_ties_are_correct_and_wrong_classes_lose():
    import numpy as np
    from bbx.ui import challenge_prediction, challenge_result
    grid = np.array([[[1., 2., 3.]], [[1., 2., 3.]], [[4., 5., 6.]]])
    trace = EpisodeTrace('all', 0, meta={'posteriors': [{'0': .45, '1': .45, '2': .1}]})
    prediction = challenge_prediction(trace, grid)
    assert prediction['class_probability'] == pytest.approx(.9)
    assert challenge_result(prediction, 1, grid) == {
        'fooled': False, 'class_correct': True, 'exact_layout': False, 'truth_index': 1}
    assert challenge_result(prediction, 2, grid)['fooled']


@pytest.mark.skipif(not shutil.which('node'), reason='Node checks the reveal verdict renderer')
def test_beat_ai_reveal_text_uses_recorded_result():
    page = (Path(__file__).resolve().parents[1] / 'bbx/ui/index.html').read_text(encoding='utf8')
    helper = re.search(r'function challengeVerdict\(.*?^}', page, re.M | re.S).group()
    result = subprocess.check_output(['node', '-e', helper + '\nconsole.log(JSON.stringify([true,false].map(fooled=>challengeVerdict({fooled}))))'], text=True)
    assert json.loads(result) == ['You fooled the AI', 'The AI found the correct class']
    assert 'challengeVerdict(result)' in page
    assert 'percent(prediction.class_probability)' in page


@pytest.mark.skipif(not shutil.which('node'), reason='Node executes the reveal renderer')
def test_beat_ai_result_renders_in_the_reveal_view():
    page = (Path(__file__).resolve().parents[1] / 'bbx/ui/index.html').read_text(encoding='utf8')
    reveal = re.search(r'async function reveal\(.*?^}', page, re.M | re.S).group()
    verdict = re.search(r'function challengeVerdict\(.*?^}', page, re.M | re.S).group()
    # Exercise the real async renderer with a minimal DOM, without a browser dependency.
    script = r'''
const elements = new Map();
const byId = id => {
  if(!elements.has(id)) elements.set(id, {hidden:true, textContent:'', rows:[],
    replaceChildren(){this.rows=[];}, querySelector(){return {replaceChildren(){}};}});
  return elements.get(id);
};
const main={hidden:false};
const window={scrollTo(){}};
const board=()=>{};
const build=()=>{};
const fail=()=>{};
const line=(parent,label,value)=>parent.rows.push([label,value]);
const request=async path=>({features:[], geometry:{cols:4,rows:3},meta:{
  inferred:{features:[]},unresolved:[],support_threshold:.9,structural_accuracy:.333,
  probes_used:4,counterfactual_count:3,exit_rmse:.12,recovery:null,results:[],
  challenge:{prediction:{class_probability:.8,map_probability:.4,class_size:2},
             result:{fooled:true,exact_layout:false}}
}});
'''
    script += verdict + '\n' + reveal + r'''
reveal(7).then(()=>console.log(JSON.stringify({
  title:byId('beat-result').textContent, resultHidden:byId('beat-result').hidden,
  truthHidden:byId('truth').hidden, source:byId('source').textContent,
  scores:byId('scores').rows, replayHidden:main.hidden
})));
'''
    rendered = json.loads(subprocess.check_output(['node', '-e', script], text=True))
    assert rendered['title'] == 'You fooled the AI'
    assert not rendered['resultHidden'] and not rendered['truthHidden']
    assert rendered['source'] == 'Beat the AI / result'
    assert rendered['replayHidden']
    assert ['Confidence in guessed class', '80%'] in rendered['scores']
    assert ['Confidence in exact layout', '40%'] in rendered['scores']
    assert ['Exact layout matched', 'No'] in rendered['scores']


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the browser explanation helper")
def test_why_this_probe_uses_only_rationale_numbers():
    page = (Path(__file__).resolve().parents[1] / "bbx/ui/index.html").read_text(encoding="utf8")
    assert "explainProbe(step.rationale)" in page
    helper = re.search(r"function explainProbe\(.*?^}", page, re.M | re.S).group()
    cases = [
        {"criterion": "eig", "expected_info_bits": 0.123456789},
        {"criterion": "eig", "expected_info_bits": 0},
        {"criterion": "eig_per_cost", "info_per_cost": 1.25, "expected_info_bits": 5},
        {"criterion": "disagreement", "spread_x": 0.75},
        {"criterion": "random", "entropy_before": 3.5},
        {"index": 4},
        {},
        {"expected_info_bits": "99"},
    ]
    cases.extend(step["rationale"] for step in json.loads(FIXTURE.read_text())["steps"])
    script = helper + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(explainProbe)))"
    sentences = json.loads(subprocess.check_output(["node", "-e", script], text=True))
    assert sentences[0] != sentences[1]
    assert "per unit" in sentences[2]
    for rationale, sentence in zip(cases, sentences, strict=True):
        numbers = re.findall(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", sentence)
        allowed = {str(v) for v in rationale.values() if isinstance(v, (int, float))}
        assert set(numbers) <= allowed
        assert bool(numbers) == bool(allowed)


def test_fixture():
    trace = EpisodeTrace.from_json(FIXTURE.read_text())
    n = trace.meta["n_worlds"]
    assert n == 1320 and len(trace.steps) == 5
    previous = math.log2(n)
    for step, row in zip(trace.steps, trace.meta["posteriors"], strict=True):
        assert step.probe in ProbeSpace().probes()
        assert all(0 <= int(k) < n for k in row)
        assert sum(row.values()) == pytest.approx(1)
        assert step.entropy_after == pytest.approx(-sum(p * math.log2(p) for p in row.values()))
        assert step.entropy_after < previous
        previous = step.entropy_after


def test_serve_trace(monkeypatch):
    def check(app, host, port):
        assert (host, port) == ("127.0.0.1", 8000)
        routes = {r.path: r.endpoint for r in app.routes}
        assert set(routes) == {"/", "/trace", "/assets/{name}"}
        assert "<canvas" in routes["/"]().path.read_text(encoding="utf8")
        assert json.loads(routes["/trace"]().body) == json.loads(FIXTURE.read_text())
        assert routes["/assets/{name}"]("box3d.js").path.name == "box3d.js"
        assert routes["/assets/{name}"]("three.module.js").path.name == "three.module.js"
        assert routes["/assets/{name}"]("three.core.js").path.name == "three.core.js"
        with pytest.raises(HTTPException) as exc:
            routes["/assets/{name}"]("../contracts.py")
        assert exc.value.status_code == 404

    monkeypatch.setattr("uvicorn.run", check)
    assert main(["demo", "--serve", "--trace", str(FIXTURE)]) == 0


def test_phone_session_keeps_selected_world_off_projector_until_reveal(judge):
    catalog = judge('/phone/catalog')
    layout = {'peg': 1, 'wall': 9, 'friction': 4}
    chosen = next(i for i, world in enumerate(catalog['worlds']) if world == layout)
    before = judge('/phone/state')
    assert before['sealed'] is False
    sealed = judge('/phone/seal', {})
    assert sealed['sealed'] is True
    assert sealed['next_probe'] in catalog['probes']
    assert 'truth' not in sealed
    assert all(secret not in json.dumps(sealed) for secret in ('world_index', 'features', 'slot', 'peg', 'wall', 'friction'))

    index = catalog['probes'].index(sealed['next_probe'])
    x, speed, flight_time = catalog['predictions'][chosen][index]
    reading = {'exit_x': x, 'exit_speed': speed, 'flight_time': flight_time, 'timeout': x < 0}
    observed = judge('/phone/reading?expected=' + str(sealed['revision']), reading)
    assert observed['steps'][0]['probe'] == sealed['next_probe']
    assert 'truth' not in observed
    assert all(secret not in json.dumps(observed) for secret in ('world_index', 'features', 'slot', 'peg', 'wall', 'friction'))
    assert judge('/phone/state') == observed

    revealed = judge('/phone/reveal?expected=' + str(sealed['revision']), {'world_index': chosen})
    assert {f['kind']: f['slot'] for f in revealed['truth']['features']} == layout
    assert judge('/phone/state') == revealed


def test_lan_flag_serves_phone_and_projector(monkeypatch):
    def check(app, host, port):
        assert (host, port) == ('0.0.0.0', 8000)
        routes = {route.path: route.endpoint for route in app.routes}
        assert routes['/phone']().path.name == 'phone.html'
        assert routes['/projector']().path.name == 'projector.html'
        phone = routes['/phone']().path.read_text(encoding='utf8')
        projector = routes['/projector']().path.read_text(encoding='utf8')
        assert "request('/phone/seal',{method:'POST'})" in phone
        assert 'world_index:worldIndex' in phone.split("$('reveal').onclick=")[1]
        assert "fetch('/phone/state'" in projector
        assert '/phone/catalog' not in projector
        assert 'Observation inbox:</strong> probe → outcome only.' in projector

    monkeypatch.setattr('uvicorn.run', check)
    assert main(['demo', '--scenario', 'all', '--serve', '--lan', '--budget', '1']) == 0


@pytest.mark.skipif(not shutil.which("node"), reason="Node checks the anchor slide renderer")
def test_real_anchor_slide_uses_generated_result_and_labels_source():
    from bbx.ui.stage import comparison

    page = (Path(__file__).resolve().parents[1] / "bbx/ui/index.html").read_text(encoding="utf8")
    costs = re.search(r"^const serviceLineCosts.*$", page, re.M).group()
    renderer = re.search(r"function showAnchor\(.*?^}", page, re.M | re.S).group()
    eig = next(row for row in comparison() if row[0] == "eig")
    script = costs + "\n" + renderer + "\n" + r"""
const elements = new Map();
const byId = id => {
  if (!elements.has(id)) elements.set(id,{hidden:true,textContent:''});
  return elements.get(id);
};
const window={scrollTo(){}};
""" + "\nshowAnchor({results:" + json.dumps([eig]) + "});\n" + r"""
console.log(JSON.stringify({probes:byId('anchor-probes').textContent,
  costs:['cost-visual','cost-vacuum','cost-mechanical'].map(id=>byId(id).textContent),
  slideVisible:!byId('anchor').hidden,truthHidden:byId('truth').hidden}));
"""
    shown = json.loads(subprocess.check_output(["node", "-e", script], text=True))
    assert shown == {"probes": eig[1], "costs": ["$40.50", "$371.81", "$1,490.00"],
                     "slideVisible": True, "truthHidden": True}
    assert "Analogue / synthetic" in page
    assert "Source [K11]" in page
    assert "not field accuracy" in page
    assert "pre-adjustment survey average" in page
    assert "true observational equivalence class" in page
    assert "printed p. 427; PDF p. 428" in page
    assert "header strong:before" in page
    assert not re.search(r"(?m)^strong:before", page)
    assert ".board .uncertain[data-kind=peg]" in page


@pytest.mark.skipif(not shutil.which('node'), reason='Node checks the cost ladder renderer')
def test_cost_ladder_shares_one_epa_table_with_information_bars():
    page = (Path(__file__).resolve().parents[1] / 'bbx/ui/index.html').read_text(encoding='utf8')
    costs = re.search(r'^const serviceLineCosts.*$', page, re.M).group()
    renderer = re.search(r'function showEconomics\(.*?^}', page, re.M | re.S).group()
    script = costs + '\n' + renderer + r'''
const elements=new Map();
const byId=id=>{
  if(!elements.has(id)) elements.set(id,{hidden:true,textContent:'',max:0,value:0});
  return elements.get(id);
};
showEconomics({expected_info_bits:1.25,expected_entropy_after:2.5});
console.log(JSON.stringify({hidden:byId('economics').hidden,
  gain:byId('gain-bits').textContent,after:byId('after-bits').textContent,
  costs:['visual','vacuum','mechanical'].map(key=>byId('ladder-'+key).textContent),
  bars:[byId('gain-bar').value,byId('after-bar').value]}));
'''
    rendered = json.loads(subprocess.check_output(['node', '-e', script], text=True))
    assert rendered == {'hidden': False, 'gain': '1.25', 'after': '2.5',
                        'costs': ['$40.50', '$371.81', '$1,490.00'], 'bars': [1.25, 2.5]}
    assert page.count('const serviceLineCosts') == 1
    assert page.count('40.50') == page.count('371.81') == page.count('1490') == 1
    assert 'Investigation costs · analogue' in page
    assert 'showEconomics(step?.rationale)' in page


@pytest.fixture
def judge():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(budget=1), log_level="error"))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                assert worker.is_alive() and time.monotonic() < deadline
                time.sleep(.01)

            def request(path, body=None):
                data = json.dumps(body).encode() if body is not None else None
                req = Request(base + path, data, {"Content-Type": "application/json"})
                with urlopen(req, timeout=60) as response:
                    return json.load(response)

            yield request
        finally:
            server.should_exit = True
            worker.join(timeout=5)


def test_judge_seal_and_reveal(judge):
    import numpy as np

    from bbx.contracts import SensorConfig, WorldSpec
    from bbx.family import enumerate_family
    from bbx.sim import BoardSimulator

    with pytest.raises(HTTPError) as exc:
        judge("/reveal")
    assert exc.value.code == 409
    layout = {"peg": 1, "wall": 4, "friction": 9}
    for invalid in [dict(layout, peg=4), dict(layout, wall=12), dict(layout, peg=True),
                    dict(layout, extra=3), {"peg": 1}]:
        with pytest.raises(HTTPError) as exc:
            judge("/world", invalid)
        assert exc.value.code == 422
    sealed = judge("/world", layout)
    assert sealed == judge("/world")
    assert sealed["sealed"]
    public = judge("/trace")
    for obj in (sealed, public):
        assert all(word not in json.dumps(obj) for word in ("peg", "wall", "friction", "slot"))
    trace = EpisodeTrace.from_json(json.dumps(public))
    choice = trace.meta["available_probes"][0]
    revision = sealed["revision"]
    with pytest.raises(HTTPError) as exc:
        judge(f"/run?expected={revision}", {})
    assert exc.value.code == 409
    prediction = judge(f"/predict?expected={revision}", choice)
    assert "actual" not in prediction
    assert judge("/trace")["meta"]["pending"] == prediction
    result = judge(f"/run?expected={revision}", {})
    assert result["mean"] == prediction["mean"]
    assert judge("/trace")["meta"]["counterfactuals"][-1] == result
    with pytest.raises(HTTPError) as exc:
        judge(f"/predict?expected={revision}", choice)
    assert exc.value.code == 409
    truth = WorldSpec.from_dict(judge("/reveal"))
    with pytest.raises(HTTPError) as exc:
        judge(f"/reveal?expected={revision+1}")
    assert exc.value.code == 409
    revealed = judge(f"/reveal?expected={revision}")
    assert WorldSpec.from_dict(revealed) == truth
    meta = revealed["meta"]
    row = trace.meta["posteriors"][-1]
    family = enumerate_family()
    best = family[int(max(row, key=row.get))]
    assert WorldSpec.from_dict(meta["inferred"]) == best
    assert meta["probes_used"] == len(trace.steps)
    assert meta["structural_accuracy"] == len(set(best.features) & set(truth.features)) / len(truth.features)
    errors = [r["mean"][0] - r["actual"][0] for r in judge("/trace")["meta"]["counterfactuals"]]
    assert meta["exit_rmse"] == pytest.approx(np.sqrt(np.mean(np.square(errors))))
    assert "inferred" not in judge("/trace")["meta"]
    assert truth in enumerate_family()
    assert {f.kind: f.slot for f in truth.features} == layout
    sim = BoardSimulator()
    from bbx.contracts import Probe
    expected = sim.run(truth, Probe.from_dict(choice)).vector()
    np.testing.assert_allclose(result["actual"], expected)
    np.testing.assert_allclose(result["error"], expected - prediction["mean"])
    step, = trace.steps
    assert step.observation == SensorConfig().corrupt(
        sim.run(truth, step.probe), sim.board, np.random.default_rng(trace.seed)
    )


def test_reveal_shades_only_disputed_positions():
    from bbx.family import enumerate_family
    from bbx.ui import reveal_meta

    family = enumerate_family()[:2]
    trace = EpisodeTrace("all", 0, meta={"posteriors": [{"0": .6, "1": .4}], "counterfactuals": []})
    result = reveal_meta(trace, family, family[1])
    assert set(result["unresolved"]) == {2, 3}
    assert result["structural_accuracy"] == pytest.approx(2/3)
    assert result["exit_rmse"] is None
    trace.meta["posteriors"] = [{"0": 1.0}]
    assert reveal_meta(trace, family, family[0])["unresolved"] == []


def test_candidate_paths_match_physics():
    from bbx.family import enumerate_family
    from bbx.sim import BoardSimulator
    from bbx.ui.stage import candidate

    sim = BoardSimulator()
    for world in enumerate_family()[::61]:
        for probe in ProbeSpace().probes():
            obs = sim.run(world, probe)
            view = candidate(sim, world, probe)
            if obs.timeout:
                assert view["timeout"]
            else:
                assert view["path"][-1] == pytest.approx([obs.exit_x, sim.board.height])


def test_ui_design_system_has_single_token_source_and_a11y_hooks():
    text = (Path(__file__).parents[1] / "bbx" / "ui" / "index.html").read_text(encoding="utf8")
    start = text.index(":root {")
    end = text.index("}", start) + 1
    root = text[start:end]
    outside = text[:start] + text[end:]
    assert re.search(r"#[0-9a-fA-F]{3,8}\b", outside) is None
    for token in ("--color-bg", "--text-display", "--space-4", "--control-min"):
        assert token in root
    for hook in ("prefers-reduced-motion", ":focus-visible", 'class="secondary"', 'class="warning"'):
        assert hook in text
    assert "pathDash" in text and "pathGlyph" in text


def test_stage_change_and_advice():
    from bbx.ui import create_app
    app = create_app(budget=4)
    endpoints = {r.name: r.endpoint for r in app.routes}
    from bbx.ui import Layout
    status = endpoints["seal"](Layout(peg=1, wall=9, friction=4))
    before = json.loads(endpoints["episode"]().body)
    meta = before["meta"]
    assert meta["ambiguity"]["size"] == 2
    assert meta["ambiguity"]["advice"][0]["info_bits"] == pytest.approx(1)
    for row, frame in zip(meta["posteriors"], meta["frames"], strict=True):
        assert [w["id"] for w in frame] == sorted(row, key=row.get, reverse=True)[:3]
    endpoints["change"](status["revision"])
    after = json.loads(endpoints["episode"]().body)
    assert after["steps"][:4] == before["steps"]
    assert after["changed_at"] == 4
    assert after["detected_at"] <= 6
    assert after["recovered_at"] <= 8
    assert "features" not in json.dumps(after)
