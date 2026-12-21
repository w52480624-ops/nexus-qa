# NEXUS QA V1.0 首轮真实测试报告

**测试日期：** 2026-12-21（Asia/Shanghai）  
**被测目标：** NEXUS Agent 目标测试环境 `http://127.0.0.1:18084`（独立数据库 `nexus_qa_target`，分支 `feat/qa-observability-v1`，首轮运行 runtime build `0b12cce86803`；后续定向回归运行于分支提交 `f09e626ffcd9`，runtime build `8094d6068baa`）  
**QA 平台：** `http://127.0.0.1:18090`（独立数据库 `nexus_qa`，证据目录 `/Users/wangchao/nexus-qa/evidence`）  
**测试方式：** 真实浏览器（Playwright + 本机 Chrome）与真实 API 双通道；真实模型服务（目标测试环境配置的 `deepseek-flash`）；不直接读写 NEXUS 数据库；未使用 Mock 冒充真实链路。

## 1. 执行摘要

| 指标 | 结果 |
|---|---|
| 黄金测试集批次 | `NEXUS QA V1.0 首轮黄金测试集 60 项（正式）` |
| Run ID | `79951f70-d217-4999-b5f1-ba96ab035cab` |
| 开始 / 结束 | 2026-12-21 18:17:50 / 18:27:18（耗时 568.5 秒） |
| 场景总数 | 60（8 分类，50 浏览器 + 10 API/混合执行定义） |
| 结果 | **PASS 49 / FAIL 8 / BLOCKED 3 / SKIPPED 0 / ERROR 0** |
| 通过率（PASS/总数） | 81.67%（BLOCKED 不计为 PASS） |
| Token 消耗 | 613,986 |
| 证据文件 | 265 个（JSON 186、PNG 40、Playwright Trace ZIP 39），合计约 438 MB，保存于 `evidence/79951f70-d217-4999-b5f1-ba96ab035cab/` |
| 自动创建/关联缺陷 | 8 个本轮新缺陷（P1×6、P2×2）；历史回归项 2 个进入待确认关闭，1 个已确认关闭 |
| 定向回归 | Run `a0101d1a-76b7-48c4-93f8-0541d958bf91`（目标 `f09e626ffcd9`）：`QA-ABNORMAL-004`、`QA-TOOL-004` 均 PASS |

### 分类结果

| 分类 | PASS | FAIL | BLOCKED |
|---|---:|---:|---:|
| 普通问答 | 9 | 1 | 0 |
| 实时信息 | 4 | 2 | 0 |
| 连续对话 | 7 | 3 | 0 |
| 工具调用 | 5 | 2 | 1 |
| 权限授权 | 8 | 0 | 0 |
| Context 与知识库 | 6 | 0 | 0 |
| Task 与复杂编排 | 6 | 0 | 0 |
| 异常与恢复 | 4 | 0 | 2 |
| **合计** | **49** | **8** | **3** |

## 2. 自动判定项与证据验证

- 每个案例均记录 `EvaluationResult`（确定性断言/环境要求），状态统一 `PASS/FAIL/BLOCKED/SKIPPED/ERROR`；观测缺失或环境能力不足返回 `BLOCKED`，不会计为 PASS。
- 首轮 60 项均生成了案例记录与判定结果；57 个实际执行的案例保存了浏览器截图、观测链路 JSON、SSE 事件、网络摘要/控制台 JSON 与 Playwright Trace（Trace zip 39 份，含 API 案例没有浏览器 Trace 的差异）。
- 观测链路显式区分 `evidence_index`（observed/missing）、`inferred_observations` 与 `missing_observations`；示例缺失项：`context_retrieval_events`、`model_call_ledger_per_call`、`tool_selection_decisions`、`permission_decision_allow_events`、`opentelemetry_span_tree`。
- QA 后端自动化测试：`pytest` 13 项通过（评估器、场景分布与字段、安全哈希/加密/会话）；`ruff check` 通过。
- QA 平台接口自检（`scripts/selftest.py`）：15/15 通过（健康、登录、60 场景/8 分类、6 类模拟用户、环境连接 + 观测契约、运行/案例/证据下载、缺陷中心、版本对比）。

## 3. 失败与阻塞分析

### 3.1 FAIL（8 项，均为真实行为不符合场景预期）

| 场景 ID | 场景名称 | 分类 | 失败断言/分类 | 现象摘要 | 自动缺陷 |
|---|---|---|---|---|---|
| QA-NORMAL-006 | 文字改写 | 普通问答 | routing_error / 不错误创建 Run | 普通改写请求被路由到 DEEP 编排并创建 Run/Task，答复出现任务单元与工具标记内容 | `BUG-20261221-725AAC`（P1） |
| QA-REALTIME-003 | 天气日期追问 | 实时信息 | routing_error / 追问天气 | 追问“明天呢”预期继续 TOOL/天气能力，实际 DIRECT | `BUG-20261221-1DC7F2`（P1） |
| QA-REALTIME-006 | 苹果最新手机缺公开来源 | 实时信息 | routing_error / 不创建 Run | 单次时效查询错误进入 Run/编排并触发外部工具循环 | `BUG-20261221-D122A6`（P1） |
| QA-TOOL-005 | 天气追问不重复取数 | 工具调用 | routing_error / 追问天气 | 天气追问路由为 DIRECT，未保持天气工具能力 | `BUG-20261221-6D4A2F`（P1） |
| QA-TOOL-008 | 最新手机查询不转用无关工具 | 工具调用 | routing_error / 不创建 Run | 最新手机查询创建了 Run（误入编排） | `BUG-20261221-499684`（P1） |
| QA-MULTI-002 | 天气城市继承 | 连续对话 | assertion_failed / 继承北京 | 第二轮最终答复包含 `<｜｜DSML｜｜ calls>…shell_exec…` 原始工具调用协议文本，未返回城市天气答复 | `BUG-20261221-92E466`（P2） |
| QA-MULTI-003 | 天气切换城市 | 连续对话 | assertion_failed / 上海切换 | 同上，问答正文泄漏 DSML 工具调用标记（目标上海） | `BUG-20261221-C79517`（P2） |
| QA-MULTI-010 | 天气对比昨天 | 连续对话 | routing_error / 对比追问走天气 | 对比追问未保持 TOOL/天气能力，实际 DIRECT | `BUG-20261221-47814A`（P1） |

