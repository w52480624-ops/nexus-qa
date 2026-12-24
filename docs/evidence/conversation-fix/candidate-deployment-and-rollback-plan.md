# Conversation 修复候选部署与回滚方案（待项目方批准，未执行）

## 1. 当前正式入口状态（2026-12-24 21:14 记录）

| 项目 | 记录 |
| --- | --- |
| App | `/Applications/NEXUS Agent.app`；`CFBundleShortVersionString 0.1.0`；`CFBundleVersion 351b983`；bundle id `local.nexus.agent`；可执行文件 `Contents/MacOS/NexusAgent`；repo-path `/Users/wangchao/nexus-agent`；当前运行 PID 36347 |
| App 连接 | 加载 `http://127.0.0.1:8000/`（`~/Library/Logs/NexusAgent.log`） |
| 正式网页/后端 | `http://127.0.0.1:8000`；后端 `/api/v1/health` build `af61433deb86`，version `0.1.0`；前端入口 `/assets/index-B2fyndaQ.js` |
| 正式仓库 | `/Users/wangchao/nexus-agent`，`develop` `351b983693f32872fd1689fd5c30258588afa9c3`，工作区干净 |
| 已有 App 回滚包 | `dist/NEXUS-Agent-351b983-adhoc-signed.dmg`、`dist/NEXUS-Agent-351b983.dmg`、`dist/rollback-before-351b983/` |

## 2. 修复候选

| 项目 | 值 |
| --- | --- |
| 业务修复分支 | `fix/conversation-full-qa-defects-20261224` @ `203c4d2c2ae42c60ecb326baa5c6f11820a663dd`（GitHub 已推送） |
| 验收集成分支 | `integration/qa-conversation-fix-20261224` @ `7a3d9c3ff7c2b9852747f6a5140012bbebf545b0`（含 QA 观测 `3083b77`，仅隔离验收用） |
| 集成构建指纹 | `202c3f46c7e4`（18086 正常目标、18087 故障目标） |
| 变更范围 | 仅后端 25 个文件；无数据库迁移；无前端源码变更；App 壳无需改动即可连接候选后端 |
| 生产部署建议 | 仅将业务修复 `203c4d2` 合入 `develop`；QA 只读观测 `3083b77` 是否上线需另行批准 |

## 3. 批准后的部署步骤（未执行）

1. 备份：保留当前 `/Applications/NEXUS Agent.app`，记录 `dist/NEXUS-Agent-351b983-adhoc-signed.dmg`；用 `scripts/backup-db.sh` 完成正式库备份并校验备份文件。
2. 记录当前指纹：`/api/v1/health` = `build: af61433deb86`，`develop` = `351b983693f32872fd1689fd5c30258588afa9c3`。
3. 在正式仓库将 `203c4d2`（及必要合并提交）合入 `develop`，不改变业务边界。
4. 重启正式后端（launchd `com.nexus.api` 或 `scripts/start-backend.sh`），确认运行构建与新代码本地指纹一致。
5. 不改前端资源，不替换 App（App 继续加载 8000）；如需版本号一致性，再按 `scripts/package-dmg.sh` 生成并安装新 App，须另行批准。
6. 在真实 App 与正式网页 8000 分别重新执行双入口验收：直接问答、授权工具、多轮追问、刷新恢复、编排最终答案流式、简明失败信息，记录版本/指纹/会话/Turn/截图。

## 4. 回滚步骤（部署失败或验收不通过时）

1. 停止/冻结流量：`launchctl kickstart -k gui/$(id -u)/com.nexus.api` 前先将正式仓库 `develop` 恢复到 `351b983693f32872fd1689fd5c30258588afa9c3`（保留部署前 commit 记录）。
2. 重启后端并确认 `/api/v1/health` 回到 `af61433deb86`、前端入口为 `/assets/index-B2fyndaQ.js`。
3. 若 App 被替换，使用 `dist/NEXUS-Agent-351b983-adhoc-signed.dmg` 或部署前备份重新安装 `/Applications/NEXUS Agent.app`，确认 `CFBundleVersion 351b983`、从安装路径启动并连接 8000。
4. 候选无数据库迁移；若部署过程曾引入额外迁移，使用第 1 步数据库备份恢复并验证。
5. 重新做一次正式入口健康检查与冒烟，记录回滚时间、原因与结果。

## 5. 当前状态

**停在候选验收待批准状态。** 尚未替换正式 App 或运行中的 8000 后端，未修改生产数据库，未合并 `develop`。双入口正式验收未完成，等待项目方决定是否批准部署。
