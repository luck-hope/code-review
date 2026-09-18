"""L3 语义评审：协议 + 切片 1 的 Mock 实现。

强约束（plan P5）：产出必须通过 Finding 校验（六字段+证据挂靠），无效则 degraded。
真实 LLM 实现放同一个 Reviewer 协议后面，签名不变。
"""
from typing import Protocol

from app.schemas.models import CheckResult, Finding


class ReviewerNotConfigured(Exception):
    pass


class Reviewer(Protocol):
    def review(self, commit_info, diff: str, checks: list[CheckResult]) -> list[Finding]: ...


class MockReviewer:
    """切片 1：确定性 mock——基于 L1 失败证据生成模板完整的问题条目。

    好处：AC-1/AC-6 离线可测；真实 LLM 上线后只需替换本类。
    """

    def review(self, commit_info, diff: str, checks: list[CheckResult]) -> list[Finding]:
        findings: list[Finding] = []
        for check in checks:
            if check.status != "fail" or not check.evidence:
                continue
            ev = check.evidence[0]
            findings.append(
                Finding(
                    title=f"{check.name} 检查未通过：{check.cmd}",
                    cause=f"提交引入了 {ev.tool} 规则无法通过的代码（{ev.file}:{ev.line}），"
                          f"工具报错：{ev.message}",
                    fix=f"定位 {ev.file} 第 {ev.line} 行，按 {ev.tool} 规则修正后重新提交",
                    replaced=None,
                    alternatives=[{
                        "name": "IDE 实时检查",
                        "advantage": "提交前即发现，省一轮返工",
                        "fit_reason": "AI 产出常在无人值守时生成，事前规则比对事后评审更省",
                    }],
                    evidence=[e.model_dump() for e in check.evidence[:5]],
                    severity="major",
                    verification=f"重跑 `{check.cmd}`，退出码为 0 且无该文件:行号的报告",
                    blast_radius=f"限于 {ev.file}，未见跨模块调用",
                )
            )
        if not findings and checks:
            all_pass = all(c.status == "pass" for c in checks)
            findings.append(
                Finding(
                    title="静态检查全通过" if all_pass else "检查未产生可用证据",
                    cause="所有 L1/L2 检查退出码为 0" if all_pass
                          else "部分检查环境不可用，无法取得确定性证据",
                    fix="无需修复" if all_pass else "在被检仓库补充 .commit-review.yaml 声明有效检查",
                    alternatives=[{
                        "name": "接入更多确定性工具",
                        "advantage": "证据密度决定评审上限",
                        "fit_reason": "mock/真实 LLM 的意见质量完全依赖 L1 证据的丰富度",
                    }],
                    evidence=[{
                        "file": "(repo)", "line": None,
                        "tool": "ai-commit-review", "message": "check aggregate",
                    }],
                    severity="nit",
                    verification="评审报告的 checks 段落全部 pass",
                    blast_radius="无",
                )
            )
        return findings


def get_reviewer() -> Reviewer:
    """真实 LLM 配置齐备时启用在线评审，否则 mock（AC-6：测试环境永远走 mock）"""
    import os

    if os.environ.get("AI_CR_FAKE_REVIEWER") == "1":
        return MockReviewer()
    from app.common.config import get_settings

    s = get_settings()
    if s.llm_base_url and s.llm_api_key and s.llm_model:
        from app.evaluators.l3_real import OnlineReviewer

        return OnlineReviewer()
    return MockReviewer()
