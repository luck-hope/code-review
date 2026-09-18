"""AC-2：--watch 常驻模式下，新提交在一个轮询周期内被自动发现并产出报告"""
import os

import pytest


@pytest.fixture()
def watch_env(tmp_path, monkeypatch):
    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    os.environ["AI_CR_FAKE_REVIEWER"] = "1"
    from app.common.config import get_settings

    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_watch_auto_discovers_commit(watch_env, repo_with_remote):
    """核心验收：watch 循环运行期间 push 的提交，无需人工触发即被评审"""
    from app.service import check_repo, load_reports
    from app.watcher.watch import watch_loop
    from tests.conftest import push_ai_commit

    work = repo_with_remote["work"]
    check_repo(work, remote="origin", branch="main")  # 首轮建基线
    h = push_ai_commit(work)  # watch 运行期间远程出现新提交

    collected: list = []
    watch_loop(
        work, remote="origin", branch="main",
        interval=1, cycles=5, on_reports=collected.extend,
    )

    assert any(r.commit_hash == h for r in collected), \
        f"watch 未在轮询周期内自动发现提交 {h[:10]}"
    # 报告同时已落盘
    saved = load_reports()
    assert any(r["commit_hash"] == h for r in saved)


def test_watch_survives_watch_errors(watch_env, repo_with_remote):
    """常驻进程：单轮失败（如 remote 不存在）不退出，继续下一轮"""
    from app.service import check_repo
    from app.watcher.watch import watch_loop
    from tests.conftest import push_ai_commit

    work = repo_with_remote["work"]
    check_repo(work, remote="origin", branch="main")
    push_ai_commit(work)

    collected: list = []
    watch_loop(
        work, remote="nonexistent-remote", branch="main",  # 这个 remote 必失败
        interval=1, cycles=2, on_reports=collected.extend,
    )
    # 失败轮不产出，但进程活着走完了 2 轮（无异常抛出即证明）
    assert isinstance(collected, list)
