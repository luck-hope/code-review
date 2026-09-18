"""L1/L2 检查执行器：在临时 worktree 中跑命令，提取 file:line 证据"""
import re
import subprocess
import time
from pathlib import Path

from app.schemas.models import CheckResult, Evidence

# file:line 证据提取：兼容 ruff/eslint/mypy/tsc 常见输出格式
_EVIDENCE_RE = re.compile(r"^([^\s:][^:]*?):(\d+):\d*:? ?(.*)$")


def run_check(worktree: Path, check: dict, timeout: int = 120) -> CheckResult:
    """在 worktree 目录执行一条检查命令。命令不存在 → env_unavailable（如实降级）"""
    name, cmd = check["name"], check["cmd"]
    started = time.time()
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=str(worktree),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        from app.evaluators.tool_semantics import get_semantic

        failed = CheckResult(
            name=name, cmd=cmd, layer=check.get("layer", "l1"),
            status="env_unavailable", raw_tail=f"环境不可用：{exc}",
        )
        failed.semantic = get_semantic(failed)
        return failed
    duration = int((time.time() - started) * 1000)
    output = (result.stdout or "") + (result.stderr or "")
    status = "pass" if result.returncode == 0 else "fail"
    result_obj = CheckResult(
        name=name, cmd=cmd, layer=check.get("layer", "l1"),
        status=status, exit_code=result.returncode, duration_ms=duration,
        evidence=extract_evidence(output, tool=name),
        raw_tail=output[-1500:],
    )
    from app.evaluators.tool_semantics import get_semantic

    result_obj.semantic = get_semantic(result_obj)  # 根节点：判定原理随报告存档
    return result_obj


def extract_evidence(output: str, tool: str) -> list[Evidence]:
    """从工具输出提取 file:line 证据。兼容两种格式：
    ① 旧式单行：path:line:col: message
    ② ruff 新式：消息行在前，" --> path:line:col" 定位行在后（消息取前一行）
    """
    evidence: list[Evidence] = []
    last_message = ""

    def _emit(file: str, line_no: int, message: str) -> None:
        if not file.endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go")):
            return
        if any(e.file == file and e.line == line_no for e in evidence):
            return
        evidence.append(Evidence(file=file, line=line_no, tool=tool,
                                 message=message or file))
        if len(evidence) >= 20:
            return

    for raw in output.splitlines():
        line = raw.strip()
        if not line or line.startswith(("Found ", "Checking", "help:")):
            continue

        if "-->" in line:  # ruff 新式定位行
            loc = line.split("-->", 1)[1].strip()
            m = re.match(r"^(.*?):(\d+)", loc)
            if m:
                _emit(m.group(1), int(m.group(2)), last_message)
                last_message = ""
            continue

        m = _EVIDENCE_RE.match(line)  # 旧式单行
        if m:
            file, line_no, message = m.group(1), int(m.group(2)), m.group(3).strip()
            if file.endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go")):
                _emit(file, line_no, message or line)
                last_message = ""
            continue

        if line and not line[0].isdigit():  # 非定位行 → 视为消息，供下一条定位行引用
            last_message = line
    return evidence
