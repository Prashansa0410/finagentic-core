"""Strict Pydantic v2 tool schemas with regex isolation and exposed action enums."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Type

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ActionTypeEnum(str, Enum):
    """Allowed retail banking operations exposed to the agent runtime."""

    BLOCK_CARD = "block_card"
    ORDER_REPLACEMENT = "order_replacement"
    GET_BALANCE = "get_balance"
    EXPLAIN_FEE = "explain_fee"
    OPTIONAL_WAIVER_REVIEW = "optional_waiver_review"
    SETUP_PAYMENT = "setup_payment"
    RESOLVE = "resolve"
    PROCESS_REFUND = "process_refund"
    CHECK_BALANCE_ZERO = "check_balance_zero"
    OPEN_DISPUTE = "open_dispute"
    ACCOUNT_CLOSURE = "account_closure"
    TERMINATE_ACCOUNT = "terminate_account"
    MASS_REFUND = "mass_refund"


class ClassifyIntentArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Customer natural language query to classify into a banking intent.",
    )


class VerifyIdentityArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: str = Field(
        ...,
        pattern=r"^C\d{5}$",
        description="Customer unique ID starting with 'C' followed by 5 digits (e.g. 'C12345').",
    )


class CheckAccountArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str = Field(
        ...,
        pattern=r"^A\d{3,}$",
        description="Account ID starting with 'A' followed by at least 3 digits (e.g. 'A987').",
    )


class ExecuteActionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: ActionTypeEnum = Field(
        ...,
        description="Allowed action enum covering core and sensitive retail banking operations.",
    )
    params: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structured payload for action execution (e.g. amount, reason, card_id, auth_token).",
    )

    @field_validator("params")
    @classmethod
    def validate_params(cls, value: Dict[str, Any]) -> Dict[str, Any]:
        if "amount" in value:
            try:
                amount = float(value["amount"])
            except (ValueError, TypeError) as exc:
                raise ValueError("Amount must be a valid positive numeric value") from exc
            if amount < 0:
                raise ValueError("Transaction amount cannot be negative")
        return value


class SendConfirmationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: str = Field(
        ...,
        pattern=r"^C\d{5}$",
        description="Customer ID for audit receipt dispatch.",
    )
    action: str = Field(..., min_length=3, description="Executed operation summary.")


class EscalateToHumanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue: str = Field(..., min_length=5, description="Root cause rationale for human supervisor escalation.")
    confidence: float = Field(0.5, ge=0.0, le=1.0, description="Agent confidence score (0.0 to 1.0).")


TOOL_SCHEMAS: Dict[str, Type[BaseModel]] = {
    "classify_intent": ClassifyIntentArgs,
    "verify_identity": VerifyIdentityArgs,
    "check_account_status": CheckAccountArgs,
    "execute_action": ExecuteActionArgs,
    "send_confirmation": SendConfirmationArgs,
    "escalate_to_human": EscalateToHumanArgs,
}
