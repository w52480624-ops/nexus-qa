from __future__ import annotations

import hashlib
import threading
import traceback
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.adapters import (
    CaseExecutionError,
    run_api_case,
    run_browser_case,
)
from app.config import settings
from app.db import SessionLocal
from app.evaluator import environment_requirements_met, evaluate_case
from app.models import (
    Defect,
    Environment,
    EvaluationResult,
    EvidenceArtifact,
    ExecutionEvent,
    QualitySnapshot,
    ScenarioVersion,
    SimulatedUser,
    TestCaseRun,
    TestRun,
)

_semaphore = threading.BoundedSemaphore(max(1, int(settings.qa_max_concurrency)))
_threads: dict[str, threading.Thread] = {}
_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now(UTC)


def _emit(db, run_id, case_run_id, event_type: str, payload: dict[str, Any]) -> None:
    db.add(
        ExecutionEvent(
            run_id=run_id,
            case_run_id=case_run_id,
            type=event_type,
            payload=payload or {},
        )
    )
    db.commit()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _select_simulated_user(db, version: ScenarioVersion) -> SimulatedUser | None:
    if version.simulated_user_id:
        user = db.get(SimulatedUser, version.simulated_user_id)
        if user is not None:
            return user
    if version.simulated_user_type:
        user = db.scalar(
            select(SimulatedUser)
            .where(SimulatedUser.user_type == version.simulated_user_type)
            .order_by(SimulatedUser.is_builtin.desc(), SimulatedUser.created_at)
        )
        if user is not None:
            return user
    return db.scalar(select(SimulatedUser).order_by(SimulatedUser.is_builtin.desc()))


def _pick_failure_eval(evaluations: list[dict[str, Any]]) -> dict[str, Any] | None:
    for item in evaluations:
        if item.get("status") == "FAIL":
            return item
    for item in evaluations:
        if item.get("status") == "BLOCKED":
            return item
    return None


def _update_defect_for_failure(
    db,
    *,
    case: TestCaseRun,
    run: TestRun,
    environment: Environment | None,
    evaluations: list[dict[str, Any]],
) -> Defect:
    failed = _pick_failure_eval(evaluations)
    failed_names = (
        ",".join(
            sorted(item.get("name", "") for item in evaluations if item.get("status") == "FAIL")
        )
        or "unknown"
    )
    root_key = f"{case.failure_category or 'assertion_failed'}|{case.scenario_code}|{failed_names}"[
        :200
    ]
    defect = db.scalar(
        select(Defect)
        .where(Defect.root_cause_key == root_key, Defect.status != "closed")
        .order_by(Defect.created_at.desc())
    )
    now = _now()
    expected = (failed or {}).get("expected")
    actual = (failed or {}).get("actual")
    if defect is not None:
        defect.last_seen_at = now
        defect.run_id = run.id
        defect.case_run_id = case.id
        defect.trace_id = case.trace_id
        defect.actual_result = f"{failed.get('name')}: {failed.get('message')}\nactual={actual}"[
            :4000
        ]
        refs = list(defect.evidence_refs or [])
        refs.append(
            {
                "run_id": str(run.id),
                "case_run_id": str(case.id),
                "trace_id": case.trace_id,
                "at": now.isoformat(),
            }
        )
        defect.evidence_refs = refs[-20:]
        return defect
    prefix = f"BUG-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    title = f"[NEXUS QA] {case.scenario_code} {case.scenario_title} 失败：{failed.get('name') if failed else case.failure_category}"
    if case.failure_category in {"permission_denied", "security", "routing_error"}:
        severity = "P1"
    elif case.category in {"权限授权", "安全测试"}:
        severity = "P1"
    else:
        severity = "P2"
    defect = Defect(
        bug_code=prefix,
        title=title[:300],
        description=f"场景 {case.scenario_code} v{case.scenario_version} 在 {environment.name if environment else '-'} 执行失败。\n{case.failure_message or ''}"[
            :8000
        ],
        severity=severity,
        defect_type=case.failure_category or "assertion_failed",
        status="new",
        found_version=(
            (environment.target_nexus_sha if environment else None)
            or (run.target_sha or (environment.name if environment else "unknown"))
        ),
        affected_module=case.category,
        scenario_id=case.scenario_id,
        scenario_code=case.scenario_code,
        run_id=run.id,
        case_run_id=case.id,
        trace_id=case.trace_id,
        root_cause_key=root_key,
        expected_result=str(expected)[:2000],
        actual_result=f"{failed.get('name')}: {failed.get('message')}\nactual={actual}"[:4000]
        if failed
        else (case.failure_message or "")[:4000],
        evidence_refs=[
            {
                "run_id": str(run.id),
                "case_run_id": str(case.id),
                "trace_id": case.trace_id,
                "at": now.isoformat(),
            }
        ],
        owner=None,
        created_at=now,
        updated_at=now,
    )
    db.add(defect)
    db.flush()
    return defect


