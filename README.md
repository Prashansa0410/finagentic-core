# FinAgentic Core

Modular Python runtime for retail banking agent workflows. Includes strict JSON plan parsing, Pydantic tool validation, RBAC and PII guardrails, BM25/PageIndex retrieval, reusable workflow skills, and PSI drift monitoring.

## Structure

```text
src/finagentic/
├── config.py                  # Token counting and workflow CostTracker
├── schemas/tools.py           # Pydantic v2 tool schemas and ActionTypeEnum
├── planner/
│   ├── parser.py              # Strict JSON parse_steps() and ALLOWED_TOOLS check
│   └── evaluator.py           # Plan coverage and ordering checks
├── security/
│   ├── pii.py                 # Card PAN, CVV, and secret redaction
│   ├── guardrails.py          # RBAC, prompt injection checks, auth gate, SafetyState
│   └── red_team.py            # Adversarial red-team test cases
├── execution/
│   ├── executor.py            # ToolExecutor with security checks and parallel reads
│   └── react_agent.py         # Bounded ReActAgent with HITL escalation
├── memory/
│   ├── working.py             # Bounded working memory with rolling summary
│   └── knowledge_base.py      # Retail banking policy corpus and chunkers
├── retrieval/
│   ├── bm25.py                # BM25 sparse retriever + Recall@k / MRR
│   ├── hybrid.py              # Reciprocal Rank Fusion (RRF)
│   └── pageindex.py           # Hierarchical policy tree retrieval
├── skills/library.py          # Skill extraction, composition, and execution
├── monitoring/
│   ├── drift.py               # PSI drift monitor and circuit breaker
│   └── alignment.py           # DPO loss calculation
└── cli.py                     # Sample workflow runner
```

## Strict JSON `parse_steps`

Instead of regex or text fallbacks on planner output, [`parse_steps`](src/finagentic/planner/parser.py) enforces:
- Strict `json.loads` parsing (malformed JSON raises `ValueError`).
- A top-level object containing a non-empty `"steps"` list.
- Each step must be a JSON object whose `"tool"` is in `ALLOWED_TOOLS = {"verify_identity", "check_account_status", "block_card"}` and whose `"args"` (if present) is an object.
- Ordering checks via `validate_step_ordering()` so `verify_identity` always runs before state-mutating calls.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

pytest -v
finagentic
```

## License

MIT. See [LICENSE](LICENSE).
