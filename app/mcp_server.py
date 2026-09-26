"""MCP server（M2）：把 ai-commit-review 的四项能力暴露为 MCP 工具。

启动（stdio 传输）：
    uv --directory D:/NewWork/ai-commit-review run python -m app.mcp_server

写进任意 MCP 客户端配置（如 WorkBuddy 的 mcp.json）：
    {
      "mcpServers": {
        "ai-commit-review": {
          "command": "uv",
          "args": ["--directory", "D:/NewWork/ai-commit-review",
                   "run", "python", "-m", "app.mcp_server"]
        }
      }
    }

工具层保持薄（AGENTS 包边界规则）：参数接收 + Markdown 序列化，业务全在 service 层。
"""
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from app.service import check_repo, load_reports
from app.standard.declaration import resolve_standard

mcp = MCPServer("ai-commit-review")


@mcp.tool()
def run_commit_review(repo: str, remote: str = "origin",
                      branch: str = "", local_only: bool = False) -> str:
    """对指定 git 仓库执行一轮提交检查：发现新提交 → 三层评估 → 生成结构化评审报告。

    repo 支持本地仓库路径或任意 Git URL（GitHub / 本地裸仓库路径均可）。
    首次调用会建立基线（不评审历史提交），此后发现的新提交自动评审。
    仓库没有配置远程时传 local_only=true。
    """
    reports = check_repo(
        Path(repo), remote=remote, branch=branch or None,
        local_only=local_only,
    )
    if not reports:
        return "本轮没有发现待评审的新提交（首次调用为建立基线）。"
    lines = [f"本轮评审 {len(reports)} 个提交：\n"]
    for r in reports:
        lines.append(
            f"## {r.commit_hash[:10]} [{r.classified}] {r.subject}\n"
            f"- 标准来源：{r.standard_source}\n"
            f"- 检查 {len(r.checks)} 条（"
            + ", ".join(f"{c.name}:{c.status}" for c in r.checks) + "）\n"
            f"- 问题 {len(r.findings)} 个" + ("（degraded）" if r.degraded else "")
        )
        for f in r.findings:
            lines.append(
                f"### [{f.severity}] {f.title}\n"
                f"- 原因：{f.cause}\n"
                f"- 修复：{f.fix}\n"
                f"- 证据："
                + "; ".join(f"{e.file}:{e.line or '-'} {e.message}" for e in f.evidence)
            )
    lines.append("\n完整报告见 data/reports/*.json（get_review_report 可取详情）。")
    return "\n".join(lines)


@mcp.tool()
def list_review_reports() -> str:
    """列出全部历史评审报告（hash、分类、主题、问题数）"""
    reports = load_reports()
    if not reports:
        return "暂无评审报告。"
    lines = [f"共 {len(reports)} 份报告："]
    for r in reports:
        lines.append(
            f"- {r['commit_hash'][:10]} [{r['classified']}] {r['subject']} — "
            f"问题 {len(r['findings'])} 个（标准来源 {r['standard_source']}）"
        )
    return "\n".join(lines)


@mcp.tool()
def get_review_report(hash_prefix: str) -> str:
    """按提交 hash 前缀获取单份评审报告的完整 JSON"""
    matches = [r for r in load_reports() if r["commit_hash"].startswith(hash_prefix)]
    if not matches:
        return f"未找到 hash 前缀为 {hash_prefix} 的报告。"
    import json

    return json.dumps(matches[0], ensure_ascii=False, indent=2)


@mcp.tool()
def resolve_review_standard(repo: str) -> str:
    """查看指定仓库的标准声明解析结果（显式配置/自动探测/AI 兜底）"""
    checks, source, note = resolve_standard(Path(repo))
    lines = [f"标准来源：{source}（{note}）", "检查清单："]
    for c in checks:
        lines.append(f"- [{c.get('layer', 'l1')}] {c['name']}: `{c['cmd']}`")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