def _update_defect_regression(db, case: TestCaseRun, run: TestRun) -> None:
    defect = db.scalar(
        select(Defect)
        .where(Defect.scenario_code == case.scenario_code, Defect.status != "closed")
        .order_by(Defect.created_at.desc())
    )
    if defect is None:
        return
    defect.regression_result = {
        "run_id": str(run.id),
        "case_run_id": str(case.id),
        "status": case.status,
        "trace_id": case.trace_id,
        "at": _now().isoformat(),
        "passed": case.status == "PASS",
    }
    if case.status == "PASS":
        defect.status = "needs_close"
    elif case.status == "FAIL":
        defect.status = "regression_failed"


def _execute_case(
    *,
    run_id: uuid.UUID,
    case_id: uuid.UUID,
    cancel_check,
) -> None:
    db = SessionLocal()
    try:
        run = db.get(TestRun, run_id)
        case = db.get(TestCaseRun, case_id)
        if run is None or case is None:
            return
        if run.cancel_requested:
            case.status = "SKIPPED"
            case.failure_category = "cancelled"
            case.failure_message = "测试批次已取消"
            case.finished_at = _now()
            db.commit()
            return
        version = (
            db.get(ScenarioVersion, case.scenario_version_id) if case.scenario_version_id else None
        )
        if version is None:
            case.status = "ERROR"
            case.failure_category = "scenario_version_missing"
            case.failure_message = "场景版本不存在"
            case.finished_at = _now()
            db.commit()
            return
        environment = db.get(Environment, run.environment_id) if run.environment_id else None
        if environment is None:
            case.status = "BLOCKED"
            case.failure_category = "environment_missing"
            case.failure_message = "未配置测试环境"
            case.finished_at = _now()
            db.commit()
            return
        met, missing_env = environment_requirements_met(
            dict(version.environment_requirements or {}),
            dict(environment.config or {}),
        )
        if not met:
            message_text = "缺少环境要求: " + ", ".join(missing_env)
            case.started_at = _now()
            case.finished_at = _now()
            case.status = "BLOCKED"
            case.failure_category = "environment_requirement_missing"
            case.failure_message = message_text
            case.evaluation_summary = {
                "passed": 0,
                "failed": 0,
                "blocked": 1,
                "missing_environment": missing_env,
            }
            db.add(
                EvaluationResult(
                    case_run_id=case.id,
                    check_type="environment",
                    name="environment_requirements",
                    status="BLOCKED",
                    expected={"value": version.environment_requirements or {}},
                    actual={"value": {"missing": missing_env}},
                    message="当前测试环境未满足场景要求",
                    evaluator="environment",
                    evidence_status="missing",
                )
            )
            db.add(
                ExecutionEvent(
                    run_id=run.id,
                    case_run_id=case.id,
                    type="case.finished",
                    payload={
                        "status": "BLOCKED",
                        "case_run_id": str(case.id),
                        "scenario_code": case.scenario_code,
                        "failure_category": case.failure_category,
                        "failure_message": message_text,
                    },
                )
            )
            db.commit()
            return
        simulated_user = _select_simulated_user(db, version)
        case.started_at = _now()
        case.status = "running"
        db.commit()
        _emit(
            db,
            run.id,
            case.id,
            "case.started",
            {"case_run_id": str(case.id), "scenario_code": case.scenario_code},
        )
        evidence_root = Path(settings.qa_evidence_dir)
        adapter_kwargs = {
            "environment": environment,
            "simulated_user": simulated_user,
            "version": version,
            "run_id": str(run.id),
            "case_id": str(case.id),
            "evidence_root": evidence_root,
            "cancel_check": cancel_check,
            "event_cb": lambda kind, payload: _emit(db, run.id, case.id, kind, payload),
        }
        result: dict[str, Any] = {}
        failure_category: str | None = None
        failure_message: str | None = None
        status_override: str | None = None
        try:
            if case.execution_mode == "api":
                result = run_api_case(**adapter_kwargs)
            else:
                result = run_browser_case(**adapter_kwargs)
        except CaseExecutionError as exc:
            failure_category = exc.category
            failure_message = str(exc)
            if exc.category == "cancelled":
                status_override = "SKIPPED"
            elif exc.category in {
                "environment_credentials_missing",
                "environment_account_not_ready",
                "observation_missing",
            }:
                status_override = "BLOCKED"
            else:
                status_override = "ERROR"
            result = {"steps": [], "artifacts": [], "console_errors": [], "page_errors": []}
        except Exception as exc:  # noqa: BLE001
            failure_category = "execution_error"
            failure_message = f"{type(exc).__name__}: {exc}"
            status_override = "ERROR"
            result = {"steps": [], "artifacts": [], "console_errors": [], "page_errors": []}
            _emit(
                db,
                run.id,
                case.id,
                "case.error",
                {"error": failure_message, "traceback": traceback.format_exc()[-2000:]},
            )
        steps = list(result.get("steps") or [])
        artifacts = list(result.get("artifacts") or [])
        # 保存证据文件记录
        evidence_ids: list[str] = []
        for artifact in artifacts:
            path = Path(str(artifact.get("path") or ""))
            if not path.is_file():
                continue
            try:
                size = path.stat().st_size
                digest = _sha256_file(path)
            except OSError:
                size, digest = 0, None
            row = EvidenceArtifact(
                run_id=run.id,
                case_run_id=case.id,
                kind=str(artifact.get("kind") or "file"),
                name=str(artifact.get("name") or path.name),
                path=str(path),
                content_type=str(artifact.get("content_type") or "application/octet-stream"),
                size_bytes=size,
                sha256=digest,
                metadata_json={"step": artifact.get("step")},
            )
            db.add(row)
            db.flush()
            evidence_ids.append(str(row.id))
        # 评估
        if status_override is None and steps:
            evaluation = evaluate_case(
                assertions=list(version.assertions or []),
                evaluations=list(version.evaluations or []),
                step_results=steps,
                environment_requirements=dict(version.environment_requirements or {}),
                environment_config=dict(environment.config or {}),
            )
        elif status_override is not None:
            evaluation = {
                "status": status_override,
                "failure_category": failure_category or "execution_error",
                "failure_message": failure_message or "执行失败",
                "evaluations": [
                    {
                        "check_type": "runtime",
                        "name": "case_execution",
                        "status": "FAIL" if status_override == "ERROR" else status_override,
                        "expected": "successful execution",
                        "actual": failure_message,
                        "message": failure_message or "执行失败",
                        "evaluator": "runner",
                        "evidence_status": "observed" if status_override == "ERROR" else "missing",
                    }
                ],
                "summary": {
                    "passed": 0,
                    "failed": 1 if status_override == "ERROR" else 0,
                    "blocked": 1 if status_override == "BLOCKED" else 0,
                },
            }
        else:
            evaluation = evaluate_case(
                assertions=list(version.assertions or []),
                evaluations=list(version.evaluations or []),
                step_results=steps,
                environment_requirements=dict(version.environment_requirements or {}),
                environment_config=dict(environment.config or {}),
            )
            if not steps:
                evaluation["status"] = "ERROR"
                evaluation["failure_category"] = "no_steps_executed"
                evaluation["failure_message"] = "场景未产生任何步骤结果"
        # 写评估结果
        for item in evaluation.get("evaluations") or []:
            db.add(
                EvaluationResult(
                    case_run_id=case.id,
                    check_type=str(item.get("check_type") or "deterministic"),
                    name=str(item.get("name") or "check"),
                    status=str(item.get("status") or "FAIL"),
                    expected=item.get("expected")
                    if isinstance(item.get("expected"), (dict, list))
                    else {"value": item.get("expected")},
                    actual=item.get("actual")
                    if isinstance(item.get("actual"), (dict, list))
                    else {"value": item.get("actual")},
                    message=str(item.get("message") or ""),
                    evaluator=str(item.get("evaluator") or "rules"),
                    evidence_status=str(item.get("evidence_status") or "observed"),
                )
            )
        last_step = steps[-1] if steps else {}
        chain = last_step.get("chain") if isinstance(last_step.get("chain"), dict) else {}
        identity = (chain or {}).get("identity") or {}
        task_ids = sorted(
            {
                *((chain or {}).get("identity") or {}).get("task_ids", []),
                *[
                    tid
                    for s in steps
                    for tid in ((s.get("chain") or {}).get("identity") or {}).get("task_ids", [])
                ],
            }
        )
        execution_ids = sorted(
            {
                *((chain or {}).get("identity") or {}).get("execution_ids", []),
                *[
                    eid
                    for s in steps
                    for eid in ((s.get("chain") or {}).get("identity") or {}).get(
                        "execution_ids", []
                    )
                ],
            }
        )
        tokens = 0
        for step in steps:
            c = step.get("chain") or {}
            fr = c.get("final_response") or {}
            try:
                tokens += int(fr.get("prompt_tokens") or 0) + int(fr.get("completion_tokens") or 0)
            except (TypeError, ValueError):
                pass
        case.status = evaluation["status"]
        case.failure_category = evaluation.get("failure_category")
        case.failure_message = evaluation.get("failure_message")
        case.trace_id = last_step.get("trace_id") or identity.get("trace_id")
        case.conversation_id = last_step.get("conversation_id") or identity.get("conversation_id")
        case.turn_id = last_step.get("turn_id") or identity.get("turn_id")
        case.request_id = last_step.get("request_id") or identity.get("request_id")
        case.intelligence_run_id = identity.get("intelligence_run_id")
        case.task_ids = task_ids
        case.execution_ids = execution_ids
        case.actual_summary = {
            "route": (chain or {}).get("routing", {}).get("route"),
            "data_capability": (
                (chain or {}).get("routing", {}).get("data_capability")
                or ((chain or {}).get("routing", {}).get("diagnostics") or {}).get(
                    "data_capability"
                )
            ),
            "terminal": (chain or {}).get("terminal"),
            "final_response_preview": str(
                ((chain or {}).get("final_response") or {}).get("content") or ""
            )[:500],
            "tool_names": [
                item.get("tool_name")
                for item in ((chain or {}).get("tool_calls") or {}).get("items", [])
                if item.get("tool_name")
            ],
            "run_created": bool(identity.get("intelligence_run_id")),
            "task_created": bool(task_ids),
            "evidence_index": (chain or {}).get("evidence_index"),
            "missing_observations": (chain or {}).get("missing_observations"),
            "browser": last_step.get("browser"),
            "steps_count": len(steps),
            "console_errors": result.get("console_errors") or [],
            "page_errors": result.get("page_errors") or [],
        }
        case.step_results = [
            {
                "step_index": s.get("step_index"),
                "input": s.get("input"),
                "execution_mode": s.get("execution_mode"),
                "client_request_id": s.get("client_request_id"),
                "trace_id": s.get("trace_id"),
                "conversation_id": s.get("conversation_id"),
                "turn_id": s.get("turn_id"),
                "route": ((s.get("chain") or {}).get("routing") or {}).get("route"),
                "terminal": (s.get("chain") or {}).get("terminal"),
                "final_response": str(
                    (((s.get("chain") or {}).get("final_response") or {}).get("content")) or ""
                )[:1200],
                "browser": s.get("browser"),
                "duration_ms": s.get("duration_ms"),
                "observation_status": s.get("observation_status") or (s.get("chain") is not None),
            }
            for s in steps
        ]
        case.evaluation_summary = evaluation.get("summary") or {}
        case.total_tokens = tokens
        case.finished_at = _now()
        if case.started_at:
            case.duration_ms = int((case.finished_at - case.started_at).total_seconds() * 1000)
        db.flush()
        if case.status == "FAIL":
            defect = _update_defect_for_failure(
                db,
                case=case,
                run=run,
                environment=environment,
                evaluations=evaluation.get("evaluations") or [],
            )
            _emit(
                db,
                run.id,
                case.id,
                "defect.linked",
                {"bug_code": defect.bug_code, "defect_id": str(defect.id)},
            )
        elif case.status == "PASS":
            _update_defect_regression(db, case, run)
        db.commit()
        _emit(
            db,
            run.id,
            case.id,
            "case.finished",
            {
                "case_run_id": str(case.id),
                "status": case.status,
                "failure_category": case.failure_category,
                "duration_ms": case.duration_ms,
            },
        )
    except Exception:  # noqa: BLE001
        db.rollback()
        try:
            case = db.get(TestCaseRun, case_id)
            if case is not None:
                case.status = "ERROR"
                case.failure_category = "runner_error"
                case.failure_message = traceback.format_exc()[-1000:]
                case.finished_at = _now()
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


