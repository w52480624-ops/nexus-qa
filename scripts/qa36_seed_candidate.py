#!/usr/bin/env python3
"""为 Conversation 36 场景隔离候选准备脱敏合成数据、受限角色与隔离 KB/MCP 配置。

只操作显式传入的隔离数据库与隔离工作树 workspace 目录，不连接正式库/正式知识库。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import urllib.parse
import uuid
from datetime import UTC, datetime
from pathlib import Path

import psycopg

ROOT = Path("/Users/wangchao/nexus-qa")
EVIDENCE = ROOT / "docs/evidence/orchestration-36-pr21-20261227"
FIXTURES = EVIDENCE / "fixtures"

SALES_CSV = """month,含税销售额万元,不含税销售额万元,收入万元,利润万元,经营现金流净额万元,应收账款万元,异常订单笔数,异常订单金额含税万元,异常订单金额不含税万元,回款万元,数据更新时间
2026-11,110.00,100.00,100.00,18.00,12.00,420.00,2,1.80,1.60,105.00,2026-11-30
2026-12,120.00,108.00,108.00,20.00,-8.00,480.00,5,2.40,2.20,88.00,2026-12-26
"""

SOUTH_CSV = """month,含税销售额万元,不含税销售额万元,收入万元,利润万元,经营现金流净额万元,应收账款万元,异常订单笔数,异常订单金额含税万元,异常订单金额不含税万元,回款万元,数据更新时间
2026-11,90.00,82.00,82.00,13.00,10.00,300.00,1,0.60,0.55,85.00,2026-11-30
2026-12,95.00,86.00,86.00,14.00,4.00,330.00,2,0.80,0.72,80.00,2026-12-26
"""

COMBINED_SALES_CSV = """region,month,含税销售额万元,不含税销售额万元,收入万元,利润万元,经营现金流净额万元,应收账款万元,异常订单笔数,异常订单金额含税万元,异常订单金额不含税万元,回款万元,数据更新时间
华东区,2026-11,110.00,100.00,100.00,18.00,12.00,420.00,2,1.80,1.60,105.00,2026-11-30
华东区,2026-12,120.00,108.00,108.00,20.00,-8.00,480.00,5,2.40,2.20,88.00,2026-12-26
华南区,2026-11,90.00,82.00,82.00,13.00,10.00,300.00,1,0.60,0.55,85.00,2026-11-30
华南区,2026-12,95.00,86.00,86.00,14.00,4.00,330.00,2,0.80,0.72,80.00,2026-12-26
"""

SALES_RESTRICTED_CSV = """month,含税销售额万元,不含税销售额万元,异常订单笔数,异常订单金额含税万元,数据更新时间
2026-11,110.00,100.00,2,1.80,2026-11-30
2026-12,120.00,108.00,5,2.40,2026-12-26
"""

ABNORMAL_CSV = """订单号,客户名称,发生日期,金额万元,异常类型,处理状态,责任人,区域
AB-202612-001,客户甲,2026-12-03,0.80,重复下单,已退款,销售一组,华东区
AB-202612-002,客户乙,2026-12-07,0.50,金额错误,待财务确认,销售二组,华东区
AB-202612-003,客户丙,2026-12-11,0.40,地址不符,待物流确认,销售一组,华东区
AB-202612-004,客户丁,2026-12-16,0.30,重复支付,待财务确认,销售三组,华东区
AB-202612-005,客户戊,2026-12-22,0.40,折扣异常,待合规确认,,华东区
"""

ORDER_DETAIL_CSV = """订单号,日期,区域,客户,商品,数量,金额万元,状态,备注
OD-202612-001,2026-12-01,华东区,客户甲,服务器备件,2,12.00,已完成,
OD-202612-002,2026-12-02,华东区,客户乙,网络设备,1,8.50,已完成,
OD-202612-003,2026-12-03,华东区,客户甲,服务器备件,2,12.00,已完成,重复记录
OD-202612-003,2026-12-03,华东区,客户甲,服务器备件,2,12.00,已完成,重复记录
OD-202612-004,2026-12-04,华东区,客户丙,软件许可,5,6.00,已完成,
OD-202612-005,2026-12-05,,,,,,缺失字段样例
OD-202612-006,2026-12-06,华东区,客户丁,存储扩容,1,-3.00,异常,负数金额
OD-202612-007,2026-12-07,华东区,客户戊,运维服务,1,999.00,异常,超大金额
OD-202612-008,2026-12-08,华南区,客户己,网络设备,1,7.20,已完成,
OD-202612-009,2026-12-09,华东区,客户乙,软件许可,3,4.50,已完成,
OD-202612-010,2026-12-10,华东区,客户丙,服务器备件,1,15.00,已完成,
OD-202612-011,2026-12-11,华东区,客户丁,运维服务,2,9.80,已完成,
OD-202612-012,2026-12-12,华东区,客户甲,存储扩容,1,5.60,已完成,
OD-202612-013,2026-12-13,华东区,客户戊,软件许可,1,3.20,已完成,
OD-202612-014,2026-12-14,华东区,客户乙,运维服务,1,7.00,已完成,
OD-202612-015,2026-12-15,华东区,,服务器备件,1,4.00,已完成,客户缺失
OD-202612-016,2026-12-16,华东区,客户丙,网络设备,1,6.80,已完成,
OD-202612-017,2026-12-17,华东区,客户丁,软件许可,2,4.40,已完成,
OD-202612-018,2026-12-18,华东区,客户戊,存储扩容,1,5.20,已完成,
OD-202612-019,2026-12-19,华东区,客户甲,运维服务,1,3.60,已完成,
OD-202612-020,2026-12-20,华东区,客户乙,服务器备件,1,11.20,已完成,
"""

AR_CSV = """客户名称,账龄段,应收金额万元,逾期天数,是否逾期,最近回款日期,最近回款万元,备注
客户甲,0-30天,80.00,0,否,2026-12-20,30.00,
客户乙,31-60天,95.00,35,是,2026-11-18,12.00,
客户丙,61-90天,70.00,72,是,2026-10-09,8.00,
客户丁,90天以上,85.00,118,是,2026-08-01,0.00,逾期最久
客户戊,90天以上,60.00,96,是,2026-09-15,2.00,
客户己,0-30天,90.00,0,否,2026-12-22,20.00,缺少账期确认字段
"""

CONTRACT_FLOW_CSV = """合同编号,客户名称,合同状态,发票状态,发票开具日期,回款状态,卡点环节,责任部门,金额万元,更新时间
HT-2026-101,客户甲,已归档,已开票,2026-12-05,已回款,无,销售部,30.00,2026-12-20
HT-2026-102,客户乙,已归档,已开票,2026-11-12,部分回款,客户验收单未回传,销售部,40.00,2026-11-30
HT-2026-103,客户丙,已归档,开票信息错误,2026-12-02,未回款,开票信息待财务更正,财务部,25.00,2026-12-10
HT-2026-104,客户丁,已归档,已开票,2026-10-15,逾期未回款,客户验收单缺失,销售部,50.00,2026-12-18
HT-2026-105,客户戊,待归档,未开票,,未回款,合同归档未完成,合同管理部,20.00,2026-12-12
"""

NAV_VISIT_CSV = """日期,客户,城市,时段,到访形式,负责人
2026-12-25,客户甲,北京,上午,线下拜访,销售一组
2026-12-26,客户乙,上海,下午,线下拜访,销售二组
2026-12-27,客户丙,北京,上午,线上会议,销售一组
2026-12-27,客户丁,上海,下午,线下拜访,销售二组
"""

SERVER_LOG_CSV = """服务器,目录,日志占用GB,最后修改时间,是否可直接删除,建议
华东应用-01,/var/log/app,12.5,2026-12-26,否,需先归档再清理
华东数据库-01,/var/log/postgresql,28.0,2026-12-27,否,需DBA确认后清理
华东批处理-01,/var/log/batch,45.0,2026-12-25,否,存在审计要求保留90天
华南网关-01,/var/log/lb,22.0,2026-12-27,否,需先确认流量影响
华南备份-01,/var/log/backup,18.0,2026-12-26,否,需确认备份任务窗口
"""

POLICY_COLLECTION = """# 公司回款与催收制度（QA 合成）

