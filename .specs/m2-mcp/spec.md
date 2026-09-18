# spec.md — M2：MCP server 化

> 变更依据：2026-09-18 讨论确定 MCP 为架构演进项（用户提出"通过 MCP 接入"）。
> 本里程碑不引入新依赖行为，只把既有能力以 MCP 工具形式暴露。

## 目标

把 ai-commit-review 的四项能力暴露为 MCP 工具，使任何 MCP 客户端
（WorkBuddy、agentloop 运行时、其他 agent）可以直接调用：

| 工具 | 功能 | 对应内部能力 |
|---|---|---|
| run_commit_review | 对仓库执行一轮检查，返回报告摘要 | service.check_repo |
| list_review_reports | 列出全部历史报告 | service.load_reports |
| get_review_report | 按 hash 前缀取单份报告详情 | service.load_reports |
| resolve_review_standard | 查看某仓库的标准声明解析结果（三级） | standard.resolve_standard |

## 非目标

- 不做远程传输（SSE/HTTP）——M1 只提供 stdio 传输（本地进程），符合单机定位
- 不做鉴权——单机工具

## 验收标准

- AC-M2-1：`mcp list_tools` 可见四个工具，名称与描述完整（离线测试）
- AC-M2-2：通过 MCP 客户端内存会话调用 list_review_reports / run_commit_review，
  返回与 service 层一致的结果（离线 fixture 测试）
- AC-M2-3：stdio 启动命令文档化（可写进任意 MCP 客户端配置）

## 设计约束

- 工具层薄：只做参数接收与结果序列化，业务全在 service 层（AGENTS 包边界规则）
- 返回值为 Markdown 文本（MCP 对人可读更友好），数据细节引用报告 JSON 路径
