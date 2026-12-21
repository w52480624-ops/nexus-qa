# NEXUS QA V1.0 部署说明（Mac mini 单机逻辑隔离）

## 1. 部署拓扑（现有 Mac mini，不新增硬件/服务器，不使用 Docker/K8s）

| 组件 | 地址/位置 | 说明 |
|---|---|---|
| PostgreSQL | 本机 `127.0.0.1:5432`（现有实例） | 独立数据库 `nexus_qa`（QA 自身）与 `nexus_qa_target`（被测 NEXUS 测试环境）；与开发库 `nexus_dev` 分离 |
| NEXUS 被测目标 | `http://127.0.0.1:18084` | 由 NEXUS 仓库 `feat/qa-observability-v1` 分支代码启动，连接 `nexus_qa_target`，加载 `frontend/dist` |
| NEXUS QA 后端 + Web App | `http://127.0.0.1:18090` | FastAPI + 同源托管前端；`QA_MAX_CONCURRENCY=1` 单机顺序执行 |
| QA 证据目录 | `/Users/wangchao/nexus-qa/evidence` | 每次运行按 `<run_id>/<case_id>/` 保存截图、观测 JSON、SSE 事件、Playwright Trace、网络/控制台记录 |
| QA 独立仓库 | `/Users/wangchao/nexus-qa` | 含 backend / frontend / config / deployment / docs / scripts |

## 2. 前置条件

- 现有 PostgreSQL 运行中；本机已安装 Google Chrome（`/Applications/Google Chrome.app`）。
- NEXUS 仓库已包含 QA 只读观测契约分支代码（本机基线 `0704108` + 分支 `feat/qa-observability-v1` 提交 `f09e626`）。
- Python 3.12+、Node.js/npm、`uv`（可选）。

## 3. 步骤一：创建独立数据库

```bash
cd /Users/wangchao/nexus-agent
./scripts/dev-db.sh admin -c "CREATE ROLE nexus_qa LOGIN PASSWORD '<强密码>';"
./scripts/dev-db.sh admin -c "CREATE DATABASE nexus_qa OWNER nexus_qa;"
./scripts/dev-db.sh admin -c "CREATE DATABASE nexus_qa_target OWNER nexus;"   # 被测目标库
```

> 不要复用 `nexus_dev` 作为被测目标库，避免污染开发数据；QA 运行期不允许直接连接 NEXUS 数据库。

## 4. 步骤二：启动被测 NEXUS 测试环境（:18084）

```bash
cd /Users/wangchao/nexus-agent/backend
DBURL="$(.venv/bin/python - <<'PY'
from app.core.config import settings
from sqlalchemy.engine import make_url
print(make_url(settings.database_url).set(database='nexus_qa_target').render_as_string(hide_password=False))
PY
)"
DATABASE_URL="$DBURL" .venv/bin/alembic upgrade head
DATABASE_URL="$DBURL" .venv/bin/python -m app.cli.seed_admin \
  --email qa-admin@nexus.local --name "QA Target Admin" --password '<测试管理员密码>'

# 在目标库创建受限测试账号（管理员账号登录目标环境后调用 /api/v1/users，
# 分配空角色 role_codes=[]），并为测试账号配置模型（可在 NEXUS 页面/环境模型配置中填写，
# 测试环境复用已配置的测试模型凭证；不要把凭证写入仓库或文档）。

DATABASE_URL="$DBURL" API_PORT=18084 \
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 18084
```

验证：

```bash
curl -s http://127.0.0.1:18084/api/v1/health
curl -s -c /tmp/t.cookie -X POST http://127.0.0.1:18084/api/v1/auth/login \
  -H 'Content-Type: application/json' -d '{"email":"qa-admin@nexus.local","password":"<密码>"}'
curl -s -b /tmp/t.cookie http://127.0.0.1:18084/api/v1/qa/observability/v1/contract
```

