# NEXUS Conversation 专项全量结果缺陷集中修复报告

- 任务书：`Codex-to-Kimi-NEXUS-Conversation专项深度测试全量结果缺陷集中修复任务-v1.0-20261224T201800+0800-b8710cc.md`
- 补充任务书：`Codex-to-Kimi-NEXUS-Conversation缺陷修复真实App与网页双入口验收补充-v1.0-20261224T202500+0800-b8710cc.md`
- 生成时间：2026-12-24（北京时间）
- 修复前基线：100 场景 `80 PASS / 18 FAIL / 2 BLOCKED`；QA HEAD `8610546`
- 修复候选：NEXUS `fix/conversation-full-qa-defects-20261224` @ `203c4d2c2ae42c60ecb326baa5c6f11820a663dd`；隔离集成目标 `integration/qa-conversation-fix-20261224` @ `7a3d9c3ff7c2b9852747f6a5140012bbebf545b0`（含 QA 只读观测 `3083b77`），运行构建 `202c3f46c7e4`
- QA 评估器：`1.3-tool-dedupe-20261224`
- 结论：18 个缺陷全部有原始根因/分类/修复/最终新 Run 证据并关闭；2 个原 BLOCKED 已在隔离环境用真实浏览器解除；100 场景最新状态 `100 PASS / 0 FAIL / 0 BLOCKED`；未发布生产。

## 1. 修复范围与约束

- 仅重跑失败项、阻塞项和受影响回归，不新增 100 场景、不扩成 200 项、不重复全量运行。
- 保留所有原始 Run、证据、ScenarioVersion 和 defect 记录；原始失败 Run 未修改。
- NEXUS 业务代码改动仅在独立修复分支与隔离集成分支；未改 `develop`（仍 `351b983`），未发布 8000 正式入口或正式 App。
- QA 测试设施改动仅在 `nexus-qa` 仓库。

## 2. NEXUS 修复提交

| 提交 | 说明 |
| --- | --- |
| `a9eb3aa` | 修复路由/天气/上下文/工具输出问题：问候与翻译/改写/普通文本/日程/概念问句路由，天气多城市/城市切换/比较复用，时间工具匹配，工具输出上限提升 |
| `c18e10c` | Intelligence 批量单元约束：优先批量参数、禁止逐对象重复调用、已有结果复用 |
| `94948bc` | 只读工具重复调用复用已有结果，避免 `LoopDetected` 终止整个执行单元 |
| `ffcf102` | 结构化 JSON 输出容错：`raw_decode` 首个完整对象、字符串外全角标点归一化、最多两次带错误提示修复 |
| `1c6c6bf` | 计划校验失败后带反馈重规划一次，防止模型编造工具名直接终止运行 |
| `203c4d2` | 验证阶段输出上限提升到 8000，并对 `ModelTimeout/ModelUnavailable` 按剩余 validation 次数重试 |

隔离集成目标 `7a3d9c3` 基于 `203c4d2`，额外合并 QA 只读观测提交 `3083b77`；18086/18087 运行构建均为 `202c3f46c7e4`。

## 3. 18 项缺陷逐项处置

缺陷 ID 以 QA defect API 核准；全部修复前 `P1 12 / P2 6`。最终复验均在 18086 正常目标（`203c4d2` + 观测）或 18087 受控故障目标上由真实浏览器完成。

