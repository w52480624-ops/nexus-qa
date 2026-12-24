# NEXUS QA

独立的 AI Agent 自动化测试与质量管理平台（V1.0），核心测试对象为 NEXUS Server Agent。

- 独立仓库、独立进程/端口（默认 `127.0.0.1:18090`）、独立 PostgreSQL 数据库（`nexus_qa`）、独立配置与证据目录。
- 不嵌入 NEXUS 核心服务，不直接读写 NEXUS 业务数据库；运行时只通过 NEXUS 真实用户入口与受控只读观测 API 交互。
- 真实浏览器测试使用 Playwright 驱动本机 Chrome，完成真实登录、发送消息、等待 SSE、截屏与 Trace。
- 首批 60 个黄金测试场景 + Conversation 专项 100 个黄金场景，状态统一为 `PASS / FAIL / BLOCKED / SKIPPED / ERROR`，后三者不计为 PASS。
- Conversation 专项：12 项专项质量指标看板（`/conversation`）、浏览器 SSE/刷新恢复证据采集、评估器版本化与只读离线重算，详见 `docs/11-conversation-suite-architecture.md`、`docs/12-conversation-pilot-report.md`、`docs/13-conversation-uncovered-risks.md`、`docs/14-conversation-full-report.md`、`docs/15-conversation-recovery-risks.md`。

## 目录

```
backend/      FastAPI 后端、SQLAlchemy 模型、Alembic 迁移、执行/评估/证据引擎
frontend/     React + TypeScript + Ant Design 测试工作台
config/       本地配置（.env 不入库，.env.example 为模板）
deployment/   macOS launchd / Linux systemd 示例与目标环境说明
docs/         架构、数据库、API、页面、部署、测试报告、已知问题
scripts/      启动、初始化、UI 截图与自检脚本
evidence/     运行证据（本地目录，不入库）
```

## 快速开始

1. 准备独立 PostgreSQL 数据库 `nexus_qa` 与角色 `nexus_qa`。
2. 复制 `config/.env.example` 为 `config/.env` 并填写数据库口令、QA 管理员口令、被测 NEXUS 测试环境账号。
3. 安装依赖并初始化：

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/alembic upgrade head
.venv/bin/python scripts/bootstrap.py --configure-env
cd ../frontend && npm install && npm run build
cd .. && ./scripts/start-backend.sh
```

4. 浏览器打开 `http://127.0.0.1:18090`，使用 `QA_ADMIN_EMAIL / QA_ADMIN_PASSWORD` 登录。

详见 `docs/deployment.md`。
