# plan.md — ai-commit-review M1（MVP）

> 状态：待讨论。plan 回答"怎么做"，被否决的备选方案必须留痕。

## 技术决策

### P1 语言与框架：Python 3.11 + uv + FastAPI + sqlite
复用 ai-kb 已验证的工程套路（分层/契约单点/ruff/pytest 离线）。
**否决 TS**：与 ai-kb 同一套叙述成本最低，且 git 管道用 subprocess 与语言无关。
**否决 Go/Rust**：单机工具无性能诉求，引入第三语言学习成本不成比例。

### P2 git 操作：subprocess 调 git 命令（不引 GitPython）
fetch / rev-list / show / merge-tree / worktree 都是稳定 CLI；
subprocess 输出可断言、错误处理直观。
**否决 GitPython**：多一层抽象，MVP 用不到它的增量价值。

### P3 评审执行隔离：git worktree 临时检出
每个被评提交 `git worktree add` 到临时目录，跑完即删。
**否决直接在用户工作区跑**：会污染用户未提交的改动，这是硬伤。
**否决 clone 整仓库**：大仓库太慢，worktree 秒级。

### P4 标准声明三级（spec D3）实现路径
1. 显式：`<repo>/.commit-review.yaml`（checks: [{name, cmd}]）
2. 探测：构建文件映射表（pyproject.toml+uv.lock → Python 模板；package.json+lockfile → Node 模板）
3. AI 兜底：信号缺失/矛盾时，LLM 看仓库结构猜一套 → 展示给用户 → 确认后写回配置文件
**否决只做探测不写回**：每次重复猜，浪费且不可审计。

### P5 L3 评审：prompt 挂靠证据 + 报告模板字段强约束
输入 = diff + L1/L2 结构化结果；输出 JSON 按报告模板字段校验（Pydantic），
字段缺失/无证据引用 → 判为无效评审，重试一次后标记 degraded。
**否决自由文本评审**：不可聚合、不可信、无法测试。

### P6 调度：asyncio 单进程循环
--watch = asyncio 定时循环（间隔可配，默认 300s）；手动触发 = 同一入口同步跑一轮。
**否决 celery/APScheduler**：单机单用户，标准库够用。

## 模块结构

```
app/
├─ watcher/    # fetch + rev-list 发现 + AI/用户分类 + 去重（sqlite 状态）
├─ standard/   # 标准声明三级（配置/探测/AI 兜底）+ 内置预设模板
├─ evaluators/
│  ├─ l1_tools.py   # 工具链执行 + 输出解析（file:line 证据提取）
│  ├─ l2_custom.py  # 被检仓库自有命令
│  └─ l3_llm.py     # 证据挂靠评审（mockable）
├─ conflict/   # merge-tree 封装
├─ report/     # 报告模板校验（Pydantic）+ JSON 落盘 + 渲染
├─ api/        # FastAPI：触发/报告查看/配置固化
└─ common/     # config / git 命令封装 / logger
cli.py         # check / watch / report 三命令
web/           # 单页：报告列表 + 详情
```

## 风险

| 风险 | 缓解 |
|---|---|
| L3 评审质量不可信 | 证据挂靠强约束 + 字段完整性校验 + degraded 标记 |
| 被检仓库工具跑不起来（缺依赖） | worktree 内失败按"L1 环境不可用"降级，报告如实标注而非假装评审 |
| rev-list 判断 AI/用户分类错误 | 作者映射配置显式声明；分类只影响分组与默认过滤，不隐藏任何提交 |
| 大 diff 超 LLM 上下文 | 按 file 分块评审 + 汇总；M1 先按单提交上限截断并标注 truncated |

## 里程碑切分

- **切片 1（先做）**：手动检查单仓库全链路——发现→标准声明→L1→L3(mock)→报告 JSON。验收 AC-1/AC-6
- **切片 2**：--watch 常驻 + 自动发现（AC-2）+ 冲突评估（AC-4）
- **切片 3**：web 页面 + 探测固化交互 + AI 兜底写回（AC-3）+ 真实仓库实战（AC-5）
