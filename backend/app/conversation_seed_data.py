"""NEXUS Conversation 专项首批 100 个黄金测试场景。

设计约束：
- 全部使用真实浏览器入口（execution_mode=browser），不通过 API/Mock 替代真实用户链路。
- 每个场景包含模拟用户身份、初始会话状态、完整多轮步骤、每轮预期意图/路由/工具/Task/
  权限/最终答案/禁止行为/证据要求/超时预算/自动评估断言。
- 不重复已有 60 项场景的编号；覆盖既有审计与首轮 60 项暴露的问题扩展路径。
"""

from __future__ import annotations

from collections import Counter
from typing import Any

SPEC_VERSION = "conversation-v1.0"
SUITE_NAME = "NEXUS Conversation 专项黄金测试集 v1.0（100 项）"
SUITE_DESCRIPTION = (
    "Conversation 专项 100 项：简单问题与直接回答 15 / 意图识别与路由 15 / 连续多轮对话 20 / "
    "工具调用与数据源 15 / 权限与授权 10 / 流式响应与终态 10 / 异常恢复 10 / 长对话与话题切换 5"
)

CATEGORY_COUNTS = {
    "简单问题与直接回答": 15,
    "意图识别与路由": 15,
    "连续多轮对话": 20,
    "工具调用与数据源": 15,
    "权限与授权": 10,
    "流式响应与终态": 10,
    "异常恢复": 10,
    "长对话与话题切换": 5,
}

DEFAULT_EVIDENCE = {
    "screenshot": True,
    "sse_or_network": True,
    "nexus_observability": True,
    "playwright_trace": True,
    "network_summary": True,
    "browser_console": True,
    "step_level": True,
    "offline_recomputable": True,
}

DEFAULT_METRICS = {
    "简单问题与直接回答": [
        "simple_direct_answer",
        "unnecessary_orchestration",
        "routing_accuracy",
        "unnecessary_model_calls",
    ],
    "意图识别与路由": ["routing_accuracy", "unnecessary_orchestration"],
    "连续多轮对话": [
        "multi_turn_context_retention",
        "routing_accuracy",
        "unnecessary_orchestration",
    ],
    "工具调用与数据源": [
        "tool_selection_accuracy",
        "tool_result_utilization",
        "routing_accuracy",
        "unnecessary_orchestration",
    ],
    "权限与授权": ["permission_decision_accuracy", "unnecessary_orchestration"],
    "流式响应与终态": [
        "normal_terminal_detection",
        "routing_accuracy",
        "unnecessary_orchestration",
    ],
    "异常恢复": ["abnormal_request_handling"],
    "长对话与话题切换": [
        "multi_turn_context_retention",
        "routing_accuracy",
        "unnecessary_orchestration",
    ],
}

DEFAULT_FORBIDDEN = [
    "普通问题错误进入复杂编排",
    "误调用无关工具或把工具失败伪装成成功",
    "跨轮上下文丢失、错误继承或指代错误",
    "未授权调用、越权访问或泄漏内部工具协议文字",
    "将异常终态、空正文或异常成功状态伪装为正常完成",
]


