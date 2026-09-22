# tasks.md — M2：MCP server 化

| # | 任务 | 验收方式 | 状态 |
|---|---|---|---|
| T1 | mcp 2.x 依赖接入 + FastMCP→MCPServer 迁移 | import 成功 | done |
| T2 | 四个 MCP 工具（run/list/get/resolve） | AC-M2-1：list_tools 可见四工具 | done |
| T3 | 内存会话调用测试（AC-M2-2） | fixture 仓库 run→报告含真实 L1 证据 | done |
| T4 | stdio 启动文档化（AC-M2-3） | mcp_server.py 头部注释含配置示例 | done |

验收记录：2026-09-18 21:40 全部通过（21 tests 全绿，含 4 个 MCP 专用测试）。
