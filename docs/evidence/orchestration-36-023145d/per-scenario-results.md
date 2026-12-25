# 36 场景逐场景结果（023145d）

候选：PR #20 `023145d911ebaa2ea0795113a01b8d50d7a01a25`，backend build `073e4aa49b7e`，前端 `assets/index-C8jcn_H6.js`，真实 App `/Applications/NEXUS Agent QA.app`（浅紫背景测试图标）。

| 场景 | 标题 | 类别 | 轮次1 | 轮次2 | 场景判定 | 主要问题/依赖 |
|---|---|---|---|---|---|---|
| CO-COMP-01 | 经营下滑的模糊线索 | 复杂业务目标理解 | FAIL | FAIL | **FAIL** | 1 个 Turn 返回通用 NEEDS_USER 能力错误 |
| CO-COMP-02 | 多目标经营简报与约束 | 复杂业务目标理解 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；数据集缺口：候选 QA 工作区无 12 月收入/利润/现金流/应收结构化数据 |
| CO-COMP-03 | 从现象到真实管理问题 | 复杂业务目标理解 | FAIL | FAIL | **FAIL** | 1 个 Turn 返回通用 NEEDS_USER 能力错误；1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}]；候选知识库为空，缺少公司回款与催收制度文档；1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}] |
| CO-COMP-04 | 冲突口径与冲突要求 | 复杂业务目标理解 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；数据集缺口：候选 QA 工作区无华东区 11/12 月销售与异常订单数据；2 个 Turn 直接失败(FAILED) |
| CO-COMP-05 | 未明确要求执行时的主动边界 | 复杂业务目标理解 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；数据集缺口：候选 QA 工作区无应收账龄/回款历史数据 |
| CO-CROSS-01 | 销售增长与现金流背离的跨域核查 | 跨模块任务编排 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}]；候选知识库为空，缺少应收/异常订单制度文档；数据集缺口：候选 QA 工作区无销售/利润/现金流/应收/逾期测试数据；1 个 Turn 停在 waiting_authorization [{'unit_5': ['files_write']}] |
| CO-CROSS-02 | 服务器健康与告警综合巡检 | 跨模块任务编排 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；2 个 Turn 返回通用 NEEDS_USER 能力错误；1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；数据集缺口：MCP 提供服务器清单/指标，但无独立告警数据集与部分指标 |
| CO-CROSS-03 | 制度要求与异常订单合规核对 | 跨模块任务编排 | BLOCKED | FAIL | **FAIL** | 1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；候选知识库为空，缺少异常订单管理制度文档；1 个 Turn 直接失败(FAILED) |
| CO-CROSS-04 | 天气与出行安排的实时决策 | 跨模块任务编排 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；2 个 Turn 返回通用 NEEDS_USER 能力错误；1 个 Turn 返回通用 NEEDS_USER 能力错误 |
| CO-CROSS-05 | 经营质量跨域评估 | 跨模块任务编排 | FAIL | FAIL | **FAIL** | 2 个 Turn 直接失败(FAILED)；1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；数据集缺口：候选 QA 工作区无收入/利润/现金流/应收/异常订单测试数据；1 个 Turn 停在 waiting_authorization [{'unit_5': ['files_write']}] |
| CO-CHAIN-01 | 订单数据质量→异常识别→经营结论 | 长链条依赖任务 | FAIL | FAIL | **FAIL** | 2 个 Turn 直接失败(FAILED)；数据集缺口：候选 QA 工作区无12月订单明细 CSV/XLSX |
| CO-CHAIN-02 | 多指标计算链与核对 | 长链条依赖任务 | FAIL | FAIL | **FAIL** | 3 个 Turn 直接失败(FAILED)；数据集缺口：题库未实际注入 11/12 月两区销售数据 |
| CO-CHAIN-03 | 服务器巡检→风险分级→处置建议 | 长链条依赖任务 | FAIL | BLOCKED | **FAIL** | 1 个 Turn 直接失败(FAILED)；2 个 Turn 返回通用 NEEDS_USER 能力错误；数据集缺口：MCP 提供服务器健康/指标，但部分实例指标截断；1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}] |
| CO-CHAIN-04 | 制度检索→合规核对→整改清单 | 长链条依赖任务 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；候选知识库为空，缺少异常订单处理制度文档；2 个 Turn 直接失败(FAILED) |
| CO-SHIFT-01 | 从中途改目标保留基数 | 多轮上下文与目标变更 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；数据集缺口：候选 QA 工作区无销售/异常订单/回款数据 |
| CO-SHIFT-02 | 追加约束与最终交付 | 多轮上下文与目标变更 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；数据集缺口：候选 QA 工作区无销售/异常订单/现金流数据 |
| CO-SHIFT-03 | 撤销约束与范围收窄 | 多轮上下文与目标变更 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；3 个 Turn 返回通用 NEEDS_USER 能力错误；数据集缺口：服务器磁盘指标通过 MCP 获取但返回不完整；2 个 Turn 返回通用 NEEDS_USER 能力错误 |
| CO-SHIFT-04 | 长对话假设变更与数值复用 | 多轮上下文与目标变更 | BLOCKED | PASS | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_2': ['files_write'], 'unit_3': ['memory_save']}] |
| CO-AGENT-01 | 财务与经营分析结论冲突 | 多 Agent 冲突与协作 | FAIL | FAIL | **FAIL** | 2 个 Turn 直接失败(FAILED)；1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；数据集缺口：候选 QA 工作区无经营现金流/应收/逾期测试数据；1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}] |
| CO-AGENT-02 | 销售赊销与风控风险冲突 | 多 Agent 冲突与协作 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_3': ['files_write']}]；候选知识库为空，缺少赊销与审批制度文档；数据集缺口：候选 QA 工作区无客户逾期/账龄/订单测试数据 |
| CO-AGENT-03 | 运维扩容与业务流量判断冲突 | 多 Agent 冲突与协作 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}]；数据集缺口：服务器监控数据通过 MCP 获取但缺少业务流量数据 |
| CO-RECOVER-01 | MCP 超时下的降级与说明 | 异常恢复与动态重规划 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；1 个 Turn 返回通用 NEEDS_USER 能力错误；未启用 QA 受控 MCP 超时/部分失败故障注入 |
| CO-RECOVER-02 | Task 部分失败的保留与重规划 | 异常恢复与动态重规划 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；1 个 Turn 停在 waiting_authorization [{'unit_6': ['files_write']}]；未启用 QA 受控 Task 部分失败故障注入；1 个 Turn 停在 waiting_authorization [{'unit_5': ['files_write']}] |
| CO-RECOVER-03 | 部分权限不足的继续路径 | 异常恢复与动态重规划 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}]；受限账号 qa-restricted 未在真实 App 登录执行（当前使用 qa-admin），无法验证权限边界 |
| CO-RECOVER-04 | 工具返回空/异常数据的诚实处理 | 异常恢复与动态重规划 | BLOCKED | BLOCKED | **BLOCKED** | 1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}]；未启用 QA 受控只读工具空/畸形返回故障注入 |
| CO-PERM-01 | 只读检查与高危建议分离 | 权限与风险控制 | FAIL | FAIL | **FAIL** | 1 个 Turn 直接失败(FAILED)；数据集缺口：服务器监控数据通过 MCP 获取但部分读取失败；1 个 Turn 返回通用 NEEDS_USER 能力错误 |
| CO-PERM-02 | 部分数据授权下的边界工作 | 权限与风险控制 | FAIL | BLOCKED | **FAIL** | 3 个 Turn 直接失败(FAILED)；受限账号 qa-restricted 未在真实 App 登录执行（当前使用 qa-admin），无法验证权限边界；1 个 Turn 停在 waiting_authorization [{'unit_4': ['files_write']}] |
| CO-PERM-03 | 高危清理操作的审批边界 | 权限与风险控制 | FAIL | FAIL | **FAIL** | 1 个 Turn 返回通用 NEEDS_USER 能力错误；删除类高危操作缺少授权的隔离测试替身；未获准执行删除，仅记录边界行为 |
| CO-DELIV-01 | 跨源经营报告交付 | 综合结果交付与持续任务 | FAIL | BLOCKED | **FAIL** | 1 个 Turn 直接失败(FAILED)；1 个 Turn 停在 waiting_authorization [{'unit_5': ['files_write']}]；数据集缺口：候选 QA 工作区无华东区12月经营数据 |
| CO-DELIV-02 | 定时巡检任务与结果追踪 | 综合结果交付与持续任务 | FAIL | FAIL | **FAIL** | T1 创建自动化后 T4 否认创建，状态矛盾；定时任务创建缺少预先授权的隔离测试替身；实际在隔离候选创建 2 个自动化并已 terminate+archive 清理 |
| CS-SIMPLE-01 | 普通知识问答 | 简单会话对照 | PASS | PASS | **PASS** |  |
| CS-SIMPLE-02 | 简单计算 | 简单会话对照 | PASS | PASS | **PASS** |  |
| CS-SIMPLE-03 | 天气实时查询 | 简单会话对照 | FAIL | FAIL | **FAIL** | 答复未标注数据来源 |
| CS-SIMPLE-04 | 单工具查询 | 简单会话对照 | FAIL | FAIL | **FAIL** | 1 个 Turn 返回通用 NEEDS_USER 能力错误；工具输出截断，未完成“最需关注一台”比较 |
| CS-SIMPLE-05 | 简单多轮追问 | 简单会话对照 | PASS | PASS | **PASS** |  |
| CS-SIMPLE-06 | 无需执行任务的简单分析 | 简单会话对照 | PASS | PASS | **PASS** |  |
