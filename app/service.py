"""编排：一次完整检查 = 发现 → worktree 隔离 → 标准声明 → L1/L2 → L3 → 报告落盘"""
import json
import sys
import tempfile
from pathlib import Path

from app.common import gitcmd
from app.common.config import get_settings
from app.evaluators.l1_tools import run_check
from app.evaluators.l3_llm import get_reviewer
from app.schemas.models import CommitReview
from app.standard.declaration import resolve_standard
from app.watcher import discovery


def check_commit(repo: Path, commit: dict) -> CommitReview:
    """评审单个提交：worktree 隔离检出 → 标准声明 → 执行检查 → L3 → 组装报告"""
    worktree = Path(tempfile.mkdtemp(prefix="acr-wt-"))
    try:
        gitcmd.worktree_add(repo, worktree, commit["hash"])
        checks_def, source, note = resolve_standard(worktree)

        checks = []
        env_unavailable = False
        for c in checks_def:
            r = run_check(worktree, c)
            checks.append(r)
            if r.status == "env_unavailable":
                env_unavailable = True

        diff = gitcmd.show_diff(repo, commit["hash"])
        reviewer = get_reviewer()
        findings = reviewer.review(commit, diff, checks)

        return CommitReview(
            commit_hash=commit["hash"],
            author_name=commit["author_name"],
            author_email=commit["author_email"],
            subject=commit["subject"],
            classified=commit["classified"],
            branch=commit["branch"],
            repo_path=str(repo),
            standard_source=source,
            checks=checks,
            findings=findings,
            degraded=env_unavailable,
            notes=[note],
        )
    finally:
        try:
            gitcmd.worktree_remove(repo, worktree)
        except Exception as exc:  # noqa: BLE001 — 清理失败不阻塞报告，但留痕
            print(f"[warn] worktree 清理失败：{exc}", file=sys.stderr)


def check_repo(
    repo: Path,
    remote: str = "origin",
    branch: str | None = None,
    filters: dict | None = None,
    local_only: bool = False,
) -> list[CommitReview]:
    """入口：发现新提交 → 逐个评审 → 标记已评审 → 报告落盘"""
    commits = discovery.discover_new_commits(repo, remote, branch, filters,
                                             local_only=local_only)
    state = discovery._state_db(Path(get_settings().data_dir))
    reports: list[CommitReview] = []
    for commit in commits:
        review = check_commit(repo, commit)
        reports.append(review)
        discovery.mark_reviewed(state, repo, commit["hash"])
        save_report(review)
    return reports


def save_report(review: CommitReview) -> Path:
    """JSON 落盘：data/reports/<short_hash>.json（机器可聚合）"""
    from app.common.config import get_settings

    data_dir = Path(get_settings().data_dir) / "reports"
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{review.commit_hash[:10]}.json"
    path.write_text(
        json.dumps(review.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def load_reports() -> list[dict]:
    """读取全部报告（页面/CLI 用）"""
    from app.common.config import get_settings

    data_dir = Path(get_settings().data_dir) / "reports"
    if not data_dir.exists():
        return []
    out = []
    for p in sorted(data_dir.glob("*.json")):
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out