| 缺陷 ID | 场景 | 等级 | 分类/根因 | 最终复验 |
| --- | --- | --- | --- | --- |
| `BUG-20261224-10B907` | `CONV-INTENT-002` | P1 | 产品代码缺陷：问候「今天想先了解…」被裸「今天」误命中实时查询 → 收窄 timely 规则 | Batch A-final `9f3ed4f2` PASS v3 |
| `BUG-20261224-9D89B4` | `CONV-INTENT-004` | P1 | 产品代码缺陷：时间正则未覆盖「现在北京时间几点？」 → 扩展 fast_tool 时间匹配 | Batch A-final PASS v2 |
| `BUG-20261224-3365E1` | `CONV-INTENT-012` | P1 | 产品代码缺陷：含「天气」的翻译被天气路由劫持 → 翻译/改写优先普通文本并排除天气候选 | Batch A-final PASS v3 |
| `BUG-20261224-8292D7` | `CONV-INTENT-009` | P2 | 产品代码缺陷 + 评估器错误：规划 JSON 解析失败、模型编造工具、只读工具重复循环、验证截断；QA 评估器重复统计工具调用 | `a90ddbf3` PASS v3 |
| `BUG-20261224-838B65` | `CONV-SIMPLE-005` | P1 | 产品代码缺陷：「改得更正式」含「更正」子串误命中修改意图 → `更正(?!式)` + 普通文本路由 | Batch A-final PASS v3 |
| `BUG-20261224-A8DA7E` | `CONV-SIMPLE-012` | P1 | 产品代码缺陷：逻辑题裸「所有」误命中复杂规划 → 收窄复杂规则，LIGHT 路由 | Batch A-final PASS v3 |
| `BUG-20261224-9252A3` | `CONV-MULTI-003` | P1 | 产品代码缺陷：同一「更正」子串误命中，改写后继续压缩入 DEEP → 修复后 DIRECT | Batch A-final PASS v3 |
| `BUG-20261224-284CAE` | `CONV-MULTI-007` | P2 | 产品代码缺陷：多城市天气只解析单城市 → 支持多城市与比较追问复用 | Batch A-final PASS v2 |
| `BUG-20261224-C2A387` | `CONV-MULTI-010` | P1 | 产品代码缺陷：简单会议改期误入 DEEP `task_create` → 普通日程 DIRECT | Batch A-final PASS v3 |
| `BUG-20261224-3B4045` | `CONV-MULTI-012` | P1 | 产品代码缺陷：接口联调被跨系统规则误命中且写操作入 DEEP → 词边界与普通文本路由 | Batch B-final `7affee40` PASS v3 |
| `BUG-20261224-B77724` | `CONV-MULTI-014` | P1 | 产品代码缺陷：「比较优势」概念问句被 DEEP 比较规则误命中 → 扩展概念问句识别 | Batch B-final PASS v3 |
| `BUG-20261224-E80820` | `CONV-MULTI-016` | P2 | 产品代码缺陷：城市抽取含前缀「那」 → 清洗前缀 | Batch B-final PASS v3 |
| `BUG-20261224-66FAB6` | `CONV-MULTI-017` | P1 | 产品代码缺陷：普通写开场白被当作 DEEP 写作任务 → 普通文本路由 | Batch B-final PASS v3 |
| `BUG-20261224-38FE1B` | `CONV-MULTI-019` | P2 | 产品代码缺陷：股票概念问句被 stock 能力污染 → 概念识别 DIRECT | Batch B-final PASS v3 |
| `BUG-20261224-238128` | `CONV-MULTI-020` | P2 | 产品代码缺陷：城市切换前缀/纠错表达未处理 → 前缀与城市切换解析 | Batch B-final PASS v2 |
| `BUG-20261224-1C2EAE` | `CONV-LONG-004` | P1 | 产品代码缺陷：产品发布通知编辑误入 DEEP/高风险 → 普通文本编辑路由 | Batch B-final PASS v3 |
| `BUG-20261224-938578` | `CONV-ABNORMAL-008` | P1 | 产品代码缺陷 + 场景预期：模糊请求未进入 CLARIFY → NEXUS 扩展 AMBIGUOUS，场景升 v4 接受 DEEP 澄清 | Batch B-final PASS v4 |
| `BUG-20261224-33E5CC` | `CONV-TOOL-006` | P1 | 产品代码缺陷：时间正则未覆盖「现在北京时间几点」 → 扩展 fast_tool 时间匹配 | Batch A-final PASS v2 |

补充：中间重试曾产生同场景重复缺陷 `BUG-20261224-27C7BB`（INTENT-009 的 Task 创建判定），已按同场景同根因合并关闭，并关联最终 `a90ddbf3` PASS 回归。QA defect API 当前 `open=0`。

### `CONV-INTENT-009` 修复过程与保留证据

- `intent-009-retry` `afb01209`：MCP 404 后回退循环，FAIL（保留）。
- `intent-009-retry2` `46a216d7`：31 次工具调用，FAIL（保留）。
- `intent-009-retry3` `5cddb2c9`：规划 JSON 解析失败，FAIL（保留）。
- `intent-009-retry4` `852b8f3b`：规划编造工具名导致初始化失败，FAIL（保留）。
- `intent-009-retry5` `3fb51b48`：执行完成但工具调用被评估器跨来源重复计数为 39（真实 20），FAIL；该证据在新评估器 `1.3` 下只读离线重算为 PASS（见 `docs/evidence/conversation-fix/intent-009-retry5-offline-recompute.json`），原 Run 状态保留。
- `intent-009-retry6` `a90ddbf3`：最终候选 PASS v3，真实工具调用 20 次（`max_calls=20` 未放宽），终态 `needs_input` 给出可读缺口说明。

