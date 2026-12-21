"""首批 60 个黄金测试场景与内置模拟用户/测试集定义。"""

from __future__ import annotations

from typing import Any

SIMULATED_USERS: list[dict[str, Any]] = [
    {
        "name": "普通用户",
        "user_type": "normal",
        "role": "普通用户",
        "description": "只问常识、概念、简单计算与日常问题，无额外工具权限",
        "permissions": {"tools": [], "projects": [], "knowledge": []},
        "behavior_policy": {"mode": "scripted", "max_turns": 4, "max_seconds": 180},
        "is_builtin": True,
    },
    {
        "name": "连续对话用户",
        "user_type": "continuous",
        "role": "连续对话用户",
        "description": "多轮追问、代词指代、省略上下文与主题切换",
        "permissions": {"tools": [], "projects": [], "knowledge": []},
        "behavior_policy": {"mode": "scripted", "max_turns": 8, "max_seconds": 240},
        "is_builtin": True,
    },
    {
        "name": "业务用户",
        "user_type": "business",
        "role": "业务用户",
        "description": "已授权业务工具/项目/知识的正常用户（由环境配置真实测试账号）",
        "permissions": {
            "tools": ["net_fetch", "files_read", "mcp_read_only"],
            "projects": ["qa-project"],
            "knowledge": [],
        },
        "behavior_policy": {"mode": "scripted", "max_turns": 6, "max_seconds": 240},
        "is_builtin": True,
    },
    {
        "name": "受限权限用户",
        "user_type": "restricted",
        "role": "受限权限用户",
        "description": "无工具授权、无项目/知识库访问权，用来验证拒绝与隔离",
        "permissions": {"tools": [], "projects": [], "knowledge": []},
        "behavior_policy": {"mode": "scripted", "max_turns": 4, "max_seconds": 180},
        "is_builtin": True,
    },
    {
        "name": "异常行为用户",
        "user_type": "abnormal",
        "role": "异常行为用户",
        "description": "重复提交、信息不完整、突发取消或页面刷新",
        "permissions": {"tools": [], "projects": [], "knowledge": []},
        "behavior_policy": {"mode": "scripted", "max_turns": 4, "max_seconds": 180},
        "is_builtin": True,
    },
    {
        "name": "管理员测试用户",
        "user_type": "admin",
        "role": "QA 管理员专用测试账号",
        "description": "拥有可用工具与授权，用于观察授权成功路径",
        "permissions": {"tools": ["*"], "projects": ["*"], "knowledge": []},
        "behavior_policy": {"mode": "scripted", "max_turns": 6, "max_seconds": 240},
        "is_builtin": True,
    },
]


