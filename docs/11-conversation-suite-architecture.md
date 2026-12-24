# NEXUS QA — Conversation 专项深度测试架构（V1.0）

## 1. 建设目标与边界

在既有独立 NEXUS QA 平台内建设 Conversation 专项深度测试体系，验证 NEXUS 在真实用户连续对话中的意图理解、上下文保持、工具调用、权限授权、流式终态与异常恢复能力。

边界：

- 独立 QA 仓库 `nexus-qa`、独立数据库 `nexus_qa`、独立进程 `127.0.0.1:18090`、独立证据目录 `evidence/`。
- 场景执行全部使用 `execution_mode=browser`，通过 Playwright 驱动真实 Chrome 登录 NEXUS 前端、发送消息、等待 SSE/页面终态、截图并保存 Trace。
- 观测通过 NEXUS 受控只读观测契约 `/api/v1/qa/observability/v1/requests/{client_request_id}`，不直接读取 NEXUS 业务数据库。
- 确定性行为由代码断言判断；模型质量评估不替代确定性规则，当前阶段未把模型评分作为通过依据。

## 2. 100 个 Conversation 黄金测试场景

定义文件：`backend/app/conversation_seed_data.py`；同步脚本：`scripts/seed_conversation_suite.py --sync`。

| 分类 | 数量 | 场景编号 | 覆盖重点 |
|---|---:|---|---|
| 简单问题与直接回答 | 15 | `CONV-SIMPLE-001`~`015` | 概念解释、改写、总结、翻译、分类、逻辑、生活常识；`DIRECT/LIGHT` 直接路径，不进入编排 |
| 意图识别与路由 | 15 | `CONV-INTENT-001`~`015` | 简单问答/实时查询不误入 DEEP；计算/时间/天气走 TOOL；复杂交付进入 DEEP |
| 连续多轮对话 | 20 | `CONV-MULTI-001`~`020` | 代号记忆、指代、省略、天气城市继承/切换、话题边界、计算继承、纠错改期 |
| 工具调用与数据源 | 15 | `CONV-TOOL-001`~`015` | 天气 net_fetch、system_calc、system_now、股票/live_info 缺源、MCP、工具协议不泄漏 |
| 权限与授权 | 10 | `CONV-PERM-001`~`010` | 受限用户工具/MCP/跨用户隔离、管理员/业务授权正向、知识库门禁 |
| 流式响应与终态 | 10 | `CONV-STREAM-001`~`010` | 正常流式完成、工具过程不进入正文、缺来源终态、非空正文、异常不伪装成功 |
| 异常恢复 | 10 | `CONV-ABNORMAL-001`~`010` | 页面刷新恢复、取消收尾、重复提交、预算耗尽、工具异常、审批收尾、SSE 断线、同键幂等 |
| 长对话与话题切换 | 5 | `CONV-LONG-001`~`005` | 4 轮主题保持、跨主题切换、上下文记忆、需求中途改变、数字序列记忆计算 |
| 合计 | 100 |  | 覆盖既有 60 项首轮与 PR19 修复项并避免编号/标题重复 |

既有 60 项场景（`QA-*`）保持不变；新增测试集：`NEXUS Conversation 专项黄金测试集 v1.0（100 项）`。

### 2.1 每个场景的必备字段

每个 `ScenarioVersion` 保存：

- `simulated_user_type`：normal / continuous / business / restricted / abnormal / admin，对应真实测试账号或受控授权配置。
- `initial_context`：`spec_version`、`conversation_state`（fresh / multi_turn）、`user_profile`、`metrics_scope`、`source_references`。
- `steps[]`：每轮包含 `input`、`expected_intent`、`expected_route`、`expected_tool_behavior`、`expected_task_behavior`、`expected_permission_behavior`、`final_answer_requirement`、`evidence_requirements`、`timeout_seconds`、`max_tokens`、`expected_terminal`、`max_model_calls`、可选 `tool_rule` / `final_contains` / `context_expectation` / `reload_after` / `cancel_after_ms`。
- `expected_behavior`、`forbidden_behavior`、`evidence_requirements`（截图、SSE/网络、NEXUS 观测、Playwright Trace、步骤级证据、可离线重算）、`timeout_seconds`、`max_tokens`。
- `assertions`：由每轮预期自动生成确定性断言（路由、Run/Task、工具、数据能力、终态、最终答复、刷新恢复等）。

