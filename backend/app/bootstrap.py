from __future__ import annotations

from sqlalchemy import select

from app.config import settings
from app.conversation_seed_data import (
    CONVERSATION_SUITE,
    conversation_scenarios,
)
from app.db import Base, SessionLocal, engine
from app.models import (
    Environment,
    Project,
    QaUser,
    Scenario,
    ScenarioVersion,
    SimulatedUser,
    TestSuite,
)
from app.security import encrypt_secret, hash_password
from app.seed_data import GOLDEN_SUITE, SIMULATED_USERS, all_scenarios


def ensure_schema() -> None:
    Base.metadata.create_all(bind=engine)


def ensure_admin() -> None:
    if not settings.qa_admin_password:
        return
    db = SessionLocal()
    try:
        user = db.scalar(select(QaUser).where(QaUser.email == settings.qa_admin_email))
        if user is None:
            db.add(
                QaUser(
                    email=settings.qa_admin_email,
                    name="QA 管理员",
                    password_hash=hash_password(settings.qa_admin_password),
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()
    finally:
        db.close()


def seed_simulated_users() -> dict[str, SimulatedUser]:
    db = SessionLocal()
    try:
        result: dict[str, SimulatedUser] = {}
        for item in SIMULATED_USERS:
            row = db.scalar(
                select(SimulatedUser).where(
                    SimulatedUser.name == item["name"], SimulatedUser.is_builtin.is_(True)
                )
            )
            if row is None:
                row = SimulatedUser(**item)
                db.add(row)
                db.flush()
            result[item["user_type"]] = row
        db.commit()
        return result
    finally:
        db.close()


def seed_scenarios() -> int:
    db = SessionLocal()
    try:
        created = 0
        for item in all_scenarios():
            existing = db.scalar(
                select(Scenario).where(Scenario.scenario_code == item["scenario_code"])
            )
            if existing is not None:
                continue
            scenario = Scenario(
                scenario_code=item["scenario_code"],
                category=item["category"],
                title=item["title"],
                description=item["description"],
                priority=item["priority"],
                owner="NEXUS QA",
                current_version=1,
                is_golden=item["is_golden"],
            )
            db.add(scenario)
            db.flush()
            user = db.scalar(
                select(SimulatedUser).where(
                    SimulatedUser.user_type == item["simulated_user_type"],
                    SimulatedUser.is_builtin.is_(True),
                )
            )
            db.add(
                ScenarioVersion(
                    scenario_id=scenario.id,
                    version=1,
                    category=item["category"],
                    title=item["title"],
                    description=item["description"],
                    priority=item["priority"],
                    simulated_user_id=user.id if user else None,
                    simulated_user_type=item["simulated_user_type"],
                    tool_permissions=item["tool_permissions"],
                    initial_context=item["initial_context"],
                    steps=item["steps"],
                    expected_behavior=item["expected_behavior"],
                    forbidden_behavior=item["forbidden_behavior"],
                    assertions=item["assertions"],
                    evaluations=item["evaluations"],
                    evidence_requirements={
                        "screenshot": True,
                        "nexus_observability": True,
                        "sse_or_network": True,
                    },
                    timeout_seconds=item["timeout_seconds"],
                    max_tokens=item["max_tokens"],
                    execution_mode=item["execution_mode"],
                    is_golden=item["is_golden"],
                    environment_requirements=item["environment_requirements"],
                    created_by="system",
                )
            )
            created += 1
        suite = db.scalar(select(TestSuite).where(TestSuite.name == GOLDEN_SUITE["name"]))
        if suite is None:
            db.add(TestSuite(**GOLDEN_SUITE))
        db.commit()
        return created
    finally:
        db.close()


def seed_conversation_scenarios() -> int:
    db = SessionLocal()
    try:
        created = 0
        for item in conversation_scenarios():
            existing = db.scalar(
                select(Scenario).where(Scenario.scenario_code == item["scenario_code"])
            )
            if existing is not None:
                continue
            scenario = Scenario(
                scenario_code=item["scenario_code"],
                category=item["category"],
                title=item["title"],
                description=item["description"],
                priority=item["priority"],
                owner="NEXUS QA",
                current_version=1,
                is_golden=item["is_golden"],
            )
            db.add(scenario)
            db.flush()
            user = db.scalar(
                select(SimulatedUser).where(
                    SimulatedUser.user_type == item["simulated_user_type"],
                    SimulatedUser.is_builtin.is_(True),
                )
            )
            db.add(
                ScenarioVersion(
                    scenario_id=scenario.id,
                    version=1,
                    category=item["category"],
                    title=item["title"],
                    description=item["description"],
                    priority=item["priority"],
                    simulated_user_id=user.id if user else None,
                    simulated_user_type=item["simulated_user_type"],
                    tool_permissions=item["tool_permissions"],
                    initial_context=item["initial_context"],
                    steps=item["steps"],
                    expected_behavior=item["expected_behavior"],
                    forbidden_behavior=item["forbidden_behavior"],
                    assertions=item["assertions"],
                    evaluations=item["evaluations"],
                    evidence_requirements=item["evidence_requirements"],
                    timeout_seconds=item["timeout_seconds"],
                    max_tokens=item["max_tokens"],
                    execution_mode=item["execution_mode"],
                    is_golden=item["is_golden"],
                    environment_requirements=item["environment_requirements"],
                    created_by="system",
                )
            )
            created += 1
        suite = db.scalar(select(TestSuite).where(TestSuite.name == CONVERSATION_SUITE["name"]))
        if suite is None:
            db.add(TestSuite(**CONVERSATION_SUITE))
        db.commit()
        return created
    finally:
        db.close()


def _conversation_version_kwargs(item: dict, user_id, version_no: int) -> dict:
    return {
        "version": version_no,
        "category": item["category"],
        "title": item["title"],
        "description": item["description"],
        "priority": item["priority"],
        "simulated_user_id": user_id,
        "simulated_user_type": item["simulated_user_type"],
        "tool_permissions": item["tool_permissions"],
        "initial_context": item["initial_context"],
        "steps": item["steps"],
        "expected_behavior": item["expected_behavior"],
        "forbidden_behavior": item["forbidden_behavior"],
        "assertions": item["assertions"],
        "evaluations": item["evaluations"],
        "evidence_requirements": item["evidence_requirements"],
        "timeout_seconds": item["timeout_seconds"],
        "max_tokens": item["max_tokens"],
        "execution_mode": item["execution_mode"],
        "is_golden": item["is_golden"],
        "environment_requirements": item["environment_requirements"],
        "created_by": "system",
    }


def sync_conversation_scenarios() -> dict[str, int]:
    """按场景版本规则同步 Conversation 专项场景：变更生成新版本而非覆盖历史。"""
    db = SessionLocal()
    try:
        created = updated = unchanged = 0
        for item in conversation_scenarios():
            user = db.scalar(
                select(SimulatedUser).where(
                    SimulatedUser.user_type == item["simulated_user_type"],
                    SimulatedUser.is_builtin.is_(True),
                )
            )
            existing = db.scalar(
                select(Scenario).where(Scenario.scenario_code == item["scenario_code"])
            )
            if existing is None:
                scenario = Scenario(
                    scenario_code=item["scenario_code"],
                    category=item["category"],
                    title=item["title"],
                    description=item["description"],
                    priority=item["priority"],
                    owner="NEXUS QA",
                    current_version=1,
                    is_golden=item["is_golden"],
                )
                db.add(scenario)
                db.flush()
                db.add(
                    ScenarioVersion(
                        scenario_id=scenario.id,
                        **_conversation_version_kwargs(item, user.id if user else None, 1),
                    )
                )
                created += 1
                continue
            current = db.scalar(
                select(ScenarioVersion)
                .where(ScenarioVersion.scenario_id == existing.id)
                .order_by(ScenarioVersion.version.desc())
                .limit(1)
            )
            desired = _conversation_version_kwargs(item, user.id if user else None, 0)
            desired.pop("version", None)
            desired.pop("created_by", None)
            differs = current is None or any(
                getattr(current, key) != value for key, value in desired.items()
            )
            if differs:
                latest_version = current.version if current else 0
                new_version = ScenarioVersion(
                    scenario_id=existing.id,
                    **_conversation_version_kwargs(
                        item, user.id if user else None, latest_version + 1
                    ),
                )
                existing.category = item["category"]
                existing.title = item["title"]
                existing.description = item["description"]
                existing.priority = item["priority"]
                existing.is_golden = item["is_golden"]
                existing.current_version = latest_version + 1
                db.add(new_version)
                updated += 1
            else:
                unchanged += 1
        suite = db.scalar(select(TestSuite).where(TestSuite.name == CONVERSATION_SUITE["name"]))
        if suite is None:
            db.add(TestSuite(**CONVERSATION_SUITE))
        else:
            suite.description = CONVERSATION_SUITE["description"]
            suite.scenario_codes = CONVERSATION_SUITE["scenario_codes"]
            suite.is_golden = True
        db.commit()
        return {"created": created, "updated": updated, "unchanged": unchanged}
    finally:
        db.close()


def seed_default_project_environment() -> Environment:
    db = SessionLocal()
    try:
        project = db.scalar(select(Project).where(Project.name == "NEXUS Agent"))
        if project is None:
            project = Project(
                name="NEXUS Agent",
                description="NEXUS Server Agent 被测项目",
                target_type="nexus",
            )
            db.add(project)
            db.flush()
        env = db.scalar(
            select(Environment).where(
                Environment.project_id == project.id, Environment.name == "NEXUS 开发测试环境"
            )
        )
        if env is None:
            env = Environment(
                project_id=project.id,
                name="NEXUS 开发测试环境",
                base_url=settings.qa_default_nexus_url or "http://127.0.0.1:18084",
                environment_type="development",
                login_email=settings.qa_default_nexus_email,
                login_password_ciphertext=encrypt_secret(
                    settings.qa_default_nexus_password or None
                ),
                observer_email=settings.qa_default_nexus_observer_email
                or settings.qa_default_nexus_email,
                observer_password_ciphertext=encrypt_secret(
                    settings.qa_default_nexus_observer_password
                    or settings.qa_default_nexus_password
                    or None
                ),
                headless=True,
                timeout_seconds=180,
                budget_tokens=100000,
                config={
                    "cross_turn_evidence": True,
                    "repeat_same_request": True,
                    "orchestration_enabled": True,
                    "restricted_user": True,
                    "cancel_support": True,
                    "stock_source_configured": False,
                    "mcp_read_only": settings.qa_default_nexus_mcp == "1",
                    "fault_injection": False,
                    "knowledge_test_kb": False,
                },
                is_default=True,
            )
            db.add(env)
        db.commit()
        db.refresh(env)
        return env
    finally:
        db.close()


def bootstrap_all() -> dict[str, object]:
    ensure_schema()
    ensure_admin()
    users = seed_simulated_users()
    created = seed_scenarios()
    conversation_created = seed_conversation_scenarios()
    env = seed_default_project_environment()
    return {
        "admin_email": settings.qa_admin_email,
        "simulated_users": len(users),
        "scenarios_created": created,
        "conversation_scenarios_created": conversation_created,
        "environment": env.name,
    }


def configure_default_environment_credentials(
    *,
    email: str,
    password: str,
    base_url: str,
    observer_email: str | None = None,
    observer_password: str | None = None,
    target_sha: str | None = None,
    mcp_read_only: bool = False,
    restricted_email: str | None = None,
    restricted_password: str | None = None,
) -> Environment:
    ensure_schema()
    env = seed_default_project_environment()
    db = SessionLocal()
    try:
        row = db.get(Environment, env.id)
        assert row is not None
        row.base_url = base_url.rstrip("/")
        row.login_email = email
        row.login_password_ciphertext = encrypt_secret(password)
        row.observer_email = observer_email or email
        row.observer_password_ciphertext = encrypt_secret(observer_password or password)
        row.target_nexus_sha = target_sha
        config = dict(row.config or {})
        config["mcp_read_only"] = mcp_read_only
        config["repeat_same_request"] = True
        row.config = config
        # 给默认模拟用户分配同一真实测试账号（受限用户由调用方另行更新）
        normal = db.scalar(select(SimulatedUser).where(SimulatedUser.user_type == "normal"))
        if normal is not None and restricted_email:
            normal.nexus_email = email
            normal.nexus_password_ciphertext = encrypt_secret(password)
        restricted = db.scalar(select(SimulatedUser).where(SimulatedUser.user_type == "restricted"))
        if restricted is not None and restricted_email and restricted_password:
            restricted.nexus_email = restricted_email
            restricted.nexus_password_ciphertext = encrypt_secret(restricted_password)
        db.commit()
        db.refresh(row)
        return row
    finally:
        db.close()
