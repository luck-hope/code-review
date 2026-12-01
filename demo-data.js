/* GitHub Pages 静态演示：后端 API 不在线时，用内置样例数据接管 /api/*
 * 仅用于线上预览页面效果；本地启动 FastAPI 后不会加载此文件。 */
(() => {
  const reports = [
    {
      commit_hash: "3c2cb1c9a8f0d4e5b6c7d8e9f0a1b2c3d4e5f607",
      author_name: "ai-bot",
      author_email: "ai-bot@users.noreply.github.com",
      subject: "feat(l3): 在线评审接入真实 LLM 网关（极细切分 + 指数退避）",
      classified: "ai",
      branch: "master",
      repo_path: "D:\\NewWork\\ai-commit-review",
      standard_source: "explicit",
      degraded: true,
      notes: [
        "探测信号：pyproject.toml + .commit-review.yaml → explicit 标准",
        "mypy 未安装，L2 类型检查标记 env_unavailable",
      ],
      checks: [
        {
          name: "ruff", cmd: "uv run ruff check .", layer: "l1", status: "pass",
          exit_code: 0, duration_ms: 731,
          semantic: "ruff 退出码 0 表示未发现 lint 违规；规则集由 pyproject.toml 的 [tool.ruff] 决定，因此退出码 0 可以作为「风格检查通过」的确定性依据。",
          evidence: [], raw_tail: "",
        },
        {
          name: "pytest", cmd: "uv run pytest -q", layer: "l1", status: "fail",
          exit_code: 1, duration_ms: 4820,
          semantic: "pytest 退出码 0 表示全部用例通过；非 0 表示存在失败、错误或收集失败，需结合输出定位。",
          evidence: [
            {
              file: "tests/test_l3_llm.py", line: 42, tool: "pytest",
              message: "AssertionError: 实际重试 5 次后仍抛出，期望第 3 次成功（mock 侧只准备了 3 个响应）",
              code_context: "  40 |     reviewer = L3Reviewer(client=mock_client)\n  41 |     findings = reviewer.review(commit, diff, checks)\n  42 |     assert mock_client.calls == 3   ← ← ← 案发现场\n  43 |     assert findings == []",
            },
          ],
          raw_tail: "FAILED tests/test_l3_llm.py::test_retry_backoff - AssertionError",
        },
        {
          name: "mypy", cmd: "uv run mypy app", layer: "l2", status: "env_unavailable",
          exit_code: null, duration_ms: 0,
          semantic: "mypy 未安装时无法执行类型检查，应标记 env_unavailable 而非 pass——避免把「没跑」误判成「通过」。",
          evidence: [], raw_tail: "mypy: command not found",
        },
      ],
      findings: [
        {
          title: "重试循环没有区分可重试错误与请求构造错误，参数错误也会被重试 5 次",
          cause: "except Exception 兜底捕获了所有异常，包括 Pydantic 校验失败与 401/403 这类不可恢复错误，导致无效请求被反复放大。",
          fix: "只对 APITimeoutError、429 与 5xx 做指数退避；4xx（除 429）直接抛出并计入 degraded，避免无意义重试。",
          replaced: null,
          alternatives: [
            {
              name: "tenacity", advantage: "重试策略声明式表达，退避/抖动/停止条件都能单测覆盖",
              fit_reason: "项目已用 uv 管理依赖，tenacity 体积小，且可直接基于 openai SDK 的异常类型配置 retry_if_exception_type",
            },
          ],
          evidence: [
            {
              file: "app/evaluators/l3_real.py", line: 118, tool: "ai-review",
              message: "except Exception 覆盖范围过宽，吞掉了不可重试错误",
              code_context: " 116 |     for attempt in range(_MAX_ATTEMPTS):\n 117 |         try:\n 118 |             resp = client.chat.completions.create(model=..., messages=...)\n 119 |         except Exception as exc:   ← ← ← 案发现场\n 120 |             wait = _BACKOFF_BASE ** attempt\n 121 |             time.sleep(wait)",
            },
          ],
          severity: "major",
          verification: "uv run pytest tests/test_l3_llm.py -q；新增 401 用例并断言 SDK 只被调用一次",
          blast_radius: "仅影响 L3 在线评审的重试路径，不涉及 L1/L2 执行与报告结构",
        },
        {
          title: "单次评审最多 8 个文件块，超出的 diff 被静默丢弃且未标记 degraded",
          cause: "_split_diff 直接返回 chunks[:8]，被截断的文件没有任何提示，报告看起来仍是一次「完整评审」。",
          fix: "截断时向 notes 追加说明并把 degraded 置为 true，页面顶部会展示「存在降级」。",
          replaced: null,
          alternatives: [
            {
              name: "分批评审后合并", advantage: "不丢文件，超长 diff 也能完整覆盖",
              fit_reason: "现有报告模型已支持 findings 合并，按批调用可复用 review 流程，无需改前端契约",
            },
          ],
          evidence: [
            {
              file: "app/evaluators/l3_real.py", line: 69, tool: "ai-review",
              message: "return chunks[:_MAX_CHUNKS_PER_REVIEW] 没有任何截断提示",
              code_context: "  67 |     if current:\n  68 |         chunks.append(\"\".join(current))\n  69 |     return chunks[:_MAX_CHUNKS_PER_REVIEW]   ← ← ← 案发现场",
            },
          ],
          severity: "minor",
          verification: "构造 10 个文件的 diff，断言报告 degraded=true 且 notes 含截断说明",
          blast_radius: "只影响报告可信度标识，无运行时行为变化",
        },
      ],
    },
    {
      commit_hash: "48d9a1343719b30e6f049126a0c34aebb57668b6",
      author_name: "luck-hope",
      author_email: "ph272323@163.com",
      subject: "docs: CHANGELOG 补充遗留与后续清单",
      classified: "human",
      branch: "master",
      repo_path: "D:\\NewWork\\uniapp-旅游",
      standard_source: "probe",
      degraded: false,
      notes: ["探测信号：package.json → 使用内置预设模板"],
      checks: [
        {
          name: "lint", cmd: "npm run lint --if-present", layer: "l1", status: "pass",
          exit_code: 0, duration_ms: 4896,
          semantic: "退出码 0 表示 lint 脚本执行且未报错；若脚本不存在，--if-present 会跳过并返回 0。",
          evidence: [], raw_tail: "",
        },
        {
          name: "test", cmd: "npm test --if-present", layer: "l1", status: "pass",
          exit_code: 0, duration_ms: 1649,
          semantic: "退出码 0 表示测试脚本通过；--if-present 保证没有测试脚本时不误报失败。",
          evidence: [], raw_tail: "",
        },
      ],
      findings: [
        {
          title: "静态检查全通过",
          cause: "所有 L1/L2 检查退出码为 0",
          fix: "无需修复",
          replaced: null,
          alternatives: [
            {
              name: "接入更多确定性工具", advantage: "证据密度决定评审上限",
              fit_reason: "L3 意见质量完全依赖 L1 证据的丰富度，补充类型检查可提高结论可信度",
            },
          ],
          evidence: [
            { file: "(repo)", line: null, tool: "ai-commit-review", message: "check aggregate", code_context: null },
          ],
          severity: "nit",
          verification: "评审报告的 checks 段落全部 pass",
          blast_radius: "无",
        },
      ],
    },
  ];

  const json = (data, status = 200) =>
    new Response(JSON.stringify(data), {
      status, headers: { "Content-Type": "application/json" },
    });

  window.fetch = async (input, init) => {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    const path = new URL(url, location.href).pathname;
    const method = (init && init.method) || "GET";

    if (path === "/api/reports" && method === "GET") {
      return json(reports.map(r => ({
        commit_hash: r.commit_hash,
        subject: r.subject,
        classified: r.classified,
        repo_path: r.repo_path,
        findings: r.findings,
      })));
    }
    if (path.startsWith("/api/reports/") && method === "GET") {
      const prefix = path.split("/").pop();
      const hit = reports.find(r => r.commit_hash.startsWith(prefix));
      return hit ? json(hit) : json({ detail: "报告不存在" }, 404);
    }
    if (path === "/api/check" && method === "POST") {
      return json({
        detail: "演示模式：GitHub Pages 是静态站点，无法访问本地仓库。请在本地启动服务后使用真实检查。",
      }, 400);
    }
    if (path === "/api/standard/finalize" && method === "POST") {
      return json({ message: "演示模式：静态站点无法探测本地项目标准" });
    }
    return json({ detail: "静态演示站未提供该接口" }, 404);
  };

  document.addEventListener("DOMContentLoaded", () => {
    const bar = document.createElement("div");
    bar.textContent = "GitHub Pages 静态演示 · 当前使用内置样例数据；本地启动服务后即为真实评审结果";
    bar.style.cssText =
      "position:sticky;top:0;z-index:99;background:#ad6800;color:#fff;" +
      "font-size:12.5px;text-align:center;padding:6px 12px;";
    document.body.prepend(bar);
  });
})();
