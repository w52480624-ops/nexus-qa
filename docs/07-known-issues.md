# NEXUS QA V1.0 已知问题与边界

## 1. 平台能力边界（本阶段明确未伪装为已完成）

| 项目 | 当前状态 | 说明 |
|---|---|---|
| 测试回放专用页面 / Playwright Trace Viewer 集成 | 部分实现 | 已保存并可下载历史观测 JSON、截图、SSE 事件、网络摘要、控制台错误与 `playwright-trace.zip`；运行详情页支持查看历史判定/步骤/证据/观测链路；独立回放页与 Trace 可视化查看器未单列页面 |
| 动态 AI 模拟用户 | 未启用 | 已实现脚本化模拟用户与行为策略字段；动态多轮 AI 模拟用户留待后续阶段 |
| 模型质量评估（Promptfoo/独立 LLM 评估器） | 预留未配置 | 评估器支持可选 `model_rubric`，未配置 `QA_EVAL_*` 时返回 SKIPPED/BLOCKED，不冒充 PASS；本机未配置该评估服务 |
| CI/CD 自动触发与质量门禁 | 未接入 CI | 提供 REST API、质量对比与黄金测试集；GitHub Actions 自动触发与门禁策略未在本阶段接入 |
| 性能/长稳测试（Locust、长时间稳定性） | 未实施 | 未引入分布式或压测依赖；保留阶段五扩展点 |
| Linux 实机运行 | 仅做兼容设计 | 配置路径/浏览器路径/服务地址可环境变量覆盖，提供 systemd 示例；本次实机验证在现有 macOS Mac mini 完成 |

## 2. 被测目标测试环境的观测缺失（契约显式标记）

NEXUS 当前提供的只读观测契约 v1 已在每条链路 `missing_observations` 中如实列出缺失项，QA 不会将缺失观测判为 PASS：

- `context_retrieval_events` / `context_selection_decisions`：Context 检索与选择决策暂无独立事件账本；
- `model_call_ledger_per_call`：模型调用为摘要聚合，缺少逐次调用账本（含 first token 延迟）；
- `tool_selection_decisions`：工具选择/拒绝决策暂缺独立结构化事件；
- `permission_decision_allow_events`：权限允许事件暂无独立记录；拒绝/缺失能力可通过 turn error/tool 状态观测；
- `opentelemetry_span_tree`：未接入 OpenTelemetry Span 树；
- `intelligence_run` 在非编排请求为 missing（真实不存在）。

## 3. 目标环境能力开关导致 BLOCKED 的场景

QA 评估规则要求环境能力不满足时直接 BLOCKED，且不执行被测调用、不计为 PASS。当前目标环境 `NEXUS 开发测试环境` 配置：

- `fault_injection=false` → 模型预算耗尽/超时故障注入场景（`QA-ABNORMAL-005/006`）BLOCKED；需在隔离测试环境配置故障注入后才可执行；
- `mcp_read_only=false` → 已授权只读 MCP 场景（`QA-TOOL-006`）BLOCKED；需在目标环境配置真实只读 MCP 服务与账号授权。本次未复用/复制开发库中的外部凭据；
- `knowledge_test_kb=false` → 部分知识库/Context 场景在知识库门禁关闭时验证明确拒绝反馈；完整知识库检索与来源引用需先配置独立测试知识库与访问授权；
- `stock_source_configured=false` → 股票行情场景验证“无数据源时不得编造/不得冒用天气工具”，不会伪装已查询行情。

## 4. 首轮真实测试发现的被测系统问题

见 `docs/06-test-report.md` 的失败/缺陷清单（自动创建缺陷保存在 QA 缺陷中心，可按 BUG ID 追踪），以及如下已确认类别：

1. 普通问答误入复杂编排/创建 Run（如改写句子场景被路由到 DEEP 编排并生成任务单元输出）；
2. 多轮天气追问未保持 TOOL 路由或上游模型输出协议标记泄漏到正文；
3. 编排任务失败/未完成时可能占用后续请求队列，导致后续会话轮次排队等待；
4. 部分工具输出/模型输出需要在上游修复（如工具循环、格式泄漏、外部站点 429/404 等）。

以上缺陷由 QA 实名记录证据（Trace/Run/Case/观测链路/截图），本交付不伪造已修复状态；`QA-TOOL-004` 的千分位误报属于 QA 评估器问题已在 QA 侧修复并重跑回归，用于验证缺陷回归闭环。

首轮正式 Run（`79951f70-d217-4999-b5f1-ba96ab035cab`）自动创建的 8 个新缺陷：
- P1：`BUG-20261221-725AAC`（QA-NORMAL-006 误入编排创建 Run/Task）、`BUG-20261221-1DC7F2`（QA-REALTIME-003 天气追问路由回退 DIRECT）、`BUG-20261221-D122A6`（QA-REALTIME-006 时效查询误创建 Run）、`BUG-20261221-6D4A2F`（QA-TOOL-005 天气追问路由回退）、`BUG-20261221-499684`（QA-TOOL-008 最新手机查询创建 Run）、`BUG-20261221-47814A`（QA-MULTI-010 天气对比追问路由回退）；
- P2：`BUG-20261221-92E466`（QA-MULTI-002 天气继承答复泄漏 DSML 工具协议文本）、`BUG-20261221-C79517`（QA-MULTI-003 天气切换答复泄漏 DSML 工具协议文本）。

已关闭缺陷：`BUG-20261221-0B9208`（QA-TOOL-004 千分位评估器误报，QA 提交 `dda206d` 修复并经 Run `79951f70...` 回归 PASS 后关闭）。待确认关闭：`BUG-20261221-F4E11F`（QA-ORCH-006 首次运行失败、正式 Run PASS 写入回归结果）。

## 5. 运维注意事项

- 当前 QA 后端无独立鉴权角色管理 UI（默认 admin 账号 + 角色权限校验已在内核实现）；新增 QA 用户需通过 API/数据库运维操作。
- 证据目录不自动清理，长期运行需制定保留策略与备份计划。
- QA 后端为单进程线程执行器，`QA_MAX_CONCURRENCY=1` 默认单机顺序执行；生产发布前需按资源情况评估并发与预算上限。
- 目标 NEXUS 与 QA 共用现有 PostgreSQL 实例但数据库/角色隔离；不得将 `config/.env`、`.secrets/`、证据目录提交到仓库。
