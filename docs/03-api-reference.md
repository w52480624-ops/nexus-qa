# NEXUS QA V1.0 API 参考

基础路径：`/api/v1`。除 `/health`、`/auth/login` 外均需 Cookie 会话 `nexus_qa_session`。错误响应 `{"detail": "..."}`。

## 1. 健康与认证

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 服务与数据库健康状态 |
| POST | `/auth/login` | 登录，写 HttpOnly Cookie；body `{email,password}` |
| POST | `/auth/logout` | 退出并删除会话 |
| GET | `/auth/me` | 当前登录用户 |

## 2. 总览与项目

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/dashboard` | 最近运行指标、30 天趋势、场景/黄金数量、未关闭缺陷、最近运行与环境 |
| GET/POST | `/projects` | 项目列表/创建 |

## 3. 环境管理

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/environments` | 环境列表（不返回密码明文） |
| POST | `/environments` | 创建环境；可含 `login_password`/`observer_password`（服务端加密） |
| PATCH | `/environments/{id}` | 更新环境、凭据、能力配置 |
| DELETE | `/environments/{id}` | 删除环境（admin） |
| POST | `/environments/{id}/test` | 连接 NEXUS、验证测试账号登录与只读观测契约可用性 |

## 4. 模拟用户

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/simulated-users` | 列表（返回是否已加密保存密码） |
| POST | `/simulated-users` | 创建模拟用户，可绑定真实 NEXUS 测试账号 |
| PATCH | `/simulated-users/{id}` | 更新配置或凭据 |
| DELETE | `/simulated-users/{id}` | 删除非内置模拟用户 |

## 5. 场景与测试集

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/scenarios?category=&golden=&keyword=` | 场景列表（含当前版本 steps/assertions 等） |
| GET | `/scenarios/categories` | 分类列表 |
| POST | `/scenarios` | 创建场景与 v1 版本 |
| GET | `/scenarios/{id}` | 场景详情与全部版本历史 |
| PUT | `/scenarios/{id}` | 修改场景并生成新版本（不覆盖历史） |
| GET/POST | `/suites` | 测试集列表/创建 |
| GET/POST | `/datasets` | 数据集列表/创建 |

## 6. 测试执行

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/runs?status=&limit=` | 运行历史 |
| POST | `/runs` | 创建并启动测试运行。支持 `suite_id` / `scenario_codes` / `scenario_ids` / `categories` / `only_failed_run_id` / `limit_cases`；`execution_mode=scenario|api|browser` |
| GET | `/runs/{id}` | 运行详情（含 cases、defects） |
| GET | `/runs/{id}/events?since=&limit=` | 实时事件增量查询 |
| POST | `/runs/{id}/cancel` | 请求终止批次（记录 cancel_requested 与事件） |
| POST | `/runs/{id}/rerun` | 基于失败场景创建回归批次 |

## 7. 案例、证据与观测

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/case-runs/{case_id}` | 案例完整详情：判定项、步骤、观测链路、证据、关联缺陷、场景版本 |
| GET | `/evidence/{artifact_id}` | 下载证据文件（截图、JSON、Trace 等） |

## 8. 缺陷与质量对比

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/defects?status=&severity=&scenario_code=` | 缺陷列表 |
| POST | `/defects` | 手动创建缺陷 |
| GET | `/defects/{id}` | 缺陷详情（含关联 case_run 摘要） |
| PATCH | `/defects/{id}` | 更新状态、责任人、修复版本/提交、预期/实际等 |
| GET | `/quality/compare?run_a=&run_b=` | 对比两次运行：`regressions`、`fixed`、`new_failures`、`scenario_diffs` |

## 9. NEXUS 侧只读观测契约（被测系统提供）

| 方法 | 路径 | 权限 |
|---|---|---|
| GET | `/api/v1/qa/observability/v1/contract` | 登录用户；描述契约字段与语义 |
| GET | `/api/v1/qa/observability/v1/requests/{client_request_id}?conversation_id=` | 请求所有者或 `qa.observability.read`/超级管理员 |
| GET | `/api/v1/qa/observability/v1/turns/{turn_id}` | 同上 |
| GET | `/api/v1/qa/observability/v1/runs/{run_id}` | 同上 |

返回包含：`contract_version`、`identity`、`request`、`final_response`、`routing`、`context`、`model_calls`、`tool_calls`、`permissions`、`tasks`、`events`、`terminal`、`evidence_index`、`inferred_observations`、`missing_observations`。
