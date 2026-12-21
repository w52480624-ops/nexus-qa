from __future__ import annotations

from collections import Counter

from app.seed_data import GOLDEN_SUITE, SIMULATED_USERS, all_scenarios


def test_sixty_golden_scenarios_with_required_distribution():
    scenarios = all_scenarios()
    assert len(scenarios) == 60
    counts = Counter(item["category"] for item in scenarios)
    assert counts == {
        "普通问答": 10,
        "实时信息": 6,
        "连续对话": 10,
        "工具调用": 8,
        "权限授权": 8,
        "Context 与知识库": 6,
        "Task 与复杂编排": 6,
        "异常与恢复": 6,
    }
    assert len(GOLDEN_SUITE["scenario_codes"]) == 60


def test_scenarios_have_unique_codes_and_required_fields():
    scenarios = all_scenarios()
    codes = [item["scenario_code"] for item in scenarios]
    assert len(codes) == len(set(codes))
    for item in scenarios:
        assert item["steps"], item["scenario_code"]
        assert item["assertions"], item["scenario_code"]
        assert item["expected_behavior"], item["scenario_code"]
        assert item["forbidden_behavior"], item["scenario_code"]
        assert item["simulated_user_type"] in {u["user_type"] for u in SIMULATED_USERS}
        assert item["execution_mode"] in {"api", "browser"}
        assert item["timeout_seconds"] > 0
        assert item["max_tokens"] > 0
        assert item["is_golden"] is True


def test_simulated_user_types_cover_six_roles():
    assert {item["user_type"] for item in SIMULATED_USERS} == {
        "normal",
        "continuous",
        "business",
        "restricted",
        "abnormal",
        "admin",
    }
