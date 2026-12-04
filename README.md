# FinAgentic Core

Production-hardened, modular Python engine for **retail banking agentic workflow automation**, refactored from the BITS Pilani AIMLZG521 Agentic Workflow Automation (`FinAgentic`) system with a hardened strict-JSON step parser, multi-layer security defenses, hybrid & vectorless RAG, Voyager-style procedural skills, and PSI drift monitoring.

## Architecture

```text
src/finagentic/
├── config.py                  # Token estimation & workflow USD CostTracker
├── schemas/tools.py           # Strict Pydantic v2 tool schemas & ActionTypeEnum
├── planner/
│   ├── parser.py              # Strict JSON parse_steps() & ALLOWED_TOOLS allowlist
│   └── evaluator.py           # 5-point semantic plan & prerequisite DAG verifier
├── security/
│   ├── pii.py                 # PCI-DSS / GDPR PAN, CVV, and secret redaction
│   ├── guardrails.py          # RBAC matrix, delimiter isolation, auth gate, SafetyState
│   └── red_team.py            # 10-case adversarial red-team test suite
├── execution/
│   ├── executor.py            # 6-layer hardened ToolExecutor + parallel read dispatch
│   └── react_agent.py         # Bounded ReActAgent with strict JSON plan execution & HITL
├── memory/
│   ├── working.py             # Bounded WorkingMemory (N=10) with rolling summarization
│   └── knowledge_base.py      # 21 retail banking policy docs & chunking strategies
├── retrieval/
│   ├── bm25.py                # Pure-Python BM25Okapi sparse retriever + Recall@k / MRR
│   ├── hybrid.py              # Reciprocal Rank Fusion (RRF)
│   └── pageindex.py           # Vectorless hierarchical policy tree retrieval (PageIndex)
├── skills/library.py          # Voyager-style Skill extraction, composition & verification
├── monitoring/
│   ├── drift.py               # PSI statistical drift detection & automated circuit breaker
│   └── alignment.py           # Direct Preference Optimization (DPO) loss verification
└── cli.py                     # End-to-end showcase CLI
```

## Key Security Upgrade: Strict JSON `parse_steps`

Rather than accepting fragile regex or free-text fallbacks from LLM planners, [`parse_steps`](src/finagentic/planner/parser.py) enforces:
1. Strict `json.loads` parsing (malformed JSON immediately raises `ValueError`).
2. Top-level object validation requiring a non-empty `"steps"` list.
3. Per-step JSON object validation and strict allowlist enforcement against `ALLOWED_TOOLS = {"verify_identity", "check_account_status", "block_card"}`.
4. Compliance ordering verification via `validate_step_ordering()` ensuring `verify_identity` always precedes state-mutating operations.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run the full unit & red-team test suite
pytest -v

# Run the end-to-end banking workflow CLI demo
finagentic
```

## License

MIT — see [LICENSE](LICENSE).