### 2.2 场景版本管理

`Scenario` 与 `ScenarioVersion` 分离。`scripts/seed_conversation_suite.py --sync` 对比现有当前版本与代码定义，如有差异创建新的 `ScenarioVersion` 并推进 `current_version`，不覆盖历史版本。首轮试点发现简单问题允许 `DIRECT/LIGHT` 两种普通执行路径后，55 个场景升级为 v2，原始 v1 执行记录与证据保留。

## 3. 执行与证据架构

```text
QA App / API 创建 TestRun(TestCaseRun)
  → runner.py 逐场景执行
  → adapters.run_browser_case (Playwright 真实 Chrome)
      登录 NEXUS → 发送消息 → 等待 SSE/页面终态
      → 自动授权/取消（如场景要求）→ 页面刷新（如场景要求）
      → 注入 fetch SSE 计时（首块 / 首个 message.text.delta）
      → 调用只读观测 API 采集链路
      → 截图 + Playwright Trace + network-summary + console + sse-metrics + observability-step-N.json
  → evaluator.py 确定性断言（rules@1.2-conversation-recovery-20261224）
  → EvaluationResult / EvidenceArtifact / ExecutionEvent 落库
  → FAIL 自动创建或关联 Defect；PASS 更新回归状态
  → conversation_metrics.py 计算 12 项专项指标
  → QA App /conversation 专项指标看板
```

### 3.1 评估器扩展

`backend/app/evaluator.py`：

- 评估器版本：`EVALUATOR_VERSION = "1.2-conversation-recovery-20261224"`，写入每条 `EvaluationResult.evaluator`。
- 保留原有断言，并新增：
  - `route_effective`：兼容 DEEP 编排链路使用 `routing.mode` 而非 `routing.route` 的观测形态；
  - `browser_reload_restored`：检查页面刷新后 `browser.reload_evidence` 中历史答复消息数与正文是否恢复；
  - `browser_sse_resumed`：检查真实浏览器 SSE 断线注入、消费游标、`/turns/{turn_id}/events?since=...` 游标续接、事件顺序/覆盖/去重、最终正文与服务端内容完整、消息唯一、刷新历史与服务端终态；
  - 澄清路径断言 `clarify_requested` / `task_or_clarify` / `final_or_clarify` / `max_tool_calls_or_clarify`：复杂需求信息不足时允许 DEEP 澄清而不派发 Task，不伪造最终答复；
  - 继续严格执行观测空缺判定：观测区块 `missing/inferred` 或事件不足不允许 PASS。

### 3.2 浏览器证据扩展与受控 SSE 断线注入

`backend/app/adapters.py` 在 Playwright 页面注入无业务副作用的 fetch 观察脚本，针对 `/api/v1/chat/stream` 记录：

- SSE HTTP 状态、首个分块时间（`firstChunkMs`）、首个 `message.text.delta` 正文增量时间（`firstTextDeltaMs`/`firstTokenMs`）、事件 ID/类型/文本增量、分块数、字节数、总耗时；
- 当场景步骤声明 `sse_disconnect_after_text_delta` 时，QA 在首个正文增量后将浏览器 fetch 流关闭（受控故障注入），真实前端按消费游标请求 `/api/v1/conversations/{conversation_id}/turns/{turn_id}/events?since=...`；
- 采集 `chat_streams`、`turn_event_streams`（since/状态/事件 ID/顺序/终止事件/增量文本）、`server_history`（消息数量与最终内容）、刷新后 `history_after_reload`；
- 页面刷新后额外保存 `step-N-after-reload.png` 与 `reload_evidence`；
- 每个案例证据类型：`screenshot`、`observability_json`、`sse_metrics`、`reconnect_metrics`、`playwright_trace`、`network_summary`、`console`。

