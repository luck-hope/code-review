"""编排：一次完整检查 = 发现 → worktree 隔离 → 标准声明 → L1/L2 → L3 → 报告落盘"""
import hashlib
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

        # 案发现场捕获：worktree 删除前，把证据指向的源码上下文读进报告（用户可展开直视）
        _attach_code_contexts(worktree, checks, findings)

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


def _read_code_context(worktree: Path, rel_file: str, line: int | None,
                       before: int = 4, after: int = 8) -> str | None:
    """读目标行前后源码，带行号标注；目标行以 >>> 标记"""
    target = worktree / rel_file
    if not target.exists():
        return None
    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    if not lines:
        return None
    center = min(max(line or 1, 1), len(lines))
    lo, hi = max(1, center - before), min(len(lines), center + after)
    out = [f"{i:>4} | {lines[i-1]}{'   ← ← ← 案发现场' if i == center else ''}"
           for i in range(lo, hi + 1)]
    return f"{rel_file} 第 {center} 行附近：\n" + "\n".join(out)


def _attach_code_contexts(worktree: Path, checks, findings) -> None:
    """把 worktree 里的源码上下文挂到所有证据上（文件存在才挂）"""
    for check in checks:
        for ev in check.evidence:
            if ev.line:
                ev.code_context = _read_code_context(worktree, ev.file, ev.line)
    for finding in findings:
        for ev in finding.evidence:
            if ev.line and not ev.code_context:
                ev.code_context = _read_code_context(worktree, ev.file, ev.line)


def prepare_repo(source: str) -> Path:
    """远程化适配件：repo 参数统一入口。

    - 本地仓库路径（存在且是 git 仓库）→ 原样使用
    - 其余按 Git URL 处理（GitHub / 本地裸仓库路径——同一套协议）：
      clone 或增量 fetch 到 data_dir/remote-cache/<hash> 的确定性缓存目录。

    缓存路径必须确定：state.db 以 repo 路径为 key 存 baseline/已评审去重，
    路径漂移会导致"首次发现"语义失效（每次都重建基线、永不评审）。
    """
    candidate = Path(source)
    try:
        if candidate.exists() and gitcmd.is_repo(candidate):
            return candidate
    except OSError:
        pass
    url_hash = hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]
    cache = Path(get_settings().data_dir) / "remote-cache" / url_hash
    if (cache / ".git").exists():
        gitcmd.fetch(cache, "origin")  # 增量更新
    else:
        cache.parent.mkdir(parents=True, exist_ok=True)
        gitcmd.clone(source, cache)
    return cache


def check_repo(
    repo: str,
    remote: str = "origin",
    branch: str | None = None,
    filters: dict | None = None,
    local_only: bool = False,
) -> list[CommitReview]:
    """入口：发现新提交 → 逐个评审 → 标记已评审 → 报告落盘。

    repo 支持本地仓库路径或任意 Git URL（本地裸仓库路径亦可——
    即远程部署形态的本地模拟：同一套 clone/fetch 协议）。
    """
    repo_path = prepare_repo(str(repo))
    return _check_repo_impl(repo_path, remote, branch, filters, local_only)


def _check_repo_impl(
    repo: Path,
    remote: str = "origin",
    branch: str | None = None,
    filters: dict | None = None,
    local_only: bool = False,
) -> list[CommitReview]:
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
