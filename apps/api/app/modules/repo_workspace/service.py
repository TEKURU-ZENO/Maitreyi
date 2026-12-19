from datetime import timedelta, timezone
import difflib
import hashlib
from pathlib import Path
import shutil
import subprocess
from typing import Any, Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.database.base import utc_now
from app.integrations.llm.client import (
    call_structured_llm_with_meta,
    sanitize_untrusted_text,
)
from app.modules.auth.models import User
from app.modules.execution.security_guard import (
    SandboxSecurityViolation,
    inspect_candidate_source_security,
)
from app.modules.repo_workspace.models import (
    RepoAgentAction,
    RepoWorkspaceSession,
)
from app.modules.repo_workspace.sandbox_runner import execute_isolated_repo_pytest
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
    expected_file_sha256: str | None = None


class RepoPatchLLMOutput(BaseModel):
    plan_markdown: str = Field(..., min_length=5)
    proposed_content: str = Field(..., min_length=1)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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


def _assert_writable_non_test_path(rel_path: str) -> str:
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    if cleaned == "tests" or cleaned.startswith("tests/"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Test suite files under 'tests/' are server-trusted and read-only.",
        )
    return cleaned


def _resolve_safe_file(workspace_dir: Path, rel_path: str) -> Path:
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    if not cleaned or ".." in cleaned.split("/") or cleaned.startswith(".git"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or restricted repository file path.",
        )
    raw_candidate = workspace_dir / cleaned
    # Reject symlinks anywhere along the path before resolving
    cur = workspace_dir
    for segment in cleaned.split("/"):
        cur = cur / segment
        if cur.is_symlink():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Symbolic links are prohibited inside repository workspaces.",
            )
    target = raw_candidate.resolve()
    root_resolved = workspace_dir.resolve()
    if not str(target).startswith(str(root_resolved)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Path traversal blocked.")
    return target


def _enforce_workspace_quotas(workspace_dir: Path, incoming_path: Path, incoming_bytes: int) -> None:
    settings = get_settings()
    file_count = 0
    total_bytes = 0
    for p in workspace_dir.rglob("*"):
        if ".git" in p.parts or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
            continue
        if p.is_symlink():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Symbolic link prohibited.")
        if p.is_file():
            if p.resolve() == incoming_path.resolve():
                continue
            file_count += 1
            total_bytes += p.stat().st_size

    if file_count + 1 > settings.repo_workspace_max_files:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Workspace file quota exceeded (max {settings.repo_workspace_max_files} files).",
        )
    if total_bytes + incoming_bytes > settings.repo_workspace_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Workspace storage quota exceeded (max {settings.repo_workspace_max_bytes} bytes).",
        )


def _list_repo_files(workspace_dir: Path) -> list[str]:
    files: list[str] = []
    for p in sorted(workspace_dir.rglob("*")):
        if p.is_dir() or p.is_symlink():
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


def _extract_added_nonempty_lines(old_text: str, new_text: str) -> list[str]:
    diff = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(), lineterm=""))
    return [
        ln[1:].strip()
        for ln in diff
        if ln.startswith("+") and not ln.startswith("+++") and ln[1:].strip()
    ]


def _recompute_patch_survival_provenance(
    db: Session,
    row: RepoWorkspaceSession,
    ws_dir: Path,
    base_prov: dict[str, Any],
) -> dict[str, Any]:
    """
    Computes patch-level surviving AI line attribution across active workspace files
    and labels it explicitly as an estimate (`patch_diff_survival_estimate`).
    """
    accepted_actions = list(
        db.scalars(
            select(RepoAgentAction).where(
                RepoAgentAction.session_id == row.id,
                RepoAgentAction.decision == "ACCEPTED",
            )
        ).all()
    )
    surviving_agent_lines = 0
    patch_records: list[dict[str, Any]] = []
    for act in accepted_actions:
        added_lines = _extract_added_nonempty_lines(act.previous_content, act.proposed_content)
        fp = ws_dir / act.target_file
        current_lines = {ln.strip() for ln in fp.read_text(encoding="utf-8").splitlines() if ln.strip()} if fp.exists() else set()
        survived = sum(1 for ln in added_lines if ln in current_lines)
        surviving_agent_lines += survived
        patch_records.append(
            {
                "action_id": act.id,
                "target_file": act.target_file,
                "base_file_sha256": act.base_file_sha256,
                "proposed_file_sha256": act.proposed_file_sha256,
                "added_lines": len(added_lines),
                "surviving_lines": survived,
            }
        )

    cand_lines = int(base_prov.get("candidate_lines_changed", 0))
    agent_lines = int(base_prov.get("agent_lines_changed", 0))
    denom = max(1, cand_lines + max(agent_lines, surviving_agent_lines))
    ratio = round(max(agent_lines, surviving_agent_lines) / denom, 3) if (agent_lines or surviving_agent_lines) else 0.0

    base_prov["surviving_agent_lines"] = surviving_agent_lines
    base_prov["ai_contribution_ratio"] = ratio
    base_prov["estimated_ai_contribution_ratio"] = ratio
    base_prov["attribution_method"] = "patch_diff_survival_estimate"
    base_prov["attribution_disclaimer"] = (
        "Estimated from accepted AI patch diffs and surviving non-empty lines alongside candidate edits."
    )
    base_prov["accepted_patch_provenance"] = patch_records[-15:]
    return base_prov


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


