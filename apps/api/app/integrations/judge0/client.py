import base64
import time

import httpx

from app.integrations.judge0.base import RawSandboxOutput

# Standard Judge0 CE language IDs
JUDGE0_LANGUAGE_IDS: dict[str, int] = {
    "python": 71,      # Python (3.8+)
    "javascript": 63,  # JavaScript (Node.js)
    "java": 62,        # Java (OpenJDK)
    "cpp": 54,         # C++ (GCC 9.2.0)
}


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
            "wall_time_limit": min(max(timeout_seconds * 2.0, 2.0), 20.0),
            "memory_limit": memory_limit_kb,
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

            # Fallback polling if Judge0 worker has wait=false configured
            token = data.get("token")
            status_id = (data.get("status") or {}).get("id", 0)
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
                status_id = (data.get("status") or {}).get("id", 0)

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        status_id = (data.get("status") or {}).get("id", 0)
        judge_time = data.get("time")
        runtime_ms = float(judge_time) * 1000.0 if judge_time is not None else round(elapsed_ms, 2)

        return RawSandboxOutput(
            provider=self.name,
            exit_code=0 if status_id == 3 else 1,
            timed_out=(status_id == 5),
            compile_error=(status_id == 6),
            stdout=_b64_decode(data.get("stdout")),
            stderr=_b64_decode(data.get("stderr")),
            compile_output=_b64_decode(data.get("compile_output")),
            runtime_ms=round(runtime_ms, 2),
            memory_kb=data.get("memory"),
        )
