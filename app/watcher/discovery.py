"""提交发现（spec FR-1）：fetch + rev-list + AI/用户分类 + sqlite 去重"""
import sqlite3
from pathlib import Path

from app.common import gitcmd
from app.common.config import get_settings
from app.standard.declaration import classify_author


def _state_db(data_dir: Path) -> sqlite3.Connection:
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(data_dir / "state.db")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS reviewed ("
        " repo TEXT, commit_hash TEXT, PRIMARY KEY (repo, commit_hash))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS baseline ("
        " repo TEXT, branch TEXT, sha TEXT, PRIMARY KEY (repo, branch))"
    )
    conn.commit()
    return conn


def get_baseline(conn: sqlite3.Connection, repo: Path, branch: str) -> str | None:
    cur = conn.execute(
        "SELECT sha FROM baseline WHERE repo = ? AND branch = ?", (str(repo), branch)
    )
    row = cur.fetchone()
    return row["sha"] if row else None


def set_baseline(conn: sqlite3.Connection, repo: Path, branch: str, sha: str) -> None:
    conn.execute(
        "INSERT INTO baseline (repo, branch, sha) VALUES (?, ?, ?)"
        " ON CONFLICT (repo, branch) DO UPDATE SET sha = excluded.sha",
        (str(repo), branch, sha),
    )
    conn.commit()


def already_reviewed(conn: sqlite3.Connection, repo: Path, commit_hash: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM reviewed WHERE repo = ? AND commit_hash = ?",
        (str(repo), commit_hash),
    )
    return cur.fetchone() is not None


def mark_reviewed(conn: sqlite3.Connection, repo: Path, commit_hash: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO reviewed (repo, commit_hash) VALUES (?, ?)",
        (str(repo), commit_hash),
    )
    conn.commit()


def discover_new_commits(
    repo: Path,
    remote: str = "origin",
    branch: str | None = None,
    filters: dict | None = None,
    local_only: bool = False,
) -> list[dict]:
    """发现新提交（未被评审过的），按 AI/用户分类。

    remote 模式：fetch 远程后按 FETCH_HEAD 对比；
    local_only 模式（仓库无 remote）：直接对比本地 HEAD。
    filters: {"authors": [...], "classification": "ai"|"human"|None}
    """
    settings = get_settings()
    remote_sha = None
    if not local_only:
        try:
            gitcmd.fetch(repo, remote)
            remote_sha = gitcmd.fetch_head_sha(repo, remote, branch or "main")
        except gitcmd.GitError:
            remote_sha = None  # 无 remote / fetch 失败 → 降级为本地模式
    branch = branch or gitcmd.current_branch(repo) or "main"
    if remote_sha is None:
        remote_sha = gitcmd.head_sha(repo, branch)

    state = _state_db(Path(settings.data_dir))
    baseline = get_baseline(state, repo, branch)

    # 语义：首次发现 = 建立基线（不评历史），此后才有"新提交"
    if baseline is None:
        set_baseline(state, repo, branch, remote_sha)
        return []

    filters = filters or {}
    allowed_authors = [a.lower() for a in filters.get("authors", [])]
    want_class = filters.get("classification")

    result: list[dict] = []
    for c in gitcmd.rev_list(repo, f"{baseline}..{remote_sha}"):
        if already_reviewed(state, repo, c.hash):
            continue
        cls = classify_author(c.author_name, c.author_email)
        if want_class and cls != want_class:
            continue
        if allowed_authors and not any(
            a in f"{c.author_name} {c.author_email}".lower() for a in allowed_authors
        ):
            continue
        result.append({
            "hash": c.hash, "author_name": c.author_name,
            "author_email": c.author_email, "subject": c.subject,
            "classified": cls, "branch": branch,
        })
    # 只有全量扫描才推进基线；过滤调用不推进（否则过滤器会"吃掉"另一类提交）
    if not want_class and not allowed_authors:
        set_baseline(state, repo, branch, remote_sha)
    return result
