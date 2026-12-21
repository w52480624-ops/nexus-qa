# NEXUS QA V1.0 建设与首轮真实用户测试交付回执

**交付人：** Kimi  
**交付时间：** 2026-12-21 18:30 (Asia/Shanghai)  
**任务依据：** NEXUS QA V1.0 建设与首轮真实用户测试任务书（含开发机部署约束）

## 1. 交付结论

已在现有 Mac mini 上完成独立的 NEXUS QA V1.0 平台建设与首轮真实测试闭环：独立仓库、独立进程/端口、独立 PostgreSQL 数据库、独立配置与证据目录；通过真实浏览器（Playwright + 本机 Chrome）与 API 双通道驱动被测 NEXUS 测试环境，完成 60 个黄金场景、全链路只读观测证据、确定性评估、缺陷自动闭环、版本对比与可操作 Web App。

- QA App / API：`http://127.0.0.1:18090`
- 被测 NEXUS 目标环境：`http://127.0.0.1:18084`（独立数据库 `nexus_qa_target`）
- QA 独立数据库：`nexus_qa`（角色 `nexus_qa`）
- 证据目录：`/Users/wangchao/nexus-qa/evidence`
- 源码仓库：`/Users/wangchao/nexus-qa`；GitHub `https://github.com/w52480624-ops/nexus-qa`
- NEXUS 观测分支：`feat/qa-observability-v1`，提交 `f09e626ffcd9`（已推送 GitHub `nexus-agent`）

## 2. 提交与固定版本

| 仓库/分支 | 提交 | 说明 |
|---|---|---|
| `nexus-agent` / `feat/qa-observability-v1` | `f09e626ffcd9` | NEXUS 侧受控只读 QA 观测契约 v1、权限点、X-Trace-ID 透传、3 项测试通过 |
| `nexus-qa` / `main` | `dda206d` | QA 平台核心代码与评估器/适配器修复（pytest 13 项通过） |
| `nexus-qa` / `main` | `54f5916` | 交付文档、首轮测试报告、已知问题、验收清单、12 张页面截图与运行摘要证据 |
| 首轮 Golden Run | Run ID `79951f70-d217-4999-b5f1-ba96ab035cab` | 60 项：49 PASS / 8 FAIL / 3 BLOCKED / 0 SKIPPED / 0 ERROR；耗时 568.5s；613,986 tokens |
| 定向回归 Run | Run ID `a0101d1a-76b7-48c4-93f8-0541d958bf91` | 目标 `f09e626ffcd9`：QA-TOOL-004、QA-ABNORMAL-004 均 PASS |

## 3. 已交付内容

1. **独立 QA 仓库与工程**：`backend`（FastAPI + SQLAlchemy + Alembic 初始迁移 + 测试）、`frontend`（React/TS/AntD 工作台）、`config/.env.example`、`deployment`（systemd/launchd 示例）、`scripts`（启动、自检、UI 截图、运行报告导出）。
2. **NEXUS 只读观测契约 v1**：`/api/v1/qa/observability/v1/{contract,requests,turns,runs}`，统一 `trace_id/request_id/client_request_id/conversation_id/turn_id/run_id/task/execution`，区分 observed/inferred/missing，统一脱敏，权限 `qa.observability.read`/所有者校验。
3. **QA Web App 页面**：登录、质量总览 Dashboard、测试场景库（60 场景/8 分类/版本历史/编辑新版本）、模拟用户（6 类）、执行中心（实时进度/事件时间轴/终止）、运行历史、运行详情（判定项/步骤/证据/截图/观测链路/重跑失败场景）、缺陷中心/缺陷详情、版本质量对比、环境与设置。
4. **执行与评估**：真实浏览器 Playwright + API 适配器；确定性断言、环境能力检查、观测缺失 BLOCKED、状态统一大写 `PASS/FAIL/BLOCKED/SKIPPED/ERROR`；并发闸门、取消、超时、Token 汇总。
5. **证据中心**：每案例保存截图、观测链路 JSON、SSE 事件 JSON、Playwright Trace zip、网络摘要、控制台错误、SHA256 与文件元数据；证据下载受控。
6. **缺陷闭环**：失败自动创建/关联缺陷（P0–P3、缺陷类型、发现版本、Run/Case/Trace、预期/实际、证据引用）；回归 PASS 自动写 `regression_result` 并进入待确认关闭；人工确认关闭（QA-TOOL-004 已闭环）。
7. **首轮真实测试报告**：`docs/06-test-report.md`（运行结果、分类统计、8 项真实失败、3 项 BLOCKED、缺陷 ID、证据位置、12 项真实使用验收覆盖情况）。
8. **配套文档**：架构设计、数据库模型、API 参考、页面功能说明、部署说明、已知问题清单、首轮验收对照清单（markdown 源文件 + `.docx` 交付物）。