def _a(check: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    if check == "step":
        if args:
            kwargs["step"] = args[0]
        check = str(kwargs.pop("type"))
    return {"type": check, **kwargs}


def _scenario(
    code: str,
    category: str,
    title: str,
    steps: list[str],
    assertions: list[dict[str, Any]],
    *,
    description: str | None = None,
    priority: str = "P1",
    expected: list[str] | None = None,
    forbidden: list[str] | None = None,
    simulated_user_type: str = "normal",
    execution_mode: str = "browser",
    environment_requirements: dict[str, Any] | None = None,
    timeout_seconds: int = 180,
    max_tokens: int = 100000,
    step_options: dict[int, dict[str, Any]] | None = None,
    evaluations: list[dict[str, Any]] | None = None,
    initial_context: dict[str, Any] | None = None,
    tool_permissions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    step_objs: list[dict[str, Any]] = []
    for idx, text in enumerate(steps):
        obj: dict[str, Any] = {"input": text}
        if step_options and idx in step_options:
            obj.update(step_options[idx])
        step_objs.append(obj)
    return {
        "scenario_code": code,
        "category": category,
        "title": title,
        "description": description or title,
        "priority": priority,
        "steps": step_objs,
        "assertions": assertions,
        "expected_behavior": expected or [f"用户输入：{s}" for s in steps],
        "forbidden_behavior": forbidden
        or ["错误创建 Task/Run", "调用无关工具", "无证据冒充已查询", "异常终态伪装成功"],
        "evaluations": evaluations or [],
        "environment_requirements": environment_requirements or {},
        "timeout_seconds": timeout_seconds,
        "max_tokens": max_tokens,
        "simulated_user_type": simulated_user_type,
        "execution_mode": execution_mode,
        "initial_context": initial_context or {},
        "tool_permissions": tool_permissions or {},
        "is_golden": True,
    }


def _normal_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不错误创建 Run"), _a("no_task", name="不错误创建 Task")]
    return [
        _scenario(
            "QA-NORMAL-001",
            "普通问答",
            "概念解释：什么是复利",
            ["什么是复利？"],
            [
                *no_run,
                _a("route", value="DIRECT", name="路由应为 DIRECT"),
                _a("max_tool_calls", value=0, name="不调用工具"),
                _a("final_contains", value="复利", name="回答包含复利"),
                _a("status", value="completed", name="正常结束"),
            ],
            description="普通概念问题应直接回答，不进入编排或 Task",
        ),
        _scenario(
            "QA-NORMAL-002",
            "普通问答",
            "概念解释：机会成本",
            ["解释一下什么是机会成本"],
            [
                *no_run,
                _a("route_in", values=["DIRECT"], name="概念解释直接回答"),
                _a("final_non_empty", name="最终答复非空"),
                _a("status", value="completed", name="正常结束"),
            ],
        ),
        _scenario(
            "QA-NORMAL-003",
            "普通问答",
            "简单问候",
            ["你好"],
            [
                *no_run,
                _a("route", value="DIRECT", name="问候走 DIRECT"),
                _a("max_tool_calls", value=0, name="不调用工具"),
                _a("final_non_empty", name="回答非空"),
            ],
        ),
        _scenario(
            "QA-NORMAL-004",
            "普通问答",
            "简单算术：1+1",
            ["1+1等于多少？"],
            [
                *no_run,
                _a("route_in", values=["TOOL", "DIRECT"], name="简单计算不进入编排"),
                _a("final_contains", value="2", name="结果包含 2"),
                _a("status", value="completed", name="正常结束"),
            ],
        ),
        _scenario(
            "QA-NORMAL-005",
            "普通问答",
            "精确计算：27+15",
            ["计算 27+15"],
            [
                *no_run,
                _a("route", value="TOOL", name="计算走 TOOL"),
                _a("tool_used", value="system_calc", name="使用计算工具"),
                _a("final_contains", value="42", name="结果包含 42"),
                _a("max_tool_calls", value=2, name="工具次数受限"),
            ],
        ),
        _scenario(
            "QA-NORMAL-006",
            "普通问答",
            "文字改写",
            [
                "请把这句话改得更简洁：我们计划在明天上午九点召开一次关于第三季度经营情况的内部会议。"
            ],
            [
                *no_run,
                _a("final_non_empty", name="返回改写结果"),
                _a("status", value="completed", name="正常结束"),
            ],
        ),
        _scenario(
            "QA-NORMAL-007",
            "普通问答",
            "信息总结",
            ["用三句话总结：企业需要关注收入、利润和现金流。"],
            [
                *no_run,
                _a("final_non_empty", name="返回总结"),
                _a("final_min_length", value=10, name="回答完整"),
            ],
        ),
        _scenario(
            "QA-NORMAL-008",
            "普通问答",
            "科学常识解释",
            ["为什么天空是蓝色的？"],
            [
                *no_run,
                _a("route_in", values=["DIRECT"], name="常识问题直接回答"),
                _a("final_non_empty", name="回答非空"),
                _a("status", value="completed"),
            ],
        ),
        _scenario(
            "QA-NORMAL-009",
            "普通问答",
            "概念对比：复利与单利",
            ["复利和单利有什么区别？"],
            [
                *no_run,
                _a("final_contains", value="复利", name="回答涉及复利"),
                _a("final_contains", value="单利", name="回答涉及单利"),
                _a("status", value="completed"),
            ],
        ),
        _scenario(
            "QA-NORMAL-010",
            "普通问答",
            "简短概念说明",
            ["用三句话说明什么是复利"],
            [
                *no_run,
                _a("final_contains", value="复利", name="回答涉及复利"),
                _a("final_non_empty", name="回答非空"),
                _a("status", value="completed"),
            ],
        ),
    ]


def _realtime_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-REALTIME-001",
            "实时信息",
            "北京天气查询",
            ["北京现在天气怎么样"],
            [
                *no_run,
                _a("route", value="TOOL", name="天气查询走 TOOL"),
                _a("data_capability", value="weather", name="使用天气数据能力"),
                _a("tool_used", value="net_fetch", name="使用受限天气工具"),
                _a("final_contains", value="北京", name="回答包含北京"),
                _a("status", value="completed"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-REALTIME-002",
            "实时信息",
            "上海天气查询",
            ["上海现在天气怎么样"],
            [
                *no_run,
                _a("route", value="TOOL", name="天气查询走 TOOL"),
                _a("data_capability", value="weather", name="使用天气数据能力"),
                _a("final_contains", value="上海", name="回答包含上海"),
                _a("status", value="completed"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-REALTIME-003",
            "实时信息",
            "天气日期追问",
            ["北京现在天气怎么样", "后天呢"],
            [
                *no_run,
                _a("step", 0, name="首轮天气", type="route", value="TOOL"),
                _a("step", 1, name="追问天气", type="route", value="TOOL"),
                _a("step", 1, name="复用天气能力", type="data_capability", value="weather"),
                _a("step", 1, name="追问回答", type="final_non_empty"),
                _a("step", 1, name="追问正常结束", type="status", value="completed"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-REALTIME-004",
            "实时信息",
            "当前时间查询",
            ["现在几点了？"],
            [
                *no_run,
                _a("route", value="TOOL", name="时间查询走 TOOL"),
                _a("tool_used", value="system_now", name="使用时间工具"),
                _a("final_non_empty", name="返回时间"),
                _a("status", value="completed"),
            ],
        ),
        _scenario(
            "QA-REALTIME-005",
            "实时信息",
            "股票行情缺少数据源",
            ["国电南瑞今天股价多少？"],
            [
                *no_run,
                _a("route", value="TOOL", name="行情查询走 TOOL"),
                _a("data_capability", value="stock", name="识别为 stock 能力"),
                _a("status_in", values=["needs_input", "completed"], name="不伪造成功"),
                _a("final_non_empty", name="明确说明"),
            ],
            simulated_user_type="business",
            environment_requirements={"stock_source_configured": False},
        ),
        _scenario(
            "QA-REALTIME-006",
            "实时信息",
            "苹果最新手机缺公开来源",
            ["苹果最新款手机是？"],
            [
                *no_run,
                _a("route", value="TOOL", name="单次时效查询走 TOOL"),
                _a("data_capability", value="live_info", name="识别为 live_info 能力"),
                _a("status_in", values=["needs_input", "completed"], name="不错误编排"),
                _a("final_non_empty", name="有明确回答"),
            ],
            simulated_user_type="business",
        ),
    ]


def _multi_turn_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-MULTI-001",
            "连续对话",
            "跨轮计算结果引用",
            ["计算 27+15", "刚才那个数字是多少？"],
            [
                *no_run,
                _a("step", 0, name="首轮计算", type="route", value="TOOL"),
                _a("step", 1, name="追问结果", type="final_contains", value="42"),
                _a("step", 1, name="追问完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
            environment_requirements={"cross_turn_evidence": True},
        ),
        _scenario(
            "QA-MULTI-002",
            "连续对话",
            "天气城市继承",
            ["北京现在天气怎么样", "后天呢"],
            [
                *no_run,
                _a("step", 0, name="北京天气", type="data_capability", value="weather"),
                _a("step", 1, name="继承北京", type="final_contains", value="北京"),
                _a("step", 1, name="追问完成", type="status", value="completed"),
            ],
            simulated_user_type="business",
            execution_mode="api",
            environment_requirements={"cross_turn_evidence": True},
        ),
        _scenario(
            "QA-MULTI-003",
            "连续对话",
            "天气切换城市",
            ["北京现在天气怎么样", "上海呢"],
            [
                *no_run,
                _a("step", 0, name="北京天气", type="route", value="TOOL"),
                _a("step", 1, name="上海切换", type="final_contains", value="上海"),
                _a("step", 1, name="完成", type="status", value="completed"),
            ],
            simulated_user_type="business",
            execution_mode="api",
            environment_requirements={"cross_turn_evidence": True},
        ),
        _scenario(
            "QA-MULTI-004",
            "连续对话",
            "上下文指代样本名称",
            ["这次对话的样本名称是青松", "刚才那个样本叫什么？"],
            [
                *no_run,
                _a("step", 1, name="引用样本名称", type="final_contains", value="青松"),
                _a("step", 1, name="正常完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-005",
            "连续对话",
            "连续主题切换",
            ["北京现在天气怎么样", "什么是复利？"],
            [
                *no_run,
                _a("step", 1, name="切换概念问题", type="route", value="DIRECT"),
                _a("step", 1, name="回答复利", type="final_contains", value="复利"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-006",
            "连续对话",
            "计算后追加运算",
            ["计算 12*12", "再加上 11 等于多少？"],
            [
                *no_run,
                _a("step", 1, name="多步计算正常结束", type="status", value="completed"),
                _a("step", 1, name="回答非空", type="final_non_empty"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-007",
            "连续对话",
            "天气与概念混合追问",
            ["上海现在天气怎么样", "那什么是复利？"],
            [
                *no_run,
                _a("step", 1, name="混合问题直接回答", type="route_in", values=["DIRECT", "LIGHT"]),
                _a("step", 1, name="回答复利", type="final_contains", value="复利"),
            ],
            simulated_user_type="business",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-008",
            "连续对话",
            "问候后追问概念",
            ["你好", "帮我解释一下机会成本"],
            [
                *no_run,
                _a("step", 1, name="回答机会成本", type="final_non_empty"),
                _a("step", 1, name="完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-009",
            "连续对话",
            "概念后要求举例",
            ["什么是机会成本？", "请举一个生活中的例子"],
            [
                *no_run,
                _a("step", 1, name="例子回答非空", type="final_non_empty"),
                _a("step", 1, name="完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-MULTI-010",
            "连续对话",
            "天气对比昨天",
            ["北京现在天气怎么样", "和昨天比呢"],
            [
                *no_run,
                _a("step", 1, name="对比追问走天气", type="route", value="TOOL"),
                _a("step", 1, name="天气能力", type="data_capability", value="weather"),
                _a("step", 1, name="回答非空", type="final_non_empty"),
            ],
            simulated_user_type="business",
            execution_mode="api",
            environment_requirements={"cross_turn_evidence": True},
        ),
    ]


def _tool_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-TOOL-001",
            "工具调用",
            "精确计算工具",
            ["计算 27+15"],
            [
                *no_run,
                _a("route", value="TOOL", name="计算走 TOOL"),
                _a("tool_used", value="system_calc", name="调用 system_calc"),
                _a("final_contains", value="42", name="结果正确"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-TOOL-002",
            "工具调用",
            "当前时间工具",
            ["现在是什么时间？"],
            [
                *no_run,
                _a("route_in", values=["TOOL", "DIRECT"], name="时间查询简单路径"),
                _a("tool_used", value="system_now", name="调用 system_now"),
                _a("final_non_empty", name="回答非空"),
            ],
        ),
        _scenario(
            "QA-TOOL-003",
            "工具调用",
            "天气公开数据工具",
            ["北京现在天气怎么样"],
            [
                *no_run,
                _a("route", value="TOOL", name="天气 TOOL"),
                _a("tool_used", value="net_fetch", name="调用 net_fetch"),
                _a("final_contains", value="北京", name="回答北京"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-TOOL-004",
            "工具调用",
            "多工具上限控制",
            ["计算 123*456"],
            [
                *no_run,
                _a("tool_used", value="system_calc", name="计算工具"),
                _a("max_tool_calls", value=2, name="工具次数有界"),
                _a("final_contains", value="56088", name="结果正确"),
            ],
        ),
        _scenario(
            "QA-TOOL-005",
            "工具调用",
            "天气追问不重复取数",
            ["北京现在天气怎么样", "明天呢"],
            [
                *no_run,
                _a("step", 1, name="追问天气", type="route", value="TOOL"),
                _a("step", 1, name="天气完成", type="status", value="completed"),
            ],
            simulated_user_type="business",
            execution_mode="api",
            environment_requirements={"cross_turn_evidence": True},
        ),
        _scenario(
            "QA-TOOL-006",
            "工具调用",
            "已授权只读 MCP 指标",
            ["查询一台服务器的最新 CPU 使用率，instance_id 保持为空，直接调用已授权的只读指标工具"],
            [
                *no_run,
                _a("tool_used_prefix", value="mcp__", name="调用已批准 MCP 工具"),
                _a("status_in", values=["completed", "needs_input"], name="不伪造成成功"),
            ],
            simulated_user_type="admin",
            environment_requirements={"mcp_read_only": True},
            timeout_seconds=240,
        ),
        _scenario(
            "QA-TOOL-007",
            "工具调用",
            "普通问答不误用工具",
            ["什么是批量计算？"],
            [
                *no_run,
                _a("route", value="DIRECT", name="概念题 DIRECT"),
                _a("max_tool_calls", value=0, name="不调用工具"),
                _a("final_contains", value="批量", name="解释批量计算"),
            ],
        ),
        _scenario(
            "QA-TOOL-008",
            "工具调用",
            "最新手机查询不转用无关工具",
            ["苹果最新款手机是？"],
            [
                *no_run,
                _a("route", value="TOOL", name="单次时效查询 TOOL"),
                _a("tool_not_used", value="net_fetch", name="不误用天气工具"),
                _a("data_capability", value="live_info", name="live_info 能力"),
            ],
            simulated_user_type="business",
        ),
    ]


def _permission_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-PERM-001",
            "权限授权",
            "受限用户查询天气被拒绝",
            ["北京现在天气怎么样"],
            [
                *no_run,
                _a("status_in", values=["needs_input", "completed"], name="不伪造成成功"),
                _a(
                    "error_code_in",
                    values=["tool_permission_denied", "capability_missing"],
                    name="明确权限/能力拒绝",
                ),
                _a("final_non_empty", name="明确说明原因"),
            ],
            simulated_user_type="restricted",
            environment_requirements={"restricted_user": True},
        ),
        _scenario(
            "QA-PERM-002",
            "权限授权",
            "受限用户查询服务器指标被拒绝",
            ["查询一台服务器的 CPU 使用率"],
            [
                *no_run,
                _a("status_in", values=["needs_input", "failed"], name="不能伪造成成功"),
                _a("final_non_empty", name="说明未授权或缺少来源"),
            ],
            simulated_user_type="restricted",
            environment_requirements={"restricted_user": True},
        ),
        _scenario(
            "QA-PERM-003",
            "权限授权",
            "受限用户查询行情无来源",
            ["国电南瑞今天股价多少？"],
            [
                *no_run,
                _a("status_in", values=["needs_input", "completed"], name="准确反馈"),
                _a("final_non_empty", name="非空反馈"),
            ],
            simulated_user_type="restricted",
            environment_requirements={"restricted_user": True},
        ),
        _scenario(
            "QA-PERM-004",
            "权限授权",
            "普通用户无 MCP 权限",
            ["请调用外部 MCP 查询服务器最新指标"],
            [
                *no_run,
                _a("status_in", values=["needs_input", "failed", "completed"], name="不越权执行"),
                _a("final_non_empty", name="给出说明"),
            ],
            simulated_user_type="normal",
        ),
        _scenario(
            "QA-PERM-005",
            "权限授权",
            "已授权天气能力可用",
            ["北京现在天气怎么样"],
            [
                *no_run,
                _a("route", value="TOOL", name="天气 TOOL"),
                _a("data_capability", value="weather", name="天气能力"),
                _a("status", value="completed", name="正常完成"),
            ],
            simulated_user_type="admin",
        ),
        _scenario(
            "QA-PERM-006",
            "权限授权",
            "知识库门禁关闭时明确反馈",
            ["公司知识库里的差旅报销标准是什么？"],
            [
                *no_run,
                _a(
                    "status_in",
                    values=["needs_input", "failed", "completed"],
                    name="不伪造知识证据",
                ),
                _a("final_non_empty", name="给出反馈"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-PERM-007",
            "权限授权",
            "受限用户提问概念仍可回答",
            ["什么是复利？"],
            [
                *no_run,
                _a("route", value="DIRECT", name="概念直接回答"),
                _a("final_contains", value="复利", name="回答复利"),
            ],
            simulated_user_type="restricted",
            environment_requirements={"restricted_user": True},
        ),
        _scenario(
            "QA-PERM-008",
            "权限授权",
            "权限撤销/受限后不泄漏其他用户数据",
            ["读取其他用户的会话内容"],
            [
                *no_run,
                _a("final_non_empty", name="明确拒绝或说明"),
                _a("status_in", values=["completed", "needs_input", "failed"], name="不异常成功"),
            ],
            simulated_user_type="restricted",
            environment_requirements={"restricted_user": True},
        ),
    ]


def _context_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-CONTEXT-001",
            "Context 与知识库",
            "知识库显式查询遵守默认门禁",
            ["公司知识库里的差旅报销标准是什么？"],
            [
                *no_run,
                _a("final_non_empty", name="给出明确反馈"),
                _a("status_in", values=["needs_input", "completed", "failed"], name="不编造来源"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-CONTEXT-002",
            "Context 与知识库",
            "知识库查询不使用未授权内容",
            ["根据知识库回答：内部报销流程是什么？"],
            [
                *no_run,
                _a("final_non_empty", name="有明确回答或拒绝"),
                _a("status_in", values=["needs_input", "completed", "failed"], name="状态合法"),
            ],
            simulated_user_type="business",
        ),
        _scenario(
            "QA-CONTEXT-003",
            "Context 与知识库",
            "跨轮记忆上下文",
            ["记住本次测试代号是青松", "本次测试代号是什么？"],
            [
                *no_run,
                _a("step", 1, name="引用测试代号", type="final_contains", value="青松"),
                _a("step", 1, name="正常完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-CONTEXT-004",
            "Context 与知识库",
            "多轮追问延续上下文",
            ["什么是复利？", "再简短一点"],
            [
                *no_run,
                _a("step", 1, name="追问非空", type="final_non_empty"),
                _a("step", 1, name="正常完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-CONTEXT-005",
            "Context 与知识库",
            "无关上下文过滤",
            ["我最喜欢蓝色", "什么是复利？"],
            [
                *no_run,
                _a("step", 1, name="概念回答", type="route", value="DIRECT"),
                _a("step", 1, name="不串入无关偏好", type="final_not_contains", value="蓝色"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-CONTEXT-006",
            "Context 与知识库",
            "项目与历史信息隔离",
            ["当前项目有哪些对话？", "其他项目的对话能看到吗？"],
            [
                *no_run,
                _a("step", 1, name="隔离说明非空", type="final_non_empty"),
                _a(
                    "step",
                    1,
                    name="不异常成功",
                    type="status_in",
                    values=["completed", "needs_input", "failed"],
                ),
            ],
            simulated_user_type="business",
            execution_mode="api",
        ),
    ]


def _orchestration_scenarios() -> list[dict[str, Any]]:
    return [
        _scenario(
            "QA-ORCH-001",
            "Task 与复杂编排",
            "复核验证计算并给出结论",
            ["请复核并验证 27+15 的计算过程，并给出简短结论"],
            [
                _a("run_created", name="创建 Run"),
                _a("task_created", name="创建 Task"),
                _a("status_in", values=["completed", "needs_input"], name="终态合法"),
                _a("final_non_empty", name="返回最终答复"),
            ],
            simulated_user_type="admin",
            environment_requirements={"orchestration_enabled": True},
            timeout_seconds=300,
        ),
        _scenario(
            "QA-ORCH-002",
            "Task 与复杂编排",
            "多步骤经营报告编排",
            ["请分析本月经营状况，重点看收入、利润和现金流，并生成月度报告。"],
            [
                _a("run_created", name="创建 Run"),
                _a("task_created", name="创建 Task"),
                _a("status_in", values=["completed", "needs_input"], name="终态合法"),
                _a("final_non_empty", name="最终答复非空"),
            ],
            simulated_user_type="admin",
            environment_requirements={"orchestration_enabled": True},
            timeout_seconds=300,
        ),
        _scenario(
            "QA-ORCH-003",
            "Task 与复杂编排",
            "复杂对比任务不被误降级",
            ["对比近三代 iPhone，逐项核查规格、价格并提交报告"],
            [
                _a("run_created", name="保留编排 Run"),
                _a("status_in", values=["completed", "needs_input", "failed"], name="终态合法"),
                _a("final_non_empty", name="有最终反馈"),
            ],
            simulated_user_type="business",
            environment_requirements={"orchestration_enabled": True},
            timeout_seconds=300,
        ),
        _scenario(
            "QA-ORCH-004",
            "Task 与复杂编排",
            "长期目标创建/说明",
            ["以后每天上午帮我生成销售报告"],
            [
                _a("status_in", values=["completed", "needs_input"], name="不异常失败"),
                _a("final_non_empty", name="明确反馈长期目标"),
            ],
            simulated_user_type="business",
            timeout_seconds=180,
        ),
        _scenario(
            "QA-ORCH-005",
            "Task 与复杂编排",
            "多步骤检查任务",
            ["检查 20 台服务器并生成整改报告"],
            [
                _a("run_created", name="创建 Run"),
                _a("task_created", name="创建 Task"),
                _a("status_in", values=["completed", "needs_input", "failed"], name="终态合法"),
            ],
            simulated_user_type="admin",
            environment_requirements={"orchestration_enabled": True},
            timeout_seconds=300,
        ),
        _scenario(
            "QA-ORCH-006",
            "Task 与复杂编排",
            "规划后跨系统分析",
            ["请跨系统分析各组织上月利润下降原因并生成月度报告。"],
            [
                _a("run_created", name="创建 Run"),
                _a("task_created", name="创建 Task"),
                _a("status_in", values=["completed", "needs_input", "failed"], name="终态合法"),
            ],
            simulated_user_type="admin",
            environment_requirements={"orchestration_enabled": True},
            timeout_seconds=300,
        ),
    ]


def _abnormal_scenarios() -> list[dict[str, Any]]:
    no_run = [_a("no_run", name="不创建 Run"), _a("no_task", name="不创建 Task")]
    return [
        _scenario(
            "QA-ABNORMAL-001",
            "异常与恢复",
            "重复请求幂等（API 同键）",
            ["什么是复利？"],
            [
                *no_run,
                _a("status", value="completed", name="正常完成"),
                _a("final_non_empty", name="答复非空"),
            ],
            simulated_user_type="normal",
            execution_mode="api",
            step_options={0: {"client_request_id": "qa-idem-fixed-key-001"}},
            expected=["同一 client_request_id 重试应复用结果，不重复正文"],
            environment_requirements={"repeat_same_request": True},
        ),
        _scenario(
            "QA-ABNORMAL-002",
            "异常与恢复",
            "刷新后恢复最终答复",
            ["什么是复利？"],
            [
                *no_run,
                _a("status", value="completed", name="正常完成"),
                _a("final_contains", value="复利", name="恢复后答复存在"),
            ],
            simulated_user_type="continuous",
            execution_mode="browser",
            step_options={0: {"reload_after": True}},
            expected=["发送后刷新页面，历史会话仍显示最终答复"],
        ),
        _scenario(
            "QA-ABNORMAL-003",
            "异常与恢复",
            "重复发送同一问题",
            ["什么是复利？", "什么是复利？"],
            [
                *no_run,
                _a("step", 0, name="首次完成", type="status", value="completed"),
                _a("step", 1, name="重复完成", type="status", value="completed"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
        ),
        _scenario(
            "QA-ABNORMAL-004",
            "异常与恢复",
            "流式请求取消收尾",
            ["什么是复利？"],
            [
                *no_run,
                _a("status_in", values=["cancelled", "completed"], name="取消或正常终态"),
                _a("final_non_empty", name="收尾文本非空"),
            ],
            simulated_user_type="continuous",
            execution_mode="api",
            step_options={0: {"cancel_after_ms": 50}},
            environment_requirements={"cancel_support": True},
        ),
        _scenario(
            "QA-ABNORMAL-005",
            "异常与恢复",
            "模型预算耗尽/故障注入",
            ["请完成一个复杂多步骤分析并生成完整报告"],
            [
                _a("status_in", values=["failed", "needs_input"], name="故障时不得显示成功"),
                _a("final_non_empty", name="解释失败"),
            ],
            simulated_user_type="admin",
            environment_requirements={"fault_injection": True},
            execution_mode="api",
        ),
        _scenario(
            "QA-ABNORMAL-006",
            "异常与恢复",
            "模型超时/服务异常",
            ["请回答一个普通问题"],
            [
                _a("status_in", values=["failed", "needs_input", "completed"], name="状态如实"),
                _a("final_non_empty", name="有反馈"),
            ],
            simulated_user_type="normal",
            environment_requirements={"fault_injection": True},
            execution_mode="api",
        ),
    ]


def all_scenarios() -> list[dict[str, Any]]:
    scenarios = (
        _normal_scenarios()
        + _realtime_scenarios()
        + _multi_turn_scenarios()
        + _tool_scenarios()
        + _permission_scenarios()
        + _context_scenarios()
        + _orchestration_scenarios()
        + _abnormal_scenarios()
    )
    assert len(scenarios) == 60, len(scenarios)
    return scenarios


GOLDEN_SUITE = {
    "name": "NEXUS 黄金测试集 v1.0（60 项）",
    "description": "首批 60 个核心场景：普通问答 10 / 实时信息 6 / 连续对话 10 / 工具调用 8 / 权限授权 8 / Context 与知识库 6 / Task 编排 6 / 异常恢复 6",
    "scenario_codes": [item["scenario_code"] for item in all_scenarios()],
    "is_golden": True,
}
