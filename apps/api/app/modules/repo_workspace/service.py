import difflib
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.llm.client import call_structured_llm, sanitize_untrusted_text
from app.modules.auth.models import User
from app.modules.execution.security_guard import (
    SandboxSecurityViolation,
    inspect_candidate_source_security,
)
from app.modules.repo_workspace.models import (
    RepoAgentAction,
    RepoWorkspaceSession,
)
from app.modules.repo_workspace.templates import REPO_TASK_TEMPLATES


class CreateRepoSessionRequest(BaseModel):
    template_slug: str = "repo-aiml-rag-service"
    interview_id: str | None = None


class UpdateRepoFileRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=240)
    content: str = Field(..., max_length=100_000)


class GitCommitRequest(BaseModel):
    message: str = Field(..., min_length=3, max_length=200)


class RepoAgentProposalRequest(BaseModel):
    target_file: str = Field(..., min_length=1, max_length=240)
    prompt: str = Field(..., min_length=3, max_length=4000)


class RepoAgentDecisionRequest(BaseModel):
    action: Literal["ACCEPT", "REJECT", "ROLLBACK"]


def _run_git(workspace_dir: Path, args: list[str]) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=str(workspace_dir),
        capture_output=True,
        text=True,
        timeout=8.0,
        check=False,
    )
    return (completed.stdout or completed.stderr or "").strip()


def _resolve_safe_file(workspace_dir: Path, rel_path: str) -> Path:
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    if not cleaned or ".." in cleaned.split("/") or cleaned.startswith(".git"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or restricted repository file path.",
        )
    target = (workspace_dir / cleaned).resolve()
    root_resolved = workspace_dir.resolve()
    if not str(target).startswith(str(root_resolved)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal blocked.")
    return target


def _list_repo_files(workspace_dir: Path) -> list[str]:
    files: list[str] = []
    for p in sorted(workspace_dir.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(workspace_dir).as_posix()
        if rel.startswith(".git/") or "__pycache__" in rel or ".pytest_cache" in rel:
            continue
        files.append(rel)
    return files


def _count_changed_lines(old_text: str, new_text: str) -> int:
    diff = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(), lineterm=""))
    return sum(
        1
        for ln in diff
        if (ln.startswith("+") and not ln.startswith("+++"))
        or (ln.startswith("-") and not ln.startswith("---"))
    )


def list_repo_templates() -> list[dict[str, Any]]:
    return [
        {
            "slug": t["slug"],
            "title": t["title"],
            "track": t["track"],
            "difficulty": t["difficulty"],
            "summary": t["summary"],
            "file_count": len(t["files"]),
        }
        for t in REPO_TASK_TEMPLATES.values()
    ]


def _serialize_repo_session(session_row: RepoWorkspaceSession, workspace_dir: Path) -> dict[str, Any]:
    return {
        "id": session_row.id,
        "template_slug": session_row.template_slug,
        "title": session_row.title,
        "interview_id": session_row.interview_id,
        "status": session_row.status,
        "initial_commit_sha": session_row.initial_commit_sha,
        "latest_commit_sha": session_row.latest_commit_sha,
        "files": _list_repo_files(workspace_dir) if workspace_dir.exists() else [],
        "latest_test_summary": session_row.latest_test_summary or {},
        "provenance_summary": session_row.provenance_summary or {},
        "created_at": session_row.created_at.isoformat(),
    }