测试账号要求：
- 管理员/普通测试账号：用于浏览器真实登录、普通问答、天气/工具/编排场景；
- 受限测试账号：`role_codes=[]`（无工具/项目/知识库权限），但需具备模型配置以便正常进入可对话状态；
- 观测账号：默认复用测试账号（保存于环境配置，Fernet 加密）。

## 5. 步骤三：安装并初始化 NEXUS QA

```bash
cd /Users/wangchao/nexus-qa/backend
python3 -m venv .venv
.venv/bin/pip install -e .
cp ../config/.env.example ../config/.env   # 编辑数据库口令、QA 管理员口令、被测测试账号等
.venv/bin/alembic upgrade head
.venv/bin/python scripts/bootstrap.py --configure-env

cd ../frontend
npm install
npm run build
```

`config/.env` 关键项：`DATABASE_URL`、`QA_HOST`、`QA_PORT`、`QA_ADMIN_EMAIL/PASSWORD`、`QA_MAX_CONCURRENCY`、`QA_DEFAULT_NEXUS_URL/EMAIL/PASSWORD`、`QA_DEFAULT_NEXUS_RESTRICTED_EMAIL/PASSWORD`、`QA_BROWSER_EXECUTABLE`、`QA_EVIDENCE_DIR`、`QA_FRONTEND_DIST_DIR`。该文件已 `.gitignore`，禁止入库。

## 6. 步骤四：启动与验证

```bash
cd /Users/wangchao/nexus-qa
./scripts/start-backend.sh    # 或使用 deployment/com.nexus.qa.plist.example 配置 launchd
# 浏览器打开 http://127.0.0.1:18090
.venv  # 说明：以下脚本在仓库 venv 中执行
backend/.venv/bin/python scripts/selftest.py
```

自检覆盖：QA 健康、管理员登录、60 个黄金场景/8 分类、6 类模拟用户、环境连接与观测契约、运行/案例/证据下载、缺陷中心、版本对比。

## 7. 运行与运维

- 启动 QA：`/Users/wangchao/nexus-qa/scripts/start-backend.sh`
- 查看日志：`/Users/wangchao/nexus-qa/evidence/qa_api.out.log`、`qa_api.err.log`
- 数据库迁移：`cd backend && .venv/bin/alembic upgrade head`（回滚 `alembic downgrade -1`）
- 测试：`cd backend && .venv/bin/pytest -q`；静态检查：`.venv/bin/ruff check app tests scripts`
- 备份：QA 数据库 `pg_dump -U nexus_qa nexus_qa` + 归档 `evidence/` 目录；不要备份到 `config/.env` 明文可公开位置。
- 证据清理：按保留期限清理 `evidence/` 下历史目录，数据库对应记录可按 Run 归档删除。

## 8. 生产环境与安全边界

- `environment_type=production-readonly` 仅允许经项目方单独授权的只读验证；默认禁止写入/删除/授权变更/付费/不可逆操作。
- 故障注入场景必须显式配置 `fault_injection=true` 且只能指向隔离测试环境；当前默认环境为 `false`，相关场景返回 BLOCKED。
- 观测接口只读且按所有者/权限过滤；QA 不使用伪造 Cookie/请求头或绕过 NEXUS 权限系统。
- 本机 git 与 GitHub 是代码来源；所有代码改动先快速检查再提交，不提交密钥、`.env`、`.secrets/`、`evidence/`。

## 9. 迁移到独立服务器（保留能力）

- 配置全部支持环境变量覆盖：`QA_ENV_FILE`、`DATABASE_URL`、`QA_HOST/QA_PORT`、`QA_EVIDENCE_DIR`、`QA_FRONTEND_DIST_DIR`、`QA_BROWSER_EXECUTABLE`。
- Linux 使用 `deployment/nexus-qa.service.example`（systemd）；macOS 使用 `deployment/com.nexus.qa.plist.example`（launchd）。
- 被测 NEXUS 地址通过环境配置切换，无需修改业务代码；浏览器路径按平台自动发现或显式配置。