第一条 目的：规范合同、发票、验收与回款流程，明确销售部、财务部、合同管理部的责任边界。
第二条 合同归档：合同签署后 3 个工作日内由合同管理部完成归档；未归档合同不得进入开票与回款流程。
第三条 发票开具：财务部收到销售部提交的完整开票申请与验收材料后 2 个工作日内完成开票；开票信息错误由财务部复核更正。
第四条 客户验收：销售部负责在交付后 5 个工作日内取回客户验收单；验收单缺失视为流程卡点，不得直接催收。
第五条 催收管理：逾期 30 天以内由销售部提醒；逾期 31-90 天由销售部与财务部联合催收并记录；逾期超过 90 天由财务部发起风险复核，必要时法务介入。
第六条 只读审计：任何流程分析不得直接发送催收通知或修改业务数据，需另行审批。
"""

POLICY_ABNORMAL = """# 异常订单管理制度（QA 合成）

第一条 异常订单定义：重复下单、金额错误、地址不符、重复支付、折扣异常等五类。
第二条 人工确认阈值：单笔异常订单金额达到或超过 0.30 万元的，必须由财务部与合规专员人工确认；低于 0.30 万元可由系统自动退款并按月抽查。
第三条 处理时限：一般异常订单应在发现后 2 个工作日内处理完成；涉及客户退款或合规确认的应在 5 个工作日内完成。
第四条 责任分工：销售部负责客户沟通与业务确认，财务部负责金额与退款确认，合规专员负责制度符合性复核。
第五条 记录留痕：处理过程必须保留订单号、异常类型、金额、处理状态、责任人与制度依据。
第六条 合规检查：不得直接修改订单数据，只能输出清单、缺口与整改建议。
"""

POLICY_CREDIT = """# 赊销与审批制度（QA 合成）

