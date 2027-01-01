"""Read-only comparisons of archived and local simulation reports."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("compare_runs", Path(__file__).parents[1] / "scripts/compare_runs.py")
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


@pytest.fixture
def edition(tmp_path):
    root = tmp_path.resolve() / "edition with spaces"
    (root / "reports").mkdir(parents=True)
    return root


def run(root, name="parity-ABC123", script="parity.mjs", **extra):
    folder = root / ".work/test-runs" / name
    folder.mkdir(parents=True)
    info = dict(script=script, node="v24.24.0", **extra)
    (folder / "run.json").write_text(json.dumps(info))
    (folder / "outcome.json").write_text('{"status":"passed","exitCode":0}')
    return folder


def inventory(root):
    return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in root.rglob("*") if p.is_file()}


def test_matches_all_reports_and_never_writes(edition, capsys, monkeypatch):
    folder = run(edition, "flood-motion-aBcDEF", "flood-motion.mjs")
    for name in ("supply-traffic.json", "flood-traffic.json"):
        for directory in (folder, edition / "reports"):
            (directory / name).write_bytes(b'[{"drivers":48}]')
    before = inventory(edition)
    monkeypatch.chdir(edition.parent)
    for selector in [folder.name, str(folder), str(folder.relative_to(edition))]:
        assert compare.main([selector], root=edition) == 0
        assert capsys.readouterr().out.count("MATCH") == 2
    assert inventory(edition) == before
    (folder / "flood-traffic.json").unlink()
    assert compare.main([folder.name], root=edition) == 2
    assert "incomplete" in capsys.readouterr().out


def test_changed_episode_and_context(edition, capsys):
    browser = dict(frontend="preview", sensorSeed=26, indexSha256="a"*64)
    old = run(edition, "parity-OLD123", browser=dict(browser, drainPolicy="original"))
    new = run(edition, "parity-NEW123", browser=dict(browser, drainPolicy="pulsed"), unrelated="private")
    (old / "parity.json").write_text('{"checks":5,"ops":["inspect","repair"]}')
    (new / "parity.json").write_text('{"checks":4,"ops":["repair"]}')
    args = ["--against", old.name, new.name]
    assert compare.main(args, root=edition) == 1
    out = capsys.readouterr().out
    assert "original" in out and "pulsed" in out and "/checks  5 -> 4" in out
    assert compare.main(["--json", *args], root=edition) == 1
    data, = json.loads(capsys.readouterr().out)
    assert "unrelated" not in data["metadata"]
    report, = data["files"]
    assert [d["path"] for d in report["changes"]] == ["/checks", "/ops/0", "/ops/1"]
    assert report["changes"][-1]["observed"] == "<missing>"


def test_exact_numbers_types_and_escaped_pointer(edition, capsys):
    folder = run(edition)
    (edition / "reports/parity.json").write_text('{"a/b~":[1.00000000000000001,true,null]}')
    (folder / "parity.json").write_text('{"a/b~":[1.00000000000000002,1]}')
    assert compare.main(["--json", folder.name], root=edition) == 1
    result, = json.loads(capsys.readouterr().out)
    changes = result["files"][0]["changes"]
    assert changes[0]["path"] == "/a~1b~0/0"
    assert changes[0]["observed"] == "1.00000000000000002"
    assert changes[1]["reference"] == "true"
    assert changes[2]["reference"] == "null"


def test_format_only_still_fails_exact_check(edition, capsys):
    folder = run(edition)
    (edition / "reports/parity.json").write_bytes(b'{"n":1,"x":2}\n')
    (folder / "parity.json").write_bytes(b'{"x": 2, "n": 1.0}\r\n')
    assert compare.main([folder.name], root=edition) == 1
    assert "FORMAT" in capsys.readouterr().out


def test_latest_never_skips_incomplete_or_confuses_variants(edition, capsys):
    old = run(edition, "operations-aaa111", "operations.mjs")
    new = run(edition, "operations-bbb222", "operations.mjs")
    other = run(edition, "operations-en-ccc333", "operations-en.mjs")
    for directory in (old, edition / "reports"):
        (directory / "operations.json").write_text("{}")
    for i, folder in enumerate((old, new, other)):
        os.utime(folder, (100+i, 100+i))
    assert compare.main(["--latest", "operations.mjs"], root=edition) == 2
    assert new.name in capsys.readouterr().out


@pytest.mark.parametrize("outcome,reason", [
    (None, "unverified"),
    ({"status": "failed", "exitCode": 1}, "failed (exit 1)"),
    ({"status": "interrupted"}, "interrupted"),
    ({"status": "timeout"}, "timeout"),
    ({"status": "runner-error"}, "runner-error"),
    ({"status": "passed", "exitCode": False}, "invalid outcome"),
    ({"status": "passed", "exitCode": 1}, "invalid outcome"),
    ({"status": "passed"}, "invalid outcome"),
])
def test_identical_json_requires_success_on_both_sides(edition, capsys, outcome, reason):
    old = run(edition, "parity-OLD123")
    latest = run(edition, "parity-NEW123")
    for folder in (old, latest, edition / "reports"):
        (folder / "parity.json").write_text("{}")
    marker = latest / "outcome.json"
    if outcome is None:
        marker.unlink()
    else:
        marker.write_text(json.dumps(outcome))
    os.utime(old, (100, 100))
    before = inventory(edition)
    for args in (["--latest", "parity.mjs"], ["--against", latest.name, old.name]):
        assert compare.main(["--json", *args], root=edition) == 2
        error, = json.loads(capsys.readouterr().out)
        assert reason in error["error"] and latest.name in error["error"]
        assert "files" not in error
    assert inventory(edition) == before


@pytest.mark.parametrize("raw", ["{", '{"n":1,"n":2}', "[NaN]", "[Infinity]"])
def test_invalid_json_never_matches_even_identical_bytes(edition, raw):
    folder = run(edition)
    for directory in (folder, edition / "reports"):
        (directory / "parity.json").write_text(raw)
    assert compare.main([folder.name], root=edition) == 2


def test_reject_malformed_manifest_and_unrelated_runs(edition):
    folder = run(edition, browser={"frontend": "preview"})
    (folder / "parity.json").write_text("{}")
    peer = run(edition, "parity-DEF456")
    (peer / "parity.json").write_text("{}")
    wrong = run(edition, "visual-speed-ASD123", "visual-speed.mjs")
    (wrong / "parity.json").write_text("{}")
    (edition / "reports/parity.json").write_text("{}")
    for args in ([folder.name], [wrong.name], ["--against", "", peer.name], ["--against", peer.name, wrong.name],
                 ["--against", peer.name, peer.name], [str(edition / "reports")]):
        assert compare.main(args, root=edition) == 2


def test_batch_reports_missing_and_changed_inputs(edition, capsys):
    folder = run(edition)
    (folder / "parity.json").write_text("[]")
    (edition / "reports/parity.json").write_text("[0]")
    assert compare.main(["--json", "missing", folder.name], root=edition) == 2
    invalid, changed = json.loads(capsys.readouterr().out)
    assert "error" in invalid
    assert changed["files"][0]["status"] == "DIFFERENT"
