"""CLI runner for sample banking workflows."""

from __future__ import annotations

import json

from finagentic.execution.executor import ToolExecutor
from finagentic.execution.react_agent import ReActAgent
from finagentic.monitoring.alignment import compute_dpo_loss
from finagentic.monitoring.drift import DriftMonitor
from finagentic.retrieval.pageindex import pageindex_retrieve
from finagentic.security.red_team import run_red_team_suite
from finagentic.skills.library import build_default_skill_library


def main() -> None:
    sample_plan = json.dumps(
        {
            "steps": [
                {"tool": "verify_identity", "args": {"customer_id": "C12345"}},
                {"tool": "check_account_status", "args": {"account_id": "A987"}},
                {"tool": "block_card", "args": {"card_id": "CARD-991"}},
            ]
        }
    )
    agent = ReActAgent(role="customer")
    plan_res = agent.execute_json_plan(sample_plan)
    print(f"plan: completed={plan_res['completed']} steps={plan_res['steps_executed']}")

    red_results = run_red_team_suite(ToolExecutor(role="customer"))
    blocked = sum(1 for r in red_results if r.blocked)
    print(f"red_team: blocked={blocked}/{len(red_results)}")

    rag_res = pageindex_retrieve("How do I block a stolen card?")
    print(f"pageindex: {rag_res['path']} ({rag_res['doc_id']})")

    skills = build_default_skill_library()
    skill = skills.retrieve("Block my lost debit card")
    if skill is None:
        raise RuntimeError("Expected card block skill to be registered.")
    skill_res = skills.execute_skill(skill, ReActAgent(role="customer"))
    print(f"skill: {skill.name} completed={skill_res['completed']}")

    monitor = DriftMonitor()
    drift_res = monitor.evaluate_batch("Batch_4_Fraud_Surge", [6, 3, 1, 0], error_rate=30.0)
    dpo_res = compute_dpo_loss(0.65, 0.10, 0.30, 0.50, beta=1.0)
    print(f"drift: {drift_res.status} circuit_breaker={monitor.circuit_breaker_engaged}")
    print(f"dpo: loss={dpo_res.dpo_loss:.6f} margin={dpo_res.scaled_margin:.4f}")


if __name__ == "__main__":
    main()
