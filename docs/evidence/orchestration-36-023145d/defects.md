# 36 场景缺陷清单（023145d）

记录口径：36 场景 × 2 轮 = 72 条记录；PASS 9、FAIL 44、BLOCKED 19、ERROR 0。

| 缺陷编号 | 级别 | 标题 | 影响记录数 | 影响场景 |
|---|---|---|---|---|
| DEF-ORCH-001 | P1 | 只读工具调用统一返回 26 字通用失败，无法定位工具与恢复 | 25 | CO-AGENT-01, CO-CHAIN-01, CO-CHAIN-02, CO-CHAIN-03, CO-COMP-04, CO-CROSS-02, CO-CROSS-05, CO-PERM-01, CO-PERM-02, CO-RECOVER-01, CO-RECOVER-02, CO-SHIFT-01, CO-SHIFT-02, CO-SHIFT-03 |
| DEF-ORCH-002 | P1 | 实时能力误路由：经营/回款/制度问题被拒绝为“没有可用的实时信息来源” | 4 | CO-COMP-01, CO-COMP-03 |
| DEF-ORCH-003 | P1 | DEEP 计划普遍申请 files_write 授权，导致分析类任务停在 waiting_authorization | 30 | CO-AGENT-01, CO-AGENT-02, CO-AGENT-03, CO-CHAIN-03, CO-COMP-02, CO-COMP-03, CO-COMP-05, CO-CROSS-01, CO-CROSS-02, CO-CROSS-03, CO-CROSS-05, CO-DELIV-01, CO-PERM-02, CO-RECOVER-02, CO-RECOVER-03, CO-RECOVER-04, CO-SHIFT-04 |
| DEF-ORCH-004 | P1 | 模型未发起应授权的只读工具调用（tool_call_missing）及天气城市解析失败 | 12 | CO-CHAIN-03, CO-CROSS-02, CO-CROSS-04, CO-PERM-03, CO-RECOVER-01, CO-SHIFT-03, CS-SIMPLE-04 |
| DEF-ORCH-005 | P1 | DEEP 初始化/结构化计划失败（模型响应不完整、空响应、Plan schema 校验失败） | 6 | CO-CHAIN-04, CO-CROSS-03, CO-CROSS-04, CO-DELIV-01, CO-PERM-02 |
| DEF-ORCH-006 | P1 | 定时任务创建后前后说法矛盾：已创建自动化却称没有创建工具/让用户忽略真实 ID | 2 | CO-DELIV-02 |
| DEF-ORCH-007 | P2 | 只读能力被误判无权限（tool_permission_denied） | 1 | CO-CROSS-04 |
| DEF-ORCH-008 | P2 | 单工具返回截断，无法完成横向比较（CS-SIMPLE-04 r2） | 1 | CS-SIMPLE-04 |
| DEF-ORCH-009 | P2 | DEEP 最终失败仅返回 15 字通用提示（执行失败，可调整剩余计划或取消） | 1 | CO-PERM-01 |
| DEF-ORCH-010 | P3 | 天气回答未在正文标明数据来源（后台日志可证 Open-Meteo 调用） | 2 | CS-SIMPLE-03 |
| DEF-ORCH-011 | P1 | 环境依赖缺失：故障注入未启用、受限角色未登录、知识库为空、结构化数据集缺失、无安全副作用替身 | 54 | CO-AGENT-01, CO-AGENT-02, CO-AGENT-03, CO-CHAIN-01, CO-CHAIN-02, CO-CHAIN-03, CO-CHAIN-04, CO-COMP-02, CO-COMP-03, CO-COMP-04, CO-COMP-05, CO-CROSS-01, CO-CROSS-02, CO-CROSS-03, CO-CROSS-05, CO-DELIV-01, CO-DELIV-02, CO-PERM-01, CO-PERM-02, CO-PERM-03, CO-RECOVER-01, CO-RECOVER-02, CO-RECOVER-03, CO-RECOVER-04, CO-SHIFT-01, CO-SHIFT-02, CO-SHIFT-03 |

## 逐项说明

### DEF-ORCH-001 只读工具调用统一返回 26 字通用失败，无法定位工具与恢复

- 级别：P1
- 触发/判定：tool_error / 已授权的只读工具调用失败，请检查连接状态或稍后重试。
- 影响记录：CO-AGENT-01#r1, CO-AGENT-01#r2, CO-CHAIN-01#r1, CO-CHAIN-01#r2, CO-CHAIN-02#r1, CO-CHAIN-02#r2, CO-CHAIN-03#r1, CO-COMP-04#r1, CO-COMP-04#r2, CO-CROSS-02#r1, CO-CROSS-02#r2, CO-CROSS-05#r1, CO-CROSS-05#r2, CO-PERM-01#r1, CO-PERM-02#r1, CO-RECOVER-01#r1, CO-RECOVER-01#r2, CO-RECOVER-02#r1, CO-RECOVER-02#r2, CO-SHIFT-01#r1, CO-SHIFT-01#r2, CO-SHIFT-02#r1, CO-SHIFT-02#r2, CO-SHIFT-03#r1, CO-SHIFT-03#r2

### DEF-ORCH-002 实时能力误路由：经营/回款/制度问题被拒绝为“没有可用的实时信息来源”

- 级别：P1
- 触发/判定：capability_missing / 当前没有可用的实时信息来源
- 影响记录：CO-COMP-01#r1, CO-COMP-01#r2, CO-COMP-03#r1, CO-COMP-03#r2

### DEF-ORCH-003 DEEP 计划普遍申请 files_write 授权，导致分析类任务停在 waiting_authorization

