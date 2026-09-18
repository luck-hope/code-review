"""AC-M2-1/2：MCP 工具注册与内存调用（全程离线）"""
import os

import pytest

os.environ["AI_CR_FAKE_REVIEWER"] = "1"


@pytest.fixture()
def mcp_env(tmp_path, monkeypatch, repo_with_remote):
    monkeypatch.setenv("KB_CR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KB_CR_AI_AUTHORS", "ai-bot")
    from app.common.config import get_settings

    get_settings.cache_clear()
    yield repo_with_remote
    get_settings.cache_clear()


def test_four_tools_registered(mcp_env):
    from app.mcp_server import mcp

    tools = __import__("asyncio").run(mcp.list_tools())
    names = {t.name for t in tools}
    assert {"run_commit_review", "list_review_reports",
            "get_review_report", "resolve_review_standard"} <= names


def _call(mcp, name, args):
    import asyncio

    result = asyncio.run(mcp.call_tool(name, args))
    if isinstance(result, tuple):  # mcp 1.x 返回元组
        return result[0][0].text
    return result.content[0].text  # mcp 2.x 返回 CallToolResult


def test_run_commit_review_via_mcp(mcp_env):
    from app.mcp_server import mcp
    from tests.conftest import push_ai_commit

    work = mcp_env["work"]
    _call(mcp, "run_commit_review", {"repo": str(work), "remote": "origin"})  # 建基线
    push_ai_commit(work)
    text = _call(mcp, "run_commit_review", {"repo": str(work), "remote": "origin"})
    assert "本轮评审 1 个提交" in text
    assert "[ai]" in text and "F401" in text  # mock 评审引用了真实 L1 证据（ruff 首条）


def test_list_and_get_report_via_mcp(mcp_env):
    from app.mcp_server import mcp
    from tests.conftest import push_ai_commit

    work = mcp_env["work"]
    _call(mcp, "run_commit_review", {"repo": str(work), "remote": "origin"})
    push_ai_commit(work)
    _call(mcp, "run_commit_review", {"repo": str(work), "remote": "origin"})

    listing = _call(mcp, "list_review_reports", {})
    assert "共 1 份报告" in listing

    import json
    import re

    h = re.search(r"- ([0-9a-f]{10})", listing).group(1)
    reports = json.loads(_call(mcp, "get_review_report", {"hash_prefix": h}))
    assert reports["classified"] == "ai"


def test_resolve_standard_via_mcp(mcp_env):
    from app.mcp_server import mcp

    text = _call(mcp, "resolve_review_standard", {"repo": str(mcp_env["work"])})
    assert "标准来源：explicit" in text  # fixture 有 .commit-review.yaml
    assert "ruff check ." in text