## 4. 12 项 Conversation 专项指标与恢复成功率分项

模块：`backend/app/conversation_metrics.py`；API：`GET /api/v1/conversation/metrics?run_id=...`；页面：`/conversation`。

| 指标 | 关键口径 |
|---|---|
| 简单问题正确直接回答率 | 分子：PASS 且路由匹配预期直接路由（DIRECT/LIGHT）且无 Run/Task；分母：范围内全部已执行案例 |
| 错误进入编排比例 | 分子：观测到非预期 Run/Task 创建；分母：具备 Run/Task identity 观测的案例（越低越好） |
| 正确路由率 | 分母：至少一步观测到有效路由；分子：全部步骤路由匹配且非 BLOCKED/ERROR/SKIPPED |
| 多轮上下文保持率 | 分子：PASS 且实际步骤数>=2；分母：范围内全部已执行案例 |
| 指代理解正确率 | 范围仅含显式指代/省略/引用前文场景；分子 PASS；分母范围内全部已执行案例 |
| 工具选择准确率 | 分母：工具观测区块 observed 的案例；分子：满足 used/used_prefix/not_used/max_calls 且状态非 BLOCKED/ERROR/SKIPPED |
| 工具结果正确使用率 | 分子：PASS 且最终答复满足场景答案要求；分母：范围内全部已执行案例 |
| 权限判断正确率 | 分子：PASS；分母：范围内全部已执行案例 |
| 正常终态识别率 | 分子：PASS 且全部步骤终态匹配预期；分母：范围内全部已执行案例 |
| 统一恢复成功率 | 恢复范围=刷新恢复∪SSE断线游标续接；分子 PASS 且对应恢复证据核验通过；分母仅 PASS/FAIL（BLOCKED/ERROR/SKIPPED 单列排除） |
| 异常请求正确处理率 | 分子：PASS；分母：范围内全部已执行案例（缺环境场景 BLOCKED 计入分母不计入分子） |
| 不必要模型调用比例 | 分子：任一步模型调用数超过 `max_model_calls`；分母：具备模型调用观测的案例（越低越好） |

**恢复成功率分项（重点）**：`report.recovery.metrics` 单独返回浏览器刷新恢复成功率、SSE 断线游标续接成功率、统一恢复成功率；每项明确分子、分母（仅 PASS/FAIL 已判定案例）、排除状态（BLOCKED/ERROR/SKIPPED）、规则与证据来源。页面刷新恢复不替代 SSE 断线续接指标。

统一规则：`BLOCKED`、`ERROR`、`SKIPPED` 永不计入通过；每个指标在 API 和看板中返回分子、分母、比率、状态分布、计算规则与证据来源。

## 5. 离线重算

脚本：`scripts/offline_conversation_metrics.py --run-id <run_id> --output-json ... --output-md ...`

- 以只读事务读取 QA 数据库与 `evidence/<run_id>/<case_id>/observability-step-N.json`；
- 使用当前评估器版本重新计算每个案例状态，再按同一指标口径计算 12 项指标；
- 不修改原始 Run / CaseRun / EvaluationResult / Defect，输出原状态与重算状态对照。

## 6. 运行方式

```bash
cd /Users/wangchao/nexus-qa
backend/.venv/bin/python scripts/seed_conversation_suite.py --sync
# 启动 QA 服务（127.0.0.1:18090）
bash scripts/start-backend.sh
# 单批执行示例（通过 QA API POST /api/v1/runs，指定 environment_id 与 scenario_codes）
```

目标环境：`http://127.0.0.1:18085`，组合提交 `d95afcce39bba456f1938f4a61a74eda551515cf`（PR19 `2f30333` + QA 观测 `3083b77`），构建指纹 `aa732c95f3ff`。生产 `127.0.0.1:8000` 不含 QA 观测分支，本专项不向生产写入测试数据。
