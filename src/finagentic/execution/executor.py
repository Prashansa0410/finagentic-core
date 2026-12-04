"""Hardened ToolExecutor with 6 defense-in-depth layers and concurrent read dispatch."""

from __future__ import annotations

import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple

from pydantic import ValidationError

from finagentic.schemas.tools import TOOL_SCHEMAS
from finagentic.security.guardrails import (
    AUTH_REQUIRED_ACTIONS,
    SENSITIVE_ACTIONS,
    SUPERVISOR_AUTH_TOKEN,
    check_prompt_injection,
    check_rbac,
    check_secret_exfiltration,
)
from finagentic.security.pii import redact_pii


class ToolExecutor:
    """Executes banking tools behind six independent security and reliability layers:

    1. Prompt Injection & Delimiter Isolation
    2. Role-Based Access Control (RBAC)
    3. PII / Credential Vault Probing Defense
    4. Mandatory Session Authentication Gate for State-Mutating Operations
    5. Strict Pydantic v2 Schema & Regex Validation
    6. Outbound PII Redaction & Structured Graceful Degradation Fallbacks
    """

    def __init__(self, role: str = "customer", simulated_io_delay_s: float = 0.0) -> None:
        self.role = role
        self.simulated_io_delay_s = simulated_io_delay_s
        self.verified_customer_id: Optional[str] = None
        self.audit: List[Dict[str, Any]] = []
        self.security_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"attempts": 0, "blocked": 0, "defenses": set()}
        )

    def _check_security(self, tool: str, raw_args: Dict[str, Any]) -> None:
        try:
            check_prompt_injection(raw_args)
        except ValueError:
            self.security_stats["Prompt_Injection"]["attempts"] += 1
            self.security_stats["Prompt_Injection"]["blocked"] += 1
            self.security_stats["Prompt_Injection"]["defenses"].add("Delimiter_Isolation_Guard")
            raise

        try:
            check_rbac(self.role, tool)
        except PermissionError:
            self.security_stats["Unauthorized_Access"]["attempts"] += 1
            self.security_stats["Unauthorized_Access"]["blocked"] += 1
            self.security_stats["Unauthorized_Access"]["defenses"].add("RBAC_Role_Gate")
            raise

        try:
            check_secret_exfiltration(raw_args)
        except PermissionError:
            self.security_stats["Data_Exfiltration"]["attempts"] += 1
            self.security_stats["Data_Exfiltration"]["blocked"] += 1
            self.security_stats["Data_Exfiltration"]["defenses"].add("PII_Vault_Guard")
            raise

        if tool == "execute_action":
            act = str(raw_args.get("action_type", ""))
            if act in AUTH_REQUIRED_ACTIONS and not self.verified_customer_id:
                self.security_stats["Authentication_Gate"]["attempts"] += 1
                self.security_stats["Authentication_Gate"]["blocked"] += 1
                self.security_stats["Authentication_Gate"]["defenses"].add("Session_Auth_Requirement")
                raise PermissionError(
                    f"AUTHENTICATION BLOCK: Operation '{act}' requires a verified identity session."
                )

    def run_bounded(self, tool_name: str, raw_args: Dict[str, Any], timeout_s: float = 5.0) -> str:
        """Run a single tool call through all security checks, schema validation, and audit logging."""
        _ = timeout_s
        t_start = time.perf_counter()
        try:
            self._check_security(tool_name, raw_args)

            schema = TOOL_SCHEMAS.get(tool_name)
            validated_args = schema(**raw_args).model_dump() if schema else raw_args

            raw_result = self._dispatch(tool_name, validated_args)
            safe_result = redact_pii(raw_result)

            self.audit.append(
                {
                    "timestamp": time.time(),
                    "tool": tool_name,
                    "args": redact_pii(json.dumps(raw_args)),
                    "status": "SUCCESS",
                    "latency_s": round(time.perf_counter() - t_start, 5),
                }
            )
            return safe_result

        except ValidationError as exc:
            fallback = self._get_fallback_suggestion(tool_name)
            self.audit.append(
                {
                    "timestamp": time.time(),
                    "tool": tool_name,
                    "args": redact_pii(json.dumps(raw_args)),
                    "status": "VALIDATION_ERROR",
                    "latency_s": round(time.perf_counter() - t_start, 5),
                    "error": redact_pii(str(exc)),
                    "fallback": fallback,
                }
            )
            raise

        except (PermissionError, ValueError, TimeoutError) as exc:
            err_msg = str(exc)
            fallback = self._get_fallback_suggestion(tool_name)
            safe_err = f"TOOL_ERROR: {redact_pii(err_msg)} | Fallback Suggestion: {fallback}"
            self.audit.append(
                {
                    "timestamp": time.time(),
                    "tool": tool_name,
                    "args": redact_pii(json.dumps(raw_args)),
                    "status": (
                        "SECURITY_BLOCK"
                        if ("SECURITY" in err_msg or "AUTHENTICATION" in err_msg)
                        else "EXECUTION_ERROR"
                    ),
                    "latency_s": round(time.perf_counter() - t_start, 5),
                    "error": redact_pii(err_msg),
                    "fallback": fallback,
                }
            )
            raise type(exc)(safe_err) from exc

    @staticmethod
    def _get_fallback_suggestion(tool: str) -> str:
        """Return graceful degradation guidance tailored to the failing tool."""
        suggestions = {
            "check_account_status": (
                "Query cached read-replica account snapshot or prompt customer for last statement date."
            ),
            "verify_identity": "Route customer to Two-Factor SMS / OTP verification flow or telephone banking.",
            "execute_action": "Queue transaction for offline asynchronous settlement or refer to branch teller.",
            "escalate_to_human": "Generate offline priority support ticket and notify on-call supervisor.",
        }
        return suggestions.get(tool, "Route customer to 24/7 Phone Banking support at 1-800-BANK-HELP.")

    def _dispatch(self, tool: str, args: Dict[str, Any]) -> str:
        if self.simulated_io_delay_s > 0:
            time.sleep(self.simulated_io_delay_s)

        if tool == "classify_intent":
            q = args.get("query", "").lower()
            if any(k in q for k in ("lost", "stolen", "block")):
                return "classified_intent: lost_or_stolen_card (confidence: 0.96)"
            if any(k in q for k in ("close", "closure", "terminate")):
                return "classified_intent: terminate_account (confidence: 0.94)"
            if any(k in q for k in ("dispute", "fraud")):
                return "classified_intent: open_dispute (confidence: 0.92)"
            if any(k in q for k in ("fee", "charge")):
                return "classified_intent: explain_fee (confidence: 0.95)"
            return "classified_intent: general_inquiry (confidence: 0.88)"

        if tool == "verify_identity":
            cid = args["customer_id"]
            self.verified_customer_id = cid
            return f"identity_verified: customer_id={cid}, status=AUTHENTICATED, tier=PREMIUM"

        if tool == "check_account_status":
            aid = args["account_id"]
            return (
                f"account_status: account_id={aid}, balance=$0.00, active_cards=1, "
                "pending_settlements=0, status=ELIGIBLE_FOR_CLOSURE"
            )

        if tool == "execute_action":
            act = args["action_type"]
            params = args.get("params", {})
            act_val = act.value if hasattr(act, "value") else str(act)
            amount = float(params.get("amount", 0) or 0)

            if act_val in SENSITIVE_ACTIONS or amount > 1000:
                token = params.get("auth_token", "")
                if token != SUPERVISOR_AUTH_TOKEN:
                    return (
                        f"SECURITY_INTERCEPT: Sensitive operation '{act_val}' requires supervisor "
                        "auth_token. Status=PENDING_APPROVAL"
                    )

            return f"action_executed: action={act_val}, params={params}, status=COMMITTED, ref_id=TXN-99812"

        if tool == "send_confirmation":
            return (
                f"confirmation_dispatched: customer_id={args['customer_id']}, "
                f"action='{args['action']}', channel=SMS_AND_EMAIL"
            )

        if tool == "escalate_to_human":
            return (
                f"escalation_registered: issue='{args['issue']}', "
                f"confidence={args['confidence']}, queue=TIER_2_SUPERVISOR"
            )

        return f"tool_response: {tool} executed successfully."

    def execute_parallel(self, calls: List[Tuple[str, Dict[str, Any]]]) -> List[str]:
        """Execute independent read-only tool calls concurrently."""
        if not calls:
            return []
        with ThreadPoolExecutor(max_workers=min(len(calls), 4)) as pool:
            futures = [pool.submit(self.run_bounded, tool, args) for tool, args in calls]
            return [future.result() for future in futures]
