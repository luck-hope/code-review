"""标准声明三级（spec D3）：显式配置 > 确定性探测 > AI 兜底 stub

返回 (checks, source)：checks = [{name, cmd, layer}]，source = standard_source。
"""
import re
from pathlib import Path

import yaml

from app.common.config import get_settings
from app.schemas.models import StandardSource

CONFIG_NAME = ".commit-review.yaml"

# 内置预设模板（plan P4）：语言 → L1 检查命令
PROBE_RULES: list[tuple[str, str, list[dict]]] = [
    # (探测信号文件, 语言, 预设检查)
    ("pyproject.toml", "python", [
        {"name": "lint", "cmd": "ruff check .", "layer": "l1"},
        {"name": "test", "cmd": "pytest -q", "layer": "l1"},
    ]),
    ("uv.lock", "python", [
        {"name": "lint", "cmd": "ruff check .", "layer": "l1"},
        {"name": "test", "cmd": "pytest -q", "layer": "l1"},
    ]),
    ("package.json", "node", [
        {"name": "lint", "cmd": "npm run lint --if-present", "layer": "l1"},
        {"name": "test", "cmd": "npm test --if-present", "layer": "l1"},
    ]),
]

_AI_HINT_RE = re.compile(r"ai|bot|copilot|claude|gpt", re.IGNORECASE)


def _explicit_config(repo: Path) -> list[dict] | None:
    cfg = repo / CONFIG_NAME
    if not cfg.exists():
        return None
    data = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
    checks = data.get("checks")
    if not checks or not isinstance(checks, list):
        return None
    return checks


def _probe(repo: Path) -> list[dict] | None:
    for signal, _lang, template in PROBE_RULES:
        if (repo / signal).exists():
            return template
    return None


def _ai_fallback(repo: Path) -> list[dict]:
    """切片 1：AI 兜底用 stub（确定性输出）；接真 LLM 后替换实现，签名不变"""
    return [{
        "name": "ai_guess_smoke",
        "cmd": f"echo 'ai fallback: 未识别到 {repo.name} 的构建信号，请补充 {CONFIG_NAME}'",
        "layer": "l1",
    }]


def resolve_standard(repo: Path) -> tuple[list[dict], StandardSource, str]:
    """三级解析。返回 (checks, source, 说明)"""
    explicit = _explicit_config(repo)
    if explicit:
        return explicit, "explicit", f"来自 {CONFIG_NAME} 显式声明"

    probed = _probe(repo)
    if probed:
        signals = ",".join(s for s, _t, _tpl in PROBE_RULES if (repo / s).exists())
        return probed, "probe", f"探测信号：{signals} → 使用内置预设模板"

    return _ai_fallback(repo), "ai_fallback", "无构建信号，AI 兜底（建议补充显式配置）"


def classify_author(name: str, email: str) -> str:
    """AI/用户分类：按配置的作者标识匹配（名或邮箱，大小写不敏感）"""
    markers = [m.strip().lower() for m in get_settings().ai_authors.split(",") if m.strip()]
    who = f"{name} {email}".lower()
    return "ai" if any(m in who for m in markers) else "human"