def _execute_run(run_id: uuid.UUID) -> None:
    with _semaphore:
        db = SessionLocal()
        try:
            run = db.get(TestRun, run_id)
            if run is None:
                return
            if run.cancel_requested:
                run.status = "cancelled"
                run.finished_at = _now()
                db.commit()
                return
            run.status = "running"
            run.started_at = _now()
            db.commit()
            _emit(
                db, run.id, None, "run.started", {"name": run.name, "total_cases": run.total_cases}
            )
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
            case_ids = [case.id for case in cases]
            env = db.get(Environment, run.environment_id) if run.environment_id else None
            db.close()
            db = SessionLocal()
            for case_id in case_ids:
                current = db.get(TestRun, run_id)
                if current is None:
                    break
                db.expire(current)
                if current.cancel_requested:
                    break
                _execute_case(
                    run_id=run_id,
                    case_id=case_id,
                    cancel_check=lambda: _is_cancelled(run_id),
                )
                db.expire_all()
            db.close()
            db = SessionLocal()
            run = db.get(TestRun, run_id)
            if run is None:
                return
            cases = list(
                (db.execute(select(TestCaseRun).where(TestCaseRun.run_id == run_id)))
                .scalars()
                .all()
            )
            if run.cancel_requested:
                for case in cases:
                    if case.status in {"pending", "running"}:
                        case.status = "SKIPPED"
                        case.failure_category = "cancelled"
                        case.failure_message = "测试批次已取消"
                        case.finished_at = _now()
                run.status = "cancelled"
            else:
                run.status = "completed"
            run.total_cases = len(cases)
            run.passed_cases = sum(1 for c in cases if c.status == "PASS")
            run.failed_cases = sum(1 for c in cases if c.status == "FAIL")
            run.blocked_cases = sum(1 for c in cases if c.status == "BLOCKED")
            run.skipped_cases = sum(1 for c in cases if c.status == "SKIPPED")
            run.error_cases = sum(1 for c in cases if c.status == "ERROR")
            run.total_tokens = sum(int(c.total_tokens or 0) for c in cases)
            run.finished_at = _now()
            if run.started_at:
                run.total_duration_ms = int(
                    (run.finished_at - run.started_at).total_seconds() * 1000
                )
            env = db.get(Environment, run.environment_id) if run.environment_id else None
            total = max(1, len(cases))
            db.add(
                QualitySnapshot(
                    project_id=run.project_id,
                    environment_id=run.environment_id,
                    run_id=run.id,
                    nexus_version=env.name if env else None,
                    nexus_sha=run.target_sha or (env.target_nexus_sha if env else None),
                    metrics={
                        "total": len(cases),
                        "passed": run.passed_cases,
                        "failed": run.failed_cases,
                        "blocked": run.blocked_cases,
                        "skipped": run.skipped_cases,
                        "error": run.error_cases,
                        "pass_rate": round(run.passed_cases / total * 100, 2),
                        "total_tokens": run.total_tokens,
                        "duration_ms": run.total_duration_ms,
                    },
                )
            )
            db.commit()
            _emit(
                db,
                run.id,
                None,
                "run.finished",
                {
                    "status": run.status,
                    "passed": run.passed_cases,
                    "failed": run.failed_cases,
                    "blocked": run.blocked_cases,
                    "skipped": run.skipped_cases,
                    "error": run.error_cases,
                    "duration_ms": run.total_duration_ms,
                },
            )
        except Exception:  # noqa: BLE001
            db.rollback()
            try:
                run = db.get(TestRun, run_id)
                if run is not None:
                    run.status = "failed"
                    run.error_message = traceback.format_exc()[-2000:]
                    run.finished_at = _now()
                    db.commit()
            except Exception:
                db.rollback()
        finally:
            db.close()


def _is_cancelled(run_id: uuid.UUID) -> bool:
    db = SessionLocal()
    try:
        run = db.get(TestRun, run_id)
        return bool(run and run.cancel_requested)
    finally:
        db.close()


def start_run(run_id: uuid.UUID) -> None:
    key = str(run_id)
    with _lock:
        existing = _threads.get(key)
        if existing is not None and existing.is_alive():
            return
        thread = threading.Thread(
            target=_execute_run, args=(run_id,), daemon=True, name=f"qa-run-{key[:8]}"
        )
        _threads[key] = thread
        thread.start()
