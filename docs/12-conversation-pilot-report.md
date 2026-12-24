# NEXUS Conversation 专项 · 首轮 10 项代表场景真实浏览器测试报告

> 说明：本文件保留试点 10 项历史报告；全部 100 项及恢复成功率分项口径见 `docs/14-conversation-full-report.md` 与 `docs/15-conversation-recovery-risks.md`。

- 报告时间：2026-12-24（Asia/Shanghai）
- QA 仓库：`/Users/wangchao/nexus-qa`
- 目标环境：`http://127.0.0.1:18085`（隔离集成目标，组合 `d95afcce39bba456f1938f4a61a74eda551515cf` = PR #19 候选 `2f30333` + QA 观测 `3083b77`，运行时构建 `aa732c95f3ff`）
- 执行方式：Playwright 真实浏览器（本机 Chrome，headless），QA 任务批次自动登录 NEXUS、发送消息、等待 SSE/终态、保存截图/Trace/观测/SSE 计时
- 评估器版本：`1.1-conversation-20261224`
- 最终证据批次 Run ID：`3338b1fd-adea-40d5-9d20-84bf99ddfd2d`
- 批次结果：**10/10 PASS**，耗时 `59,530 ms`，Token 合计 `34,349`

## 1. 代表场景与执行结果

| 场景编号 | 分类 | 场景 | 版本 | 步骤 | 结果 | 耗时 ms | Token | Conversation ID | Trace ID |
|---|---|---|---:|---:|---|---:|---:|---|---|
| CONV-SIMPLE-001 | 简单问题与直接回答 | 概念解释：通货膨胀 | v2 | 1 | PASS | 6449 | 4554 | `66d80ff2-0080-44a7-a88f-3ba3f174ba7e` | `qa-3338b1fd-d67b5c85-1-79a9583b` |
| CONV-INTENT-006 | 意图识别与路由 | 缺公开来源实时问题不误入编排 | v1 | 1 | PASS | 2248 | 0 | `6c8e205d-54b1-4cb5-b365-6a3e2244aeae` | `qa-3338b1fd-b915579e-1-a97f167c` |
| CONV-INTENT-014 | 意图识别与路由 | 简单计算选择工具而非编排 | v1 | 1 | PASS | 2875 | 2082 | `eab2d22d-f55f-40d1-aaf2-6c1216f0aac2` | `qa-3338b1fd-0798361f-1-1e952d26` |
| CONV-MULTI-004 | 连续多轮对话 | 天气城市继承 | v1 | 2 | PASS | 7967 | 6161 | `1bac14bd-d760-4fc3-a3e5-d6188b3067b6` | `qa-3338b1fd-59227a7f-2-cf203157` |
| CONV-MULTI-008 | 连续多轮对话 | 天气后汇率话题不被劫持 | v1 | 2 | PASS | 7420 | 3077 | `9a177149-c3bb-445c-a7b5-ccbcd7cb933a` | `qa-3338b1fd-ff966953-2-ec1b4427` |
| CONV-TOOL-001 | 工具调用与数据源 | 北京天气正确工具与结果传递 | v1 | 1 | PASS | 5412 | 3079 | `715895ac-745d-4a14-b819-ea9d844cbbd9` | `qa-3338b1fd-cfff42b7-1-9908b930` |
| CONV-PERM-001 | 权限与授权 | 受限用户天气工具被拒绝 | v1 | 1 | PASS | 2215 | 0 | `c07233ba-a12a-4553-bdc7-252ee75df9ce` | `qa-3338b1fd-b2acbcce-1-30d299c5` |
| CONV-STREAM-005 | 流式响应与终态 | 缺来源明确终态 | v1 | 1 | PASS | 2231 | 0 | `373a3335-1231-48a6-97f8-f437632391bd` | `qa-3338b1fd-07be2ca7-1-8e01e7e4` |
| CONV-ABNORMAL-001 | 异常恢复 | 页面刷新后恢复历史答复 | v2 | 1 | PASS | 4811 | 2380 | `c49a6fd4-57e2-41fa-81ac-bcabdc8a6ee1` | `qa-3338b1fd-1e6b73f3-1-f9ce1e93` |
| CONV-LONG-002 | 长对话与话题切换 | 长对话跨主题切换 | v2 | 4 | PASS | 17795 | 13016 | `9dc9a364-2556-445f-b063-bb348f8840a9` | `qa-3338b1fd-ca556437-4-30e2f27b` |

## 2. 证据采集核对

每个案例的 `EvidenceArtifact` 均包含 6 类证据：

- `screenshot`（步骤截图；CONV-ABNORMAL-001 额外含刷新后 `step-1-after-reload.png`）
- `observability_json`（每步骤 NEXUS 只读观测链路 JSON）
- `sse_metrics`（SSE 状态、首分块时间、首个正文增量时间、分块数、字节数、总耗时）
- `playwright_trace`（完整 Playwright Trace zip，约 4–9 MB/例）
- `network_summary`（API 请求摘要）
- `console`（console/page 错误；本轮测试侧无未预期业务错误）

原始证据目录：`/Users/wangchao/nexus-qa/evidence/3338b1fd-adea-40d5-9d20-84bf99ddfd2d/`。

