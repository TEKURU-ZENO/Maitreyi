from dataclasses import asdict, dataclass, field
import json
import re
import threading
import time
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError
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

MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "gemini-2.5-flash": (0.00015, 0.00060),
    "qwen/qwen3-32b": (0.00029, 0.00059),
    "kimi-k2-0711-preview": (0.00060, 0.00250),
    "heuristic-v3": (0.0, 0.0),
}

MODEL_CAPABILITY_PROFILES: dict[str, dict[str, Any]] = {
    "openai": {"supports_json_mode": True, "context_window": 128000, "tier": "cloud"},
    "gemini": {"supports_json_mode": True, "context_window": 1000000, "tier": "cloud"},
    "groq": {"supports_json_mode": True, "context_window": 32768, "tier": "cloud"},
    "moonshot_kimi": {"supports_json_mode": True, "context_window": 128000, "tier": "cloud"},
    "ollama_local": {"supports_json_mode": True, "context_window": 32768, "tier": "local_llm"},
    "lmstudio_local": {"supports_json_mode": False, "context_window": 32768, "tier": "local_llm"},
    "heuristic_fallback": {"supports_json_mode": True, "context_window": 16384, "tier": "heuristic"},
}


@dataclass
class ResolvedLLMRuntime:
    tier: str  # "cloud" | "local_llm" | "heuristic"
    provider: str  # "openai" | "gemini" | "groq" | "moonshot_kimi" | "ollama_local" | "lmstudio_local" | "heuristic_fallback"
    active_model: str
    secondary_model: str | None
    base_url: str
    is_live_neural_llm: bool
    is_fallback: bool
    status_label: str
    available_local_models: list[str]
    api_key: str = ""


