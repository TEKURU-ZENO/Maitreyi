from dataclasses import asdict, dataclass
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

MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.00250, 0.01000),
    "gemini-2.5-flash": (0.00015, 0.00060),
    "qwen/qwen3-32b": (0.00029, 0.00059),
    "kimi-k2-0711-preview": (0.00060, 0.00250),
    "heuristic-v2": (0.0, 0.0),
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


_DISCOVERY_CACHE: tuple[float, ResolvedLLMRuntime] | None = None
_DISCOVERY_TTL_SECONDS = 12.0


def clear_llm_discovery_cache() -> None:
    global _DISCOVERY_CACHE
    _DISCOVERY_CACHE = None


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


def _select_best_local_model(installed: list[str], preferred: list[str]) -> str | None:
    usable = [m for m in installed if "embed" not in m.lower()]
    if not usable:
        return None
    lower_map = {m.lower(): m for m in usable}
    # 1. Exact preferred match
    for pref in preferred:
        if pref.lower() in lower_map:
            return lower_map[pref.lower()]
    # 2. Any Qwen model (qwen2.5-coder, qwen3, qwen2.5)
    for m in usable:
        if "qwen" in m.lower():
            return m
    # 3. Any Kimi / Moonshot local model
    for m in usable:
        if "kimi" in m.lower() or "moonshot" in m.lower():
            return m
    # 4. Prefer responsive <=9B instruct/coder models before 20B+ weights for interactive latency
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


def resolve_llm_runtime(force_refresh: bool = False) -> ResolvedLLMRuntime:
    global _DISCOVERY_CACHE
    settings = get_settings()

    if settings.llm_provider == "heuristic":
        return ResolvedLLMRuntime(
            tier="heuristic",
            provider="heuristic_fallback",
            active_model="heuristic-v2",
            secondary_model=None,
            base_url="internal://heuristic",
            is_live_neural_llm=False,
            is_fallback=True,
            status_label="Heuristic Test Mode (LLM_PROVIDER=heuristic)",
            available_local_models=[],
        )

    now = time.monotonic()
    if not force_refresh and _DISCOVERY_CACHE is not None and (now - _DISCOVERY_CACHE[0]) < _DISCOVERY_TTL_SECONDS:
        return _DISCOVERY_CACHE[1]

    # Tier 1: Cloud API keys when present (unless explicitly pinned to local_llm)
    if settings.llm_provider in {"auto", "openai_compatible"}:
        if settings.openai_api_key.strip():
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt
        if settings.gemini_api_key.strip():
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt
        if settings.groq_api_key.strip():
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt
        if settings.moonshot_api_key.strip():
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt

    # Tier 2: Automatic Local LLM (Ollama / LM Studio preferring Qwen & Kimi!)
    if settings.local_llm_enabled or settings.llm_provider == "local_llm":
        ollama_models = _discover_ollama_models(settings.ollama_base_url)
        best_ollama = _select_best_local_model(ollama_models, settings.local_llm_preferred_models)
        if best_ollama:
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt

        lms_models = _discover_lmstudio_models(settings.lmstudio_base_url)
        best_lms = _select_best_local_model(lms_models, settings.local_llm_preferred_models)
        if best_lms:
            rt = ResolvedLLMRuntime(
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
            _DISCOVERY_CACHE = (now, rt)
            return rt

    # Tier 3: Transparent Heuristic Fallback (never hidden!)
    rt = ResolvedLLMRuntime(
        tier="heuristic",
        provider="heuristic_fallback",
        active_model="heuristic-v2",
        secondary_model=None,
        base_url="internal://heuristic",
        is_live_neural_llm=False,
        is_fallback=True,
        status_label="Fallback Heuristic (Set Cloud API Key or start Ollama with qwen2.5-coder)",
        available_local_models=[],
    )
    _DISCOVERY_CACHE = (now, rt)
    return rt


def get_public_llm_status(force_refresh: bool = False) -> dict[str, Any]:
    rt = resolve_llm_runtime(force_refresh=force_refresh)
    d = asdict(rt)
    d.pop("api_key", None)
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
    prompt_version: str = "3.0",
    interview_id: str | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    """
    Multi-Tier Structured JSON LLM Executor:
      1. Cloud OpenAI / Gemini / Groq (Qwen3) / Moonshot Kimi when API key is configured
      2. Local Ollama (native `/api/chat` JSON mode preferring `qwen2.5-coder` / `kimi`) or LM Studio
      3. Deterministic `fallback_builder()` safety net with explicit telemetry logging
    """
    settings = get_settings()
    rt = resolve_llm_runtime()

    if rt.tier == "local_llm" and rt.provider == "ollama_local":
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(
                    f"{rt.base_url.rstrip('/')}/api/chat",
                    json={
                        "model": rt.active_model,
                        "stream": False,
                        "format": "json",
                        "options": {"temperature": 0.2, "num_predict": 600},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                raw_content = (data.get("message") or {}).get("content", "")
                parsed = _extract_json_object(raw_content)
                dt_ms = (time.perf_counter() - t0) * 1000.0
                log_llm_invocation(
                    db=db,
                    task_type=task_type,
                    tier=rt.tier,
                    provider=rt.provider,
                    model_name=rt.active_model,
                    prompt_version=prompt_version,
                    prompt_tokens=int(data.get("prompt_eval_count") or max(1, len(system_prompt + user_prompt) // 4)),
                    completion_tokens=int(data.get("eval_count") or max(1, len(raw_content) // 4)),
                    latency_ms=dt_ms,
                    status="success",
                    interview_id=interview_id,
                    user_id=user_id,
                )
                return parsed
        except Exception:
            dt_ms = (time.perf_counter() - t0) * 1000.0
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
                status="fallback_triggered",
                interview_id=interview_id,
                user_id=user_id,
            )

    elif rt.tier in {"cloud", "local_llm"}:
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
                        parsed = _extract_json_object(raw_content)
                        usage = data.get("usage") or {}
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        log_llm_invocation(
                            db=db,
                            task_type=task_type,
                            tier=rt.tier,
                            provider=rt.provider,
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
                            tier=rt.tier,
                            provider=rt.provider,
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
        tier="heuristic",
        provider="heuristic_fallback",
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