## 4. 验证记录

- QA 后端单元测试：`pytest` **13 passed**；`ruff check app tests scripts` 通过。
- QA 平台真实接口自检：`scripts/selftest.py` **15/15 passed**（含环境连接与观测契约、运行/案例/证据下载、缺陷、版本对比）。
- QA 前端生产构建：`npm run build` 通过（`tsc --noEmit` + Vite）。
- UI 真实浏览器截图：`scripts/capture_ui.py` 生成 12 张截图，`console_errors=[]`。
- NEXUS 观测测试：`tests/test_qa_observability.py` **3 passed**；NEXUS 目标库迁移 `alembic upgrade head`、`alembic check` 无漂移。
- QA 数据库迁移：初始迁移在临时空库验证 `upgrade → downgrade → upgrade`，主库已 `stamp head`。
- 首轮真实运行：Run `79951f70-d217-4999-b5f1-ba96ab035cab` 完成，证据 265 个文件（约 438 MB）。
- 定向回归：Run `a0101d1a-76b7-48c4-93f8-0541d958bf91` 两场景全部 PASS。

## 5. 真实测试发现的被测系统问题（保留未伪造修复）

首轮自动创建 8 个新缺陷并保留完整证据：

- P1：`BUG-20261221-725AAC` QA-NORMAL-006 普通改写误入 DEEP 编排创建 Run/Task；
- P1：`BUG-20261221-1DC7F2` QA-REALTIME-003 天气日期追问路由回退 DIRECT；
- P1：`BUG-20261221-D122A6` QA-REALTIME-006 时效查询误创建 Run；
- P1：`BUG-20261221-6D4A2F` QA-TOOL-005 天气追问路由回退 DIRECT；
- P1：`BUG-20261221-499684` QA-TOOL-008 最新手机查询创建 Run；
- P1：`BUG-20261221-47814A` QA-MULTI-010 天气对比追问路由回退 DIRECT；
- P2：`BUG-20261221-92E466` QA-MULTI-002 天气继承答复泄漏 DSML 工具协议文本；
- P2：`BUG-20261221-C79517` QA-MULTI-003 天气切换答复泄漏 DSML 工具协议文本。

QA 自身评估器千分位误报缺陷 `BUG-20261221-0B9208` 已修复（`dda206d`）、回归通过并关闭；`BUG-20261221-F4E11F` 进入待确认关闭。

## 6. 未完成/需决策边界（如实说明）

1. **目标环境未配置的能力**：`fault_injection`（QA-ABNORMAL-005/006）、真实只读 MCP（QA-TOOL-006）在当前目标环境未配置，已按规则 BLOCKED；完整知识库检索与来源引用需配置独立测试知识库；需要项目方提供/授权目标环境能力后复验。
2. **产品阶段外能力**：CI 自动触发与发布质量门禁、Locust 压力测试/长稳测试、动态 AI 模拟用户、独立回放页/Trace Viewer、模型质量评估器（Promptfoo）未接入；证据已完整保存并可在运行详情查看下载。
3. **Linux 实机验证**：路径/浏览器/服务地址已支持环境变量与配置切换并提供 systemd 示例；本次实机验证在现有 macOS Mac mini 完成，未在 Linux 实机运行。
4. **生产环境**：未对生产环境执行任何写入/授权/发布操作；生产只读验证或发布需项目方另行授权。

## 7. 原稿归档与文档位置

- QA 仓库文档（源文件）：`/Users/wangchao/nexus-qa/docs/`
  - `01-architecture-design.md`、`02-database-model.md`、`03-api-reference.md`、`04-frontend-pages.md`、`05-deployment-guide.md`、`06-test-report.md`、`07-known-issues.md`、`08-acceptance-checklist.md`、`09-delivery-receipt.md`
- 本地 kimidoc 归档（含 `.md` + `.docx`）：
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-架构设计-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-数据库模型-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-API参考-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-页面功能说明-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-部署说明-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-首轮测试报告-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-已知问题清单-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-首轮验收对照清单-20261221T182900+0800.{md,docx}`
  - `/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-交付回执-20261221T182900+0800.{md,docx}`
  - 证据副本：`/Users/wangchao/kimidoc/Kimi-NEXUS-QA-V1.0-evidence/`（12 张 UI 截图 + `full-run-summary.json`）
- 知识库同步：WeKnora Lite 文件夹 `nexus agent doc` 与 GitHub `nexus-agent-doc` 仓库（通过 `scripts/sync-agent-docs.py --push` 完成）。
