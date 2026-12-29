import runpy
import tempfile
from pathlib import Path

EXAMPLE = Path(__file__).parents[2] / "examples" / "capture_demo.py"


def test_capture_demo_reports_and_cleans_up(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DISTILL_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    runpy.run_path(str(EXAMPLE), run_name="__main__")

    lines = capsys.readouterr().out.splitlines()
    assert "Captured examples: 1" in lines
    assert "Stored prompt: Write a commit message for: handle empty input. Token: <SECRET_1>" in lines
    assert "Task: commit-message (collecting)" in lines
    assert not list(tmp_path.glob("distill-demo-*"))
