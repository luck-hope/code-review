"""watch 常驻轮询（spec D1 / AC-2）

可测性设计：cycles 参数限制轮询次数（测试用），None = 无限（CLI 用）；
on_reports 回调把每轮新报告交出去（CLI 打印 / 测试收集）。
"""
import time
from collections.abc import Callable
from pathlib import Path

from app.common.config import get_settings
from app.schemas.models import CommitReview


def watch_cycle(repo: Path, remote: str = "origin", branch: str | None = None) -> list[CommitReview]:
    """一轮：fetch → 发现新提交 → 逐个评审 → 报告落盘"""
    from app.service import check_repo

    return check_repo(repo, remote=remote, branch=branch)


def watch_loop(
    repo: Path,
    remote: str = "origin",
    branch: str | None = None,
    interval: int | None = None,
    cycles: int | None = None,
    on_reports: Callable[[list[CommitReview]], None] | None = None,
) -> list[CommitReview]:
    """轮询主循环。cycles=None 表示无限（CLI）；测试传有限次数。"""
    settings = get_settings()
    interval = interval or settings.poll_interval
    all_reports: list[CommitReview] = []
    n = 0
    while cycles is None or n < cycles:
        n += 1
        try:
            reports = watch_cycle(repo, remote, branch)
            all_reports.extend(reports)
            if reports and on_reports:
                on_reports(reports)
        except Exception as exc:  # noqa: BLE001 — 常驻进程单轮失败不退出
            print(f"[warn] watch 第 {n} 轮失败：{exc}", file=__import__("sys").stderr)
        if cycles is not None and n >= cycles:
            break
        time.sleep(interval)
    return all_reports
