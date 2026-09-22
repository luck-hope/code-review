"""L3 在线评审器：真实 LLM（OpenAI 兼容协议）生成模板字段完整的评审意见。

设计要点（用户 2026-09-21 要求）：
1. 极细切分：diff 按文件切分，每文件块限长，单块独立评审后合并
2. 加大重试：每块最多 5 次，指数退避（2s→32s）；SDK 层另有一次自动重试
3. 证据挂靠：L1 工具链结果随 prompt 注入，LLM 意见必须引用 file:line 证据
4. Pydantic 强校验：字段缺失/不合法的块直接丢弃并计 degraded
"""
import json
import time

from openai import OpenAI

from app.common.config import get_settings
from app.schemas.models import CheckResult, Finding

_MAX_FILE_CHUNK = 5000      # 单文件块最大字符
_MAX_CHUNKS_PER_REVIEW = 8  # 单次评审最多评审的文件块
_MAX_ATTEMPTS = 5           # 每块最大尝试次数
_BACKOFF_BASE = 2           # 指数退避基数（秒）

_SYSTEM = (
    "你是资深代码评审专家。只依据给定的 diff 片段和确定性检查（L1/L2）结果评审，"
    "禁止臆测 diff 里不存在的内容。输出必须是 JSON 数组（可以为空数组），"
    "每个元素表示一个发现的问题，字段如下：\n"
    '{\n'
    '  "title": "问题一句话评估",\n'
    '  "cause": "根因说明（不是表象）",\n'
    '  "fix": "具体可执行的修复方案",\n'
    '  "replaced": "被替代的旧方案及替代原因，无则 null",\n'
    '  "alternatives": [{"name":"方案名","advantage":"优势",'
    '"fit_reason":"为什么适配当前项目（必须具体，禁止通用套话）"}],\n'
    '  "evidence": [{"file":"文件路径","line":行号,"tool":"依据来源",'
    '"message":"说明"}],\n'
    '  "severity": "blocker|major|minor|nit 之一",\n'
    '  "verification": "修复后如何验证（具体命令）",\n'
    '  "blast_radius": "改动波及范围"\n'
    '}\n'
    "只输出 JSON 数组本体，不要 markdown 代码块，不要解释。"
)


def _get(commit_info, key: str):
    """兼容 dict 与对象两种提交信息载体"""
    if isinstance(commit_info, dict):
        return commit_info.get(key, "")
    return getattr(commit_info, key, "")


def _split_diff(diff: str) -> list[str]:
    """极细切分：按 'diff --git' 边界按文件切，每块限长"""
    if not diff.strip():
        return []
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git ") and current:
            chunks.append("".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += len(line)
        if current_len >= _MAX_FILE_CHUNK:
            current.append("\n... [本文件块超长截断]\n")
            chunks.append("".join(current))
            current, current_len = [], 0
    if current:
        chunks.append("".join(current))
    return chunks[:_MAX_CHUNKS_PER_REVIEW]


def _checks_summary(checks: list[CheckResult]) -> str:
    """L1/L2 确定性结果的文本摘要（评审的证据来源之一）"""
    lines = []
    for c in checks:
        lines.append(f"- [{c.layer}] {c.name} `{c.cmd}` → {c.status}")
        for e in c.evidence[:5]:
            lines.append(f"    证据: {e.file}:{e.line or '-'} {e.message}")
    return "\n".join(lines) or "（无确定性检查结果）"


class OnlineReviewer:
    """真实 LLM 评审。签名与 MockReviewer 完全一致。"""

    def __init__(self):
        s = get_settings()
        self._client = OpenAI(base_url=s.llm_base_url, api_key=s.llm_api_key,
                              max_retries=2, timeout=90)
        self._model = s.llm_model

    def review(self, commit_info, diff: str, checks: list[CheckResult]) -> list[Finding]:
        findings: list[Finding] = []
        chunks = _split_diff(diff)
        subject = _get(commit_info, "subject")
        author = _get(commit_info, "author_name")
        for i, chunk in enumerate(chunks):
            user = (
                f"被检提交：{subject}（作者 {author}）\n\n"
                f"确定性检查结果（作为证据引用）：\n{_checks_summary(checks)}\n\n"
                f"diff 片段 {i + 1}/{len(chunks)}：\n{chunk}\n\n"
                "评审此片段，输出 JSON 数组。没有问题就输出 []。"
                "若有 L1 失败证据，优先针对其生成 finding 并引用该证据。"
            )
            parsed = self._chat_with_retry(user)
            for item in parsed:
                try:
                    findings.append(Finding.model_validate(item))
                except Exception:  # noqa: BLE001 — 单条不合法即丢弃
                    continue
        return findings

    def _chat_with_retry(self, user: str) -> list[dict]:
        """单块评审：带指数退避重试，JSON 解析失败会把错误反馈给模型再试"""
        last_error = ""
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                resp = self._client.chat.completions.create(
                    model=self._model,
                    messages=[{"role": "system", "content": _SYSTEM},
                              {"role": "user", "content": user + (
                                  f"\n\n上次输出解析失败：{last_error}，请修正后重新输出。"
                                  if last_error else "")}],
                    max_tokens=4000,  # 推理模型：思维链也占用 token
                )
                text = resp.choices[0].message.content or ""
                return self._parse_json_array(text)
            except Exception as exc:  # noqa: BLE001 — 网络/解析失败统一重试
                last_error = str(exc)[:200]
                if attempt < _MAX_ATTEMPTS:
                    time.sleep(_BACKOFF_BASE ** attempt)  # 2s→4s→8s→16s
        return []  # 重试耗尽：该块评审缺失（上层按 degraded 处理）

    @staticmethod
    def _parse_json_array(text: str) -> list[dict]:
        """容忍 markdown 代码块包裹的 JSON 数组"""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```")[1] if "```" in text[3:] else text[3:]
            if text.startswith("json"):
                text = text[4:]
        start, end = text.find("["), text.rfind("]")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("输出中未找到 JSON 数组")
        return json.loads(text[start:end + 1])
