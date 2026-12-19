# Reproducible Live Local Qwen (`qwen2.5-coder:3b`) End-to-End Verification

Because GitHub Actions hosted runners do not run a persistent GPU/CPU Ollama daemon by default, `test_p02_live_neural_qwen_llm_full_e2e_interview_journey` skips cleanly in hosted CI when `http://localhost:11434` is unreachable. This document preserves the exact local reproduction command and verified execution evidence.

## 1. Local Reproduction Commands

```powershell
# 1. Pull Qwen 2.5 Coder into local Ollama
ollama pull qwen2.5-coder:3b

# 2. Execute the full live neural LLM end-to-end interview verification test
.\apps\api\.venv\Scripts\pytest.exe apps/api/tests/test_founder_showcase_phases_a_to_g.py -k test_p02_live_neural_qwen_llm_full_e2e_interview_journey -v
```

## 2. What the Live Neural Test Verifies End-to-End

1. Resolves `LLM_PROVIDER=local_llm` $\rightarrow$ `provider="ollama_local"`, `active_model="qwen2.5-coder:3b"`, `is_live_neural_llm=True`, `is_fallback=False`.
2. Registers a fresh candidate (`live.qwen.e2e@maitreyi.ai`) and initializes an `AI/ML` interview on **`AIML-003: LoRA Low-Rank Adapter Forward Pass`**.
3. Introduces the problem, executes the candidate's rank-$r$ `A @ x` bottleneck Python submission against public + hidden test suites (`verdict == "ACCEPTED"`).
4. Invokes live `qwen2.5-coder:3b` via Ollama `/api/chat` (`format: "json"`) for post-submission technical probing (`followup_generation`), candidate response analysis (`response_analysis`), and identity-blind rubric evaluation (`qualitative_evaluation`) with strict Pydantic output validation.
5. Generates the SHA-256 signed report (`GET /api/v1/reports/{id}`), verifies cryptographic hash-chain replay (`replay_verified == True`), and asserts `LLMCallLog` persisted `provider="ollama_local"`, `status="success"` records in the database.
