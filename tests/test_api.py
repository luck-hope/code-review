"""切片 3 API 测试：报告列表/详情/手动触发/标准固化（AC-3 的一部分）"""
import os

import pytest

os.environ["AI_CR_FAKE_REVIEWER"] = "1"

from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch, repo_with_remote):
    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    from app.common.config import get_settings

    get_settings.cache_clear()
    from app import main as webapp

    with TestClient(webapp.app) as c:
        yield c, repo_with_remote
    get_settings.cache_clear()


def test_reports_empty_then_check_then_list(client):
    c, repo = client
    assert c.get("/api/reports").json() == []

    from tests.conftest import push_ai_commit

    c.post("/api/check", json={"repo": str(repo["work"]), "remote": "origin"})  # 建基线
    push_ai_commit(repo["work"])
    resp = c.post("/api/check", json={"repo": str(repo["work"]), "remote": "origin"})
    assert resp.status_code == 200
    assert resp.json()["count"] == 1

    reports = c.get("/api/reports").json()
    assert len(reports) == 1
    h = reports[0]["commit_hash"]

    detail = c.get(f"/api/reports/{h[:10]}").json()
    assert detail["commit_hash"] == h
    assert detail["classified"] == "ai"
    assert detail["findings"]  # mock 评审产出了条目


def test_check_rejects_non_repo(client, tmp_path):
    c, repo = client
    empty = tmp_path / "empty"
    empty.mkdir()
    resp = c.post("/api/check", json={"repo": str(empty)})
    assert resp.status_code == 400


def test_finalize_probe_result(client, tmp_path):
    c, repo = client
    """AC-3：探测结果 → 固化为显式配置 → 再解析必须变 explicit"""
    repo = tmp_path / "proj"
    repo.mkdir()
    import subprocess

    subprocess.run(["git", "init", "-b", "main", str(repo)], capture_output=True)
    (repo / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")

    # 固化前是 probe
    before = c.get(f"/api/standard/resolve?repo={repo}").json()
    assert before["source"] == "probe"

    # 固化
    resp = c.post("/api/standard/finalize", json={"repo": str(repo)})
    assert resp.status_code == 200
    assert resp.json()["status"] == "finalized"

    # 固化后必须是 explicit
    after = c.get(f"/api/standard/resolve?repo={repo}").json()
    assert after["source"] == "explicit"

    # 重复固化 → already_explicit
    again = c.post("/api/standard/finalize", json={"repo": str(repo)}).json()
    assert again["status"] == "already_explicit"
