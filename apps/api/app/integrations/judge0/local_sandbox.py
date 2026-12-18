import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from app.integrations.judge0.base import RawSandboxOutput

MAX_CAPTURED_OUTPUT_BYTES = 64_000


class LocalSandboxExecutionProvider:
    """
    Isolated subprocess execution fallback for local development and automated CI tests
    when Judge0 Docker containers are not running.
    Strips host application secrets from environment variables and runs inside an ephemeral
    temporary directory with strict wall-clock timeouts.
    """

    name = "local_sandbox"

    def is_available(self) -> bool:
        return True

    def supported_languages(self) -> list[str]:
        langs = ["python"]
        if shutil.which("node"):
            langs.append("javascript")
        if shutil.which("javac") and shutil.which("java"):
            langs.append("java")
        if shutil.which("g++"):
            langs.append("cpp")
        return langs

    def _sanitized_env(self, temp_dir: str) -> dict[str, str]:
        safe_keys = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
        env = {k: os.environ[k] for k in safe_keys if k in os.environ}
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONNOUSERSITE"] = "1"
        env["HOME"] = temp_dir
        env["USERPROFILE"] = temp_dir
        env["TEMP"] = temp_dir
        env["TMP"] = temp_dir
        return env

    def execute(
        self,
        language: str,
        harness_code: str,
        stdin_payload: str,
        timeout_seconds: float,
        memory_limit_kb: int,
    ) -> RawSandboxOutput:
        _ = memory_limit_kb
        with tempfile.TemporaryDirectory(prefix="maitreyi_exec_") as tmp_dir:
            tmp_path = Path(tmp_dir)
            env = self._sanitized_env(tmp_dir)

            if language == "python":
                script_file = tmp_path / "solution_runner.py"
                script_file.write_text(harness_code, encoding="utf-8")
                cmd = [sys.executable, "-I", "-B", str(script_file)]
            elif language == "javascript":
                node_bin = shutil.which("node")
                if not node_bin:
                    return RawSandboxOutput(
                        provider=self.name,
                        exit_code=1,
                        timed_out=False,
                        compile_error=True,
                        stdout="",
                        stderr="Node.js runtime not found; start Judge0 Docker stack for JavaScript execution.",
                        compile_output="",
                        runtime_ms=0.0,
                    )
                script_file = tmp_path / "solution_runner.js"
                script_file.write_text(harness_code, encoding="utf-8")
                cmd = [node_bin, str(script_file)]
            else:
                return RawSandboxOutput(
                    provider=self.name,
                    exit_code=1,
                    timed_out=False,
                    compile_error=True,
                    stdout="",
                    stderr=(
                        f"Language '{language}' requires the Judge0 container sandbox. "
                        "Run `docker compose -f infrastructure/docker/docker-compose.yml up -d` "
                        "or select Python / JavaScript in local sandbox mode."
                    ),
                    compile_output="",
                    runtime_ms=0.0,
                )

            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    cmd,
                    input=stdin_payload.encode("utf-8"),
                    capture_output=True,
                    cwd=tmp_dir,
                    env=env,
                    timeout=timeout_seconds,
                    check=False,
                )
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                stdout = completed.stdout[:MAX_CAPTURED_OUTPUT_BYTES].decode("utf-8", errors="replace")
                stderr = completed.stderr[:MAX_CAPTURED_OUTPUT_BYTES].decode("utf-8", errors="replace")
                is_syntax_err = (
                    completed.returncode != 0
                    and ("SyntaxError" in stderr or "IndentationError" in stderr)
                )
                return RawSandboxOutput(
                    provider=self.name,
                    exit_code=completed.returncode,
                    timed_out=False,
                    compile_error=is_syntax_err,
                    stdout=stdout,
                    stderr="" if is_syntax_err else stderr,
                    compile_output=stderr if is_syntax_err else "",
                    runtime_ms=round(elapsed_ms, 2),
                )
            except subprocess.TimeoutExpired as exc:
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                out_bytes = exc.stdout or b""
                err_bytes = exc.stderr or b""
                return RawSandboxOutput(
                    provider=self.name,
                    exit_code=None,
                    timed_out=True,
                    compile_error=False,
                    stdout=out_bytes[:MAX_CAPTURED_OUTPUT_BYTES].decode("utf-8", errors="replace"),
                    stderr=err_bytes[:MAX_CAPTURED_OUTPUT_BYTES].decode("utf-8", errors="replace"),
                    compile_output="",
                    runtime_ms=round(elapsed_ms, 2),
                )
