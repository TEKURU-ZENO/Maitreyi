"""
Normalized Engineering Skill & Competency Ontology (Phase 2):
- Maps free-text JD requirements and LLM-extracted skills to canonical competency nodes
- Attaches verbatim JD evidence quotes to every extracted mandatory/optional competency
- Computes semantic TF-IDF / concept-graph similarity between competencies and verified interview questions
"""

from collections import Counter
import math
import re
from typing import Any

TOKEN_RE = re.compile(r"[a-z0-9_+#-]+")

COMPETENCY_ONTOLOGY: dict[str, dict[str, Any]] = {
    "comp_transformers_attention": {
        "id": "comp_transformers_attention",
        "label": "Transformers & Attention Architecture",
        "track": "AI/ML",
        "role": "AI/ML",
        "rubric_boost": "technical_understanding",
        "concepts": [
            "transformer", "attention", "self-attention", "causal", "softmax", "logit",
            "flashattention", "autoregressive", "multi-head", "positional", "pytorch", "deep learning",
        ],
    },
    "comp_lora_peft": {
        "id": "comp_lora_peft",
        "label": "LoRA & Parameter-Efficient Fine-Tuning",
        "track": "AI/ML",
        "role": "AI/ML",
        "rubric_boost": "algorithmic_efficiency",
        "concepts": [
            "lora", "peft", "fine-tuning", "fine-tune", "sft", "rlhf", "dpo", "adapter",
            "low-rank", "bottleneck", "qlora", "post-training", "alignment",
        ],
    },
    "comp_hybrid_rag": {
        "id": "comp_hybrid_rag",
        "label": "Hybrid RAG & Information Retrieval",
        "track": "AI/ML",
        "role": "AI/ML",
        "rubric_boost": "problem_solving",
        "concepts": [
            "rag", "retrieval", "embedding", "vector", "bm25", "reciprocal rank", "rrf",
            "rerank", "reranking", "lexical", "semantic search", "chunking",
        ],
    },
    "comp_llm_serving_kv": {
        "id": "comp_llm_serving_kv",
        "label": "LLM Serving, Paged KV-Cache & Inference",
        "track": "AI/ML",
        "role": "AI/ML",
        "rubric_boost": "algorithmic_efficiency",
        "concepts": [
            "vllm", "kv-cache", "kv cache", "pagedattention", "paged kv", "llm inference", "model serving",
            "prefix cache", "kv eviction", "quantization", "continuous batching", "tensorrt",
        ],
    },
    "comp_model_eval_calibration": {
        "id": "comp_model_eval_calibration",
        "label": "Model Evaluation, Probability Calibration & Psychometrics",
        "track": "AI/ML",
        "role": "AI/ML",
        "rubric_boost": "technical_understanding",
        "concepts": [
            "calibration", "ece", "brier", "cross-entropy", "log-loss", "evaluation", "benchmark",
            "inter-rater", "reliability", "auc", "f1", "statistical", "drift",
        ],
    },
    "comp_distributed_systems": {
        "id": "comp_distributed_systems",
        "label": "Distributed Sharding & Consistent Hashing",
        "track": "System Design",
        "role": "Backend",
        "rubric_boost": "technical_understanding",
        "concepts": [
            "distributed", "consistent hash", "ring", "virtual node", "sharding", "shard",
            "replication", "partition", "consensus", "raft", "high availability",
        ],
    },
    "comp_api_resilience_ratelimit": {
        "id": "comp_api_resilience_ratelimit",
        "label": "API Resilience, Rate Limiting & Backpressure",
        "track": "Backend",
        "role": "Backend",
        "rubric_boost": "code_quality",
        "concepts": [
            "rate limit", "token bucket", "throttle", "idempotency", "backpressure",
            "microservice", "fastapi", "grpc", "rest", "gateway", "circuit breaker",
        ],
    },
    "comp_stream_watermarks": {
        "id": "comp_stream_watermarks",
        "label": "Event-Time Streaming & Watermark Aggregation",
        "track": "Data Engineering",
        "role": "Data Engineering",
        "rubric_boost": "functional_correctness",
        "concepts": [
            "streaming", "flink", "spark", "kafka", "watermark", "event-time", "out-of-order",
            "tumbling", "windowing", "late arrival", "data pipeline",
        ],
    },
    "comp_sql_analytics": {
        "id": "comp_sql_analytics",
        "label": "Relational Modeling & Analytical SQL",
        "track": "Database",
        "role": "Data Engineering",
        "rubric_boost": "functional_correctness",
        "concepts": [
            "sql", "postgres", "postgresql", "window function", "olap", "query", "indexing",
            "transaction", "warehouse", "etl", "dbt",
        ],
    },
    "comp_frontend_vdom": {
        "id": "comp_frontend_vdom",
        "label": "Frontend Architecture & Keyed Reconciliation",
        "track": "Frontend",
        "role": "Frontend",
        "rubric_boost": "code_quality",
        "concepts": [
            "react", "next.js", "typescript", "virtual dom", "vdom", "reconciliation",
            "diffing", "keyed", "frontend", "browser", "rendering", "ui",
        ],
    },
    "comp_network_security": {
        "id": "comp_network_security",
        "label": "Network Routing, Replay Defense & Application Security",
        "track": "Cybersecurity",
        "role": "Cybersecurity",
        "rubric_boost": "functional_correctness",
        "concepts": [
            "security", "cybersecurity", "replay", "nonce", "hmac", "tls", "cidr",
            "routing", "longest-prefix", "owasp", "sandbox", "isolation", "cryptography",
        ],
    },
    "comp_os_caching": {
        "id": "comp_os_caching",
        "label": "Systems Memory Management & Caching Policies",
        "track": "Operating Systems",
        "role": "Backend",
        "rubric_boost": "algorithmic_efficiency",
        "concepts": [
            "lru", "page fault", "cache eviction", "operating system", "concurrency",
            "memory", "kernel", "thread", "lock",
        ],
    },
    "comp_incident_ownership": {
        "id": "comp_incident_ownership",
        "label": "Production Incident Triage & Engineering Judgment",
        "track": "Behavioral",
        "role": "SDE",
        "rubric_boost": "communication",
        "concepts": [
            "incident", "on-call", "postmortem", "triage", "blast radius", "slo", "sla",
            "mentorship", "cross-functional", "stakeholder", "ownership",
        ],
    },
    "comp_core_dsa": {
        "id": "comp_core_dsa",
        "label": "Core Algorithms, Graphs & Dynamic Programming",
        "track": "DSA",
        "role": "SDE",
        "rubric_boost": "problem_solving",
        "concepts": [
            "algorithm", "data structure", "graph", "tree", "dynamic programming",
            "binary search", "sliding window", "heap", "trie", "complexity",
        ],
    },
}


