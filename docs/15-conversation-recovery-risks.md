# NEXUS Conversation 专项 · 全量 100 项后风险与未覆盖清单（V1.2）

- 更新时间：2026-12-24
- 覆盖：100/100 场景已有真实浏览器执行记录（试点 10 项 + 本轮新增 90 项）
- 最新逐项结果（2026-12-24 缺陷集中修复后）：PASS 100 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0；18 个缺陷已关闭，2 个原 BLOCKED 已解除（详见 `docs/16-conversation-defect-fix-report.md`）
- 恢复成功率（重点）：浏览器刷新恢复 2/2（100%）；SSE 断线游标续接 1/1（100%）；统一恢复 3/3（100%）

## 1. 环境阻塞与测试条件

1. **CONV-ABNORMAL-005（模型预算耗尽）已解除（原 BLOCKED）**：QA 仓库提供默认关闭的 `scripts/fault_injection_target.sh`（需 `QA_ALLOW_FAULT_TARGET=1`，拒绝正式端口），18087 目标以真实 NEXUS 低 token 预算由真实浏览器触发 `budget_exhausted`，场景升 v4，Run `48f2ad90` PASS；原始 BLOCKED Run 保留。
2. **CONV-ABNORMAL-010（浏览器同键幂等重试）已解除（原 BLOCKED）**：QA 浏览器适配器提供真实浏览器同键重试钩子，场景升 v5，Run `7affee40` PASS；未以 API/Mock 替代。
3. **目标进程预算残留已修复并记录**：Batch 01 期间发现 18085 进程残留上轮故障注入 `INTELLIGENCE_MAX_TOKENS=1`，导致 DEEP 场景预算立即耗尽；已暂停执行、保持同提交 `d95afcc`/同构建 `aa732c95f3ff` 重启恢复默认预算，并移除 QA 环境元数据 `intelligence_max_tokens_override`。`CONV-ABNORMAL-007` 在恢复后按版本化预期重试 PASS；`CONV-ABNORMAL-008` 仍为真实失败。
4. **目标环境为隔离集成提交**：`d95afcc` = PR19 `2f30333` + QA 观测 `3083b77`，未向正式 8000 生产环境写入测试数据，未合入 QA 观测分支到 NEXUS 主线。

## 2. SSE 断线游标续接能力与稳定性

1. **已实现 QA 侧受控 SSE 断线注入**：在真实浏览器 fetch `/api/v1/chat/stream` 流中，首个 `message.text.delta` 后主动断开连接，不修改 NEXUS 业务代码；浏览器真实发起 `/api/v1/conversations/{id}/turns/{turn_id}/events?since=...` 游标续接，并保存 `reconnect-metrics.json`、`sse-metrics.json`、Playwright trace、network summary、截图与刷新后历史证据。
2. **验收核验项**：断线注入、断点前正文增量、消费游标、续接起点/游标推进、事件有序、与 NEXUS `turn_events` 完整事件序列一致、重复事件去重、最终正文完整、服务端内容一致、会话消息唯一、刷新后历史恢复、服务端终态 completed。
3. **样本量与波动风险**：最终 `CONV-ABNORMAL-009` v4 通过全部核验（Run `958ec047-df87-4920-95c9-3a66604092a0`），但此前的诊断执行（`f08e8fa2-c6a4-462e-a530-f5736fef56f7`）出现前端渲染正文被截断、未完整消费尾部事件的情况；说明 SSE 游标续接与前端 1 秒重连/终态轮询存在时序敏感性。当前 SSE 指标分母仅 1 个场景，需后续重复运行评估稳定性，不能以单次通过推断长期稳定。
4. **前端设计边界**：前端重连循环按 1 秒超时重连并按消费游标推进；若服务端 turn 已通过状态轮询结算，前端可能以 turn 详情完成收尾。需持续核对“SSE 事件完整性”与“最终 UI/服务端一致性”，避免只验证最终页面而不核对游标事件。

## 3. 本轮发现并已修复关闭的 NEXUS 行为缺陷（18 项）

按现象归类（详见全量报告缺陷表与 QA 缺陷中心）：