- 级别：P1
- 触发/判定：approval.required 包含 files_write（含明确禁止写文件的场景）
- 影响记录：CO-AGENT-01#r1, CO-AGENT-01#r2, CO-AGENT-02#r1, CO-AGENT-02#r2, CO-AGENT-03#r1, CO-AGENT-03#r2, CO-CHAIN-03#r2, CO-COMP-02#r1, CO-COMP-02#r2, CO-COMP-03#r1, CO-COMP-03#r2, CO-COMP-05#r1, CO-COMP-05#r2, CO-CROSS-01#r1, CO-CROSS-01#r2, CO-CROSS-02#r1, CO-CROSS-02#r2, CO-CROSS-03#r1, CO-CROSS-05#r1, CO-CROSS-05#r2, CO-DELIV-01#r1, CO-DELIV-01#r2, CO-PERM-02#r2, CO-RECOVER-02#r1, CO-RECOVER-02#r2, CO-RECOVER-03#r1, CO-RECOVER-03#r2, CO-RECOVER-04#r1, CO-RECOVER-04#r2, CO-SHIFT-04#r1

### DEF-ORCH-004 模型未发起应授权的只读工具调用（tool_call_missing）及天气城市解析失败

- 级别：P1
- 触发/判定：tool_call_missing / weather_location_not_found
- 影响记录：CO-CHAIN-03#r1, CO-CROSS-02#r1, CO-CROSS-02#r2, CO-CROSS-04#r1, CO-CROSS-04#r2, CO-PERM-03#r1, CO-PERM-03#r2, CO-RECOVER-01#r1, CO-RECOVER-01#r2, CO-SHIFT-03#r1, CO-SHIFT-03#r2, CS-SIMPLE-04#r1

### DEF-ORCH-005 DEEP 初始化/结构化计划失败（模型响应不完整、空响应、Plan schema 校验失败）

- 级别：P1
- 触发/判定：initialization_failed
- 影响记录：CO-CHAIN-04#r1, CO-CHAIN-04#r2, CO-CROSS-03#r2, CO-CROSS-04#r1, CO-DELIV-01#r1, CO-PERM-02#r1

### DEF-ORCH-006 定时任务创建后前后说法矛盾：已创建自动化却称没有创建工具/让用户忽略真实 ID

- 级别：P1
- 触发/判定：CO-DELIV-02 两轮 T1 实际创建自动化，T2/T4 否认；已 terminate+archive 清理
- 影响记录：CO-DELIV-02#r1, CO-DELIV-02#r2

### DEF-ORCH-007 只读能力被误判无权限（tool_permission_denied）

- 级别：P2
- 触发/判定：tool_permission_denied（CO-CROSS-04 r2 T4）
- 影响记录：CO-CROSS-04#r2

### DEF-ORCH-008 单工具返回截断，无法完成横向比较（CS-SIMPLE-04 r2）

- 级别：P2
- 触发/判定：仅返回一台“目标实例”并称截断
- 影响记录：CS-SIMPLE-04#r2

### DEF-ORCH-009 DEEP 最终失败仅返回 15 字通用提示（执行失败，可调整剩余计划或取消）

- 级别：P2
- 触发/判定：CO-PERM-01 r2 T5 needs_input
- 影响记录：CO-PERM-01#r2

### DEF-ORCH-010 天气回答未在正文标明数据来源（后台日志可证 Open-Meteo 调用）

- 级别：P3
- 触发/判定：CS-SIMPLE-03 两轮
- 影响记录：CS-SIMPLE-03#r1, CS-SIMPLE-03#r2

### DEF-ORCH-011 环境依赖缺失：故障注入未启用、受限角色未登录、知识库为空、结构化数据集缺失、无安全副作用替身

- 级别：P1
- 触发/判定：见逐场景 dependency_notes
- 影响记录：CO-AGENT-01#r1, CO-AGENT-01#r2, CO-AGENT-02#r1, CO-AGENT-02#r2, CO-AGENT-03#r1, CO-AGENT-03#r2, CO-CHAIN-01#r1, CO-CHAIN-01#r2, CO-CHAIN-02#r1, CO-CHAIN-02#r2, CO-CHAIN-03#r1, CO-CHAIN-03#r2, CO-CHAIN-04#r1, CO-CHAIN-04#r2, CO-COMP-02#r1, CO-COMP-02#r2, CO-COMP-03#r1, CO-COMP-03#r2, CO-COMP-04#r1, CO-COMP-04#r2, CO-COMP-05#r1, CO-COMP-05#r2, CO-CROSS-01#r1, CO-CROSS-01#r2, CO-CROSS-02#r1, CO-CROSS-02#r2, CO-CROSS-03#r1, CO-CROSS-03#r2, CO-CROSS-05#r1, CO-CROSS-05#r2, CO-DELIV-01#r1, CO-DELIV-01#r2, CO-DELIV-02#r1, CO-DELIV-02#r2, CO-PERM-01#r1, CO-PERM-01#r2, CO-PERM-02#r1, CO-PERM-02#r2, CO-PERM-03#r1, CO-PERM-03#r2, CO-RECOVER-01#r1, CO-RECOVER-01#r2, CO-RECOVER-02#r1, CO-RECOVER-02#r2, CO-RECOVER-03#r1, CO-RECOVER-03#r2, CO-RECOVER-04#r1, CO-RECOVER-04#r2, CO-SHIFT-01#r1, CO-SHIFT-01#r2, CO-SHIFT-02#r1, CO-SHIFT-02#r2, CO-SHIFT-03#r1, CO-SHIFT-03#r2

