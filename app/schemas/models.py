"""契约单点：评审报告模板（用户设计的六字段 + 建议四字段）+ 检查结果"""
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["blocker", "major", "minor", "nit"]
StandardSource = Literal["explicit", "probe", "ai_fallback"]


class Evidence(BaseModel):
    """证据锚点：file:line + 工具来源（AGENTS：AI 意见必须挂靠证据）"""

    file: str
    line: int | None = None
    tool: str
    message: str
    code_context: str | None = None  # 案发现场：目标行前后源码（评审时捕获）


class Alternative(BaseModel):
    name: str
    advantage: str
    fit_reason: str  # 为什么适配当前项目（硬字段，禁止通用套话）


class Finding(BaseModel):
    """单个问题的完整评审（report-template-draft.md 的落地）"""

    title: str  # 问题评估
    cause: str  # 原因说明
    fix: str  # 修复方案
    replaced: str | None = None  # 替代品 + 替代原因
    alternatives: list[Alternative] = Field(min_length=1)  # 推荐方案至少 1 个
    evidence: list[Evidence] = Field(min_length=1)
    severity: Severity = "minor"
    verification: str  # 验证方式
    blast_radius: str  # 波及范围


class CheckResult(BaseModel):
    """L1/L2 单条检查的执行结果"""

    name: str
    cmd: str
    layer: Literal["l1", "l2"]
    status: Literal["pass", "fail", "env_unavailable"]
    exit_code: int | None = None
    duration_ms: int = 0
    semantic: str = ""  # "为什么退出码 0 就算正常"——检查的判定原理
    evidence: list[Evidence] = Field(default_factory=list)
    raw_tail: str = ""  # 原始输出尾部，供报告引用


class CommitReview(BaseModel):
    """一次提交评审的完整报告"""

    commit_hash: str
    author_name: str
    author_email: str
    subject: str
    classified: Literal["ai", "human"]
    branch: str
    repo_path: str
    standard_source: StandardSource
    checks: list[CheckResult] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    degraded: bool = False
    notes: list[str] = Field(default_factory=list)
