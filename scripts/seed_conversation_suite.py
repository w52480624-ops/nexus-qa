#!/usr/bin/env python3
"""幂等初始化 Conversation 专项 100 个黄金场景与测试集。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.bootstrap import (
    ensure_schema,
    seed_conversation_scenarios,
    seed_simulated_users,
    sync_conversation_scenarios,
)
from app.conversation_seed_data import (
    CATEGORY_COUNTS,
    CONVERSATION_SUITE,
    conversation_scenarios,
    validate_conversation_scenarios,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sync",
        action="store_true",
        help="按场景版本规则同步已有场景变更（生成新 ScenarioVersion，不覆盖历史）",
    )
    args = parser.parse_args()
    scenarios = conversation_scenarios()
    validate_conversation_scenarios(scenarios)
    ensure_schema()
    seed_simulated_users()
    if args.sync:
        result = sync_conversation_scenarios()
        print(
            f"Conversation 专项校验通过：{len(scenarios)} 个场景，分类 {dict(CATEGORY_COUNTS)}；"
            f"同步结果 {result}；测试集 {CONVERSATION_SUITE['name']}"
        )
    else:
        created = seed_conversation_scenarios()
        print(
            f"Conversation 专项校验通过：{len(scenarios)} 个场景，分类 {dict(CATEGORY_COUNTS)}；"
            f"本次新增 {created} 个；测试集 {CONVERSATION_SUITE['name']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