def _concept_in_text(concept: str, lowered_text: str) -> bool:
    if len(concept) <= 4 and " " not in concept:
        return re.search(rf"\b{re.escape(concept)}\b", lowered_text) is not None
    return re.search(rf"(?<![a-z0-9]){re.escape(concept)}(?![a-z0-9])", lowered_text) is not None
def _tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if len(t) >= 2]


def _cosine_counter(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    num = sum(a[k] * b[k] for k in common)
    if num == 0:
        return 0.0
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den > 0 else 0.0


def _char_trigrams(text: str) -> Counter[str]:
    s = re.sub(r"\s+", " ", text.lower().strip())
    if len(s) < 3:
        return Counter([s]) if s else Counter()
    return Counter(s[i : i + 3] for i in range(len(s) - 2))


def normalize_skill_to_ontology(skill_phrase: str) -> dict[str, Any]:
    """Maps any free-text skill or LLM-extracted phrase onto the closest canonical ontology node."""
    lower = skill_phrase.lower().strip()
    phrase_tokens = Counter(_tokenize(lower))
    phrase_trigrams = _char_trigrams(lower)

    best_node = COMPETENCY_ONTOLOGY["comp_core_dsa"]
    best_score = -1.0

    for node in COMPETENCY_ONTOLOGY.values():
        exact_bonus = 0.0
        for concept in node["concepts"]:
            if _concept_in_text(concept, lower) or lower == concept:
                exact_bonus = max(exact_bonus, 0.55)
        node_text = node["label"] + " " + " ".join(node["concepts"])
        tok_sim = _cosine_counter(phrase_tokens, Counter(_tokenize(node_text)))
        tri_sim = _cosine_counter(phrase_trigrams, _char_trigrams(node_text))
        score = exact_bonus + tok_sim * 0.65 + tri_sim * 0.35
        if score > best_score:
            best_score = score
            best_node = node

    return {
        "competency_id": best_node["id"],
        "canonical_label": best_node["label"],
        "raw_skill": skill_phrase.strip(),
        "track": best_node["track"],
        "role": best_node["role"],
        "rubric_boost": best_node["rubric_boost"],
        "match_confidence": round(min(0.99, max(0.35, best_score)), 2),
    }


def extract_structured_jd_signals(raw_jd_text: str) -> dict[str, Any]:
    """
    Splits a JD into clauses/bullets, classifies mandatory vs optional sections and responsibilities,
    and attaches exact JD evidence quotes to every matched competency node.
    """
    lines = [ln.strip(" -\t•*") for ln in re.split(r"[\r\n]+|(?<=[.!?])\s+", raw_jd_text) if len(ln.strip()) >= 8]

    in_optional = False
    responsibilities: list[str] = []
    evidence_by_comp: dict[str, dict[str, Any]] = {}

    opt_headers = ("nice to have", "preferred", "bonus", "optional", "plus:")
    req_headers = ("mandatory", "required", "requirements", "must have", "qualifications")
    resp_verbs = ("design", "build", "architect", "own", "develop", "lead", "optimize", "implement", "collaborate")

    for ln in lines:
        low = ln.lower()
        if any(h in low for h in opt_headers) and len(low) < 60:
            in_optional = True
            continue
        if any(h in low for h in req_headers) and len(low) < 60:
            in_optional = False
            continue

        inline_optional = in_optional or any(
            marker in low for marker in ("nice to have", "preferred", "bonus", "a plus", "optional")
        )

        first_words = low.split()[:4]
        if any(v in first_words for v in resp_verbs) and len(responsibilities) < 6:
            responsibilities.append(ln[:220])

        for node in COMPETENCY_ONTOLOGY.values():
            matched_concepts = [c for c in node["concepts"] if _concept_in_text(c, low)]
            if matched_concepts:
                cid = node["id"]
                priority = "optional" if inline_optional else "mandatory"
                existing = evidence_by_comp.get(cid)
                conf = round(min(0.98, 0.62 + 0.12 * len(matched_concepts)), 2)
                if existing is None or (existing["priority"] == "optional" and priority == "mandatory"):
                    evidence_by_comp[cid] = {
                        "competency_id": cid,
                        "competency_label": node["label"],
                        "track": node["track"],
                        "role": node["role"],
                        "priority": priority,
                        "matched_terms": matched_concepts[:5],
                        "evidence_quote": ln[:240],
                        "confidence": conf,
                    }

    return {
        "competency_evidence": list(evidence_by_comp.values()),
        "responsibilities": responsibilities,
    }


def semantic_question_match_score(
    question_title: str,
    question_topic: str,
    question_difficulty: str,
    question_description: str,
    question_skills: list[str],
    question_tracks: list[str],
    normalized_competencies: list[dict[str, Any]],
    target_difficulty: str,
) -> tuple[float, list[str]]:
    """
    Computes semantic similarity between a verified question and the extracted competency set,
    returning `(relevance_score, matched_competency_labels)`.
    """
    q_corpus = " ".join([question_title, question_topic, *question_skills, question_description[:600]]).lower()
    q_tokens = Counter(_tokenize(q_corpus))
    q_trigrams = _char_trigrams(" ".join([question_title, question_topic, *question_skills]))

    total_score = 0.0
    covered_labels: list[str] = []

    for comp in normalized_competencies:
        cid = comp["competency_id"]
        node = COMPETENCY_ONTOLOGY.get(cid, COMPETENCY_ONTOLOGY["comp_core_dsa"])
        weight = 1.0 if comp.get("priority", "mandatory") == "mandatory" else 0.45

        comp_corpus = " ".join([node["label"], comp.get("raw_skill", ""), *node["concepts"]])
        tok_sim = _cosine_counter(q_tokens, Counter(_tokenize(comp_corpus)))
        tri_sim = _cosine_counter(q_trigrams, _char_trigrams(node["label"] + " " + " ".join(node["concepts"][:6])))
        concept_hits = sum(1 for c in node["concepts"] if _concept_in_text(c, q_corpus))
        track_match = 1.0 if node["track"] in question_tracks else 0.0

        comp_sim = tok_sim * 38.0 + tri_sim * 18.0 + min(30.0, concept_hits * 10.0) + track_match * 18.0
        if comp_sim >= 18.0:
            covered_labels.append(node["label"])
            total_score += comp_sim * weight

    if question_difficulty == target_difficulty:
        total_score += 12.0
    elif (target_difficulty == "Hard" and question_difficulty == "Medium") or (
        target_difficulty == "Easy" and question_difficulty == "Medium"
    ):
        total_score += 5.0

    return round(total_score, 2), sorted(set(covered_labels))
