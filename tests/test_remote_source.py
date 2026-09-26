"""适配件②（远程部署形态的本地模拟）：

repo 参数支持 Git URL——用本地 bare 仓库路径模拟远程。
验证三条：clone 到确定性缓存、首次调用建基线、二次调用发现增量提交。
"""
import os

import pytest

os.environ["AI_CR_FAKE_REVIEWER"] = "1"

from tests.conftest import push_ai_commit  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch, repo_with_remote):
    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    from app.common.config import get_settings

    get_settings.cache_clear()
    yield repo_with_remote
    get_settings.cache_clear()


def test_check_repo_accepts_bare_remote_as_url(env):
    """bare 仓库路径当作 Git URL → clone 到缓存 → 首次建基线（不评历史）"""
    from app.service import check_repo, prepare_repo

    bare = str(env["remote"])
    cached = prepare_repo(bare)

    # 缓存目录确定性：同 URL 两次 prepare 得到同一路径
    assert prepare_repo(bare) == cached
    # clone 的是完整历史
    assert (cached / ".git").exists()

    reports = check_repo(bare)
    assert reports == []  # 首次调用 = 建立基线，不评历史


def test_check_repo_url_discovers_incremental_commit(env):
    """二次调用：bare 远程出现新提交 → 增量 fetch → 发现并评审"""
    from app.service import check_repo

    bare = str(env["remote"])
    assert check_repo(bare) == []  # 建立基线

    push_ai_commit(env["work"])  # 远程出现新 AI 提交

    reports = check_repo(bare)
    assert len(reports) == 1
    assert reports[0].commit_hash
    assert reports[0].findings, "fake reviewer 应产出 findings"


def test_local_path_still_works(env):
    """回归：本地路径调用行为不变（适配件不得破坏原有用法）"""
    from app.service import check_repo

    assert check_repo(str(env["work"])) == []  # 建立基线
    push_ai_commit(env["work"])
    reports = check_repo(str(env["work"]))
    assert len(reports) == 1
