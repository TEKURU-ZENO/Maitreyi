"""
Disposable Isolated Repository Execution Sandbox (Phase 0 & Phase 4):
- Separates candidate-editable source files from immutable server-trusted `tests/` files
- Enforces symlink checks, file-count & byte quotas, and AST security scanning
- Executes inside an ephemeral `--network=none --cap-drop=ALL --read-only --pids-limit=64 --memory=256m`
  Docker container when Docker is available
- Hard-blocks host execution (`503`) in `production`/`staging` or when `repo_execution_mode == "docker_isolated"`
- Permits disposable external-staging restricted execution ONLY in `development`/`test` when explicitly enabled,
  always disclosing `isolation_boundary` honestly in the returned test summary.
"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.modules.execution.security_guard import (
    SandboxSecurityViolation,
    inspect_candidate_source_security,
)

_DOCKER_PROBE_CACHE: tuple[float, bool] | None = None


def build_disposable_docker_command(staging_dir: Path, image: str) -> list[str]:
    mount_src = str(staging_dir.resolve())
    return [
        "docker",
        "run",
        "--rm",
        "--network=none",
        "--cpus=0.50",
        "--memory=256m",
        "--memory-swap=256m",
        "--pids-limit=64",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=32m",
        "--user",
        "65534:65534",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONPATH=/workspace",
        "-e",
        "TMPDIR=/tmp",
        "-v",
        f"{mount_src}:/workspace:ro",
        "-w",
        "/workspace",
        image,
        "python",
        "-B",
        "-m",
        "pytest",
        "-q",
        "--tb=short",
        "--no-header",
        "-o",
        "cache_dir=/tmp/pytest_cache",
    ]


def is_docker_runtime_available(force_refresh: bool = False) -> bool:
    global _DOCKER_PROBE_CACHE
    now = time.monotonic()
    if not force_refresh and _DOCKER_PROBE_CACHE is not None and (now - _DOCKER_PROBE_CACHE[0]) < 15.0:
        return _DOCKER_PROBE_CACHE[1]
    try:
        completed = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        ok = completed.returncode == 0
    except Exception:
        ok = False
    _DOCKER_PROBE_CACHE = (now, ok)
    return ok


def stage_clean_workspace_with_trusted_tests(
    ws_dir: Path,
    canonical_files: dict[str, str],
    max_files: int,
    max_bytes: int,
) -> Path:
    """
    Copies candidate non-test files into an external disposable staging directory,
    rejecting symlinks/quotas/forbidden AST calls, and injects canonical server-trusted `tests/*`.
    """
    staging_root = Path(tempfile.mkdtemp(prefix="maitreyi_repo_stage_")).resolve()
    file_count = 0
    total_bytes = 0

    try:
        for item in sorted(ws_dir.rglob("*")):
            if ".git" in item.parts or "__pycache__" in item.parts or ".pytest_cache" in item.parts:
                continue
            if item.is_symlink():
                raise SandboxSecurityViolation(f"Symbolic link '{item.name}' is prohibited in repository workspaces.")
            if item.is_dir():
                continue

            rel = item.relative_to(ws_dir).as_posix()
            # Ignore any candidate-side `tests/` file; canonical server-trusted tests are injected below!
            if rel == "tests" or rel.startswith("tests/"):
                continue

            raw_bytes = item.read_bytes()
            file_count += 1
            total_bytes += len(raw_bytes)
            if file_count > max_files:
                raise SandboxSecurityViolation(f"Workspace exceeds maximum file quota ({max_files} files).")
            if total_bytes > max_bytes:
                raise SandboxSecurityViolation(f"Workspace exceeds maximum size quota ({max_bytes} bytes).")

            if rel.endswith(".py"):
                source_text = raw_bytes.decode("utf-8", errors="replace")
                inspect_candidate_source_security("python", source_text)

            dest = (staging_root / rel).resolve()
            if not str(dest).startswith(str(staging_root)):
                raise SandboxSecurityViolation("Staging path escape blocked.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw_bytes)

        # Inject immutable server-trusted test suite from canonical template
        for rel_path, trusted_content in canonical_files.items():
            norm = rel_path.replace("\\", "/").lstrip("/")
            if norm.startswith("tests/"):
                dest_test = (staging_root / norm).resolve()
                dest_test.parent.mkdir(parents=True, exist_ok=True)
                dest_test.write_text(trusted_content, encoding="utf-8")

        return staging_root
    except Exception:
        shutil.rmtree(staging_root, ignore_errors=True)
        raise


def execute_isolated_repo_pytest(
    ws_dir: Path,
    canonical_files: dict[str, str],
) -> dict[str, Any]:
    settings = get_settings()

    try:
        staging_dir = stage_clean_workspace_with_trusted_tests(
            ws_dir=ws_dir,
            canonical_files=canonical_files,
            max_files=settings.repo_workspace_max_files,
            max_bytes=settings.repo_workspace_max_bytes,
        )
    except SandboxSecurityViolation as exc:
        return {
            "verdict": "SECURITY_VIOLATION",
            "passed": 0,
            "failed": 1,
            "isolation_boundary": "pre_execution_static_and_quota_guard",
            "trusted_tests_enforced": True,
            "output": f"Sandbox security/quota guard blocked execution: {exc}",
        }

    try:
        docker_ok = is_docker_runtime_available()
        must_use_container = (
            settings.repo_execution_mode == "docker_isolated"
            or settings.environment in {"production", "staging"}
            or not settings.allow_local_dev_repo_runner
        )

        if docker_ok:
            cmd = build_disposable_docker_command(staging_dir, settings.repo_sandbox_docker_image)
            isolation_boundary = "disposable_docker_container"
            env = None
        elif must_use_container:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Isolated container runtime (Docker/microVM) is required for repository test execution "
                    "in this environment; direct host execution is prohibited."
                ),
            )
        else:
            # Development / CI test fallback ONLY inside disposable external staging dir with minimal env
            isolation_boundary = "staging_restricted_dev_only"
            safe_keys = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
            env = {k: os.environ[k] for k in safe_keys if k in os.environ}
            env["PYTHONPATH"] = str(staging_dir)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["TEMP"] = str(staging_dir)
            env["TMP"] = str(staging_dir)
            cmd = [
                sys.executable,
                "-B",
                "-m",
                "pytest",
                "-q",
                "--tb=short",
                "--no-header",
                "-o",
                f"cache_dir={staging_dir / '.pytest_cache'}",
            ]

        try:
            completed = subprocess.run(
                cmd,
                cwd=str(staging_dir),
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
            output = "Repository pytest execution exceeded 10.0s hard timeout."

        return {
            "verdict": verdict,
            "passed": passed,
            "failed": failed,
            "isolation_boundary": isolation_boundary,
            "trusted_tests_enforced": True,
            "output": output,
        }
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