### 2.1 SSE 计时核对

- 15 个 SSE 请求全部 HTTP 200，首个 SSE 分块时间 `16–24 ms`。
- 首个正文增量（`message.text.delta`）时间：`345–2818 ms`（中位数 `946 ms`），已写入每步骤 `browser.sse.firstTextDeltaMs`，并随 `sse-metrics.json` 归档。
- CONV-ABNORMAL-001 刷新后 `reload_evidence`：`assistant_messages=1`、`last_assistant_text` 非空，刷新后截图已保存。

## 3. 12 项专项指标（本轮 10 项代表场景）

| 指标 | 分子 | 分母 | 比率 | 说明 |
|---|---:|---:|---:|---|
| 简单问题正确直接回答率 | 1 | 1 | 100.0% | CONV-SIMPLE-001 v2：DIRECT/LIGHT 直接回答，无 Run/Task |
| 错误进入编排比例 | 0 | 9 | 0.0% | 9 个预期零编排案例均未创建 Run/Task |
| 正确路由率 | 8 | 8 | 100.0% | 观测到路由的 8 个案例全部匹配 |
| 多轮上下文保持率 | 3 | 3 | 100.0% | CONV-MULTI-004/008、CONV-LONG-002 |
| 指代理解正确率 | 0 | 0 | N/A | 首轮 10 项未选中带 `coreference_accuracy` 标签的场景（0/0，不冒充通过） |
| 工具选择准确率 | 2 | 2 | 100.0% | 工具观测 observed 的天气/计算案例 |
| 工具结果正确使用率 | 1 | 1 | 100.0% | CONV-TOOL-001 |
| 权限判断正确率 | 1 | 1 | 100.0% | CONV-PERM-001 |
| 正常终态识别率 | 1 | 1 | 100.0% | CONV-STREAM-005 |
| SSE/交互恢复成功率 | 1 | 1 | 100.0% | CONV-ABNORMAL-001 刷新恢复证据满足 |
| 异常请求正确处理率 | 1 | 1 | 100.0% | CONV-ABNORMAL-001 |
| 不必要模型调用比例 | 0 | 1 | 0.0% | CONV-SIMPLE-001 模型调用数未超上限 |

完整指标口径、证据来源与状态分布见 `/api/v1/conversation/metrics?run_id=3338b1fd-adea-40d5-9d20-84bf99ddfd2d` 与 `docs/evidence/conversation-pilot-report.json`。所有指标统一排除 `BLOCKED/ERROR/SKIPPED` 计入通过。

## 4. 缺陷关联验证

- 首轮试点 Run `09241c39-d709-4722-afd7-d69ff16b594d` 中，场景 `CONV-SIMPLE-001` v1 因预期路由只写 `DIRECT`、实际观测 `LIGHT` 失败，自动创建缺陷 `BUG-20261224-FD1FAB`（P2），验证了失败→缺陷关联链路。
- 复核确认 `LIGHT` 为 PR19 普通执行路径（非复杂编排），属场景定义过严而非 NEXUS 业务缺陷；已通过场景版本 v2 修正 55 个场景的直接回答路由预期为 `DIRECT/LIGHT`，并保留原 v1 运行与证据。
- 该缺陷已关闭，关联回归批次 `3338b1fd...` 中 `CONV-SIMPLE-001` v2 PASS；当前 Conversation 专项无未关闭缺陷（最终批次 10 项全部 PASS，无新缺陷）。

## 5. 离线重算核对

使用 `scripts/offline_conversation_metrics.py --run-id 3338b1fd-adea-40d5-9d20-84bf99ddfd2d` 基于保存的观测证据重算：

- 评估器版本：`1.1-conversation-20261224`
- 重算结果：`PASS 10 / FAIL 0 / BLOCKED 0 / SKIPPED 0 / ERROR 0`
- 输出：`docs/evidence/conversation-pilot-offline-recompute.json`、`docs/evidence/conversation-pilot-offline-recompute.md`
- 过程只读，未修改原始运行与缺陷数据。

## 6. QA App 页面验证

真实浏览器打开 QA App（`http://127.0.0.1:18090`）并截图（无未预期 console error）：

- 专项指标看板：`docs/evidence/screenshots/13-conversation-metrics.png`（路由 `/conversation?run=<run_id>`，展示 12 项指标、分子/分母、规则、证据来源、覆盖率）
- 场景库（含 100 项专项场景）：`docs/evidence/screenshots/14-conversation-scenarios.png`
- 运行详情：`docs/evidence/screenshots/16-conversation-run-detail.png`
- 采集元数据：`docs/evidence/screenshots/conversation-ui-capture.json`

## 7. 后续执行计划

1. 先按分类分批执行剩余 90 项：仅简单/意图/流式/权限等低风险批次；每批复核指标与缺陷后再进入多轮/工具/长对话/异常编排批次。
2. 异常故障注入类（预算耗尽、SSE 断线、浏览器同键幂等）在接入相应受控环境后执行；未接入时保持 BLOCKED，不伪造通过。
3. 完整 100 项执行前校准 token 预算、清理/隔离目标环境测试会话数据，并保留每批 Run ID 与离线重算结果。
