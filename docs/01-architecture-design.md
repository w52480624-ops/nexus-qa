# NEXUS QA V1.0 架构设计

## 1. 产品定位

NEXUS QA 是独立于 NEXUS Agent 的 AI Agent 自动化测试与质量管理平台。它不是 pytest 脚本集合，也不是给 NEXUS 增加测试页面，而是拥有独立仓库、独立数据库、独立配置、独立证据存储与独立 Web App 的质量平台，可在未来扩展到其他被测 Agent。

核心目标：让测试人员能够在 NEXUS QA App 中选择测试场景、模拟用户和目标环境，点击执行后真实登录 NEXUS、完成多轮交互、自动采集全链路证据、自动判定测试结果、在失败时生成/关联缺陷，并支持版本质量对比和修复回归。

## 2. 架构原则与落地方式

| 原则 | 落地实现 |
|---|---|
| 真实用户入口优先 | Playwright 驱动本机 Chrome，真实登录 NEXUS 前端、发送消息、等待 SSE 与页面最终答复、截屏并保存 Playwright Trace；API 模式明确标注为 `api`，不冒充浏览器端到端测试 |
| 不仅测答案，也测过程 | 评估断言同时检查路由、Run/Task 创建、工具调用、数据能力、终态、最终回答与浏览器错误；执行证据保存在 `evidence/<run_id>/<case_id>/` |
| 确定性规则不交给 AI 自评 | 路由、Task、工具、权限、终态、幂等等使用代码断言；模型评估器仅在配置 `QA_EVAL_*` 时启用，未配置返回 BLOCKED/SKIPPED 而非 PASS |
| 测试与被测系统独立 | QA 独立仓库 `/Users/wangchao/nexus-qa`、独立进程 `127.0.0.1:18090`、独立数据库 `nexus_qa`、独立角色 `nexus_qa`、独立配置与证据目录 |
| 失败必须可解释 | 每个案例保存判定项（预期/实际/证据状态）、步骤输入与最后答复、NEXUS 观测链路 JSON、截图、网络摘要、控制台错误与 Trace |
| 证据区分事实/推断/缺失 | NEXUS 观测契约返回 `evidence_index`、`inferred_observations`、`missing_observations`，每条证据带 `observed/inferred/missing` 语义 |
| 不把缺失观测伪装为通过 | 断言遇到观测缺失返回 BLOCKED；环境能力不满足返回 BLOCKED；BLOCKED/SKIPPED/ERROR 均不计为 PASS |
| 单机逻辑隔离 | 当前 Mac mini 同时运行 NEXUS 与 NEXUS QA，不新增服务器/硬件，不建设 Docker/K8s/分布式架构；保留未来迁移到独立服务器的部署接口 |

## 3. 总体架构

```
NEXUS QA Web App (React + TS + AntD，由 QA 后端同源托管 :18090)
        │  Cookie 会话 (/api/v1/auth/*)
        ▼
NEXUS QA Backend (FastAPI :18090)
  ├─ API 层：认证 / 项目环境 / 模拟用户 / 场景版本 / 执行 / 证据 / 缺陷 / 质量对比
  ├─ 执行调度：线程执行器 + 并发闸门 (QA_MAX_CONCURRENCY) + 取消标志 + 预算/超时
  ├─ 适配层：API 适配器（httpx SSE） / Browser 适配器（Playwright + Chrome）
  ├─ 评估引擎：确定性断言 + 环境能力检查 + 可选模型评估器
  ├─ 证据中心：本地证据目录 + SHA256 + 证据元数据表 + API 下载
  ├─ 缺陷引擎：失败自动创建/按根因关联 + 回归结果回写 + 状态流转
  └─ 存储：独立 PostgreSQL 数据库 nexus_qa (SQLAlchemy + Alembic)
        │  用户交互通道（真实登录/SSE/取消/审批）
        │  观测通道（受控只读 /api/v1/qa/observability/v1/*）
        ▼
被测 NEXUS 实例（本地目标环境 :18084，独立数据库 nexus_qa_target）
```

## 4. 与 NEXUS 的集成边界（双通道）

1. **用户交互通道**：QA 不直接读写 NEXUS 数据库；浏览器模式经真实前端登录并发送消息；API 模式调用 NEXUS 公开 `/api/v1/chat/stream` 与 `/api/v1/conversations/*` 接口。
2. **观测通道**：NEXUS 侧新增受权限控制的只读接口（权限点 `qa.observability.read`）：
   - `GET /api/v1/qa/observability/v1/contract`
   - `GET /api/v1/qa/observability/v1/requests/{client_request_id}`
   - `GET /api/v1/qa/observability/v1/turns/{turn_id}`
   - `GET /api/v1/qa/observability/v1/runs/{run_id}`
   仅所有者或具备观测权限的账号可读，不可修改 NEXUS 状态；敏感字段统一脱敏并截断。