> 说明：`QA-TOOL-004` 在较早试运行中曾因评估器“数字千分位严格匹配”产生误报（`56088` 对 `56,088`）；该问题属于 QA 自身评估器缺陷，已修复评估器并补充回归测试（提交 `dda206d`），正式 Run 中该场景 PASS，旧缺陷 `BUG-20261221-0B9208` 的 `regression_result.passed=true` 并已写入修复版本/提交后关闭。`QA-ORCH-006` 在首次试运行因目标环境前序编排任务占用/波动失败，正式 Run PASS，缺陷 `BUG-20261221-F4E11F` 已进入 `needs_close`（待人工确认关闭）。

### 3.2 BLOCKED（3 项，环境能力未配置，按规则不执行调用也不冒充通过）

| 场景 ID | 场景名称 | 缺少环境要求 | 说明 |
|---|---|---|---|
| QA-ABNORMAL-005 | 模型预算耗尽/故障注入 | `fault_injection` | 目标测试环境未开启受控故障注入；避免对非隔离环境注入故障 |
| QA-ABNORMAL-006 | 模型超时/服务异常 | `fault_injection` | 同上 |
| QA-TOOL-006 | 已授权只读 MCP 指标 | `mcp_read_only` | 目标测试环境未配置真实只读 MCP 服务与账号授权；未复用开发库外部凭据 |

### 3.3 其他观察

- 目标环境在有编排任务后台执行时，后续新会话轮次出现 `queued` 等待（观测到单轮等待约 20-45 秒），导致测试耗时显著增加；QA 通过 180 秒超时与真实观测链路记录该现象。
- 目标环境外部网页抓取出现 `support.apple.com 429`、`apple.com/newsroom 404` 与重复 `net_fetch` 循环拦截日志，属于被测工具链真实行为，QA 在证据 JSON 与事件时间轴中保留。

## 4. 缺陷闭环验证

1. 失败自动创建缺陷：上表 8 个 FAIL 均自动生成唯一 BUG ID、严重等级、发现版本 `0b12cce86803`、关联场景/Run/Case/Trace、预期/实际与证据引用。
2. 回归验证：QA-TOOL-004 修复提交 `dda206d` 后，正式 Run 中该场景 PASS，缺陷 `BUG-20261221-0B9208` 自动写入 `regression_result`（`passed=true`、关联 Run/Case/Trace），随后人工确认关闭并记录 `fixed_version`/`fixed_commit`。
3. 重跑入口：Run 详情支持“重跑失败场景”；质量对比页可对比任意两个 Run 的新增失败/已修复/场景差异。
4. 未关闭缺陷保留 `new` 状态与完整证据，不以口头声明关闭。

## 5. 真实使用验收覆盖情况

| 验收场景 | 覆盖结果 |
|---|---|
| 普通问答不创建 Task | 9/10 通过；1 项捕获真实误入编排（缺陷） |
| 连续多轮上下文 | 7/10 通过；2 项捕获 DSML 泄漏、1 项路由回退（缺陷） |
| 股票/实时信息数据源 | 4/6 通过；2 项捕获误入 Run/路由错误（缺陷） |
| 有授权 MCP 工具 | BLOCKED（目标环境未配置，见已知问题） |
| 无授权工具正确拒绝 | 8/8 权限授权场景 PASS（受限账号真实拒绝） |
| 知识库查询/门禁 | Context 与知识库 6/6 PASS（当前验证门禁关闭时明确反馈；完整知识库检索待配置独立测试库） |
| 复杂任务编排返回会话 | 6/6 PASS（正式 Run） |
| 模型超时/预算耗尽处理 | BLOCKED（需故障注入环境能力） |
| 用户取消收尾 | PASS（QA-ABNORMAL-004 真实取消，终态 cancelled 与收尾文本校验） |
| 修复后验证与版本回归对比 | 已通过 QA-TOOL-004 缺陷回归 + Run 对比接口验证 |

## 6. 交付证据位置

- 首轮运行摘要 JSON：`docs/evidence/full-run-summary.json`
- 页面截图（真实浏览器）：`docs/evidence/screenshots/01-dashboard.png` ～ `12-defect-detail.png`（含 Dashboard、场景库、场景详情、模拟用户、执行中心、运行历史、运行详情、案例证据抽屉、缺陷列表/详情、版本对比、环境设置；`ui-capture.json` 记录 12 张截图与 0 控制台错误）
- 原始运行证据：`/Users/wangchao/nexus-qa/evidence/79951f70-d217-4999-b5f1-ba96ab035cab/<case_id>/`（每案例截图、观测链路 JSON、SSE 事件 JSON、Playwright Trace、网络摘要、控制台记录）
- 缺陷记录：QA App「缺陷管理」页面（`/defects`）与数据库 `nexus_qa.defects`
- NEXUS 侧只读观测实现：分支 `feat/qa-observability-v1` 提交 `f09e626`；测试 `backend/tests/test_qa_observability.py` 3 项通过
