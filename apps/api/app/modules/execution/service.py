import json
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.middleware import metrics_registry
from app.integrations.judge0.base import ExecutionProvider, RawSandboxOutput
from app.integrations.judge0.client import Judge0ExecutionProvider
from app.integrations.judge0.local_sandbox import LocalSandboxExecutionProvider
from app.modules.auth.models import User
from app.modules.execution.harness import (
    RESULT_MARKER,
    build_harness_code,
    build_stdin_payload,
)
from app.modules.execution.models import ExecutionResult
from app.modules.execution.schemas import (
    ExecutionHealthResponse,
    ExecutionResultResponse,
    TestCaseExecutionDetail,
)
from app.modules.execution.security_guard import (
    SandboxSecurityViolation,
    inspect_candidate_source_security,
)
from app.modules.questions.models import QuestionVersion, TestCase
from app.modules.submissions.models import Submission


def resolve_execution_provider() -> tuple[ExecutionProvider, bool]:
    settings = get_settings()
    judge0 = Judge0ExecutionProvider(
        base_url=settings.judge0_api_url,
        api_key=settings.judge0_api_key,
    )
    local_provider = LocalSandboxExecutionProvider()

    if settings.execution_provider == "local_sandbox":
        return local_provider, False

    judge0_up = judge0.is_available()
    if settings.execution_provider == "judge0":
        return judge0, judge0_up

    # "auto" mode: prefer Judge0 whenever reachable, fallback cleanly to isolated local sandbox
    if judge0_up:
        return judge0, True
    return local_provider, False


def get_execution_health() -> ExecutionHealthResponse:
    settings = get_settings()
    provider, judge0_up = resolve_execution_provider()
    return ExecutionHealthResponse(
        configured_mode=settings.execution_provider,
        active_provider=provider.name,
        judge0_reachable=judge0_up,
        supported_languages=provider.supported_languages(),
    )


def _parse_harness_output(stdout: str) -> dict[str, Any] | None:
    for line in reversed(stdout.splitlines()):
        idx = line.find(RESULT_MARKER)
        if idx != -1:
            json_part = line[idx + len(RESULT_MARKER) :].strip()
            try:
                return json.loads(json_part)
            except json.JSONDecodeError:
                return None
    return None


def serialize_execution_for_candidate(result: ExecutionResult) -> ExecutionResultResponse:
    details = [TestCaseExecutionDetail(**item) for item in result.test_case_results]
    return ExecutionResultResponse(
        id=result.id,
        submission_id=result.submission_id,
        provider=result.provider,
        verdict=result.verdict,
        passed_count=result.passed_count,
        total_count=result.total_count,
        public_passed_count=result.public_passed_count,
        public_total_count=result.public_total_count,
        hidden_passed_count=result.hidden_passed_count,
        hidden_total_count=result.hidden_total_count,
        runtime_ms=result.runtime_ms,
        memory_kb=result.memory_kb,
        stdout=result.stdout,
        stderr=result.stderr,
        compile_output=result.compile_output,
        test_case_results=details,
        created_at=result.created_at,
    )