def cleanup_expired_repo_workspaces(db: Session) -> dict[str, int]:
    """Purges expired on-disk workspace directories according to `repo_workspace_ttl_hours`."""
    settings = get_settings()
    cutoff = utc_now() - timedelta(hours=max(1, settings.repo_workspace_ttl_hours))
    rows = list(
        db.scalars(
            select(RepoWorkspaceSession).where(RepoWorkspaceSession.status.in_(["ACTIVE", "PASSED"]))
        ).all()
    )
    cleaned = 0
    for r in rows:
        created = r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc)
        if created < cutoff:
            p = Path(r.workspace_path)
            if p.exists():
                shutil.rmtree(p, ignore_errors=True)
            r.status = "EXPIRED_CLEANED"
            cleaned += 1
    if cleaned:
        db.commit()
    return {"expired_workspaces_cleaned": cleaned}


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
        "read_only_paths": ["tests/"],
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
    cleanup_expired_repo_workspaces(db)

    active_count = db.scalar(
        select(func.count(RepoWorkspaceSession.id)).where(
            RepoWorkspaceSession.user_id == user.id,
            RepoWorkspaceSession.status == "ACTIVE",
        )
    ) or 0
    if active_count >= settings.repo_workspace_max_active_per_user:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Active repository workspace quota reached ({settings.repo_workspace_max_active_per_user}).",
        )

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
            "surviving_agent_lines": 0,
            "candidate_commits": 0,
            "agent_patches_accepted": 0,
            "agent_patches_rejected": 0,
            "agent_rollbacks": 0,
            "ai_contribution_ratio": 0.0,
            "estimated_ai_contribution_ratio": 0.0,
            "attribution_method": "patch_diff_survival_estimate",
            "accepted_patch_provenance": [],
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


def read_repo_file(db: Session, user: User, session_id: str, rel_path: str) -> dict[str, Any]:
    _, ws_dir = _get_owned_repo_session(db, user, session_id)
    fp = _resolve_safe_file(ws_dir, rel_path)
    if not fp.exists() or not fp.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"File '{rel_path}' not found.")
    content = fp.read_text(encoding="utf-8")
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    return {
        "path": rel_path,
        "content": content,
        "sha256": _sha256_text(content),
        "read_only": cleaned == "tests" or cleaned.startswith("tests/"),
    }