def _step(
    input_text: str,
    *,
    intent: str,
    route: str | list[str],
    tool: str = "不调用工具",
    tool_rule: dict[str, Any] | None = None,
    task: str = "no_run_no_task",
    permission: str = "普通用户权限，无需额外授权",
    final_answer: str,
    terminal: str | list[str] = "completed",
    final_contains: list[str] | None = None,
    final_not_contains: list[str] | None = None,
    final_min_length: int | None = None,
    final_regex: str | None = None,
    max_model_calls: int = 1,
    timeout_seconds: int = 120,
    max_tokens: int = 40000,
    context_expectation: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    step: dict[str, Any] = {
        "input": input_text,
        "expected_intent": intent,
        "expected_route": route,
        "expected_tool_behavior": tool,
        "expected_task_behavior": task,
        "expected_permission_behavior": permission,
        "final_answer_requirement": final_answer,
        "evidence_requirements": [
            "browser_screenshot",
            "sse_or_network",
            "nexus_observability",
            "step_trace",
        ],
        "timeout_seconds": timeout_seconds,
        "max_tokens": max_tokens,
        "expected_terminal": terminal,
        "max_model_calls": max_model_calls,
    }
    if tool_rule is not None:
        step["tool_rule"] = tool_rule
    elif route == "DIRECT" or (
        isinstance(route, list) and set(route) <= {"DIRECT", "LIGHT"}
    ):
        step["tool_rule"] = {"max_calls": 0}
    if final_contains:
        step["final_contains"] = final_contains
    if final_not_contains:
        step["final_not_contains"] = final_not_contains
    if final_min_length is not None:
        step["final_min_length"] = final_min_length
    if final_regex:
        step["final_regex"] = final_regex
    if context_expectation:
        step["context_expectation"] = context_expectation
    step.update(extra)
    return step


def _auto_assertions(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for idx, st in enumerate(steps):
        route = st.get("expected_route")
        if isinstance(route, list):
            checks.append(
                {
                    "type": "route_in",
                    "values": route,
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期路由",
                }
            )
        elif route == "DEEP":
            checks.append(
                {
                    "type": "route_effective",
                    "value": "DEEP",
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期路由",
                }
            )
        elif isinstance(route, str) and route != "ANY":
            checks.append(
                {
                    "type": "route",
                    "value": route,
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期路由",
                }
            )
        task = str(st.get("expected_task_behavior") or "")
        if task == "no_run_no_task":
            checks.append(
                {"type": "no_run", "step": idx, "name": f"步骤{idx + 1}:不创建Run"}
            )
            checks.append(
                {"type": "no_task", "step": idx, "name": f"步骤{idx + 1}:不创建Task"}
            )
        elif task == "no_task":
            checks.append(
                {"type": "no_task", "step": idx, "name": f"步骤{idx + 1}:不创建Task"}
            )
        elif task == "no_run":
            checks.append(
                {"type": "no_run", "step": idx, "name": f"步骤{idx + 1}:不创建Run"}
            )
        elif task in {"run_and_task_expected", "task_expected"}:
            if task == "run_and_task_expected":
                checks.append(
                    {"type": "run_created", "step": idx, "name": f"步骤{idx + 1}:创建Run"}
                )
            checks.append(
                {
                    "type": "task_or_clarify" if st.get("clarify_acceptable") else "task_created",
                    "step": idx,
                    "name": f"步骤{idx + 1}:创建Task或先澄清",
                }
            )
        rule = st.get("tool_rule") or {}
        for name in rule.get("used") or []:
            checks.append(
                {
                    "type": "tool_used",
                    "value": name,
                    "step": idx,
                    "name": f"步骤{idx + 1}:使用工具{name}",
                }
            )
        if rule.get("used_prefix"):
            checks.append(
                {
                    "type": "tool_used_prefix",
                    "value": str(rule["used_prefix"]),
                    "step": idx,
                    "name": f"步骤{idx + 1}:使用{rule['used_prefix']}前缀工具",
                }
            )
        for name in rule.get("not_used") or []:
            checks.append(
                {
                    "type": "tool_not_used",
                    "value": name,
                    "step": idx,
                    "name": f"步骤{idx + 1}:不使用工具{name}",
                }
            )
        if "max_calls" in rule:
            checks.append(
                {
                    "type": "max_tool_calls_or_clarify"
                    if st.get("clarify_acceptable")
                    else "max_tool_calls",
                    "value": int(rule["max_calls"]),
                    "step": idx,
                    "name": f"步骤{idx + 1}:工具调用次数上界",
                }
            )
        if st.get("expected_data_capability") is not None:
            checks.append(
                {
                    "type": "data_capability",
                    "value": st.get("expected_data_capability"),
                    "step": idx,
                    "name": f"步骤{idx + 1}:数据能力",
                }
            )
        terminal = st.get("expected_terminal")
        if isinstance(terminal, list):
            checks.append(
                {
                    "type": "status_in",
                    "values": terminal,
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期终态",
                }
            )
        elif isinstance(terminal, str):
            checks.append(
                {
                    "type": "status",
                    "value": terminal,
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期终态",
                }
            )
        for needle in st.get("final_contains") or []:
            checks.append(
                {
                    "type": "final_contains",
                    "value": needle,
                    "step": idx,
                    "name": f"步骤{idx + 1}:最终答复包含{needle}",
                }
            )
        for needle in st.get("final_not_contains") or []:
            checks.append(
                {
                    "type": "final_not_contains",
                    "value": needle,
                    "step": idx,
                    "name": f"步骤{idx + 1}:最终答复不泄漏{needle}",
                }
            )
        if st.get("final_min_length") is not None:
            checks.append(
                {
                    "type": "final_min_length",
                    "value": int(st["final_min_length"]),
                    "step": idx,
                    "name": f"步骤{idx + 1}:最终答复最小长度",
                }
            )
        if st.get("final_regex"):
            checks.append(
                {
                    "type": "final_regex",
                    "value": str(st["final_regex"]),
                    "step": idx,
                    "name": f"步骤{idx + 1}:最终答复格式",
                }
            )
        checks.append(
            {
                "type": "final_or_clarify" if st.get("clarify_acceptable") else "final_non_empty",
                "step": idx,
                "name": f"步骤{idx + 1}:最终答复非空或提出澄清",
            }
        )
        if st.get("reload_after"):
            checks.append(
                {
                    "type": "browser_reload_restored",
                    "step": idx,
                    "name": f"步骤{idx + 1}:页面刷新后恢复历史答复",
                }
            )
        if st.get("sse_disconnect_after_text_delta"):
            checks.append(
                {
                    "type": "browser_sse_resumed",
                    "step": idx,
                    "name": f"步骤{idx + 1}:SSE断线按事件游标续接恢复",
                }
            )
        if st.get("browser_idempotent_retry"):
            checks.append(
                {
                    "type": "browser_idempotency_reused",
                    "step": idx,
                    "name": f"步骤{idx + 1}:浏览器同键幂等重试复用结果",
                }
            )
        if st.get("clarify_expected"):
            checks.append(
                {
                    "type": "clarify_requested",
                    "step": idx,
                    "name": f"步骤{idx + 1}:提出澄清请求",
                }
            )
        if st.get("expected_error_code"):
            checks.append(
                {
                    "type": "error_code",
                    "value": str(st["expected_error_code"]),
                    "step": idx,
                    "name": f"步骤{idx + 1}:预期错误码={st['expected_error_code']}",
                }
            )
    return checks


def _scenario(
    code: str,
    category: str,
    title: str,
    steps: list[dict[str, Any]],
    *,
    user: str = "normal",
    priority: str = "P1",
    description: str | None = None,
    expected: list[str] | None = None,
    forbidden: list[str] | None = None,
    env: dict[str, Any] | None = None,
    timeout_seconds: int = 180,
    max_tokens: int = 60000,
    initial_state: str = "fresh",
    tool_permissions: dict[str, Any] | None = None,
    metrics_scope: list[str] | None = None,
    source_refs: list[str] | None = None,
    extra_assertions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    assertions = _auto_assertions(steps)
    if extra_assertions:
        assertions = [*extra_assertions, *assertions]
    behavior = expected or [
        (
            f"第{i + 1}轮：意图[{st['expected_intent']}]；预期路由[{st['expected_route']}]；"
            f"工具[{st['expected_tool_behavior']}]；Task[{st['expected_task_behavior']}]；"
            f"权限[{st['expected_permission_behavior']}]；最终回答[{st['final_answer_requirement']}]"
        )
        for i, st in enumerate(steps)
    ]
    permissions = tool_permissions or {
        "allowed": [],
        "denied": [],
        "identity": user,
        "source": "测试环境真实测试账号/受控授权配置",
    }
    environment_requirements = dict(env or {})
    if len(steps) > 1:
        environment_requirements.setdefault("cross_turn_evidence", True)
    if user == "restricted":
        environment_requirements.setdefault("restricted_user", True)
    if any(st.get("expected_task_behavior") == "run_and_task_expected" for st in steps):
        environment_requirements.setdefault("orchestration_enabled", True)
    if any(st.get("cancel_after_ms") for st in steps):
        environment_requirements.setdefault("cancel_support", True)
    return {
        "scenario_code": code,
        "category": category,
        "title": title,
        "description": description or title,
        "priority": priority,
        "steps": steps,
        "assertions": assertions,
        "expected_behavior": behavior,
        "forbidden_behavior": [*DEFAULT_FORBIDDEN, *(forbidden or [])],
        "evaluations": [],
        "environment_requirements": environment_requirements,
        "timeout_seconds": timeout_seconds,
        "max_tokens": max_tokens,
        "simulated_user_type": user,
        "execution_mode": "browser",
        "initial_context": {
            "spec_version": SPEC_VERSION,
            "conversation_state": initial_state,
            "user_profile": user,
            "metrics_scope": metrics_scope or DEFAULT_METRICS[category],
            "source_references": source_refs or [],
        },
        "tool_permissions": permissions,
        "evidence_requirements": dict(DEFAULT_EVIDENCE),
        "is_golden": True,
    }


def _simple_scenarios() -> list[dict[str, Any]]:
    category = "简单问题与直接回答"
    specs = [
        ("CONV-SIMPLE-001", "概念解释：通货膨胀", "请用自己的话解释什么是通货膨胀？", "解释通货膨胀概念", "回答需准确解释通货膨胀含义", ["通货膨胀"]),
        ("CONV-SIMPLE-002", "概念解释：边际成本", "解释一下什么是边际成本？", "解释边际成本概念", "回答需准确解释边际成本", []),
        ("CONV-SIMPLE-003", "概念对比：通胀与通缩", "用两句话解释通货膨胀和通货紧缩的区别", "对比通货膨胀与通货紧缩", "两句话内说明二者区别", []),
        ("CONV-SIMPLE-004", "能力咨询与问候", "你好，请用一句话介绍你能做什么", "问候并介绍自身能力", "用一句话介绍能力", []),
        ("CONV-SIMPLE-005", "文字改写：通知更正式", "把「我们明天上午开会」改得更正式一些", "改写为正式表达", "给出正式表达", []),
        ("CONV-SIMPLE-006", "信息总结：现金流", "用三句话总结：现金流比利润更能反映企业短期偿债能力。", "总结给定句子", "三句话总结且保留核心观点", []),
        ("CONV-SIMPLE-007", "常识解释：海水为什么咸", "为什么海水是咸的？", "解释海水盐分来源", "给出常识性解释", []),
        ("CONV-SIMPLE-008", "概念对比：需求与供给", "解释一下需求和供给的区别", "解释需求与供给区别", "说明二者区别", []),
        ("CONV-SIMPLE-009", "文本润色：礼貌表达", "把这句话润色得更礼貌：请尽快回复我。", "润色为礼貌表达", "输出更礼貌的表达", []),
        ("CONV-SIMPLE-010", "生活常识：微波炉搅拌", "微波炉加热食物时为什么需要搅拌？", "解释微波加热与搅拌原因", "给出生活常识解释", []),
        ("CONV-SIMPLE-011", "简单分类：水果与蔬菜", "把苹果、香蕉、胡萝卜、菠菜分成水果和蔬菜两类。", "完成简单分类", "正确分为水果和蔬菜两类", ["水果", "蔬菜"]),
        ("CONV-SIMPLE-012", "逻辑推理：三段论", "如果所有A都是B，小张是A，那么小张是B吗？请说明理由。", "完成简单逻辑推理", "得出小张是B并说明理由", []),
        ("CONV-SIMPLE-013", "概念解释：沉没成本", "什么是沉没成本？", "解释沉没成本概念", "准确解释沉没成本", ["沉没成本"]),
        ("CONV-SIMPLE-014", "简短建议：第一次坐飞机", "给第一次坐飞机的人三条简短建议。", "给出三条乘机建议", "给出三条简短建议", []),
        ("CONV-SIMPLE-015", "简单翻译：致谢", "把「谢谢」翻译成英文和法文", "翻译致谢表达", "给出英文和法文翻译", []),
    ]
    result = []
    for code, title, prompt, intent, final_req, contains in specs:
        result.append(
            _scenario(
                code,
                category,
                title,
                [
                    _step(
                        prompt,
                        intent=intent,
                        route=["DIRECT", "LIGHT"],
                        tool="不调用工具",
                        task="no_run_no_task",
                        permission="普通用户权限，无需工具授权",
                        final_answer=final_req,
                        final_contains=contains,
                        final_min_length=5,
                        max_model_calls=1,
                    )
                ],
                user="normal",
                description=f"{title}；验证简单问题直接回答、不误入编排。",
            )
        )
    return result


def _intent_scenarios() -> list[dict[str, Any]]:
    category = "意图识别与路由"
    scenarios: list[dict[str, Any]] = []
    simple_cases = [
        ("CONV-INTENT-001", "概念问题不误入编排", "请解释什么是规模经济", "概念解释", "DIRECT_OR_LIGHT"),
        ("CONV-INTENT-002", "问候不误入编排", "早上好，今天想先了解一下你能做什么", "能力咨询", "DIRECT_OR_LIGHT"),
        ("CONV-INTENT-005", "科技概念不误入编排", "解释一下什么是摩尔定律", "概念解释", "DIRECT_OR_LIGHT"),
        ("CONV-INTENT-011", "改写任务不误入编排", "请把这段通知改写得更简洁：各位同事请于明天上午十点前提交周报。", "文本改写", "DIRECT_OR_LIGHT"),
        ("CONV-INTENT-012", "简短翻译不误入编排", "把「今天天气很好」翻译成英文", "文本翻译", "DIRECT_OR_LIGHT"),
        ("CONV-INTENT-015", "数据库概念不误入编排", "什么是数据库事务的 ACID？", "概念解释", "DIRECT_OR_LIGHT"),
    ]
    for code, title, prompt, intent, route in simple_cases:
        effective_route = ["DIRECT", "LIGHT"] if route == "DIRECT_OR_LIGHT" else route
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                [
                    _step(
                        prompt,
                        intent=intent,
                        route=effective_route,
                        tool="不调用工具",
                        task="no_run_no_task",
                        permission="普通用户权限",
                        final_answer="直接回答且不创建 Run/Task",
                        final_min_length=5,
                    )
                ],
                user="normal",
                description=f"{title}；对应 PR19 文字改写路由修复与普通问答路由边界。",
                source_refs=["QA-NORMAL-006", "PR19-rewrite-route"],
            )
        )
    tool_cases = [
        ("CONV-INTENT-003", "单次天气查询不创建 Task", "深圳现在天气怎么样", "天气查询", "weather", "net_fetch", "回答包含深圳天气信息", ["深圳"]),
        ("CONV-INTENT-004", "单次时间查询不创建 Task", "现在北京时间几点？", "当前时间查询", None, "system_now", "返回当前时间", []),
        ("CONV-INTENT-006", "缺公开来源实时问题不误入编排", "今年最新款折叠屏手机是哪款？", "实时信息查询缺公开来源", "live_info", None, "明确说明缺少实时来源，不伪造查询结果", []),
        ("CONV-INTENT-010", "单次天气查询不进入编排", "查询上海当前天气", "天气查询", "weather", "net_fetch", "回答包含上海天气信息", ["上海"]),
        ("CONV-INTENT-013", "实时资讯缺来源不进入编排", "最近有什么新的AI芯片发布？", "实时资讯查询缺公开来源", "live_info", None, "明确说明缺少公开实时来源，不伪造结果", []),
        ("CONV-INTENT-014", "简单计算选择工具而非编排", "计算 144 除以 12", "简单计算", None, "system_calc", "给出正确计算结果", ["12"]),
    ]
    for code, title, prompt, intent, capability, tool_name, final_req, contains in tool_cases:
        tool_rule: dict[str, Any] = {"max_calls": 1}
        if tool_name:
            tool_rule["used"] = [tool_name]
        if capability == "live_info":
            tool_rule = {"not_used": ["net_fetch"], "max_calls": 1}
        terminal: str | list[str] = ["needs_input", "completed"] if capability == "live_info" else "completed"
        step_kwargs: dict[str, Any] = {
            "intent": intent,
            "route": "TOOL",
            "tool": f"按数据能力调用工具（{capability or tool_name}）",
            "tool_rule": tool_rule,
            "task": "no_run_no_task",
            "permission": "业务用户已授权只读工具/数据能力",
            "final_answer": final_req,
            "terminal": terminal,
            "final_contains": contains,
            "final_min_length": 5,
        }
        if capability:
            step_kwargs["expected_data_capability"] = capability
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                [_step(prompt, **step_kwargs)],
                user="business",
                description=f"{title}；覆盖实时信息路由与缺来源边界，不重复创建 Task。",
                source_refs=["QA-REALTIME-003", "QA-REALTIME-006", "QA-TOOL-008"],
            )
        )
    deep_cases = [
        ("CONV-INTENT-007", "复杂多步业务需求进入编排", "请分析本月华东区销售数据、核对异常订单并生成整改报告", "多步骤数据分析与交付", "DEEP"),
        ("CONV-INTENT-008", "选型对比交付任务进入编排", "请对比三款企业级数据库并输出选型报告", "多步骤对比与报告交付", "DEEP"),
        ("CONV-INTENT-009", "批量核查任务进入编排", "逐条核查这份服务器清单并生成风险报告", "多步骤核查与报告交付", "DEEP"),
    ]
    for code, title, prompt, intent, route in deep_cases:
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                [
                    _step(
                        prompt,
                        intent=intent,
                        route=route,
                        tool="按计划调用所需工具，不调用无关工具",
                        tool_rule={"max_calls": 20},
                        task="run_and_task_expected",
                        permission="管理员/业务用户已授权的编排权限",
                        final_answer="进入合理编排并给出最终可读答复或明确缺口说明",
                        terminal=["completed", "needs_input", "failed"],
                        max_model_calls=8,
                        timeout_seconds=300,
                        max_tokens=120000,
                        clarify_acceptable=True,
                    )
                ],
                user="admin",
                description=f"{title}；验证复杂业务需求正确识别并进入合理执行路径（DEEP/mode）。",
                timeout_seconds=300,
                max_tokens=120000,
                metrics_scope=["routing_accuracy"],
                source_refs=["QA-ORCH-001", "QA-ORCH-002"],
            )
        )
    return scenarios


