from collections import Counter
import re
import threading
import time
import uuid

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger, request_id_ctx

logger = get_logger("http")

SENSITIVE_QUERY_RE = re.compile(
    r"((?:^|&)(?:token|ticket|access_token|refresh_token|invite_token|share_token|api_key|key|secret|password|authorization)=)[^&]*",
    re.IGNORECASE,
)


def redact_query_string(query: str) -> str:
    if not query:
        return ""
    return SENSITIVE_QUERY_RE.sub(r"\1[REDACTED]", query)


def redact_ws_subprotocols(subprotocols: list[str] | tuple[str, ...]) -> list[str]:
    redacted: list[str] = []
    for proto in subprotocols:
        if proto.lower().startswith("ticket.") or proto.lower().startswith("bearer."):
            prefix = proto.split(".", 1)[0]
            redacted.append(f"{prefix}.[REDACTED]")
        else:
            redacted.append(proto)
    return redacted


class PlatformMetricsRegistry:
    """In-process observability counters and latency histograms for Prometheus & JSON health exports."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.counters: Counter[str] = Counter()
        self.latency_sums_ms: dict[str, float] = {}
        self.latency_counts: Counter[str] = Counter()

    def inc(self, metric: str, amount: int = 1) -> None:
        with self._lock:
            self.counters[metric] += amount

    def observe_latency(self, metric: str, duration_ms: float) -> None:
        with self._lock:
            self.latency_sums_ms[metric] = self.latency_sums_ms.get(metric, 0.0) + duration_ms
            self.latency_counts[metric] += 1

    def snapshot(self) -> dict:
        with self._lock:
            averages = {
                k: round(self.latency_sums_ms[k] / max(self.latency_counts[k], 1), 2)
                for k in self.latency_sums_ms
            }
            return {
                "counters": dict(self.counters),
                "average_latency_ms": averages,
                "sample_counts": dict(self.latency_counts),
            }

    def render_prometheus(self) -> str:
        snap = self.snapshot()
        lines: list[str] = [
            "# HELP maitreyi_events_total Total platform counter events",
            "# TYPE maitreyi_events_total counter",
        ]
        for key, val in sorted(snap["counters"].items()):
            safe_key = key.replace(".", "_").replace("-", "_")
            lines.append(f'maitreyi_events_total{{metric="{safe_key}"}} {val}')
        lines.append("# HELP maitreyi_latency_avg_ms Average latency in milliseconds")
        lines.append("# TYPE maitreyi_latency_avg_ms gauge")
        for key, val in sorted(snap["average_latency_ms"].items()):
            safe_key = key.replace(".", "_").replace("-", "_")
            lines.append(f'maitreyi_latency_avg_ms{{operation="{safe_key}"}} {val}')
        return "\n".join(lines) + "\n"


metrics_registry = PlatformMetricsRegistry()


class ObservabilityAndSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        try:
            response: Response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            metrics_registry.inc("http_requests_total")
            metrics_registry.inc(f"http_status_{response.status_code // 100}xx")
            metrics_registry.observe_latency("http_request", elapsed_ms)

            # Security headers (OWASP hardening — Phase 11.4)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

            safe_qs = redact_query_string(request.url.query)
            logged_path = f"{request.url.path}?{safe_qs}" if safe_qs else request.url.path
            logger.info(
                f"{request.method} {logged_path} -> {response.status_code}",
                extra={
                    "path": logged_path,
                    "status_code": response.status_code,
                    "duration_ms": elapsed_ms,
                },
            )
            return response
        finally:
            request_id_ctx.reset(token)
