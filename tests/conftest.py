"""夹具：临时 git 仓库构造器（含远程 bare 仓库，模拟 fetch 场景）"""
import subprocess
from pathlib import Path

import pytest

AI_AUTHOR = ("ai-bot", "ai-bot@users.noreply.github.com")


def _git(repo: Path, *args: str, author: tuple[str, str] = ("tester", "t@x.com")):
    env_args = ["-c", f"user.name={author[0]}", "-c", f"user.email={author[1]}"]
    r = subprocess.run(
        ["git", "-C", str(repo), *env_args, *args],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert r.returncode == 0, f"git {args} 失败: {r.stderr}"
    return r.stdout


@pytest.fixture()
def repo_with_remote(tmp_path: Path) -> dict:
    """构造：work 仓库（含 .commit-review.yaml 声明）+ bare remote，两者已有共同基线提交"""
    remote = tmp_path / "remote.git"
    work = tmp_path / "work"
    remote.mkdir(parents=True)
    _git(remote, "init", "--bare", "-b", "main")

    work.mkdir(parents=True)
    _git(work, "init", "-b", "main")
    (work / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    _git(work, "add", ".")
    _git(work, "commit", "-m", "chore: 基线")
    (work / ".commit-review.yaml").write_text(
        "checks:\n  - name: lint\n    cmd: ruff check .\n"
        "  - name: test\n    cmd: python -c \"print('no tests yet')\"\n",
        encoding="utf-8",
    )
    _git(work, "add", ".")
    _git(work, "commit", "-m", "chore: 添加评审配置")
    _git(work, "remote", "add", "origin", str(remote))
    _git(work, "push", "origin", "main")
    return {"work": work, "remote": remote}


def push_ai_commit(work: Path, subject: str = "feat: AI 功能提交") -> str:
    """模拟 AI 产出的提交：包含一个 ruff 必报的未使用变量"""
    (work / "ai_module.py").write_text(
        "import os\n\n\ndef run():\n    unused_var = 42  # noqa 触发前：F841\n    return 1\n",
        encoding="utf-8",
    )
    _git(work, "add", ".", author=AI_AUTHOR)
    _git(work, "commit", "-m", subject, author=AI_AUTHOR)
    _git(work, "push", "origin", "main")  # 提交进远程，模拟"远程出现新提交"
    return _git(work, "rev-parse", "HEAD").strip()
