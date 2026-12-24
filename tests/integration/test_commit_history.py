import json
import runpy
import subprocess
import sys
from pathlib import Path

from distill import config, store, tasks

EXAMPLE = Path(__file__).parents[2] / "examples" / "commit_history.py"
TOKEN = "ghp_" + "a1B2c3D4e5F6" * 3  # made up


def git(repo, *args):
    who = ["-c", "user.name=t", "-c", "user.email=t@t"]
    return subprocess.run(
        ["git", "-C", str(repo), *who, *args], check=True, capture_output=True
    ).stdout.decode()


def commit(repo, msg, body, author="Ann"):
    (repo / "a.txt").write_text(body)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", msg, "--author", f"{author} <a@a>")


def test_past_commits_become_commit_message_examples(tmp_path, monkeypatch):
    monkeypatch.setenv("DISTILL_HOME", str(tmp_path / "home"))
    config.save(config.Config())
    repo = tmp_path / "repo"
    git(tmp_path, "init", "-q", str(repo))
    git(repo, "config", "color.ui", "always")
    commit(repo, "fix: handle empty input (#12)", "one\n")
    commit(repo, "chore: bump deps", "two\n", author="renovate[bot]")
    commit(repo, "chore: bump more deps", "three\n", author="renovate\t[bot]")
    commit(repo, "x" * 51, "four\n")
    commit(repo, "docs: a\u2028b", "five\n")
    commit(repo, "x" * 50, "six\n")
    commit(repo, "docs: explain setup", f"token = {TOKEN}\n")
    commit(repo, "feat: add a huge file", "seven\n" * 2000)

    runpy.run_path(str(EXAMPLE))["main"](str(repo))

    db = store.connect()
    tasks.group(db, 0.15)
    rows = db.execute(
        "select t.name, c.request_json, c.response_json from captures c"
        " join tasks t on t.id = c.task_id order by c.id"
    ).fetchall()
    db.close()
    assert {r[0] for r in rows} == {"commit-message"}
    msgs = [json.loads(r[2])["content"][0]["text"] for r in rows]
    assert msgs == ["docs: explain setup", "x" * 50, "docs: a\u2028b", "fix: handle empty input"]
    asks = [json.loads(r[1])["messages"][0]["content"] for r in rows]
    assert "+token = <SECRET_1>" in asks[0]
    # the same text the commit hook pipes to `distill run` for that change
    change = ["--no-color", "HEAD~3", "HEAD~2"]
    hook = git(repo, "diff", "--stat", *change) + "\n" + git(repo, "diff", *change)
    assert asks[1] == "Write a commit message for this diff:\n\n" + hook.rstrip("\n")


def test_a_path_without_commits_gets_gits_own_error(tmp_path):
    p = subprocess.run(
        [sys.executable, str(EXAMPLE), str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert p.returncode == 1
    assert "not a git repository" in p.stderr and "Traceback" not in p.stderr
