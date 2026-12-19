"""Multi-file repository engineering templates for Phase C Agentic Development Interviews."""

from typing import Any

REPO_TASK_TEMPLATES: dict[str, dict[str, Any]] = {
    "repo-aiml-rag-service": {
        "slug": "repo-aiml-rag-service",
        "title": "Production Hybrid RAG & Prefix-Cache Inference Service",
        "track": "AI/ML",
        "difficulty": "Hard",
        "summary": (
            "Diagnose and fix three production regressions across a multi-file Python RAG microservice: "
            "(1) Reciprocal Rank Fusion 1-based indexing & deterministic tie-breaking in `rag_service/retriever.py`, "
            "(2) strict token-budget packing in `rag_service/context_packer.py`, and "
            "(3) LRU recency refresh on cache hits in `rag_service/cache.py`."
        ),
        "files": {
            "README.md": (
                "# Hybrid RAG & Prefix-Cache Inference Service\n\n"
                "Run `pytest` via the workspace Test Runner to inspect failing unit tests across:\n"
                "- `rag_service/retriever.py`\n"
                "- `rag_service/context_packer.py`\n"
                "- `rag_service/cache.py`\n"
            ),
            "rag_service/__init__.py": '"""Hybrid RAG package."""\n',
            "rag_service/retriever.py": (
                "from fractions import Fraction\n\n\n"
                "def fuse_rankings(ranked_lists: list[list[int]], k_const: int = 60, top_n: int = 5) -> list[int]:\n"
                '    """Merge dense + lexical rankings using 1-based RRF: sum 1 / (k_const + rank_1_based),\n'
                '    breaking ties by smaller doc_id.\n'
                '    """\n'
                "    # BUG 1: Uses 0-based enumerate index instead of 1-based rank, and wrong tie-break direction!\n"
                "    scores: dict[int, Fraction] = {}\n"
                "    for rlist in ranked_lists:\n"
                "        for idx, doc_id in enumerate(rlist):\n"
                "            scores[doc_id] = scores.get(doc_id, Fraction(0, 1)) + Fraction(1, k_const + idx)\n"
                "    ordered = sorted(scores.keys(), key=lambda d: (-scores[d], -d))\n"
                "    return ordered[:top_n]\n"
            ),
            "rag_service/context_packer.py": (
                "def pack_chunks_within_budget(chunks: list[str], max_words: int) -> list[str]:\n"
                '    """Pack ordered text chunks while keeping cumulative word count <= max_words.\n'
                '    Skip any individual chunk that would exceed the remaining word budget, continuing to check smaller later chunks.\n'
                '    """\n'
                "    # BUG 2: Off-by-one allows exceeding max_words, and breaks early instead of checking smaller chunks!\n"
                "    packed: list[str] = []\n"
                "    used = 0\n"
                "    for ch in chunks:\n"
                "        w = len(ch.split())\n"
                "        if used + w <= max_words + 1:\n"
                "            packed.append(ch)\n"
                "            used += w\n"
                "        else:\n"
                "            break\n"
                "    return packed\n"
            ),
            "rag_service/cache.py": (
                "from collections import OrderedDict\n\n\n"
                "class PrefixBlockCache:\n"
                "    def __init__(self, capacity: int) -> None:\n"
                "        self.capacity = capacity\n"
                "        self._store: OrderedDict[str, list[float]] = OrderedDict()\n\n"
                "    def get(self, prefix_hash: str) -> list[float] | None:\n"
                "        # BUG 3: Does not refresh LRU position on cache hit!\n"
                "        return self._store.get(prefix_hash)\n\n"
                "    def put(self, prefix_hash: str, kv_tensor: list[float]) -> None:\n"
                "        if prefix_hash in self._store:\n"
                "            self._store.move_to_end(prefix_hash)\n"
                "            self._store[prefix_hash] = kv_tensor\n"
                "            return\n"
                "        if len(self._store) >= self.capacity:\n"
                "            self._store.popitem(last=False)\n"
                "        self._store[prefix_hash] = kv_tensor\n"
            ),
            "tests/test_rag_service.py": (
                "from rag_service.cache import PrefixBlockCache\n"
                "from rag_service.context_packer import pack_chunks_within_budget\n"
                "from rag_service.retriever import fuse_rankings\n\n\n"
                "def test_rrf_one_based_and_tie_break():\n"
                "    res = fuse_rankings([[10, 20], [20, 10]], k_const=60, top_n=2)\n"
                "    assert res == [10, 20]\n"
                "    res_k1 = fuse_rankings([[9, 8], [7, 6]], k_const=1, top_n=2)\n"
                "    assert res_k1 == [7, 9]\n\n\n"
                "def test_context_packer_strict_budget_and_skip_oversized():\n"
                "    chunks = ['alpha beta', 'too many words in chunk', 'gamma']\n"
                "    assert pack_chunks_within_budget(chunks, max_words=3) == ['alpha beta', 'gamma']\n"
                "    assert pack_chunks_within_budget(['a b c'], max_words=2) == []\n\n\n"
                "def test_prefix_cache_lru_refresh_on_hit():\n"
                "    cache = PrefixBlockCache(capacity=2)\n"
                "    cache.put('p1', [1.0])\n"
                "    cache.put('p2', [2.0])\n"
                "    assert cache.get('p1') == [1.0]  # refreshes p1 so p2 becomes LRU\n"
                "    cache.put('p3', [3.0])\n"
                "    assert cache.get('p1') == [1.0]\n"
                "    assert cache.get('p2') is None\n"
            ),
        },
        "agent_reference_fixes": {
            "rag_service/retriever.py": (
                "from fractions import Fraction\n\n\n"
                "def fuse_rankings(ranked_lists: list[list[int]], k_const: int = 60, top_n: int = 5) -> list[int]:\n"
                '    """Merge dense + lexical rankings using 1-based RRF: sum 1 / (k_const + rank_1_based),\n'
                '    breaking ties by smaller doc_id.\n'
                '    """\n'
                "    scores: dict[int, Fraction] = {}\n"
                "    for rlist in ranked_lists:\n"
                "        for rank_1, doc_id in enumerate(rlist, start=1):\n"
                "            scores[doc_id] = scores.get(doc_id, Fraction(0, 1)) + Fraction(1, k_const + rank_1)\n"
                "    ordered = sorted(scores.keys(), key=lambda d: (-scores[d], d))\n"
                "    return ordered[:top_n]\n"
            ),
            "rag_service/context_packer.py": (
                "def pack_chunks_within_budget(chunks: list[str], max_words: int) -> list[str]:\n"
                '    """Pack ordered text chunks while keeping cumulative word count <= max_words.\n'
                '    Skip any individual chunk that would exceed the remaining word budget, continuing to check smaller later chunks.\n'
                '    """\n'
                "    packed: list[str] = []\n"
                "    used = 0\n"
                "    for ch in chunks:\n"
                "        w = len(ch.split())\n"
                "        if used + w <= max_words:\n"
                "            packed.append(ch)\n"
                "            used += w\n"
                "    return packed\n"
            ),
            "rag_service/cache.py": (
                "from collections import OrderedDict\n\n\n"
                "class PrefixBlockCache:\n"
                "    def __init__(self, capacity: int) -> None:\n"
                "        self.capacity = capacity\n"
                "        self._store: OrderedDict[str, list[float]] = OrderedDict()\n\n"
                "    def get(self, prefix_hash: str) -> list[float] | None:\n"
                "        if prefix_hash not in self._store:\n"
                "            return None\n"
                "        self._store.move_to_end(prefix_hash)\n"
                "        return self._store[prefix_hash]\n\n"
                "    def put(self, prefix_hash: str, kv_tensor: list[float]) -> None:\n"
                "        if prefix_hash in self._store:\n"
                "            self._store.move_to_end(prefix_hash)\n"
                "            self._store[prefix_hash] = kv_tensor\n"
                "            return\n"
                "        if len(self._store) >= self.capacity:\n"
                "            self._store.popitem(last=False)\n"
                "        self._store[prefix_hash] = kv_tensor\n"
            ),
        },
    },
    "repo-distributed-rate-gateway": {
        "slug": "repo-distributed-rate-gateway",
        "title": "Multi-Tenant Token-Bucket & Idempotency API Gateway",
        "track": "System Design",
        "difficulty": "Medium",
        "summary": (
            "Fix two gateway reliability bugs across `gateway/limiter.py` (refill uncapped above bucket capacity) "
            "and `gateway/idempotency.py` (expired TTL keys failing to allow fresh retries)."
        ),
        "files": {
            "README.md": "# Multi-Tenant Rate & Idempotency Gateway\n\nRun `pytest` to inspect failing tests.\n",
            "gateway/__init__.py": '"""Gateway package."""\n',
            "gateway/limiter.py": (
                "class TokenBucketLimiter:\n"
                "    def __init__(self, capacity: float, refill_per_sec: float) -> None:\n"
                "        self.capacity = capacity\n"
                "        self.refill_per_sec = refill_per_sec\n"
                "        self._state: dict[str, tuple[float, float]] = {}\n\n"
                "    def allow(self, tenant_id: str, now_sec: float, cost: float = 1.0) -> bool:\n"
                "        tokens, last_ts = self._state.get(tenant_id, (self.capacity, now_sec))\n"
                "        elapsed = max(0.0, now_sec - last_ts)\n"
                "        # BUG: Uncapped refill lets idle tenants accumulate unbounded burst > capacity!\n"
                "        tokens = tokens + elapsed * self.refill_per_sec\n"
                "        if tokens >= cost:\n"
                "            self._state[tenant_id] = (tokens - cost, now_sec)\n"
                "            return True\n"
                "        self._state[tenant_id] = (tokens, now_sec)\n"
                "        return False\n"
            ),
            "gateway/idempotency.py": (
                "class IdempotencyStore:\n"
                "    def __init__(self, ttl_seconds: float) -> None:\n"
                "        self.ttl_seconds = ttl_seconds\n"
                "        self._records: dict[str, tuple[float, dict]] = {}\n\n"
                "    def get_or_record(self, key: str, now_sec: float, response: dict) -> tuple[bool, dict]:\n"
                "        # BUG: Ignores ttl_seconds expiration when key already exists!\n"
                "        if key in self._records:\n"
                "            _, saved = self._records[key]\n"
                "            return True, saved\n"
                "        self._records[key] = (now_sec, response)\n"
                "        return False, response\n"
            ),
            "tests/test_gateway.py": (
                "from gateway.idempotency import IdempotencyStore\n"
                "from gateway.limiter import TokenBucketLimiter\n\n\n"
                "def test_bucket_never_exceeds_capacity_after_idle_period():\n"
                "    lim = TokenBucketLimiter(capacity=2.0, refill_per_sec=1.0)\n"
                "    assert lim.allow('t1', 0.0) is True\n"
                "    assert lim.allow('t1', 100.0, cost=2.0) is True\n"
                "    assert lim.allow('t1', 100.0, cost=1.0) is False\n\n\n"
                "def test_idempotency_ttl_expiry():\n"
                "    store = IdempotencyStore(ttl_seconds=10.0)\n"
                "    replayed1, r1 = store.get_or_record('k1', 0.0, {'v': 1})\n"
                "    assert replayed1 is False and r1 == {'v': 1}\n"
                "    replayed2, r2 = store.get_or_record('k1', 5.0, {'v': 2})\n"
                "    assert replayed2 is True and r2 == {'v': 1}\n"
                "    replayed3, r3 = store.get_or_record('k1', 15.0, {'v': 3})\n"
                "    assert replayed3 is False and r3 == {'v': 3}\n"
            ),
        },
        "agent_reference_fixes": {
            "gateway/limiter.py": (
                "class TokenBucketLimiter:\n"
                "    def __init__(self, capacity: float, refill_per_sec: float) -> None:\n"
                "        self.capacity = capacity\n"
                "        self.refill_per_sec = refill_per_sec\n"
                "        self._state: dict[str, tuple[float, float]] = {}\n\n"
                "    def allow(self, tenant_id: str, now_sec: float, cost: float = 1.0) -> bool:\n"
                "        tokens, last_ts = self._state.get(tenant_id, (self.capacity, now_sec))\n"
                "        elapsed = max(0.0, now_sec - last_ts)\n"
                "        tokens = min(self.capacity, tokens + elapsed * self.refill_per_sec)\n"
                "        if tokens >= cost:\n"
                "            self._state[tenant_id] = (tokens - cost, now_sec)\n"
                "            return True\n"
                "        self._state[tenant_id] = (tokens, now_sec)\n"
                "        return False\n"
            ),
            "gateway/idempotency.py": (
                "class IdempotencyStore:\n"
                "    def __init__(self, ttl_seconds: float) -> None:\n"
                "        self.ttl_seconds = ttl_seconds\n"
                "        self._records: dict[str, tuple[float, dict]] = {}\n\n"
                "    def get_or_record(self, key: str, now_sec: float, response: dict) -> tuple[bool, dict]:\n"
                "        if key in self._records:\n"
                "            created_ts, saved = self._records[key]\n"
                "            if (now_sec - created_ts) < self.ttl_seconds:\n"
                "                return True, saved\n"
                "        self._records[key] = (now_sec, response)\n"
                "        return False, response\n"
            ),
        },
    },
}