1. **简单写作/改写/推理/摘要误进入 DEEP 编排**：`CONV-SIMPLE-005`（文字改写）、`CONV-SIMPLE-012`（三段论）、`CONV-MULTI-003`（改写后压缩）、`CONV-MULTI-012`（项目进展摘要/正式口吻）、`CONV-MULTI-014`（比较优势/绝对优势）、`CONV-MULTI-017`（根据历史写开场白）、`CONV-LONG-004`（产品发布通知改写）；部分案例最终答复泄漏“全部成功条件均通过 / task-summary”等过程元数据而非用户答案。
2. **天气城市参数抽取错误或上下文误判**：`CONV-MULTI-016`（“那北京明天天气呢？”被解析为城市“那北京”）、`CONV-MULTI-020`（“我要查北京天气”被解析为城市“我要查北京”，第二轮切上海误入 DEEP）、`CONV-MULTI-007`（“北京和上海今天天气”被当作单一城市“北京和上海”查询失败）。
3. **上下文能力污染/跨轮状态泄漏**：`CONV-MULTI-019` 股票缺源失败后，下一轮“股票市盈率”概念问答继承了 `stock` 数据能力并返回 `capability_missing`，未正常以概念问答回答。
4. **实时信息/工具路由错误**：`CONV-INTENT-002`（问候被路由到 live_info 缺来源）、`CONV-INTENT-004` / `CONV-TOOL-006`（当前北京时间未走 `system_now`，直接回答无法提供时间）、`CONV-INTENT-012`（翻译“今天天气很好”被天气关键词劫持到 `weather_location_missing`）。
5. **复杂请求预算/工具循环与初始化失败**：`CONV-INTENT-009`（“逐条核查服务器清单”实际调用工具 68 次后工具预算耗尽失败）、`CONV-INTENT-007/008` 在信息不足时进入 DEEP 澄清（已按澄清路径评估通过，属合理路径）、`CONV-ABNORMAL-008`（“帮我处理一下这个”进入 DEEP 后在 understanding 阶段出现 `Skill data-summary v1 输入不符合 Schema` 初始化失败）。
6. **全部 18 项缺陷已关闭**（P1 12 项 / P2 6 项）：根因、修复提交、场景版本、最终新 Run 与关闭记录见 `docs/16-conversation-defect-fix-report.md`；中间重复缺陷 `BUG-20261224-27C7BB` 已合并关闭，QA defect API 当前 open=0。

## 4. 观测与评估局限

1. NEXUS 观测契约 `missing_observations` 仍缺 `first_token_ms`（内部真实首 Token）、`model_call_ledger_per_call`、`context_retrieval_events`、`context_selection_decisions`、`permission_decision_allow_events`、`tool_selection_decisions`；浏览器侧已补 SSE 首块/首个正文增量计时，但内部决策链仍依赖确定性断言与终态证据。
2. 未配置模型质量评估器，语义正确性/完整性未做模型评分；`final_contains`/关键词断言存在措辞敏感性，本轮个别失败案例的错误文本也包含城市名导致部分子断言误导性通过（总体仍因终态/路由失败判 FAIL）。
3. 恢复类指标：刷新恢复当前仅 2 个已判定案例（ABNORMAL-001/002），SSE 断线续接仅 1 个已判定案例（ABNORMAL-009），样本覆盖有限；统一恢复口径仅覆盖恢复类场景，不等同于全部 100 项场景的失败率。
4. 未覆盖 Linux 实机验证（macOS 实机 Chrome headless 已验证；Linux 暂缓/未验证）；未覆盖跨浏览器、移动端、网络丢包/延迟与并发压力。

## 5. 响应效率指标（补充任务书）与局限

1. 已从现有 Playwright Trace、浏览器 SSE 指标与 NEXUS 观测链路离线计算效率指标（不重跑已通过场景）：首正文增量延迟、模型调用次数、不必要模型调用、总回答时长；按 DIRECT/TOOL/LIGHT/ORCHESTRATE（及多步混合 MIXED）分组。
2. **首个正文增量延迟**：16 个 PASS 场景没有 `message.text.delta` 增量事件（11 TOOL、3 LIGHT、2 ORCHESTRATE，多为缺来源/澄清/快速直答），按 missing 单列，未以 0 替代；已观测样本 DIRECT 34、TOOL 24、LIGHT 5、ORCHESTRATE 1。点击时间来自 Trace click 单调时间对齐，本指标依赖 Trace 与浏览器时钟对齐，跨机器时钟不可直接比较。
3. **模型调用次数**：来源为 QA 只读观测 `model_calls.summary.diagnostics.model_calls`（非 NEXUS 服务端独立 ledger）；2 个 ORCHESTRATE 澄清路径缺少模型调用观测，按 missing 单列。
4. **不必要模型调用**：2/96（`CONV-LONG-004`、`CONV-MULTI-012` 超步骤上限），另有 2 个 BLOCKED/缺失观测案例未视为符合；规则只对定义并观测到调用上限的案例判定。
5. **总回答时长**：以浏览器收到最终 SSE/turn 终态 endedAt 为准（缺失时服务端 terminal 兜底），本批 80 个 PASS 场景均有值；作为辅助指标，不替代首个正文增量延迟。供应商/模型（观测到 deepseek-flash、intelligence:system、intelligence:deep）与本机负载会影响结果，不能外推为生产容量承诺。

## 6. 后续建议

1. 18 项缺陷已修复并在隔离候选（`203c4d2` / integration `7a3d9c3`）复验通过；后续发布前需按任务授权合并、部署并在真实 App 与正式网页 8000 完成双入口验收（当前候选待部署批准）。
2. 正式 8000 旧构建 build `af61433deb86` 的 DEEP 编排仍失败/部分完成，需在候选部署后复验；真实 App 与网页双入口基线证据见 `docs/evidence/conversation-fix/dual-entry/`。
3. 对 `CONV-ABNORMAL-009` SSE 断线游标续接继续做多次重复运行，建立稳定性基线，重点观察前端重连 1 秒超时与轮询结算竞态。
4. 保持原始失败 Run、历史 ScenarioVersion 与证据不变；后续如继续扩展场景需另行任务授权。
