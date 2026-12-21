# NEXUS QA V1.0 首轮验收对照清单

> 证据根目录：`/Users/wangchao/nexus-qa/evidence/<run_id>/<case_id>/`（截图、观测链路 JSON、SSE 事件、Playwright Trace、网络摘要、控制台记录）；页面截图：`docs/evidence/screenshots/`；缺陷中心与运行记录保存在 QA 独立数据库 `nexus_qa`。

## 一、产品交付验收

| 验收项 | 状态 | 实现/证据 |
|---|---|---|
| 独立测试 App | 已完成 | React+TS+AntD 工作台，同源托管 `http://127.0.0.1:18090`，12 张真实浏览器页面截图（`docs/evidence/screenshots/`） |
| 独立后端和数据库 | 已完成 | FastAPI 后端 + 独立 PostgreSQL 数据库 `nexus_qa` + 独立角色 `nexus_qa`；Alembic 初始迁移验证 upgrade/downgrade/upgrade |
| 项目及环境管理 | 已完成 | `projects` / `environments` 实体与 API；环境页支持创建/编辑、能力开关、测试连接（健康 + 观测契约） |
| 测试场景管理 | 已完成 | 场景库、筛选、详情抽屉（步骤/预期/禁止/断言）、新建与版本化编辑（历史版本保留）、60 个黄金场景 |
| 模拟用户管理 | 已完成 | 6 类内置模拟用户，凭据 Fernet 加密存储，真实测试账号绑定（普通 + 受限账号） |
| 单场景和批量测试 | 已完成 | 执行中心支持黄金测试集/指定场景/分类；API 支持单场景与批量 Run |
| 真实浏览器操作 | 已完成 | Playwright 驱动本机 Chrome 真实登录 NEXUS、提交问题、等待 SSE 终态、点击授权、截屏与 Trace |
| 多轮连续对话 | 已完成（场景已覆盖） | 连续对话 10 项 + Context 6 项（API/浏览器混合），保存每轮输入、终态、观测链路；失败场景按真实结果记录 |
| 测试执行实时监控 | 已完成 | 执行中心 1.2s 轮询 Run/Events，展示进度条、场景状态与执行事件时间轴；支持终止 |
| 测试失败分析 | 已完成 | Run 详情案例抽屉：判定项（预期/实际/证据状态）、失败分类、步骤、观测链路、关联缺陷 |
| 历史回放 | 部分实现 | 历史 Run 证据完整保存并可在 Run 详情查看/下载（观测链路、截图、Trace、SSE/网络/控制台）；独立回放页与 Trace Viewer 见已知问题 |
| 版本对比 | 已完成 | /compare 页与 `/quality/compare`：新增失败（回归）、已修复、全部场景差异 |
| 缺陷管理 | 已完成 | 失败自动创建/关联缺陷，缺陷中心列表/详情/状态流转/修复信息/回归结果/证据引用 |
| CI 自动执行 | 未接入 | 保留 REST API/CLI 自检脚本；本次未接入 GitHub Actions（见已知问题） |
| 质量门禁 | 部分实现 | 已有 PASS/FAIL/BLOCKED/SKIPPED/ERROR 判定与版本对比，未配置发布阻断策略 |

## 二、测试能力验收（覆盖关系）

