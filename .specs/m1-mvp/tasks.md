# tasks.md — ai-commit-review M1

> 规则：未通过验收的任务不得标 done；偏差记录进 notes/。

## 切片 1：手动检查单仓库全链路（AC-1 / AC-6）

| # | 任务 | 验收方式 | 状态 |
|---|---|---|---|
| T1 | 项目骨架（uv/ruff/AGENTS/契约单点） | uv sync 成功，ruff check 通过 | todo |
| T2 | git 命令封装（fetch/rev-list/show/worktree/merge-tree） | 单测：fixture 仓库上各命令行为正确 | todo |
| T3 | 提交发现 + AI/用户分类 + 去重状态 | 单测：新提交被发现一次，重复不重复报 | todo |
| T4 | 标准声明三级（配置>探测>AI兜底stub） | 单测：三级优先级各有用例（AC-3 的一部分） | todo |
| T5 | L1 工具链执行器 + file:line 证据提取 | 单测：对含 F841 的提交产出证据 | todo |
| T6 | L3 评审 Mock（模板字段强校验） | 单测：mock 产出通过 Finding 校验 | todo |
| T7 | 报告落盘（JSON）+ 端到端 check 命令 | 端到端：fixture 仓库 check → JSON 含全部字段（AC-1） | todo |
| T8 | 冲突评估 merge-tree | 单测：构造冲突分支能列出冲突文件（AC-4） | todo |

## 切片 2：--watch 常驻 + 自动发现（AC-2）

| # | 任务 | 验收方式 | 状态 |
|---|---|---|---|
| T9 | asyncio 轮询循环 + watch 命令 | 集成测试：追加提交后一个周期内自动产出报告 | todo |

## 切片 3：web 页面 + 探测固化 + 真实实战（AC-3/AC-5）

| # | 任务 | 验收方式 | 状态 |
|---|---|---|---|
| T10 | FastAPI + 报告列表/详情页 | TestClient 断言 | todo |
| T11 | 探测结果一键固化为 .commit-review.yaml | 单测 | todo |
| T12 | 对 ai-kb 仓库真实检查一轮 | 报告人可读（AC-5） | todo |
