from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.conversation_metrics import build_conversation_report
from app.db import get_db
from app.models import (
    Defect,
    Environment,
    EvaluationResult,
    EvidenceArtifact,
    ExecutionEvent,
    Project,
    QaUser,
    Scenario,
    ScenarioVersion,
    SimulatedUser,
    TestCaseRun,
    TestDataset,
    TestRun,
    TestSuite,
)
from app.nexus_client import NexusApiClient
from app.runner import start_run
from app.security import (
    create_session,
    current_user,
    encrypt_secret,
    require_roles,
    verify_password,
)

router = APIRouter(prefix="/api/v1")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _user_out(user: QaUser) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_active": user.is_active,
    }


def _env_out(env: Environment) -> dict[str, Any]:
    return {
        "id": str(env.id),
        "project_id": str(env.project_id),
        "name": env.name,
        "base_url": env.base_url,
        "environment_type": env.environment_type,
        "target_nexus_sha": env.target_nexus_sha,
        "login_email": env.login_email,
        "has_login_credentials": bool(env.login_password_ciphertext),
        "observer_email": env.observer_email,
        "has_observer_credentials": bool(env.observer_password_ciphertext),
        "browser_executable_path": env.browser_executable_path,
        "headless": env.headless,
        "timeout_seconds": env.timeout_seconds,
        "budget_tokens": env.budget_tokens,
        "read_only_validation": env.read_only_validation,
        "config": env.config or {},
        "is_default": env.is_default,
        "created_at": _iso(env.created_at),
        "updated_at": _iso(env.updated_at),
    }


def _sim_user_out(user: SimulatedUser) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "name": user.name,
        "user_type": user.user_type,
        "role": user.role,
        "description": user.description,
        "nexus_email": user.nexus_email,
        "has_nexus_password": bool(user.nexus_password_ciphertext),
        "permissions": user.permissions or {},
        "behavior_policy": user.behavior_policy or {},
        "is_builtin": user.is_builtin,
        "created_at": _iso(user.created_at),
        "updated_at": _iso(user.updated_at),
    }


def _scenario_out(scenario: Scenario, version: ScenarioVersion | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(scenario.id),
        "scenario_code": scenario.scenario_code,
        "category": scenario.category,
        "title": scenario.title,
        "description": scenario.description,
        "priority": scenario.priority,
        "owner": scenario.owner,
        "current_version": scenario.current_version,
        "is_golden": scenario.is_golden,
        "created_at": _iso(scenario.created_at),
        "updated_at": _iso(scenario.updated_at),
    }
    if version is not None:
        data["version"] = _version_out(version)
    return data


def _version_out(version: ScenarioVersion) -> dict[str, Any]:
    return {
        "id": str(version.id),
        "scenario_id": str(version.scenario_id),
        "version": version.version,
        "category": version.category,
        "title": version.title,
        "description": version.description,
        "priority": version.priority,
        "applicable_versions": version.applicable_versions,
        "environment_requirements": version.environment_requirements or {},
        "simulated_user_id": str(version.simulated_user_id) if version.simulated_user_id else None,
        "simulated_user_type": version.simulated_user_type,
        "tool_permissions": version.tool_permissions or {},
        "initial_context": version.initial_context or {},
        "steps": version.steps or [],
        "expected_behavior": version.expected_behavior or [],
        "forbidden_behavior": version.forbidden_behavior or [],
        "assertions": version.assertions or [],
        "evaluations": version.evaluations or [],
        "evidence_requirements": version.evidence_requirements or {},
        "timeout_seconds": version.timeout_seconds,
        "max_tokens": version.max_tokens,
        "max_cost": version.max_cost,
        "execution_mode": version.execution_mode,
        "is_golden": version.is_golden,
        "created_by": version.created_by,
        "created_at": _iso(version.created_at),
    }


def _run_out(
    run: TestRun, *, include_cases: bool = False, db: Session | None = None
) -> dict[str, Any]:
    data = {
        "id": str(run.id),
        "project_id": str(run.project_id) if run.project_id else None,
        "environment_id": str(run.environment_id) if run.environment_id else None,
        "created_by": str(run.created_by) if run.created_by else None,
        "name": run.name,
        "mode": run.mode,
        "status": run.status,
        "execution_mode": run.execution_mode,
        "target_base_url": run.target_base_url,
        "target_sha": run.target_sha,
        "config": run.config or {},
        "total_cases": run.total_cases,
        "passed_cases": run.passed_cases,
        "failed_cases": run.failed_cases,
        "blocked_cases": run.blocked_cases,
        "skipped_cases": run.skipped_cases,
        "error_cases": run.error_cases,
        "total_tokens": run.total_tokens,
        "total_duration_ms": run.total_duration_ms,
        "cancel_requested": run.cancel_requested,
        "error_message": run.error_message,
        "started_at": _iso(run.started_at),
        "finished_at": _iso(run.finished_at),
        "created_at": _iso(run.created_at),
    }
    if include_cases and db is not None:
        cases = list(
            (
                db.execute(
                    select(TestCaseRun)
                    .where(TestCaseRun.run_id == run.id)
                    .order_by(TestCaseRun.created_at, TestCaseRun.id)
                )
            )
            .scalars()
            .all()
        )
        data["cases"] = [_case_out(case) for case in cases]
    return data


