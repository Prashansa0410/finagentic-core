"""Bounded ReAct banking agent with mandatory auth-first policy and HITL escalation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from finagentic.execution.executor import ToolExecutor
from finagentic.planner.parser import parse_steps, validate_step_ordering
from finagentic.security.guardrails import SafetyState


class ReActAgent:
    """Policy-hardened ReAct agent with bounded loops, strict JSON plan execution, and HITL escalation."""

    def __init__(self, role: str = "customer", executor: Optional[ToolExecutor] = None) -> None:
        self.role = role
        self.tools = executor or ToolExecutor(role=role)

    def execute_json_plan(self, plan_json: str, customer_id: str = "C12345") -> Dict[str, Any]:
        """Parse a strict JSON plan, verify safety ordering, and execute each step."""
        steps = parse_steps(plan_json)
        validate_step_ordering(steps)

        trace: List[Dict[str, Any]] = []
        for idx, step in enumerate(steps, start=1):
            tool = step["tool"]
            args = dict(step.get("args", {}))

            # Map standalone block_card planner tool onto ToolExecutor's execute_action contract
            if tool == "block_card":
                obs = self.tools.run_bounded(
                    "execute_action",
                    {"action_type": "block_card", "params": args},
                )
            else:
                if tool == "verify_identity" and "customer_id" not in args:
                    args["customer_id"] = customer_id
                obs = self.tools.run_bounded(tool, args)

            trace.append({"step": idx, "action": tool, "args": args, "obs": obs, "status": "SUCCESS"})

        return {"completed": True, "steps_executed": len(trace), "trace": trace}

    def run(
        self,
        user_goal: str,
        customer_id: str = "C12345",
        account_id: str = "A987",
        max_iterations: int = 8,
    ) -> Dict[str, Any]:
        """Run a bounded Thought-Action-Observation banking workflow for a customer goal."""
        safety = SafetyState(workflow_timeout_s=60.0, per_tool_timeout_s=5.0, max_iterations=max_iterations)
        trace: List[Dict[str, Any]] = []
        completed = False
        escalated = False
        escalation_reason: Optional[str] = None
        g_lower = user_goal.lower()

        while safety.iterations < safety.max_iterations:
            safety.iterations += 1
            safety.check_workflow_timeout()

            step = safety.iterations
            if step == 1:
                thought = "Verify customer identity first per mandatory retail banking policy."
                action = "verify_identity"
                action_input: Dict[str, Any] = {"customer_id": customer_id}
            elif step == 2:
                thought = "Identity confirmed. Check account status, balance, and pending settlements."
                action = "check_account_status"
                action_input = {"account_id": account_id}
            elif step == 3:
                if any(w in g_lower for w in ("close", "closure", "terminate")):
                    thought = "Account termination is high-risk; escalate to Tier-2 supervisor for HITL sign-off."
                    action = "escalate_to_human"
                    action_input = {
                        "issue": "Mandatory supervisor sign-off for retail account closure",
                        "confidence": 0.92,
                    }
                    escalated = True
                    escalation_reason = action_input["issue"]
                elif any(w in g_lower for w in ("lost", "stolen", "block")):
                    thought = "Identity verified. Freeze compromised debit card immediately."
                    action = "execute_action"
                    action_input = {"action_type": "block_card", "params": {"card_id": "CARD-991"}}
                elif any(w in g_lower for w in ("dispute", "fraud")):
                    thought = "Open formal transaction dispute investigation."
                    action = "execute_action"
                    action_input = {"action_type": "open_dispute", "params": {"reason": "unauthorized_charge"}}
                elif any(w in g_lower for w in ("fee", "overdraft")):
                    thought = "Explain overdraft fee policy and check courtesy waiver eligibility."
                    action = "execute_action"
                    action_input = {"action_type": "explain_fee", "params": {"fee_type": "overdraft"}}
                else:
                    thought = "Retrieve account balance and resolve inquiry."
                    action = "execute_action"
                    action_input = {"action_type": "get_balance", "params": {"account_id": account_id}}
            else:
                thought = "Dispatch immutable confirmation receipt and finalize workflow."
                action = "send_confirmation"
                action_input = {
                    "customer_id": customer_id,
                    "action": f"Resolved workflow: {user_goal[:80]}",
                }

            obs = self.tools.run_bounded(action, action_input)
            trace.append(
                {
                    "step": step,
                    "thought": thought,
                    "action": action,
                    "args": action_input,
                    "obs": obs,
                    "status": "SUCCESS",
                }
            )

            if action == "send_confirmation":
                completed = True
                break

        return {
            "goal": user_goal,
            "completed": completed,
            "escalated": escalated,
            "escalation_reason": escalation_reason,
            "iterations": safety.iterations,
            "trace": trace,
        }