| 能力 | 覆盖场景示例 |
|---|---|
| 识别普通问答错误进入复杂编排 | `QA-NORMAL-006`（实测捕获误入 DEEP 编排并创建 Run/Task，生成缺陷） |
| 识别错误选择工具 | `QA-REALTIME-001..006`、`QA-TOOL-003/007/008` |
| 识别工具没有授权/能力缺失 | `QA-PERM-001..008`（受限账号实测拒绝，记录 `capability_missing`/终态 needs_input） |
| 识别授权存在但工具无法调用 | `QA-TOOL-001..006`、`QA-TOOL-006` 在未配置 MCP 时 BLOCKED |
| 识别上下文丢失 | `QA-MULTI-001..010`、`QA-CONTEXT-003..006` |
| 识别知识库未检索/门禁 | `QA-CONTEXT-001/002`（门禁关闭时明确反馈），完整检索依赖测试知识库配置 |
| 识别错误数据来源 | `QA-REALTIME-005/006`、`QA-TOOL-008` |
| 识别模型超时/预算耗尽 | `QA-ABNORMAL-005/006`（未配置 fault_injection 时 BLOCKED，不伪装 PASS） |
| 识别空正文伪成功/流式终态错误 | `final_non_empty`、`status/status_in`、`terminal_no_error` 断言覆盖 |
| 识别 Task 状态异常 | `QA-ORCH-001..006`、`QA-NORMAL-*` 的 `no_run/no_task/run_created/task_created` |
| 识别权限越界 | `QA-PERM-001..008` |
| 识别连续对话失败 | `QA-MULTI-*`（实测捕获天气追问路由回退与协议文本泄漏） |
| 识别版本升级回归 | `/quality/compare` 对比两次 Run |

## 三、证据验收

- 唯一 Run ID / Case ID / Trace ID / Request ID / Conversation ID / Turn ID：`TestRun`、`TestCaseRun`、`ExecutionEvent`、观测 JSON 全链路记录。
- 证据类型：截图 PNG、NEXUS 观测链路 JSON、SSE 事件 JSON、Playwright Trace zip、网络摘要 JSON、控制台/页面错误 JSON、SHA256 元数据。
- 事实/推断/缺失：NEXUS 观测契约显式输出 `evidence_index` / `inferred_observations` / `missing_observations`；评估项带 `evidence_status`。
- 历史查看：Run 详情页与 Evidence API 可独立打开/下载证据文件。

## 四、真实使用验收（12 项对照）

| 序号 | 验收场景 | 对应测试场景 | 实际结果/说明 |
|---|---|---|---|
| 1 | 普通问题正常回答，不错误创建 Task | `QA-NORMAL-001..010` | 多数通过；`QA-NORMAL-006` 实测误入编排并自动生成缺陷（被测系统问题） |
| 2 | 连续多轮对话正确继承上下文 | `QA-MULTI-*` | 多数通过；`QA-MULTI-002/003` 捕获上游协议标记泄漏到正文（失败+缺陷） |
| 3 | 股票问题选择正确数据源，不调用天气工具 | `QA-REALTIME-005/006` | 无行情来源时验证不编造/不冒用；`QA-REALTIME-006` 捕获误创建 Run 缺陷 |
| 4 | 有授权 MCP 工具正常调用 | `QA-TOOL-006` | 目标环境未配置真实只读 MCP 授权，状态 BLOCKED（不冒充通过）；需配置测试 MCP 后复验 |
| 5 | 无授权工具正确拒绝 | `QA-PERM-001/002/003/008` | 受限账号真实登录，天气能力缺失返回 `capability_missing` 且终态 `needs_input`，通过 |
| 6 | 知识库查询使用指定库并保留来源 | `QA-CONTEXT-001/002` | 当前验证门禁关闭时明确拒绝；完整知识库检索需配置独立测试知识库（BLOCKED/待环境） |
| 7 | 复杂任务执行并结果返回会话 | `QA-ORCH-*` | 见测试报告结果；捕获未创建 Task、任务占用队列等问题 |
| 8 | 模型超时正确处理 | `QA-ABNORMAL-006` | 需要故障注入环境能力，当前 BLOCKED |
| 9 | 预算耗尽正确终止并解释 | `QA-ABNORMAL-005` | 需要故障注入环境能力，当前 BLOCKED |
| 10 | 用户取消正确收尾 | `QA-ABNORMAL-004` | API 场景真实发送 cancel，终态 cancelled 且收尾文本非空，通过（见最终 Run 结果） |
| 11 | 修复后黄金测试验证修复 | `QA-TOOL-004` | QA 评估器千分位误判修复后重跑 PASS，缺陷自动写入回归结果并进入待确认关闭 |
| 12 | 版本升级不引入核心回归 | 版本对比 | 通过 `/quality/compare` 对比首轮与回归 Run 输出新增失败/已修复差异 |

> 最终真实结果以 `docs/06-test-report.md` 与 QA 数据库/证据目录为准。
