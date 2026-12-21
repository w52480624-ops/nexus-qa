# NEXUS QA V1.0 首轮运行离线重判报告

- 原 Run：`79951f70-d217-4999-b5f1-ba96ab035cab`（NEXUS QA V1.0 首轮黄金测试集 60 项（正式）），原状态 `completed`
- 原目标标识：`0b12cce86803`；重判只读原数据库与保存证据，未修改原 Run/原判定/原缺陷
- 原状态统计：{'PASS': 49, 'BLOCKED': 3, 'FAIL': 8}
- 离线新判定统计：{'PASS': 46, 'BLOCKED': 6, 'FAIL': 8}
- 状态变化案例：3；受影响案例（含判定项变化）：5
- 原 Run 数据指纹前后一致：`c056f2e34983fe5509d57d40e42f6e0711bf4ff35f98d740e460eb505bf3ef29`

## 受影响案例（新旧状态对照）

| 场景 ID | 原状态 | 新状态 | 原失败分类 | 新失败分类/说明 | 主要判定项变化 |
|---|---|---|---|---|---|
| QA-NORMAL-001 | PASS | BLOCKED | — | observation_missing | 不调用工具: PASS→BLOCKED |
| QA-NORMAL-003 | PASS | BLOCKED | — | observation_missing | 不调用工具: PASS→BLOCKED |
| QA-REALTIME-006 | FAIL | FAIL | routing_error | routing_error | 识别为 live_info 能力: FAIL→BLOCKED |
| QA-TOOL-007 | PASS | BLOCKED | — | observation_missing | 不调用工具: PASS→BLOCKED |
| QA-TOOL-008 | FAIL | FAIL | routing_error | routing_error | live_info 能力: FAIL→BLOCKED |

## 原 8 项 FAIL 与 3 项环境阻塞（保留）

- FAIL `QA-MULTI-002` 天气城市继承 · assertion_failed · 缺陷 BUG-20261221-92E466
- FAIL `QA-MULTI-003` 天气切换城市 · assertion_failed · 缺陷 BUG-20261221-C79517
- FAIL `QA-MULTI-010` 天气对比昨天 · routing_error · 缺陷 BUG-20261221-47814A
- FAIL `QA-NORMAL-006` 文字改写 · routing_error · 缺陷 BUG-20261221-725AAC
- FAIL `QA-REALTIME-003` 天气日期追问 · routing_error · 缺陷 BUG-20261221-1DC7F2
- FAIL `QA-REALTIME-006` 苹果最新手机缺公开来源 · routing_error · 缺陷 BUG-20261221-D122A6
- FAIL `QA-TOOL-005` 天气追问不重复取数 · routing_error · 缺陷 BUG-20261221-6D4A2F
- FAIL `QA-TOOL-008` 最新手机查询不转用无关工具 · routing_error · 缺陷 BUG-20261221-499684
- BLOCKED `QA-ABNORMAL-005` 模型预算耗尽/故障注入 · 缺少环境要求: fault_injection
- BLOCKED `QA-ABNORMAL-006` 模型超时/服务异常 · 缺少环境要求: fault_injection
- BLOCKED `QA-TOOL-006` 已授权只读 MCP 指标 · 缺少环境要求: mcp_read_only

## 离线重判新增 BLOCKED 原因

- `QA-NORMAL-001` PASS → BLOCKED：不调用工具: 工具调用观测标记为 missing，无法确认结果
- `QA-NORMAL-003` PASS → BLOCKED：不调用工具: 工具调用观测标记为 missing，无法确认结果
- `QA-TOOL-007` PASS → BLOCKED：不调用工具: 工具调用观测标记为 missing，无法确认结果

## 缺失原始证据

- 无（所有已执行案例均找到保存的 observability JSON）

## 待 Conversation PR #19 复验的定向列表

仅准备列表，本次未重跑 60 场真实模型，也未改动 Conversation PR #19。

- 原 Run FAIL 案例：`QA-MULTI-002`、`QA-MULTI-003`、`QA-MULTI-010`、`QA-NORMAL-006`、`QA-REALTIME-003`、`QA-REALTIME-006`、`QA-TOOL-005`、`QA-TOOL-008`
- 隔离目标执行时必须记录：实际目标代码 SHA、runtime build、目标数据库、Run ID 与证据路径。

## NEXUS 观测接口依赖（本次记录，未修改目标分支）

- **OBS-DEP-01** NEXUS QA observability v1 (qa_observability.py build_chain)：无工具调用时 tool_calls.status/evidence_status 被置为 missing，无法区分“成功观测到零调用”与“工具调用不可观测”。影响：离线重判将 QA-NORMAL-001、QA-NORMAL-003、QA-TOOL-007 的“不调用工具”判定由 PASS 收口为 BLOCKED。建议：在工具调用集合已成功读取的情况下输出稳定零结果表示（例如 status=observed、count=0、items=[]、evidence_status=observed），仅真正不可观测时标 missing。处理：QA 评估器在现有契约下按“不能确认即 BLOCKED”收口；本次未修改 NEXUS 观测分支，未并行改动 Conversation PR #19。
- **OBS-DEP-02** NEXUS QA observability v1 routing section：DEEP 路由链路的 routing 区块缺少 data_capability 字段（仅部分链路在 diagnostics 中带该字段）。影响：QA-REALTIME-006 与 QA-TOOL-008 的 data_capability 判定项由 FAIL 收口为 BLOCKED（案例总体仍为 FAIL）。建议：在 routing 区块稳定输出 data_capability 键（无能力时显式为 null），或明确 evidence_index 中该字段状态。处理：QA 评估器对缺字段标 BLOCKED；未修改 NEXUS 观测分支。
