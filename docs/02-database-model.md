# NEXUS QA V1.0 数据库模型

## 1. 数据库与迁移

- 数据库：PostgreSQL 独立库 `nexus_qa`（角色 `nexus_qa`），与 NEXUS 业务库 `nexus_dev`、目标测试库 `nexus_qa_target` 完全分离。
- ORM：SQLAlchemy 2.x（同步 Session），模型定义见 `backend/app/models.py`。
- 迁移：Alembic，初始迁移 `backend/migrations/versions/28a061173471_initial_nexus_qa_schema.py`；已在本机验证 `upgrade head → downgrade base → upgrade head` 与 `alembic check` 无漂移。
- 证据文件采用文件系统存储，数据库仅存元数据与 SHA256，不将大文件存入数据库大字段。

## 2. 核心实体

| 实体 / 表 | 用途 | 关键字段 |
|---|---|---|
| `projects` | 被测项目 | name、description、target_type、is_active |
| `environments` | 测试环境 | project_id、name、base_url、environment_type、target_nexus_sha、login_email、login_password_ciphertext、observer_email、observer_password_ciphertext、browser_executable_path、headless、timeout_seconds、budget_tokens、read_only_validation、config(JSONB)、is_default |
| `qa_users` / `qa_sessions` | QA 平台账号与会话 | email、password_hash(pbkdf2)、name、role(admin/engineer/viewer/automation)、is_active；session token_hash、expires_at |
| `simulated_users` | 模拟用户 | name、user_type(normal/continuous/business/restricted/abnormal/admin)、role、description、nexus_email、nexus_password_ciphertext、permissions、behavior_policy、is_builtin |
| `test_scenarios` | 测试场景主表 | scenario_code(唯一)、category、title、description、priority、owner、current_version、is_golden |
| `scenario_versions` | 场景版本（不可覆盖历史） | scenario_id+version 唯一、category/title/description、priority、environment_requirements、simulated_user_id/type、tool_permissions、initial_context、steps、expected_behavior、forbidden_behavior、assertions、evaluations、evidence_requirements、timeout_seconds、max_tokens、execution_mode、is_golden |
| `test_suites` | 测试集 | name、description、scenario_codes(JSONB)；内置黄金测试集 60 项 |
| `test_datasets` | 测试数据集 | name、description、data(JSONB) |
| `test_runs` | 一次测试运行 | project_id、environment_id、created_by、name、mode、status、execution_mode、target_base_url、target_sha、config、total/passed/failed/blocked/skipped/error_cases、total_tokens、total_duration_ms、cancel_requested、error_message、started_at、finished_at |
| `test_case_runs` | 单场景运行记录 | run_id、scenario_id、scenario_version_id、scenario_code/title/category、scenario_version、simulated_user_id、execution_mode、status、failure_category、failure_message、trace_id、conversation_id、turn_id、request_id、intelligence_run_id、task_ids、execution_ids、actual_summary(JSONB)、evaluation_summary(JSONB)、step_results(JSONB)、total_tokens、duration_ms、started_at、finished_at |
| `evaluation_results` | 判定项结果 | case_run_id、check_type、name、status(PASS/FAIL/BLOCKED/SKIPPED/ERROR)、expected、actual、message、evaluator、evidence_status(observed/inferred/missing) |
| `evidence_artifacts` | 证据文件元数据 | run_id、case_run_id、kind(screenshot/observability_json/sse_events/playwright_trace/network_summary/console)、name、path、content_type、size_bytes、sha256、metadata_json |
| `execution_events` | 实时执行事件 | run_id、case_run_id、type、payload(JSONB)、created_at |
| `defects` | 缺陷记录 | bug_code、title、description、severity、defect_type、status(new/analyzing/needs_fix/fixing/needs_regression/regression_failed/needs_close/closed)、found_version、affected_module、scenario_id/code、run_id、case_run_id、trace_id、root_cause_key、expected_result、actual_result、evidence_refs、owner、fixed_version、fixed_commit、regression_result、first_seen_at、last_seen_at |
| `quality_snapshots` | 运行质量快照 | run_id、target_sha、total_cases、passed/failed/blocked/skipped/error、pass_rate、total_tokens、duration_ms、metrics(JSONB) |

## 3. 状态与一致性设计

- 场景定义与执行记录分离；编辑场景通过 `PUT /scenarios/{id}` 创建新版本，历史 `ScenarioVersion` 与 `TestCaseRun` 保留旧版本号。
- `TestCaseRun.status` 终态统一大写 `PASS/FAIL/BLOCKED/SKIPPED/ERROR`，执行中为 `pending/running`；`BLOCKED/SKIPPED/ERROR` 不计入 `passed_cases`。
- 缺陷按 `root_cause_key = failure_category|scenario_code|failed_assertions` 关联未关闭缺陷，避免同一根因重复建单；`regression_result` 记录重跑 Run、Case、Trace 与通过状态。
- 证据文件落盘路径 `evidence/<run_id>/<case_id>/`，数据库记录 SHA256 与大小，证据下载 API 仅允许访问证据根目录内文件。
- `alembic check` 验证模型与迁移一致；本机已有数据库在生成初始迁移后执行 `alembic stamp head` 对齐版本。