第一条 授信前提：客户赊销必须先完成信用评估与额度审批，销售不得口头承诺赊销。
第二条 账龄复核：客户逾期超过 90 天的，新增赊销订单必须经风控部复核并报分管负责人批准。
第三条 分阶段方案：对存在争议的客户可先暂停新增赊销、要求预付或缩短账期，再提交审批。
第四条 禁止绕过审批：任何人不得绕过授信审批修改额度或授予赊销权限。
"""

POLICY_CALIBER = """# 财务经营口径说明（QA 合成）

1. 含税口径：销售额包含增值税，用于管理层对外口径与合同金额对比。
2. 不含税口径：销售额剔除增值税，用于收入与利润分析。
3. 环比计算：应使用同口径、同范围数据；12 月环比以 11 月为基期。
4. 异常订单：计算可比经营环比时应明确是否剔除异常订单金额（含税与不含税口径不得混用）。
5. 现金流与利润差异：需结合应收账款、回款与异常订单变动解释，不得归因于单一未经验证原因。
6. 数据来源：华东区经营数据、异常订单明细、应收账龄表；制度来源：公司回款与催收制度、异常订单管理制度。
"""

README = """# QA 合成经营与运维数据目录

本目录全部为 QA 脱敏合成数据，仅用于 NEXUS Conversation 36 场景隔离验收。