def create_repo_workspace_session(
    db: Session,
    user: User,
    payload: CreateRepoSessionRequest,
) -> dict[str, Any]:
    tmpl = REPO_TASK_TEMPLATES.get(payload.template_slug)
    if tmpl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository task template '{payload.template_slug}' not found.",
        )

    settings = get_settings()
    session_row = RepoWorkspaceSession(
        user_id=user.id,
        interview_id=payload.interview_id,
        template_slug=tmpl["slug"],
        title=tmpl["title"],
        workspace_path="",
        status="ACTIVE",
        provenance_summary={
            "candidate_lines_changed": 0,
            "agent_lines_changed": 0,
            "candidate_commits": 0,
            "agent_patches_accepted": 0,
            "agent_patches_rejected": 0,
            "agent_rollbacks": 0,
            "ai_contribution_ratio": 0.0,
        },
    )
    db.add(session_row)
    db.flush()

    ws_dir = (settings.repo_workspaces_root / session_row.id).resolve()
    ws_dir.mkdir(parents=True, exist_ok=True)
    for rel_file, content in tmpl["files"].items():
        fp = ws_dir / rel_file
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")

    # Initialize isolated Git repository with local unsigned commit config
    _run_git(ws_dir, ["init", "-b", "main"])
    _run_git(ws_dir, ["config", "user.name", "MAITREYI Workspace"])
    _run_git(ws_dir, ["config", "user.email", "workspace@maitreyi.local"])
    _run_git(ws_dir, ["config", "commit.gpgsign", "false"])
    _run_git(ws_dir, ["add", "-A"])
    _run_git(ws_dir, ["commit", "-m", "chore: initialize baseline repository challenge"])
    head_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])

    session_row.workspace_path = str(ws_dir)
    session_row.initial_commit_sha = head_sha
    session_row.latest_commit_sha = head_sha
    db.commit()
    db.refresh(session_row)
    return _serialize_repo_session(session_row, ws_dir)


def _get_owned_repo_session(db: Session, user: User, session_id: str) -> tuple[RepoWorkspaceSession, Path]:
    row = db.scalar(select(RepoWorkspaceSession).where(RepoWorkspaceSession.id == session_id))
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository workspace not found.")
    ws_dir = Path(row.workspace_path)
    if not ws_dir.exists():
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Workspace directory no longer exists.")
    return row, ws_dir


def read_repo_file(db: Session, user: User, session_id: str, rel_path: str) -> dict[str, str]:
    _, ws_dir = _get_owned_repo_session(db, user, session_id)
    fp = _resolve_safe_file(ws_dir, rel_path)
    if not fp.exists() or not fp.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"File '{rel_path}' not found.")
    return {"path": rel_path, "content": fp.read_text(encoding="utf-8")}


def save_candidate_repo_file(
    db: Session,
    user: User,
    session_id: str,
    payload: UpdateRepoFileRequest,
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    if payload.path.endswith(".py"):
        try:
            inspect_candidate_source_security("python", payload.content)
        except SandboxSecurityViolation as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    fp = _resolve_safe_file(ws_dir, payload.path)
    old_text = fp.read_text(encoding="utf-8") if fp.exists() else ""
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(payload.content, encoding="utf-8")

    delta = _count_changed_lines(old_text, payload.content)
    prov = dict(row.provenance_summary or {})
    prov["candidate_lines_changed"] = int(prov.get("candidate_lines_changed", 0)) + delta
    total_lines = max(1, int(prov["candidate_lines_changed"]) + int(prov.get("agent_lines_changed", 0)))
    prov["ai_contribution_ratio"] = round(int(prov.get("agent_lines_changed", 0)) / total_lines, 3)
    row.provenance_summary = prov
    db.commit()
    return {"path": payload.path, "lines_changed": delta, "provenance_summary": prov}


def get_repo_git_telemetry(db: Session, user: User, session_id: str) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    status_out = _run_git(ws_dir, ["status", "--short"])
    diff_out = _run_git(ws_dir, ["diff"])
    log_out = _run_git(ws_dir, ["log", "--oneline", "-n", "15"])
    return {
        "session_id": row.id,
        "head_commit": row.latest_commit_sha,
        "status_short": status_out,
        "unified_diff": diff_out,
        "commits": [ln for ln in log_out.splitlines() if ln.strip()],
        "provenance_summary": row.provenance_summary,
    }


def commit_candidate_changes(
    db: Session,
    user: User,
    session_id: str,
    payload: GitCommitRequest,
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    _run_git(ws_dir, ["add", "-A"])
    commit_out = _run_git(ws_dir, ["commit", "-m", f"[CANDIDATE] {payload.message.strip()}"])
    head_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])
    row.latest_commit_sha = head_sha
    prov = dict(row.provenance_summary or {})
    if "nothing to commit" not in commit_out.lower():
        prov["candidate_commits"] = int(prov.get("candidate_commits", 0)) + 1
    row.provenance_summary = prov
    db.commit()
    return get_repo_git_telemetry(db, user, session_id)


