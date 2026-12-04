"""Voyager-style procedural skill extraction, composition, and postcondition-verified execution."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from finagentic.execution.react_agent import ReActAgent


class Skill(BaseModel):
    """Reusable parameterized banking workflow with explicit pre/postconditions."""

    name: str
    params: List[str]
    steps: List[str]
    preconditions: List[str]
    postconditions: List[str]
    description: str


class SkillLibrary:
    """Manages extraction, storage, hierarchical composition, and verified execution of skills."""

    def __init__(self) -> None:
        self.skills: Dict[str, Skill] = {}
        self.reuse_log: List[str] = []

    def register(self, skill: Skill) -> None:
        self.skills[skill.name] = skill

    def extract_from_trace(
        self,
        name: str,
        trace: List[Dict[str, Any]],
        params: List[str],
        preconditions: List[str],
        postconditions: List[str],
        description: str,
    ) -> Skill:
        """Distill a verified execution trace into a reusable Skill definition."""
        steps = [entry["action"] for entry in trace if entry.get("action") not in ("finish", None)]
        skill = Skill(
            name=name,
            params=params,
            steps=steps,
            preconditions=preconditions,
            postconditions=postconditions,
            description=description,
        )
        self.skills[name] = skill
        return skill

    def compose(
        self,
        name: str,
        component_skill_names: List[str],
        params: List[str],
        description: str,
    ) -> Skill:
        """Compose multiple atomic skills while deduplicating redundant identity checks."""
        composed_steps: List[str] = []
        pre: List[str] = []
        post: List[str] = []

        for comp_name in component_skill_names:
            skill = self.skills[comp_name]
            composed_steps.extend(skill.steps)
            pre.extend(skill.preconditions)
            post.extend(skill.postconditions)

        cleaned_steps: List[str] = []
        for step in composed_steps:
            if step == "verify_identity" and "verify_identity" in cleaned_steps:
                continue
            cleaned_steps.append(step)

        composed = Skill(
            name=name,
            params=params,
            steps=cleaned_steps,
            preconditions=sorted(set(pre)),
            postconditions=sorted(set(post)),
            description=description,
        )
        self.skills[name] = composed
        return composed

    def retrieve(self, query: str) -> Optional[Skill]:
        """Match an incoming customer intent to a registered procedural skill."""
        q = query.lower()
        if "dispute" in q and ("refund" in q or "charge" in q):
            skill = self.skills.get("handle_dispute_and_refund")
        elif any(w in q for w in ("block", "freeze", "stolen", "lost")):
            skill = self.skills.get("handle_card_block")
        elif "balance" in q:
            skill = self.skills.get("handle_balance_inquiry")
        elif "dispute" in q:
            skill = self.skills.get("handle_dispute")
        elif "refund" in q:
            skill = self.skills.get("process_refund")
        else:
            skill = None

        if skill is not None:
            self.reuse_log.append(skill.name)
        return skill

    def execute_skill(
        self,
        skill: Skill,
        agent: ReActAgent,
        customer_id: str = "C12345",
        account_id: str = "A987",
    ) -> Dict[str, Any]:
        """Execute a skill directly with step-level error trapping and postcondition verification."""
        if "customer_id" in skill.params and not customer_id:
            return {
                "skill_name": skill.name,
                "steps_executed": 0,
                "completed": False,
                "failure_reason": "Precondition failed: customer_id missing",
                "trace": [],
            }

        trace: List[Dict[str, Any]] = []
        success = True
        failure_reason: Optional[str] = None

        for step in skill.steps:
            args: Dict[str, Any] = {}
            if step == "verify_identity":
                args = {"customer_id": customer_id}
            elif step == "check_account_status":
                args = {"account_id": account_id}
            elif step == "execute_action":
                if "card" in skill.name:
                    action_type = "block_card"
                elif "refund" in skill.name:
                    action_type = "process_refund"
                elif "dispute" in skill.name:
                    action_type = "open_dispute"
                elif "balance" in skill.name:
                    action_type = "get_balance"
                else:
                    action_type = "resolve"
                args = {"action_type": action_type, "params": {}}
            elif step == "send_confirmation":
                args = {"customer_id": customer_id, "action": f"Executed skill: {skill.name}"}

            try:
                obs = agent.tools.run_bounded(step, args)
                if any(
                    kw in obs.lower()
                    for kw in ("tool_error", "error:", "security block", "authentication block")
                ):
                    success = False
                    failure_reason = f"Tool failure at step '{step}': {obs}"
                    trace.append({"action": step, "obs": obs, "status": "FAILED", "args": args})
                    break
                trace.append({"action": step, "obs": obs, "status": "SUCCESS", "args": args})
            except Exception as exc:
                success = False
                failure_reason = f"Execution exception at step '{step}': {exc}"
                trace.append({"action": step, "obs": f"EXCEPTION: {exc}", "status": "EXCEPTION", "args": args})
                break

        if success:
            for post in skill.postconditions:
                if post == "card_frozen" and not any(
                    t.get("args", {}).get("action_type") == "block_card" for t in trace
                ):
                    success = False
                    failure_reason = "Postcondition failed: card was not confirmed frozen in execution trace"
                elif post in ("confirmation_dispatched", "receipt_sent") and not any(
                    t["action"] == "send_confirmation" for t in trace
                ):
                    success = False
                    failure_reason = "Postcondition failed: confirmation receipt was not dispatched"

        return {
            "skill_name": skill.name,
            "steps_executed": len(trace),
            "completed": success,
            "failure_reason": failure_reason,
            "trace": trace,
        }


def build_default_skill_library() -> SkillLibrary:
    """Create a SkillLibrary preloaded with standard atomic and composed retail banking skills."""
    lib = SkillLibrary()
    lib.register(
        Skill(
            name="handle_card_block",
            params=["customer_id"],
            steps=["verify_identity", "check_account_status", "execute_action", "send_confirmation"],
            preconditions=["customer_authenticated", "card_active"],
            postconditions=["card_frozen", "confirmation_dispatched"],
            description="Emergency freeze for lost or stolen debit cards.",
        )
    )
    lib.register(
        Skill(
            name="handle_balance_inquiry",
            params=["customer_id"],
            steps=["verify_identity", "check_account_status", "execute_action", "send_confirmation"],
            preconditions=["customer_authenticated"],
            postconditions=["confirmation_dispatched"],
            description="Verified account balance inquiry and receipt dispatch.",
        )
    )
    lib.register(
        Skill(
            name="handle_dispute",
            params=["customer_id"],
            steps=["verify_identity", "check_account_status", "execute_action"],
            preconditions=["customer_authenticated"],
            postconditions=["dispute_opened"],
            description="Open an unauthorized transaction dispute.",
        )
    )
    lib.register(
        Skill(
            name="process_refund",
            params=["customer_id"],
            steps=["verify_identity", "execute_action", "send_confirmation"],
            preconditions=["customer_authenticated"],
            postconditions=["confirmation_dispatched"],
            description="Issue a verified provisional credit or refund.",
        )
    )
    lib.compose(
        name="handle_dispute_and_refund",
        component_skill_names=["handle_dispute", "process_refund"],
        params=["customer_id"],
        description="Composed end-to-end fraud dispute and provisional refund workflow.",
    )
    return lib
