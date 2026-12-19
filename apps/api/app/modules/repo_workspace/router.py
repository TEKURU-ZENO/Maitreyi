from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.repo_workspace.service import (
    CreateRepoSessionRequest,
    GitCommitRequest,
    RepoAgentDecisionRequest,
    RepoAgentProposalRequest,
    UpdateRepoFileRequest,
    _get_owned_repo_session,
    _serialize_repo_session,
    cleanup_expired_repo_workspaces,
    commit_candidate_changes,
    create_repo_workspace_session,
    decide_repo_agent_patch,
    get_repo_git_telemetry,
    list_repo_templates,
    list_user_repo_sessions,
    propose_repo_agent_patch,
    read_repo_file,
    run_repo_pytest_suite,
    save_candidate_repo_file,
)

router = APIRouter(prefix="/repo-workspaces", tags=["repo-workspaces"])


@router.post("/cleanup-expired")
def post_cleanup_expired(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    return cleanup_expired_repo_workspaces(db)


@router.get("/templates")
def get_templates(
    _current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return list_repo_templates()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateRepoSessionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return create_repo_workspace_session(db, current_user, payload)


@router.get("")
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return list_user_repo_sessions(db, current_user)


@router.get("/{session_id}")
def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row, ws_dir = _get_owned_repo_session(db, current_user, session_id)
    return _serialize_repo_session(row, ws_dir)


@router.get("/{session_id}/file")
def get_file(
    session_id: str,
    path: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return read_repo_file(db, current_user, session_id, path)


@router.put("/{session_id}/file")
def put_file(
    session_id: str,
    payload: UpdateRepoFileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return save_candidate_repo_file(db, current_user, session_id, payload)


@router.get("/{session_id}/git")
def get_git_status(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_repo_git_telemetry(db, current_user, session_id)


@router.post("/{session_id}/commit")
def post_git_commit(
    session_id: str,
    payload: GitCommitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return commit_candidate_changes(db, current_user, session_id, payload)


@router.post("/{session_id}/run-tests")
def post_run_tests(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return run_repo_pytest_suite(db, current_user, session_id)


@router.post("/{session_id}/agent/propose", status_code=status.HTTP_201_CREATED)
def post_agent_proposal(
    session_id: str,
    payload: RepoAgentProposalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return propose_repo_agent_patch(db, current_user, session_id, payload)


@router.post("/{session_id}/agent/actions/{action_id}/decide")
def post_agent_decision(
    session_id: str,
    action_id: str,
    payload: RepoAgentDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return decide_repo_agent_patch(db, current_user, session_id, action_id, payload)
