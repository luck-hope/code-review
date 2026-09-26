"""git 命令封装（plan P2）：subprocess 直调，输出可断言。

所有函数第一个参数都是仓库路径；异常统一抛 GitError。
"""
import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(Exception):
    pass


def _run(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if check and result.returncode != 0:
        raise GitError(f"git {' '.join(args)} 失败: {result.stderr.strip()}")
    return result.stdout


@dataclass
class CommitInfo:
    hash: str
    author_name: str
    author_email: str
    subject: str


def is_repo(path: Path) -> bool:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--is-inside-work-tree"],
        capture_output=True, text=True, check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def fetch(repo: Path, remote: str = "origin") -> str:
    return _run(repo, "fetch", remote)


def fetch_head_sha(repo: Path, remote: str, branch: str) -> str | None:
    """从 FETCH_HEAD 解析指定分支的远程头 sha。

    不依赖 refs/remotes：部分沙箱环境下 remote-tracking 引用不持久化，
    而 FETCH_HEAD 是 fetch 的标准产物，跨环境稳定。
    FETCH_HEAD 行格式：<sha>\t<not-for-merge?>\tbranch '<branch>' of <url>
    """
    fetch_head = repo / ".git" / "FETCH_HEAD"
    if not fetch_head.exists():
        # worktree/子模块场景兜底
        fetch_head = repo / "FETCH_HEAD"
    if not fetch_head.exists():
        return None
    for line in fetch_head.read_text(encoding="utf-8", errors="replace").splitlines():
        # FETCH_HEAD 记录的是 URL 而非 remote 别名，只按分支名匹配
        if f"branch '{branch}'" in line:
            return line.split("\t")[0].strip()
    return None


def rev_list(repo: Path, range_spec: str) -> list[CommitInfo]:
    """按时间倒序列出范围内的提交（新→旧）"""
    out = _run(
        repo,
        "rev-list",
        "--format=%H%n%an%n%ae%n%s%n---",
        range_spec,
    )
    commits: list[CommitInfo] = []
    blocks = [b for b in out.split("commit ") if b.strip()]
    for block in blocks:
        lines = block.strip().splitlines()
        if len(lines) >= 5:
            commits.append(
                CommitInfo(
                    hash=lines[1].strip(),
                    author_name=lines[2].strip(),
                    author_email=lines[3].strip(),
                    subject=lines[4].strip(),
                )
            )
    return commits


def show_diff(repo: Path, commit: str, max_chars: int = 20000) -> str:
    diff = _run(repo, "show", commit, "--stat", "--patch", "--format=")
    if len(diff) > max_chars:
        return diff[:max_chars] + f"\n... [truncated, 原始 {len(diff)} 字符]"
    return diff


def worktree_add(repo: Path, target: Path, commit: str) -> None:
    _run(repo, "worktree", "add", "--detach", str(target), commit)


def worktree_remove(repo: Path, target: Path) -> None:
    _run(repo, "worktree", "remove", str(target), "--force")


def merge_tree(repo: Path, ours: str, theirs: str) -> list[str]:
    """试合并（不落盘）。返回冲突文件列表；无冲突返回空。

    git merge-tree --write-tree 在冲突时 exit 1，输出中含
    "CONFLICT (content): Merge conflict in <file>" 等行（兼容各版本格式）。
    """
    result = subprocess.run(
        ["git", "-C", str(repo), "merge-tree", "--write-tree", ours, theirs],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if result.returncode == 0:
        return []
    output = (result.stdout or "") + (result.stderr or "")
    conflicts: list[str] = []
    for line in output.splitlines():
        if "CONFLICT" in line and " in " in line:
            filename = line.rsplit(" in ", 1)[-1].strip().rstrip(".:")
            if filename and filename not in conflicts:
                conflicts.append(filename)
    return conflicts


def default_remote_branch(repo: Path, remote: str) -> str:
    """取远程默认分支名（HEAD 指向）"""
    out = _run(repo, "symbolic-ref", f"refs/remotes/{remote}/HEAD", check=False)
    out = out.strip()
    return out.split("/", 2)[-1] if out else "main"

def head_sha(repo: Path, branch: str = "HEAD") -> str | None:
    out = _run(repo, "rev-parse", "--verify", branch, check=False)
    return out.strip() or None


def current_branch(repo: Path) -> str | None:
    out = _run(repo, "symbolic-ref", "--short", "HEAD", check=False)
    return out.strip() or None


def clone(source: str, dest: Path) -> str:
    """克隆任意 Git 源到 dest（GitHub URL / 本地路径 / bare 仓库路径——同一套协议）"""
    result = subprocess.run(
        ["git", "clone", source, str(dest)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        check=False,
    )
    if result.returncode != 0:
        raise GitError(f"git clone {source} 失败: {result.stderr.strip()}")
    return result.stdout