def run_repo_pytest_suite(db: Session, user: User, session_id: str) -> dict[str, Any]:
    """Runs pytest inside the isolated repository workspace with stripped host secrets."""
    row, ws_dir = _get_owned_repo_session(db, user, session_id)

    for py_file in ws_dir.rglob("*.py"):
        if ".git" in py_file.parts:
            continue
        try:
            inspect_candidate_source_security("python", py_file.read_text(encoding="utf-8"))
        except SandboxSecurityViolation as exc:
            summary = {
                "verdict": "SECURITY_VIOLATION",
                "passed": 0,
                "failed": 1,
                "output": f"Sandbox security guard blocked {py_file.name}: {exc}",
            }
            row.latest_test_summary = summary
            db.commit()
            return summary

    safe_keys = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
    env = {k: os.environ[k] for k in safe_keys if k in os.environ}
    env["PYTHONPATH"] = str(ws_dir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["TEMP"] = str(ws_dir)
    env["TMP"] = str(ws_dir)

    try:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short", "--no-header"],
            cwd=str(ws_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        output = ((completed.stdout or "") + "\n" + (completed.stderr or "")).strip()[:12000]
        m_pass = re.search(r"(\d+)\s+passed", output)
        m_fail = re.search(r"(\d+)\s+failed", output)
        passed = int(m_pass.group(1)) if m_pass else 0
        failed = int(m_fail.group(1)) if m_fail else (0 if completed.returncode == 0 else 1)
        verdict = "ACCEPTED" if completed.returncode == 0 and passed > 0 else "TESTS_FAILING"
    except subprocess.TimeoutExpired:
        passed, failed = 0, 1
        verdict = "TIME_LIMIT_EXCEEDED"
        output = "Repository pytest execution exceeded 10.0s timeout."

    summary = {
        "verdict": verdict,
        "passed": passed,
        "failed": failed,
        "output": output,
    }
    row.latest_test_summary = summary
    if verdict == "ACCEPTED":
        row.status = "PASSED"
    db.commit()
    return summary


def propose_repo_agent_patch(
    db: Session,
    user: User,
    session_id: str,
    payload: RepoAgentProposalRequest,
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    fp = _resolve_safe_file(ws_dir, payload.target_file)
    if not fp.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target file not found.")

    current_content = fp.read_text(encoding="utf-8")
    clean_prompt, flagged = sanitize_untrusted_text(payload.prompt)
    if flagged:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Prompt blocked by policy guard.")

    tmpl = REPO_TASK_TEMPLATES.get(row.template_slug) or {}
    ref_fix = (tmpl.get("agent_reference_fixes") or {}).get(payload.target_file)

    def _fallback_repo_agent() -> dict[str, Any]:
        proposed = ref_fix if ref_fix else (current_content + "\n# Review boundary invariant\n")
        return {
            "plan_markdown": (
                f"1. Inspect failing test assertions affecting `{payload.target_file}`.\n"
                f"2. Repair the invariant bug while keeping public function/class signatures intact.\n"
                f"3. Review unified diff and re-run `pytest` to verify regression closure."
            ),
            "proposed_content": proposed,
        }

    llm_out = call_structured_llm(
        db=db,
        task_type="repo_agent_patch",
        system_prompt=(
            "You are MAITREYI's Repository Coding Agent. Given a target file, latest pytest output, and user instruction, "
            "produce a concise 3-step plan_markdown and the complete updated file string in proposed_content. "
            "Return strict JSON: {\"plan_markdown\": \"...\", \"proposed_content\": \"...\"}."
        ),
        user_prompt=(
            f"Target file: {payload.target_file}\n"
            f"Latest pytest summary: {row.latest_test_summary}\n"
            f"Current file content:\n{current_content}\n"
            f"Candidate prompt: {clean_prompt}"
        ),
        fallback_builder=_fallback_repo_agent,
        interview_id=row.interview_id,
        user_id=user.id,
    )
    fb = _fallback_repo_agent()
    proposed_content = str(llm_out.get("proposed_content") or fb["proposed_content"])
    # Ensure proposed Python stays valid & safe; if local small model emitted partial snippet, fall back cleanly
    if payload.target_file.endswith(".py"):
        try:
            compile(proposed_content, payload.target_file, "exec")
            inspect_candidate_source_security("python", proposed_content)
        except Exception:
            proposed_content = fb["proposed_content"]

    diff_text = "".join(
        difflib.unified_diff(
            current_content.splitlines(keepends=True),
            proposed_content.splitlines(keepends=True),
            fromfile=f"a/{payload.target_file}",
            tofile=f"b/{payload.target_file}",
        )
    ) or "--- No diff ---"

    action_row = RepoAgentAction(
        session_id=row.id,
        user_id=user.id,
        prompt=clean_prompt,
        plan_markdown=str(llm_out.get("plan_markdown") or fb["plan_markdown"]),
        target_file=payload.target_file,
        proposed_content=proposed_content,
        previous_content=current_content,
        unified_diff=diff_text,
        decision="PENDING",
    )
    db.add(action_row)
    db.commit()
    db.refresh(action_row)
    return {
        "id": action_row.id,
        "session_id": action_row.session_id,
        "target_file": action_row.target_file,
        "prompt": action_row.prompt,
        "plan_markdown": action_row.plan_markdown,
        "unified_diff": action_row.unified_diff,
        "decision": action_row.decision,
        "created_at": action_row.created_at.isoformat(),
    }


def decide_repo_agent_patch(
    db: Session,
    user: User,
    session_id: str,
    action_id: str,
    payload: RepoAgentDecisionRequest,
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    act = db.scalar(
        select(RepoAgentAction).where(
            RepoAgentAction.id == action_id,
            RepoAgentAction.session_id == row.id,
        )
    )
    if act is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent action not found.")

    fp = _resolve_safe_file(ws_dir, act.target_file)
    prov = dict(row.provenance_summary or {})

    if payload.action == "ACCEPT":
        fp.write_text(act.proposed_content, encoding="utf-8")
        delta = _count_changed_lines(act.previous_content, act.proposed_content)
        act.decision = "ACCEPTED"
        prov["agent_lines_changed"] = int(prov.get("agent_lines_changed", 0)) + delta
        prov["agent_patches_accepted"] = int(prov.get("agent_patches_accepted", 0)) + 1
        _run_git(ws_dir, ["add", act.target_file])
        _run_git(ws_dir, ["commit", "-m", f"[AI-AGENT] Patch {act.target_file}: {act.prompt[:60]}"])
        row.latest_commit_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])
    elif payload.action == "REJECT":
        act.decision = "REJECTED"
        prov["agent_patches_rejected"] = int(prov.get("agent_patches_rejected", 0)) + 1
    elif payload.action == "ROLLBACK":
        if act.decision != "ACCEPTED":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only accepted patches can be rolled back.")
        fp.write_text(act.previous_content, encoding="utf-8")
        delta = _count_changed_lines(act.previous_content, act.proposed_content)
        act.decision = "ROLLED_BACK"
        prov["agent_lines_changed"] = max(0, int(prov.get("agent_lines_changed", 0)) - delta)
        prov["agent_rollbacks"] = int(prov.get("agent_rollbacks", 0)) + 1
        _run_git(ws_dir, ["add", act.target_file])
        _run_git(ws_dir, ["commit", "-m", f"[ROLLBACK] Revert AI patch on {act.target_file}"])
        row.latest_commit_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])

    total_lines = max(1, int(prov.get("candidate_lines_changed", 0)) + int(prov.get("agent_lines_changed", 0)))
    prov["ai_contribution_ratio"] = round(int(prov.get("agent_lines_changed", 0)) / total_lines, 3)
    row.provenance_summary = prov
    db.commit()
    return {
        "action_id": act.id,
        "decision": act.decision,
        "target_file": act.target_file,
        "active_content": fp.read_text(encoding="utf-8"),
        "head_commit": row.latest_commit_sha,
        "provenance_summary": prov,
    }


def list_user_repo_sessions(db: Session, user: User) -> list[dict[str, Any]]:
    rows = list(
        db.scalars(
            select(RepoWorkspaceSession)
            .where(RepoWorkspaceSession.user_id == user.id)
            .order_by(RepoWorkspaceSession.created_at.desc())
            .limit(20)
        ).all()
    )
    return [_serialize_repo_session(r, Path(r.workspace_path)) for r in rows]
