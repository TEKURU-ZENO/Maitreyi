import base64
import time

import httpx

from app.core.config import get_settings
from app.integrations.judge0.base import RawSandboxOutput

JUDGE0_LANGUAGE_IDS: dict[str, int] = {
    "python": 71,      # Python (3.8+)
    "javascript": 63,  # JavaScript (Node.js)
    "java": 62,        # Java (OpenJDK)
    "cpp": 54,         # C++ (GCC 9.2.0)
}

# Complete Judge0 CE 1..14 status classification table (Phase 1.4)
JUDGE0_STATUS_MAP: dict[int, tuple[str, str]] = {
    1: ("QUEUED", "In Queue"),
    2: ("RUNNING", "Processing"),
    3: ("ACCEPTED", "Accepted"),
    4: ("WRONG_ANSWER", "Wrong Answer"),
    5: ("TIME_LIMIT_EXCEEDED", "Time Limit Exceeded"),
    6: ("COMPILATION_ERROR", "Compilation Error"),
    7: ("RUNTIME_ERROR", "Runtime Error (SIGSEGV)"),
    8: ("RUNTIME_ERROR", "Runtime Error (SIGXFSZ — Output Limit)"),
    9: ("RUNTIME_ERROR", "Runtime Error (SIGFPE — Floating Point / DivZero)"),
    10: ("RUNTIME_ERROR", "Runtime Error (SIGABRT)"),
    11: ("RUNTIME_ERROR", "Runtime Error (NZEC — Non-Zero Exit)"),
    12: ("RUNTIME_ERROR", "Runtime Error (Other)"),
    13: ("INTERNAL_ERROR", "Internal Sandbox Error"),
    14: ("COMPILATION_ERROR", "Exec Format Error"),
}


def normalize_judge0_status(status_id: int) -> tuple[str, str]:
    return JUDGE0_STATUS_MAP.get(status_id, ("INTERNAL_ERROR", f"Unknown Judge0 Status ({status_id})"))


def _b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64_decode(encoded: str | None) -> str:
    if not encoded:
        return ""
    try:
        return base64.b64decode(encoded).decode("utf-8", errors="replace")
    except Exception:
        return encoded


class Judge0ExecutionProvider:
    name = "judge0"

    def __init__(self, base_url: str, api_key: str = "") -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Auth-Token"] = self.api_key
            headers["X-RapidAPI-Key"] = self.api_key
        return headers

    def supported_languages(self) -> list[str]:
        return list(JUDGE0_LANGUAGE_IDS.keys())

    def is_available(self) -> bool:
        try:
            resp = httpx.get(
                f"{self.base_url}/about",
                headers=self._headers(),
                timeout=1.5,
            )
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def execute(
        self,
        language: str,
        harness_code: str,
        stdin_payload: str,
        timeout_seconds: float,
        memory_limit_kb: int,
    ) -> RawSandboxOutput:
        settings = get_settings()
        language_id = JUDGE0_LANGUAGE_IDS.get(language)
        if language_id is None:
            return RawSandboxOutput(
                provider=self.name,
                exit_code=1,
                timed_out=False,
                compile_error=True,
                stdout="",
                stderr=f"Unsupported Judge0 language: {language}",
                compile_output="",
                runtime_ms=0.0,
            )

        payload = {
            "language_id": language_id,
            "source_code": _b64_encode(harness_code),
            "stdin": _b64_encode(stdin_payload),
            "cpu_time_limit": min(max(timeout_seconds, 1.0), 15.0),
            "cpu_extra_time": 0.5,
            "wall_time_limit": min(max(timeout_seconds * 2.0, 2.0), 20.0),
            "memory_limit": memory_limit_kb,
            "stack_limit": 64000,
            "max_processes_and_or_threads": settings.execution_max_processes,
            "max_file_size": 1024,
            "enable_network": False,
        }

        started = time.perf_counter()
        with httpx.Client(timeout=timeout_seconds + 10.0) as client:
            resp = client.post(
                f"{self.base_url}/submissions?base64_encoded=true&wait=true",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

            token = data.get("token")
            status_id = int((data.get("status") or {}).get("id", 0))
            polls = 0
            while token and status_id in (1, 2) and polls < 25:
                time.sleep(0.25)
                polls += 1
                poll_resp = client.get(
                    f"{self.base_url}/submissions/{token}?base64_encoded=true",
                    headers=self._headers(),
                )
                poll_resp.raise_for_status()
                data = poll_resp.json()
                status_id = int((data.get("status") or {}).get("id", 0))

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        status_id = int((data.get("status") or {}).get("id", 0))
        norm_verdict, status_desc = normalize_judge0_status(status_id)
        judge_time = data.get("time")
        runtime_ms = float(judge_time) * 1000.0 if judge_time is not None else round(elapsed_ms, 2)
        stderr_decoded = _b64_decode(data.get("stderr"))
        if norm_verdict in {"RUNTIME_ERROR", "INTERNAL_ERROR"} and status_desc and status_desc not in stderr_decoded:
            stderr_decoded = f"[{status_desc}] {stderr_decoded}".strip()

        return RawSandboxOutput(
            provider=self.name,
            exit_code=0 if status_id == 3 else 1,
            timed_out=(norm_verdict == "TIME_LIMIT_EXCEEDED"),
            compile_error=(norm_verdict == "COMPILATION_ERROR"),
            stdout=_b64_decode(data.get("stdout")),
            stderr=stderr_decoded,
            compile_output=_b64_decode(data.get("compile_output")),
            runtime_ms=round(runtime_ms, 2),
            memory_kb=data.get("memory"),
        )
