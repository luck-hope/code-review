"""T3 提交发现：fetch + 分类 + 过滤 + 去重"""

from app.common.config import get_settings
from app.watcher.discovery import discover_new_commits


def _clear_settings_cache():
    get_settings.cache_clear()


def test_discover_finds_ai_commit(repo_with_remote, monkeypatch, tmp_path):
    from tests.conftest import push_ai_commit

    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    _clear_settings_cache()
    discover_new_commits(repo_with_remote["work"], "origin", "main")  # 建基线
    push_ai_commit(repo_with_remote["work"])

    found = discover_new_commits(repo_with_remote["work"], "origin", "main")
    _clear_settings_cache()
    assert len(found) == 1
    assert found[0]["classified"] == "ai"
    assert found[0]["subject"] == "feat: AI 功能提交"


def test_discover_dedup_after_review(repo_with_remote, monkeypatch, tmp_path):
    from app.watcher import discovery
    from tests.conftest import push_ai_commit

    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    _clear_settings_cache()
    discover_new_commits(repo_with_remote["work"], "origin", "main")  # 建基线
    h = push_ai_commit(repo_with_remote["work"])

    state = discovery._state_db(tmp_path / "data")
    discovery.mark_reviewed(state, repo_with_remote["work"], h)

    found = discover_new_commits(repo_with_remote["work"], "origin", "main")
    _clear_settings_cache()
    assert all(c["hash"] != h for c in found), "已评审的提交不得再次出现"


def test_classification_filter(repo_with_remote, monkeypatch, tmp_path):
    from tests.conftest import push_ai_commit

    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    _clear_settings_cache()
    discover_new_commits(repo_with_remote["work"], "origin", "main")  # 建基线

    # 人提交一个，AI 提交一个
    (repo_with_remote["work"] / "human.py").write_text("x = 1\n", encoding="utf-8")
    from tests.conftest import _git

    _git(repo_with_remote["work"], "add", ".")
    _git(repo_with_remote["work"], "commit", "-m", "feat: 人工提交")
    push_ai_commit(repo_with_remote["work"])

    only_ai = discover_new_commits(repo_with_remote["work"], "origin", "main",
                                   filters={"classification": "ai"})
    only_human = discover_new_commits(repo_with_remote["work"], "origin", "main",
                                      filters={"classification": "human"})
    _clear_settings_cache()
    assert all(c["classified"] == "ai" for c in only_ai)
    assert all(c["classified"] == "human" for c in only_human)
    assert len(only_ai) >= 1 and len(only_human) >= 1