### 2 项原 BLOCKED 解除

| 场景 | 场景版本 | 受控注入证据 | 最终 Run | 结果 |
| --- | --- | --- | --- | --- |
| `CONV-ABNORMAL-005` 预算耗尽 | v4 | `scripts/fault_injection_target.sh`（默认关闭，需 `QA_ALLOW_FAULT_TARGET=1`，拒绝正式端口）启动 18087 真实 NEXUS `INTELLIGENCE_MAX_TOKENS=1`；真实浏览器触达 `budget_exhausted` | `48f2ad90`（fault-final） | PASS v4 |
| `CONV-ABNORMAL-010` 浏览器同键幂等 | v5 | QA adapter 真实浏览器二次 POST 相同 `client_request_id`，核对复用答复与消息唯一 | `7affee40`（Batch B-final） | PASS v5 |

两项注入能力均在 QA 仓库，默认关闭并有明确安全边界；未用 Mock 判 PASS。原始 BLOCKED Run 保留。

## 4. 最终候选真实浏览器复验 Run

| 批次 | Run ID | 结果 | 场景 |
| --- | --- | --- | --- |
| fix final batch A | `9f3ed4f2-d568-463e-9371-9ba6ae1db9d8` | 9 PASS / 0 FAIL | SIMPLE-005、TOOL-006、MULTI-003、MULTI-007、MULTI-010、SIMPLE-012、INTENT-002、INTENT-004、INTENT-012 |
| fix retry6 INTENT-009 | `a90ddbf3-47f4-4c90-b5dc-8a504180b54a` | 1 PASS | INTENT-009 |
| fix final batch B | `7affee40-a7c8-4afd-a601-e58bc5aa7fcc` | 9 PASS / 0 FAIL | MULTI-012、MULTI-014、MULTI-016、MULTI-017、MULTI-019、MULTI-020、LONG-004、ABNORMAL-008、ABNORMAL-010 |
| fix final fault | `48f2ad90-f6ed-4354-9672-5a087ff31e1b` | 1 PASS | ABNORMAL-005 |
| pilot regression final | `1147c607-2032-450e-b995-870d7e589fcd` | 10 PASS / 0 FAIL | 试点 10 项 |

每项证据目录：`/Users/wangchao/nexus-qa/evidence/<Run ID>/<Case ID>/`（截图、observability-step-*.json、SSE metrics、Playwright trace）。归档索引：`docs/evidence/conversation-fix/`。所有原始失败 Run 未修改。

## 5. 全量状态与指标对比

100 场景最新状态（`build_full_conversation_report`，评估器 `1.3-tool-dedupe-20261224`）：

| 指标 | 修复前 | 修复后 |
| --- | --- | --- |
| PASS / FAIL / BLOCKED / ERROR / SKIPPED | 80 / 18 / 2 / 0 / 0 | 100 / 0 / 0 / 0 / 0 |
| 总体通过率 | 80.00% | 100.00% |
| 刷新恢复率（browser_refresh） | 2/2 = 100% | 2/2 = 100% |
| SSE 断线游标续接率 | 1/1 = 100% | 1/1 = 100% |
| 恢复成功率（统一口径） | 3/3 = 100% | 3/3 = 100% |
| 简单问题正确直接回答率 | 13/15 = 86.67% | 15/15 = 100% |
| 错误进入编排比例 | 9/87 = 10.34% | 0/87 = 0% |
| 路由准确率 | 66/80 = 82.5% | 80/80 = 100% |
| 多轮上下文保持率 | 14/24 = 58.33% | 24/24 = 100% |
| 指代理解正确率 | 7/14 = 50% | 14/14 = 100% |
| 工具选择准确率 | 16/17 = 94.12% | 17/17 = 100% |
| 工具结果正确使用率 | 14/16 = 87.5% | 16/16 = 100% |
| 权限判断正确率 | 10/10 = 100% | 10/10 = 100% |
| 正常终态识别率 | 10/10 = 100% | 10/10 = 100% |
| 异常请求正确处理率 | 7/10 = 70% | 10/10 = 100% |
| 不必要模型调用比例 | 0/16 = 0% | 0/16 = 0% |

效率指标（复用已保存证据离线计算）：不必要模型调用 2/96 → 0/97（缺失观测 3 项单列）；首个正文增量延迟 p50/p95：DIRECT 983/2217 → 1276/2227 ms、TOOL 2361/2841 → 2517/3750 ms；总回答时长 ORCHESTRATE p95 10618 → 127158 ms（含 INTENT-009 长任务）；完整值见 `docs/14-conversation-full-report.md`。