def execute_submission_against_tests(
    db: Session,
    submission: Submission,
    question_version: QuestionVersion,
) -> ExecutionResult:
    settings = get_settings()
    selected_cases: list[TestCase] = [
        tc
        for tc in question_version.test_cases
        if submission.mode == "submit" or tc.visibility == "public"
    ]
    if not selected_cases:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No test cases configured for this question version.",
        )

    public_total = sum(1 for tc in selected_cases if tc.visibility == "public")
    hidden_total = sum(1 for tc in selected_cases if tc.visibility == "hidden")
    total_count = len(selected_cases)

    if settings.enable_code_security_guard:
        try:
            inspect_candidate_source_security(submission.language, submission.source_code)
        except SandboxSecurityViolation as sec_exc:
            metrics_registry.inc("execution_security_violations_total")
            verdict = "SECURITY_VIOLATION"
            exec_row = ExecutionResult(
                submission_id=submission.id,
                provider="security_guard",
                verdict=verdict,
                passed_count=0,
                total_count=total_count,
                public_passed_count=0,
                public_total_count=public_total,
                hidden_passed_count=0,
                hidden_total_count=hidden_total,
                runtime_ms=0.0,
                memory_kb=None,
                stdout=None,
                stderr=f"Sandbox Security Policy Violation: {sec_exc}",
                compile_output=None,
                test_case_results=_build_empty_case_details(selected_cases, str(sec_exc)),
            )
            submission.status = verdict
            db.add(exec_row)
            db.commit()
            db.refresh(exec_row)
            return exec_row

    serialized_cases = [
        {
            "id": tc.id,
            "ordinal": tc.ordinal,
            "visibility": tc.visibility,
            "input_data": tc.input_data,
            "expected_output": tc.expected_output,
        }
        for tc in selected_cases
    ]

    harness_code = build_harness_code(
        language=submission.language,
        candidate_code=submission.source_code,
        entry_function=question_version.entry_function,
        parameter_order=question_version.parameter_order,
        test_cases=serialized_cases,
    )
    stdin_payload = build_stdin_payload(
        entry_function=question_version.entry_function,
        parameter_order=question_version.parameter_order,
        comparison_mode=question_version.comparison_mode,
        test_cases=serialized_cases,
    )

    provider, _ = resolve_execution_provider()
    try:
        raw: RawSandboxOutput = provider.execute(
            language=submission.language,
            harness_code=harness_code,
            stdin_payload=stdin_payload,
            timeout_seconds=settings.execution_timeout_seconds,
            memory_limit_kb=settings.execution_memory_limit_kb,
        )
    except Exception as exc:
        raw = RawSandboxOutput(
            provider=provider.name,
            exit_code=1,
            timed_out=False,
            compile_error=False,
            stdout="",
            stderr=f"Execution provider error: {exc}",
            compile_output="",
            runtime_ms=0.0,
        )

    metrics_registry.inc("executions_total")
    metrics_registry.observe_latency("code_execution", raw.runtime_ms)

    if raw.timed_out:
        verdict = "TIME_LIMIT_EXCEEDED"
        case_details = _build_empty_case_details(selected_cases, "Execution timed out")
        exec_row = ExecutionResult(
            submission_id=submission.id,
            provider=raw.provider,
            verdict=verdict,
            passed_count=0,
            total_count=total_count,
            public_passed_count=0,
            public_total_count=public_total,
            hidden_passed_count=0,
            hidden_total_count=hidden_total,
            runtime_ms=raw.runtime_ms,
            memory_kb=raw.memory_kb,
            stdout=None,
            stderr="Time limit exceeded while executing test suite.",
            compile_output=None,
            test_case_results=case_details,
        )
        submission.status = verdict
        db.add(exec_row)
        db.commit()
        db.refresh(exec_row)
        return exec_row

    if raw.compile_error:
        verdict = "COMPILATION_ERROR"
        exec_row = ExecutionResult(
            submission_id=submission.id,
            provider=raw.provider,
            verdict=verdict,
            passed_count=0,
            total_count=total_count,
            public_passed_count=0,
            public_total_count=public_total,
            hidden_passed_count=0,
            hidden_total_count=hidden_total,
            runtime_ms=raw.runtime_ms,
            memory_kb=raw.memory_kb,
            stdout=None,
            stderr=raw.stderr or None,
            compile_output=raw.compile_output or raw.stderr or "Compilation / syntax error.",
            test_case_results=_build_empty_case_details(selected_cases, "Compilation error"),
        )
        submission.status = verdict
        db.add(exec_row)
        db.commit()
        db.refresh(exec_row)
        return exec_row

    parsed = _parse_harness_output(raw.stdout)
    if parsed is None or parsed.get("fatal_error"):
        fatal_msg = (
            parsed.get("fatal_error")
            if parsed
            else (raw.stderr.strip() or "Runtime error before test completion.")
        )
        verdict = "RUNTIME_ERROR"
        exec_row = ExecutionResult(
            submission_id=submission.id,
            provider=raw.provider,
            verdict=verdict,
            passed_count=0,
            total_count=total_count,
            public_passed_count=0,
            public_total_count=public_total,
            hidden_passed_count=0,
            hidden_total_count=hidden_total,
            runtime_ms=raw.runtime_ms,
            memory_kb=raw.memory_kb,
            stdout=None,
            stderr=fatal_msg,
            compile_output=raw.compile_output or None,
            test_case_results=_build_empty_case_details(selected_cases, fatal_msg),
        )
        submission.status = verdict
        db.add(exec_row)
        db.commit()
        db.refresh(exec_row)
        return exec_row

    by_id = {item["id"]: item for item in parsed.get("results", [])}
    normalized_cases: list[dict[str, Any]] = []
    public_passed = 0
    hidden_passed = 0
    any_runtime_exception = False

    for tc in selected_cases:
        res = by_id.get(tc.id, {})
        passed = bool(res.get("passed", False))
        err = res.get("error")
        if err:
            any_runtime_exception = True
        if passed:
            if tc.visibility == "public":
                public_passed += 1
            else:
                hidden_passed += 1

        # STRICT SECURITY RULE: Redact hidden test inputs, expected outputs, and actual outputs!
        is_hidden = tc.visibility == "hidden"
        normalized_cases.append(
            {
                "ordinal": tc.ordinal,
                "visibility": tc.visibility,
                "passed": passed,
                "runtime_ms": float(res.get("runtime_ms", 0.0)),
                "input_data": None if is_hidden else tc.input_data,
                "expected_output": None if is_hidden else tc.expected_output,
                "actual_output": None if is_hidden else res.get("actual_output"),
                "error": ("Runtime exception on hidden test case" if (is_hidden and err) else err),
                "redacted": is_hidden,
            }
        )

    passed_total = public_passed + hidden_passed
    if passed_total == total_count:
        verdict = "ACCEPTED"
    elif any_runtime_exception:
        verdict = "RUNTIME_ERROR"
    else:
        verdict = "WRONG_ANSWER"

    exec_row = ExecutionResult(
        submission_id=submission.id,
        provider=raw.provider,
        verdict=verdict,
        passed_count=passed_total,
        total_count=total_count,
        public_passed_count=public_passed,
        public_total_count=public_total,
        hidden_passed_count=hidden_passed,
        hidden_total_count=hidden_total,
        runtime_ms=raw.runtime_ms,
        memory_kb=raw.memory_kb,
        stdout=parsed.get("user_stdout") or None,
        stderr=raw.stderr or None,
        compile_output=raw.compile_output or None,
        test_case_results=normalized_cases,
    )
    submission.status = verdict
    db.add(exec_row)
    db.commit()
    db.refresh(exec_row)
    return exec_row


def _build_empty_case_details(cases: list[TestCase], error_msg: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for tc in cases:
        is_hidden = tc.visibility == "hidden"
        items.append(
            {
                "ordinal": tc.ordinal,
                "visibility": tc.visibility,
                "passed": False,
                "runtime_ms": 0.0,
                "input_data": None if is_hidden else tc.input_data,
                "expected_output": None if is_hidden else tc.expected_output,
                "actual_output": None,
                "error": error_msg,
                "redacted": is_hidden,
            }
        )
    return items


def get_owned_execution_result(
    db: Session,
    user: User,
    execution_id: str,
) -> ExecutionResultResponse:
    exec_row = db.scalar(select(ExecutionResult).where(ExecutionResult.id == execution_id))
    if exec_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution result not found.",
        )
    submission = db.scalar(select(Submission).where(Submission.id == exec_row.submission_id))
    if submission is None or submission.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this execution record.",
        )
    return serialize_execution_for_candidate(exec_row)
