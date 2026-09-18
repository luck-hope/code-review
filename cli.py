"""CLI：check / watch / report 三命令（切片1 实现 check 与 report；watch 切片2）"""
import argparse
import json
import sys
import time
from pathlib import Path

from app.common.config import get_settings
from app.service import check_repo, load_reports


def cmd_check(args) -> int:
    repo = Path(args.repo).resolve()
    reports = check_repo(
        repo,
        remote=args.remote,
        branch=args.branch or None,
        filters={"classification": args.classification} if args.classification else None,
    )
    if not reports:
        print("没有发现待评审的新提交")
        return 0
    for r in reports:
        print(f"\n=== {r.commit_hash[:10]} [{r.classified}] {r.subject}")
        print(f"    标准来源：{r.standard_source} | 检查 {len(r.checks)} 条 | "
              f"问题 {len(r.findings)} 个 | degraded={r.degraded}")
        for c in r.checks:
            mark = {"pass": "✓", "fail": "✗", "env_unavailable": "⚠"}[c.status]
            print(f"    {mark} [{c.layer}] {c.name} ({c.duration_ms}ms)")
            for ev in c.evidence[:3]:
                print(f"        {ev.file}:{ev.line or '-'} — {ev.message[:80]}")
        for f in r.findings:
            print(f"    ◆ [{f.severity}] {f.title}")
            print(f"      原因：{f.cause}")
            print(f"      修复：{f.fix}")
            for alt in f.alternatives:
                print(f"      替代方案：{alt.name} — {alt.advantage}（{alt.fit_reason}）")
    print(f"\n报告已写入 {Path(get_settings().data_dir) / 'reports'}")
    return 0


def cmd_watch(args) -> int:
    """常驻轮询（切片2 的 AC-2 依赖此命令）"""
    settings = get_settings()
    repos = [Path(p.strip()) for p in settings.repos.split(",") if p.strip()]
    if args.repo:
        repos = [Path(args.repo).resolve()]
    if not repos:
        print("未配置监视仓库（KB_CR_REPOS 或 --repo）", file=sys.stderr)
        return 1
    print(f"watch 模式：{len(repos)} 个仓库，每 {settings.poll_interval}s 轮询一次，Ctrl+C 退出")
    while True:
        for repo in repos:
            try:
                check_repo(repo, remote=args.remote)
            except Exception as exc:  # noqa: BLE001 — 常驻进程单仓失败不退出
                print(f"[warn] {repo}: {exc}", file=sys.stderr)
        time.sleep(settings.poll_interval)


def cmd_report(args) -> int:
    reports = load_reports()
    if args.hash:
        reports = [r for r in reports if r["commit_hash"].startswith(args.hash)]
    if not reports:
        print("（无报告）")
        return 0
    for r in reports:
        print(json.dumps(r, ensure_ascii=False, indent=2) if args.json else
              f"{r['commit_hash'][:10]} [{r['classified']}] {r['subject']} — "
              f"问题 {len(r['findings'])} 个（{r['standard_source']}）")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="ai-commit-review",
                                     description="AI 提交检查 Agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="对仓库手动执行一轮检查")
    p_check.add_argument("repo", help="仓库路径")
    p_check.add_argument("--remote", default="origin")
    p_check.add_argument("--branch", default=None)
    p_check.add_argument("--classification", choices=["ai", "human"], default=None,
                         help="只检查该类提交（过滤器）")
    p_check.set_defaults(func=cmd_check)

    p_watch = sub.add_parser("watch", help="常驻轮询模式")
    p_watch.add_argument("--repo", default=None)
    p_watch.add_argument("--remote", default="origin")
    p_watch.set_defaults(func=cmd_watch)

    p_report = sub.add_parser("report", help="查看历史报告")
    p_report.add_argument("hash", nargs="?", default=None)
    p_report.add_argument("--json", action="store_true")
    p_report.set_defaults(func=cmd_report)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
