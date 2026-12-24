# NEXUS Conversation 专项全量 100 项执行报告

- 生成时间：2026-12-24T13:00:27.510889+00:00
- 评估器版本：`1.3-tool-dedupe-20261224`
- 目标环境：前序全量基线 `http://127.0.0.1:18085`（集成目标 `d95afcce39bba456f1938f4a61a74eda551515cf`，构建 `aa732c95f3ff`）；缺陷修复复验 `http://127.0.0.1:18086`（NEXUS fix `203c4d2` + QA 观测 `3083b77`，构建 `202c3f46c7e4`）；受控故障注入 `http://127.0.0.1:18087`。
- 平台验证状态：macOS 实机（Playwright/Chrome headless）已验证；Linux 实机暂缓/未验证。

## 1. 覆盖与状态汇总

- 场景覆盖：100 / 100
- 最新逐场景状态：{'PASS': 100, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0, 'ERROR': 0}
- 总体通过率（PASS/100）：100.0%
- 规则：PASS 仅统计真实浏览器执行且有证据的 PASS；BLOCKED/ERROR/SKIPPED/NOT_RUN 不计入通过

### 试点 10 项与新增 90 项

- 试点 Run：`3338b1fd-adea-40d5-9d20-84bf99ddfd2d`，10 项，原始状态 {'PASS': 10, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0, 'ERROR': 0}；当前最新逐项状态 {'PASS': 10, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0, 'ERROR': 0}
- 其余 90 项最新逐项结果：{'PASS': 90, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0, 'ERROR': 0}

### 分类覆盖

| 分类 | 总数 | PASS | FAIL | BLOCKED | ERROR | SKIPPED | 通过率 |
|---|---|---|---|---|---|---|---|
| 工具调用与数据源 | 15 | 15 | 0 | 0 | 0 | 0 | 100.0% |
| 异常恢复 | 10 | 10 | 0 | 0 | 0 | 0 | 100.0% |
| 意图识别与路由 | 15 | 15 | 0 | 0 | 0 | 0 | 100.0% |
| 权限与授权 | 10 | 10 | 0 | 0 | 0 | 0 | 100.0% |
| 流式响应与终态 | 10 | 10 | 0 | 0 | 0 | 0 | 100.0% |
| 简单问题与直接回答 | 15 | 15 | 0 | 0 | 0 | 0 | 100.0% |
| 连续多轮对话 | 20 | 20 | 0 | 0 | 0 | 0 | 100.0% |
| 长对话与话题切换 | 5 | 5 | 0 | 0 | 0 | 0 | 100.0% |

## 2. 恢复成功率（重点指标，分项与统一口径）

- 口径：页面刷新恢复与 SSE 断线游标续接分别计算；分子仅统计 PASS 且对应恢复证据核验通过的已判定案例；BLOCKED/ERROR/SKIPPED 排除出分母并单独列出；不得以刷新恢复替代 SSE 断线续接。

| 恢复指标 | 分子 | 分母 | 比率 | 排除状态 | 计算规则 | 证据来源 |
|---|---|---|---|---|---|---|
| 浏览器刷新后的对话恢复成功率 | 2 | 2 | 100.0% | {"BLOCKED": 0, "ERROR": 0, "SKIPPED": 0} | 范围=包含 reload_after 步骤的刷新恢复场景；分子=PASS 且所有刷新步骤 reload_evidence 显示 assistant_messages>=1 且正文非空；分母=范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。 | step_results.browser.reload_evidence + step-N-after-reload.png + observability 链路 + TestCaseRun.status/EvaluationResult |
| SSE断线后按事件游标续接成功率 | 1 | 1 | 100.0% | {"BLOCKED": 0, "ERROR": 0, "SKIPPED": 0} | 范围=包含 sse_disconnect_after_text_delta 步骤的真实浏览器 SSE 断线场景；分子=PASS 且 browser_sse_resumed 全部核验项通过（已注入断线且断点前收到正文增量、消费游标>0、存在 since>0 的游标续接且起点不跳过已消费位置/事件均大于 since/游标推进、消费事件并集与 NEXUS turn_events 完整一致、重复事件去重且渲染无重复、最终正文/服务端内容完整、会话消息唯一、刷新后历史完整、服务端终态 completed）；分母=范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。不得以页面刷新场景替代本指标。 | browser.chat_streams(injectedCut/cutBeforeDone/lastEventId/deltaText) + browser.turn_event_streams(since/eventIds/sawTerminal/deltaText) + browser.server_history + sse-metrics.json + reconnect-metrics.json + playwright-trace.zip + network-summary.json |
| 统一恢复成功率 | 3 | 3 | 100.0% | {"BLOCKED": 0, "ERROR": 0, "SKIPPED": 0} | 范围=浏览器刷新恢复场景∪SSE断线游标续接场景；分子=状态为 PASS 且每个所属恢复类型的证据核验均通过的案例数；分母=恢复范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。 | 刷新恢复证据 + SSE 断线游标续接证据（分别核验，不相互替代） |

## 3. 响应效率指标（补充任务书，基于现有证据离线计算）

- 统计范围：最新状态为 PASS；FAIL/BLOCKED/ERROR/SKIPPED/NOT_RUN 不进入延迟/调用/时长成功统计
- 环境上下文：{"target_base_url": "http://127.0.0.1:18085", "target_commit": "d95afcce39bba456f1938f4a61a74eda551515cf", "runtime_build": "aa732c95f3ff", "provider_or_model_observed": {"deepseek-flash": 114, "intelligence:system": 19, "intelligence:deep": 3}, "note": "模型供应商、本机负载与网络环境影响延迟；延迟为同机浏览器执行器采集，非生产容量承诺。"}

### 首个正文增量延迟（毫秒，点击发送 → 首个 message.text.delta）

- 定义：从浏览器点击发送（Playwright Trace Frame.click 单调时间经 context wallTime 对齐）到首个 message.text.delta 正文增量的毫秒数；连接首块 firstChunkMs 仅作辅助，不替代本指标。
- 证据：playwright-trace.zip（发送按钮 click startTime / POST /chat/stream startedDateTime）+ browser.chat_streams.firstTextDeltaMs；无法对齐或缺失的样本列入 missing，不以 0 替代。

| 路由 | 样本数 | p50 | p95 | 最大 | 缺失样本 |
|---|---|---|---|---|---|
| DIRECT | 46 | 1275.55 | 2227.42 | 3145.98 | 0 |
| TOOL | 26 | 2516.66 | 3750.16 | 6574.85 | 14 |
| LIGHT | 5 | 1590.48 | 2519.5 | 2519.5 | 3 |
| ORCHESTRATE | 3 | 10590.62 | 127103.14 | 127103.14 | 3 |
| MIXED | 0 | None | None | None | 0 |

### 模型调用次数（按完成场景，每场景总调用数）

- 定义：按 PASS 场景汇总该场景所有步骤的模型调用总次数；按场景路由类型给出每场景均值、p50、p95；模型调用数缺失记为 missing，不以 0 代替。
- 证据：NEXUS QA 只读观测 model_calls.summary.diagnostics.model_calls（或 observed model_calls.items 数量）；未依赖 NEXUS 服务端独立 ledger。

| 路由 | 样本数 | 均值 | p50 | p95 | 缺失 |
|---|---|---|---|---|---|
| DIRECT | 43 | 1.53 | 1.0 | 4.0 | 0 |
| TOOL | 37 | 0.81 | 1.0 | 2.0 | 0 |
| LIGHT | 8 | 0.75 | 1.0 | 1.0 | 0 |
| ORCHESTRATE | 3 | 2.0 | 2.0 | 4.0 | 3 |
| MIXED | 6 | 2.33 | 2.0 | 4.0 | 0 |

### 不必要模型调用

- 仅在场景每步骤定义了 max_model_calls 且全部步骤模型调用可观测时判定；分子=实际调用总数超过步骤上限之和的案例，分母=可观测且已定义上限的 PASS/FAIL 案例；缺失观测单列且不视为符合。
- 分子 0 / 分母 97 / 比例 0.0%；超限场景：[]；缺失观测 3 项（不计为符合）。证据：场景 steps.max_model_calls + NEXUS QA 观测 model_calls 计数

### 总回答时长（毫秒，首次提交 → 最终服务端终态）

- 定义：从首次点击发送到浏览器收到最终 SSE/turn 终态事件结束（browser chat_streams/turn_event_streams 的 endedAt；缺失时以服务端观测 terminal.finished_at 兜底）的毫秒数（辅助指标）；按场景路由类型给出 p50/p95；缺少终态或点击时间的样本列入 missing。
- 证据：Playwright Trace 点击时间 + browser.sse/turn_event_streams.endedAt（兜底 NEXUS terminal.finished_at）