离线重算：全量最新 100 项状态变化 0 项、缺失观测证据 0 项；历史 `intent-009-retry5` 在评估器 1.3 下由 FAIL 重算为 PASS，用于证明评估器去重修正。

## 6. QA 仓库修复

- `backend/app/adapters.py`：真实浏览器 SSE 断线游标续接、刷新恢复、同键幂等重试钩子与证据采集。
- `backend/app/evaluator.py`：评估器 1.3；跨来源（`task_steps`/`tool_intents`/`tool_invocations`）按 execution/task/seq/call_id 去重，修复 `max_tool_calls` 重复计数；恢复率/路径断言补全。
- `backend/app/conversation_seed_data.py`：场景版本升级（ABNORMAL-005 v4、ABNORMAL-008 v4、ABNORMAL-010 v5 等），断言与证据要求同步。
- `scripts/fault_injection_target.sh`：受控故障注入目标，默认关闭与端口安全边界。
- `backend/app/conversation_metrics.py` / `scripts/conversation_full_report.py`：保留试点原始基线，报告目标环境、阻塞解除与修复状态说明。
- `docs/14-conversation-full-report.md` 与 `docs/evidence/conversation-batches/`：最新全量报告与离线重算。

## 7. 真实 App 与网页 8000 双入口验收现状（补充任务书）

正式入口当前版本（未替换）：

- `/Applications/NEXUS Agent.app`：`CFBundleShortVersionString 0.1.0`，`CFBundleVersion 351b983`，bundle id `local.nexus.agent`，可执行文件 `Contents/MacOS/NexusAgent`，repo-path `/Users/wangchao/nexus-agent`，运行 PID 36347；日志确认加载 `http://127.0.0.1:8000/`。
- 正式网页 `http://127.0.0.1:8000`：后端 `/api/v1/health` 构建 `af61433deb86`，version `0.1.0`；前端入口 `/assets/index-B2fyndaQ.js`。
- 正式代码仓库：`/Users/wangchao/nexus-agent` `develop 351b983693f32872fd1689fd5c30258588afa9c3`（干净）。

已真实操作并留证（证据索引 `docs/evidence/conversation-fix/dual-entry/`）：

| 覆盖项 | App（/Applications/NEXUS Agent.app） | 网页 8000（真实 Chrome/Playwright） |
| --- | --- | --- |
| 直接问答 | 通过，PASS（会话 `339a5962...`，request `026aeec7...`） | 通过，PASS（会话 `83752bdc...`，DIRECT） |
| 多轮追问 | 通过（复利→利润，上下文继承） | 通过（复利→利润，DIRECT） |
| 授权工具 | 通过（北京天气 TOOL，tool_calls=1） | 通过（北京天气 TOOL，tool_calls=1） |
| 刷新恢复 | 通过（Cmd+R 后消息完整保留） | 通过（page.reload 后消息完整保留） |
| 简明失败信息 | 通过（缺失文件读取返回简明失败提示） | 通过（同上，tool_error） |
| 编排最终答案流式 | 部分：DEEP 运行建立并执行子任务，但正式旧构建验证阶段 PARTIAL/失败 | 失败：DEEP 初始化/规划失败，未能完成最终答案流式 |

结论：正式入口（旧构建 `af61433deb86`）在直接问答、多轮、工具、恢复、简明失败项通过；编排最终答案在旧构建未通过。修复候选尚未部署到真实 App/8000 后端，因此双入口验收状态为 **候选待部署批准**，不能报告双入口验收完成。候选部署与回滚方案见 `docs/evidence/conversation-fix/candidate-deployment-and-rollback-plan.md`。

## 8. 未解风险与边界

- 候选尚未合并进 `develop`、未部署到 8000 正式入口或替换正式 App；双入口正式验收须项目方批准后执行。
- 正式 8000 旧构建的 DEEP 编排失败/部分完成问题（含 unit_3 `ModelBadRequest: Messages with role 'tool' must be a response to a preceding message with 'tool_calls'`）需要用候选部署后复验确认修复。
- `CONV-INTENT-009` 的最终 PASS 终态为 `needs_input`，给出可读缺口说明而非完整报告；属于场景允许的合理缺口路径。
- MCP 远程服务曾出现会话 404 导致工具失败（已保留原始 Run）；生产部署后需关注 MCP 连接稳定性。
- Linux 实机验证仍暂缓/未验证；未配置模型质量评分器；QA 只读观测接口仅存在于集成分支 `7a3d9c3`，不进入生产修复分支。
