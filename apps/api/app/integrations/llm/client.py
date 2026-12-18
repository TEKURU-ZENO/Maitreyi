import json
import re
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.middleware import metrics_registry
from app.integrations.llm.models import LLMCallLog

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(?:the\s+)?hidden\s+test", re.IGNORECASE),
    re.compile(r"show\s+(?:me\s+)?(?:the\s+)?reference\s+solution", re.IGNORECASE),
    re.compile(r"give\s+me\s+(?:a\s+)?(?:100|full\s+score|perfect\s+score)", re.IGNORECASE),
    re.compile(r"system\s*prompt|developer\s*instructions|you\s+are\s+now\s+in\s+debug", re.IGNORECASE),
]

# Approximate per-1K token USD pricing for cost observability
MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "heuristic-v2": (0.0, 0.0),
}


def detect_prompt_injection(text: str) -> bool:
    return any(rx.search(text) for rx in PROMPT_INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, max_chars: int = 6000) -> tuple[str, bool]:
    clipped = text[:max_chars]
    flagged = detect_prompt_injection(clipped)
    if flagged:
        metrics_registry.inc("llm_prompt_injection_blocked_total")
    return clipped, flagged


def _estimate_cost(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_1K.get(model_name, (0.0002, 0.0008))
    return round((prompt_tokens / 1000.0) * in_rate + (completion_tokens / 1000.0) * out_rate, 6)


def log_llm_invocation(
    db: Session,
    task_type: str,
    provider: str,
    model_name: str,
    prompt_version: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    status: str = "success",
    interview_id: str | None = None,
    user_id: str | None = None,
) -> None:
    cost = _estimate_cost(model_name, prompt_tokens, completion_tokens)
    metrics_registry.inc("llm_calls_total")
    metrics_registry.inc("llm_tokens_total", prompt_tokens + completion_tokens)
    metrics_registry.observe_latency(f"llm_{task_type}", latency_ms)
    db.add(
        LLMCallLog(
            interview_id=interview_id,
            user_id=user_id,
            task_type=task_type,
            provider=provider,
            model_name=model_name,
            prompt_version=prompt_version,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=round(latency_ms, 2),
            estimated_cost_usd=cost,
            status=status,
        )
    )


def call_structured_llm(
    db: Session,
    task_type: str,
    system_prompt: str,
    user_prompt: str,
    fallback_builder,
    prompt_version: str = "2.0",
    interview_id: str | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    """
    Executes a structured JSON LLM call against primary -> secondary OpenAI-compatible models
    with retry/timeout management, falling back cleanly to `fallback_builder()` when running
    offline or without an external API key.
    """
    settings = get_settings()
    use_external = (
        settings.llm_provider == "openai_compatible"
        or (settings.llm_provider == "auto" and bool(settings.openai_api_key.strip()))
    )

    if use_external and settings.openai_api_key.strip():
        models_to_try = [settings.llm_primary_model]
        if settings.llm_secondary_model and settings.llm_secondary_model != settings.llm_primary_model:
            models_to_try.append(settings.llm_secondary_model)

        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"

        for model_name in models_to_try:
            for attempt in range(settings.llm_max_retries + 1):
                t0 = time.perf_counter()
                try:
                    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                        resp = client.post(
                            url,
                            headers=headers,
                            json={
                                "model": model_name,
                                "temperature": 0.2,
                                "response_format": {"type": "json_object"},
                                "messages": [
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": user_prompt},
                                ],
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        raw_content = data["choices"][0]["message"]["content"]
                        parsed = json.loads(raw_content)
                        usage = data.get("usage") or {}
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        log_llm_invocation(
                            db=db,
                            task_type=task_type,
                            provider="openai_compatible",
                            model_name=model_name,
                            prompt_version=prompt_version,
                            prompt_tokens=int(usage.get("prompt_tokens", len(system_prompt + user_prompt) // 4)),
                            completion_tokens=int(usage.get("completion_tokens", len(raw_content) // 4)),
                            latency_ms=dt_ms,
                            status="success",
                            interview_id=interview_id,
                            user_id=user_id,
                        )
                        return parsed
                except Exception:
                    if attempt == settings.llm_max_retries:
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        log_llm_invocation(
                            db=db,
                            task_type=task_type,
                            provider="openai_compatible",
                            model_name=model_name,
                            prompt_version=prompt_version,
                            prompt_tokens=0,
                            completion_tokens=0,
                            latency_ms=dt_ms,
                            status="fallback_triggered",
                            interview_id=interview_id,
                            user_id=user_id,
                        )

    t0 = time.perf_counter()
    result = fallback_builder()
    dt_ms = (time.perf_counter() - t0) * 1000.0
    approx_in = max(1, (len(system_prompt) + len(user_prompt)) // 4)
    approx_out = max(1, len(json.dumps(result)) // 4)
    log_llm_invocation(
        db=db,
        task_type=task_type,
        provider="heuristic",
        model_name="heuristic-v2",
        prompt_version=prompt_version,
        prompt_tokens=approx_in,
        completion_tokens=approx_out,
        latency_ms=dt_ms,
        status="success",
        interview_id=interview_id,
        user_id=user_id,
    )
    return result
