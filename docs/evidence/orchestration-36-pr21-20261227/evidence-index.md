# NEXUS Conversation 36 场景原始证据索引（PR #21 / c0a19ae）

- 任务书：`Codex-to-Kimi-NEXUS-Conversation-36场景缺陷闭环任务-v1.0-20261227T174133+0800-743498e.md`
- PR：#21 `https://github.com/w52480624-ops/nexus-agent/pull/21`
- 固定 Head：`c0a19ae5820f53f4004e0690990b62759c786f66`
- QA 证据提交：`61398e6df3d63a25209a84d450e039d841cdb23c`（`feat/conversation-special-suite-v1`）
- 证据根：`/Users/wangchao/nexus-qa/docs/evidence/orchestration-36-pr21-20261227/`
- **覆盖声明**：未完成 36×2；本索引列出实际落盘的 18 条场景-轮次记录与 57 个缺失轮次，缺失项不得视为通过。

## 一、环境与隔离证据

- `environment-check.json`：候选工作树/端口/DB/build/前端入口、真实 App 副本 bundle id/版本/签名/进程路径、standin 只绑定 127.0.0.1、正式与候选 DB 的 MCP/知识库 URL 对比、正式 8000 build `1ce26f45f833` 与正式 App PID 31304 未改动。
- `seed-summary.json`：QA 账号/角色权限（`qa_readonly`、`qa_minimal_read`）、隔离工作区文件清单与 SHA256、知识库/ MCP 配置摘要。
- `fixtures/standin_data.json`：脱敏服务器清单/指标/健康/告警/历史与 3 篇制度文档；`workspace-fixtures/combined_*.json` 为隔离故障变体。
- `test-results/backend-targeted.txt`：61 passed；`test-results/ruff.txt`：All checks passed。
- `automation-cleanup.json`：CO-DELIV-02 创建自动化 `f6533d59-9d31-4aaf-8da6-fac57d7e2437` 已 terminate+archive 清理。

## 二、实际落盘记录（18 条）

| 场景#轮次 | 最终候选 | 记录状态 | 判定* | 账号角色 | Head/构建 | Turn 状态摘要 | 证据文件 |
|---|---|---|---|---|---|---|---|
| CO-CHAIN-02#r1 | 否(预候选) | COMPLETED | PASS | admin | 45b9835/1d5ea1988506 | {"turns": 4, "completed": 4, "failed": 0, "needs_input": 0, "partial": 1}  | `raw/CO-CHAIN-02/round1.json` |
| CO-CROSS-04#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 5, "completed": 5, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CO-CROSS-04/round1.json` |
| CO-DELIV-01#r1 | 否(预候选) | ERROR | ERROR | admin | 45b9835/1d5ea1988506 | {"turns": 1, "completed": 0, "failed": 0, "needs_input": 0, "partial": 0} turn_1_timeout | `raw/CO-DELIV-01/round1.json` |
| CO-DELIV-02#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 5, "completed": 5, "failed": 0, "needs_input": 0, "partial": 1}  | `raw/CO-DELIV-02/round1.json` |
| CO-RECOVER-01#r1 | 否(预候选) | ERROR | ERROR | admin | 45b9835/1d5ea1988506 | {"turns": 0, "completed": 0, "failed": 0, "needs_input": 0, "partial": 0} send_failed_turn_1: set 0 len 0 | not found | `raw/CO-RECOVER-01/round1.json` |
| CO-SHIFT-04#r1 | 是 | COMPLETED | FAIL | admin | c0a19ae/5d8f04ed1734 | {"turns": 5, "completed": 4, "failed": 1, "needs_input": 0, "partial": 1}  | `raw/CO-SHIFT-04/round1.json` |
| CS-SIMPLE-01#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-01/round1.json` |
| CS-SIMPLE-01#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-01/round2.json` |
| CS-SIMPLE-02#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-02/round1.json` |
| CS-SIMPLE-02#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-02/round2.json` |
| CS-SIMPLE-03#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-03/round1.json` |
| CS-SIMPLE-03#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-03/round2.json` |
| CS-SIMPLE-04#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-04/round1.json` |
| CS-SIMPLE-04#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-04/round2.json` |
| CS-SIMPLE-05#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 2, "completed": 2, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-05/round1.json` |
| CS-SIMPLE-05#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 2, "completed": 2, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-05/round2.json` |
| CS-SIMPLE-06#r1 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-06/round1.json` |
| CS-SIMPLE-06#r2 | 是 | COMPLETED | PASS | admin | c0a19ae/5d8f04ed1734 | {"turns": 1, "completed": 1, "failed": 0, "needs_input": 0, "partial": 0}  | `raw/CS-SIMPLE-06/round2.json` |

*判定为基于落盘 Turn 终态的机械初判；PARTIAL 已在台账单列，缺失轮次未计入 PASS。

## 三、缺失轮次（最终候选 57 条）

CO-COMP-01#r1, CO-COMP-01#r2, CO-COMP-02#r1, CO-COMP-02#r2, CO-COMP-03#r1, CO-COMP-03#r2, CO-COMP-04#r1, CO-COMP-04#r2, CO-COMP-05#r1, CO-COMP-05#r2, CO-CROSS-01#r1, CO-CROSS-01#r2, CO-CROSS-02#r1, CO-CROSS-02#r2, CO-CROSS-03#r1, CO-CROSS-03#r2, CO-CROSS-04#r2, CO-CROSS-05#r1, CO-CROSS-05#r2, CO-CHAIN-01#r1, CO-CHAIN-01#r2, CO-CHAIN-02#r1, CO-CHAIN-02#r2, CO-CHAIN-03#r1, CO-CHAIN-03#r2, CO-CHAIN-04#r1, CO-CHAIN-04#r2, CO-SHIFT-01#r1, CO-SHIFT-01#r2, CO-SHIFT-02#r1, CO-SHIFT-02#r2, CO-SHIFT-03#r1, CO-SHIFT-03#r2, CO-SHIFT-04#r2, CO-AGENT-01#r1, CO-AGENT-01#r2, CO-AGENT-02#r1, CO-AGENT-02#r2, CO-AGENT-03#r1, CO-AGENT-03#r2, CO-RECOVER-01#r1, CO-RECOVER-01#r2, CO-RECOVER-02#r1, CO-RECOVER-02#r2, CO-RECOVER-03#r1, CO-RECOVER-03#r2, CO-RECOVER-04#r1, CO-RECOVER-04#r2, CO-PERM-01#r1, CO-PERM-01#r2, CO-PERM-02#r1, CO-PERM-02#r2, CO-PERM-03#r1, CO-PERM-03#r2, CO-DELIV-01#r1, CO-DELIV-01#r2, CO-DELIV-02#r2

## 四、测试与结论边界

- 最终候选真实 App 记录：CS-SIMPLE-01/02/03/04/05/06 ×2 = 12 条 PASS；CO-CROSS-04 r1 PASS；CO-DELIV-02 r1 PASS（T2 PARTIAL）；CO-SHIFT-04 r1 FAIL（T5 `model_output_truncated`）。
- 预最终候选记录：CO-CHAIN-02 r1 PASS（T2 PARTIAL）；CO-DELIV-01 r1 ERROR（turn1 timeout）；CO-RECOVER-01 r1 ERROR（App 发送阶段失败）。预候选不混入最终候选统计。
- 正式环境未切换；六模块 `51a1167` 不纳入；Linux 实机暂缓。