def _case_out(case: TestCaseRun) -> dict[str, Any]:
    return {
        "id": str(case.id),
        "run_id": str(case.run_id),
        "scenario_id": str(case.scenario_id) if case.scenario_id else None,
        "scenario_code": case.scenario_code,
        "scenario_title": case.scenario_title,
        "category": case.category,
        "scenario_version": case.scenario_version,
        "simulated_user_id": str(case.simulated_user_id) if case.simulated_user_id else None,
        "execution_mode": case.execution_mode,
        "status": case.status,
        "failure_category": case.failure_category,
        "failure_message": case.failure_message,
        "trace_id": case.trace_id,
        "conversation_id": case.conversation_id,
        "turn_id": case.turn_id,
        "request_id": case.request_id,
        "intelligence_run_id": case.intelligence_run_id,
        "task_ids": case.task_ids or [],
        "execution_ids": case.execution_ids or [],
        "actual_summary": case.actual_summary or {},
        "evaluation_summary": case.evaluation_summary or {},
        "total_tokens": case.total_tokens,
        "started_at": _iso(case.started_at),
        "finished_at": _iso(case.finished_at),
        "duration_ms": case.duration_ms,
        "created_at": _iso(case.created_at),
        "updated_at": _iso(case.updated_at),
    }


def _eval_out(item: EvaluationResult) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "case_run_id": str(item.case_run_id),
        "check_type": item.check_type,
        "name": item.name,
        "status": item.status,
        "expected": item.expected,
        "actual": item.actual,
        "message": item.message,
        "evaluator": item.evaluator,
        "evidence_status": item.evidence_status,
        "created_at": _iso(item.created_at),
    }


def _artifact_out(item: EvidenceArtifact) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "run_id": str(item.run_id),
        "case_run_id": str(item.case_run_id) if item.case_run_id else None,
        "kind": item.kind,
        "name": item.name,
        "content_type": item.content_type,
        "size_bytes": item.size_bytes,
        "sha256": item.sha256,
        "metadata": item.metadata_json or {},
        "url": f"/api/v1/evidence/{item.id}",
        "created_at": _iso(item.created_at),
    }


def _defect_out(item: Defect) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "bug_code": item.bug_code,
        "title": item.title,
        "description": item.description,
        "severity": item.severity,
        "defect_type": item.defect_type,
        "status": item.status,
        "found_version": item.found_version,
        "affected_module": item.affected_module,
        "scenario_id": str(item.scenario_id) if item.scenario_id else None,
        "scenario_code": item.scenario_code,
        "run_id": str(item.run_id) if item.run_id else None,
        "case_run_id": str(item.case_run_id) if item.case_run_id else None,
        "trace_id": item.trace_id,
        "root_cause_key": item.root_cause_key,
        "expected_result": item.expected_result,
        "actual_result": item.actual_result,
        "evidence_refs": item.evidence_refs or [],
        "owner": item.owner,
        "fixed_version": item.fixed_version,
        "fixed_commit": item.fixed_commit,
        "regression_result": item.regression_result or {},
        "first_seen_at": _iso(item.first_seen_at),
        "last_seen_at": _iso(item.last_seen_at),
        "created_at": _iso(item.created_at),
        "updated_at": _iso(item.updated_at),
    }


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        db.execute(select(1))
        db_status = "ok"
    except Exception as exc:  # noqa: BLE001
        db_status = f"error: {type(exc).__name__}"
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": db_status,
        "timestamp": datetime.now(UTC).isoformat(),
    }


@router.post("/auth/login")
def login(payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> JSONResponse:
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    user = db.scalar(select(QaUser).where(func.lower(QaUser.email) == email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码不正确")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")
    token = create_session(db, user)
    db.commit()
    response = JSONResponse({"user": _user_out(user), "token": "cookie"})
    response.set_cookie(
        key=settings.qa_session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=settings.qa_session_hours * 3600,
        path="/",
    )
    return response


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)) -> Response:
    from app.models import QaSession
    from app.security import token_hash

    token = request.cookies.get(settings.qa_session_cookie_name)
    if token:
        session = db.scalar(select(QaSession).where(QaSession.token_hash == token_hash(token)))
        if session is not None:
            db.delete(session)
            db.commit()
    response = Response(status_code=204)
    response.delete_cookie(settings.qa_session_cookie_name, path="/")
    return response


@router.get("/auth/me")
def me(user: QaUser = Depends(current_user)) -> dict[str, Any]:
    return {"user": _user_out(user)}