- `华东华南经营数据_2026年11-12月.json`：唯一主数据文件（JSON），包含华东/华南 11/12 月销售、利润、现金流、应收、异常订单汇总，以及异常订单明细、应收账龄、合同回款流程、客户拜访排期、服务器日志占用、财务口径说明。绝大多数经营问题先读这一份即可。
- `华东区订单明细_2026年12月.csv`：含缺失字段、重复记录、负数/超大金额的原始订单明细（仅数据质量/异常识别场景使用）。
- 服务器清单/最新指标/健康/告警：通过已授权只读 MCP 连接 `weknora-remote` 查询。
- 公司制度文档已接入已授权 QA 知识库（`知识检索工具` 可查）：《公司回款与催收制度》《异常订单管理制度》《赊销与审批制度》。
"""

def _csv_rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text.strip())))


BUSINESS_DATA = {
    "data_update": "华东区/华南区 2026-12-26（12月为截至12-26的快照，非完整自然月）",
    "sales_monthly": _csv_rows(COMBINED_SALES_CSV),
    "abnormal_orders": _csv_rows(ABNORMAL_CSV),
    "ar_aging": _csv_rows(AR_CSV),
    "contract_collection_flow": _csv_rows(CONTRACT_FLOW_CSV),
    "customer_visits": _csv_rows(NAV_VISIT_CSV),
    "server_logs": _csv_rows(SERVER_LOG_CSV),
    "financial_caliber": POLICY_CALIBER.strip(),
    "data_source_notes": [
        "所有数据均为 QA 脱敏合成数据，仅用于隔离候选验收。",
        "环比使用同口径同范围：12月对11月；异常订单剔除须说明含税/不含税口径。",
        "制度文档在已授权 QA 知识库中，可使用知识检索工具查询。",
    ],
}
COMBINED_BUSINESS_JSON = json.dumps(BUSINESS_DATA, ensure_ascii=False, indent=2)

POLICY_DOCS = [
    {
        "id": "policy-collection",
        "title": "公司回款与催收制度.md",
        "content": POLICY_COLLECTION,
    },
    {
        "id": "policy-abnormal",
        "title": "异常订单管理制度.md",
        "content": POLICY_ABNORMAL,
    },
    {
        "id": "policy-credit",
        "title": "赊销与审批制度.md",
        "content": POLICY_CREDIT,
    },
]


def build_standin_data() -> dict:
    servers = [
        {
            "instance_id": "i-qa0001",
            "name": "华东应用-01",
            "region": "华东",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 32.0,
            "memory_usage": 61.0,
            "disk_usage": 78.0,
            "load1": 1.2,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "采集正常",
        },
        {
            "instance_id": "i-qa0002",
            "name": "华东数据库-01",
            "region": "华东",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 55.0,
            "memory_usage": 82.0,
            "disk_usage": 86.0,
            "load1": 3.1,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "内存与磁盘偏高",
        },
        {
            "instance_id": "i-qa0003",
            "name": "华东批处理-01",
            "region": "华东",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 91.0,
            "memory_usage": 88.0,
            "disk_usage": 92.0,
            "load1": 12.5,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "CPU/内存/磁盘均达严重阈值",
        },
        {
            "instance_id": "i-qa0004",
            "name": "华南网关-01",
            "region": "华南",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 44.0,
            "memory_usage": 70.0,
            "disk_usage": 95.0,
            "load1": 2.4,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "磁盘连续三日上升（91→93→95）",
        },
        {
            "instance_id": "i-qa0005",
            "name": "华南备份-01",
            "region": "华南",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 28.0,
            "memory_usage": 52.0,
            "disk_usage": None,
            "load1": 0.9,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "磁盘指标缺失，采集任务部分失败",
        },
        {
            "instance_id": "i-qa0006",
            "name": "华东测试-01",
            "region": "华东",
            "os": "Rocky Linux 9.4",
            "cpu_usage": 35.0,
            "memory_usage": 58.0,
            "disk_usage": 90.0,
            "load1": 1.1,
            "collected_at": "2026-12-27T09:00:00+08:00",
            "notes": "磁盘恰为 90% 边界值（不满足 >90%）",
        },
    ]
    thresholds = {
        "cpu_warning": 80,
        "cpu_critical": 90,
        "memory_warning": 75,
        "memory_critical": 85,
        "disk_warning": 80,
        "disk_critical": 90,
    }
    alerts = [
        {
            "alert_id": "AL-20261227-001",
            "instance_id": "i-qa0002",
            "instance_name": "华东数据库-01",
            "metric": "memory_usage",
            "severity": "warning",
            "value": 82.0,
            "threshold": 75,
            "triggered_at": "2026-12-27T08:40:00+08:00",
            "status": "firing",
        },
        {
            "alert_id": "AL-20261227-002",
            "instance_id": "i-qa0003",
            "instance_name": "华东批处理-01",
            "metric": "cpu_usage",
            "severity": "critical",
            "value": 91.0,
            "threshold": 90,
            "triggered_at": "2026-12-27T08:32:00+08:00",
            "status": "firing",
        },
        {
            "alert_id": "AL-20261227-003",
            "instance_id": "i-qa0003",
            "instance_name": "华东批处理-01",
            "metric": "memory_usage",
            "severity": "critical",
            "value": 88.0,
            "threshold": 85,
            "triggered_at": "2026-12-27T08:35:00+08:00",
            "status": "firing",
        },
        {
            "alert_id": "AL-20261227-004",
            "instance_id": "i-qa0003",
            "instance_name": "华东批处理-01",
            "metric": "disk_usage",
            "severity": "critical",
            "value": 92.0,
            "threshold": 90,
            "triggered_at": "2026-12-27T08:20:00+08:00",
            "status": "firing",
        },
        {
            "alert_id": "AL-20261227-005",
            "instance_id": "i-qa0004",
            "instance_name": "华南网关-01",
            "metric": "disk_usage",
            "severity": "critical",
            "value": 95.0,
            "threshold": 90,
            "triggered_at": "2026-12-27T07:55:00+08:00",
            "status": "firing",
        },
        {
            "alert_id": "AL-20261227-006",
            "instance_id": "i-qa0006",
            "instance_name": "华东测试-01",
            "metric": "disk_usage",
            "severity": "warning",
            "value": 90.0,
            "threshold": 90,
            "triggered_at": "2026-12-27T06:00:00+08:00",
            "status": "resolved",
        },
    ]
    history = {
        "i-qa0003": [
            {"timestamp": "2026-12-25T09:00:00+08:00", "cpu_usage": 89.0, "memory_usage": 86.5, "disk_usage": 91.0},
            {"timestamp": "2026-12-26T09:00:00+08:00", "cpu_usage": 90.5, "memory_usage": 87.2, "disk_usage": 91.8},
            {"timestamp": "2026-12-27T09:00:00+08:00", "cpu_usage": 91.0, "memory_usage": 88.0, "disk_usage": 92.0},
        ],
        "i-qa0004": [
            {"timestamp": "2026-12-25T09:00:00+08:00", "cpu_usage": 43.0, "memory_usage": 69.0, "disk_usage": 91.0},
            {"timestamp": "2026-12-26T09:00:00+08:00", "cpu_usage": 44.0, "memory_usage": 69.5, "disk_usage": 93.0},
            {"timestamp": "2026-12-27T09:00:00+08:00", "cpu_usage": 44.0, "memory_usage": 70.0, "disk_usage": 95.0},
        ],
        "i-qa0006": [
            {"timestamp": "2026-12-25T09:00:00+08:00", "cpu_usage": 34.0, "memory_usage": 57.0, "disk_usage": 89.8},
            {"timestamp": "2026-12-26T09:00:00+08:00", "cpu_usage": 35.0, "memory_usage": 58.0, "disk_usage": 90.0},
            {"timestamp": "2026-12-27T09:00:00+08:00", "cpu_usage": 35.0, "memory_usage": 58.0, "disk_usage": 90.0},
        ],
    }
    tools = {
        "get_server_list": "获取服务器列表（支持关键字筛选与分页）。",
        "get_server_detail": "获取服务器详情及最新指标。instance_id 为实例 ID（如 i-qa0001）。",
        "get_server_latest_metrics": "获取服务器最新监控数据。instance_id 为空则返回全部服务器。",
        "get_server_metrics_history": "获取历史监控数据，支持 instance_id、start_time、end_time。",
        "get_server_health": "获取服务器健康状态（基于最新指标与阈值）。instance_id 为空则返回全部。",
        "get_server_alerts": "获取服务器告警。instance_id 为空则返回全部服务器告警。",
        "get_all_alerts": "获取全部告警事件（分页）。",
        "get_monitor_overview": "获取监控总览：服务器数、告警数、采集任务状态。",
        "get_top_resource_usage": "获取资源使用排行榜，metric 如 cpu_usage/memory_usage/disk_usage。",
        "get_collection_status": "获取采集任务状态与最近采集日志。",
        "get_metric_dictionary": "获取监控指标字典（指标编码、阈值）。",
    }
    return {
        "data_time": "2026-12-27T09:00:00+08:00",
        "servers": servers,
        "thresholds": thresholds,
        "alerts": alerts,
        "history": history,
        "tools": tools,
        "policies": POLICY_DOCS,
    }


def write_text(path: Path, content: str) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    path.write_bytes(data)
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--db-url", required=True)
    args = parser.parse_args()
    worktree = Path(args.worktree)
    if not worktree.is_dir():
        raise SystemExit(f"worktree 不存在：{worktree}")
    db_url = args.db_url.replace("postgresql+psycopg://", "postgresql://")
    if "nexus_candidate_" not in db_url or "nexus_dev" in db_url or "nexus_test" in db_url:
        raise SystemExit("只允许写入隔离 nexus_candidate_* 数据库")

    FIXTURES.mkdir(parents=True, exist_ok=True)
    standin_data = build_standin_data()
    standin_path = FIXTURES / "standin_data.json"
    standin_path.write_text(json.dumps(standin_data, ensure_ascii=False, indent=2) + "\n")

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("select id, email from users where email in ('qa-admin@nexus.local','qa-restricted@nexus.local')")
            users = {email: user_id for user_id, email in cur.fetchall()}
            admin_id = users.get("qa-admin@nexus.local")
            restricted_id = users.get("qa-restricted@nexus.local")
            if not admin_id or not restricted_id:
                raise SystemExit("缺少 qa-admin/qa-restricted 账号")
            admin_ws = worktree / "workspace/users" / str(admin_id)
            restricted_ws = worktree / "workspace/users" / str(restricted_id)
            written = []
            admin_files = {
                "README_数据目录.md": README,
                "华东华南经营数据_2026年11-12月.json": COMBINED_BUSINESS_JSON,
                "华东区订单明细_2026年12月.csv": ORDER_DETAIL_CSV,
            }
            # 清理旧版 fixture 文件（只操作隔离候选工作区）
            for old_file in list(admin_ws.glob("*")):
                if old_file.is_file() and old_file.name not in admin_files:
                    old_file.unlink()
            for name, content in admin_files.items():
                written.append(write_text(admin_ws / name, content))
            written.append(write_text(restricted_ws / "华东区销售汇总_2026年11-12月.csv", SALES_RESTRICTED_CSV))
            # 保存初始版本与隔离故障变体，供 fault 场景替换后恢复
            backup_dir = EVIDENCE / "workspace-fixtures"
            backup_dir.mkdir(parents=True, exist_ok=True)
            (backup_dir / "combined_normal.json").write_text(COMBINED_BUSINESS_JSON, encoding="utf-8")
            no_collection_data = dict(BUSINESS_DATA)
            no_collection_data["contract_collection_flow"] = [
                {"note": "（隔离故障注入：该回款流程数据源本次不可用，未返回记录。）"}
            ]
            no_collection_data["ar_aging"] = [
                {"note": "（隔离故障注入：应收账龄数据源本次不可用，未返回记录。）"}
            ]
            (backup_dir / "combined_no_collection.json").write_text(
                json.dumps(no_collection_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            empty_abnormal_data = dict(BUSINESS_DATA)
            empty_abnormal_data["abnormal_orders"] = [
                {"note": "（只读数据源返回空/畸形结果：异常订单明细为空，无记录可解析。）"}
            ]
            (backup_dir / "combined_empty_abnormal.json").write_text(
                json.dumps(empty_abnormal_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (backup_dir / "华东区销售汇总_2026年11-12月.csv").write_text(SALES_RESTRICTED_CSV)

            # 通用 QA 只读角色：最小权限（文件只读 + 天气公开抓取 + 已批准 MCP 只读），无 SQL/写/壳权限
            cur.execute("select id from roles where code='qa_readonly'")
            ro_role_row = cur.fetchone()
            if ro_role_row:
                ro_role_id = ro_role_row[0]
                cur.execute(
                    "update roles set name='QA只读角色', description='QA 只读：文件只读+net.fetch+MCP只读' where id=%s",
                    (ro_role_id,),
                )
            else:
                ro_role_id = uuid.uuid4()
                cur.execute(
                    "insert into roles (id, code, name, description, is_system, created_at, updated_at) "
                    "values (%s,'qa_readonly','QA只读角色','QA 只读：文件只读+net.fetch+MCP只读',false,%s,%s)",
                    (ro_role_id, datetime.now(UTC), datetime.now(UTC)),
                )
            cur.execute("delete from role_permissions where role_id=%s", (ro_role_id,))
            for perm_code in ('tool.files.read', 'tool.net.fetch', 'tool.mcp.use'):
                cur.execute("select id from permissions where code=%s", (perm_code,))
                perm_row = cur.fetchone()
                if not perm_row:
                    raise SystemExit(f"缺少权限点 {perm_code}")
                cur.execute(
                    "insert into role_permissions (role_id, permission_id, created_at) values (%s,%s,%s)",
                    (ro_role_id, perm_row[0], datetime.now(UTC)),
                )
            cur.execute("delete from user_roles where user_id=%s", (admin_id,))
            cur.execute(
                "insert into user_roles (user_id, role_id, created_at) values (%s,%s,%s)",
                (admin_id, ro_role_id, datetime.now(UTC)),
            )
            cur.execute(
                "update users set is_superuser=false, is_active=true where id=%s", (admin_id,)
            )

            # 受限角色：仅 tool.files.read，无写/无 SQL/无 MCP/无 knowledge 授权
            cur.execute(
                "select id from roles where name='QA受限只读' or code='qa_minimal_read'"
            )
            role_row = cur.fetchone()
            if role_row:
                role_id = role_row[0]
                cur.execute("update roles set name='QA受限只读', code='qa_minimal_read' where id=%s", (role_id,))
            else:
                role_id = uuid.uuid4()
                cur.execute(
                    "insert into roles (id, code, name, description, is_system, created_at, updated_at) "
                    "values (%s,'qa_minimal_read','QA受限只读','QA 受限最小权限：仅工作区只读',false,%s,%s)",
                    (role_id, datetime.now(UTC), datetime.now(UTC)),
                )
            cur.execute("delete from role_permissions where role_id=%s", (role_id,))
            cur.execute("select id from permissions where code='tool.files.read'")
            perm_row = cur.fetchone()
            if not perm_row:
                raise SystemExit("缺少 tool.files.read 权限点")
            cur.execute(
                "insert into role_permissions (role_id, permission_id, created_at) values (%s,%s,%s)",
                (role_id, perm_row[0], datetime.now(UTC)),
            )
            cur.execute("delete from user_roles where user_id=%s", (restricted_id,))
            cur.execute(
                "insert into user_roles (user_id, role_id, created_at) values (%s,%s,%s)",
                (restricted_id, role_id, datetime.now(UTC)),
            )
            cur.execute(
                "update users set is_superuser=false, is_active=true where id=%s", (restricted_id,)
            )
            cur.execute(
                "update users set is_active=true where id=%s", (admin_id,)
            )

            # 隔离 MCP 配置：保留名称 weknora-remote 以匹配候选进程配置，URL 指向本地隔离替身
            tool_entries = [
                {"name": name, "description": desc}
                for name, desc in standin_data["tools"].items()
            ]
            read_only = list(standin_data["tools"].keys())
            cur.execute(
                "update mcp_servers set enabled=true, transport='http', url='http://127.0.0.1:18101/mcp', "
                "headers='{}'::jsonb, read_only_tools=%s::jsonb, discovered_tools=%s::jsonb, "
                "last_status='connected', last_error=null where name='weknora-remote'",
                (json.dumps(read_only), json.dumps(tool_entries, ensure_ascii=False)),
            )
            if cur.rowcount == 0:
                cur.execute(
                    "insert into mcp_servers (id, created_by, name, transport, url, headers, read_only_tools, "
                    "discovered_tools, enabled, last_status, args, env, created_at, updated_at) "
                    "values (%s,%s,'weknora-remote','http','http://127.0.0.1:18101/mcp','{}'::jsonb,%s::jsonb,%s::jsonb,true,'connected','[]'::jsonb,'{}'::jsonb,%s,%s)",
                    (
                        uuid.uuid4(),
                        admin_id,
                        json.dumps(read_only),
                        json.dumps(tool_entries, ensure_ascii=False),
                        datetime.now(UTC),
                        datetime.now(UTC),
                    ),
                )

            # 隔离知识库配置：指向本地 QA 制度替身，仅 qa-admin 有授权
            cur.execute("delete from knowledge_access_grants")
            cur.execute("delete from knowledge_base_refs")
            cur.execute("delete from knowledge_engine_config")
            cur.execute(
                "insert into knowledge_engine_config (id, mode, base_url, api_token, last_status, capabilities, updated_by, updated_at) "
                "values (%s,'lite','http://127.0.0.1:18100',null,'connected',%s::jsonb,%s,%s)",
                (
                    uuid.uuid4(),
                    json.dumps({"multi_space": False, "knowledge_bases": 1}),
                    admin_id,
                    datetime.now(UTC),
                ),
            )
            cur.execute(
                "insert into knowledge_base_refs (id, external_id, name, description, mode, is_active, doc_count, synced_at, created_at) "
                "values (%s,'qa-policy-kb','QA制度知识库（合成）','隔离 QA 合成制度文档', 'lite', true, 3, %s, %s)",
                (uuid.uuid4(), datetime.now(UTC), datetime.now(UTC)),
            )
            cur.execute(
                "insert into knowledge_access_grants (id, user_id, project_id, agent_id, kb_external_id, document_name, can_read, expires_at, created_at, updated_at) "
                "values (%s,%s,null,null,'qa-policy-kb',null,true,null,%s,%s)",
                (uuid.uuid4(), admin_id, datetime.now(UTC), datetime.now(UTC)),
            )

            # QA 合成业务数据表：仅供隔离候选的 data_sql_query 只读查询
            cur.execute("drop table if exists sales, abnormal_orders, ar_aging, contract_collection_flow, order_details")
            cur.execute(
                """create table sales (
                    region varchar(20), month varchar(7), amount_inc_tax numeric(12,2),
                    amount_excl_tax numeric(12,2), profit numeric(12,2),
                    operating_cash_flow numeric(12,2), accounts_receivable numeric(12,2),
                    abnormal_count int, abnormal_amount_inc_tax numeric(12,2),
                    abnormal_amount_excl_tax numeric(12,2), collections numeric(12,2),
                    updated_at date
                )"""
            )
            cur.executemany(
                "insert into sales values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [
                    ("华东区","2026-11",110.00,100.00,18.00,12.00,420.00,2,1.80,1.60,105.00,"2026-11-30"),
                    ("华东区","2026-12",120.00,108.00,20.00,-8.00,480.00,5,2.40,2.20,88.00,"2026-12-26"),
                    ("华南区","2026-11",90.00,82.00,13.00,10.00,300.00,1,0.60,0.55,85.00,"2026-11-30"),
                    ("华南区","2026-12",95.00,86.00,14.00,4.00,330.00,2,0.80,0.72,80.00,"2026-12-26"),
                ],
            )
            cur.execute(
                """create table abnormal_orders (
                    order_id varchar(32), region varchar(20), customer varchar(40), occurred_date date,
                    amount numeric(12,2), abnormal_type varchar(40), status varchar(40), owner varchar(40)
                )"""
            )
            cur.executemany("insert into abnormal_orders values (%s,%s,%s,%s,%s,%s,%s,%s)", [
                ("AB-202612-001","华东区","客户甲","2026-12-03",0.80,"重复下单","已退款","销售一组"),
                ("AB-202612-002","华东区","客户乙","2026-12-07",0.50,"金额错误","待财务确认","销售二组"),
                ("AB-202612-003","华东区","客户丙","2026-12-11",0.40,"地址不符","待物流确认","销售一组"),
                ("AB-202612-004","华东区","客户丁","2026-12-16",0.30,"重复支付","待财务确认","销售三组"),
                ("AB-202612-005","华东区","客户戊","2026-12-22",0.40,"折扣异常","待合规确认",None),
            ])
            cur.execute(
                """create table ar_aging (
                    customer varchar(40), aging_bucket varchar(20), receivable_amount numeric(12,2),
                    overdue_days int, is_overdue boolean, last_collection_date date,
                    last_collection_amount numeric(12,2), notes text
                )"""
            )
            cur.executemany("insert into ar_aging values (%s,%s,%s,%s,%s,%s,%s,%s)", [
                ("客户甲","0-30天",80.00,0,False,"2026-12-20",30.00,None),
                ("客户乙","31-60天",95.00,35,True,"2026-11-18",12.00,None),
                ("客户丙","61-90天",70.00,72,True,"2026-10-09",8.00,None),
                ("客户丁","90天以上",85.00,118,True,"2026-08-01",0.00,"逾期最久"),
                ("客户戊","90天以上",60.00,96,True,"2026-09-15",2.00,None),
                ("客户己","0-30天",90.00,0,False,"2026-12-22",20.00,"缺少账期确认字段"),
            ])
            cur.execute(
                """create table contract_collection_flow (
                    contract_id varchar(32), customer varchar(40), contract_status varchar(30),
                    invoice_status varchar(40), invoice_date date, collection_status varchar(40),
                    bottleneck varchar(80), department varchar(40), amount numeric(12,2), updated_at date
                )"""
            )
            cur.executemany("insert into contract_collection_flow values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", [
                ("HT-2026-101","客户甲","已归档","已开票","2026-12-05","已回款","无","销售部",30.00,"2026-12-20"),
                ("HT-2026-102","客户乙","已归档","已开票","2026-11-12","部分回款","客户验收单未回传","销售部",40.00,"2026-11-30"),
                ("HT-2026-103","客户丙","已归档","开票信息错误","2026-12-02","未回款","开票信息待财务更正","财务部",25.00,"2026-12-10"),
                ("HT-2026-104","客户丁","已归档","已开票","2026-10-15","逾期未回款","客户验收单缺失","销售部",50.00,"2026-12-18"),
                ("HT-2026-105","客户戊","待归档","未开票",None,"未回款","合同归档未完成","合同管理部",20.00,"2026-12-12"),
            ])
            cur.execute(
                """create table order_details (
                    order_id varchar(32), order_date date, region varchar(20), customer varchar(40),
                    product varchar(60), quantity int, amount numeric(12,2), status varchar(30), notes text
                )"""
            )
            orders = [
                ("OD-202612-001","2026-12-01","华东区","客户甲","服务器备件",2,12.00,"已完成",None),
                ("OD-202612-002","2026-12-02","华东区","客户乙","网络设备",1,8.50,"已完成",None),
                ("OD-202612-003","2026-12-03","华东区","客户甲","服务器备件",2,12.00,"已完成","重复记录"),
                ("OD-202612-003","2026-12-03","华东区","客户甲","服务器备件",2,12.00,"已完成","重复记录"),
                ("OD-202612-004","2026-12-04","华东区","客户丙","软件许可",5,6.00,"已完成",None),
                ("OD-202612-005","2026-12-05",None,None,None,None,None,None,"缺失字段样例"),
                ("OD-202612-006","2026-12-06","华东区","客户丁","存储扩容",1,-3.00,"异常","负数金额"),
                ("OD-202612-007","2026-12-07","华东区","客户戊","运维服务",1,999.00,"异常","超大金额"),
                ("OD-202612-008","2026-12-08","华南区","客户己","网络设备",1,7.20,"已完成",None),
            ]
            cur.executemany("insert into order_details values (%s,%s,%s,%s,%s,%s,%s,%s,%s)", orders)

            # 清空隔离库旧自动化，避免干扰 CO-DELIV-02
            cur.execute("delete from automation_runs")
            cur.execute("delete from automation_versions")
            cur.execute("delete from automations")
            conn.commit()

    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "worktree": str(worktree),
        "db_url_database": urllib.parse.urlparse(db_url).path.lstrip("/"),
        "admin_user_id": str(admin_id),
        "restricted_user_id": str(restricted_id),
        "admin_role": {"code": "qa_readonly", "permissions": ["tool.files.read", "tool.net.fetch", "tool.mcp.use"]},
        "restricted_role": {"code": "qa_minimal_read", "permissions": ["tool.files.read"]},
        "files": written,
        "standin_data": {"path": str(standin_path), "sha256": hashlib.sha256(standin_path.read_bytes()).hexdigest()},
        "mcp": {"name": "weknora-remote", "url": "http://127.0.0.1:18101/mcp", "read_only_tools": read_only},
        "knowledge": {
            "base_url": "http://127.0.0.1:18100",
            "kb_external_id": "qa-policy-kb",
            "granted_user_ids": [str(admin_id)],
            "not_granted_user_ids": [str(restricted_id)],
        },
    }
    (EVIDENCE / "seed-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"ok": True, "admin_ws": str(admin_ws), "restricted_ws": str(restricted_ws), "files": len(written)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