def save_candidate_repo_file(
    db: Session,
    user: User,
    session_id: str,
    payload: UpdateRepoFileRequest,
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    _assert_writable_non_test_path(payload.path)

    if payload.path.endswith(".py"):
        try:
            inspect_candidate_source_security("python", payload.content)
        except SandboxSecurityViolation as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    fp = _resolve_safe_file(ws_dir, payload.path)
    _enforce_workspace_quotas(ws_dir, fp, len(payload.content.encode("utf-8")))

    old_text = fp.read_text(encoding="utf-8") if fp.exists() else ""
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(payload.content, encoding="utf-8")

    delta = _count_changed_lines(old_text, payload.content)
    prov = dict(row.provenance_summary or {})
    prov["candidate_lines_changed"] = int(prov.get("candidate_lines_changed", 0)) + delta
    prov = _recompute_patch_survival_provenance(db, row, ws_dir, prov)
    row.provenance_summary = prov
    db.commit()
    return {
        "path": payload.path,
        "sha256": _sha256_text(payload.content),
        "lines_changed": delta,
        "provenance_summary": prov,
    }


def get_repo_git_telemetry(db: Session, user: User, session_id: str) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    status_out = _run_git(ws_dir, ["status", "--short"])
    diff_out = _run_git(ws_dir, ["diff"])
    branch_out = _run_git(ws_dir, ["rev-parse", "--abbrev-ref", "HEAD"])
    log_out = _run_git(ws_dir, ["log", "--oneline", "-n", "15"])
    return {
        "session_id": row.id,
        "branch": branch_out or "main",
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
    """
    Executes repository pytest inside a disposable container (or clean external staging sandbox in dev/test)
    with canonical server-trusted `tests/` files restored so test tampering is impossible.
    """
    row, ws_dir = _get_owned_repo_session(db, user, session_id)
    tmpl = REPO_TASK_TEMPLATES.get(row.template_slug) or {"files": {}}
    summary = execute_isolated_repo_pytest(ws_dir=ws_dir, canonical_files=tmpl.get("files", {}))

    row.latest_test_summary = summary
    if summary.get("verdict") == "ACCEPTED":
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
    _assert_writable_non_test_path(payload.target_file)
    fp = _resolve_safe_file(ws_dir, payload.target_file)
    if not fp.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target file not found.")

    current_content = fp.read_text(encoding="utf-8")
    base_sha256 = _sha256_text(current_content)
    base_commit = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])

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

    llm_out, llm_meta = call_structured_llm_with_meta(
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
        response_schema=RepoPatchLLMOutput,
        interview_id=row.interview_id,
        user_id=user.id,
    )
    fb = _fallback_repo_agent()
    proposed_content = str(llm_out.get("proposed_content") or fb["proposed_content"])
    if payload.target_file.endswith(".py"):
        try:
            compile(proposed_content, payload.target_file, "exec")
            inspect_candidate_source_security("python", proposed_content)
        except Exception:
            proposed_content = fb["proposed_content"]

    proposed_sha256 = _sha256_text(proposed_content)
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
        base_file_sha256=base_sha256,
        base_commit_sha=base_commit,
        proposed_file_sha256=proposed_sha256,
        ai_attribution=llm_meta.to_dict(),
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
        "base_file_sha256": action_row.base_file_sha256,
        "base_commit_sha": action_row.base_commit_sha,
        "proposed_file_sha256": action_row.proposed_file_sha256,
        "ai_attribution": action_row.ai_attribution,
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

    _assert_writable_non_test_path(act.target_file)
    fp = _resolve_safe_file(ws_dir, act.target_file)
    current_disk_text = fp.read_text(encoding="utf-8") if fp.exists() else ""
    current_disk_sha = _sha256_text(current_disk_text)
    prov = dict(row.provenance_summary or {})

    if payload.action == "ACCEPT":
        if act.decision != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Proposal is already '{act.decision}' and cannot be accepted again.",
            )
        # Optimistic concurrency guard: reject stale proposals if candidate edited target_file after proposal creation!
        expected_base = payload.expected_file_sha256 or act.base_file_sha256
        if expected_base and current_disk_sha != expected_base:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Stale agent proposal: '{act.target_file}' was modified after this patch was generated "
                    f"(expected base {expected_base[:10]}, found {current_disk_sha[:10]}). Re-generate patch against latest version."
                ),
            )
        _enforce_workspace_quotas(ws_dir, fp, len(act.proposed_content.encode("utf-8")))
        fp.write_text(act.proposed_content, encoding="utf-8")
        delta = _count_changed_lines(act.previous_content, act.proposed_content)
        act.decision = "ACCEPTED"
        prov["agent_lines_changed"] = int(prov.get("agent_lines_changed", 0)) + delta
        prov["agent_patches_accepted"] = int(prov.get("agent_patches_accepted", 0)) + 1
        _run_git(ws_dir, ["add", act.target_file])
        _run_git(ws_dir, ["commit", "-m", f"[AI-AGENT] Patch {act.target_file}: {act.prompt[:60]}"])
        row.latest_commit_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])
    elif payload.action == "REJECT":
        if act.decision != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Proposal is already '{act.decision}'.",
            )
        act.decision = "REJECTED"
        prov["agent_patches_rejected"] = int(prov.get("agent_patches_rejected", 0)) + 1
    elif payload.action == "ROLLBACK":
        if act.decision != "ACCEPTED":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only accepted patches can be rolled back.")
        if act.proposed_file_sha256 and current_disk_sha != act.proposed_file_sha256:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot auto-rollback '{act.target_file}': candidate modified the file after accepting the patch. "
                    "Commit or revert newer edits first."
                ),
            )
        fp.write_text(act.previous_content, encoding="utf-8")
        delta = _count_changed_lines(act.previous_content, act.proposed_content)
        act.decision = "ROLLED_BACK"
        prov["agent_lines_changed"] = max(0, int(prov.get("agent_lines_changed", 0)) - delta)
        prov["agent_rollbacks"] = int(prov.get("agent_rollbacks", 0)) + 1
        _run_git(ws_dir, ["add", act.target_file])
        _run_git(ws_dir, ["commit", "-m", f"[ROLLBACK] Revert AI patch on {act.target_file}"])
        row.latest_commit_sha = _run_git(ws_dir, ["rev-parse", "--short", "HEAD"])

    prov = _recompute_patch_survival_provenance(db, row, ws_dir, prov)
    row.provenance_summary = prov
    db.commit()
    active_content = fp.read_text(encoding="utf-8")
    return {
        "action_id": act.id,
        "decision": act.decision,
        "target_file": act.target_file,
        "active_content": active_content,
        "active_file_sha256": _sha256_text(active_content),
        "head_commit": row.latest_commit_sha,
        "provenance_summary": prov,
        "ai_attribution": act.ai_attribution,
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