@dataclass
class LLMExecutionMetadata:
    """Per-operation provenance recorded on every interviewer turn, JD plan, repo patch, and evaluation."""

    provider: str
    model_name: str
    tier: str
    is_live_neural_llm: bool
    is_fallback: bool
    failover_occurred: bool
    attempted_providers: list[str] = field(default_factory=list)
    prompt_version: str = "3.1"
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ProviderCircuitBreakerRegistry:
    """Thread-safe per-provider circuit breaker preventing cascading timeout stalls during provider outages."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}
        self._last_error: dict[str, str] = {}

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()
            self._opened_at.clear()
            self._last_error.clear()

    def is_available(self, provider: str) -> bool:
        if provider == "heuristic_fallback":
            return True
        settings = get_settings()
        with self._lock:
            opened = self._opened_at.get(provider)
            if opened is None:
                return True
            if (time.monotonic() - opened) >= settings.llm_circuit_breaker_cooldown_seconds:
                # Half-open probe allowed
                return True
            return False

    def record_success(self, provider: str) -> None:
        with self._lock:
            self._failures[provider] = 0
            self._opened_at.pop(provider, None)
            self._last_error.pop(provider, None)

    def record_failure(self, provider: str, reason: str) -> None:
        if provider == "heuristic_fallback":
            return
        settings = get_settings()
        with self._lock:
            count = self._failures.get(provider, 0) + 1
            self._failures[provider] = count
            self._last_error[provider] = reason[:160]
            if count >= max(1, settings.llm_circuit_breaker_threshold):
                self._opened_at[provider] = time.monotonic()
                metrics_registry.inc(f"llm_circuit_opened_{provider}_total")

    def snapshot(self) -> dict[str, dict[str, Any]]:
        settings = get_settings()
        now = time.monotonic()
        with self._lock:
            out: dict[str, dict[str, Any]] = {}
            for prov in set(list(self._failures.keys()) + list(self._opened_at.keys())):
                opened = self._opened_at.get(prov)
                if opened is None:
                    state = "CLOSED"
                elif (now - opened) >= settings.llm_circuit_breaker_cooldown_seconds:
                    state = "HALF_OPEN"
                else:
                    state = "OPEN"
                out[prov] = {
                    "state": state,
                    "consecutive_failures": self._failures.get(prov, 0),
                    "last_error": self._last_error.get(prov),
                }
            return out


circuit_breakers = ProviderCircuitBreakerRegistry()

_CHAIN_CACHE: tuple[float, list[ResolvedLLMRuntime]] | None = None
_DISCOVERY_TTL_SECONDS = 12.0


def clear_llm_discovery_cache() -> None:
    global _CHAIN_CACHE
    _CHAIN_CACHE = None
    circuit_breakers.reset()


def detect_prompt_injection(text: str) -> bool:
    return any(rx.search(text) for rx in PROMPT_INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, max_chars: int = 6000) -> tuple[str, bool]:
    clipped = text[:max_chars]
    flagged = detect_prompt_injection(clipped)
    if flagged:
        metrics_registry.inc("llm_prompt_injection_blocked_total")
    return clipped, flagged


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        obj = json.loads(cleaned[start : end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError("Model response did not contain a valid JSON object.")


def _validate_structured_payload(
    parsed: dict[str, Any],
    response_schema: type[BaseModel] | None,
) -> dict[str, Any]:
    if response_schema is None:
        return parsed
    validated = response_schema.model_validate(parsed)
    return validated.model_dump(mode="json")


def _select_best_local_model(installed: list[str], preferred: list[str]) -> str | None:
    usable = [m for m in installed if "embed" not in m.lower()]
    if not usable:
        return None
    lower_map = {m.lower(): m for m in usable}
    for pref in preferred:
        if pref.lower() in lower_map:
            return lower_map[pref.lower()]
    for m in usable:
        if "qwen" in m.lower():
            return m
    for m in usable:
        if "kimi" in m.lower() or "moonshot" in m.lower():
            return m
    for m in usable:
        if any(tag in m.lower() for tag in (":1.5b", ":3b", ":7b", ":8b", ":1b")):
            return m
    return usable[0]


def _discover_ollama_models(ollama_base_url: str) -> list[str]:
    try:
        resp = httpx.get(f"{ollama_base_url.rstrip('/')}/api/tags", timeout=1.2)
        if resp.status_code == 200:
            models = resp.json().get("models") or []
            return [str(m.get("name")) for m in models if m.get("name")]
    except Exception:
        pass
    return []


def _discover_lmstudio_models(lmstudio_base_url: str) -> list[str]:
    try:
        resp = httpx.get(f"{lmstudio_base_url.rstrip('/')}/models", timeout=0.8)
        if resp.status_code == 200:
            data = resp.json().get("data") or []
            return [str(m.get("id")) for m in data if m.get("id")]
    except Exception:
        pass
    return []


def resolve_llm_provider_chain(force_refresh: bool = False) -> list[ResolvedLLMRuntime]:
    """
    Phase 1 Full Ordered Multi-Provider Failover Chain:
      Cloud (OpenAI -> Gemini -> Groq -> Moonshot Kimi)
      -> Local Ollama (Qwen / Kimi)
      -> Local LM Studio
      -> Transparent Heuristic Safety Net (`heuristic-v3`)
    """
    global _CHAIN_CACHE
    settings = get_settings()

    heuristic_rt = ResolvedLLMRuntime(
        tier="heuristic",
        provider="heuristic_fallback",
        active_model="heuristic-v3",
        secondary_model=None,
        base_url="internal://heuristic",
        is_live_neural_llm=False,
        is_fallback=True,
        status_label=(
            "Heuristic Mode (LLM_PROVIDER=heuristic)"
            if settings.llm_provider == "heuristic"
            else "Fallback Heuristic (Configure Cloud API Key or start local Ollama Qwen/Kimi)"
        ),
        available_local_models=[],
    )

    if settings.llm_provider == "heuristic":
        return [heuristic_rt]

    now = time.monotonic()
    if not force_refresh and _CHAIN_CACHE is not None and (now - _CHAIN_CACHE[0]) < _DISCOVERY_TTL_SECONDS:
        return list(_CHAIN_CACHE[1])

    chain: list[ResolvedLLMRuntime] = []

    # Tier 1: Configured Cloud Providers
    if settings.llm_provider in {"auto", "openai_compatible"}:
        if settings.openai_api_key.strip():
            chain.append(
                ResolvedLLMRuntime(
                    tier="cloud",
                    provider="openai",
                    active_model=settings.llm_primary_model,
                    secondary_model=settings.llm_secondary_model,
                    base_url=settings.openai_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Cloud AI · OpenAI ({settings.llm_primary_model})",
                    available_local_models=[],
                    api_key=settings.openai_api_key.strip(),
                )
            )
        if settings.gemini_api_key.strip():
            chain.append(
                ResolvedLLMRuntime(
                    tier="cloud",
                    provider="gemini",
                    active_model=settings.gemini_model,
                    secondary_model=None,
                    base_url=settings.gemini_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Cloud AI · Google Gemini ({settings.gemini_model})",
                    available_local_models=[],
                    api_key=settings.gemini_api_key.strip(),
                )
            )
        if settings.groq_api_key.strip():
            chain.append(
                ResolvedLLMRuntime(
                    tier="cloud",
                    provider="groq",
                    active_model=settings.groq_model,
                    secondary_model=None,
                    base_url=settings.groq_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Cloud AI · Groq ({settings.groq_model})",
                    available_local_models=[],
                    api_key=settings.groq_api_key.strip(),
                )
            )
        if settings.moonshot_api_key.strip():
            chain.append(
                ResolvedLLMRuntime(
                    tier="cloud",
                    provider="moonshot_kimi",
                    active_model=settings.kimi_model,
                    secondary_model=None,
                    base_url=settings.moonshot_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Cloud AI · Moonshot Kimi ({settings.kimi_model})",
                    available_local_models=[],
                    api_key=settings.moonshot_api_key.strip(),
                )
            )

    # Tier 2: Local Ollama -> Local LM Studio (always appended behind Cloud when enabled so Cloud failures fail over locally!)
    if settings.local_llm_enabled or settings.llm_provider == "local_llm":
        ollama_models = _discover_ollama_models(settings.ollama_base_url)
        best_ollama = _select_best_local_model(ollama_models, settings.local_llm_preferred_models)
        if best_ollama:
            chain.append(
                ResolvedLLMRuntime(
                    tier="local_llm",
                    provider="ollama_local",
                    active_model=best_ollama,
                    secondary_model=None,
                    base_url=settings.ollama_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Local LLM · Ollama ({best_ollama})",
                    available_local_models=ollama_models,
                )
            )

        lms_models = _discover_lmstudio_models(settings.lmstudio_base_url)
        best_lms = _select_best_local_model(lms_models, settings.local_llm_preferred_models)
        if best_lms:
            chain.append(
                ResolvedLLMRuntime(
                    tier="local_llm",
                    provider="lmstudio_local",
                    active_model=best_lms,
                    secondary_model=None,
                    base_url=settings.lmstudio_base_url,
                    is_live_neural_llm=True,
                    is_fallback=False,
                    status_label=f"Live Local LLM · LM Studio ({best_lms})",
                    available_local_models=lms_models,
                    api_key="lm-studio",
                )
            )

    # Tier 3: Disclosed Heuristic Safety Net
    chain.append(heuristic_rt)
    _CHAIN_CACHE = (now, chain)
    return list(chain)


def resolve_llm_runtime(force_refresh: bool = False) -> ResolvedLLMRuntime:
    chain = resolve_llm_provider_chain(force_refresh=force_refresh)
    for candidate in chain:
        if circuit_breakers.is_available(candidate.provider):
            return candidate
    return chain[-1]


def get_public_llm_status(force_refresh: bool = False) -> dict[str, Any]:
    chain = resolve_llm_provider_chain(force_refresh=force_refresh)
    active = next((c for c in chain if circuit_breakers.is_available(c.provider)), chain[-1])
    d = asdict(active)
    d.pop("api_key", None)
    d["capability_profile"] = MODEL_CAPABILITY_PROFILES.get(active.provider, {})
    d["failover_chain"] = [
        {
            "tier": c.tier,
            "provider": c.provider,
            "model": c.active_model,
            "circuit_available": circuit_breakers.is_available(c.provider),
        }
        for c in chain
    ]
    d["circuit_breakers"] = circuit_breakers.snapshot()
    return d


def _estimate_cost(tier: str, model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    if tier in {"local_llm", "heuristic"}:
        return 0.0
    in_rate, out_rate = MODEL_PRICING_PER_1K.get(model_name, (0.0002, 0.0008))
    return round((prompt_tokens / 1000.0) * in_rate + (completion_tokens / 1000.0) * out_rate, 6)


def log_llm_invocation(
    db: Session,
    task_type: str,
    tier: str,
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
    cost = _estimate_cost(tier, model_name, prompt_tokens, completion_tokens)
    metrics_registry.inc("llm_calls_total")
    metrics_registry.inc(f"llm_provider_{provider}_total")
    metrics_registry.inc(f"llm_model_{model_name}_total")
    metrics_registry.inc(f"llm_status_{status}_total")
    if status == "malformed_output":
        metrics_registry.inc("llm_malformed_outputs_total")
    elif status == "provider_error":
        metrics_registry.inc("llm_provider_failures_total")
    metrics_registry.inc("llm_tokens_total", prompt_tokens + completion_tokens)
    metrics_registry.observe_latency(f"llm_{task_type}", latency_ms)
    metrics_registry.observe_latency(f"llm_model_{model_name}", latency_ms)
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


def call_structured_llm_with_meta(
    db: Session,
    task_type: str,
    system_prompt: str,
    user_prompt: str,
    fallback_builder,
    response_schema: type[BaseModel] | None = None,
    prompt_version: str = "3.1",
    interview_id: str | None = None,
    user_id: str | None = None,
) -> tuple[dict[str, Any], LLMExecutionMetadata]:
    """
    Phase 1 Failover-Resilient Structured JSON LLM Executor:
      1. Walks the full ordered provider chain: Cloud -> Local Ollama -> Local LM Studio -> Heuristic
      2. Enforces per-provider circuit breakers and exponential-backoff retries
      3. Distinguishes `provider_error` from `malformed_output` (JSON / Pydantic schema failure)
      4. Returns exact per-operation `LLMExecutionMetadata` so every decision/score records its generating model
    """
    settings = get_settings()
    chain = resolve_llm_provider_chain()
    attempted: list[str] = []
    had_prior_failure = False

    for rt in chain:
        if rt.provider == "heuristic_fallback":
            break

        if not circuit_breakers.is_available(rt.provider):
            attempted.append(f"{rt.provider}:circuit_open")
            had_prior_failure = True
            continue

        if rt.provider == "ollama_local":
            for attempt in range(settings.llm_max_retries + 1):
                t0 = time.perf_counter()
                try:
                    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                        resp = client.post(
                            f"{rt.base_url.rstrip('/')}/api/chat",
                            json={
                                "model": rt.active_model,
                                "stream": False,
                                "format": "json",
                                "options": {"temperature": 0.2, "num_predict": 650},
                                "messages": [
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": user_prompt},
                                ],
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        raw_content = (data.get("message") or {}).get("content", "")
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        try:
                            parsed = _validate_structured_payload(
                                _extract_json_object(raw_content),
                                response_schema,
                            )
                        except (ValueError, ValidationError, json.JSONDecodeError) as parse_exc:
                            log_llm_invocation(
                                db=db,
                                task_type=task_type,
                                tier=rt.tier,
                                provider=rt.provider,
                                model_name=rt.active_model,
                                prompt_version=prompt_version,
                                prompt_tokens=int(data.get("prompt_eval_count") or 0),
                                completion_tokens=int(data.get("eval_count") or 0),
                                latency_ms=dt_ms,
                                status="malformed_output",
                                interview_id=interview_id,
                                user_id=user_id,
                            )
                            circuit_breakers.record_failure(rt.provider, f"malformed_output:{parse_exc}")
                            attempted.append(f"{rt.provider}:malformed_output")
                            had_prior_failure = True
                            break

                        circuit_breakers.record_success(rt.provider)
                        attempted.append(f"{rt.provider}:success")
                        log_llm_invocation(
                            db=db,
                            task_type=task_type,
                            tier=rt.tier,
                            provider=rt.provider,
                            model_name=rt.active_model,
                            prompt_version=prompt_version,
                            prompt_tokens=int(
                                data.get("prompt_eval_count") or max(1, len(system_prompt + user_prompt) // 4)
                            ),
                            completion_tokens=int(data.get("eval_count") or max(1, len(raw_content) // 4)),
                            latency_ms=dt_ms,
                            status="success",
                            interview_id=interview_id,
                            user_id=user_id,
                        )
                        meta = LLMExecutionMetadata(
                            provider=rt.provider,
                            model_name=rt.active_model,
                            tier=rt.tier,
                            is_live_neural_llm=True,
                            is_fallback=False,
                            failover_occurred=had_prior_failure,
                            attempted_providers=attempted,
                            prompt_version=prompt_version,
                            latency_ms=round(dt_ms, 2),
                        )
                        return parsed, meta
                except Exception as exc:
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    if attempt < settings.llm_max_retries:
                        time.sleep(min(0.4, 0.12 * (2**attempt)))
                        continue
                    log_llm_invocation(
                        db=db,
                        task_type=task_type,
                        tier=rt.tier,
                        provider=rt.provider,
                        model_name=rt.active_model,
                        prompt_version=prompt_version,
                        prompt_tokens=0,
                        completion_tokens=0,
                        latency_ms=dt_ms,
                        status="provider_error",
                        interview_id=interview_id,
                        user_id=user_id,
                    )
                    circuit_breakers.record_failure(rt.provider, str(exc))
                    attempted.append(f"{rt.provider}:provider_error")
                    had_prior_failure = True

        else:
            models_to_try = [rt.active_model]
            if rt.secondary_model and rt.secondary_model != rt.active_model:
                models_to_try.append(rt.secondary_model)

            headers = {"Content-Type": "application/json"}
            if rt.api_key:
                headers["Authorization"] = f"Bearer {rt.api_key}"
            url = f"{rt.base_url.rstrip('/')}/chat/completions"

            for model_name in models_to_try:
                for attempt in range(settings.llm_max_retries + 1):
                    t0 = time.perf_counter()
                    try:
                        req_body: dict[str, Any] = {
                            "model": model_name,
                            "temperature": 0.2,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                        }
                        if rt.tier == "cloud":
                            req_body["response_format"] = {"type": "json_object"}
                        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                            resp = client.post(url, headers=headers, json=req_body)
                            resp.raise_for_status()
                            data = resp.json()
                            raw_content = data["choices"][0]["message"]["content"]
                            usage = data.get("usage") or {}
                            dt_ms = (time.perf_counter() - t0) * 1000.0
                            try:
                                parsed = _validate_structured_payload(
                                    _extract_json_object(raw_content),
                                    response_schema,
                                )
                            except (ValueError, ValidationError, json.JSONDecodeError) as parse_exc:
                                log_llm_invocation(
                                    db=db,
                                    task_type=task_type,
                                    tier=rt.tier,
                                    provider=rt.provider,
                                    model_name=model_name,
                                    prompt_version=prompt_version,
                                    prompt_tokens=int(usage.get("prompt_tokens", 0)),
                                    completion_tokens=int(usage.get("completion_tokens", 0)),
                                    latency_ms=dt_ms,
                                    status="malformed_output",
                                    interview_id=interview_id,
                                    user_id=user_id,
                                )
                                circuit_breakers.record_failure(rt.provider, f"malformed_output:{parse_exc}")
                                attempted.append(f"{rt.provider}({model_name}):malformed_output")
                                had_prior_failure = True
                                break

                            circuit_breakers.record_success(rt.provider)
                            attempted.append(f"{rt.provider}({model_name}):success")
                            log_llm_invocation(
                                db=db,
                                task_type=task_type,
                                tier=rt.tier,
                                provider=rt.provider,
                                model_name=model_name,
                                prompt_version=prompt_version,
                                prompt_tokens=int(
                                    usage.get("prompt_tokens", max(1, len(system_prompt + user_prompt) // 4))
                                ),
                                completion_tokens=int(usage.get("completion_tokens", max(1, len(raw_content) // 4))),
                                latency_ms=dt_ms,
                                status="success",
                                interview_id=interview_id,
                                user_id=user_id,
                            )
                            meta = LLMExecutionMetadata(
                                provider=rt.provider,
                                model_name=model_name,
                                tier=rt.tier,
                                is_live_neural_llm=True,
                                is_fallback=False,
                                failover_occurred=had_prior_failure,
                                attempted_providers=attempted,
                                prompt_version=prompt_version,
                                latency_ms=round(dt_ms, 2),
                            )
                            return parsed, meta
                    except Exception as exc:
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        if attempt < settings.llm_max_retries:
                            time.sleep(min(0.4, 0.12 * (2**attempt)))
                            continue
                        log_llm_invocation(
                            db=db,
                            task_type=task_type,
                            tier=rt.tier,
                            provider=rt.provider,
                            model_name=model_name,
                            prompt_version=prompt_version,
                            prompt_tokens=0,
                            completion_tokens=0,
                            latency_ms=dt_ms,
                            status="provider_error",
                            interview_id=interview_id,
                            user_id=user_id,
                        )
                        circuit_breakers.record_failure(rt.provider, str(exc))
                        attempted.append(f"{rt.provider}({model_name}):provider_error")
                        had_prior_failure = True

    # Terminal Disclosed Heuristic Safety Net
    t0 = time.perf_counter()
    result = fallback_builder()
    dt_ms = (time.perf_counter() - t0) * 1000.0
    attempted.append("heuristic_fallback:disclosed_fallback")
    approx_in = max(1, (len(system_prompt) + len(user_prompt)) // 4)
    approx_out = max(1, len(json.dumps(result)) // 4)
    log_llm_invocation(
        db=db,
        task_type=task_type,
        tier="heuristic",
        provider="heuristic_fallback",
        model_name="heuristic-v3",
        prompt_version=prompt_version,
        prompt_tokens=approx_in,
        completion_tokens=approx_out,
        latency_ms=dt_ms,
        status="fallback_disclosed" if had_prior_failure else "success",
        interview_id=interview_id,
        user_id=user_id,
    )
    meta = LLMExecutionMetadata(
        provider="heuristic_fallback",
        model_name="heuristic-v3",
        tier="heuristic",
        is_live_neural_llm=False,
        is_fallback=True,
        failover_occurred=had_prior_failure,
        attempted_providers=attempted,
        prompt_version=prompt_version,
        latency_ms=round(dt_ms, 2),
    )
    return result, meta


def call_structured_llm(
    db: Session,
    task_type: str,
    system_prompt: str,
    user_prompt: str,
    fallback_builder,
    response_schema: type[BaseModel] | None = None,
    prompt_version: str = "3.1",
    interview_id: str | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    parsed, _ = call_structured_llm_with_meta(
        db=db,
        task_type=task_type,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        fallback_builder=fallback_builder,
        response_schema=response_schema,
        prompt_version=prompt_version,
        interview_id=interview_id,
        user_id=user_id,
    )
    return parsed