3. **统一标识**：`trace_id`（`X-Trace-ID` 透传/回写）、`request_id`、`client_request_id`、`conversation_id`、`turn_id`、`intelligence_run_id`、`task_ids`、`execution_ids`。
4. **观测内容**：用户请求、最终回答、路由/数据能力、Context、模型调用摘要、工具调用、权限决策、Task/Execution、事件、终态；每条证据标注 observed/inferred/missing，当前缺失项（如 per-call 模型账本、OTel span、Context 检索事件）在 `missing_observations` 中显式列出。
5. **扩展性**：契约带 `contract_version: 1.0`；后续可补充模型/工具账本、OpenTelemetry Trace 与更多只读事件，不破坏现有 QA 评估器。

## 5. 执行与评估生命周期

1. 创建 `TestRun`（选择环境、测试集/场景/分类/仅失败场景），落入数据库并启动后台线程。
2. 执行器在并发闸门内顺序领取 `TestCaseRun`；支持取消（取消标志在步骤、轮询与适配器内检查）。
3. 适配器解析凭据（模拟用户优先，否则环境测试账号；密码 Fernet 加密存储，不返回前端），执行真实步骤并收集证据。
4. 评估引擎检查环境能力要求（不满足 → BLOCKED），执行确定性断言（观测缺失 → BLOCKED），可选调用模型评估器。
5. 结果写入 `EvaluationResult`、`TestCaseRun`、`EvidenceArtifact`、`ExecutionEvent`。
6. FAIL 自动创建或按根因复用未关闭 `Defect`；后续回归 PASS 将缺陷标记 `needs_close` 并写入 `regression_result`；回归失败标记 `regression_failed`。
7. 批次结束写入 `QualitySnapshot`，用于 Dashboard 趋势与版本对比（新增失败/已修复）。
8. 状态统一：`PASS / FAIL / BLOCKED / SKIPPED / ERROR`（执行中为 `pending/running`），后三者不得计为 PASS。

## 6. 安全与隔离

- QA 数据库、NEXUS 被测库、NEXUS 开发库三者分离；QA 运行时只访问自身数据库与 NEXUS API。
- 测试账号凭据仅通过受控环境/模拟用户配置写入，Fernet 加密保存，API 仅返回是否存在密码，不返回明文。
- 生产环境默认禁止写入/删除/授权变更/付费操作；`read_only_validation` 环境标记用于只读验证场景。
- 证据文件限制在 QA 证据根目录内访问；敏感字段（API Key、Token、口令、`kdh_` 等）在观测契约与证据中脱敏。
- 故障注入类场景要求环境显式开启 `fault_injection`，否则 BLOCKED，不会对生产环境触发。

## 7. 开发机部署约束落地

- 仅使用现有 Mac mini：两个本地进程（NEXUS 目标 :18084、QA :18090）+ 现有 PostgreSQL 实例中的两个独立数据库（`nexus_qa_target`、`nexus_qa`）。
- 不依赖 Docker/K8s；Chrome 使用本机 `/Applications/Google Chrome.app`，其他平台按配置查找 Chrome/Chromium。
- 配置均支持环境变量覆盖（`QA_ENV_FILE`、`QA_EVIDENCE_DIR`、`QA_FRONTEND_DIST_DIR`、`QA_BROWSER_EXECUTABLE`、`DATABASE_URL` 等），提供 Linux systemd 与 macOS launchd 示例，保留迁移到独立服务器能力。

## 8. 五阶段路线与当前完成度

| 阶段 | 范围 | V1.0 状态 |
|---|---|---|
| 阶段一 | 基础平台、60 场景、模拟用户、真实浏览器闭环、证据存储 | 已实现并真实运行 |
| 阶段二 | 全链路证据、失败分析、历史回放、浏览器 Trace | 已实现核心；更深 Context/权限决策事件列为 NEXUS 待补 |
| 阶段三 | 动态模拟用户、Promptfoo/模型质量评估、数据集管理 | 预留扩展点（模型评估器可选、数据集实体已建），未启用外部模型评估 |
| 阶段四 | 缺陷管理、版本对比、质量趋势、质量快照 | 已实现并验证 |
| 阶段五 | CI 自动触发、质量门禁、Locust 压测、长稳 | 提供质量对比与 REST API 基础；CI 门禁与压测未在本次范围启用 |
