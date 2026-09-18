"""工具语义表：回答"为什么退出码 0 就算正常"——每类检查的判定原理。

这张表是报告可信度的根：报告不只说"通过了"，还说"通过意味着什么"。
匹配规则：按命令/工具名包含关键词匹配，未命中走通用解释。
"""
from app.schemas.models import CheckResult

TOOL_SEMANTICS: list[tuple[str, str]] = [
    ("ruff",
     "ruff 是确定性 lint 规则引擎：对源码逐条套用规则，每条违规对应源码中一个"
     "**确定的 file:line 位置**，不存在模糊地带。退出码 0 = 扫描的全部文件都"
     "没有命中任何规则——'正常'的含义不是'大概没问题'，而是'每一条已启用规则"
     "都验证过了'。非 0 = 至少一处违规，每行输出即一条证据。"),
    ("pytest",
     "pytest 执行测试用例：退出码 0 = 全部用例通过，即代码的**既定行为**与"
     "断言一致；非 0 = 有用例失败，失败列表就是证据。注意边界：测试只能证明"
     "已有用例覆盖的行为，覆盖之外的问题它看不见。"),
    ("npm run lint",
     "lint 工具链与 ruff 同理：规则驱动的确定性检查，退出码 0 = 零违规。"),
    ("npm test",
     "npm test 执行项目声明的测试套件：退出码 0 = 全部通过；非 0 = 存在失败"
     "或测试环境本身故障（需区分：输出里有断言失败才是代码问题）。"),
    ("mypy",
     "mypy 做静态类型推导：不运行代码，只验证类型约定。退出码 0 = 所有类型"
     "标注自洽。类型错误不代表运行时一定崩，但代表约定被破坏。"),
    ("semgrep",
     "semgrep 是安全模式扫描：匹配已知危险模式（注入、硬编码密钥等）。"
     "退出码 0 = 未命中任何已知危险模式。"),
    ("tsc",
     "tsc（TypeScript 编译器检查）：退出码 0 = 类型系统全量验证通过。"),
]

_GENERIC = (
    "通用 Unix 约定：进程退出码 0 = 正常结束且未报告错误；非 0 = 异常。"
    "本条检查未命中内置语义表，如需精确解释请补充工具说明。"
)


def get_semantic(check: CheckResult) -> str:
    """按工具名/命令匹配语义解释"""
    haystack = f"{check.name} {check.cmd}".lower()
    for keyword, text in TOOL_SEMANTICS:
        if keyword in haystack:
            return text
    return _GENERIC
