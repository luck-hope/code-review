"""AC-1 端到端：手动检查 → 完整报告（AC-4 冲突评估附带）"""
import os

import pytest

os.environ["AI_CR_FAKE_REVIEWER"] = "1"
os.environ["KB_CR_DATA_DIR"] = ""  # 各测试用 monkeypatch 覆盖

from app.service import check_repo


@pytest.fixture()
def env(tmp_path, monkeypatch, repo_with_remote):
    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    from app.common.config import get_settings

    get_settings.cache_clear()
    yield repo_with_remote
    get_settings.cache_clear()


def test_end_to_end_full_report(env):
    """AC-1：AI 提交 → 手动 check → 报告含模板全部字段"""
    from tests.conftest import push_ai_commit

    check_repo(env["work"], remote="origin", branch="main")  # 首轮建基线
    push_ai_commit(env["work"])
    reports = check_repo(env["work"], remote="origin", branch="main")
    assert len(reports) == 1
    r = reports[0]

    assert r.classified == "ai"
    assert r.standard_source == "explicit"  # fixture 有 .commit-review.yaml
    assert r.commit_hash and r.subject.startswith("feat: AI")

    # L1 真实跑了 ruff，应抓到 F841 证据
    lint = next(c for c in r.checks if c.name == "lint")
    assert lint.status == "fail"
    assert any("ai_module" in e.file for e in lint.evidence)
    # 案发现场：证据必须携带源码上下文（worktree 删除前捕获）
    ctx = next(e for e in lint.evidence if "ai_module" in e.file).code_context
    assert ctx and "案发现场" in ctx and "unused_var" in ctx

    # L3 mock 产出的 Finding 必须字段齐全（六字段+证据+严重度+验证+波及）
    assert r.findings, "L1 失败必须产生 Finding"
    f = r.findings[0]
    assert f.title and f.cause and f.fix and f.verification and f.blast_radius
    assert len(f.alternatives) >= 1
    assert f.alternatives[0].fit_reason  # "为什么适配当前项目"不得为空
    assert f.evidence[0].file


def test_no_new_commit_means_empty(env):
    assert check_repo(env["work"], remote="origin", branch="main") == []  # 首轮建基线
    from tests.conftest import push_ai_commit

    push_ai_commit(env["work"])
    assert len(check_repo(env["work"], remote="origin", branch="main")) == 1
    assert check_repo(env["work"], remote="origin", branch="main") == []  # 去重


def test_conflict_detection(env):
    """AC-4：merge-tree 试合并检出冲突文件"""
    from app.common import gitcmd
    from tests.conftest import _git

    work = env["work"]
    _git(work, "checkout", "-b", "feature-a")
    (work / "shared.py").write_text("value = 'A'\n", encoding="utf-8")
    _git(work, "add", ".")
    _git(work, "commit", "-m", "feat: A 版本")
    sha_a = _git(work, "rev-parse", "HEAD").strip()

    _git(work, "checkout", "main")
    _git(work, "checkout", "-b", "feature-b")
    (work / "shared.py").write_text("value = 'B'\n", encoding="utf-8")
    _git(work, "add", ".")
    _git(work, "commit", "-m", "feat: B 版本")
    sha_b = _git(work, "rev-parse", "HEAD").strip()

    # merge-tree --write-tree 自带 merge-base 计算，无需显式传 base
    conflicts = gitcmd.merge_tree(work, sha_a, sha_b)
    assert conflicts == ["shared.py"], f"应检出 shared.py 冲突，实际：{conflicts}"
