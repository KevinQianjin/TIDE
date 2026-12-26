"""R-64: regeneration uses the published protocol and compares bytes."""

from pathlib import Path
from types import SimpleNamespace

from bbx.cli import main


def test_reproduce_reruns_all_and_detects_one_byte_edit(tmp_path, monkeypatch, capsys):
    published = tmp_path / "RESULTS.md"
    generated_bytes = b"seed=3  N=2  B=4\n| metric | 1.00000 |\n"
    published.write_bytes(generated_bytes)
    commands = []

    def regenerated(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(generated_bytes)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("subprocess.run", regenerated)
    assert main(["reproduce", "--results", str(published)]) == 0
    assert commands[0][1:4] == ["-m", "bbx.cli", "eval"]
    assert commands[0][commands[0].index("--n-worlds") + 1] == "2"
    assert commands[0][commands[0].index("--budget") + 1] == "4"
    assert commands[0][commands[0].index("--seed") + 1] == "3"
    assert "--all" in commands[0]
    assert "reproduce OK" in capsys.readouterr().out

    published.write_bytes(generated_bytes.replace(b"1.00000", b"1.00001"))
    assert main(["reproduce", "--results", str(published)]) == 1
    assert len(commands) == 2
    assert "differs from regenerated eval --all at byte" in capsys.readouterr().err

    def regenerated_while_published_updates(command, **kwargs):
        Path(command[-1]).write_bytes(generated_bytes)
        published.write_bytes(generated_bytes)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("subprocess.run", regenerated_while_published_updates)
    assert main(["reproduce", "--results", str(published)]) == 0