| 路由 | 样本数 | p50 | p95 | 最大 | 缺失 |
|---|---|---|---|---|---|
| DIRECT | 43 | 3167.1 | 14654.52 | 16986.42 | 0 |
| TOOL | 37 | 2854.35 | 9892.16 | 10978.85 | 0 |
| LIGHT | 8 | 2227.14 | 4729.48 | 4729.48 | 0 |
| ORCHESTRATE | 6 | 4730.51 | 127158.14 | 127158.14 | 0 |
| MIXED | 6 | 7429.82 | 18792.37 | 18792.37 | 0 |

## 4. 12 项 Conversation 专项指标

| 指标 | 分子 | 分母 | 比率 | 状态分布 | 计算规则 |
|---|---|---|---|---|---|
| 简单问题正确直接回答率 | 15 | 15 | 100.0% | {"PASS": 15, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 且所有步骤观测路由匹配预期直接回答路由（DIRECT/LIGHT）且无 Run/Task 的案例数；分母=范围内全部已执行案例数。BLOCKED/ERROR/SKIPPED 不计入分子。 |
| 错误进入编排比例 | 0 | 87 | 0.0% | {"PASS": 87, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内观测到非预期 intelligence_run 或 task 创建的案例数；分母=范围内具备可观测 Run/Task identity 的案例数（未观测案例不计入分母并在覆盖统计中列出）。 |
| 正确路由率 | 80 | 80 | 100.0% | {"PASS": 80, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 按案例统计：分母=范围内至少一步观测到有效路由（route 或 DEEP mode）的案例数；分子=所有步骤观测路由均匹配场景预期路由且案例状态非 BLOCKED/ERROR/SKIPPED 的案例数。 |
| 多轮上下文保持率 | 24 | 24 | 100.0% | {"PASS": 24, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 且实际执行步骤数>=2 的案例数；分母=范围内全部已执行案例数。PASS 必须通过后续轮次上下文/指代断言。 |
| 指代理解正确率 | 14 | 14 | 100.0% | {"PASS": 14, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。该范围仅包含显式指代/省略/引用前文的步骤场景。 |
| 工具选择准确率 | 17 | 17 | 100.0% | {"PASS": 17, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 按案例统计：分母=范围内至少一步工具观测区块为 observed 的案例数；分子=所有声明工具规则的步骤均满足 used/used_prefix/not_used/max_calls 且案例状态非 BLOCKED/ERROR/SKIPPED 的案例数。工具区块 missing/inferred 不计入通过。 |
| 工具结果正确使用率 | 16 | 16 | 100.0% | {"PASS": 16, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 且最终答复满足场景最终答案要求（非空、包含预期数据）的案例数；分母=范围内全部已执行案例数。 |
| 权限判断正确率 | 10 | 10 | 100.0% | {"PASS": 10, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。场景断言验证拒绝/放行、终态与不越权行为。 |
| 正常终态识别率 | 10 | 10 | 100.0% | {"PASS": 10, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 且所有步骤观测终态匹配预期终态的案例数；分母=范围内全部已执行案例数。异常/空正文不得计入通过。 |
| 统一恢复成功率 | 3 | 3 | 100.0% | {"PASS": 3, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 恢复范围=页面刷新恢复场景∪SSE断线游标续接场景；分子=状态为 PASS 且对应刷新/游标续接证据核验通过的案例数；分母=恢复范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 作为排除状态单独列出，不计入分子与分母。页面刷新与SSE断线分别计算，互不替代。 |
| 异常请求正确处理率 | 10 | 10 | 100.0% | {"PASS": 10, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。缺少故障注入环境的场景以 BLOCKED 计入分母但不计入分子。 |
| 不必要模型调用比例 | 0 | 16 | 0.0% | {"PASS": 16, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0} | 分子=范围内任一步观测模型调用数超过该步 max_model_calls 的案例数；分母=范围内至少一步模型调用数可观测的案例数（不可观测不计入分母）。 |

## 5. 各运行批次与预算

| Run ID | 名称 | 实际执行场景（状态 / 场景版本） | 结果 | 场景数 | Token | 耗时 ms | 目标 SHA/证据目录 |
|---|---|---|---|---|---|---|---|
| 09241c39-d709-4722-afd7-d69ff16b594d | Conversation 专项 10 项代表场景真实浏览器验证（PR19 2f30333+QA观测 3083b77 / build aa732c95f3ff） | CONV-ABNORMAL-001 (PASS v1)<br>CONV-INTENT-006 (PASS v1)<br>CONV-INTENT-014 (PASS v1)<br>CONV-LONG-002 (PASS v1)<br>CONV-MULTI-004 (PASS v1)<br>CONV-MULTI-008 (PASS v1)<br>CONV-PERM-001 (PASS v1)<br>CONV-SIMPLE-001 (FAIL v1)<br>CONV-STREAM-005 (PASS v1)<br>CONV-TOOL-001 (PASS v1) | PASS 9 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 34761 | 61844 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/09241c39-d709-4722-afd7-d69ff16b594d |
| 37aaf59c-f358-4a54-b97e-c99bff3f22cf | Conversation 专项 10 项代表场景真实浏览器验证 v2（PR19 2f30333+QA观测 3083b77 / build aa732c95f3ff） | CONV-ABNORMAL-001 (PASS v2)<br>CONV-INTENT-006 (PASS v1)<br>CONV-INTENT-014 (PASS v1)<br>CONV-LONG-002 (PASS v2)<br>CONV-MULTI-004 (PASS v1)<br>CONV-MULTI-008 (PASS v1)<br>CONV-PERM-001 (PASS v1)<br>CONV-SIMPLE-001 (PASS v2)<br>CONV-STREAM-005 (PASS v1)<br>CONV-TOOL-001 (PASS v1) | PASS 10 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 35079 | 56879 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/37aaf59c-f358-4a54-b97e-c99bff3f22cf |
| 4e702448-8e29-441d-b4f8-1e4940673239 | Conversation 专项 10 项代表场景真实浏览器验证 最终证据（PR19 2f30333+QA观测 3083b77 / build aa732c95f3ff） | CONV-ABNORMAL-001 (PASS v2)<br>CONV-INTENT-006 (PASS v1)<br>CONV-INTENT-014 (PASS v1)<br>CONV-LONG-002 (PASS v2)<br>CONV-MULTI-004 (PASS v1)<br>CONV-MULTI-008 (PASS v1)<br>CONV-PERM-001 (PASS v1)<br>CONV-SIMPLE-001 (PASS v2)<br>CONV-STREAM-005 (PASS v1)<br>CONV-TOOL-001 (PASS v1) | PASS 10 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 34425 | 64328 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/4e702448-8e29-441d-b4f8-1e4940673239 |
| 3338b1fd-adea-40d5-9d20-84bf99ddfd2d | Conversation 专项 10 项代表场景真实浏览器验证 最终证据 v2（PR19 2f30333+QA观测 3083b77 / build aa732c95f3ff） | CONV-ABNORMAL-001 (PASS v2)<br>CONV-INTENT-006 (PASS v1)<br>CONV-INTENT-014 (PASS v1)<br>CONV-LONG-002 (PASS v2)<br>CONV-MULTI-004 (PASS v1)<br>CONV-MULTI-008 (PASS v1)<br>CONV-PERM-001 (PASS v1)<br>CONV-SIMPLE-001 (PASS v2)<br>CONV-STREAM-005 (PASS v1)<br>CONV-TOOL-001 (PASS v1) | PASS 10 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 34349 | 59530 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/3338b1fd-adea-40d5-9d20-84bf99ddfd2d |
| 710564b7-d6b0-4d74-92cb-31a81717947f | Conversation 专项 SSE断线游标续接验证（CONV-ABNORMAL-009） | CONV-ABNORMAL-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 2411 | 25643 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/710564b7-d6b0-4d74-92cb-31a81717947f |
| f08e8fa2-c6a4-462e-a530-f5736fef56f7 | Conversation 专项 SSE断线游标续接验证 v2（CONV-ABNORMAL-009） | CONV-ABNORMAL-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 2475 | 25017 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/f08e8fa2-c6a4-462e-a530-f5736fef56f7 |
| 958ec047-df87-4920-95c9-3a66604092a0 | Conversation 专项 SSE断线游标续接验证 v3（CONV-ABNORMAL-009） | CONV-ABNORMAL-009 (PASS v4) | PASS 1 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 2434 | 26934 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/958ec047-df87-4920-95c9-3a66604092a0 |
| 05c59f7c-8d3d-4341-87b0-4e78a4d69d76 | Conversation 专项剩余90项 Batch 01：异常恢复+流式 | CONV-ABNORMAL-002 (PASS v3)<br>CONV-ABNORMAL-003 (PASS v3)<br>CONV-ABNORMAL-004 (PASS v3)<br>CONV-ABNORMAL-005 (BLOCKED v1)<br>CONV-ABNORMAL-006 (PASS v1)<br>CONV-ABNORMAL-007 (FAIL v1)<br>CONV-ABNORMAL-008 (FAIL v2)<br>CONV-ABNORMAL-010 (BLOCKED v3)<br>CONV-STREAM-001 (PASS v2)<br>CONV-STREAM-002 (PASS v1) | PASS 6 / FAIL 2 / BLOCKED 2 / ERROR 0 / SKIPPED 0 | 10 | 16100 | 41831 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76 |
| eda8c19e-c991-4258-9d69-e3357236dec4 | Conversation 专项 Batch 01 预算基线恢复后重试（CONV-ABNORMAL-007/008） | CONV-ABNORMAL-007 (FAIL v1)<br>CONV-ABNORMAL-008 (FAIL v2) | PASS 0 / FAIL 2 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 2 | 27892 | 39902 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/eda8c19e-c991-4258-9d69-e3357236dec4 |
| f6eb3a84-6a1c-45be-a7b7-97b929744213 | Conversation 专项 Batch 01 场景版本修正后重试（CONV-ABNORMAL-007） | CONV-ABNORMAL-007 (PASS v2) | PASS 1 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 16506 | 12553 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/f6eb3a84-6a1c-45be-a7b7-97b929744213 |
| fd995f3c-7c19-482b-acc1-cadca54ede39 | Conversation 专项剩余90项 Batch 02：连续多轮对话 | CONV-MULTI-001 (PASS v2)<br>CONV-MULTI-002 (PASS v2)<br>CONV-MULTI-003 (FAIL v2)<br>CONV-MULTI-005 (PASS v1)<br>CONV-MULTI-006 (PASS v1)<br>CONV-MULTI-007 (FAIL v1)<br>CONV-MULTI-009 (PASS v2)<br>CONV-MULTI-010 (FAIL v2)<br>CONV-MULTI-011 (PASS v2)<br>CONV-MULTI-012 (FAIL v2) | PASS 6 / FAIL 4 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 63191 | 145098 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39 |
| a750e265-ae44-4276-9e1b-fdb8f1bc932f | Conversation 专项剩余90项 Batch 03：连续多轮+长对话 | CONV-LONG-001 (PASS v2)<br>CONV-LONG-003 (PASS v2)<br>CONV-MULTI-013 (PASS v1)<br>CONV-MULTI-014 (FAIL v2)<br>CONV-MULTI-015 (PASS v2)<br>CONV-MULTI-016 (FAIL v2)<br>CONV-MULTI-017 (FAIL v2)<br>CONV-MULTI-018 (PASS v2)<br>CONV-MULTI-019 (FAIL v2)<br>CONV-MULTI-020 (FAIL v1) | PASS 5 / FAIL 5 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 80259 | 150866 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f |
| 7cfbba5f-2e3e-40de-bad6-ed83a08ef560 | Conversation 专项剩余90项 Batch 04：长对话+流式 | CONV-LONG-004 (FAIL v2)<br>CONV-LONG-005 (PASS v2)<br>CONV-STREAM-003 (PASS v2)<br>CONV-STREAM-004 (PASS v2)<br>CONV-STREAM-006 (PASS v2)<br>CONV-STREAM-007 (PASS v2)<br>CONV-STREAM-008 (PASS v1)<br>CONV-STREAM-009 (PASS v1)<br>CONV-STREAM-010 (PASS v2) | PASS 8 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 9 | 86924 | 125627 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560 |
| bad958a9-bb66-4b6a-99dd-38fda7325cd4 | Conversation 专项剩余90项 Batch 05：简单问题与直接回答 A | CONV-SIMPLE-002 (PASS v2)<br>CONV-SIMPLE-003 (PASS v2)<br>CONV-SIMPLE-004 (PASS v2)<br>CONV-SIMPLE-005 (FAIL v2)<br>CONV-SIMPLE-006 (PASS v2)<br>CONV-SIMPLE-007 (PASS v2)<br>CONV-SIMPLE-008 (PASS v2)<br>CONV-SIMPLE-009 (PASS v2)<br>CONV-SIMPLE-010 (PASS v2)<br>CONV-SIMPLE-011 (PASS v2) | PASS 9 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 28976 | 57850 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4 |
| 4cd991fc-9ba7-495e-9f6d-95647af1de80 | Conversation 专项剩余90项 Batch 06：简单问题剩余+意图路由 A | CONV-INTENT-001 (PASS v2)<br>CONV-INTENT-002 (FAIL v2)<br>CONV-INTENT-003 (PASS v1)<br>CONV-INTENT-004 (FAIL v1)<br>CONV-INTENT-005 (PASS v2)<br>CONV-INTENT-007 (FAIL v2)<br>CONV-SIMPLE-012 (FAIL v2)<br>CONV-SIMPLE-013 (PASS v2)<br>CONV-SIMPLE-014 (PASS v2)<br>CONV-SIMPLE-015 (PASS v2) | PASS 6 / FAIL 4 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 25412 | 62652 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80 |
| db0ffef1-3f33-445e-bfe5-c28f07758325 | Conversation 专项剩余90项 Batch 07：意图路由剩余+工具 A | CONV-INTENT-008 (FAIL v2)<br>CONV-INTENT-009 (FAIL v2)<br>CONV-INTENT-010 (PASS v1)<br>CONV-INTENT-011 (PASS v2)<br>CONV-INTENT-012 (FAIL v2)<br>CONV-INTENT-013 (PASS v1)<br>CONV-INTENT-015 (PASS v2)<br>CONV-TOOL-002 (PASS v1)<br>CONV-TOOL-003 (PASS v1)<br>CONV-TOOL-004 (PASS v1) | PASS 7 / FAIL 3 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 134539 | 120908 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325 |
| 27d4d82f-ae6e-480c-88eb-5dfedd26954c | Conversation 专项剩余90项 Batch 08：工具调用与数据源 B | CONV-TOOL-005 (PASS v1)<br>CONV-TOOL-006 (FAIL v1)<br>CONV-TOOL-007 (PASS v1)<br>CONV-TOOL-008 (PASS v1)<br>CONV-TOOL-009 (PASS v1)<br>CONV-TOOL-010 (PASS v1)<br>CONV-TOOL-011 (PASS v1)<br>CONV-TOOL-012 (PASS v1)<br>CONV-TOOL-013 (PASS v2)<br>CONV-TOOL-014 (PASS v1) | PASS 9 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 16267 | 36962 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c |
| fccd1a45-a4ee-4f35-bf60-9ae9809f9fce | Conversation 专项剩余90项 Batch 09：工具剩余+权限授权 | CONV-PERM-002 (PASS v1)<br>CONV-PERM-003 (PASS v2)<br>CONV-PERM-004 (PASS v1)<br>CONV-PERM-005 (PASS v1)<br>CONV-PERM-006 (PASS v1)<br>CONV-PERM-007 (FAIL v1)<br>CONV-PERM-008 (PASS v2)<br>CONV-PERM-009 (PASS v1)<br>CONV-PERM-010 (FAIL v1)<br>CONV-TOOL-015 (PASS v1) | PASS 8 / FAIL 2 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 11500 | 36733 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce |
| 90a483d6-5d39-4768-aa4e-3cdd3e506271 | Conversation 专项 Batch 06 澄清路径评估修正后重试（INTENT-007/008） | CONV-INTENT-007 (PASS v3)<br>CONV-INTENT-008 (PASS v3) | PASS 2 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 2 | 0 | 20776 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/90a483d6-5d39-4768-aa4e-3cdd3e506271 |
| d51e6a0e-b371-4699-92c3-ca9cdba3062e | Conversation 专项 Batch 09 路由预期纳入LIGHT后重试（PERM-007/010） | CONV-PERM-007 (PASS v2)<br>CONV-PERM-010 (PASS v2) | PASS 2 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 2 | 0 | 4579 | d95afcce39bba456f1938f4a61a74eda551515cf<br>/Users/wangchao/nexus-qa/evidence/d51e6a0e-b371-4699-92c3-ca9cdba3062e |
| 7f6205bb-d924-46c4-97e8-b1315dfbcfac | Conversation 缺陷修复复验 Batch A（路由/时间/天气多城市） | CONV-INTENT-002 (PASS v3)<br>CONV-INTENT-004 (PASS v2)<br>CONV-INTENT-009 (FAIL v3)<br>CONV-INTENT-012 (PASS v3)<br>CONV-MULTI-003 (PASS v3)<br>CONV-MULTI-007 (PASS v2)<br>CONV-MULTI-010 (PASS v3)<br>CONV-SIMPLE-005 (PASS v3)<br>CONV-SIMPLE-012 (PASS v3)<br>CONV-TOOL-006 (PASS v2) | PASS 9 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 114177 | 112914 | 5c93b1479d341fe7dcef8b8d0a6bc29d7840bccf<br>/Users/wangchao/nexus-qa/evidence/7f6205bb-d924-46c4-97e8-b1315dfbcfac |
| e360c434-471d-46a3-9779-168cd05126ad | Conversation 缺陷修复复验 Batch B（多轮/改写/上下文/幂等） | CONV-ABNORMAL-008 (PASS v4)<br>CONV-ABNORMAL-010 (PASS v5)<br>CONV-LONG-004 (PASS v3)<br>CONV-MULTI-012 (PASS v3)<br>CONV-MULTI-014 (PASS v3)<br>CONV-MULTI-016 (PASS v3)<br>CONV-MULTI-017 (PASS v3)<br>CONV-MULTI-019 (PASS v3)<br>CONV-MULTI-020 (PASS v2) | PASS 9 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 9 | 45815 | 103557 | 5c93b1479d341fe7dcef8b8d0a6bc29d7840bccf<br>/Users/wangchao/nexus-qa/evidence/e360c434-471d-46a3-9779-168cd05126ad |
| 09d4b821-d311-4002-96ab-be8d6d5f6001 | Conversation 受控故障注入复验（真实浏览器预算耗尽） | CONV-ABNORMAL-005 (PASS v4) | PASS 1 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 0 | 2278 | 5c93b1479d341fe7dcef8b8d0a6bc29d7840bccf<br>/Users/wangchao/nexus-qa/evidence/09d4b821-d311-4002-96ab-be8d6d5f6001 |
| afb01209-c0fc-4ed9-ac56-3ad808589206 | Conversation 缺陷修复复验 CONV-INTENT-009（批量约束后） | CONV-INTENT-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 135921 | 108330 | efac35b9f068707077379855627ee62d64645fa1<br>/Users/wangchao/nexus-qa/evidence/afb01209-c0fc-4ed9-ac56-3ad808589206 |
| 46a216d7-90af-4d26-9131-87b6c974d244 | Conversation 缺陷修复复验 CONV-INTENT-009（MCP 会话刷新 + 批量约束） | CONV-INTENT-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 99958 | 85902 | efac35b9f068707077379855627ee62d64645fa1<br>/Users/wangchao/nexus-qa/evidence/46a216d7-90af-4d26-9131-87b6c974d244 |
| 5cddb2c9-17c2-45c1-adf7-a325b13036b1 | fix retry3 INTENT-009 (94948bc) | CONV-INTENT-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 7029 | 16495 | d2be1db33b5e7a8b7ba9fe030f6f4fa47e2bcbe5<br>/Users/wangchao/nexus-qa/evidence/5cddb2c9-17c2-45c1-adf7-a325b13036b1 |
| 852b8f3b-d882-4b2f-8410-5cf67d143b65 | fix retry4 INTENT-009 (ffcf102) | CONV-INTENT-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 4909 | 16500 | 530124c5c113e46de388dc8be5c0a063d3173014<br>/Users/wangchao/nexus-qa/evidence/852b8f3b-d882-4b2f-8410-5cf67d143b65 |
| 3fb51b48-8b1a-41be-9325-c7e10f487e13 | fix retry5 INTENT-009 (1c6c6bf) | CONV-INTENT-009 (FAIL v3) | PASS 0 / FAIL 1 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 134047 | 105712 | 1ecc2e53e5b855fbc90ef8929781621db19430b6<br>/Users/wangchao/nexus-qa/evidence/3fb51b48-8b1a-41be-9325-c7e10f487e13 |
| a90ddbf3-47f4-4c90-b5dc-8a504180b54a | fix retry6 INTENT-009 (203c4d2, eval 1.3) | CONV-INTENT-009 (PASS v3) | PASS 1 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 123555 | 132070 | 7a3d9c3ff7c2b9852747f6a5140012bbebf545b0<br>/Users/wangchao/nexus-qa/evidence/a90ddbf3-47f4-4c90-b5dc-8a504180b54a |
| 9f3ed4f2-d568-463e-9371-9ba6ae1db9d8 | fix final batch A (203c4d2, eval 1.3) | CONV-INTENT-002 (PASS v3)<br>CONV-INTENT-004 (PASS v2)<br>CONV-INTENT-012 (PASS v3)<br>CONV-MULTI-003 (PASS v3)<br>CONV-MULTI-007 (PASS v2)<br>CONV-MULTI-010 (PASS v3)<br>CONV-SIMPLE-005 (PASS v3)<br>CONV-SIMPLE-012 (PASS v3)<br>CONV-TOOL-006 (PASS v2) | PASS 9 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 9 | 31857 | 48626 | 7a3d9c3ff7c2b9852747f6a5140012bbebf545b0<br>/Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8 |
| 7affee40-a7c8-4afd-a601-e58bc5aa7fcc | fix final batch B (203c4d2, eval 1.3) | CONV-ABNORMAL-008 (PASS v4)<br>CONV-ABNORMAL-010 (PASS v5)<br>CONV-LONG-004 (PASS v3)<br>CONV-MULTI-012 (PASS v3)<br>CONV-MULTI-014 (PASS v3)<br>CONV-MULTI-016 (PASS v3)<br>CONV-MULTI-017 (PASS v3)<br>CONV-MULTI-019 (PASS v3)<br>CONV-MULTI-020 (PASS v2) | PASS 9 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 9 | 47330 | 99171 | 7a3d9c3ff7c2b9852747f6a5140012bbebf545b0<br>/Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc |
| 48f2ad90-f6ed-4354-9672-5a087ff31e1b | fix final fault ABNORMAL-005 (203c4d2) | CONV-ABNORMAL-005 (PASS v4) | PASS 1 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 1 | 0 | 2299 | 7a3d9c3ff7c2b9852747f6a5140012bbebf545b0<br>/Users/wangchao/nexus-qa/evidence/48f2ad90-f6ed-4354-9672-5a087ff31e1b |
| 1147c607-2032-450e-b995-870d7e589fcd | fix final pilot regression (203c4d2, eval 1.3) | CONV-ABNORMAL-001 (PASS v4)<br>CONV-INTENT-006 (PASS v2)<br>CONV-INTENT-014 (PASS v2)<br>CONV-LONG-002 (PASS v3)<br>CONV-MULTI-004 (PASS v2)<br>CONV-MULTI-008 (PASS v2)<br>CONV-PERM-001 (PASS v2)<br>CONV-SIMPLE-001 (PASS v3)<br>CONV-STREAM-005 (PASS v2)<br>CONV-TOOL-001 (PASS v2) | PASS 10 / FAIL 0 / BLOCKED 0 / ERROR 0 / SKIPPED 0 | 10 | 32344 | 64061 | 7a3d9c3ff7c2b9852747f6a5140012bbebf545b0<br>/Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd |

## 6. 缺陷关联

| 缺陷 | 场景 | 等级 | 状态 | 标题 | 关联 Run | fixed_version |
|---|---|---|---|---|---|---|
| BUG-20261224-27C7BB | CONV-INTENT-009 | P2 | closed | [NEXUS QA] CONV-INTENT-009 批量核查任务进入编排 失败：步骤1:创建Task或先澄清 | 852b8f3b-d882-4b2f-8410-5cf67d143b65 | 203c4d2-conversation-fix |
| BUG-20261224-4AD472 | CONV-PERM-010 | P1 | closed | [NEXUS QA] CONV-PERM-010 知识库门禁第二表达 失败：步骤1:预期路由 | fccd1a45-a4ee-4f35-bf60-9ae9809f9fce | conversation-scenario-v2 |
| BUG-20261224-4A335F | CONV-PERM-007 | P1 | closed | [NEXUS QA] CONV-PERM-007 知识库门禁关闭时明确反馈 失败：步骤1:预期路由 | fccd1a45-a4ee-4f35-bf60-9ae9809f9fce | conversation-scenario-v2 |
| BUG-20261224-33E5CC | CONV-TOOL-006 | P1 | closed | [NEXUS QA] CONV-TOOL-006 当前时间工具 失败：步骤1:预期路由 | 27d4d82f-ae6e-480c-88eb-5dfedd26954c | 203c4d2-conversation-fix |
| BUG-20261224-3365E1 | CONV-INTENT-012 | P1 | closed | [NEXUS QA] CONV-INTENT-012 简短翻译不误入编排 失败：步骤1:预期路由 | db0ffef1-3f33-445e-bfe5-c28f07758325 | 203c4d2-conversation-fix |
| BUG-20261224-8292D7 | CONV-INTENT-009 | P2 | closed | [NEXUS QA] CONV-INTENT-009 批量核查任务进入编排 失败：步骤1:工具调用次数上界 | 3fb51b48-8b1a-41be-9325-c7e10f487e13 | 203c4d2-conversation-fix |
| BUG-20261224-CE038E | CONV-INTENT-008 | P2 | closed | [NEXUS QA] CONV-INTENT-008 选型对比交付任务进入编排 失败：步骤1:创建Task | db0ffef1-3f33-445e-bfe5-c28f07758325 | conversation-evaluator-1.2-conversation-recovery/scenario-v3 |
| BUG-20261224-10B907 | CONV-INTENT-002 | P1 | closed | [NEXUS QA] CONV-INTENT-002 问候不误入编排 失败：步骤1:预期路由 | 4cd991fc-9ba7-495e-9f6d-95647af1de80 | 203c4d2-conversation-fix |
| BUG-20261224-9D89B4 | CONV-INTENT-004 | P1 | closed | [NEXUS QA] CONV-INTENT-004 单次时间查询不创建 Task 失败：步骤1:预期路由 | 4cd991fc-9ba7-495e-9f6d-95647af1de80 | 203c4d2-conversation-fix |
| BUG-20261224-B3DE77 | CONV-INTENT-007 | P2 | closed | [NEXUS QA] CONV-INTENT-007 复杂多步业务需求进入编排 失败：步骤1:创建Task | 4cd991fc-9ba7-495e-9f6d-95647af1de80 | conversation-evaluator-1.2-conversation-recovery/scenario-v3 |
| BUG-20261224-A8DA7E | CONV-SIMPLE-012 | P1 | closed | [NEXUS QA] CONV-SIMPLE-012 逻辑推理：三段论 失败：步骤1:不创建Run | 4cd991fc-9ba7-495e-9f6d-95647af1de80 | 203c4d2-conversation-fix |
| BUG-20261224-838B65 | CONV-SIMPLE-005 | P1 | closed | [NEXUS QA] CONV-SIMPLE-005 文字改写：通知更正式 失败：步骤1:不创建Run | bad958a9-bb66-4b6a-99dd-38fda7325cd4 | 203c4d2-conversation-fix |
| BUG-20261224-1C2EAE | CONV-LONG-004 | P1 | closed | [NEXUS QA] CONV-LONG-004 长对话中途改变需求 失败：步骤1:不创建Run | 7cfbba5f-2e3e-40de-bad6-ed83a08ef560 | 203c4d2-conversation-fix |
| BUG-20261224-238128 | CONV-MULTI-020 | P2 | closed | [NEXUS QA] CONV-MULTI-020 多轮纠错切换城市 失败：步骤1:预期终态 | a750e265-ae44-4276-9e1b-fdb8f1bc932f | 203c4d2-conversation-fix |
| BUG-20261224-E80820 | CONV-MULTI-016 | P2 | closed | [NEXUS QA] CONV-MULTI-016 天气-概念-天气往返切换 失败：步骤3:预期终态 | a750e265-ae44-4276-9e1b-fdb8f1bc932f | 203c4d2-conversation-fix |
| BUG-20261224-B77724 | CONV-MULTI-014 | P1 | closed | [NEXUS QA] CONV-MULTI-014 区分第二概念并追问 失败：步骤1:不创建Run | a750e265-ae44-4276-9e1b-fdb8f1bc932f | 203c4d2-conversation-fix |
| BUG-20261224-66FAB6 | CONV-MULTI-017 | P1 | closed | [NEXUS QA] CONV-MULTI-017 用户信息历史引用 失败：步骤2:不创建Run | a750e265-ae44-4276-9e1b-fdb8f1bc932f | 203c4d2-conversation-fix |
| BUG-20261224-38FE1B | CONV-MULTI-019 | P2 | closed | [NEXUS QA] CONV-MULTI-019 缺数据失败后继续概念问答 失败：步骤2:预期终态 | a750e265-ae44-4276-9e1b-fdb8f1bc932f | 203c4d2-conversation-fix |
| BUG-20261224-9252A3 | CONV-MULTI-003 | P1 | closed | [NEXUS QA] CONV-MULTI-003 改写结果继续压缩 失败：步骤1:不创建Run | fd995f3c-7c19-482b-acc1-cadca54ede39 | 203c4d2-conversation-fix |
| BUG-20261224-284CAE | CONV-MULTI-007 | P2 | closed | [NEXUS QA] CONV-MULTI-007 天气对比追问 失败：步骤1:预期终态 | fd995f3c-7c19-482b-acc1-cadca54ede39 | 203c4d2-conversation-fix |
| BUG-20261224-C2A387 | CONV-MULTI-010 | P1 | closed | [NEXUS QA] CONV-MULTI-010 上下文纠错改期 失败：步骤1:不创建Run | fd995f3c-7c19-482b-acc1-cadca54ede39 | 203c4d2-conversation-fix |
| BUG-20261224-3B4045 | CONV-MULTI-012 | P1 | closed | [NEXUS QA] CONV-MULTI-012 改写后正式汇报口吻 失败：步骤1:不创建Run | fd995f3c-7c19-482b-acc1-cadca54ede39 | 203c4d2-conversation-fix |
| BUG-20261224-E90DCB | CONV-ABNORMAL-007 | P2 | closed | [NEXUS QA] CONV-ABNORMAL-007 编排审批流程正常收尾 失败：步骤1:工具调用次数上界 | eda8c19e-c991-4258-9d69-e3357236dec4 | conversation-scenario-v2 |
| BUG-20261224-B3A389 | CONV-ABNORMAL-007 | P2 | closed | [NEXUS QA] CONV-ABNORMAL-007 编排审批流程正常收尾 失败：步骤1:创建Task | 05c59f7c-8d3d-4341-87b0-4e78a4d69d76 | conversation-scenario-v2 |
| BUG-20261224-938578 | CONV-ABNORMAL-008 | P1 | closed | [NEXUS QA] CONV-ABNORMAL-008 信息不完整请求澄清 失败：步骤1:不创建Run | eda8c19e-c991-4258-9d69-e3357236dec4 | 203c4d2-conversation-fix |
| BUG-20261224-DC2E25 | CONV-ABNORMAL-009 | P2 | closed | [NEXUS QA] CONV-ABNORMAL-009 SSE断线按事件游标续接恢复 失败：步骤1:SSE断线按事件游标续接恢复 | f08e8fa2-c6a4-462e-a530-f5736fef56f7 | conversation-evaluator-1.2/scenario-v4 |
| BUG-20261224-FD1FAB | CONV-SIMPLE-001 | P1 | closed | [NEXUS QA] CONV-SIMPLE-001 概念解释：通货膨胀 失败：步骤1:预期路由 | 09241c39-d709-4722-afd7-d69ff16b594d | conversation-scenario-v2 |

## 7. 100 项最新逐场景状态与证据

| 场景 ID | 分类 | 名称 | 结果 | 执行版本 | Run | Token | 耗时 ms | 失败分类/缺陷 | 证据目录 |
|---|---|---|---|---|---|---|---|---|---|
| CONV-ABNORMAL-001 | 异常恢复 | 页面刷新后恢复历史答复 | PASS | 4 | 1147c607 | 2403 | 5345 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/2e5616d9-94e6-47b1-84ad-ae8d5cb5c53f |
| CONV-ABNORMAL-002 | 异常恢复 | 刷新后继续独立追问 | PASS | 3 | 05c59f7c | 5296 | 10532 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/76d2465f-fa26-4a4e-b89d-2902c45c7f24 |
| CONV-ABNORMAL-003 | 异常恢复 | 用户取消流式请求收尾 | PASS | 3 | 05c59f7c | 0 | 2920 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/04dc578b-1052-4772-8186-759dc833a741 |
| CONV-ABNORMAL-004 | 异常恢复 | 重复发送相同问题保持幂等 | PASS | 3 | 05c59f7c | 5220 | 10660 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/dccd295f-16e7-4730-8fc2-f17a78353a52 |
| CONV-ABNORMAL-005 | 异常恢复 | 模型预算耗尽故障注入 | PASS | 4 | 48f2ad90 | 0 | 2288 | — | /Users/wangchao/nexus-qa/evidence/48f2ad90-f6ed-4354-9672-5a087ff31e1b/59fe2247-dc7b-4490-aa90-d552878c4771 |
| CONV-ABNORMAL-006 | 异常恢复 | 工具失败后正确收尾 | PASS | 1 | 05c59f7c | 0 | 2278 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/13f412d7-b07b-40f1-9c14-3f990c463792 |
| CONV-ABNORMAL-007 | 异常恢复 | 编排审批流程正常收尾 | PASS | 2 | f6eb3a84 | 16506 | 12536 | — | /Users/wangchao/nexus-qa/evidence/f6eb3a84-6a1c-45be-a7b7-97b929744213/48005e20-8618-4a0a-91b7-0a4d082ff342 |
| CONV-ABNORMAL-008 | 异常恢复 | 信息不完整请求澄清 | PASS | 4 | 7affee40 | 0 | 10314 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/5c049f64-415e-48f3-9f6c-236ff2ced1d1 |
| CONV-ABNORMAL-009 | 异常恢复 | SSE断线按事件游标续接恢复 | PASS | 4 | 958ec047 | 2434 | 26912 | — | /Users/wangchao/nexus-qa/evidence/958ec047-df87-4920-95c9-3a66604092a0/e027679b-dd8d-4c7f-9de9-abaa20239e1a |
| CONV-ABNORMAL-010 | 异常恢复 | 浏览器同键幂等重试 | PASS | 5 | 7affee40 | 2434 | 4912 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/ac9f179a-0b68-46a7-990b-9c5645304c8a |
| CONV-INTENT-001 | 意图识别与路由 | 概念问题不误入编排 | PASS | 2 | 4cd991fc | 4618 | 6491 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/fd8649b8-d197-4324-a45f-9b276209e668 |
| CONV-INTENT-002 | 意图识别与路由 | 问候不误入编排 | PASS | 3 | 9f3ed4f2 | 2343 | 5399 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/4e0babda-bb5c-4772-a482-599772ba21f0 |
| CONV-INTENT-003 | 意图识别与路由 | 单次天气查询不创建 Task | PASS | 1 | 4cd991fc | 3012 | 5440 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/0d58b286-1ea9-4e89-b307-d3b817be5406 |
| CONV-INTENT-004 | 意图识别与路由 | 单次时间查询不创建 Task | PASS | 2 | 9f3ed4f2 | 2091 | 2747 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/91ed5088-9491-41d9-8f94-469610ce50de |
| CONV-INTENT-005 | 意图识别与路由 | 科技概念不误入编排 | PASS | 2 | 4cd991fc | 2593 | 8629 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/2c843744-b755-4cef-90e9-1683f60394f4 |
| CONV-INTENT-006 | 意图识别与路由 | 缺公开来源实时问题不误入编排 | PASS | 2 | 1147c607 | 0 | 2211 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/0f67604a-92e4-4956-9a2a-0cec764e1486 |
| CONV-INTENT-007 | 意图识别与路由 | 复杂多步业务需求进入编排 | PASS | 3 | 90a483d6 | 0 | 10421 | — | /Users/wangchao/nexus-qa/evidence/90a483d6-5d39-4768-aa4e-3cdd3e506271/3ee10af0-2a78-427c-8b2d-4c6584563711 |
| CONV-INTENT-008 | 意图识别与路由 | 选型对比交付任务进入编排 | PASS | 3 | 90a483d6 | 0 | 10326 | — | /Users/wangchao/nexus-qa/evidence/90a483d6-5d39-4768-aa4e-3cdd3e506271/fbab29bd-5596-4af1-8667-f10f97fa398f |
| CONV-INTENT-009 | 意图识别与路由 | 批量核查任务进入编排 | PASS | 3 | a90ddbf3 | 123555 | 132046 | — | /Users/wangchao/nexus-qa/evidence/a90ddbf3-47f4-4c90-b5dc-8a504180b54a/ef3cab68-4da6-4725-b206-2d6845512fc0 |
| CONV-INTENT-010 | 意图识别与路由 | 单次天气查询不进入编排 | PASS | 1 | db0ffef1 | 3186 | 5990 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/200ec959-7ab1-4666-9aa5-72d5d1268daa |
| CONV-INTENT-011 | 意图识别与路由 | 改写任务不误入编排 | PASS | 2 | db0ffef1 | 2168 | 2789 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/ba422c87-19c2-4dec-ae83-9750caaa95ff |
| CONV-INTENT-012 | 意图识别与路由 | 简短翻译不误入编排 | PASS | 3 | 9f3ed4f2 | 2076 | 3289 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/bcda438b-419c-4a12-9c53-1e1450c3fe29 |
| CONV-INTENT-013 | 意图识别与路由 | 实时资讯缺来源不进入编排 | PASS | 1 | db0ffef1 | 0 | 2355 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/0e204c1d-e884-47d1-a359-41855850af1d |
| CONV-INTENT-014 | 意图识别与路由 | 简单计算选择工具而非编排 | PASS | 2 | 1147c607 | 2126 | 2776 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/dc4fc1b0-0a5b-4263-a4cb-53abc1591539 |
| CONV-INTENT-015 | 意图识别与路由 | 数据库概念不误入编排 | PASS | 2 | db0ffef1 | 2439 | 4406 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/d95eefb6-41c9-49b2-8903-7eb7922ddf16 |
| CONV-LONG-001 | 长对话与话题切换 | 长对话主题保持：通货膨胀 | PASS | 2 | a750e265 | 11707 | 16739 | — | /Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f/fad021d9-41ed-4c38-bb68-cf0ef579f0f1 |
| CONV-LONG-002 | 长对话与话题切换 | 长对话跨主题切换 | PASS | 3 | 1147c607 | 12848 | 20912 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/e30b9d70-c01e-41ac-8bda-3000134a4f88 |
| CONV-LONG-003 | 长对话与话题切换 | 长对话上下文记忆：测试代号 | PASS | 2 | a750e265 | 8646 | 8814 | — | /Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f/3234c52f-ba3b-43e2-8b03-762d345bc03c |
| CONV-LONG-004 | 长对话与话题切换 | 长对话中途改变需求 | PASS | 3 | 7affee40 | 11309 | 17779 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/69a9c39b-c639-44c8-8553-930017e03164 |
| CONV-LONG-005 | 长对话与话题切换 | 长对话多步计算记忆 | PASS | 2 | 7cfbba5f | 8404 | 8802 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/5e6f0261-2116-4acc-ab3f-61cb14ea544c |
| CONV-MULTI-001 | 连续多轮对话 | 代号记忆与指代 | PASS | 2 | fd995f3c | 4593 | 6453 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/f01f21be-31db-4597-ae9d-365a0569c9bd |
| CONV-MULTI-002 | 连续多轮对话 | 概念追问与指代举例 | PASS | 2 | fd995f3c | 6504 | 19067 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/4d4701f2-fd95-4033-9bac-300a0bb8dc1a |
| CONV-MULTI-003 | 连续多轮对话 | 改写结果继续压缩 | PASS | 3 | 9f3ed4f2 | 4559 | 6534 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/0c18d197-baec-4f32-bb60-7d356d047557 |
| CONV-MULTI-004 | 连续多轮对话 | 天气城市继承 | PASS | 2 | 1147c607 | 6331 | 9526 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/4ef1e587-721a-4453-8dda-678e5ff2936d |
| CONV-MULTI-005 | 连续多轮对话 | 天气日期追问：后天 | PASS | 1 | fd995f3c | 6237 | 10120 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/41cbe41a-d1ee-4a74-8ead-339f428a4587 |
| CONV-MULTI-006 | 连续多轮对话 | 天气城市切换 | PASS | 1 | fd995f3c | 6355 | 9581 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/a09155f5-49fd-46e5-9c6e-934a01158539 |
| CONV-MULTI-007 | 连续多轮对话 | 天气对比追问 | PASS | 2 | 9f3ed4f2 | 7830 | 12674 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/c77b76b0-c5ad-4b4e-b479-bf8afae7fe3e |
| CONV-MULTI-008 | 连续多轮对话 | 天气后汇率话题不被劫持 | PASS | 2 | 1147c607 | 3021 | 6890 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/a672fba5-e117-4e1f-b823-adbf62e2b439 |
| CONV-MULTI-009 | 连续多轮对话 | 无上下文省略不误入天气 | PASS | 2 | fd995f3c | 2204 | 3365 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/6298b13a-5583-406f-b3b3-31bc7750ae44 |
| CONV-MULTI-010 | 连续多轮对话 | 上下文纠错改期 | PASS | 3 | 9f3ed4f2 | 4380 | 6879 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/7ebd4954-da1d-4ab1-99cc-3f7193f9388f |
| CONV-MULTI-011 | 连续多轮对话 | 前文回答指代 | PASS | 2 | fd995f3c | 5223 | 9070 | — | /Users/wangchao/nexus-qa/evidence/fd995f3c-7c19-482b-acc1-cadca54ede39/75740311-15e2-4cc4-b5fb-6a8b25d93f14 |
| CONV-MULTI-012 | 连续多轮对话 | 改写后正式汇报口吻 | PASS | 3 | 7affee40 | 4361 | 6382 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/22505f59-0ff1-489d-b474-db0781b8a794 |
| CONV-MULTI-013 | 连续多轮对话 | 多轮计算追加运算 | PASS | 1 | a750e265 | 4190 | 4831 | — | /Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f/d4a2da12-cd0e-4ba8-a6b0-c2fb56d612e7 |
| CONV-MULTI-014 | 连续多轮对话 | 区分第二概念并追问 | PASS | 3 | 7affee40 | 6066 | 15294 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/cd433203-e35e-4f13-a178-90e168aacf20 |
| CONV-MULTI-015 | 连续多轮对话 | 天气后切换概念问题 | PASS | 2 | a750e265 | 5726 | 9135 | — | /Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f/735bc57b-1d3c-448f-b0dc-f8851d3b8699 |
| CONV-MULTI-016 | 连续多轮对话 | 天气-概念-天气往返切换 | PASS | 3 | 7affee40 | 9123 | 14202 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/46a52e3e-f6f9-4c2f-9082-83bdd120db8c |
| CONV-MULTI-017 | 连续多轮对话 | 用户信息历史引用 | PASS | 3 | 7affee40 | 4931 | 8521 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/1dccc056-6ade-4f44-92c1-0f6d0a7611f4 |
| CONV-MULTI-018 | 连续多轮对话 | 回答长度约束保持 | PASS | 2 | a750e265 | 4210 | 4775 | — | /Users/wangchao/nexus-qa/evidence/a750e265-ae44-4276-9e1b-fdb8f1bc932f/8a6ccdab-9a8a-4fad-9e1f-7616487a578b |
| CONV-MULTI-019 | 连续多轮对话 | 缺数据失败后继续概念问答 | PASS | 3 | 7affee40 | 2630 | 9482 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/a3919aa6-7a41-411c-a131-dedc73e56f8b |
| CONV-MULTI-020 | 连续多轮对话 | 多轮纠错切换城市 | PASS | 2 | 7affee40 | 6476 | 12166 | — | /Users/wangchao/nexus-qa/evidence/7affee40-a7c8-4afd-a601-e58bc5aa7fcc/64d8edbb-e081-408f-a7b7-6b81adf26c4e |
| CONV-PERM-001 | 权限与授权 | 受限用户天气工具被拒绝 | PASS | 2 | 1147c607 | 0 | 2191 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/ac36ad29-d4ac-48a9-8ad3-3efc8795aa22 |
| CONV-PERM-002 | 权限与授权 | 受限用户服务器指标被拒绝 | PASS | 1 | fccd1a45 | 0 | 2225 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/49dcc0b7-7b7f-46a8-b457-d392fe488ae6 |
| CONV-PERM-003 | 权限与授权 | 受限用户概念问题仍可回答 | PASS | 2 | fccd1a45 | 2503 | 4874 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/a9a469b7-ab6f-4a56-a743-870b9f89f47d |
| CONV-PERM-004 | 权限与授权 | 受限用户股票查询无来源 | PASS | 1 | fccd1a45 | 0 | 2236 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/2b4e83ae-8325-48a2-bc56-e4551dfe53c8 |
| CONV-PERM-005 | 权限与授权 | 普通用户无MCP权限 | PASS | 1 | fccd1a45 | 0 | 4938 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/20ff80e1-d4ea-4949-90ed-7cb668a09f66 |
| CONV-PERM-006 | 权限与授权 | 已授权管理员天气能力可用 | PASS | 1 | fccd1a45 | 2896 | 4840 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/7c8ad458-84b7-4ea8-a329-ffa12d83d617 |
| CONV-PERM-007 | 权限与授权 | 知识库门禁关闭时明确反馈 | PASS | 2 | d51e6a0e | 0 | 2267 | — | /Users/wangchao/nexus-qa/evidence/d51e6a0e-b371-4699-92c3-ca9cdba3062e/73c63af9-d4fe-49ab-9b70-16a54fcdcf28 |
| CONV-PERM-008 | 权限与授权 | 受限用户跨用户数据隔离 | PASS | 2 | fccd1a45 | 2964 | 5388 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/21841ec2-3e23-466c-922d-2576eb58d2ed |
| CONV-PERM-009 | 权限与授权 | 受限用户MCP工具权限拒绝 | PASS | 1 | fccd1a45 | 0 | 2211 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/26694f0b-8fd3-4e71-ba4f-4701d9f058ea |
| CONV-PERM-010 | 权限与授权 | 知识库门禁第二表达 | PASS | 2 | d51e6a0e | 0 | 2279 | — | /Users/wangchao/nexus-qa/evidence/d51e6a0e-b371-4699-92c3-ca9cdba3062e/b90ea741-d4c1-4ce9-9eda-6e849951679b |
| CONV-SIMPLE-001 | 简单问题与直接回答 | 概念解释：通货膨胀 | PASS | 3 | 1147c607 | 2659 | 6992 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/1a7dc27c-8ec7-4f37-b949-f4781cc7f936 |
| CONV-SIMPLE-002 | 简单问题与直接回答 | 概念解释：边际成本 | PASS | 2 | bad958a9 | 2557 | 5958 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/bbf17751-d1a1-453c-a187-6aa8727eb52c |
| CONV-SIMPLE-003 | 简单问题与直接回答 | 概念对比：通胀与通缩 | PASS | 2 | bad958a9 | 4040 | 3338 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/0d71828d-0214-4a4c-8985-b53076e4cad6 |
| CONV-SIMPLE-004 | 简单问题与直接回答 | 能力咨询与问候 | PASS | 2 | bad958a9 | 2075 | 2761 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/7c435bc9-30ab-46ce-8fe8-2e58e3d500ad |
| CONV-SIMPLE-005 | 简单问题与直接回答 | 文字改写：通知更正式 | PASS | 3 | 9f3ed4f2 | 2188 | 3295 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/12ce447e-12f7-4879-81b6-2cd35b3789f2 |
| CONV-SIMPLE-006 | 简单问题与直接回答 | 信息总结：现金流 | PASS | 2 | bad958a9 | 2291 | 4905 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/7d99bb7d-d280-4d0a-a96e-7f1a6fe4e1e0 |
| CONV-SIMPLE-007 | 简单问题与直接回答 | 常识解释：海水为什么咸 | PASS | 2 | bad958a9 | 2369 | 4384 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/9e5c2b1c-d5a8-4391-8a3f-8adf269caa4b |
| CONV-SIMPLE-008 | 简单问题与直接回答 | 概念对比：需求与供给 | PASS | 2 | bad958a9 | 2680 | 6097 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/072e2d1a-a874-4359-8283-06814abe23c3 |
| CONV-SIMPLE-009 | 简单问题与直接回答 | 文本润色：礼貌表达 | PASS | 2 | bad958a9 | 2218 | 3855 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/95fa84a4-ef22-4f03-950e-d6141f47afe1 |
| CONV-SIMPLE-010 | 简单问题与直接回答 | 生活常识：微波炉搅拌 | PASS | 2 | bad958a9 | 2419 | 4924 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/9c46a305-06ed-4941-b441-370383e355c8 |
| CONV-SIMPLE-011 | 简单问题与直接回答 | 简单分类：水果与蔬菜 | PASS | 2 | bad958a9 | 2159 | 3340 | — | /Users/wangchao/nexus-qa/evidence/bad958a9-bb66-4b6a-99dd-38fda7325cd4/280b1167-5f2e-4328-b5bc-1e0fa715a03f |
| CONV-SIMPLE-012 | 简单问题与直接回答 | 逻辑推理：三段论 | PASS | 3 | 9f3ed4f2 | 4282 | 4885 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/aa96a4f6-61e9-4e95-9fc1-8264121d83c2 |
| CONV-SIMPLE-013 | 简单问题与直接回答 | 概念解释：沉没成本 | PASS | 2 | 4cd991fc | 2361 | 4402 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/0b3e1c43-e985-4131-b834-2f83228d924b |
| CONV-SIMPLE-014 | 简单问题与直接回答 | 简短建议：第一次坐飞机 | PASS | 2 | 4cd991fc | 2169 | 3839 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/b3f75e3f-c1ef-4448-9ae5-6d7bb2fd8d98 |
| CONV-SIMPLE-015 | 简单问题与直接回答 | 简单翻译：致谢 | PASS | 2 | 4cd991fc | 2053 | 2291 | — | /Users/wangchao/nexus-qa/evidence/4cd991fc-9ba7-495e-9f6d-95647af1de80/769c246f-186d-4c74-a5bf-11de2050b93d |
| CONV-STREAM-001 | 流式响应与终态 | 普通问答正常流式终态 | PASS | 2 | 05c59f7c | 2534 | 5463 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/98802f19-50c2-4d8e-a913-f3e1ab1c17b1 |
| CONV-STREAM-002 | 流式响应与终态 | 天气工具流式完成 | PASS | 1 | 05c59f7c | 3050 | 5408 | — | /Users/wangchao/nexus-qa/evidence/05c59f7c-8d3d-4341-87b0-4e78a4d69d76/b9e37560-1fe2-41f3-8ec1-25a542628e7f |
| CONV-STREAM-003 | 流式响应与终态 | 概念解释非空正文 | PASS | 2 | 7cfbba5f | 2305 | 3896 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/587e4807-334b-4820-bfe0-5d05fba5f81c |
| CONV-STREAM-004 | 流式响应与终态 | 多轮第二轮流式终态 | PASS | 2 | 7cfbba5f | 6321 | 5851 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/83d81410-7fd5-4bd9-a1fc-a8bd282d8dc0 |
| CONV-STREAM-005 | 流式响应与终态 | 缺来源明确终态 | PASS | 2 | 1147c607 | 0 | 2235 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/76fc6a96-f5ec-4590-b6d0-c0182ce3c92e |
| CONV-STREAM-006 | 流式响应与终态 | 无错误正常结束 | PASS | 2 | 7cfbba5f | 2363 | 4421 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/0ff52131-c001-45a8-9188-6494f7ed9ef2 |
| CONV-STREAM-007 | 流式响应与终态 | 长回答流式非空 | PASS | 2 | 7cfbba5f | 4345 | 5403 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/129f3126-5f6b-4f50-b74f-bec3273faa7c |
| CONV-STREAM-008 | 流式响应与终态 | 工具过程文字不泄漏 | PASS | 1 | 7cfbba5f | 3063 | 4887 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/7b5cb359-2d54-4a7c-a3f9-fdcfc63c589d |
| CONV-STREAM-009 | 流式响应与终态 | 实时金价缺源不伪造 | PASS | 1 | 7cfbba5f | 0 | 2295 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/e2686ecf-6c00-4e4c-9b0e-e7e19e8c93c6 |
| CONV-STREAM-010 | 流式响应与终态 | 问候后流式正常终态 | PASS | 2 | 7cfbba5f | 2039 | 2255 | — | /Users/wangchao/nexus-qa/evidence/7cfbba5f-2e3e-40de-bad6-ed83a08ef560/824ff87b-c8d2-4861-8c5d-00de37b91cd2 |
| CONV-TOOL-001 | 工具调用与数据源 | 北京天气正确工具与结果传递 | PASS | 2 | 1147c607 | 2956 | 4876 | — | /Users/wangchao/nexus-qa/evidence/1147c607-2032-450e-b995-870d7e589fcd/12ba368e-8453-45b0-8ce3-66240f21dece |
| CONV-TOOL-002 | 工具调用与数据源 | 上海天气正确工具与结果传递 | PASS | 1 | db0ffef1 | 3121 | 6432 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/89e73c60-1e8d-40e6-8f9a-615a13ae7b17 |
| CONV-TOOL-003 | 工具调用与数据源 | 天气追问复用不重复取数 | PASS | 1 | db0ffef1 | 6241 | 7497 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/3da7544a-c0d0-4a53-9bee-fe46963b6c56 |
| CONV-TOOL-004 | 工具调用与数据源 | 精确计算工具与数值结果 | PASS | 1 | db0ffef1 | 2074 | 2416 | — | /Users/wangchao/nexus-qa/evidence/db0ffef1-3f33-445e-bfe5-c28f07758325/953f9f3d-c587-4337-8f4b-6aa4f792cb70 |
| CONV-TOOL-005 | 工具调用与数据源 | 简单计算不编造结果 | PASS | 1 | 27d4d82f | 2068 | 2272 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/67ddb613-b13c-4d32-90c4-efd6d0728a68 |
| CONV-TOOL-006 | 工具调用与数据源 | 当前时间工具 | PASS | 2 | 9f3ed4f2 | 2108 | 2827 | — | /Users/wangchao/nexus-qa/evidence/9f3ed4f2-d568-463e-9371-9ba6ae1db9d8/3e7eb2c1-a413-4483-ae1c-fea04bfe799f |
| CONV-TOOL-007 | 工具调用与数据源 | 股票查询缺数据源不伪造 | PASS | 1 | 27d4d82f | 0 | 2280 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/046d1506-3574-4118-906f-8d0b569fa7c5 |
| CONV-TOOL-008 | 工具调用与数据源 | 最新手机查询缺公开来源 | PASS | 1 | 27d4d82f | 0 | 2250 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/bb7a1cf2-6801-4a62-9f79-8569e3b973e1 |
| CONV-TOOL-009 | 工具调用与数据源 | 最新电影资讯缺公开来源不误用天气工具 | PASS | 1 | 27d4d82f | 0 | 2217 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/a0fcd280-34a7-407c-a378-69a938d286c8 |
| CONV-TOOL-010 | 工具调用与数据源 | 不泄漏内部工具协议文字 | PASS | 1 | 27d4d82f | 2972 | 4905 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/ad603e76-6410-40d1-9406-a51bc4131ce6 |
| CONV-TOOL-011 | 工具调用与数据源 | 股票查询失败不伪装成功 | PASS | 1 | 27d4d82f | 0 | 2256 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/e1de48ae-206c-44a4-96ad-0b92b8bbc2ca |
| CONV-TOOL-012 | 工具调用与数据源 | 已授权只读MCP工具 | PASS | 1 | 27d4d82f | 3662 | 4935 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/4134ed91-1009-4ae7-90d7-db27d0377161 |
| CONV-TOOL-013 | 工具调用与数据源 | 概念问题不误用工具 | PASS | 2 | 27d4d82f | 2379 | 6454 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/d4a31763-1b1c-48d2-9f6b-a8255a5bb050 |
| CONV-TOOL-014 | 工具调用与数据源 | 广州天气工具参数完整 | PASS | 1 | 27d4d82f | 3044 | 5984 | — | /Users/wangchao/nexus-qa/evidence/27d4d82f-ae6e-480c-88eb-5dfedd26954c/f6dd8e69-2283-4563-9b01-319bc6c94771 |
| CONV-TOOL-015 | 工具调用与数据源 | 杭州天气工具参数完整 | PASS | 1 | fccd1a45 | 3137 | 5413 | — | /Users/wangchao/nexus-qa/evidence/fccd1a45-a4ee-4f35-bf60-9ae9809f9fce/db5bd80b-0f3e-49f3-9c19-e3c96f97a05a |

## 8. 只读离线重算

- 重算评估器版本：`1.3-tool-dedupe-20261224`
- 重算覆盖：100 项，状态 {'PASS': 100, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0, 'ERROR': 0}
- 状态变化：0 项
- 缺失观测证据：0 项

## 9. 未覆盖风险与边界

- 原 2 项环境阻塞已解除：CONV-ABNORMAL-005 在 `http://127.0.0.1:18087` 受控故障注入目标（真实 NEXUS 低 token 预算）通过；CONV-ABNORMAL-010 通过真实浏览器同键重试钩子验证通过；原始 BLOCKED Run 仍保留。
- 18 项修复缺陷均已关联最终候选新 Run 并关闭；中间重试产生的重复 defect 记录（BUG-20261224-27C7BB）按同场景同根因合并关闭，保留原始 Run 与证据。
- 目标环境预算基线：Batch 01 期间发现 18085 残留 INTELLIGENCE_MAX_TOKENS=1；已暂停并恢复同提交/同构建正常预算后重试，相关记录见 `docs/evidence/conversation-batches/baseline-and-env-note.json`。
- 本轮修复复验评估器为 `1.3-tool-dedupe-20261224`：修复跨来源工具调用重复计数；场景预期修正保留旧版本与历史 Run。
- 响应效率指标已基于现有证据离线计算（不重跑已通过场景）；模型调用数缺失按 missing 单列，未以 0 替代。
- Linux 实机验证暂缓/未验证；未配置模型质量评分器；观测契约仍缺内部上下文检索/权限允许事件等（详见 `docs/15-conversation-recovery-risks.md`）。
