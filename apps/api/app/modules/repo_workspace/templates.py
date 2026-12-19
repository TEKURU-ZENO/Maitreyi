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
    "repo-frontend-vdom-reconciler": {
        "slug": "repo-frontend-vdom-reconciler",
        "title": "Keyed Virtual-DOM Reconciler & State Update Batcher",
        "track": "Frontend",
        "difficulty": "Medium",
        "summary": (
            "Repair two UI runtime regressions across `vdom_runtime/reconciler.py` (duplicate/removed key patch calculation) "
            "and `vdom_runtime/batcher.py` (FIFO state reducer ordering during batched flushes)."
        ),
        "files": {
            "README.md": "# Keyed Virtual-DOM Runtime\n\nRun `pytest` to inspect failing tests across `vdom_runtime/`.\n",
            "vdom_runtime/__init__.py": '"""Virtual DOM runtime package."""\n',
            "vdom_runtime/reconciler.py": (
                "def compute_keyed_patch(old_keys: list[str], new_keys: list[str]) -> dict[str, list[str]]:\n"
                '    """Returnmounted additions and unmounted removals preserving new_keys / old_keys relative order."""\n'
                "    # BUG: Returns sorted sets instead of preserving order and misses removed keys!\n"
                "    added = sorted(set(new_keys) - set(old_keys))\n"
                "    return {'mount': added, 'unmount': []}\n"
            ),
            "vdom_runtime/batcher.py": (
                "def flush_state_queue(initial: int, deltas: list[int]) -> int:\n"
                '    """Apply queued state deltas in FIFO order, clamping state >= 0 after each step."""\n'
                "    # BUG: Sums all deltas before clamping instead of clamping per queued transition!\n"
                "    return max(0, initial + sum(deltas))\n"
            ),
            "tests/test_vdom_runtime.py": (
                "from vdom_runtime.batcher import flush_state_queue\n"
                "from vdom_runtime.reconciler import compute_keyed_patch\n\n\n"
                "def test_keyed_mount_and_unmount_order():\n"
                "    patch = compute_keyed_patch(['b', 'a', 'c'], ['d', 'a', 'e'])\n"
                "    assert patch == {'mount': ['d', 'e'], 'unmount': ['b', 'c']}\n\n\n"
                "def test_stepwise_fifo_clamped_flush():\n"
                "    assert flush_state_queue(2, [-5, 4]) == 4\n"
            ),
        },
        "agent_reference_fixes": {
            "vdom_runtime/reconciler.py": (
                "def compute_keyed_patch(old_keys: list[str], new_keys: list[str]) -> dict[str, list[str]]:\n"
                '    """Return mounted additions and unmounted removals preserving new_keys / old_keys relative order."""\n'
                "    old_set = set(old_keys)\n"
                "    new_set = set(new_keys)\n"
                "    added = [k for k in new_keys if k not in old_set]\n"
                "    removed = [k for k in old_keys if k not in new_set]\n"
                "    return {'mount': added, 'unmount': removed}\n"
            ),
            "vdom_runtime/batcher.py": (
                "def flush_state_queue(initial: int, deltas: list[int]) -> int:\n"
                '    """Apply queued state deltas in FIFO order, clamping state >= 0 after each step."""\n'
                "    cur = max(0, initial)\n"
                "    for d in deltas:\n"
                "        cur = max(0, cur + d)\n"
                "    return cur\n"
            ),
        },
    },
    "repo-systems-wal-consistent-ring": {
        "slug": "repo-systems-wal-consistent-ring",
        "title": "Consistent-Hash Storage Ring & Checksummed WAL Replay",
        "track": "Systems",
        "difficulty": "Hard",
        "summary": (
            "Fix wrap-around clockwise ring routing in `storage_engine/ring.py` and corrupted tail-frame truncation "
            "during crash recovery in `storage_engine/wal.py`."
        ),
        "files": {
            "README.md": "# Storage Ring & Crash-Safe WAL\n\nRun `pytest` to inspect failing systems tests.\n",
            "storage_engine/__init__.py": '"""Storage engine package."""\n',
            "storage_engine/ring.py": (
                "from bisect import bisect_left\n\n\n"
                "def route_token(sorted_ring: list[tuple[int, str]], key_token: int) -> str:\n"
                "    # BUG: Fails with IndexError when key_token > max ring token instead of wrapping to 0!\n"
                "    pos = bisect_left(sorted_ring, (key_token, ''))\n"
                "    return sorted_ring[pos][1]\n"
            ),
            "storage_engine/wal.py": (
                "def replay_valid_wal_frames(frames: list[tuple[str, str, int]]) -> dict[str, str]:\n"
                '    """Replay (key, val, expected_len) frames; stop immediately at the first torn/corrupt tail frame."""\n'
                "    # BUG: Continues replaying frames after a torn frame instead of halting recovery at corruption point!\n"
                "    state: dict[str, str] = {}\n"
                "    for k, v, exp_len in frames:\n"
                "        if len(v) == exp_len:\n"
                "            state[k] = v\n"
                "    return state\n"
            ),
            "tests/test_storage_engine.py": (
                "from storage_engine.ring import route_token\n"
                "from storage_engine.wal import replay_valid_wal_frames\n\n\n"
                "def test_ring_wrap_around():\n"
                "    ring = [(10, 'n1'), (50, 'n2')]\n"
                "    assert route_token(ring, 75) == 'n1'\n"
                "    assert route_token(ring, 10) == 'n1'\n\n\n"
                "def test_wal_halts_at_first_torn_frame():\n"
                "    frames = [('a', 'ok', 2), ('b', 'torn', 9), ('c', 'after', 5)]\n"
                "    assert replay_valid_wal_frames(frames) == {'a': 'ok'}\n"
            ),
        },
        "agent_reference_fixes": {
            "storage_engine/ring.py": (
                "from bisect import bisect_left\n\n\n"
                "def route_token(sorted_ring: list[tuple[int, str]], key_token: int) -> str:\n"
                "    tokens = [t for t, _ in sorted_ring]\n"
                "    pos = bisect_left(tokens, key_token)\n"
                "    if pos >= len(sorted_ring):\n"
                "        pos = 0\n"
                "    return sorted_ring[pos][1]\n"
            ),
            "storage_engine/wal.py": (
                "def replay_valid_wal_frames(frames: list[tuple[str, str, int]]) -> dict[str, str]:\n"
                '    """Replay (key, val, expected_len) frames; stop immediately at the first torn/corrupt tail frame."""\n'
                "    state: dict[str, str] = {}\n"
                "    for k, v, exp_len in frames:\n"
                "        if len(v) != exp_len:\n"
                "            break\n"
                "        state[k] = v\n"
                "    return state\n"
            ),
        },
    },
}
