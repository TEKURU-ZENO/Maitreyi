from dataclasses import dataclass
from typing import Protocol


@dataclass
class RawSandboxOutput:
    provider: str
    exit_code: int | None
    timed_out: bool
    compile_error: bool
    stdout: str
    stderr: str
    compile_output: str
    runtime_ms: float
    memory_kb: int | None = None


class ExecutionProvider(Protocol):
    name: str

    def is_available(self) -> bool: ...

    def supported_languages(self) -> list[str]: ...

    def execute(
        self,
        language: str,
        harness_code: str,
        stdin_payload: str,
        timeout_seconds: float,
        memory_limit_kb: int,
    ) -> RawSandboxOutput: ...
