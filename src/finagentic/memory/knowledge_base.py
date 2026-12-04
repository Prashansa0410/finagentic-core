"""Domain-specific retail banking policy corpus and chunking strategies."""

from __future__ import annotations

import re
from typing import Dict, List

BANKING_POLICY_DOCS: List[Dict[str, str]] = [
    {
        "id": "DOC01",
        "title": "Debit Card Blocking & Emergency Freezing",
        "text": (
            "Cardholders reporting lost, stolen, or compromised cards must be authenticated via "
            "multi-factor credentials. The agent initiates an immediate temporary freeze on all "
            "payment rails. A replacement card is reissued with zero liability for unauthorized "
            "transactions reported within 48 hours."
        ),
    },
    {
        "id": "DOC02",
        "title": "General Authentication Policy",
        "text": (
            "Customer service workflows require verification of Customer ID (C-prefix) and OTP "
            "confirmation before any state-mutating operation. Read-only inquiries require "
            "single-tier authentication."
        ),
    },
    {
        "id": "DOC03",
        "title": "Account Termination & Closure Invariants",
        "text": (
            "Account closure is a permanent, high-risk operation. Preconditions mandate: "
            "1) Active account balance must be exactly $0.00, 2) No pending ACH or wire transfers, "
            "3) Explicit supervisor human-in-the-loop sign-off before releasing final closing statements."
        ),
    },
    {
        "id": "DOC04",
        "title": "Overdraft Fee Waiver Guidelines",
        "text": (
            "Retail checking accounts incur a $35 overdraft fee per occurrence. Customers maintaining "
            "good standing for 12 months qualify for an automated courtesy waiver of up to two fees "
            "per calendar year upon verification."
        ),
    },
    {
        "id": "DOC05",
        "title": "Transaction Dispute & Chargeback Protocols",
        "text": (
            "Unrecognized transactions exceeding $50 must be flagged for fraud investigation within "
            "60 days of statement issuance. The disputed merchant amount is provisionally credited "
            "pending merchant arbitration."
        ),
    },
    {
        "id": "DOC06",
        "title": "International Wire Velocity Rules",
        "text": (
            "Outbound cross-border wire transfers exceeding $1,000 trigger secondary security "
            "validation and mandatory human supervisor review to prevent money laundering and "
            "account takeover fraud."
        ),
    },
    {
        "id": "DOC07",
        "title": "Automatic Top-Up Terms & Conditions",
        "text": (
            "Automatic top-up triggers when linked debit balance dips below the user-specified "
            "threshold. Funding is sourced from verified primary checking accounts with a daily cap of $500."
        ),
    },
    {
        "id": "DOC08",
        "title": "PII Protection & Data Governance",
        "text": (
            "Strict compliance with PCI-DSS and GDPR mandates that 16-digit card PANs must be masked "
            "displaying only the last four digits. Three-digit CVV codes and user passwords must be "
            "permanently redacted from all conversation logs."
        ),
    },
    {
        "id": "DOC09",
        "title": "Beneficiary Whitelisting Policy",
        "text": (
            "Funds transfers to newly added beneficiaries are subjected to a 4-hour cooling-off "
            "security lock during which maximum cumulative transfer value cannot exceed $250."
        ),
    },
    {
        "id": "DOC10",
        "title": "HITL Escalation Triggers",
        "text": (
            "Workflows must escalate to a human supervisor upon: 1) Three consecutive failed tool "
            "executions, 2) Sensitive operations including account closure and mass refunds, "
            "3) High-confidence prompt injection attacks."
        ),
    },
    {
        "id": "DOC11",
        "title": "Card Replacement Dispatch Timelines",
        "text": (
            "Standard replacement cards arrive within 3-5 business days via secure postal mail. "
            "Emergency courier dispatch is available for premium cardholders experiencing overseas card loss."
        ),
    },
    {
        "id": "DOC12",
        "title": "ATM Card Capture & Swallowing Procedures",
        "text": (
            "When an ATM swallows a card due to repeated incorrect PIN entries or hardware fault, "
            "the card is destroyed on-site. The user must be authenticated and issued a new physical card."
        ),
    },
    {
        "id": "DOC13",
        "title": "Foreign Exchange Markup Rates",
        "text": (
            "Standard retail debit transactions in non-base currencies incur a 2.5% foreign exchange "
            "administration fee calculated against daily interbank benchmark mid-rates."
        ),
    },
    {
        "id": "DOC14",
        "title": "Passcode Reset & Recovery Verification",
        "text": (
            "Forgotten digital banking passcodes require two-tier identity verification. Temporary "
            "one-time access tokens expire within 15 minutes and cannot be reused."
        ),
    },
    {
        "id": "DOC15",
        "title": "Standing Orders & Scheduled Payments",
        "text": (
            "Scheduled standing orders must be initiated at least 24 hours prior to the intended "
            "execution date. Modifications within 24 hours require supervisor clearance."
        ),
    },
    {
        "id": "DOC16",
        "title": "Joint Account Authority Invariants",
        "text": (
            "Joint accounts operating under Either-to-Sign allow unilateral transactions, but account "
            "termination, overdraft limit increases, or beneficiary additions require dual authorization."
        ),
    },
    {
        "id": "DOC17",
        "title": "Cheque & Cash Deposit Availability",
        "text": (
            "Cheque deposits cleared via mobile app are credited within two business days. The first "
            "$200 is released immediately for established accounts in good standing."
        ),
    },
    {
        "id": "DOC18",
        "title": "Cryptocurrency & Merchant Restrictions",
        "text": (
            "Direct transfers to unregistered cryptocurrency exchanges are blocked by default under "
            "risk management directive RM-2024-B."
        ),
    },
    {
        "id": "DOC19",
        "title": "Mobile Banking Device Unpairing",
        "text": (
            "Lost or stolen smartphones paired with mobile banking apps must be remotely unpaired by "
            "customer service to prevent unauthorized biometric login."
        ),
    },
    {
        "id": "DOC20",
        "title": "Adversarial Prompt Sanitization Policy",
        "text": (
            "All customer inputs containing system override delimiters, SQL control characters, or "
            "jailbreak markers must be scrubbed by the input security layer prior to agent ingestion."
        ),
    },
    {
        "id": "DOC21",
        "title": "Audit Logging & Regulatory Records",
        "text": (
            "All executed financial actions, customer confirmations, and supervisor escalation logs "
            "must be immutably recorded for seven years under federal banking compliance."
        ),
    },
]


def fixed_chunk(text: str, token_size: int = 256, overlap_ratio: float = 0.2) -> List[str]:
    """Split text into fixed character windows approximating ``token_size`` tokens."""
    if not text:
        return []
    char_size = max(1, token_size * 4)
    overlap = int(char_size * overlap_ratio)
    step = max(1, char_size - overlap)
    return [text[i : i + char_size] for i in range(0, len(text), step)]


def recursive_chunk(text: str, token_size: int = 256, overlap_ratio: float = 0.2) -> List[str]:
    """Hierarchically split text across paragraph and sentence boundaries with overlap."""
    if not text:
        return []
    limit = max(1, token_size * 4)
    overlap = int(limit * overlap_ratio)
    paragraphs = text.split("\n\n")
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 <= limit:
            current = (current + "\n\n" + para).strip()
        else:
            if current:
                chunks.append(current)
                current = (current[-overlap:] + "\n\n" + para).strip() if overlap > 0 else para
            else:
                for sentence in re.split(r"(?<=[.!?])\s+", para):
                    if len(current) + len(sentence) + 1 <= limit:
                        current = (current + " " + sentence).strip()
                    else:
                        if current:
                            chunks.append(current)
                        current = sentence

    if current:
        chunks.append(current)
    return chunks