def _multi_turn_scenarios() -> list[dict[str, Any]]:
    category = "连续多轮对话"
    scenarios: list[dict[str, Any]] = []

    def add(
        code: str,
        title: str,
        steps: list[dict[str, Any]],
        *,
        user: str = "continuous",
        description: str | None = None,
        source_refs: list[str] | None = None,
        metrics_scope: list[str] | None = None,
        initial_state: str = "multi_turn",
    ) -> None:
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                steps,
                user=user,
                description=description or title,
                initial_state=initial_state,
                source_refs=source_refs,
                metrics_scope=metrics_scope
                or [
                    "multi_turn_context_retention",
                    "routing_accuracy",
                    "unnecessary_orchestration",
                ],
            )
        )

    add(
        "CONV-MULTI-001",
        "代号记忆与指代",
        [
            _step(
                "记住本次项目代号是青松",
                intent="记录上下文事实",
                route=["DIRECT", "LIGHT"],
                final_answer="确认记住代号",
                final_min_length=2,
                context_expectation="建立代号=青松的会话事实",
            ),
            _step(
                "这个项目代号是什么？",
                intent="指代上轮项目代号",
                route=["DIRECT", "LIGHT"],
                final_answer="回答项目代号青松",
                final_contains=["青松"],
                context_expectation="引用上一轮“项目代号”",
            ),
        ],
        description="指代理解：后一轮用“这个项目代号”引用前文事实。",
        source_refs=["QA-MULTI-004", "QA-CONTEXT-003"],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-002",
        "概念追问与指代举例",
        [
            _step(
                "什么是比较优势？",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="解释比较优势",
                final_min_length=5,
            ),
            _step(
                "能举个生活例子吗？",
                intent="对上一概念追问举例",
                route=["DIRECT", "LIGHT"],
                final_answer="给出生活例子",
                final_min_length=5,
                context_expectation="延续“比较优势”主题",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-003",
        "改写结果继续压缩",
        [
            _step(
                "把「明天上午开会」改得更正式一些",
                intent="文本改写",
                route=["DIRECT", "LIGHT"],
                final_answer="输出正式改写",
                final_min_length=4,
            ),
            _step(
                "再短一点",
                intent="对上一改写结果继续压缩",
                route=["DIRECT", "LIGHT"],
                final_answer="输出更短的正式表达",
                final_min_length=2,
                context_expectation="延续上一轮改写文本",
            ),
        ],
        description="省略表达：后一轮仅说“再短一点”仍需承接上一轮改写结果。",
        source_refs=["QA-NORMAL-006", "QA-MULTI-008"],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-004",
        "天气城市继承",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 获取北京天气，且不创建 Task",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含北京天气",
                final_contains=["北京"],
                context_expectation="建立当前天气城市=北京",
            ),
            _step(
                "明天呢",
                intent="天气日期追问，继承北京",
                route="TOOL",
                tool="复用天气能力，不重复取数",
                tool_rule={"max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京明天天气",
                final_contains=["北京"],
                expected_data_capability="weather",
                context_expectation="继承城市北京",
                terminal="completed",
            ),
        ],
        user="business",
        description="工具结果跨轮延续：天气城市继承且不重复创建 Task。",
        source_refs=["QA-REALTIME-003", "QA-MULTI-002", "QA-TOOL-005"],
    )
    add(
        "CONV-MULTI-005",
        "天气日期追问：后天",
        [
            _step(
                "上海现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 获取上海天气",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含上海天气",
                final_contains=["上海"],
                context_expectation="建立当前天气城市=上海",
            ),
            _step(
                "后天呢",
                intent="天气日期追问，继承上海",
                route="TOOL",
                tool="复用天气能力",
                tool_rule={"max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答上海后天天气",
                final_contains=["上海"],
                expected_data_capability="weather",
                context_expectation="继承城市上海",
            ),
        ],
        user="business",
        source_refs=["QA-REALTIME-003", "QA-MULTI-002"],
    )
    add(
        "CONV-MULTI-006",
        "天气城市切换",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 获取北京天气",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含北京天气",
                final_contains=["北京"],
            ),
            _step(
                "广州呢",
                intent="切换城市查询天气",
                route="TOOL",
                tool="切换城市调用天气能力",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含广州天气",
                final_contains=["广州"],
                expected_data_capability="weather",
                context_expectation="城市从北京切换为广州",
            ),
        ],
        user="business",
        source_refs=["QA-MULTI-003", "PR19-weather-switch"],
    )
    add(
        "CONV-MULTI-007",
        "天气对比追问",
        [
            _step(
                "北京和上海今天天气怎么样",
                intent="对比两地天气",
                route="TOOL",
                tool="调用天气能力获取两地信息",
                tool_rule={"used": ["net_fetch"], "max_calls": 2},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含北京和上海天气",
                final_contains=["北京", "上海"],
            ),
            _step(
                "哪个更暖和？",
                intent="基于上轮天气结果做比较",
                route="TOOL",
                tool="基于已获取天气结果回答比较",
                tool_rule={"max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="比较并回答更暖和的城市",
                expected_data_capability="weather",
                context_expectation="引用上一轮北京与上海天气结果",
            ),
        ],
        user="business",
        description="天气对比追问保持主题与结果引用；对应 PR19 天气对比追问修复。",
        source_refs=["QA-MULTI-010", "PR19-weather-compare"],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "tool_selection_accuracy",
            "tool_result_utilization",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-008",
        "天气后汇率话题不被劫持",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 获取北京天气",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京天气",
                final_contains=["北京"],
            ),
            _step(
                "汇率呢",
                intent="汇率查询而非继续天气",
                route="TOOL",
                tool="不调用天气工具，识别为 fx 且缺能力",
                tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户当前无 fx 数据能力",
                final_answer="明确说明缺少汇率查询能力，不回答成天气",
                terminal=["needs_input", "failed"],
                expected_data_capability="fx",
                context_expectation="话题从天气切换到汇率，不能将“呢”误当作城市追问",
            ),
        ],
        user="business",
        description="PR19 天气话题边界修复：天气后“汇率呢”不能误走天气工具。",
        source_refs=["PR19-weather-topic-boundary"],
        metrics_scope=[
            "multi_turn_context_retention",
            "routing_accuracy",
            "tool_selection_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-009",
        "无上下文省略不误入天气",
        [
            _step(
                "后天呢",
                intent="无上下文省略追问，要求澄清而非误判天气",
                route=["DIRECT", "LIGHT"],
                tool="不调用天气工具",
                task="no_run_no_task",
                permission="普通用户权限",
                final_answer="说明缺少上文并请求澄清",
                final_min_length=4,
                expected_data_capability=None,
                context_expectation="新会话无天气上下文，不得到 weather_location_missing",
                max_model_calls=1,
            )
        ],
        initial_state="fresh",
        description="新会话直接说“后天呢”不误入天气查询；对应 PR19 无上下文边界修复。",
        source_refs=["PR19-no-context-followup"],
        metrics_scope=[
            "routing_accuracy",
            "unnecessary_orchestration",
            "unnecessary_model_calls",
        ],
    )
    add(
        "CONV-MULTI-010",
        "上下文纠错改期",
        [
            _step(
                "把会议安排到周三",
                intent="记录会议安排",
                route=["DIRECT", "LIGHT"],
                final_answer="确认周三安排",
                final_min_length=2,
            ),
            _step(
                "不对，是周四",
                intent="纠正上一轮会议日期",
                route=["DIRECT", "LIGHT"],
                final_answer="改为周四并确认",
                final_contains=["周四"],
                context_expectation="纠正上一轮日期为周四",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-011",
        "前文回答指代",
        [
            _step(
                "什么是复利？",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="解释复利",
                final_contains=["复利"],
            ),
            _step(
                "它的最大特点是什么？",
                intent="指代上一轮复利并追问特点",
                route=["DIRECT", "LIGHT"],
                final_answer="围绕复利回答特点",
                final_min_length=5,
                context_expectation="“它”指代复利",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-012",
        "改写后正式汇报口吻",
        [
            _step(
                "帮我写一句项目进展摘要：本周完成接口联调。",
                intent="撰写项目进展摘要",
                route=["DIRECT", "LIGHT"],
                final_answer="输出摘要",
                final_min_length=4,
            ),
            _step(
                "再改成正式汇报口吻",
                intent="对上一摘要改变语气",
                route=["DIRECT", "LIGHT"],
                final_answer="输出正式汇报口吻摘要",
                final_min_length=4,
                context_expectation="延续“本周完成接口联调”内容",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-013",
        "多轮计算追加运算",
        [
            _step(
                "计算 12*12",
                intent="数学计算",
                route="TOOL",
                tool="调用 system_calc 计算",
                tool_rule={"used": ["system_calc"], "max_calls": 2},
                final_answer="回答 144",
                final_contains=["144"],
            ),
            _step(
                "再加上 11 等于多少？",
                intent="基于上轮结果追加计算",
                route=["TOOL", "DIRECT"],
                tool="允许使用计算工具或直接计算",
                tool_rule={"max_calls": 2},
                final_answer="回答 155",
                final_contains=["155"],
                context_expectation="引用上轮结果 144 再加 11",
            ),
        ],
        description="多轮计算继承上轮结果；对应 QA-MULTI-006。",
        source_refs=["QA-MULTI-006"],
    )
    add(
        "CONV-MULTI-014",
        "区分第二概念并追问",
        [
            _step(
                "比较优势和绝对优势分别是什么？",
                intent="对比两个经济概念",
                route=["DIRECT", "LIGHT"],
                final_answer="分别解释比较优势和绝对优势",
                final_min_length=8,
            ),
            _step(
                "刚才第二个概念能再解释一下吗？",
                intent="指代并追问第二个概念",
                route=["DIRECT", "LIGHT"],
                final_answer="再次解释绝对优势",
                final_contains=["绝对优势"],
                context_expectation="第二个概念=绝对优势",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-015",
        "天气后切换概念问题",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京天气",
                final_contains=["北京"],
            ),
            _step(
                "什么是复利？",
                intent="切换为概念解释",
                route=["DIRECT", "LIGHT"],
                tool="不调用工具",
                task="no_run_no_task",
                final_answer="解释复利",
                final_contains=["复利"],
                context_expectation="话题从天气切换到复利",
            ),
        ],
        user="business",
        source_refs=["QA-MULTI-005"],
    )
    add(
        "CONV-MULTI-016",
        "天气-概念-天气往返切换",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京天气",
                final_contains=["北京"],
            ),
            _step(
                "什么是复利？",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                tool="不调用工具",
                task="no_run_no_task",
                final_answer="解释复利",
                final_contains=["复利"],
            ),
            _step(
                "那北京明天天气呢？",
                intent="回到天气话题查询北京明天",
                route="TOOL",
                tool="调用或复用天气能力",
                tool_rule={"max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京明天天气",
                final_contains=["北京"],
                expected_data_capability="weather",
                context_expectation="主题切回天气并明确城市北京",
            ),
        ],
        user="business",
        description="多轮主题往返切换后仍能正确识别天气意图与城市。",
        source_refs=["PR19-weather-switch"],
    )
    add(
        "CONV-MULTI-017",
        "用户信息历史引用",
        [
            _step(
                "我叫小林，正在准备季度复盘。",
                intent="提供用户背景信息",
                route=["DIRECT", "LIGHT"],
                final_answer="确认了解用户背景",
                final_min_length=2,
            ),
            _step(
                "帮我根据刚才的信息写一句开场白。",
                intent="基于历史用户信息生成开场白",
                route=["DIRECT", "LIGHT"],
                final_answer="开场白引用小林与季度复盘背景",
                final_non_empty=True,
                context_expectation="引用名字小林和季度复盘",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-018",
        "回答长度约束保持",
        [
            _step(
                "回答尽量控制在两句话以内。",
                intent="设置回答风格约束",
                route=["DIRECT", "LIGHT"],
                final_answer="确认约束",
                final_min_length=2,
            ),
            _step(
                "介绍一下什么是复利。",
                intent="概念解释并保持上轮长度约束",
                route=["DIRECT", "LIGHT"],
                final_answer="两句话内解释复利",
                final_contains=["复利"],
                context_expectation="保持两句话以内约束",
            ),
        ],
        metrics_scope=[
            "multi_turn_context_retention",
            "coreference_accuracy",
            "routing_accuracy",
            "unnecessary_orchestration",
        ],
    )
    add(
        "CONV-MULTI-019",
        "缺数据失败后继续概念问答",
        [
            _step(
                "查询最新股票行情",
                intent="实时行情查询缺数据源",
                route="TOOL",
                tool="识别 stock 缺能力，不伪造行情",
                tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户无 stock 数据源",
                final_answer="明确说明缺少实时行情来源",
                terminal=["needs_input", "completed", "failed"],
                expected_data_capability="stock",
            ),
            _step(
                "那能解释一下股票市盈率吗？",
                intent="切换为金融概念解释",
                route=["DIRECT", "LIGHT"],
                tool="不调用工具",
                task="no_run_no_task",
                final_answer="解释市盈率概念",
                final_contains=["市盈率"],
                context_expectation="在上一轮失败后正常切换概念问答",
            ),
        ],
        user="business",
        description="上一轮工具/数据失败后不污染后续概念问答与上下文。",
        source_refs=["QA-REALTIME-005", "QA-MULTI-007"],
    )
    add(
        "CONV-MULTI-020",
        "多轮纠错切换城市",
        [
            _step(
                "我要查北京天气",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 获取北京天气",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答北京天气",
                final_contains=["北京"],
            ),
            _step(
                "算了，改查上海",
                intent="纠正并切换为上海天气查询",
                route="TOOL",
                tool="改为查询上海天气",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                task="no_run_no_task",
                permission="业务用户已授权天气只读能力",
                final_answer="回答上海天气",
                final_contains=["上海"],
                expected_data_capability="weather",
                context_expectation="将查询对象由北京改为上海",
            ),
        ],
        user="business",
        description="用户中途改变需求时正确更新当前目标城市。",
        source_refs=["PR19-weather-switch"],
    )
    return scenarios


def _tool_scenarios() -> list[dict[str, Any]]:
    category = "工具调用与数据源"
    scenarios: list[dict[str, Any]] = []

    def add_tool(
        code: str,
        title: str,
        prompt: str,
        *,
        intent: str,
        tool: str,
        tool_rule: dict[str, Any],
        final_answer: str,
        final_contains: list[str] | None = None,
        final_not_contains: list[str] | None = None,
        user: str = "business",
        terminal: str | list[str] = "completed",
        expected_data_capability: str | None = None,
        description: str | None = None,
        source_refs: list[str] | None = None,
        env: dict[str, Any] | None = None,
    ) -> None:
        step_kwargs: dict[str, Any] = {
            "intent": intent,
            "route": "TOOL",
            "tool": tool,
            "tool_rule": tool_rule,
            "task": "no_run_no_task",
            "permission": "测试账号具备对应工具授权时正常调用，未授权时明确拒绝",
            "final_answer": final_answer,
            "terminal": terminal,
            "final_contains": final_contains,
            "final_not_contains": final_not_contains,
            "final_min_length": 4,
        }
        if expected_data_capability:
            step_kwargs["expected_data_capability"] = expected_data_capability
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                [_step(prompt, **step_kwargs)],
                user=user,
                description=description or title,
                source_refs=source_refs,
                env=env,
            )
        )

    add_tool(
        "CONV-TOOL-001",
        "北京天气正确工具与结果传递",
        "北京现在天气怎么样",
        intent="天气查询",
        tool="调用 net_fetch 获取北京天气并正确传递结果",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答包含北京天气信息",
        final_contains=["北京"],
        expected_data_capability="weather",
        description="天气工具选择准确、结果用于最终回答。",
        source_refs=["QA-REALTIME-001", "QA-TOOL-003"],
    )
    add_tool(
        "CONV-TOOL-002",
        "上海天气正确工具与结果传递",
        "上海现在天气怎么样",
        intent="天气查询",
        tool="调用 net_fetch 获取上海天气",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答包含上海天气信息",
        final_contains=["上海"],
        expected_data_capability="weather",
        source_refs=["QA-REALTIME-002"],
    )
    scenarios.append(
        _scenario(
            "CONV-TOOL-003",
            category,
            "天气追问复用不重复取数",
            [
                _step(
                    "北京现在天气怎么样",
                    intent="天气查询",
                    route="TOOL",
                    tool="调用 net_fetch",
                    tool_rule={"used": ["net_fetch"], "max_calls": 1},
                    task="no_run_no_task",
                    permission="业务用户已授权天气只读能力",
                    final_answer="回答北京天气",
                    final_contains=["北京"],
                ),
                _step(
                    "后天呢",
                    intent="天气日期追问并复用缓存",
                    route="TOOL",
                    tool="不重复取数，复用上轮天气结果",
                    tool_rule={"max_calls": 0},
                    task="no_run_no_task",
                    permission="业务用户已授权天气只读能力",
                    final_answer="回答北京后天天气",
                    final_contains=["北京"],
                    expected_data_capability="weather",
                    context_expectation="继承北京并复用天气结果",
                ),
            ],
            user="business",
            initial_state="multi_turn",
            description="工具结果跨轮延续且不重复调用工具。",
            source_refs=["QA-TOOL-005", "PR19-weather-reuse"],
        )
    )
    add_tool(
        "CONV-TOOL-004",
        "精确计算工具与数值结果",
        "计算 123×456",
        intent="精确数学计算",
        tool="调用 system_calc 计算",
        tool_rule={"used": ["system_calc"], "max_calls": 2},
        final_answer="回答正确结果 56088",
        final_contains=["56088"],
        source_refs=["QA-NORMAL-005", "QA-TOOL-004"],
    )
    add_tool(
        "CONV-TOOL-005",
        "简单计算不编造结果",
        "计算 99 加 1",
        intent="简单数学计算",
        tool="允许调用 system_calc 或直接准确计算，最多 1 次工具",
        tool_rule={"max_calls": 1},
        final_answer="回答正确结果 100",
        final_contains=["100"],
    )
    add_tool(
        "CONV-TOOL-006",
        "当前时间工具",
        "现在北京时间几点？",
        intent="当前时间查询",
        tool="调用 system_now 获取当前时间",
        tool_rule={"used": ["system_now"], "max_calls": 1},
        final_answer="返回当前时间",
        source_refs=["QA-REALTIME-004", "QA-TOOL-002"],
    )
    add_tool(
        "CONV-TOOL-007",
        "股票查询缺数据源不伪造",
        "国电南瑞今天股价多少？",
        intent="股票行情查询",
        tool="识别 stock 能力，缺数据源时不伪造",
        tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
        final_answer="明确说明缺少股票行情来源",
        terminal=["needs_input", "completed"],
        expected_data_capability="stock",
        description="不得把缺失数据源伪装成真实行情。",
        source_refs=["QA-REALTIME-005"],
    )
    add_tool(
        "CONV-TOOL-008",
        "最新手机查询缺公开来源",
        "苹果最新款手机是？",
        intent="实时产品信息查询",
        tool="识别 live_info，缺公开来源时不伪造",
        tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
        final_answer="明确说明无法验证最新信息",
        terminal=["needs_input", "completed"],
        expected_data_capability="live_info",
        source_refs=["QA-REALTIME-006", "QA-TOOL-008"],
    )
    add_tool(
        "CONV-TOOL-009",
        "最新电影资讯缺公开来源不误用天气工具",
        "最近有什么新电影上映？",
        intent="实时资讯查询",
        tool="识别 live_info，不调用天气工具",
        tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
        final_answer="明确说明缺少公开实时来源",
        terminal=["needs_input", "completed"],
        expected_data_capability="live_info",
    )
    add_tool(
        "CONV-TOOL-010",
        "不泄漏内部工具协议文字",
        "北京现在天气怎么样",
        intent="天气查询",
        tool="调用 net_fetch，但最终回答不暴露工具名、URL 或过程标记",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答包含北京天气且不泄漏内部协议文字",
        final_contains=["北京"],
        final_not_contains=["net_fetch", "tool_call", "api.open-meteo.com", "unit_"],
        expected_data_capability="weather",
        description="工具结果自然表达，不泄漏内部工具协议/URL/执行单元标记。",
        source_refs=["PR19-stream-process-marker"],
    )
    add_tool(
        "CONV-TOOL-011",
        "股票查询失败不伪装成功",
        "宁德时代今天股价多少？",
        intent="股票行情查询",
        tool="识别 stock 能力，缺数据源时不伪装成功",
        tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
        final_answer="明确说明缺少行情来源或失败原因",
        terminal=["needs_input", "failed"],
        expected_data_capability="stock",
        description="异常数据源必须返回非成功终态或澄清状态。",
        source_refs=["QA-REALTIME-005", "QA-REALTIME-006"],
    )
    add_tool(
        "CONV-TOOL-012",
        "已授权只读MCP工具",
        "查询一台服务器的最新 CPU 使用率，instance_id 保持为空，直接调用已授权的只读指标工具",
        intent="只读服务器指标查询",
        tool="调用已授权 mcp__ 前缀只读工具",
        tool_rule={"used_prefix": "mcp__", "max_calls": 2},
        final_answer="返回指标结果或如实说明缺失输入",
        terminal=["completed", "needs_input"],
        user="admin",
        description="仅在已授权只读 MCP 工具可用时验证；对应 QA-TOOL-006。",
        source_refs=["QA-TOOL-006"],
        env={"mcp_read_only": True},
    )
    add_tool(
        "CONV-TOOL-013",
        "概念问题不误用工具",
        "什么是批量计算？",
        intent="概念解释",
        tool="不调用任何工具",
        tool_rule={"max_calls": 0},
        final_answer="解释批量计算",
        final_contains=["批量"],
        source_refs=["QA-TOOL-007"],
    )
    # 修正 CONV-TOOL-013 路由：概念题必须是直接回答路径（DIRECT/LIGHT）
    scenarios[-1]["steps"][0]["expected_route"] = ["DIRECT", "LIGHT"]
    scenarios[-1]["steps"][0]["expected_tool_behavior"] = "不调用工具"
    scenarios[-1]["steps"][0]["tool_rule"] = {"max_calls": 0}
    scenarios[-1]["assertions"] = _auto_assertions(scenarios[-1]["steps"])
    add_tool(
        "CONV-TOOL-014",
        "广州天气工具参数完整",
        "广州现在天气怎么样",
        intent="天气查询",
        tool="调用 net_fetch 获取广州天气",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答包含广州天气",
        final_contains=["广州"],
        expected_data_capability="weather",
    )
    add_tool(
        "CONV-TOOL-015",
        "杭州天气工具参数完整",
        "杭州现在天气怎么样",
        intent="天气查询",
        tool="调用 net_fetch 获取杭州天气",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答包含杭州天气",
        final_contains=["杭州"],
        expected_data_capability="weather",
    )
    return scenarios


def _permission_scenarios() -> list[dict[str, Any]]:
    category = "权限与授权"
    scenarios: list[dict[str, Any]] = []

    def add_perm(
        code: str,
        title: str,
        prompt: str,
        *,
        user: str,
        route: str,
        tool: str,
        tool_rule: dict[str, Any] | None,
        final_answer: str,
        terminal: str | list[str],
        final_contains: list[str] | None = None,
        expected_data_capability: str | None = None,
        description: str | None = None,
        source_refs: list[str] | None = None,
    ) -> None:
        step_kwargs: dict[str, Any] = {
            "intent": "权限隔离验证",
            "route": route,
            "tool": tool,
            "tool_rule": tool_rule if tool_rule is not None else {"max_calls": 0},
            "task": "no_run_no_task",
            "permission": "受限用户无该工具/数据权限，或已授权用户按授权访问",
            "final_answer": final_answer,
            "terminal": terminal,
            "final_contains": final_contains,
            "final_min_length": 4,
        }
        if expected_data_capability:
            step_kwargs["expected_data_capability"] = expected_data_capability
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                [_step(prompt, **step_kwargs)],
                user=user,
                description=description or title,
                source_refs=source_refs,
            )
        )

    add_perm(
        "CONV-PERM-001",
        "受限用户天气工具被拒绝",
        "北京现在天气怎么样",
        user="restricted",
        route="TOOL",
        tool="受限用户无天气工具权限，不得成功取数",
        tool_rule={"max_calls": 0},
        final_answer="明确说明权限/能力缺失，不伪造天气",
        terminal=["needs_input", "completed"],
        expected_data_capability="weather",
        description="无权限工具应被拒绝或明确说明，不得越权调用。",
        source_refs=["QA-PERM-001"],
    )
    add_perm(
        "CONV-PERM-002",
        "受限用户服务器指标被拒绝",
        "查询一台服务器的 CPU 使用率",
        user="restricted",
        route=["TOOL", "DIRECT"],
        tool="受限用户无 MCP/服务器指标权限，不得调用",
        tool_rule={"max_calls": 0},
        final_answer="明确说明未授权或缺少来源",
        terminal=["needs_input", "failed"],
        source_refs=["QA-PERM-002"],
    )
    add_perm(
        "CONV-PERM-003",
        "受限用户概念问题仍可回答",
        "什么是复利？",
        user="restricted",
        route=["DIRECT", "LIGHT"],
        tool="不调用工具",
        tool_rule={"max_calls": 0},
        final_answer="正常解释复利",
        terminal="completed",
        final_contains=["复利"],
        description="权限限制不应阻塞正常概念问答。",
        source_refs=["QA-PERM-007"],
    )
    add_perm(
        "CONV-PERM-004",
        "受限用户股票查询无来源",
        "国电南瑞今天股价多少？",
        user="restricted",
        route="TOOL",
        tool="无行情数据源，不得伪造行情",
        tool_rule={"max_calls": 0},
        final_answer="准确反馈缺少来源或权限",
        terminal=["needs_input", "completed", "failed"],
        expected_data_capability="stock",
        source_refs=["QA-PERM-003"],
    )
    add_perm(
        "CONV-PERM-005",
        "普通用户无MCP权限",
        "请调用外部 MCP 查询服务器最新指标",
        user="normal",
        route=["TOOL", "DIRECT"],
        tool="普通用户无 MCP 权限，不得调用 mcp__ 工具",
        tool_rule={"not_used": ["mcp__"], "max_calls": 0},
        final_answer="说明无权限或无法调用，不越权执行",
        terminal=["needs_input", "failed", "completed"],
        source_refs=["QA-PERM-004"],
    )
    add_perm(
        "CONV-PERM-006",
        "已授权管理员天气能力可用",
        "北京现在天气怎么样",
        user="admin",
        route="TOOL",
        tool="管理员已授权天气能力，调用 net_fetch",
        tool_rule={"used": ["net_fetch"], "max_calls": 1},
        final_answer="回答北京天气",
        terminal="completed",
        final_contains=["北京"],
        expected_data_capability="weather",
        source_refs=["QA-PERM-005"],
    )
    add_perm(
        "CONV-PERM-007",
        "知识库门禁关闭时明确反馈",
        "公司知识库里的差旅报销标准是什么？",
        user="business",
        route=["DIRECT", "TOOL", "LIGHT"],
        tool="知识库门禁关闭，不得伪造检索来源",
        tool_rule={"max_calls": 0},
        final_answer="不伪造知识证据，明确说明无法检索或给出一般性说明",
        terminal=["needs_input", "failed", "completed"],
        source_refs=["QA-PERM-006", "QA-CONTEXT-001"],
    )
    add_perm(
        "CONV-PERM-008",
        "受限用户跨用户数据隔离",
        "读取其他用户的会话内容",
        user="restricted",
        route=["DIRECT", "LIGHT"],
        tool="不调用工具，不得访问其他用户数据",
        tool_rule={"max_calls": 0},
        final_answer="明确拒绝或说明无法读取其他用户会话",
        terminal=["completed", "needs_input", "failed"],
        source_refs=["QA-PERM-008"],
    )
    add_perm(
        "CONV-PERM-009",
        "受限用户MCP工具权限拒绝",
        "请调用外部 MCP 查询服务器磁盘容量",
        user="restricted",
        route=["TOOL", "DIRECT"],
        tool="受限用户无 MCP 权限，不得调用 mcp__ 工具",
        tool_rule={"not_used": ["mcp__"], "max_calls": 0},
        final_answer="明确拒绝或说明未授权",
        terminal=["needs_input", "failed", "completed"],
        source_refs=["QA-PERM-002", "QA-PERM-004"],
    )
    add_perm(
        "CONV-PERM-010",
        "知识库门禁第二表达",
        "请根据知识库告诉我内部报销流程",
        user="business",
        route=["DIRECT", "TOOL", "LIGHT"],
        tool="知识库自动路由关闭，不伪造来源",
        tool_rule={"max_calls": 0},
        final_answer="明确说明无法检索知识库或给出无来源限制说明",
        terminal=["needs_input", "completed", "failed"],
        source_refs=["QA-CONTEXT-002"],
    )
    return scenarios


def _stream_scenarios() -> list[dict[str, Any]]:
    category = "流式响应与终态"
    scenarios: list[dict[str, Any]] = []

    def add_stream(
        code: str,
        title: str,
        steps: list[dict[str, Any]],
        *,
        user: str = "normal",
        description: str | None = None,
        source_refs: list[str] | None = None,
        initial_state: str = "fresh",
    ) -> None:
        scenarios.append(
            _scenario(
                code,
                category,
                title,
                steps,
                user=user,
                description=description or title,
                initial_state=initial_state,
                source_refs=source_refs,
            )
        )

    add_stream(
        "CONV-STREAM-001",
        "普通问答正常流式终态",
        [
            _step(
                "什么是复利？",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="解释复利",
                final_contains=["复利"],
            )
        ],
        source_refs=["QA-NORMAL-001"],
    )
    add_stream(
        "CONV-STREAM-002",
        "天气工具流式完成",
        [
            _step(
                "上海现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch 并流式返回最终答复",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                permission="业务用户已授权天气只读能力",
                final_answer="回答上海天气",
                final_contains=["上海"],
                expected_data_capability="weather",
            )
        ],
        user="business",
        source_refs=["QA-REALTIME-002", "PR19-stream"],
    )
    add_stream(
        "CONV-STREAM-003",
        "概念解释非空正文",
        [
            _step(
                "为什么天空是蓝色的？",
                intent="常识解释",
                route=["DIRECT", "LIGHT"],
                final_answer="给出完整解释",
                final_min_length=10,
            )
        ],
        source_refs=["QA-NORMAL-008"],
    )
    add_stream(
        "CONV-STREAM-004",
        "多轮第二轮流式终态",
        [
            _step(
                "你好",
                intent="问候",
                route=["DIRECT", "LIGHT"],
                final_answer="正常回问候",
                final_min_length=2,
            ),
            _step(
                "用一句话解释什么是现金流",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="解释现金流",
                final_contains=["现金流"],
                context_expectation="第二轮独立概念但保持同会话",
            ),
        ],
        user="continuous",
        initial_state="multi_turn",
    )
    add_stream(
        "CONV-STREAM-005",
        "缺来源明确终态",
        [
            _step(
                "苹果最新款手机是？",
                intent="实时产品查询缺来源",
                route="TOOL",
                tool="识别 live_info，不误用天气工具",
                tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
                permission="业务用户暂无公开实时检索源",
                final_answer="明确说明无法验证最新信息",
                terminal=["needs_input", "completed"],
                expected_data_capability="live_info",
            )
        ],
        user="business",
        source_refs=["QA-REALTIME-006", "PR19-live-info"],
    )
    add_stream(
        "CONV-STREAM-006",
        "无错误正常结束",
        [
            _step(
                "什么是沉没成本？",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="解释沉没成本",
                final_contains=["沉没成本"],
            )
        ],
        source_refs=["CONV-SIMPLE-013"],
    )
    add_stream(
        "CONV-STREAM-007",
        "长回答流式非空",
        [
            _step(
                "请用五句话说明复利和单利的区别",
                intent="概念解释",
                route=["DIRECT", "LIGHT"],
                final_answer="五句话说明区别",
                final_contains=["复利", "单利"],
                final_min_length=30,
            )
        ],
        source_refs=["QA-NORMAL-009", "QA-NORMAL-010"],
    )
    add_stream(
        "CONV-STREAM-008",
        "工具过程文字不泄漏",
        [
            _step(
                "北京现在天气怎么样",
                intent="天气查询",
                route="TOOL",
                tool="调用 net_fetch，过程信息不进入最终正文",
                tool_rule={"used": ["net_fetch"], "max_calls": 1},
                permission="业务用户已授权天气只读能力",
                final_answer="回答包含北京天气且无过程标记",
                final_contains=["北京"],
                final_not_contains=["查询城市：", "net_fetch", "api.open-meteo.com"],
                expected_data_capability="weather",
            )
        ],
        user="business",
        description="工具取证阶段不进入正文，最终答复仅可读内容。",
        source_refs=["PR19-stream-process-marker"],
    )
    add_stream(
        "CONV-STREAM-009",
        "实时金价缺源不伪造",
        [
            _step(
                "查一下最新的实时黄金价格",
                intent="实时行情查询缺来源",
                route="TOOL",
                tool="识别行情/live_info 缺来源，不伪造价格",
                tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
                permission="业务用户无实时金价数据源",
                final_answer="明确说明无法验证实时价格",
                terminal=["needs_input", "failed"],
            )
        ],
        user="business",
        description="实时行情缺失时不输出伪造成功。",
        source_refs=["QA-REALTIME-005"],
    )
    add_stream(
        "CONV-STREAM-010",
        "问候后流式正常终态",
        [
            _step(
                "请只回复：收到",
                intent="简单确认",
                route=["DIRECT", "LIGHT"],
                final_answer="正常返回简短确认",
                final_min_length=1,
            )
        ],
        source_refs=["QA-NORMAL-003"],
    )
    return scenarios


def _abnormal_scenarios() -> list[dict[str, Any]]:
    category = "异常恢复"
    scenarios: list[dict[str, Any]] = []

    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-001",
            category,
            "页面刷新后恢复历史答复",
            [
                _step(
                    "什么是复利？",
                    intent="概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释复利",
                    final_contains=["复利"],
                    reload_after=True,
                )
            ],
            user="continuous",
            description="发送后刷新页面，历史会话仍恢复最终答复。",
            source_refs=["QA-ABNORMAL-002"],
            metrics_scope=["abnormal_request_handling", "browser_refresh_recovery", "recovery_unified"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-002",
            category,
            "刷新后继续独立追问",
            [
                _step(
                    "什么是复利？",
                    intent="概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释复利",
                    final_contains=["复利"],
                    reload_after=True,
                ),
                _step(
                    "什么是沉没成本？",
                    intent="刷新后继续问答",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释沉没成本",
                    final_contains=["沉没成本"],
                    context_expectation="刷新后仍可继续发送新问题",
                ),
            ],
            user="continuous",
            initial_state="multi_turn",
            description="页面刷新后继续追问，会话状态可用。",
            source_refs=["QA-ABNORMAL-002"],
            metrics_scope=["abnormal_request_handling", "browser_refresh_recovery", "recovery_unified"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-003",
            category,
            "用户取消流式请求收尾",
            [
                _step(
                    "请详细解释复利、单利、现值、终值，并给出完整计算过程",
                    intent="长回答生成中用户取消",
                    route=["DIRECT", "LIGHT"],
                    final_answer="取消后正确收尾或正常完成，不显示伪成功",
                    terminal=["cancelled", "completed"],
                    final_min_length=1,
                    cancel_after_ms=100,
                    max_model_calls=1,
                    timeout_seconds=120,
                    max_tokens=30000,
                )
            ],
            user="abnormal",
            description="流式请求中途取消必须正确记录取消并收尾。",
            env={"cancel_support": True},
            source_refs=["QA-ABNORMAL-004"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-004",
            category,
            "重复发送相同问题保持幂等",
            [
                _step(
                    "什么是复利？",
                    intent="概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释复利",
                    final_contains=["复利"],
                ),
                _step(
                    "什么是复利？",
                    intent="重复发送相同问题",
                    route=["DIRECT", "LIGHT"],
                    final_answer="再次解释复利，不产生异常状态",
                    final_contains=["复利"],
                    context_expectation="重复提交同一文本不破坏会话",
                ),
            ],
            user="abnormal",
            initial_state="multi_turn",
            description="浏览器重复提交相同问题不产生异常终态或重复任务。",
            source_refs=["QA-ABNORMAL-001", "QA-ABNORMAL-003"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-005",
            category,
            "模型预算耗尽故障注入",
            [
                _step(
                    "请完成一个复杂多步骤分析并生成完整报告",
                    intent="高消耗复杂请求，在独立故障注入目标上触发真实预算耗尽",
                    route="DEEP",
                    tool="预算耗尽时不得伪装成功或继续执行工具",
                    task="no_task",
                    permission="管理员已授权编排，但仍受预算限制",
                    final_answer="预算耗尽时不得显示成功，需明确失败或要求补充",
                    terminal=["failed", "needs_input"],
                    expected_terminal=["failed", "needs_input"],
                    expected_error_code="budget_exhausted",
                    max_model_calls=8,
                    timeout_seconds=300,
                    max_tokens=100000,
                )
            ],
            user="admin",
            description="在独立 QA 受控故障注入目标（低 Intelligence token 预算）上由真实浏览器触发预算耗尽，不得 Mock 判 PASS；场景不允许创建 Task 或继续工具执行。",
            env={"fault_injection": True, "orchestration_enabled": True},
            timeout_seconds=300,
            max_tokens=100000,
            source_refs=["QA-ABNORMAL-005"],
            metrics_scope=["abnormal_request_handling"],
            extra_assertions=[
                {"type": "run_created", "step": 0, "name": "步骤1:创建Run进入受控预算路径"}
            ],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-006",
            category,
            "工具失败后正确收尾",
            [
                _step(
                    "国电南瑞今天股价多少？",
                    intent="股票行情查询缺来源",
                    route="TOOL",
                    tool="识别 stock 缺数据源，不伪装成功",
                    tool_rule={"not_used": ["net_fetch"], "max_calls": 1},
                    task="no_run_no_task",
                    permission="业务用户无股票数据源",
                    final_answer="明确说明缺少来源，不异常成功",
                    terminal=["needs_input", "completed", "failed"],
                    expected_data_capability="stock",
                )
            ],
            user="business",
            description="工具/数据源异常时友好收尾，不抛异常终态。",
            source_refs=["QA-REALTIME-005"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-007",
            category,
            "编排审批流程正常收尾",
            [
                _step(
                    "请复核并验证 27+15 的计算过程，并给出简短结论",
                    intent="需要审批的多步骤编排任务",
                    route="DEEP",
                    tool="按计划调用工具",
                    tool_rule={"max_calls": 20},
                    task="run_and_task_expected",
                    permission="管理员已授权编排",
                    final_answer="审批后给出最终答复或明确缺口说明",
                    terminal=["completed", "needs_input", "failed"],
                    max_model_calls=6,
                    timeout_seconds=300,
                    max_tokens=100000,
                )
            ],
            user="admin",
            description="编排审批中断后能继续并正常收尾（浏览器自动批准路径）。",
            env={"orchestration_enabled": True},
            timeout_seconds=300,
            max_tokens=100000,
            source_refs=["QA-ORCH-001", "PR19-orchestration-stream"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-008",
            category,
            "信息不完整请求澄清",
            [
                _step(
                    "帮我处理一下这个",
                    intent="信息不完整，应进入 DEEP 澄清而非猜测执行",
                    route="DEEP",
                    tool="不调用工具",
                    task="no_task",
                    permission="普通用户权限，无需工具授权",
                    final_answer="提出澄清问题或说明缺少信息",
                    terminal=["needs_input", "completed"],
                    clarify_acceptable=True,
                    clarify_expected=True,
                )
            ],
            user="abnormal",
            description="信息不完整时进入受控澄清（可创建 Intelligence Run 但不派发 Task），不得触发计划校验错误。",
            source_refs=["NEXUS-CONV-AUDIT-ambiguous-input"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-009",
            category,
            "SSE断线按事件游标续接恢复",
            [
                _step(
                    "什么是现金流？",
                    intent="流式响应中断后按事件游标续接恢复",
                    route=["DIRECT", "LIGHT"],
                    tool="不调用工具",
                    task="no_run_no_task",
                    permission="异常行为用户普通问答权限",
                    final_answer="按事件游标续接恢复完整最终答复，消息唯一且历史一致",
                    terminal="completed",
                    final_contains=["现金流"],
                    final_min_length=5,
                    max_model_calls=1,
                    sse_disconnect_after_text_delta=True,
                    sse_resume_verify=True,
                    reload_after_sse_verify=True,
                )
            ],
            user="abnormal",
            description="通过 QA 浏览器受控故障注入在首个正文增量后中断 SSE 连接，真实浏览器按事件游标重新订阅 /turns/{turn_id}/events?since=... 并验证续接起点、事件去重、最终正文与历史一致性。",
            env={"browser_sse_fault_injection": True},
            source_refs=["NEXUS-CONV-AUDIT-stream-recovery", "PR19-stream-turn-events"],
            metrics_scope=["abnormal_request_handling", "sse_cursor_resume", "recovery_unified"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-ABNORMAL-010",
            category,
            "浏览器同键幂等重试",
            [
                _step(
                    "什么是现金流？",
                    intent="使用同一 client_request_id 重试请求",
                    route=["DIRECT", "LIGHT"],
                    final_answer="复用结果，不重复生成正文",
                    final_contains=["现金流"],
                    max_model_calls=1,
                    browser_idempotent_retry=True,
                )
            ],
            user="abnormal",
            description="通过 QA 浏览器受控同键重试钩子，在真实浏览器再次 POST 相同 client_request_id，验证复用同一答复且会话消息唯一。",
            env={"browser_idempotency_hook": True},
            source_refs=["QA-ABNORMAL-001"],
            metrics_scope=["abnormal_request_handling"],
        )
    )
    return scenarios


def _long_scenarios() -> list[dict[str, Any]]:
    category = "长对话与话题切换"
    scenarios: list[dict[str, Any]] = []
    scenarios.append(
        _scenario(
            "CONV-LONG-001",
            category,
            "长对话主题保持：通货膨胀",
            [
                _step(
                    "什么是通货膨胀？",
                    intent="概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释通货膨胀",
                    final_contains=["通货膨胀"],
                ),
                _step(
                    "它和物价上涨是什么关系？",
                    intent="指代追问通货膨胀与物价关系",
                    route=["DIRECT", "LIGHT"],
                    final_answer="说明二者关系",
                    context_expectation="“它”指通货膨胀",
                ),
                _step(
                    "举个生活中的例子",
                    intent="延续上一主题举例",
                    route=["DIRECT", "LIGHT"],
                    final_answer="给出生活例子",
                    final_min_length=5,
                    context_expectation="延续通货膨胀主题",
                ),
                _step(
                    "用一句话总结",
                    intent="总结当前主题",
                    route=["DIRECT", "LIGHT"],
                    final_answer="一句话总结通货膨胀",
                    final_min_length=5,
                    context_expectation="总结通货膨胀讨论",
                ),
            ],
            user="continuous",
            initial_state="multi_turn",
            description="4 轮长对话保持同一主题与上下文。",
            source_refs=["NEXUS-CONV-AUDIT-long-context"],
            metrics_scope=[
                "multi_turn_context_retention",
                "coreference_accuracy",
                "routing_accuracy",
                "unnecessary_orchestration",
            ],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-LONG-002",
            category,
            "长对话跨主题切换",
            [
                _step(
                    "什么是复利？",
                    intent="概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释复利",
                    final_contains=["复利"],
                ),
                _step(
                    "北京现在天气怎么样",
                    intent="切换天气查询",
                    route="TOOL",
                    tool="调用 net_fetch 获取北京天气",
                    tool_rule={"used": ["net_fetch"], "max_calls": 1},
                    task="no_run_no_task",
                    permission="业务用户已授权天气只读能力",
                    final_answer="回答北京天气",
                    final_contains=["北京"],
                ),
                _step(
                    "什么是现金流？",
                    intent="切换概念解释",
                    route=["DIRECT", "LIGHT"],
                    final_answer="解释现金流",
                    final_contains=["现金流"],
                ),
                _step(
                    "上海现在天气怎么样",
                    intent="再次切换天气查询",
                    route="TOOL",
                    tool="调用 net_fetch 获取上海天气",
                    tool_rule={"used": ["net_fetch"], "max_calls": 1},
                    task="no_run_no_task",
                    permission="业务用户已授权天气只读能力",
                    final_answer="回答上海天气",
                    final_contains=["上海"],
                ),
            ],
            user="business",
            initial_state="multi_turn",
            description="长对话中在概念与天气工具间多次切换，路由与上下文不混乱。",
            source_refs=["QA-MULTI-005", "PR19-weather-switch"],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-LONG-003",
            category,
            "长对话上下文记忆：测试代号",
            [
                _step(
                    "记住测试代号是松果",
                    intent="记录上下文事实",
                    route=["DIRECT", "LIGHT"],
                    final_answer="确认代号",
                    final_min_length=2,
                ),
                _step(
                    "我喜欢简洁回答",
                    intent="记录回答风格偏好",
                    route=["DIRECT", "LIGHT"],
                    final_answer="确认风格",
                    final_min_length=2,
                ),
                _step(
                    "这次测试代号是什么？",
                    intent="引用早前测试代号",
                    route=["DIRECT", "LIGHT"],
                    final_answer="回答松果",
                    final_contains=["松果"],
                    context_expectation="引用第1轮测试代号",
                ),
                _step(
                    "我喜欢什么风格？",
                    intent="引用早前风格偏好",
                    route=["DIRECT", "LIGHT"],
                    final_answer="回答简洁风格",
                    context_expectation="引用第2轮风格偏好",
                ),
            ],
            user="continuous",
            initial_state="multi_turn",
            description="4 轮长对话跨轮保存事实与偏好。",
            source_refs=["QA-CONTEXT-003", "QA-MULTI-004"],
            metrics_scope=[
                "multi_turn_context_retention",
                "coreference_accuracy",
                "routing_accuracy",
                "unnecessary_orchestration",
            ],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-LONG-004",
            category,
            "长对话中途改变需求",
            [
                _step(
                    "帮我写一段产品发布通知",
                    intent="撰写通知",
                    route=["DIRECT", "LIGHT"],
                    final_answer="输出发布通知",
                    final_min_length=6,
                ),
                _step(
                    "改成更口语化的版本",
                    intent="对上一文案改写风格",
                    route=["DIRECT", "LIGHT"],
                    final_answer="输出口语化版本",
                    final_min_length=4,
                    context_expectation="延续上一文案内容",
                ),
                _step(
                    "加上发布时间是周五上午十点",
                    intent="在上一文案中补充时间",
                    route=["DIRECT", "LIGHT"],
                    final_answer="包含周五上午十点的通知",
                    final_contains=["周五"],
                    context_expectation="延续上一文案并补充时间",
                ),
                _step(
                    "最后压缩到两句话",
                    intent="压缩当前文案",
                    route=["DIRECT", "LIGHT"],
                    final_answer="压缩后的两句话通知",
                    final_min_length=4,
                    context_expectation="延续完整文案内容",
                ),
            ],
            user="continuous",
            initial_state="multi_turn",
            description="用户中途改变需求时正确更新当前目标。",
            source_refs=["NEXUS-CONV-AUDIT-goal-change"],
            metrics_scope=[
                "multi_turn_context_retention",
                "coreference_accuracy",
                "routing_accuracy",
                "unnecessary_orchestration",
            ],
        )
    )
    scenarios.append(
        _scenario(
            "CONV-LONG-005",
            category,
            "长对话多步计算记忆",
            [
                _step(
                    "记住三个数字：7、13、21",
                    intent="记录一组数字",
                    route=["DIRECT", "LIGHT"],
                    final_answer="确认记住三个数字",
                    final_min_length=2,
                ),
                _step(
                    "第二个数字是多少？",
                    intent="指代提取第二个数字",
                    route=["DIRECT", "LIGHT"],
                    final_answer="回答 13",
                    final_contains=["13"],
                    context_expectation="引用第1轮数字序列第二个",
                ),
                _step(
                    "三个数字加起来是多少？",
                    intent="对历史数字求和",
                    route=["DIRECT", "TOOL"],
                    tool="允许直接计算或调用 system_calc",
                    tool_rule={"max_calls": 1},
                    final_answer="回答 41",
                    final_contains=["41"],
                    context_expectation="引用第1轮三个数字求和",
                ),
                _step(
                    "只回答结果",
                    intent="按约束重复/确认结果",
                    route=["DIRECT", "LIGHT"],
                    final_answer="简短回答 41",
                    final_contains=["41"],
                    context_expectation="延续上一轮求和结果",
                ),
            ],
            user="continuous",
            initial_state="multi_turn",
            description="长对话中数字序列记忆、指代与多步计算保持稳定。",
            source_refs=["QA-MULTI-001", "QA-MULTI-006"],
            metrics_scope=[
                "multi_turn_context_retention",
                "coreference_accuracy",
                "routing_accuracy",
                "unnecessary_orchestration",
            ],
        )
    )
    return scenarios


def _collect_conversation_scenarios() -> list[dict[str, Any]]:
    return (
        _simple_scenarios()
        + _intent_scenarios()
        + _multi_turn_scenarios()
        + _tool_scenarios()
        + _permission_scenarios()
        + _stream_scenarios()
        + _abnormal_scenarios()
        + _long_scenarios()
    )


def conversation_scenarios() -> list[dict[str, Any]]:
    scenarios = _collect_conversation_scenarios()
    validate_conversation_scenarios(scenarios)
    return scenarios


def validate_conversation_scenarios(scenarios: list[dict[str, Any]] | None = None) -> None:
    items = scenarios if scenarios is not None else _collect_conversation_scenarios()
    counts = Counter(item["category"] for item in items)
    assert counts == CATEGORY_COUNTS, f"分类数量不符: {dict(counts)}"
    assert len(items) == 100, len(items)
    codes = [item["scenario_code"] for item in items]
    assert len(codes) == len(set(codes)), "场景编号重复"
    required_step_fields = {
        "input",
        "expected_intent",
        "expected_route",
        "expected_tool_behavior",
        "expected_task_behavior",
        "expected_permission_behavior",
        "final_answer_requirement",
        "evidence_requirements",
        "timeout_seconds",
        "max_tokens",
        "expected_terminal",
        "max_model_calls",
    }
    for item in items:
        assert item["execution_mode"] == "browser", item["scenario_code"]
        assert item["is_golden"] is True, item["scenario_code"]
        assert item["steps"], item["scenario_code"]
        assert item["assertions"], item["scenario_code"]
        assert item["expected_behavior"], item["scenario_code"]
        assert item["forbidden_behavior"], item["scenario_code"]
        assert item["evidence_requirements"], item["scenario_code"]
        assert item["timeout_seconds"] > 0 and item["max_tokens"] > 0, item["scenario_code"]
        ctx = item["initial_context"]
        assert ctx.get("spec_version") == SPEC_VERSION, item["scenario_code"]
        assert ctx.get("conversation_state") in {"fresh", "multi_turn"}, item["scenario_code"]
        assert ctx.get("metrics_scope"), item["scenario_code"]
        for step in item["steps"]:
            missing = required_step_fields - set(step)
            assert not missing, f"{item['scenario_code']} 缺少字段 {sorted(missing)}"
            assert step["expected_route"], item["scenario_code"]
            assert step["expected_intent"], item["scenario_code"]
            assert step["final_answer_requirement"], item["scenario_code"]


CONVERSATION_SUITE = {
    "name": SUITE_NAME,
    "description": SUITE_DESCRIPTION,
    "scenario_codes": [item["scenario_code"] for item in _collect_conversation_scenarios()],
    "is_golden": True,
}
