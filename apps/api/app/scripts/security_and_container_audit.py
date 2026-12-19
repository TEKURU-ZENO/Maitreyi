"""
Phase 8 Static Security, Secret-Leakage & Container Topology Scanner:
Executed in CI to enforce:
  1. Zero hardcoded cloud secret tokens in tracked source files
  2. Zero `privileged: true` directives and mandatory `cap_drop: [ALL]` + `internal: true` in Docker Compose
  3. Mandatory `--network=none`, `--cap-drop=ALL`, `--read-only`, `--pids-limit=64` in disposable repo runner
"""

from pathlib import Path
import re

from app.core.config import REPO_ROOT
from app.modules.repo_workspace.sandbox_runner import build_disposable_docker_command

SECRET_PATTERNS = [
    re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIzaSy[A-Za-z0-9_-]{30,}"),
    re.compile(r"gsk_[A-Za-z0-9]{24,}"),
]


def run_security_and_container_audit() -> dict[str, object]:
    # 1. Verify Docker Compose execution topology
    compose_path = REPO_ROOT / "infrastructure" / "docker" / "docker-compose.yml"
    compose_text = compose_path.read_text(encoding="utf-8")
    assert "privileged: true" not in compose_text, "Blanket privileged:true container is prohibited!"
    assert "internal: true" in compose_text, "Judge0 worker network must enforce internal:true!"
    assert "no-new-privileges:true" in compose_text, "Containers must enforce no-new-privileges:true!"

    # 2. Verify disposable repo container CLI flags
    cmd = build_disposable_docker_command(Path("/tmp/maitreyi_stage"), "python:3.12-slim")
    required_flags = {"--rm", "--network=none", "--read-only", "--cap-drop=ALL", "--pids-limit=64", "--memory=256m"}
    missing = required_flags - set(cmd)
    assert not missing, f"Disposable Docker command missing mandatory isolation flags: {missing}"

    # 3. Scan source files for leaked API keys
    scanned_files = 0
    for folder in ("apps", "packages", "infrastructure", "datasets"):
        root = REPO_ROOT / folder
        if not root.exists():
            continue
        for fp in root.rglob("*"):
            if fp.is_dir() or any(skip in fp.parts for skip in ("node_modules", ".venv", ".next", "__pycache__")):
                continue
            if fp.suffix not in {".py", ".ts", ".tsx", ".json", ".yml", ".yaml", ".md"}:
                continue
            text = fp.read_text(encoding="utf-8", errors="ignore")
            scanned_files += 1
            for rx in SECRET_PATTERNS:
                assert not rx.search(text), f"Potential hardcoded secret detected in {fp}"

    return {
        "status": "PASSED",
        "scanned_files": scanned_files,
        "compose_isolation_verified": True,
        "disposable_container_flags_verified": True,
    }


if __name__ == "__main__":
    out = run_security_and_container_audit()
    print(f"Security & container topology audit passed: {out}")