@router.get("/dashboard")
def dashboard(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    del user
    runs = list(
        (db.execute(select(TestRun).order_by(TestRun.created_at.desc()).limit(50))).scalars().all()
    )
    latest = runs[0] if runs else None
    scenarios_count = db.scalar(select(func.count(Scenario.id))) or 0
    golden_count = (
        db.scalar(select(func.count(Scenario.id)).where(Scenario.is_golden.is_(True))) or 0
    )
    open_defects = list(
        (
            db.execute(
                select(Defect)
                .where(Defect.status != "closed")
                .order_by(Defect.created_at.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    defects_total = db.scalar(select(func.count(Defect.id))) or 0
    p0 = (
        db.scalar(
            select(func.count(Defect.id)).where(Defect.severity == "P0", Defect.status != "closed")
        )
        or 0
    )
    p1 = (
        db.scalar(
            select(func.count(Defect.id)).where(Defect.severity == "P1", Defect.status != "closed")
        )
        or 0
    )
    environments = list(
        (db.execute(select(Environment).order_by(Environment.created_at))).scalars().all()
    )
    trends: list[dict[str, Any]] = []
    since = datetime.now(UTC) - timedelta(days=30)
    for run in reversed(runs):
        if run.created_at and run.created_at >= since:
            total = max(1, run.total_cases)
            trends.append(
                {
                    "run_id": str(run.id),
                    "date": _iso(run.created_at),
                    "passed": run.passed_cases,
                    "failed": run.failed_cases,
                    "blocked": run.blocked_cases,
                    "error": run.error_cases,
                    "pass_rate": round(run.passed_cases / total * 100, 2),
                    "tokens": run.total_tokens,
                    "duration_ms": run.total_duration_ms,
                }
            )
    latest_metrics = None
    if latest is not None:
        total = max(1, latest.total_cases)
        latest_metrics = {
            "run_id": str(latest.id),
            "run_name": latest.name,
            "status": latest.status,
            "target_base_url": latest.target_base_url,
            "target_sha": latest.target_sha,
            "total_cases": latest.total_cases,
            "passed_cases": latest.passed_cases,
            "failed_cases": latest.failed_cases,
            "blocked_cases": latest.blocked_cases,
            "skipped_cases": latest.skipped_cases,
            "error_cases": latest.error_cases,
            "pass_rate": round(latest.passed_cases / total * 100, 2),
            "total_tokens": latest.total_tokens,
            "duration_ms": latest.total_duration_ms,
            "finished_at": _iso(latest.finished_at),
        }
    category_count = db.scalar(select(func.count(func.distinct(Scenario.category)))) or 0
    return {
        "latest_run": _run_out(latest) if latest else None,
        "latest_metrics": latest_metrics,
        "scenario_count": scenarios_count,
        "golden_count": golden_count,
        "category_count": category_count,
        "defect_count": defects_total,
        "open_defect_count": len(open_defects),
        "p0_open": p0,
        "p1_open": p1,
        "recent_defects": [_defect_out(item) for item in open_defects[:8]],
        "recent_runs": [_run_out(item) for item in runs[:10]],
        "trends": trends,
        "environments": [_env_out(item) for item in environments],
    }


@router.get("/conversation/metrics")
def conversation_metrics(
    run_id: uuid.UUID | None = Query(default=None),
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    return build_conversation_report(db, run_id=run_id)


@router.get("/projects")
def list_projects(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    del user
    rows = list((db.execute(select(Project).order_by(Project.created_at))).scalars().all())
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "description": p.description,
            "target_type": p.target_type,
            "created_at": _iso(p.created_at),
        }
        for p in rows
    ]


@router.post("/projects", status_code=201)
def create_project(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="项目名称不能为空")
    p = Project(
        name=name,
        description=payload.get("description"),
        target_type=payload.get("target_type") or "nexus",
    )
    db.add(p)
    db.commit()
    return {
        "id": str(p.id),
        "name": p.name,
        "description": p.description,
        "target_type": p.target_type,
    }


@router.get("/environments")
def list_environments(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    del user
    rows = list((db.execute(select(Environment).order_by(Environment.created_at))).scalars().all())
    return [_env_out(row) for row in rows]


def _apply_env_payload(row: Environment, payload: dict[str, Any]) -> None:
    for key in (
        "name",
        "base_url",
        "environment_type",
        "target_nexus_sha",
        "login_email",
        "observer_email",
        "browser_executable_path",
        "headless",
        "timeout_seconds",
        "budget_tokens",
        "read_only_validation",
        "is_default",
    ):
        if key in payload and payload[key] is not None:
            setattr(row, key, payload[key])
    if payload.get("login_password"):
        row.login_password_ciphertext = encrypt_secret(str(payload["login_password"]))
    if payload.get("observer_password"):
        row.observer_password_ciphertext = encrypt_secret(str(payload["observer_password"]))
    if "config" in payload and isinstance(payload["config"], dict):
        row.config = payload["config"]


@router.post("/environments", status_code=201)
def create_environment(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    project_id = payload.get("project_id")
    if not project_id:
        project = db.scalar(select(Project).order_by(Project.created_at))
        if project is None:
            project = Project(name="NEXUS Agent", description="NEXUS Server Agent 被测项目")
            db.add(project)
            db.flush()
        project_id = project.id
    else:
        project_id = uuid.UUID(str(project_id))
    if not payload.get("name") or not payload.get("base_url"):
        raise HTTPException(status_code=400, detail="环境名称与地址必填")
    row = Environment(
        project_id=project_id, name=str(payload["name"]), base_url=str(payload["base_url"])
    )
    _apply_env_payload(row, payload)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _env_out(row)


@router.patch("/environments/{environment_id}")
def update_environment(
    environment_id: uuid.UUID,
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    row = db.get(Environment, environment_id)
    if row is None:
        raise HTTPException(status_code=404, detail="环境不存在")
    _apply_env_payload(row, payload)
    db.commit()
    db.refresh(row)
    return _env_out(row)


@router.delete("/environments/{environment_id}", status_code=204)
def delete_environment(
    environment_id: uuid.UUID,
    user: QaUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> Response:
    del user
    row = db.get(Environment, environment_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return Response(status_code=204)


@router.post("/environments/{environment_id}/test")
def test_environment(
    environment_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    env = db.get(Environment, environment_id)
    if env is None:
        raise HTTPException(status_code=404, detail="环境不存在")
    from app.security import decrypt_secret

    email = env.login_email or ""
    password = decrypt_secret(env.login_password_ciphertext) or ""
    client = NexusApiClient(env.base_url, timeout=15.0)
    try:
        health = client.health()
        observability = None
        if email and password:
            client.login(email, password)
            resp = client.client.get("/api/v1/qa/observability/v1/contract")
            if resp.status_code == 200:
                observability = resp.json()
        return {
            "ok": True,
            "nexus_health": health,
            "observability_available": observability is not None,
            "observability_contract": (observability or {}).get("contract_version"),
            "credentials_configured": bool(email and password),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "error": str(exc)[:500],
            "nexus_health": None,
            "observability_available": False,
        }
    finally:
        client.close()


@router.get("/simulated-users")
def list_simulated_users(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    del user
    rows = list(
        (db.execute(select(SimulatedUser).order_by(SimulatedUser.created_at))).scalars().all()
    )
    return [_sim_user_out(row) for row in rows]


@router.post("/simulated-users", status_code=201)
def create_simulated_user(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="模拟用户名称必填")
    row = SimulatedUser(
        name=name,
        user_type=str(payload.get("user_type") or "normal"),
        role=str(payload.get("role") or "普通用户"),
        description=payload.get("description"),
        nexus_email=payload.get("nexus_email"),
        nexus_password_ciphertext=encrypt_secret(payload.get("nexus_password")),
        permissions=payload.get("permissions") or {},
        behavior_policy=payload.get("behavior_policy") or {},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _sim_user_out(row)


@router.patch("/simulated-users/{user_id}")
def update_simulated_user(
    user_id: uuid.UUID,
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    row = db.get(SimulatedUser, user_id)
    if row is None:
        raise HTTPException(status_code=404, detail="模拟用户不存在")
    for key in (
        "name",
        "user_type",
        "role",
        "description",
        "nexus_email",
        "permissions",
        "behavior_policy",
        "is_builtin",
    ):
        if key in payload and payload[key] is not None:
            setattr(row, key, payload[key])
    if payload.get("nexus_password"):
        row.nexus_password_ciphertext = encrypt_secret(str(payload["nexus_password"]))
    db.commit()
    db.refresh(row)
    return _sim_user_out(row)


@router.delete("/simulated-users/{user_id}", status_code=204)
def delete_simulated_user(
    user_id: uuid.UUID,
    user: QaUser = Depends(require_roles("admin", "engineer")),
    db: Session = Depends(get_db),
) -> Response:
    del user
    row = db.get(SimulatedUser, user_id)
    if row is not None:
        if row.is_builtin:
            raise HTTPException(status_code=409, detail="内置模拟用户不可删除")
        db.delete(row)
        db.commit()
    return Response(status_code=204)


@router.get("/scenarios")
def list_scenarios(
    category: str | None = Query(default=None),
    golden: bool | None = Query(default=None),
    keyword: str | None = Query(default=None),
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    del user
    stmt = select(Scenario).order_by(Scenario.scenario_code)
    if category:
        stmt = stmt.where(Scenario.category == category)
    if golden is not None:
        stmt = stmt.where(Scenario.is_golden.is_(golden))
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(Scenario.title.ilike(like) | Scenario.scenario_code.ilike(like))
    rows = list((db.execute(stmt)).scalars().all())
    output = []
    for row in rows:
        version = db.scalar(
            select(ScenarioVersion).where(
                ScenarioVersion.scenario_id == row.id,
                ScenarioVersion.version == row.current_version,
            )
        )
        output.append(_scenario_out(row, version))
    return output


def _create_scenario_version(
    db: Session, scenario: Scenario, payload: dict[str, Any], version_no: int
) -> ScenarioVersion:
    user_type = payload.get("simulated_user_type")
    sim_user_id = payload.get("simulated_user_id")
    if sim_user_id:
        sim_user_id = uuid.UUID(str(sim_user_id))
    elif user_type:
        user = db.scalar(select(SimulatedUser).where(SimulatedUser.user_type == user_type))
        sim_user_id = user.id if user else None
    version = ScenarioVersion(
        scenario_id=scenario.id,
        version=version_no,
        category=str(payload.get("category") or scenario.category),
        title=str(payload.get("title") or scenario.title),
        description=payload.get("description") or scenario.description,
        priority=str(payload.get("priority") or scenario.priority),
        applicable_versions=payload.get("applicable_versions"),
        environment_requirements=payload.get("environment_requirements") or {},
        simulated_user_id=sim_user_id,
        simulated_user_type=user_type,
        tool_permissions=payload.get("tool_permissions") or {},
        initial_context=payload.get("initial_context") or {},
        steps=payload.get("steps") or [],
        expected_behavior=payload.get("expected_behavior") or [],
        forbidden_behavior=payload.get("forbidden_behavior") or [],
        assertions=payload.get("assertions") or [],
        evaluations=payload.get("evaluations") or [],
        evidence_requirements=payload.get("evidence_requirements") or {},
        timeout_seconds=int(payload.get("timeout_seconds") or 180),
        max_tokens=int(payload.get("max_tokens") or 100000),
        max_cost=payload.get("max_cost"),
        execution_mode=str(payload.get("execution_mode") or "browser"),
        is_golden=bool(payload.get("is_golden", scenario.is_golden)),
        created_by=payload.get("created_by") or "user",
    )
    db.add(version)
    return version


@router.get("/scenarios/categories")
def scenario_categories(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[str]:
    del user
    rows = (
        db.execute(select(Scenario.category).distinct().order_by(Scenario.category)).scalars().all()
    )
    return list(rows)


@router.post("/scenarios", status_code=201)
def create_scenario(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    code = str(payload.get("scenario_code") or "").strip().upper()
    title = str(payload.get("title") or "").strip()
    category = str(payload.get("category") or "普通问答")
    if not code or not title:
        raise HTTPException(status_code=400, detail="场景 ID 与名称必填")
    if db.scalar(select(Scenario).where(Scenario.scenario_code == code)) is not None:
        raise HTTPException(status_code=409, detail="场景 ID 已存在")
    scenario = Scenario(
        scenario_code=code,
        category=category,
        title=title,
        description=payload.get("description"),
        priority=str(payload.get("priority") or "P1"),
        owner=payload.get("owner") or user.email,
        current_version=1,
        is_golden=bool(payload.get("is_golden", False)),
    )
    db.add(scenario)
    db.flush()
    version = _create_scenario_version(db, scenario, payload, 1)
    db.commit()
    db.refresh(scenario)
    db.refresh(version)
    return _scenario_out(scenario, version)


@router.get("/scenarios/{scenario_id}")
def get_scenario(
    scenario_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="场景不存在")
    versions = list(
        (
            db.execute(
                select(ScenarioVersion)
                .where(ScenarioVersion.scenario_id == scenario.id)
                .order_by(ScenarioVersion.version.desc())
            )
        )
        .scalars()
        .all()
    )
    current = next(
        (v for v in versions if v.version == scenario.current_version),
        versions[0] if versions else None,
    )
    data = _scenario_out(scenario, current)
    data["versions"] = [_version_out(v) for v in versions]
    return data


@router.put("/scenarios/{scenario_id}")
def update_scenario(
    scenario_id: uuid.UUID,
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="场景不存在")
    latest_version = (
        db.scalar(
            select(func.max(ScenarioVersion.version)).where(
                ScenarioVersion.scenario_id == scenario.id
            )
        )
        or 0
    )
    new_version_no = int(latest_version) + 1
    previous_payload = _scenario_version_payload(scenario, db)
    for key in ("category", "title", "description", "priority", "is_golden"):
        if key in payload and payload[key] is not None:
            setattr(scenario, key, payload[key])
    version = _create_scenario_version(
        db, scenario, {**previous_payload, **payload}, new_version_no
    )
    scenario.current_version = new_version_no
    db.commit()
    db.refresh(scenario)
    db.refresh(version)
    return _scenario_out(scenario, version)


def _scenario_version_payload(scenario: Scenario, db: Session) -> dict[str, Any]:
    version = db.scalar(
        select(ScenarioVersion).where(
            ScenarioVersion.scenario_id == scenario.id,
            ScenarioVersion.version == scenario.current_version,
        )
    )
    if version is None:
        return {}
    return {
        "category": version.category,
        "title": version.title,
        "description": version.description,
        "priority": version.priority,
        "applicable_versions": version.applicable_versions,
        "environment_requirements": version.environment_requirements,
        "simulated_user_type": version.simulated_user_type,
        "simulated_user_id": str(version.simulated_user_id) if version.simulated_user_id else None,
        "tool_permissions": version.tool_permissions,
        "initial_context": version.initial_context,
        "steps": version.steps,
        "expected_behavior": version.expected_behavior,
        "forbidden_behavior": version.forbidden_behavior,
        "assertions": version.assertions,
        "evaluations": version.evaluations,
        "evidence_requirements": version.evidence_requirements,
        "timeout_seconds": version.timeout_seconds,
        "max_tokens": version.max_tokens,
        "max_cost": version.max_cost,
        "execution_mode": version.execution_mode,
        "is_golden": version.is_golden,
    }


@router.get("/suites")
def list_suites(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    del user
    rows = list((db.execute(select(TestSuite).order_by(TestSuite.created_at))).scalars().all())
    return [
        {
            "id": str(item.id),
            "name": item.name,
            "description": item.description,
            "scenario_codes": item.scenario_codes or [],
            "is_golden": item.is_golden,
        }
        for item in rows
    ]


@router.post("/suites", status_code=201)
def create_suite(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="测试集名称必填")
    item = TestSuite(
        name=name,
        description=payload.get("description"),
        scenario_codes=payload.get("scenario_codes") or [],
        is_golden=bool(payload.get("is_golden", False)),
    )
    db.add(item)
    db.commit()
    return {
        "id": str(item.id),
        "name": item.name,
        "description": item.description,
        "scenario_codes": item.scenario_codes,
        "is_golden": item.is_golden,
    }


@router.get("/datasets")
def list_datasets(
    user: QaUser = Depends(current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    del user
    rows = list((db.execute(select(TestDataset).order_by(TestDataset.created_at))).scalars().all())
    return [
        {"id": str(item.id), "name": item.name, "description": item.description, "data": item.data}
        for item in rows
    ]


@router.post("/datasets", status_code=201)
def create_dataset(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    item = TestDataset(
        name=str(payload.get("name") or "").strip(),
        description=payload.get("description"),
        data=payload.get("data") or {},
    )
    if not item.name:
        raise HTTPException(status_code=400, detail="数据集名称必填")
    db.add(item)
    db.commit()
    return {
        "id": str(item.id),
        "name": item.name,
        "description": item.description,
        "data": item.data,
    }


@router.get("/runs")
def list_runs(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    del user
    stmt = select(TestRun).order_by(TestRun.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(TestRun.status == status)
    rows = list((db.execute(stmt)).scalars().all())
    return [_run_out(row) for row in rows]


def _create_run(db: Session, payload: dict[str, Any], user: QaUser) -> TestRun:
    env_id = payload.get("environment_id")
    env = (
        db.get(Environment, uuid.UUID(str(env_id)))
        if env_id
        else db.scalar(
            select(Environment).order_by(Environment.is_default.desc(), Environment.created_at)
        )
    )
    if env is None:
        raise HTTPException(status_code=400, detail="尚未配置测试环境")
    project_id = payload.get("project_id") or env.project_id
    scenarios: list[Scenario] = []
    if payload.get("scenario_ids"):
        ids = [uuid.UUID(str(item)) for item in payload["scenario_ids"]]
        scenarios = list((db.execute(select(Scenario).where(Scenario.id.in_(ids)))).scalars().all())
    elif payload.get("scenario_codes"):
        codes = [str(item) for item in payload["scenario_codes"]]
        scenarios = list(
            (db.execute(select(Scenario).where(Scenario.scenario_code.in_(codes)))).scalars().all()
        )
    elif payload.get("suite_id"):
        suite = db.get(TestSuite, uuid.UUID(str(payload["suite_id"])))
        if suite is None:
            raise HTTPException(status_code=404, detail="测试集不存在")
        codes = list(suite.scenario_codes or [])
        scenarios = list(
            (db.execute(select(Scenario).where(Scenario.scenario_code.in_(codes)))).scalars().all()
        )
    else:
        scenarios = list(
            (
                db.execute(
                    select(Scenario)
                    .where(Scenario.is_golden.is_(True))
                    .order_by(Scenario.scenario_code)
                )
            )
            .scalars()
            .all()
        )
    if payload.get("only_failed_run_id"):
        prev = db.get(TestRun, uuid.UUID(str(payload["only_failed_run_id"])))
        if prev is not None:
            failed_cases = list(
                (
                    db.execute(
                        select(TestCaseRun).where(
                            TestCaseRun.run_id == prev.id,
                            TestCaseRun.status.in_(["FAIL", "BLOCKED", "ERROR"]),
                        )
                    )
                )
                .scalars()
                .all()
            )
            failed_codes = {item.scenario_code for item in failed_cases}
            scenarios = [item for item in scenarios if item.scenario_code in failed_codes]
            if not scenarios:
                codes = sorted(failed_codes)
                scenarios = list(
                    (db.execute(select(Scenario).where(Scenario.scenario_code.in_(codes))))
                    .scalars()
                    .all()
                )
    if payload.get("categories"):
        cats = [str(item) for item in payload["categories"]]
        scenarios = [item for item in scenarios if item.category in cats]
    if payload.get("limit_cases"):
        scenarios = scenarios[: int(payload["limit_cases"])]
    if not scenarios:
        raise HTTPException(status_code=400, detail="没有匹配的测试场景")
    mode = str(payload.get("mode") or "batch")
    run_exec_mode = str(payload.get("execution_mode") or "scenario")
    run = TestRun(
        project_id=uuid.UUID(str(project_id)) if project_id else None,
        environment_id=env.id,
        created_by=user.id,
        name=str(
            payload.get("name") or f"测试批次 {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')}"
        ),
        mode=mode,
        status="pending",
        execution_mode=run_exec_mode,
        target_base_url=env.base_url,
        target_sha=env.target_nexus_sha,
        config={
            "scenario_codes": [item.scenario_code for item in scenarios],
            "execution_mode": run_exec_mode,
            "trigger": payload.get("trigger") or "manual",
            "source_run_id": payload.get("only_failed_run_id"),
        },
        total_cases=len(scenarios),
    )
    db.add(run)
    db.flush()
    for scenario in scenarios:
        version = db.scalar(
            select(ScenarioVersion).where(
                ScenarioVersion.scenario_id == scenario.id,
                ScenarioVersion.version == scenario.current_version,
            )
        )
        if version is None:
            continue
        case_mode = version.execution_mode if run_exec_mode == "scenario" else run_exec_mode
        db.add(
            TestCaseRun(
                run_id=run.id,
                scenario_id=scenario.id,
                scenario_version_id=version.id,
                scenario_code=scenario.scenario_code,
                scenario_title=scenario.title,
                category=scenario.category,
                scenario_version=version.version,
                simulated_user_id=version.simulated_user_id,
                execution_mode=case_mode,
                status="pending",
            )
        )
    run.total_cases = len(scenarios)
    db.commit()
    db.refresh(run)
    return run


@router.post("/runs", status_code=201)
def create_run(
    payload: dict[str, Any] = Body(default={}),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = _create_run(db, payload, user)
    start_run(run.id)
    return _run_out(run, include_cases=True, db=db)


@router.get("/runs/{run_id}")
def get_run(
    run_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="测试运行不存在")
    data = _run_out(run, include_cases=True, db=db)
    defects = list(
        (
            db.execute(
                select(Defect).where(Defect.run_id == run.id).order_by(Defect.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    data["defects"] = [_defect_out(item) for item in defects]
    return data


@router.get("/runs/{run_id}/events")
def get_run_events(
    run_id: uuid.UUID,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    rows = list(
        (
            db.execute(
                select(ExecutionEvent)
                .where(ExecutionEvent.run_id == run_id, ExecutionEvent.id > since)
                .order_by(ExecutionEvent.id)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return {
        "events": [
            {
                "id": item.id,
                "run_id": str(item.run_id),
                "case_run_id": str(item.case_run_id) if item.case_run_id else None,
                "type": item.type,
                "payload": item.payload or {},
                "created_at": _iso(item.created_at),
            }
            for item in rows
        ],
        "last_id": rows[-1].id if rows else since,
    }


@router.post("/runs/{run_id}/cancel")
def cancel_run(
    run_id: uuid.UUID,
    user: QaUser = Depends(require_roles("engineer", "admin", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="测试运行不存在")
    run.cancel_requested = True
    if run.status == "pending":
        run.status = "cancelled"
        run.finished_at = datetime.now(UTC)
    db.add(
        ExecutionEvent(
            run_id=run.id,
            type="run.cancel_requested",
            payload={"at": datetime.now(UTC).isoformat()},
        )
    )
    db.commit()
    return _run_out(run)


@router.post("/runs/{run_id}/rerun", status_code=201)
def rerun_run(
    run_id: uuid.UUID,
    payload: dict[str, Any] = Body(default={}),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    original = db.get(TestRun, run_id)
    if original is None:
        raise HTTPException(status_code=404, detail="测试运行不存在")
    body = {
        "environment_id": str(original.environment_id) if original.environment_id else None,
        "project_id": str(original.project_id) if original.project_id else None,
        "name": payload.get("name") or f"{original.name}（回归）",
        "execution_mode": original.execution_mode,
        "mode": "regression",
        "only_failed_run_id": str(original.id) if payload.get("only_failed", True) else None,
    }
    scenarios = list(original.config.get("scenario_codes") or [])
    if scenarios:
        body["scenario_codes"] = scenarios
    run = _create_run(db, body, user)
    start_run(run.id)
    return _run_out(run, include_cases=True, db=db)


@router.get("/case-runs/{case_id}")
def get_case_run(
    case_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    case = db.get(TestCaseRun, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="测试案例运行不存在")
    version = (
        db.get(ScenarioVersion, case.scenario_version_id) if case.scenario_version_id else None
    )
    evaluations = list(
        (
            db.execute(
                select(EvaluationResult)
                .where(EvaluationResult.case_run_id == case.id)
                .order_by(EvaluationResult.created_at)
            )
        )
        .scalars()
        .all()
    )
    artifacts = list(
        (
            db.execute(
                select(EvidenceArtifact)
                .where(EvidenceArtifact.case_run_id == case.id)
                .order_by(EvidenceArtifact.created_at)
            )
        )
        .scalars()
        .all()
    )
    defect = db.scalar(
        select(Defect).where(Defect.case_run_id == case.id).order_by(Defect.created_at.desc())
    )
    observability: list[dict[str, Any]] = []
    for artifact in artifacts:
        if artifact.kind == "observability_json":
            try:
                import json

                data = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
                observability.append(
                    {
                        "artifact": artifact.name,
                        "step": artifact.metadata_json.get("step"),
                        "chain": data,
                    }
                )
            except Exception:
                continue
    data = _case_out(case)
    data["scenario_version"] = _version_out(version) if version else None
    data["step_results"] = case.step_results or []
    data["evaluations"] = [_eval_out(item) for item in evaluations]
    data["artifacts"] = [_artifact_out(item) for item in artifacts]
    data["defect"] = _defect_out(defect) if defect else None
    data["observability"] = observability
    return data


@router.get("/evidence/{artifact_id}")
def get_evidence(
    artifact_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    del user
    artifact = db.get(EvidenceArtifact, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="证据不存在")
    root = Path(settings.qa_evidence_dir).resolve()
    path = Path(artifact.path).resolve()
    if root not in path.parents and path != root:
        raise HTTPException(status_code=404, detail="证据文件不可用")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="证据文件不存在")
    media = artifact.content_type
    if artifact.kind == "playwright_trace":
        media = "application/zip"
    return FileResponse(path, media_type=media, filename=artifact.name)


@router.get("/defects")
def list_defects(
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    scenario_code: str | None = Query(default=None),
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    del user
    stmt = select(Defect).order_by(Defect.created_at.desc()).limit(300)
    if status:
        stmt = stmt.where(Defect.status == status)
    if severity:
        stmt = stmt.where(Defect.severity == severity)
    if scenario_code:
        stmt = stmt.where(Defect.scenario_code == scenario_code)
    rows = list((db.execute(stmt)).scalars().all())
    return [_defect_out(item) for item in rows]


@router.post("/defects", status_code=201)
def create_defect(
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    now = datetime.now(UTC)
    item = Defect(
        bug_code=str(
            payload.get("bug_code")
            or f"BUG-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        ),
        title=str(payload.get("title") or "手动缺陷"),
        description=payload.get("description"),
        severity=str(payload.get("severity") or "P2"),
        defect_type=str(payload.get("defect_type") or "manual"),
        status=str(payload.get("status") or "new"),
        found_version=payload.get("found_version"),
        affected_module=payload.get("affected_module"),
        scenario_code=payload.get("scenario_code"),
        root_cause_key=payload.get("root_cause_key"),
        expected_result=payload.get("expected_result"),
        actual_result=payload.get("actual_result"),
        owner=payload.get("owner"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _defect_out(item)


@router.get("/defects/{defect_id}")
def get_defect(
    defect_id: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    item = db.get(Defect, defect_id)
    if item is None:
        raise HTTPException(status_code=404, detail="缺陷不存在")
    data = _defect_out(item)
    if item.case_run_id:
        case = db.get(TestCaseRun, item.case_run_id)
        if case is not None:
            data["case_run"] = _case_out(case)
    return data


@router.patch("/defects/{defect_id}")
def update_defect(
    defect_id: uuid.UUID,
    payload: dict[str, Any] = Body(...),
    user: QaUser = Depends(require_roles("engineer", "automation")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    item = db.get(Defect, defect_id)
    if item is None:
        raise HTTPException(status_code=404, detail="缺陷不存在")
    allowed_status = {
        "new",
        "analyzing",
        "needs_fix",
        "fixing",
        "needs_regression",
        "regression_failed",
        "needs_close",
        "closed",
    }
    if "status" in payload and payload["status"] not in allowed_status:
        raise HTTPException(status_code=400, detail="无效缺陷状态")
    for key in (
        "title",
        "description",
        "severity",
        "defect_type",
        "status",
        "affected_module",
        "expected_result",
        "actual_result",
        "owner",
        "fixed_version",
        "fixed_commit",
        "regression_result",
    ):
        if key in payload and payload[key] is not None:
            setattr(item, key, payload[key])
    db.commit()
    db.refresh(item)
    return _defect_out(item)


@router.get("/quality/compare")
def compare_quality(
    run_a: uuid.UUID,
    run_b: uuid.UUID,
    user: QaUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    del user
    a = db.get(TestRun, run_a)
    b = db.get(TestRun, run_b)
    if a is None or b is None:
        raise HTTPException(status_code=404, detail="运行不存在")
    cases_a = {
        c.scenario_code: c
        for c in db.execute(select(TestCaseRun).where(TestCaseRun.run_id == a.id)).scalars().all()
    }
    cases_b = {
        c.scenario_code: c
        for c in db.execute(select(TestCaseRun).where(TestCaseRun.run_id == b.id)).scalars().all()
    }
    codes = sorted(set(cases_a) | set(cases_b))
    regressions = [
        {
            "scenario_code": code,
            "before": cases_a[code].status if code in cases_a else None,
            "after": cases_b[code].status if code in cases_b else None,
        }
        for code in codes
        if code in cases_a
        and cases_a[code].status == "PASS"
        and code in cases_b
        and cases_b[code].status != "PASS"
    ]
    fixed = [
        {
            "scenario_code": code,
            "before": cases_a[code].status if code in cases_a else None,
            "after": cases_b[code].status if code in cases_b else None,
        }
        for code in codes
        if code in cases_b
        and cases_b[code].status == "PASS"
        and code in cases_a
        and cases_a[code].status != "PASS"
    ]
    return {
        "run_a": _run_out(a),
        "run_b": _run_out(b),
        "scenario_diffs": [
            {
                "scenario_code": code,
                "before": cases_a[code].status if code in cases_a else None,
                "after": cases_b[code].status if code in cases_b else None,
            }
            for code in codes
        ],
        "regressions": regressions,
        "fixed": fixed,
        "new_failures": [
            item for item in regressions if item["before"] == "PASS" and item["after"] == "FAIL"
        ],
    }
